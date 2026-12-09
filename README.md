# Skills & Interview Hub

多技能知识储备与面试准备仓库。目标是按主题持续积累技术笔记、实战记录与面试题，覆盖 DevOps、编程语言、敏捷方法论与 AI 应用等方向。

## 组织方式

```
.
├── topics/                  # 按技能/领域组织的知识笔记
│   ├── devops/              # Kubernetes, Docker, Helm ...
│   ├── language/            # Java, Golang ...
│   ├── agile/               # Scrum Master, SAFe, Agile ...
│   └── ai-image/            # AI 图像生成
│       └── flux3-klein/     # FLUX 3 Klein 本地部署与图生图（已入库）
├── interview/               # 面试准备：题库、答案、行为面（STAR）、系统设计
├── progress/                # 学习进度、复习计划、掌握度矩阵
└── _templates/              # 新增主题/笔记/面试题的模板
```

## 已收录主题

| 主题 | 路径 | 状态 |
|---|---|---|
| FLUX 3 Klein 本地部署与图生图 | [`topics/ai-image/flux3-klein/`](topics/ai-image/flux3-klein/) | 已完成（含部署文档、基准测试、可复用脚本） |

## 如何新增一个主题

1. 在 `topics/` 下按领域建立子目录，例如 `topics/devops/kubernetes/`。
2. 复制 `_templates/topic.md` 作为该主题的 `README.md`，填写概述、资源、笔记索引。
3. 笔记文件按知识点命名，中文或英文均可，保持同一主题内风格一致。
4. 面试题放入 `interview/` 对应子目录，使用 `_templates/interview-q.md` 模板。
5. 在本文件「已收录主题」表格中追加一行。
6. 更新 `progress/skill-matrix.md` 中的掌握度。

## 约定

- **只提交文本与脚本**：模型权重、虚拟环境、缓存、二进制大文件一律不入库（见 `.gitignore`）。
- **脚本与文档同目录**：某个主题的启动脚本、调用示例、基准脚本与其文档放在一起，便于复用。
- **记录实测数据**：性能、耗时、画质等结论附测试条件（硬件、参数、日期），避免过期数据误导。
- **提交粒度**：一个主题一次提交，提交信息格式 `主题名: 变更摘要`。

## 仓库来源

首个主题「FLUX 3 Klein」来自 2026-12 在 Apple M1 Pro / 16GB 上的本地部署实践，包含从环境搭建到图生图验证的完整记录。
