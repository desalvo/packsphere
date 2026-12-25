"""Recheck the current run's reports. No tagging, publishing or production admission."""

from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import sys

ROOT = Path(__file__).resolve().parents[1]
BASELINES = {
    "332": "1086fc1d36f5b9a1446ffa39926b3fc8528730c1",
    "331": "c0087f5f26b139e453241c9fb866e30099bb9c81",
    "330": "3f8cb2b630575dae75ad164b9263793e6b29141a",
    "327": "4b9f8b1a80693a4c3eea8f69c7c7bcd71869e245",
    "328": "173bb6bfefc14676329a72a602eb115b48bb3dd3",
    "329": "b261f98049c2ce256f17a6aff7ca16327849cc67",
}
# Sorted pairs of case names and states from the reviewed Distribution 1.1.1 run 51602139079.
OCI_CASES = "d802dbe84d7a90dcb0fb118022503f68ab602f773be6cc6038485882a1d572f5"
HA = runpy.run_path(str(ROOT / "tests/lab/virtual/validate.py"))
NATIVE = runpy.run_path(str(ROOT / "packaging/native_upgrade.py"))
PRODUCT = runpy.run_path(str(ROOT / "scripts/product_acceptance.py"))
GATES = runpy.run_path(str(ROOT / "packsphere/production_gates.py"))
require = HA["check"]


def read(path, sha, run, manifest=False):
    data = json.loads(path.read_bytes(), object_pairs_hook=HA["unique_fields"])
    require(data["source_sha"] == sha and (manifest or data["run_id"] == run), "foreign report " + path.name)
    return data


def verify_native(report, fmt, old, revision):
    require(report["format"] == fmt and report["baseline_sha"] == BASELINES[old], "native source")
    require(report["database"] == "SQLite" and set(report["clients"]) == set(NATIVE["CLIENTS"][fmt]), "native clients")
    for client, rows in report["clients"].items():
        require([r["phase"] for r in rows] == list(NATIVE["PHASES"]), "native phases")
        require([r["revision"] for r in rows] == [old, revision, old, revision], "native versions")
        require(all(r["client"] == client and r["release"] == rows[0]["release"] for r in rows), "client mismatch")
        require(re.fullmatch(NATIVE["RELEASES"][client], rows[0]["release"]), "client version")


def verify_oci(report):
    require(report["upstream_commit"] == "a139cc423184af6078077b9b7ee336eddbd03f8f", "OCI version")
    require(report["passed"] is True and report["return_code"] == 0, "OCI result")
    pairs = sorted((t["name"], t["status"]) for t in report["cases"])
    require(hashlib.sha256(json.dumps(pairs).encode()).hexdigest() == OCI_CASES, "OCI cases or skips changed")
    for name in ("Pull", "Push", "Content Discovery", "Content Management"):
        require(
            Counter(state for title, state in pairs if title.startswith(name + " ")) == report["counts"][name],
            "OCI totals",
        )


def verify_dr(data):
    require(data["path"] == ["origin", "alternate", "rebuilt"] and data["write_mode"] == "quiesced", "DR path")
    require(len(data["events"]) == 2, "DR events")
    for count, event in enumerate(data["events"], 1):
        require(
            event["generation"] == count and event["recovered_objects"] == event["acknowledged_objects"] == 2 * count,
            "DR payload",
        )
        require(event["rpo_lost_writes"] == 0 and 0 < event["rto_seconds"] <= 180, "DR objectives")
        require(event["new_writes_verified"] == 2 and event["fence_checks"] > 1, "DR exclusion")


def qualify(root, output, sha, run):
    require(re.fullmatch("[0-9a-f]{40}", sha) and re.fullmatch("[1-9][0-9]*", run), "run identity")
    release = runpy.run_path(str(ROOT / "scripts/check_release.py"))["check"]()
    revision = (ROOT / "REVISION").read_text().strip()
    require((ROOT / "RELEASE_CHANNEL").read_text().strip() == "stable", "stable channel required")
    files = {}

    def fetch(folder, filename, manifest=False):
        path = root / folder / filename
        require(
            not path.is_symlink() and path.is_file() and path.stat().st_size < 1_000_000, "report missing or invalid"
        )
        files[path] = hashlib.sha256(path.read_bytes()).hexdigest()
        return read(path, sha, run, manifest)

    for folder, filename, domain in (
        ("ha-acceptance", "ha-evidence.json", "ha_billing"),
        ("site-recovery", "dr-evidence.json", "disaster_recovery"),
    ):
        evidence = fetch(folder, filename, True)
        required = (
            {"split_brain_fencing", "multiworker_failover"}
            if domain == "ha_billing"
            else set(GATES["REQUIRED"][domain])
        )
        require(
            evidence[domain].keys() == required and all(row["run_id"] == run for row in evidence[domain].values()),
            "manifest",
        )
        result = GATES["evaluate"](evidence, report_dir=root / folder, require_reports=True)
        require(not required.intersection(result["domains"][domain]["missing_or_invalid"]), "unverified report")
    pair = HA["verify"](root / "ha-acceptance", sha=sha, run_id=run)
    for mode in ("crash", "fence"):
        fetch("ha-acceptance", mode + ".json")
    verify_dr(fetch("site-recovery", "site-recovery.json"))
    verify_oci(fetch("oci-conformance", "conformance.json"))
    clients = fetch("oci-clients", "oci-clients.json")
    require(
        clients["verified"] is True and all(clients[k] for k in ("docker", "podman", "apptainer")), "private transfer"
    )
    require(
        clients["payload_sha256"] == hashlib.sha256(b"PackSphere private cross-client transfer\n").hexdigest(),
        "private payload",
    )
    runtime = fetch("runtime", "runtime.json")
    require(
        runtime["restarts"] == ["docker", "podman", "kind-postgres-pvc"]
        and re.fullmatch("sha256:[0-9a-f]{64}", runtime["image_id"]),
        "runtimes",
    )
    require(runtime["private_read_bytes"] == 18 and runtime["range_bytes"] == 4, "network data")
    cases = {}
    for group in PRODUCT["GROUPS"]:
        folder = group if group in {"quality", "browser"} else "integration"
        cases[group] = fetch("product-" + folder, "cases-" + group + ".json")
    coverage = PRODUCT["verify"](cases)
    stable = runpy.run_path(str(ROOT / "scripts/stable_checks.py"))
    totals = fetch("product-quality", "coverage.json")["totals"]
    require(stable["coverage"](totals) == totals, "coverage total mismatch")
    python_packages = stable["distributions"](root, ROOT)
    signed_inputs = {}
    for fmt in ("deb", "rpm"):
        folder = "packsphere-upgrade-" + fmt
        for old in BASELINES:
            native = fetch(folder, folder + "-r" + old + ".json")
            verify_native(native, fmt, old, revision)
            expected_keys = {"packsphere-deb", "packsphere-debian13"} if fmt == "deb" else {"packsphere-rpm"}
            require(native["packages"].keys() == expected_keys, "package inputs")
            for key, digest in native["packages"].items():
                require(signed_inputs.setdefault(key, digest) == digest, "inconsistent upgrade inputs")
    packages = {}
    for folder, ext in (("packsphere-deb", "deb"), ("packsphere-debian13", "deb"), ("packsphere-rpm", "rpm")):
        paths = list((root / folder).glob("*." + ext))
        require(
            len(paths) == 1 and paths[0].is_file() and not paths[0].is_symlink() and paths[0].stat().st_size > 0,
            "native package " + folder,
        )
        path = paths[0]
        with path.open("rb") as f:
            packages[str(path.relative_to(root))] = hashlib.file_digest(f, "sha256").hexdigest()
        require(signed_inputs[folder] == packages[str(path.relative_to(root))], "untested payload")
    require(len(set(packages.values())) == 3, "duplicate package payload")
    completion = PRODUCT["completion"](coverage, pair, sha, run)
    output.mkdir()
    for path in files:
        (output / path.name).write_bytes(path.read_bytes())
    summary = dict(
        release=release,
        channel="stable",
        source_sha=sha,
        run_id=run,
        package_sha256=packages,
        python_package_sha256=python_packages,
        coverage=totals,
        evidence_sha256={p.name: v for p, v in files.items()},
        product_checks=coverage,
        product_completion=completion,
        commerce="sandbox",
        ha="virtual",
        production_authorized=False,
    )
    (output / "qualification.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"## PackSphere {release} · stable preparation\n\nCommit `{sha}` · run {run} · {len(files)} verified reports")
    print(
        f"Product checks cover {coverage['objectives']} objectives. "
        f"Reverified {coverage['deferred_verified']} deferred cases in dedicated jobs."
    )
    print(
        f"Product v2 · {completion['earned']}/{completion['total']} points ({completion['percent']}%). "
        "Multi-node VM failover and fencing verified. Stripe simulated. Offline XML only."
    )
    print(f"Combined coverage {totals['percent']:.2f}%. Publication disabled for this build.")
    for name, digest in {**packages, **python_packages}.items():
        print(f"- `{name}` SHA-256 `{digest}`")


if __name__ == "__main__":
    qualify(Path(sys.argv[1]), Path(sys.argv[2]), os.environ["GITHUB_SHA"], os.environ["GITHUB_RUN_ID"])
