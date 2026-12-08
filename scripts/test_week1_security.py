"""Legacy security regression entry point. Runs on the isolated test database, not the live REST API."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]

if __name__ == "__main__":
    subprocess.run([
        "docker", "compose", "run", "--rm", "--no-deps", "-T",
        "-v", f"{ROOT}:/work:ro", "-w", "/work",
        "--entrypoint", "python", "backend",
        "/work/scripts/run_pharma_safe_regression.py", "--week1-security",
    ], cwd=ROOT, check=True)
