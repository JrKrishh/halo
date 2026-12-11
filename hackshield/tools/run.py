"""Run one of Hack Shield's tools with the project's private Python (.pyenv/, if there is one: a virtual
environment with requirements.txt installed), or else with the Python that runs this file.

Usage: python -X utf8 tools/run.py <tool-name> [args...]   e.g.  python -X utf8 tools/run.py inventory
"""
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
PY = ROOT / ".pyenv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
PY = PY if PY.exists() else pathlib.Path(sys.executable)

if __name__ == "__main__":
    tool = ROOT / "tools" / f"{sys.argv[1]}.py"
    sys.exit(subprocess.run([str(PY), "-X", "utf8", str(tool), *sys.argv[2:]]).returncode)
