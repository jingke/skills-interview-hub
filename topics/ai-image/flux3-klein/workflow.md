# FLUX 3 Image Klein 图生图工作流

> macOS Apple Silicon 本地部署与调用指南。基于 M1 Pro / 16GB 实测通过，文生图与图生图均已验证。

---

## 1. 方案概述

### 1.1 环境

| 项目 | 版本 / 配置 |
|---|---|
| 硬件 | Apple M1 Pro，16GB 统一内存，arm64 |
| 系统 | macOS 26.6 |
| Python | 3.12.15（uv 管理的隔离 venv） |
| PyTorch | 2.15.0（MPS 后端，`PYTORCH_ENABLE_MPS_FALLBACK=1`） |
| ComfyUI | 0.47.0（需 ≥ 0.41.0 才支持 FLUX 3 模板） |
| 自定义节点 | ComfyUI-GGUF（`UnetLoaderGGUF`） |

### 1.2 三个关键取舍

官方默认方案在 16GB 机器上不可用，做了以下调整：

| 组件 | 官方默认 | 本方案 | 原因 |
|---|---|---|---|
| 主模型 | int8 safetensors（5.4GB） | **GGUF Q4_K_M（3.1GB）** | int8 加载后系统空闲内存仅 72MB，采样卡死在 0/12 |
| 文本编码器 | 官方 int8 convrot（4.5GB） | 保持不变 | 通用 Qwen3-VL GGUF 缺 convrot 结构，形状不匹配 |
| VAE 精度 | fp16 | **fp32**（`--fp32-vae`） | MPS 下 fp16 解码产生 NaN，输出全黑图 |

总模型占用约 7.9GB，为采样留出约 8GB 内存。

---

## 2. 目录结构

```
ComfyUI/
├── start_flux3.sh                    # 启动脚本（正确参数）
├── flux3_i2i.py                      # 图生图调用脚本
├── .venv/                            # Python 3.12 隔离环境
├── custom_nodes/ComfyUI-GGUF/        # GGUF 加载节点
├── models/
│   ├── diffusion_models/
│   │   └── flux3_image_klein_sd-Q4_K_M.gguf     # 3.1GB 主模型
│   ├── text_encoders/
│   │   └── qwen3vl_4b_int8_convrot.safetensors  # 4.5GB 编码器
│   └── vae/
│       └── flux2-vae.safetensors                 # 321MB
├── input/
│   └── fox_ref.png                   # 测试参考图
├── output/                           # 生成结果
└── user/default/workflows/           # 官方工作流模板
```

---

## 3. 环境搭建

### 3.1 Python 与 ComfyUI

```bash
# 安装 Python 3.12 并克隆 ComfyUI
uv python install 3.12
git clone https://github.com/comfyanonymous/ComfyUI.git
cd ComfyUI

# 创建隔离环境并安装依赖
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python torch torchvision \
  --index-url https://download.pytorch.org/whl/cpu
uv pip install --python .venv/bin/python -r requirements.txt

# 验证 MPS 后端
.venv/bin/python -c "import torch; print(torch.backends.mps.is_available())"
# 应输出 True
```

### 3.2 模型下载

官方仓库 `black-forest-labs/flux-3-image-klein-comfy` 是 gated（需 HuggingFace 登录并同意许可），无 token 时直链返回 403。使用非 gated 镜像 `ml-resources/flux-3-image-klein-comfy`。

```bash
cd ComfyUI/models
BASE='https://hf-mirror.com/ml-resources/flux-3-image-klein-comfy/resolve/main'

# 文本编码器（官方 int8，必须带 convrot）
curl -L -C - -o text_encoders/qwen3vl_4b_int8_convrot.safetensors \
  "$BASE/text_encoders/qwen3vl_4b_int8_convrot.safetensors"

# VAE
curl -L -C - -o vae/flux2-vae.safetensors \
  "$BASE/vae/flux2-vae.safetensors"

# 主模型（GGUF Q4_K_M，来自非 gated 的 realrebelai 仓库）
curl -L -C - -o diffusion_models/flux3_image_klein_sd-Q4_K_M.gguf \
  'https://hf-mirror.com/realrebelai/FLUX-3-Image-Klein_GGUFs/resolve/main/DISTILLED/flux3_image_klein_sd-Q4_K_M.gguf'
```

> **不要下载** `qwen3.5_9b_flux3_prompt_upsampler_*`（6.7–9.8GB），16GB 机器无法加载。API 调用时跳过 upsampler 节点即可。

### 3.3 安装 GGUF 节点

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/city96/ComfyUI-GGUF.git
uv pip install --python ../.venv/bin/python -r ComfyUI-GGUF/requirements.txt
```

---

## 4. 启动服务

```bash
cd ComfyUI
./start_flux3.sh
```

脚本内容：

```bash
#!/bin/zsh
cd "$(dirname "$0")" || exit 1
export PYTORCH_ENABLE_MPS_FALLBACK=1
exec .venv/bin/python main.py \
  --listen 127.0.0.1 \
  --port 8188 \
  --fp32-vae \
  --disable-auto-launch
```

服务地址：http://127.0.0.1:8188

---

## 5. 图生图调用

### 5.1 快速使用

```bash
cd ComfyUI
.venv/bin/python flux3_i2i.py \
  input/fox_ref.png \
  "In <ref_image_0>, change the sky to a starry night with green aurora" \
  my_output
```

脚本自动提交任务并轮询结果，图片输出到 `output/my_output_00001_.png`。

### 5.2 API 请求结构

完整的 prompt 节点链：

```
LoadImage → ReferenceMultiLatent ← CLIPTextEncode ← CLIPLoader
                ↓ (positive / negative / latent)
UnetLoaderGGUF → KSampler → VAEDecode → SaveImage
                     ↑
                  VAELoader
```

关键节点定义：

```python
{
  "1": {"class_type": "UnetLoaderGGUF",
        "inputs": {"unet_name": "flux3_image_klein_sd-Q4_K_M.gguf"}},
  "2": {"class_type": "CLIPLoader",
        "inputs": {"clip_name": "qwen3vl_4b_int8_convrot.safetensors",
                   "type": "flux3", "device": "default"}},
  "3": {"class_type": "VAELoader",
        "inputs": {"vae_name": "flux2-vae.safetensors"}},
  "11": {"class_type": "LoadImage",
         "inputs": {"image": "fox_ref.png"}},
  "4": {"class_type": "CLIPTextEncode",
        "inputs": {"clip": ["2", 0], "text": "<编辑指令>"}},
  "17": {"class_type": "ReferenceMultiLatent",
         "inputs": {
             "positive": ["4", 0],
             "resolution": "resize",
             "resolution.megapixels": 0.25,
             "vae": ["3", 0],
             "images.image0": ["11", 0]
         }},
  "7": {"class_type": "KSampler",
        "inputs": {"model": ["1", 0], "seed": 777,
                   "steps": 8, "cfg": 1.0,
                   "sampler_name": "euler", "scheduler": "simple",
                   "positive": ["17", 0], "negative": ["17", 1],
                   "latent_image": ["17", 2], "denoise": 1.0}},
  "8": {"class_type": "VAEDecode",
        "inputs": {"samples": ["7", 0], "vae": ["3", 0]}},
  "9": {"class_type": "SaveImage",
        "inputs": {"images": ["8", 0], "filename_prefix": "flux3_i2i"}}
}
```

**三个易错参数**（均已验证）：

| 参数 | 正确写法 | 错误写法 |
|---|---|---|
| 参考图输入 | `images.image0` | `image` / `image_1` |
| 动态组合 | `resolution="resize"` + `resolution.megapixels=0.25`（两个字段） | `{"key":"resize","inputs":{...}}` |
| CFG | 固定 `1.0`（蒸馏版无引导） | `3.5`（完整版才用） |

### 5.3 提示词写法

FLUX 3 图生图要求**描述结果，而非描述改动**：

- 正确：`In <ref_image_0>, keep the red fox, change the sky to green aurora borealis under moonlight`
- 效果差：`change the sky of this image`

参考图用 `<ref_image_0>` 指代，多张参考图依次为 `<ref_image_1>` 等。

---

## 6. GUI 操作

浏览器打开 http://127.0.0.1:8188 ，加载工作流模板：

- 图生图：`user/default/workflows/flux3_klein_int8_i2i.json`
- 文生图：`user/default/workflows/flux3_klein_int8_t2i.json`

**在 16GB 机器上的注意事项：**

1. 模板默认加载 6.7GB 提示词上采样器，需关闭 `enable_prompt_upsampler`。
2. 模板默认参考图按 1MP 处理，需将 `ReferenceMultiLatent` 的 megapixels 调至 0.25。
3. 模型节点默认选 int8 safetensors，需手动切换为 GGUF 文件。

---

## 7. 性能参考（M1 Pro / 16GB）

| 任务 | 设置 | 耗时 |
|---|---|---|
| 文生图 | 512×512 / 8 步 | 约 74 秒（~9s/步） |
| 文生图 | 768×768 / 12 步 | 约 193 秒（~16s/步） |
| 图生图 | 0.25MP 参考图 / 8 步 | 约 130 秒（~15s/步） |
| 图生图 | 1MP 参考图 / 12 步 | ~62s/步，不实用 |

中断当前任务：`curl -X POST http://127.0.0.1:8188/interrupt`

---

## 8. 踩坑记录

1. **int8 主模型跑不动**：5.4GB 主模型 + 4.5GB 编码器加载后，系统空闲内存仅 72MB，采样卡在 0/12 严重换页。换 GGUF Q4 后解决。
2. **通用 Qwen3-VL GGUF 不兼容**：unsloth 的 `Qwen3-VL-4B-Instruct-Q4_K_M.gguf` 缺 convrot 结构，报错 `linear(): input and weight.T shapes cannot be multiplied (25x2560 and 20480x3072)`。编码器必须用官方 `qwen3vl_4b_int8_convrot.safetensors`。
3. **MPS + fp16 出黑图**：`--force-fp16` 下 VAE 解码产生 NaN，输出 2.8KB 全黑 PNG，日志有 `invalid value encountered in cast`。改用 `--fp32-vae` 后正常。
4. **官方仓库 gated**：无 HF token 时 hf-mirror 直链返回 403，改用 `ml-resources` 镜像。
5. **内置模板默认参数不可用**：upsampler 6.7GB + 1MP 参考图，在 16GB 机器上必须调整。

---

## 9. 许可说明

FLUX 3 Image Klein 采用 **FLUX Kommunity License**：年收入低于 500 万美元的个人与企业可免费商用，权重下载后无需 API 密钥、不按张计费。商业使用前请阅读仓库内 `LICENSE.md` 确认条款。

---

## 10. 验证结果

- 文生图：`output/flux3_fp32vae_test_00001_.png` — 红狐雪景，毛发与光影正常。
- 图生图：`output/flux3_i2i_fast_00001_.png` — 红狐主体完整保留，天空成功改为绿色极光夜景。

两套流程均在 M1 Pro / 16GB 上验证通过。
