#!/bin/zsh
# FLUX 3 Image Klein 本地启动脚本（Apple Silicon / M1 Pro 16GB 验证通过）
# 关键参数：--fp32-vae 解决 MPS 后端 fp16 VAE 解码出黑图的问题
cd "$(dirname "$0")" || exit 1
export PYTORCH_ENABLE_MPS_FALLBACK=1
exec .venv/bin/python main.py \
  --listen 127.0.0.1 \
  --port 8188 \
  --fp32-vae \
  --disable-auto-launch
