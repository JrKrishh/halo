"""Run scan_key_values.py with the HF token from the hf CLI's store added (it is not in the environment), never printing
it. Usage (from the project root): python -X utf8 scripts/keyscan_with_hf.py <folder>"""
import os
import subprocess
import sys

from huggingface_hub import get_token

env = dict(os.environ)
env["HF_TOKEN"] = get_token() or ""
sys.exit(subprocess.call([sys.executable, "-I", "-X", "utf8", "scripts/scan_key_values.py", sys.argv[1]], env=env))
