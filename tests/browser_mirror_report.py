"""B31 live browser smoke. Install Playwright, then run

    python -m playwright install chromium --only-shell
    python -m pytest -q tests/browser_mirror_report.py

For a system Chromium, set PACKSPHERE_TEST_CHROMIUM to the browser executable.
No external server, existing credentials, worker or remote mirror is used.
"""

import json
import os
import secrets
import socket
import threading
import time

from playwright.sync_api import expect, sync_playwright
import pytest
import uvicorn

from packsphere.app import create_app
from packsphere.config import Settings
from packsphere.mirror_job_reports import write_report


@pytest.fixture
def local_server(tmp_path, request):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'db.sqlite'}",
        storage_root=str(tmp_path / "store"),
        storage_backend="local",
        backup_path=str(tmp_path / "backup"),
        bootstrap_user="admin",
        bootstrap_password=secrets.token_urlsafe(24),
        jwt_secret=secrets.token_urlsafe(48),
        **(
            dict(
                public_base_url="https://packsphere.invalid",
                stripe_test_key="sk_test_" + secrets.token_hex(24),
                stripe_webhook_secret="whsec_" + secrets.token_hex(24),
                stripe_starter_price="price_" + secrets.token_hex(8),
                stripe_team_price="price_" + secrets.token_hex(8),
            )
            if request.node.name == "test_free_default_and_payment_switch"
            else {}
        ),
    )
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        server = uvicorn.Server(uvicorn.Config(create_app(settings), log_level="error"))
        worker = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        worker.start()
        try:
            deadline = time.monotonic() + 15
            while not server.started and worker.is_alive() and time.monotonic() < deadline:
                time.sleep(0.05)
            assert server.started
            yield url, settings
        finally:
            server.should_exit = True
            worker.join(timeout=10)


def test_authenticated_mirror_download(local_server):
    url, settings = local_server
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.getenv("PACKSPHERE_TEST_CHROMIUM"))
        try:
            page = browser.new_page(accept_downloads=True)
            page.set_default_timeout(12000)
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.goto(url)
            page.locator('#loginForm [name="username"]').fill(settings.bootstrap_user)
            page.locator('#loginForm [name="password"]').fill(settings.bootstrap_password)
            page.locator("#loginForm button").click()
            page.locator('a[href="#mirrors"]').click()
            page.locator("#mirrorConfig").fill(
                json.dumps({"mirrors": [{"name": "sample", "protocol": "https", "url": "https://example.invalid/"}]})
            )
            # Hold the post-save history request while the list loads. Preview
            # must not accept a click that the still-busy form would discard.
            expect(page.locator("#mirrorJobs")).to_contain_text("No records yet")
            pending = []

            def hold_history(route):
                pending.append(route)
                page.evaluate("window.historyPending = true")

            page.route(url + "/api/admin/mirrors/jobs", hold_history, times=1)
            preview = page.locator("#mirrorList").get_by_role("button", name="Preview")
            with page.expect_response(
                lambda r: r.url == url + "/api/admin/mirrors" and r.request.method == "GET"
            ) as listing:
                page.locator("#mirrorSave").click()
            assert listing.value.ok
            page.wait_for_function("window.historyPending === true")
            try:
                assert not preview.is_visible() or preview.is_disabled()
            finally:
                pending[0].continue_()
            with page.expect_response(url + "/api/admin/mirrors/sample/run?dry_run=true") as queued:
                preview.click()
            assert queued.value.ok and queued.value.request.method == "POST"
            expect(page.locator("#mirrorJobs")).to_contain_text("#1")
            # A fresh UI view must display existing jobs without a manual refresh.
            page.reload()
            button = page.get_by_role("button", name="Download report")
            button.click()
            expect(page.locator("#mirrorResult")).to_have_text("Report unavailable")
            expect(button).to_be_enabled()
            write_report(settings.storage_root, 1, {"status": "running", "files": 2, "secret": "excluded"})
            page.locator("#language").click()
            path = "/api/admin/mirrors/jobs/1/download"
            with page.expect_response(url + path) as response, page.expect_download() as downloaded:
                page.get_by_role("button", name="Scarica report").click()
            assert response.value.status == 200
            assert response.value.request.headers.get("authorization", "").startswith("Bearer ")
            download = downloaded.value
            assert download.suggested_filename == "mirror-job-1.json"
            assert json.loads(download.path().read_bytes()) == {
                "job_id": 1,
                "progress": {"files": 2, "status": "running"},
            }
            assert page.url == url + "/#mirrors"
            assert not errors
        finally:
            browser.close()


@pytest.mark.parametrize("kernel", [False, True] if os.getenv("PACKSPHERE_TEST_FUSE") == "1" else [False])
def test_real_webdav_oci_client(local_server, tmp_path, kernel):
    """Use a separate DAV process with a scoped, revocable credential over TCP."""
    import hashlib
    from pathlib import Path
    import subprocess
    import httpx
    import shutil

    rclone = shutil.which("rclone")
    assert rclone

    url, settings = local_server
    login = httpx.post(
        trust_env=False,
        url=url + "/api/login",
        json={"username": settings.bootstrap_user, "password": settings.bootstrap_password},
    )
    headers = {"Authorization": "Bearer " + login.json()["access_token"]}
    tokens = url + "/api/me/dav-tokens"
    token = httpx.post(
        tokens, trust_env=False, headers=headers, json={"tenants": ["default"], "projects": ["project"]}
    ).json()
    payload = secrets.token_bytes(80)
    digest = hashlib.sha256(payload).hexdigest()
    root = Path(settings.storage_root) / "oci" / "1"
    for name in ("project/blobs/sha256/" + digest, "project/uploads/private", "excluded/tags/latest"):
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
    password = (
        subprocess.run(  # noqa: S603 - fixed tool, credential passed through stdin
            [rclone, "obscure", "-"], input=token["token"].encode(), capture_output=True, check=True
        )
        .stdout.decode()
        .strip()
    )
    env = dict(
        PATH=os.environ["PATH"],
        RCLONE_CONFIG="/dev/null",
        RCLONE_CONFIG_LAB_TYPE="webdav",
        RCLONE_CONFIG_LAB_URL=url + "/dav/default/oci/",
        RCLONE_CONFIG_LAB_VENDOR="other",
        RCLONE_CONFIG_LAB_USER=settings.bootstrap_user,
        RCLONE_CONFIG_LAB_PASS=password,
    )

    def invoke(*args):
        return subprocess.run(  # noqa: S603 - fixed tool and local fixture arguments
            [rclone, "--retries", "1", "--low-level-retries", "1", *args], env=env, capture_output=True, timeout=20
        )

    path = "project/blobs/sha256/" + digest
    listing = invoke("lsf", "--recursive", "--files-only", "lab:")
    assert listing.returncode == 0, listing.stderr
    assert listing.stdout.decode().splitlines() == [path]
    assert invoke("cat", "lab:" + path).stdout == payload
    assert invoke("deletefile", "lab:" + path).returncode != 0
    assert invoke("cat", "lab:" + path).stdout == payload
    if kernel:
        # Keep the mount confined to this unprivileged user and the disposable fixture.
        import errno

        mount = tmp_path / "dav"
        mount.mkdir(mode=0o700)
        unmount = shutil.which("fusermount3") or shutil.which("fusermount")
        assert unmount and Path("/dev/fuse").is_char_device()
        env["HOME"] = str(tmp_path)
        with subprocess.Popen(  # noqa: S603 - resolved rclone and a disposable loopback mount
            [rclone, "mount", "lab:", str(mount), "--read-only", "--vfs-cache-mode", "off", "--poll-interval", "0"],
            env=env,
            stdout=subprocess.DEVNULL,
        ) as process:
            try:
                deadline = time.monotonic() + 20
                while not mount.is_mount():
                    assert process.poll() is None and time.monotonic() < deadline
                    time.sleep(0.1)
                assert [entry.name for entry in mount.iterdir()] == ["project"]
                assert not (mount / "project" / "uploads").exists()
                with (mount / path).open("rb") as stream:
                    assert stream.read() == payload
                    stream.seek(3)
                    assert stream.read(8) == payload[3:11]
                with pytest.raises(OSError) as exc:
                    (mount / path).unlink()
                assert exc.value.errno in {errno.EROFS, errno.EACCES, errno.EPERM}
                assert (mount / path).read_bytes() == payload
            finally:
                if mount.is_mount():
                    subprocess.run([unmount, "-u", str(mount)], timeout=10, check=False)  # noqa: S603 - only this test's mount
                if process.poll() is None:
                    process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
        assert not mount.is_mount()
    assert httpx.delete(tokens + "/" + str(token["id"]), trust_env=False, headers=headers).status_code == 200
    assert invoke("cat", "lab:" + path).returncode != 0
