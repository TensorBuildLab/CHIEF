#!/bin/bash
# Serve one small model on one GPU for evaluation / sampling.
#   chief/serve/student.sh <model dir> <served name> <gpu index> <port> [extra vllm args]
B=/srv/data1/liangzhang
M=$1; NAME=$2; GPU=$3; PORT=$4; shift 4
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=$GPU
export HF_HOME=$B/hf_cache VLLM_CACHE_ROOT=$B/hf_cache/vllm FLASHINFER_WORKSPACE_BASE=$B/hf_cache
export CUDA_HOME=$B/envs/cuda129_home PATH=$B/envs/cuda129_home/bin:$B/envs/vllm/bin:$PATH
exec vllm serve $M --served-model-name $NAME --max-model-len 40960 --gpu-memory-utilization 0.90 \
  --max-num-seqs 256 --enable-prefix-caching --reasoning-parser qwen3 --enable-auto-tool-choice \
  --tool-call-parser qwen3_coder --limit-mm-per-prompt '{"image":0,"video":0}' --host 127.0.0.1 --port $PORT "$@"
