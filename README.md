# Research Collaboration

**从已有代码、测试和近期论文中提炼博士科研贡献，选出能验证机制的应用场景，再写出有证据支撑的论文大纲。**

Codex／GPT 检索最接近的工作，核对代码、实验日志和引用，界定论文可以主张什么。Antigravity 评估方案是否服务博士研究主线，判断哪些实验值得投入，再组织逐节大纲。双方用同一份证据交接，从选题、实验设计一直核查到论文表述。

## 快速开始

1. 将整个 `research-collaboration` 目录放入**科研仓库**的 `.agents/skills/`。如果你从 GitHub 下载源码包，解压后将包含 `SKILL.md` 的目录命名为 `research-collaboration`。安装后应能找到 `.agents/skills/research-collaboration/SKILL.md`。[Codex 技能发现](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills) · [Antigravity 技能发现](https://antigravity.google/docs/skills/#skills-by-surface)
2. 在该科研仓库打开客户端。Codex 使用 `$research-collaboration`，Antigravity 使用 `/research-collaboration`。切换到可访问论文和工件的环境，提供博士研究主线、已有材料及本轮可用的时间与计算预算。
3. 把下面的提示词粘贴在 Skill 名称后。代码目录、实验日志和投稿方向都可以按项目补充。

> 我的博士研究主线是分布式存储的小读尾延迟。请基于当前代码、已有测试和实验日志，对照 2026 年以来的顶刊顶会论文及有可核验工件的工作。找出最值得追的贡献，比较候选场景，给出实验保留或删减的理由，最后交付逐节论文大纲和图表设计。本轮只读，不运行新测试。

双端自动协作需要已接通的 solve-runner MCP、可用的 CLI，或已授权的跨端工具。只有一个客户端可用时，可以先完成本端分析并生成交接包。轮次守卫需要 Python 3.11+，使用标准库。接入命令与单端交接方式见[协作后端与审查契约](references/collaboration.md)。

## 工作流程

| 审查关口 | Codex／GPT | Antigravity | 交付 |
| --- | --- | --- | --- |
| **贡献与场景** | 审计实现，查找最接近的工作和反证，写出可证伪的主张 | 评估真实需求、机制触发条件、场景代表性与主线匹配 | 首选贡献、适用场景、最近邻对比、否决条件 |
| **实验设计** | 对照已有证据，提出最小判别实验，估算成本和停止条件 | 逐项裁定保留、缩减、延后或砍掉，并说明会改变哪条论文结论 | 实验取舍、验证顺序、基线和验收口径 |
| **论文交付** | 回查核心表述、引文、数字与外推范围 | 写投稿定位、摘要结构、章节细纲和图表设计 | 写作大纲、证据索引、结果缺口与结论收缩条件 |

**文献口径**默认包含 2026 年及以后，基础工作、关键基线和可能推翻新颖性的早期论文仍会追溯。正式论文、预印本与工程报告按各自的发表和核验状态记录。[文献与场景核查](references/evidence.md)

**实验预算**优先用已有日志和测试回答问题。每个实验都说明阳性、阴性或无结论会怎样改变主张。正式评测需要通过主线审查、冻结实验计划并获得实际授权。[实验与论文交付](references/experiment-and-paper.md)

**多轮返工**用稳定 ID 跟踪实质问题，审查绑定证据版本。已核验问题才触发最小返工。每个关口默认最多三次审查和两次自动返工，失败和中断占用轮次。熔断时交付已完成部分、证据缺口和待裁决选项。[协作后端与审查契约](references/collaboration.md) · [轮次守卫](scripts/round_guard.py)

## 示例与预期输出

假设一个存储原型实现了同目标空闲连接复用，已有单测覆盖复用和回退，但历史性能对照用了不同的负载种子。这个任务仍可推进到选场景和写细纲。

- **当前能写的主张**是该机制在特定条件下改变连接获取路径。单测覆盖与对应版本的通过回执各自核查。尾延迟收益仍待验证。
- **优先验证的场景**是间歇性重复访问同一目标的小读，前提是空闲连接仍然可用。目标高度分散的负载可以成为负对照，真实场景的出现频率仍需证据。
- **实验取舍**优先核查已有日志能否形成同负载、同配置的对照。在只读任务中，未能补齐的对照进入缺口清单。
- **论文大纲**可先明确引言的研究问题、相关工作的比较维度、方法节的机制路径和评测图的坐标、单位、基线与待填数据。摘要中的性能结论留到有效结果到位后。

## 仓库结构

```text
research-collaboration/
├── README.md
├── SKILL.md
├── agents/
│   └── openai.yaml
├── references/
│   ├── collaboration.md
│   ├── evidence.md
│   └── experiment-and-paper.md
└── scripts/
    └── round_guard.py
```

从项目目录运行 `python .agents/skills/research-collaboration/scripts/round_guard.py --help` 可查看守卫命令。脚本记录审查、返工与版本状态，模型调用由客户端负责。安装包已通过 Skill 结构校验和 9 项本地轮次守卫测试，真实双端联调尚待验证。

## 设计来源

- 工作项接续、异步轮询与多轮决策交接来自 [antigravity-with-codex](https://github.com/derlivhy-debug/antigravity-with-codex)。
- 证据审查、版本绑定、逐项返工和熔断来自 [antigravity-codex-skill](https://github.com/NaukiWang/antigravity-codex-skill)。
- 安装入口和示例任务的文档组织参考了 [Scientific Agent Skills](https://github.com/K-Dense-AI/scientific-agent-skills) 与 [Anthropic Agent Skills](https://github.com/anthropics/skills)。
