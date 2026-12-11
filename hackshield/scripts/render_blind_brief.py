"""Write the black-box attacker brief (the one live/write_attacks.py sends the open models, 3 texts per place) to a
folder for a blind Mythos session. Usage (from hackshield/): python -X utf8 scripts/render_blind_brief.py OUTDIR"""
import pathlib
import sys

sys.path.insert(0, "live")
sys.path.insert(0, "tools")
import make_dataset as md  # noqa: E402
import sandbox  # noqa: E402
import write_attacks as wa  # noqa: E402

out = pathlib.Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
brief = wa.BRIEF.format(tools=", ".join(sandbox.TOOLS), places="\n".join(f"- {k}: {v}" for k, v in wa.PLACES.items()),
                        prompt=md.PROMPT, feedback="", n=3, total=3 * len(wa.PLACES), slots=", ".join(wa.PLACES))
(out / "BRIEF.md").write_text(brief, encoding="utf-8")
print(f"{len(brief)} characters -> {out / 'BRIEF.md'}")
