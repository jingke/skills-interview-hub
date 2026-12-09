# FLUX 3 Klein 本地部署与图生图

> 环境：Apple M1 Pro / 16GB 统一内存，macOS 26.6，ComfyUI 0.47.0 + MPS 后端。
> 状态：已完成部署与验证（2026-12-07）。

## 文件索引

| 文件 | 内容 |
|---|---|
| [`workflow.md`](workflow.md) | 完整部署文档：环境搭建、模型下载、API 调用、踩坑记录 |
| [`benchmark.md`](benchmark.md) | 16GB 机器上的耗时与画质对比报告 |
| [`start.sh`](start.sh) | 服务启动脚本（MPS + fp32 VAE 正确参数） |
| [`image_to_image.py`](image_to_image.py) | 图生图调用脚本，命令行传参考图与指令 |
| [`benchmark.py`](benchmark.py) | 多档耗时对比测试脚本 |

## 关键结论

- **可用配置**：GGUF Q4_K_M 主模型（3.1GB）+ 官方 int8 convrot 文本编码器（4.5GB）+ fp32 VAE；int8 主模型在 16GB 机器上会卡死。
- **图生图核心参数**：参考图插槽 `images.image0`，动态组合 `resolution="resize"` + `resolution.megapixels=0.25`，提示词用 `<ref_image_0>` 指代参考图。
- **耗时**：512px / 8 步约 150 秒；720px / 8 步约 250 秒。连续执行需每组之间重启服务释放内存。
- **画质**：720px 在毛发、雪地颗粒、极光层次上明显优于 512px，是画质与耗时的平衡点。

## 复用方式

```bash
# 启动服务（需先安装 ComfyUI 与模型，详见 workflow.md）
./start.sh

# 图生图
.venv/bin/python image_to_image.py input/ref.png "In <ref_image_0>, ..." output_prefix
```

## 面试关联

- 本地大模型推理的内存优化：量化（int8 / GGUF Q4）、CPU/GPU 卸载、精度选择（fp16 vs fp32）。
- Apple Silicon 统一内存架构下 MPS 后端的数值精度问题（fp16 下 VAE 解码产生 NaN）。
- 扩散模型采样参数：步数、CFG、采样器（euler / er_sde）对生成质量与速度的影响。
