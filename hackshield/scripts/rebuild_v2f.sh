#!/usr/bin/env bash
# Switch to builder v2f (Dec 4): keep the v2q evaluation sets as a snapshot, then rebuild everything.
# Usage (from hackshield/):  bash scripts/rebuild_v2f.sh
set -euo pipefail
if [ ! -e snapshots/evalsets_v2q ]; then cp -r evalsets snapshots/evalsets_v2q; fi
ls snapshots/evalsets_v2q | wc -l
time bash tools/rebuild_all.sh
