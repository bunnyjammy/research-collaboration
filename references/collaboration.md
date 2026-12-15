# 协作后端与审查契约

## 交接单位

由发起端协调，审查方回复发起端。双方沿用工作项、当前阶段和同一证据快照。避免一方在审查范围内编辑、另一方同时读。

每轮交接附工作项 ID、研究主线、用户授权、阶段和轮次、证据快照、当前提案、变动及已决结论、未决发现、原始回执位置、对方需要裁定的问题。审查要求对方主动找反证。编辑交回对应负责人，发起方核对结果。只有协调方推进轮次和写守卫状态。

按关口安排不同方向的论证：

| 关口 | 必须取得的两方判断 |
| --- | --- |
| 贡献与场景 | Codex 限定可写主张及最强近邻。Antigravity 辩护或反驳所选场景及其博士主线；Antigravity 提出的新主张回交 Codex 查证 |
| 实验设计 | Codex 给可执行的判别方案。Antigravity 逐项裁定它是否值得做；Codex 确认保留项在预算内且仍能区分替代解释 |
| 论文交付 | Antigravity 写逐节内容。Codex 审查最终主张、引用、方法、数值和外推范围 |

普通提案准备和证据收集无需消耗审查尝试；一次正式跨端审查（对同一包产生本轮裁定）占一次。两方的判断都入档；后到的正式审查若修改了送审证据，重新核对受影响的判断。

## 选择可用后端

### 已经连接 solve-runner MCP

1. 项目根目录用绝对路径。首次用 `solve_init_project` 确认 `work_item_id` 和 `session_id`。同一任务使用当前 ID 和 `work_item_mode=continue-explicit`，切实变更目标时新建。根据输入选择 `propose`、`review`、`validate` 或 `continue`。研究关口由本 Skill 的状态记录承载。
2. Antigravity 先生成真实提案或回应。完成本 Skill 审查预占后，用 `solve_run_round` 传入 `project_root`、`objective`、`intent`、工作项/会话 ID 及 `antigravity_response`。把研究审查问题与要求的稳定发现 ID 放在交接内容开头，正文过长时通过项目内可读的文件承载。等待时按 `solve_get_status` 轮询，核对 `current_run_id`、会话、工作项和轮次。上游当前从项目的最新运行读取状态，单个项目内串行提交。
3. 确认目标轮次已经结束再请求 `solve_get_latest_artifacts`，指定工作项和会话。核对 `latest_codex_response`、`latest_code_check`、`latest_consensus`、`latest_user_decision` 与 `latest_current_prompt`。保存原件并按下文登记科研裁定。仅在上游到达 `READY_FOR_USER_DECISION` 且科研审查通过时，交付双方已批准的结论。上游共识分数只用于上游路由。出现 `HOLD` 时按证据和剩余预算决定下一轮。熔断或运行失败时可以交付争议报告、部分结果和待审草案。
4. 每次明确启动单轮。上游配置模板使用现行 Codex 已移除的 `--full-auto`，并可能在单次调用里自动重试。接入既有服务时检查项目的 `.solve-state/solve.config.json`。对只读审查，可在获准配置时显式使用当前版本支持的 `exec --skip-git-repo-check --sandbox read-only`，并设置 `max_attempts` 为 1，以免上游内部重试绕过计数。迁移配置未获授权或运行契约不兼容时使用下述后端。

### 已有可用的 CLI 或已授权的跨端审查工具

Codex 发起时，交 Antigravity 评审主线、删减实验或返回文稿内容。Antigravity 发起时，交 Codex 查新、审计或验证。检查命令、登录状态、数据访问授权和实际可用工具；接收方只完成当前角色，禁止递归再发起另一端。CLI 示例在项目根目录运行，`$reviewPrompt` 指含项目相对路径、具体问题和审查契约的短提示：

```powershell
codex --search exec --sandbox read-only --skip-git-repo-check -o .research-collaboration/codex-reply.txt $reviewPrompt
agy -p $reviewPrompt --mode=plan --output-format json --print-timeout 10m
```

写作可先从 Antigravity 的输出获取文本，再由协调方写到获准目录。Antigravity 的终端回执检查 `status`、`conversation_id`、诊断输出和 `response`。Codex 检查实际最终回复及工具报告。执行成功和审查通过分别确认。客户端发现材料不允许交给远端时，仅使用已经获准的最小材料与后端。要执行代码修改或测试，由 Codex 在已授权范围内完成，使用项目现有入口。调用方式依本机版本与策略；审查的只读性由工具权限与证据指纹共同支撑。

### 双端工具未接通

在允许写入的项目目录提供交接包。记录需要接收方在自己的会话中审查的问题、允许读取的材料、回执路径和逐项格式。收到真实回执后才合并。若实际派发尚未发生，保持待交接。本端可按自身角色推进，并提供暂定候选或大纲。上游涉及的分数、回执与角色参与均以可核实依据为准。

## 发现、举证和返工

- `BLOCKER` 表示核心主张被近邻覆盖、结论与数据冲突、实验失去辨别力等会改变研究决定的问题。 `CRITICAL` 表示范围内实质引文错误、不可复现的关键对照、验证逻辑错误等必须修复的问题。 `MINOR` 和 `SUGGESTION` 进入建议项，不触发返工。
- 已核验发现需描述稳定 ID、受影响主张或实验、源位置、触发条件、对结论的影响、证据锚点及可验收的修复。争议记录为 `needs_human` 并在报告说明目前缺少哪种判别证据。用文献、实现或测量解释分歧。结论无法验证时标为 `hold`，收到可变更结论的新证据后复审。
- `needs_fix` 仅在存在已核验、能派发的实质缺陷且没有待决争议时产生。协调方核对操作权限与证据，预占返工，然后自动把最小改动交给负责角色。改动后运行对应检查，由修复者对每项提交 `fixed` 或 `disputed`，进入独立复审。复审延续所有历史 ID。已关闭的问题凭实质新证据重开并沿用 ID，注意防止语义重复和换名重提。
- 轮次状态应可追溯。记录实际超时、中断、证据漂移和失败，不重复使用预占 ID。确认后端已终止再把失联轮次登记为失败。已熔断可给用户列出阻断点、最后有效证据、已尝试动作、成本、仍能交付的成果和可裁决选项。只有用户明确授权新周期才新建同任务周期，并关联旧记录与原因。

## 本地守卫用法

Python 3.11+，标准库。运行 `python <skill目录>/scripts/round_guard.py --help`。脚本维护锁、轮次、证据指纹和回执结构；发起端根据状态调用后端与验证事实。每个 work item 的每个关口使用一个固定目录，例如 `.research-collaboration/r1/selection`。

把不随小修改变的验收标准、科研主线、授权及预算写入 `contract.md`。把审查依赖的台账、候选稿、配置、代码、日志与基线来源写成 `scope.json` 文件列表，路径相对研究工作区。例子：`["research/r1/evidence.md", "research/r1/proposal.md", "src/queue.c"]`。输出占位文件可先缺失，创建时会改变指纹；大型数据用经验证的内容哈希清单，使用前复核清单和实际文件。范围清单及合同存放在守卫目录之外，过程日志和新回执也放在快照清单之外，以便保持审查输入稳定。保持范围足以覆盖当前验收。

```powershell
$guard = ".agents/skills/research-collaboration/scripts/round_guard.py"
$cycle = ".research-collaboration/r1/selection"
python $guard --cycle $cycle init --root . --item r1 --gate selection --contract research/r1/contract.md --scope research/r1/scope.json
$started = python $guard --cycle $cycle start review --backend "antigravity-plan" | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw "无法预占审查轮次" }
$roundId = $started.active.id
# 取得 active.id 后派发审查。保存原件，并将核对后的结构化回执写到 review.json。
python $guard --cycle $cycle finish $roundId --result research/r1/review.json
python $guard --cycle $cycle status
```

审查回执示例（演示格式，数值和证据均为示意）：

```json
{
  "source": "raw/antigravity-r1.txt#round-1",
  "verdict": "needs_fix",
  "reason": "主场景目前不能区分机制收益与负载阶段变化。",
  "findings": [
    {
      "id": "F1",
      "severity": "BLOCKER",
      "status": "confirmed",
      "claim": "C1",
      "location": "research/r1/evidence.md#E2",
      "trigger": "对照组与实验组使用不同的负载阶段",
      "impact": "观测差异无法归因给队列机制",
      "evidence": "两组原始运行清单的 phase 字段不一致",
      "action": "复用同一份 trace，补一个只切换机制的最小对照"
    }
  ],
  "notes": []
}
```

有效裁定为 `approve`、`approve_with_notes`、`needs_fix`、`hold` 或 `stop`。没有实质发现时使用空数组；带建议批准的 `notes` 各含 `severity` 和 `message`。复审时用 `closed`、`confirmed`、`needs_human` 或 `reopened` 逐项裁定。重开提供 `new_evidence`，之前的记录仍保留。一条未查实的疑点可用 `needs_human` 和可核查的缺口说明，不能派发返工。

若 `status` 为 `ready_to_repair`，用 `start repair --backend "<实际执行端>"` 取得新的 `active.id`，执行后调用同一 `finish`。返工回执字段为 `source`、`summary`、`responses`；每个回应含 `id`、`position`、`reason`、`evidence`。动作失败用 `finish <ID> --fail "<原因>"`。退出码 0 表示正常记录，1 表示守卫拒绝，2 表示已记录失败。验收以 JSON 状态为准：

- `approval_current=true` 表示形式合格且证据未漂移；结合真实材料和适用的上游结果判断研究结论。
- `current_evidence=false` 时旧结论作废；有剩余预算才复审。变更合同或证据范围需要显式记录并重新判断是否属于新任务。
- `active` 非空时先恢复对应后端或核对终态。`tripped` 或 `stopped` 时交争议报告。后续更改不能消除计数，也不能让过期批准复活。

## 接入依据

- 工作项路由、异步状态与决策交接来自 [solve-protocol（核对版本）](https://github.com/derlivhy-debug/antigravity-with-codex/blob/2d4bcc54b59a0e600feccb46b0377b5cef7dd7d7/skills/solve-protocol/SKILL.md)。
- 证据审查、逐项裁定、版本绑定和有界返工源于 [codex-loop review policy（核对版本）](https://github.com/NaukiWang/antigravity-codex-skill/blob/a5048776a68618c70c49137523f8f5ec12de0c8e/docs/review-policy.md)。
- 两端共享项目技能目录 `.agents/skills/research-collaboration/`。 [Codex 技能发现](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills) · [Antigravity 技能发现](https://antigravity.google/docs/skills/#skills-by-surface)。
- 命令参考 [Codex 非交互模式](https://learn.chatgpt.com/docs/non-interactive-mode) · [Antigravity Headless](https://antigravity.google/docs/cli/headless/) · [Antigravity 执行模式](https://antigravity.google/docs/cli/modes/)。
