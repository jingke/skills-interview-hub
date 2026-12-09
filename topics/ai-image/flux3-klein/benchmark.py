#!/usr/bin/env python3
"""FLUX 3 Klein 在 M1 Pro 16GB 上的耗时/画质对比测试

四组测试：
  A. 文生图 512×512 / 8 步
  B. 文生图 768×768 / 12 步
  C. 图生图 0.25MP（512px）/ 8 步
  D. 图生图 0.5MP（724px）/ 8 步

每组串行提交，避免并发导致内存竞争；记录排队、采样、总耗时。
"""
import json
import time
import urllib.request
import uuid

SERVER = "http://127.0.0.1:8188"
PROMPT = "A red fox standing in fresh snow at sunrise, cinematic photography, detailed fur, warm golden light, shallow depth of field"
INSTRUCTION = "In <ref_image_0>, keep the same red fox standing in snow, but change the sky to a starry night with green aurora borealis, moonlight lighting on the fox fur"

BASE_NODES = {
    "1": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": "flux3_image_klein_sd-Q4_K_M.gguf"}},
    "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_4b_int8_convrot.safetensors", "type": "flux3", "device": "default"}},
    "3": {"class_type": "VAELoader", "inputs": {"vae_name": "flux2-vae.safetensors"}},
    "8": {"class_type": "VAEDecode", "inputs": {"samples": ["7", 0], "vae": ["3", 0]}},
}


def t2i_prompt(w, h, steps, prefix):
    p = dict(BASE_NODES)
    p["4"] = {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": PROMPT}}
    p["5"] = {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": ""}}
    p["6"] = {"class_type": "EmptyFlux2LatentImage", "inputs": {"width": w, "height": h, "batch_size": 1}}
    p["7"] = {"class_type": "KSampler", "inputs": {
        "model": ["1", 0], "seed": 20261207, "steps": steps, "cfg": 1.0,
        "sampler_name": "euler", "scheduler": "simple",
        "positive": ["4", 0], "negative": ["5", 0], "latent_image": ["6", 0], "denoise": 1.0}}
    p["9"] = {"class_type": "SaveImage", "inputs": {"images": ["8", 0], "filename_prefix": prefix}}
    return p


def i2i_prompt(megapixels, steps, prefix):
    p = dict(BASE_NODES)
    p["11"] = {"class_type": "LoadImage", "inputs": {"image": "fox_ref.png"}}
    p["4"] = {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": INSTRUCTION}}
    p["17"] = {"class_type": "ReferenceMultiLatent", "inputs": {
        "positive": ["4", 0], "resolution": "resize",
        "resolution.megapixels": megapixels, "vae": ["3", 0], "images.image0": ["11", 0]}}
    p["7"] = {"class_type": "KSampler", "inputs": {
        "model": ["1", 0], "seed": 20261207, "steps": steps, "cfg": 1.0,
        "sampler_name": "euler", "scheduler": "simple",
        "positive": ["17", 0], "negative": ["17", 1],
        "latent_image": ["17", 2], "denoise": 1.0}}
    p["9"] = {"class_type": "SaveImage", "inputs": {"images": ["8", 0], "filename_prefix": prefix}}
    return p


TASKS = [
    ("A-文生图-512x512-8步", t2i_prompt(512, 512, 8, "bench_A_t2i_512")),
    ("B-文生图-768x768-12步", t2i_prompt(768, 768, 12, "bench_B_t2i_768")),
    ("C-图生图-0.25MP-8步", i2i_prompt(0.25, 8, "bench_C_i2i_025")),
    ("D-图生图-0.5MP-8步", i2i_prompt(0.5, 8, "bench_D_i2i_05")),
]

results = []
for name, prompt in TASKS:
    data = json.dumps({"prompt": prompt, "client_id": str(uuid.uuid4())}).encode()
    req = urllib.request.Request(f"{SERVER}/prompt", data=data, headers={"Content-Type": "application/json"})
    t0 = time.time()
    try:
        r = json.load(urllib.request.urlopen(req, timeout=20))
    except urllib.error.HTTPError as e:
        print(f"[{name}] 提交失败: {e.code} {e.read().decode()[:500]}", flush=True)
        continue
    pid = r["prompt_id"]
    print(f"[{name}] 已提交 pid={pid}, errors={r.get('node_errors')}", flush=True)

    # 轮询完成
    image = None
    for _ in range(150):  # 最长 25 分钟
        try:
            history = json.load(urllib.request.urlopen(f"{SERVER}/history/{pid}", timeout=5))
        except Exception:
            history = {}
        if pid in history:
            entry = history[pid]
            status = entry.get("status", {}).get("status_str")
            elapsed = time.time() - t0
            if status == "success":
                images = [img["filename"] for node in entry.get("outputs", {}).values() for img in node.get("images", [])]
                image = images[0] if images else None
            print(f"[{name}] 完成 status={status} 耗时={elapsed:.1f}s image={image}", flush=True)
            results.append({"name": name, "status": status, "elapsed": round(elapsed, 1), "image": image})
            break
        time.sleep(10)
    else:
        print(f"[{name}] 超时", flush=True)
        results.append({"name": name, "status": "timeout", "elapsed": None, "image": None})

print("\n=== 汇总 ===", flush=True)
for r in results:
    print(f"{r['name']}: {r['status']} | {r['elapsed']}s | {r['image']}", flush=True)
with open("bench_results.json", "w") as f:
    json.dump(results, f, ensure_ascii=False, indent=2)
