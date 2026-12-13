"""Run from the development Python environment. Never contacts model providers."""

from pathlib import Path
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
PYTHON = sys.executable
NPM = "npm.cmd" if os.name == "nt" else "npm"


def check(*args, web=False):
    env = os.environ.copy()
    env["PATH"] = str(Path(PYTHON).parent) + os.pathsep + env["PATH"]
    subprocess.run(args, check=True, cwd=ROOT / "web" if web else ROOT, env=env)


if __name__ == "__main__":
    check(PYTHON, "-m", "pytest", "-q", "--cov=src", "--cov-report=term")
    check(PYTHON, "-m", "evaluation.run")
    check(NPM, "run", "build", web=True)
    check(NPM, "test", web=True)
