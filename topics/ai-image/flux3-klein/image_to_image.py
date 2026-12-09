#!/usr/bin/env python3
"""FLUX 3 Image Klein 图生图（image-to-image）调用示例

用法：
    .venv/bin/python flux3_i2i.py <参考图路径> <编辑指令> [输出前缀]

示例：
    .venv/bin/python flux3_i2i.py input/fox_ref.png \
      "In <ref_image_0>, change the sky to aurora borealis" fox_aurora

前提：ComfyUI 服务已通过 ./start_flux3.sh 启动。
关键参数：
  - ReferenceMultiLatent 节点：
      resolution="resize" + "resolution.megapixels" 必须为 0.25（512px），
      1.0（1024px）在 M1 Pro 上约 62 秒/步，无法实用。
  - KSampler: steps=8, cfg=1.0, sampler=euler（蒸馏版固定 cfg=1）
  - 提示词必须用 <ref_image_0> 指代参考图，描述"结果"而非"改动"。
"""
import json
import sys
import urllib.request
import uuid

SERVER = "http://127.0.0.1:8188"
ref_image = sys.argv[1] if len(sys.argv) > 1 else "fox_ref.png"
instruction = sys.argv[2] if len(sys.argv) > 2 else "In <ref_image_0>, change the sky to a starry night with green aurora"
prefix = sys.argv[3] if len(sys.argv) > 3 else "flux3_i2i"

prompt = {
    "1": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": "flux3_image_klein_sd-Q4_K_M.gguf"}},
    "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_4b_int8_convrot.safetensors", "type": "flux3", "device": "default"}},
    "3": {"class_type": "VAELoader", "inputs": {"vae_name": "flux2-vae.safetensors"}},
    "11": {"class_type": "LoadImage", "inputs": {"image": ref_image}},
    "4": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": instruction}},
    "17": {"class_type": "ReferenceMultiLatent", "inputs": {
        "positive": ["4", 0],
        "resolution": "resize",
        "resolution.megapixels": 0.25,
        "vae": ["3", 0],
        "images.image0": ["11", 0],
    }},
    "7": {"class_type": "KSampler", "inputs": {
        "model": ["1", 0], "seed": 777, "steps": 8, "cfg": 1.0,
        "sampler_name": "euler", "scheduler": "simple",
        "positive": ["17", 0], "negative": ["17", 1],
        "latent_image": ["17", 2], "denoise": 1.0,
    }},
    "8": {"class_type": "VAEDecode", "inputs": {"samples": ["7", 0], "vae": ["3", 0]}},
    "9": {"class_type": "SaveImage", "inputs": {"images": ["8", 0], "filename_prefix": prefix}},
}

data = json.dumps({"prompt": prompt, "client_id": str(uuid.uuid4())}).encode()
req = urllib.request.Request(f"{SERVER}/prompt", data=data, headers={"Content-Type": "application/json"})
try:
    result = json.load(urllib.request.urlopen(req, timeout=20))
except urllib.error.HTTPError as e:
    print("提交失败:", e.code, e.read().decode()[:1500])
    sys.exit(1)

prompt_id = result["prompt_id"]
print(f"已提交: {prompt_id}")

# 轮询等待完成
import time
for _ in range(60):
    try:
        history = json.load(urllib.request.urlopen(f"{SERVER}/history/{prompt_id}", timeout=5))
    except Exception:
        history = {}
    if prompt_id in history:
        entry = history[prompt_id]
        if entry.get("status", {}).get("status_str") == "success":
            images = [img["filename"] for node in entry.get("outputs", {}).values() for img in node.get("images", [])]
            print("完成:", images)
            break
        print("失败:", entry.get("status"))
        sys.exit(1)
    time.sleep(10)
else:
    print("超时：请手动检查 http://127.0.0.1:8188")
