"""Create Hack Shield's private Python environment and install AgentDojo.

Run once, with Python 3.12 (the version every data file was built with):  python -X utf8 tools/bootstrap.py
The environment lives in hackshield/.pyenv (git-ignored) and gets what requirements.txt pins; nothing touches the
global Python. tools/run.py then runs every tool with it.
"""
import pathlib
import shutil
import subprocess
import sys
import venv

ROOT = pathlib.Path(__file__).resolve().parents[1]
ENV_DIR = ROOT / ".pyenv"
PY = ENV_DIR / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
WANT = f"{sys.version_info.major}.{sys.version_info.minor}"


def env_version():
    if not PY.exists():
        return None
    out = subprocess.run([str(PY), "-c", "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"],
                         capture_output=True, text=True)
    return out.stdout.strip() or None


def main():
    if sys.version_info < (3, 12):
        sys.exit(f"The tools use Python 3.12 syntax, this is {WANT}. Run it with Python 3.12.")
    if env_version() not in (None, WANT):
        shutil.rmtree(ENV_DIR)  # built with another Python: rebuild it with this one
    if not PY.exists():
        venv.EnvBuilder(with_pip=True).create(ENV_DIR)
    subprocess.run([str(PY), "-m", "pip", "install", "--quiet", "--upgrade", "pip"], check=True)
    subprocess.run([str(PY), "-m", "pip", "install", "--quiet", "-r", str(ROOT / "requirements.txt")], check=True)
    shown = subprocess.run([str(PY), "-m", "pip", "show", "agentdojo"], capture_output=True, text=True, check=True)
    print(shown.stdout.strip())
    print("python:", PY)


if __name__ == "__main__":
    main()
