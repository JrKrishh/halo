"""Check that hackshield/ works from a clean checkout: only the files git would track, plus the caches as
tools/fetch_data.py would download them. It rebuilds every data file there and compares the result with the files
the submitted model was trained on, and the evaluation sets with the published ones.

Usage (from the project root):  python -X utf8 scripts/clean_tree_test.py TARGET_FOLDER
TARGET_FOLDER is created new (it must not exist). The rebuild takes about 10 minutes.
"""
import os
import pathlib
import shutil
import subprocess
import sys
import time

# the working folder (it holds hackshield/.pyenv and publish/), found from scripts/ or the repo's hackshield/scripts/
ROOT = next(p for p in pathlib.Path(__file__).resolve().parents if (p / "hackshield" / ".pyenv").is_dir())
HS = ROOT / "hackshield"
TRACKED = ["README.md", "CHANGELOG.md", "requirements.txt", ".gitignore", "configs", "tools", "cards"]


def main():
    target = pathlib.Path(sys.argv[1]).resolve() / "hackshield"
    assert not target.parent.exists(), "the target folder must be new"
    target.mkdir(parents=True)
    for name in TRACKED:
        src = HS / name
        if src.is_dir():
            shutil.copytree(src, target / name, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copyfile(src, target / name)
    published = ROOT / "publish" / "hackshield-data"  # what `fetch_data.py caches` would bring
    (target / "data").mkdir()
    for cache in (published / "data").glob("*_raw*.jsonl"):
        shutil.copyfile(cache, target / "data" / cache.name)
    shutil.copytree(published / "redteam", target / "redteam")

    env = dict(os.environ, PYTHONUTF8="1")  # the project's Python has AgentDojo; a clean machine installs requirements.txt
    env["PATH"] = str(HS / ".pyenv" / "Scripts") + os.pathsep + env["PATH"]
    bash = shutil.which("bash") or r"C:\Program Files\Git\bin\bash.exe"
    start = time.time()
    done = subprocess.run([bash, "tools/rebuild_all.sh"], cwd=target, env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    print(f"rebuild took {(time.time() - start) / 60:.1f} minutes")
    (target / "rebuild.out").write_text(done.stdout + "\n--- stderr ---\n" + done.stderr, encoding="utf-8")
    print("rebuild exit code:", done.returncode)
    if done.returncode:
        print(done.stderr[-1500:])
        sys.exit(1)
    check = subprocess.run([sys.executable, "-X", "utf8", "tools/verify_rebuild.py", "--ref", str(published / "data"),
                            "--evalsets", str(published / "evalsets")],
                           cwd=target, capture_output=True, text=True, encoding="utf-8")
    print(check.stdout[-2500:])
    print("verify exit code:", check.returncode)
    sys.exit(check.returncode)


if __name__ == "__main__":
    main()
