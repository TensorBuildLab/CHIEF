#!/bin/bash
# Retrieval-utility experiment: serve each local model on one GPU and run the four conditions.
#   chief/eval/run_rag_utility.sh <gpu index> <port> <model dir name> [<model dir name> ...]
# Needs data/chief/rag_utility/retrieved.jsonl (python -m chief.eval.rag_utility index K; index v1_general; retrieve).
B=/srv/data1/liangzhang; R=$B/open-model-exploration; PY=$B/envs/chief/bin/python
GPU=$1; PORT=$2; shift 2
cd $R
while [ ! -f data/chief/rag_utility/retrieve_stats.json ]; do timeout 30 tail -f /dev/null; done
for M in "$@"; do
  NAME=$(echo $M | tr 'A-Z' 'a-z')
  # a share of the GPU only: other users run on the same card
  bash chief/serve/student.sh $B/models/$M $NAME $GPU $PORT --gpu-memory-utilization 0.38 --max-model-len 20000 \
      > runs/rag_serve_$NAME.log 2>&1 &
  SP=$!
  for i in $(seq 1 120); do
    curl -s -m 3 http://127.0.0.1:$PORT/v1/models > /dev/null && break
    kill -0 $SP 2>/dev/null || { echo "$NAME: server exited"; tail -n 5 runs/rag_serve_$NAME.log; break; }
    timeout 10 tail -f /dev/null
  done
  if kill -0 $SP 2>/dev/null; then
    $PY -m chief.eval.rag_utility run --name $NAME --url http://127.0.0.1:$PORT/v1 --model $NAME
    kill $SP; wait $SP 2>/dev/null
  fi
done
$PY -m chief.eval.rag_utility score
