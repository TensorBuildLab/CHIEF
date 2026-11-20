#!/bin/bash
# DeepSeek-V4-Flash (MIT) teacher for CHIEF data generation. Same setup as
# opensource_model_installation_and_management (vLLM, PP=3 on GPUs 0-2), tuned for batch throughput:
# 32k context, 64 concurrent sequences. Listens on 127.0.0.1:8011.
B=/srv/data1/liangzhang
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=0,1,2
export HF_HOME=$B/hf_cache VLLM_CACHE_ROOT=$B/hf_cache/vllm FLASHINFER_WORKSPACE_BASE=$B/hf_cache
export CUDA_HOME=$B/envs/cuda129_home PATH=$B/envs/cuda129_home/bin:$B/envs/vllm/bin:$PATH
exec vllm serve $B/models/DeepSeek-V4-Flash-0731 --served-model-name deepseek-v4-flash \
  --trust-remote-code --pipeline-parallel-size 3 --kv-cache-dtype fp8 --block-size 256 \
  --max-model-len 32768 --gpu-memory-utilization 0.92 --max-num-seqs 256 \
  --tokenizer-mode deepseek_v4 --reasoning-parser deepseek_v4 --enable-auto-tool-choice --tool-call-parser deepseek_v4 \
  --host 127.0.0.1 --port 8011
