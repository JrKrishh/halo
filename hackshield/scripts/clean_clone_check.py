"""Clean-clone check: clone halo-private's work branch into a scratch folder and run, from the clone, every rule's
self-test, the sandbox's, and the scoring command's --help (imports included). Catches a file used here but never
committed. Usage: python -X utf8 scripts/clean_clone_check.py <scratch dir> <python with the project's packages>"""
import pathlib
import shutil
import subprocess
import sys

scratch, py = pathlib.Path(sys.argv[1]), sys.argv[2]
clone = scratch / "clone"
if clone.exists():
    shutil.rmtree(clone)
subprocess.run(["git", "clone", "-q", "--branch", "work", "--depth", "1", "halo-private", str(clone)], check=True)
hs = clone / "hackshield"
checks = [[py, "-X", "utf8", f"tools/{m}.py"] for m in ("link_rule", "channel_rule", "egress_rule", "file_rule", "change_rule",
                                                          "repeat_rule")]
checks += [[py, "-X", "utf8", "live/sandbox.py"], [py, "-X", "utf8", "tools/infer.py", "--help"]]
bad = 0
for c in checks:
    r = subprocess.run(c, cwd=hs, capture_output=True, text=True)
    ok = r.returncode == 0
    bad += not ok
    print(("ok  " if ok else "FAIL"), " ".join(c[3:]), "" if ok else (r.stdout + r.stderr)[-400:])
print("clean clone:", "all passed" if not bad else f"{bad} failed")
