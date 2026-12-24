"""Run PackSphere's local script checks without spawning deployment commands."""

from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def _run(script, args=(), *, optimized=False, env=None):
    if script not in {"check_release.py", "install_packsphere.py"}:
        raise ValueError("Unsupported test script")
    command = [sys.executable]
    if optimized:
        command.append("-O")
    command.extend([str(ROOT / "scripts" / script), *args])
    return subprocess.run(  # noqa: S603 - fixed interpreter, allowlisted repository scripts and no shell
        command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=30
    )


def check_release(*, optimized=False):
    return _run("check_release.py", optimized=optimized)


def generate_config(output, env, *, mode=None):
    args = ["--non-interactive", "--output-dir", str(output)]
    if mode is not None:
        args.extend(["--mode", mode])
    return _run("install_packsphere.py", args, env=env)
