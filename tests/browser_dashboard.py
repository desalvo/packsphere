"""Run explicitly with pytest and Playwright as documented in docs/UI_FEATURES_EN.md."""

import hashlib
import json
import os
import secrets
import shutil

from playwright.sync_api import expect, sync_playwright
import pytest

pytest_plugins = ["browser_mirror_report"]


def sign_in(page, name, password):
    page.locator('#loginForm [name="username"]').fill(name)
    page.locator('#loginForm [name="password"]').fill(password)
    page.locator("#loginForm button").click()
    expect(page.locator("#view .stats")).to_be_visible(timeout=30000)


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("PACKSPHERE_TEST_CHROMIUM"))
        try:
            yield browser
        finally:
            browser.close()


@pytest.fixture
def page(browser, local_server):
    url, settings = local_server
    ctx = browser.new_context(accept_downloads=True)
    try:
        tab = ctx.new_page()
        tab.set_default_timeout(30000)
        expect.set_options(timeout=15000)
        errors = []
        tab.on("pageerror", lambda exc: errors.append(str(exc)))
        tab.on("dialog", lambda dialog: dialog.accept())
        tab.goto(url)
        sign_in(tab, settings.bootstrap_user, settings.bootstrap_password)
        yield tab
        assert not errors
    finally:
        ctx.close()


def visit(page, route):
    page.locator(f'nav a[href="#{route}"]').click()
    expect(page.locator(f'nav a[href="#{route}"][aria-current]')).to_be_visible()
    expect(page.locator("#view .panel").first).to_be_visible()
    expect(page.locator("#activity")).to_be_hidden()


def test_files_and_quota(page):
    page.locator("#addTenant").click()
    page.locator("#newTenant [name=slug]").fill("research")
    page.locator("#newTenant button").click()
    expect(page.locator("#tenant")).to_have_value("research")
    visit(page, "files")
    page.locator("#file").set_input_files(
        {"name": "sample.bin", "mimeType": "application/octet-stream", "buffer": b"demo"}
    )
    page.locator("#uploadForm button").click()
    expect(page.locator("#artifacts")).to_contain_text("sample.bin")
    with page.expect_download() as downloaded:
        page.get_by_role("button", name="Download", exact=True).click()
    assert downloaded.value.path().read_bytes() == b"demo"
    page.get_by_role("button", name="Trash", exact=True).click()
    page.get_by_role("button", name="Restore", exact=True).click()
    expect(page.locator("#artifacts")).to_contain_text("sample.bin")
    page.get_by_role("button", name="Replace", exact=True).click()
    page.locator("#replaceFile input").set_input_files(
        {"name": "new.bin", "mimeType": "application/octet-stream", "buffer": b"replacement"}
    )
    page.locator("#replaceFile button").click()
    expect(page.locator("#artifacts")).to_contain_text("11 B")
    visit(page, "access")
    page.get_by_role("button", name="Change workspace quota").click()
    page.locator("#quotaForm input").fill("2048")
    page.locator("#quotaForm button").click()
    expect(page.locator(".stats")).to_contain_text("2 KiB")
    page.locator("#reserve button").click()
    expect(page.locator("#view")).to_contain_text("Reserved")
    page.get_by_role("button", name="Cancel", exact=True).click()
    expect(page.locator("#view")).to_contain_text("Cancelled")


def test_access_and_credentials(page):
    visit(page, "credentials")
    for form in ["issueCI", "issueDAV"]:
        page.locator(f"#{form} [name=label]").fill("token-" + form)
        page.locator(f"#{form} button").click()
        secret = page.locator("#secret").input_value()
        assert len(secret) > 20
        page.locator("dialog").get_by_role("button", name="Close").click()
        expect(page.locator("body")).not_to_contain_text(secret)
        page.get_by_role("button", name="Revoke", exact=True).first.click()
        expect(page.locator("tr").filter(has_text="token-" + form)).to_contain_text("Revoked")
    visit(page, "users")
    password = secrets.token_urlsafe(24)
    page.locator("#newUser [name=username]").fill("reader01")
    page.locator("#newUser [name=password]").fill(password)
    page.locator("#newUser button").click()
    expect(page.locator("table")).to_contain_text("reader01")
    visit(page, "access")
    page.locator("#addMember [name=username]").fill("reader01")
    page.locator("#addMember button").click()
    member = page.locator("tr").filter(has_text="reader01")
    expect(member).to_contain_text("Reader")
    member.get_by_role("button", name="Change role").click()
    page.locator("#memberRole select").select_option("publisher")
    page.locator("#memberRole button").click()
    expect(member).to_contain_text("Publisher")
    member.get_by_role("button", name="Change role").click()
    page.locator("#memberRole select").select_option("reader")
    page.locator("#memberRole button").click()
    expect(member).to_contain_text("Reader")
    page.locator("#logout").click()
    sign_in(page, "reader01", password)
    visit(page, "files")
    assert page.locator("#uploadForm").count() == 0
    assert page.locator('nav a[href="#users"]').count() == 0
    visit(page, "billing")
    assert page.locator("#sandbox").count() == 0
    page.evaluate("location.hash='users'")
    expect(page.locator("h1")).to_have_text("Overview")


def test_bilingual_console(page):
    visit(page, "billing")
    page.locator("#estimate select").select_option("developer")
    page.locator("#estimate button").click()
    expect(page.locator("#totals")).to_contain_text("Uploaded bytes")
    page.locator("#newDraft button").click()
    page.get_by_role("button", name="Save draft").click()
    page.locator("#drafts").get_by_role("button", name="Details").click()
    page.get_by_role("button", name="Mark as reviewed").click()
    expect(page.locator("dialog")).to_contain_text("Reviewed")
    page.locator("dialog").get_by_role("button", name="Close").click()
    page.locator("#language").click()
    expect(page.locator("h1")).to_have_text("Contabilità")
    page.reload()
    expect(page.locator("#totals")).to_contain_text("Byte caricati")
    for route in [
        "overview",
        "files",
        "repositories",
        "oci",
        "access",
        "credentials",
        "account",
        "users",
        "mirrors",
        "backups",
        "audit",
        "operations",
    ]:
        visit(page, route)
        assert page.locator("html").get_attribute("lang") == "it"
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.locator("#menu").click()
    page.locator('nav a[href="#files"]').click()
    expect(page.locator("h1")).to_have_text("File")
    expect(page.locator("#uploadForm button")).to_have_text("Carica")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def test_backups_and_jobs(page):
    visit(page, "backups")
    page.locator("#backupNow").click()
    page.get_by_role("button", name="Verify", exact=True).click()
    expect(page.locator("dialog")).to_contain_text("Success")
    page.locator("dialog").get_by_role("button", name="Close").click()
    page.get_by_role("button", name="Queue backup").click()
    expect(page.locator("#message")).to_have_text("Changes saved")
    visit(page, "operations")
    page.get_by_role("button", name="Cancel", exact=True).click()
    expect(page.locator("#view")).to_contain_text("Cancelled")
    visit(page, "audit")
    page.locator("#auditFilters input[name=q]").fill("backup")
    page.locator("#auditFilters button[type=submit]").click()
    expect(page.locator("#auditResults")).to_contain_text("backup")
    with page.expect_download() as exported:
        page.get_by_role("button", name="Export CSV").click()
    assert "backup" in exported.value.path().read_text()


def test_oci_lifecycle(page, local_server):
    url, _ = local_server
    token = page.evaluate("sessionStorage.getItem('ps_token')")
    credential = page.request.post(
        url + "/api/tenants/default/credentials",
        headers={"Authorization": "Bearer " + token},
        data={"scope": "publish", "label": "test"},
    ).json()
    headers = {"Authorization": "Bearer " + credential["token"]}
    blob = b"example"
    digest = "sha256:" + hashlib.sha256(blob).hexdigest()
    root = url + "/v2/default/image"
    assert page.request.post(root + "/blobs/uploads/?digest=" + digest, headers=headers, data=blob).status == 201
    manifest = {
        "schemaVersion": 2,
        "mediaType": "application/vnd.oci.image.manifest.v1+json",
        "config": {"mediaType": "application/vnd.oci.image.config.v1+json", "digest": digest, "size": len(blob)},
        "layers": [],
    }
    assert (
        page.request.put(
            root + "/manifests/v1",
            headers={**headers, "Content-Type": manifest["mediaType"]},
            data=json.dumps(manifest),
        ).status
        == 201
    )
    visit(page, "oci")
    page.get_by_role("button", name="Inspect", exact=True).click()
    tag = page.locator("#image tr").filter(has_text="v1")
    tag.get_by_role("button", name="Remove").click()
    expect(tag).to_have_count(0)
    page.locator("#gc button").click()
    expect(page.locator("#message")).to_contain_text("No unreferenced blobs")


@pytest.mark.skipif(
    not shutil.which("apt-ftparchive") or not os.getenv("PACKSPHERE_TEST_DEB"),
    reason="Set PACKSPHERE_TEST_DEB to a test DEB with apt-utils available",
)
def test_apt_publish_and_rollback(page):
    visit(page, "files")
    page.locator("#file").set_input_files(os.environ["PACKSPHERE_TEST_DEB"])
    page.locator("#uploadForm select").select_option("public")
    page.locator("#uploadForm button").click()
    expect(page.locator("#artifacts")).to_contain_text(".deb")
    visit(page, "repositories")
    page.locator("#publishForm [name=project]").fill("suite")
    page.locator("#publishForm [name=distribution]").fill("bookworm")
    page.locator("#publishForm input[type=checkbox]").check()
    for count in (1, 2):
        page.locator("#publishForm button[type=submit]").click()
        expect(page.locator("#generations tbody tr")).to_have_count(count)
    first = page.locator("#generations tr").filter(has_text="Roll back").locator("code").inner_text()
    page.get_by_role("button", name="Roll back").click()
    expect(page.locator("#generations tr").filter(has_text=first)).to_contain_text("Active")


def test_italian_operations_and_feedback(page):
    page.emulate_media(color_scheme="dark")
    page.locator("#language").click()
    expect(page.locator("h1")).to_have_text("Panoramica")
    visit(page, "files")
    file = {"name": "prova.bin", "mimeType": "application/octet-stream", "buffer": b"demo"}
    page.locator("#file").set_input_files(file)
    page.locator("#uploadForm button").click()
    expect(page.locator("#message")).to_have_text("File caricato")
    page.locator("#file").set_input_files(file)
    page.locator("#uploadForm button").click()
    expect(page.locator("#message")).to_contain_text("File già presente")
    page.get_by_role("button", name="Elimina", exact=True).click()
    page.get_by_role("button", name="Ripristina", exact=True).click()
    expect(page.locator("#artifacts")).to_contain_text("Privato")
    visit(page, "credentials")
    page.locator("#issueDAV [name=label]").fill("accesso")
    page.locator("#issueDAV [name=protocol]").select_option("sftp")
    page.locator("#issueDAV button").click()
    assert page.locator("#secret").input_value().startswith("pssftp_")
    page.get_by_role("button", name="Chiudi", exact=True).click()
    page.get_by_role("button", name="Revoca", exact=True).click()
    expect(page.locator("tr").filter(has_text="accesso")).to_contain_text("Revocata")
    visit(page, "access")
    page.locator("#reserve button").click()
    expect(page.locator("#view")).to_contain_text("Prenotato")
    page.get_by_role("button", name="Annulla", exact=True).click()
    expect(page.locator("#view")).to_contain_text("Annullato")
    visit(page, "billing")
    page.locator("#newDraft button").click()
    page.get_by_role("button", name="Salva bozza").click()
    page.locator("#drafts").get_by_role("button", name="Dettagli").click()
    page.get_by_role("button", name="Segna come revisionata").click()
    expect(page.locator("dialog .badge")).to_have_text("Revisionata")
    page.get_by_role("button", name="Chiudi", exact=True).click()
    visit(page, "backups")
    page.locator("#backupNow").click()
    page.get_by_role("button", name="Verifica", exact=True).click()
    expect(page.locator("dialog")).to_contain_text("Riuscito")


def test_admin_subscription_sandbox(page):
    visit(page, "billing")
    sandbox = page.locator("#sandbox")
    expect(sandbox).to_contain_text("Test data only")
    assert sandbox.locator("input,textarea").count() == 0
    sandbox.locator("#sandboxCreate select").select_option("team")
    sandbox.locator("#sandboxCreate button").click()
    subscription = sandbox.locator("#subscriptions tbody tr")
    expect(subscription).to_contain_text("Active")
    expect(subscription).to_contain_text("49.00")

    def simulate(action, expected):
        subscription.locator("select").select_option(action)
        subscription.locator("form button").click()
        expect(subscription).to_contain_text(expected)

    simulate("invoice_reject", "Rejected")
    simulate("invoice_accept", "Accepted")
    simulate("fail", "Past due")
    page.locator("#language").click()
    expect(sandbox).to_contain_text("Solo dati di prova")
    expect(subscription).to_contain_text("Insoluto")
    simulate("renew", "98,00")
    simulate("cancel", "Annullato")
    simulate("refund", "Rimborsato")
    expect(subscription.locator("form button")).to_have_count(0)
    with page.expect_download() as downloaded:
        subscription.get_by_role("button", name="JSON non fiscale").click()
    invoice = json.loads(downloaded.value.path().read_bytes())
    assert downloaded.value.suggested_filename.startswith("NON_FISCAL-")
    assert invoice["mode"] == "sandbox" and invoice["document_type"] == "NON_FISCAL"
    assert invoice["verified_payment"] is False and invoice["refunded"] is True
    assert invoice["cycle"] == 2 and invoice["amount_cents"] == 4900
    expect(sandbox).to_contain_text("Riconciliata")
    sandbox.locator("summary").click()
    expect(sandbox.locator("#sandboxEvents tbody tr")).to_have_count(7)


def test_review_direct_failure_across_pages(page, local_server):
    from packsphere.db import GlobalJob, make_engine, session_factory

    _, settings = local_server
    factory = session_factory(make_engine(settings))
    with factory.begin() as db:
        db.add(GlobalJob(kind="direct.publish", payload="{}", status="failed", last_error="Worker lease expired"))
        db.add_all(GlobalJob(kind="backup", payload="{}", status="completed") for _ in range(26))
    visit(page, "operations")
    page.get_by_role("button", name="Older", exact=True).click()
    expect(page.locator("#view")).to_contain_text("Lease expired")
    expect(page.get_by_role("button", name="Retry", exact=True)).to_have_count(0)
    page.get_by_role("button", name="Latest", exact=True).click()
    page.locator("[name=jobStatus]").select_option("failed")
    page.get_by_role("button", name="Filter", exact=True).click()
    expect(page.get_by_role("button", name="Acknowledge", exact=True)).to_be_visible()
    page.locator("#language").click()
    expect(page.locator("#view")).to_contain_text("Prenotazione scaduta")
    page.get_by_role("button", name="Prendi in carico").click()
    expect(page.locator("#message")).to_have_text("Modifiche salvate")
    page.locator("[name=jobStatus]").select_option("acknowledged")
    page.get_by_role("button", name="Filtra", exact=True).click()
    expect(page.locator("#view tbody")).not_to_have_count(0)
    expect(page.locator("#view tr").filter(has_text="Pubblicazione diretta")).to_contain_text("Preso in carico")


def test_navigation_and_error_catalog_in_both_languages(page):
    routes = {
        "overview": ("Overview", "Panoramica"),
        "files": ("Files", "File"),
        "repositories": ("Repositories", "Repository"),
        "oci": ("OCI registry", "Registro OCI"),
        "access": ("Members & quotas", "Membri e quote"),
        "credentials": ("Credentials", "Credenziali"),
        "billing": ("Accounting", "Contabilità"),
        "account": ("My account", "Il mio profilo"),
        "users": ("Users & limits", "Utenti e limiti"),
        "operations": ("Health & jobs", "Stato e attività"),
        "mirrors": ("Mirrors", "Mirror"),
        "backups": ("Backup & recovery", "Backup e ripristino"),
        "audit": ("Audit log", "Registro audit"),
    }
    diagnostics = []
    for index, language in enumerate(("en", "it")):
        if index:
            page.locator("#language").click()
            expect(page.locator("html")).to_have_attribute("lang", language)
            page.reload()
        expect(page.locator("nav a[href^='#']")).to_have_count(len(routes))
        for route, labels in routes.items():
            visit(page, route)
            expect(page.locator("h1")).to_have_text(labels[index])
            expect(page.locator("html")).to_have_attribute("lang", language)
        visit(page, "operations")
        messages = []
        for code in (400, 403, 404, 409, 412, 413, 422, 429, 500, 503):
            page.route(
                "**/api/admin/metrics",
                lambda route: route.fulfill(status=code, json={"detail": "private diagnostic"}),
                times=1,
            )
            page.locator("#reload").click()
            expect(page.locator("#message")).to_contain_text(f"(HTTP {code})")
            messages.append(page.locator("#message").inner_text())
            expect(page.locator("#activity")).to_be_hidden()
        diagnostics.append(messages)
    for en, it in zip(*diagnostics):
        assert en != it and "private diagnostic" not in en + it


def test_operator_diagnostic_catalog(page, local_server):
    import re
    from pathlib import Path
    from packsphere.db import GlobalJob, make_engine, session_factory

    source = (Path(__file__).parents[1] / "packsphere/static/site.js").read_text()
    hints = source.split("const hints={", 1)[1].split("};", 1)[0]
    entries = re.findall(r"'([^']+)':t\('([^']+)','([^']+)'\)", hints)
    assert len(entries) == hints.count(":t(") and len(entries) >= 15
    factory = session_factory(make_engine(local_server[1]))
    with factory.begin() as db:
        db.add(GlobalJob(kind="backup", payload="{}", status="failed", last_error="private diagnostic"))
    visit(page, "operations")
    for lang in (0, 1):
        if lang:
            page.locator("#language").click()
        expect(page.locator("#view")).to_contain_text(("Inspect server logs", "Controlla i log del server")[lang])
        expect(page.locator("#view")).not_to_contain_text("private diagnostic")
        for key, en, it in entries:
            assert en and it and en != it
            page.route("**/api/admin/metrics", lambda route: route.fulfill(status=409, json={"detail": key}), times=1)
            page.locator("#reload").click()
            expect(page.locator("#message")).to_have_text((en, it)[lang] + " (HTTP 409)")
            expect(page.locator("#activity")).to_be_hidden()
        page.locator("#reload").click()
        expect(page.locator("#view .panel").first).to_be_visible()


def test_free_default_and_payment_switch(page):
    visit(page, "billing")
    expect(page.locator("#sandbox")).to_be_visible()
    expect(page.locator("#stripeCheckout")).to_have_count(0)
    visit(page, "users")
    expect(page.locator("#view")).to_contain_text("Off. PackSphere runs free of charge.")
    page.get_by_role("button", name="Enable test plans").click()
    expect(page.get_by_role("button", name="Disable paid plans")).to_be_visible()
    page.reload()
    visit(page, "billing")
    expect(page.locator("#stripeCheckout")).to_be_visible()
    page.locator("#language").click()
    expect(page.locator("#stripeCheckout")).to_contain_text("Apri pagamento di prova")
    visit(page, "users")
    page.get_by_role("button", name="Disattiva piani a pagamento").click()
    expect(page.locator("#view")).to_contain_text("PackSphere funziona gratuitamente")
    visit(page, "billing")
    expect(page.locator("#sandbox")).to_be_visible()
    expect(page.locator("#stripeCheckout")).to_have_count(0)
