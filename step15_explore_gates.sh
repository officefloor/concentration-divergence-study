#!/usr/bin/env bash
#
# Step 15 — EXPLORATORY, POST HOC: the constant on length against both call gates.
#
#   ./step15_explore_gates.sh
#
# Step 13 pairs the constant on length (26 lines or more, chosen on the MLCQ explore half) with
# one form by the registered rule, length x [internal call >= 1]. On the explore half that gate
# and the gate on any call read alike; on the confirm half the any-call gate is the better of
# the two. scripts/exploratory_gates.py reads the constant against each, and the two gates
# against each other, on both halves with the paired bootstrap, over the repositories and with
# the cutoff of the latest results/exploratory/livewidth.*.json, and fails unless it reproduces
# that file's own estimate against the internal-call gate. Writes
# results/exploratory/gates.<utc>.json. No fetching: a reader over the records, ~5 minutes.
# Post hoc (see step 9); made after the paper's second version, on a reader's question.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONUNBUFFERED=1

PY=".venv/bin/python"
[ -x "$PY" ] || { echo "ERROR: $PY not found — run ./step1_setup.sh first"; exit 1; }
[ -f results/analysis.json ] || { echo "ERROR: no results/analysis.json — the exploration follows the confirmatory analysis (./step8_analyse.sh)"; exit 1; }
ls results/exploratory/livewidth.*.json >/dev/null 2>&1 || { echo "ERROR: no results/exploratory/livewidth.*.json — this reads step 13's cutoff (./step13_explore_livewidth.sh)"; exit 1; }

echo "=== STEP 15 (exploratory): the constant against both call gates ==="
"$PY" scripts/exploratory_gates.py "$@"
./record_hashes.sh
echo
echo "=== STEP 15 complete. Commit analysis-hashes.txt. ==="
