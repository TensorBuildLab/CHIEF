#!/usr/bin/env bash
# Full CHIEF "papers" pipeline (resumable; every stage skips finished work).
#   nohup bash chief/collect/run_papers.sh > data/chief/raw/papers/run_full.out 2>&1 &
# Stage 2 waits for the keyless OpenAlex daily budget to reset (WAIT_UNTIL=<epoch seconds>;
# or export OPENALEX_API_KEY to use a key).
set -u
PY=/srv/data1/liangzhang/envs/chief/bin/python
cd "$(dirname "$0")"
echo "== stage 1: full fetch of the selected topic-harvest candidates $(date -u)"
$PY papers.py fetch --workers 24
$PY papers.py extract --workers 32
$PY papers.py stats > /dev/null
echo "== stage 2: gap-filling OpenAlex searches after budget reset (until ${WAIT_UNTIL:-now}) $(date -u)"
if [ -n "${WAIT_UNTIL:-}" ]; then s=$(( WAIT_UNTIL - $(date +%s) )); [ $s -gt 0 ] && sleep $s; fi
for day in 1 2 3; do
  $PY papers.py harvest --only s_ && break
  echo "budget exhausted, waiting 24h ($day)"; sleep 86400
done
$PY papers.py score
$PY papers.py fetch --workers 24
$PY papers.py extract --workers 32
$PY papers.py stats > /dev/null
echo "== done $(date -u)"
