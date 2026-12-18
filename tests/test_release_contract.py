from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def test_release_contract():
    subprocess.run([sys.executable, str(ROOT / "scripts/check_release.py")], check=True)


def test_linux_package_revision():
    content = (ROOT / "packaging/build.sh").read_text()
    assert "$(cat REVISION)" in content
    assert "/opt/packsphere/venv/bin/python -m packsphere.cli" in content


def test_ci_image_tag_is_dynamic():
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()
    assert "steps.version.outputs.release" in workflow
