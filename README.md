# Canvas Assignment Assistant

**自用的 Canvas 作业助手：集中查看待办、整理课程资料、准备草稿，并在自己审核后提交。**

A personal Canvas LMS workflow built with Python and a Codex Skill.

课程作业分散在不同页面里，逐个查看截止时间、核对提交状态和下载附件比较繁琐。这个工具把这些步骤串起来：先看近期任务，选择需要处理的作业，再把说明和附件整理到本地，方便自己阅读、起草和复查。

本项目把需要精确执行的 API、分页、状态判断与文件操作交给 Python；任务理解、解释和草稿生成由使用 Skill 的宿主 Agent 完成。学生审核最终内容并确认提交。仓库没有内置模型服务或独立 Agent 循环。

## 先在本地试跑

离线演示用于熟悉流程，也方便修改代码后检查生成的工作包。无需账号、Token 或模型 API。

从仓库根目录运行，使用 Python 3.10+：

```bash
git clone https://github.com/gary-sanders-jr/auto-homework-skill.git
cd auto-homework-skill
python3 -m demo.run
python3 -m unittest discover -s tests -v
```

Windows 可将 `python3` 换为 `python`。运行库、演示和测试都只使用 Python 标准库，无需安装依赖。

演示实际输出：

```text
OFFLINE DEMO | synthetic Canvas data | fixed clock: 2030-01-01T12:00:00Z
Scan: 3 assignments; 1 unsubmitted; 1 submitted; 1 unknown
Collect: 1 selected work package with sample.csv and draft template
Submission: BLOCKED without --confirm-submit
Write requests: 0 | Model calls: 0 | Real Canvas requests: 0
Inspect: scan.json, plan.md, work/, summary.json, trace.json in demo-output
```

演示复用正式工具的扫描、分页、计划与收集逻辑，只替换传输层和时钟。数据来自 [固定样例](demo/fixtures.json)，网络连接被阻止；不会读取你的 `.env`。重复运行请用新目录，例如 `python3 -m demo.run --out demo-output-2`。

| 打开这个产物 | 可以验证什么 |
| --- | --- |
| `demo-output/scan.json` | 已提交、未提交、未知分别统计；截止日期的来源有标记 |
| `demo-output/plan.md` | 哪个任务被选择、哪个已完成、哪个待人工判断 |
| `demo-output/work/` | 作业描述、附件、元数据、提示上下文和草稿模板 |
| `demo-output/trace.json` | 模拟工具请求路径，全部为读取 |
| `demo-output/summary.json` | 收集数量与提交拒绝原因 |

演示中的选择由脚本固定，生成的草稿是占位模板。实际使用时，由自己选择任务，并结合宿主 Agent 起草和修改内容。详见 [演示与测试记录](docs/verification.md)。

## 工作流程与职责

```mermaid
flowchart TD
  U[用户：查看近期任务] --> A[宿主 Agent + Skill]
  A --> R[Python 工具：读取课程、作业和提交状态]
  R --> C[Canvas API]
  C --> S[结构化结果：已提交 / 未提交 / 未知]
  S --> P[用户选择工作计划]
  P --> W[工具生成工作包与下载附件]
  W --> D[Agent 辅助解释与起草]
  D --> H[用户审核最终内容]
  H -->|明确确认| G[提交命令 + confirm-submit]
  G --> C
  S -->|状态未知| M[人工核实]
```

`--confirm-submit` 是程序侧的显式开关；它不能验证模型是否真的得到了人的许可。对话中的确认依赖宿主 Agent 遵守 [SKILL.md](SKILL.md)，两者的边界见 [设计说明](docs/design.md)。

## 使用中的处理规则

| 事项 | 处理方式 |
| --- | --- |
| 工具调用与模型职责分离 | Python 输出 JSON，Skill 规定何时读取、起草与请求确认 |
| 状态保留证据 | 结合当前提交、提交历史和附件；403 等失败保留为未知 |
| 可控副作用 | 三种提交命令在创建客户端、读取文件或上传之前检查确认参数 |
| API 集成 | 处理分页、重复分页、截止日期 fallback，以及文件上传完成确认 |
| 凭据边界 | API 限定同源；外部下载不带 Token；上传使用返回的表单参数；跨源重定向移除 Token |
| 可复现验证 | 固定时钟与合成数据，检查产物、失败场景和传输边界 |

## 实际连接 Canvas

1. 将 `.env.example` 复制为 `.env`，配置学校正式 HTTPS 地址和个人 API Token。
2. 先运行 `python3 scripts/canvas_helper.py due-soon --days 30`，核对结果。
3. 生成工作计划，编辑 `owner`，再收集选中的任务。
4. 按学校规则使用辅助功能，审核最终内容后再提交。

```bash
python3 scripts/canvas_helper.py make-work-plan --days 30
# 编辑 assignment_work_plan.json，选择 owner=skill 的任务
python3 scripts/canvas_helper.py collect-selected --plan assignment_work_plan.json
```

完整命令、Skill 安装和提交方式见 [使用手册](docs/usage.md)。配置、课程资料和演示输出均默认排除在版本控制之外。

## 阅读代码

| 入口 | 职责 |
| --- | --- |
| [SKILL.md](SKILL.md) | 宿主 Agent 的操作顺序与人工确认规则 |
| [canvas_helper.py](scripts/canvas_helper.py) | CLI、业务规则、工作包与 Canvas API 操作 |
| [http_policy.py](scripts/http_policy.py) | 请求来源与重定向策略 |
| [demo/](demo/) | 离线样例、模拟传输层和可运行演示 |
| [tests/](tests/) | 状态、分页、提交门控、网络边界与演示回归测试 |
| [设计说明](docs/design.md) | 取舍、信任边界、失败处理与后续改进 |
| [验证记录](docs/verification.md) | 验证方法、覆盖范围与未验证内容 |

## 当前边界

- 测试验证确定性工具行为，没有测量模型任务完成率、答案质量、Token 成本或延迟。
- 本次整理未连接真实学校 Canvas、执行真实提交、验证 SSO/MFA 或 LTI 外部工具。
- HTTP 失败显式返回或终止，没有自动重试。提交超时后应先查询状态，避免盲目重试造成重复提交。
- CLI 没有服务端审批系统、持久化幂等机制或沙箱；附件作为资料读取，不自动执行。
- 页面文本提取用于准备上下文，不是 HTML 安全渲染器，也不能消除提示注入。

## 维护

修改扫描、收集或提交逻辑后，运行回归测试和离线演示，检查状态判断、工作包内容与请求记录。接入真实环境后的问题和兼容性结果记录在 [验证文档](docs/verification.md) 中。

开发过程中使用 AI 辅助编写代码和文档；实现与验证范围记录在提交历史中。
