# Canvas 作业助手 Skill

Canvas 作业助手是一个用于 Codex 的本地 skill，帮助你安全地管理 Canvas 教学网作业。它可以扫描课程作业、判断是否提交、下载作业附件、生成本地作业工作包、辅助生成答案草稿，并在人工检查确认后提交文本、链接或文件。

这个 skill 的设计原则是：**AI 辅助完成，学生人工审核，确认后再提交**。

## 功能

- 扫描所有 active 课程。
- 查看未来 N 天内需要提交的作业。
- 判断作业是否已经提交。
- 生成可编辑的作业选择计划，让用户决定哪些作业交给 skill 处理，哪些自己完成。
- 自动收集选中的作业。
- 自动下载 Canvas 作业说明中的附件。
- 为每个作业生成本地工作目录。
- 保存作业说明、链接、元数据和下载文件。
- 生成 `draft_prompt.md` 和 `draft_answer.md`。
- 支持 AI 解析作业文件、生成答案草稿、自检清单。
- 支持人工确认后的文本提交、URL 提交和文件上传提交。

## 安全设计

- 不保存账号密码。
- 推荐使用 Canvas API token。
- 不自动提交作业。
- 所有提交命令都必须显式添加 `--confirm-submit`。
- 上传或提交前，应由用户人工检查最终内容。
- 不应提交 `.env`、真实 token、课程资料、作业下载文件或生成的答案文件到 GitHub。

## 目录结构

```text
canvas-assignment-assistant/
├─ SKILL.md
├─ README.md
├─ .gitignore
├─ .env.example
├─ canvas_config_to_fill.example.txt
├─ agents/
├─ references/
└─ scripts/
   └─ canvas_helper.py
```

## 环境要求

基础功能只依赖 Python 标准库。

推荐：

- Python 3.9 或更高版本
- Canvas API token
- Codex 本地 skill 目录

可选依赖：

- `pypdf`：用于解析 PDF 作业文件
- `numpy`、`scipy`：用于统计、机器学习、数值计算类作业

## 配置

复制示例配置：

```powershell
Copy-Item canvas_config_to_fill.example.txt canvas_config_to_fill.txt
```

编辑 `canvas_config_to_fill.txt`：

```env
CANVAS_BASE_URL=https://canvas.example.edu
CANVAS_TOKEN=your-canvas-api-token
CANVAS_API_TIMEOUT=30
```

也可以使用 `.env`：

```env
CANVAS_BASE_URL=https://canvas.example.edu
CANVAS_TOKEN=your-canvas-api-token
CANVAS_API_TIMEOUT=30
```

注意：

- `CANVAS_BASE_URL` 是 Canvas 根地址，不是某个课程页面。
- `CANVAS_TOKEN` 是 Canvas API token。
- 不要把真实 token 提交到 GitHub。

## 安装到 Codex

把本目录复制到 Codex skills 目录：

```powershell
New-Item -ItemType Directory -Force C:\Users\你的用户名\.codex\skills
Copy-Item -Recurse -Force .\canvas-assignment-assistant C:\Users\你的用户名\.codex\skills\
```

新开 Codex 会话后，可以这样调用：

```text
使用 $canvas-assignment-assistant 检查未来30天需要提交的作业
```

## 常用命令

以下命令可以在 skill 目录下运行。

查看课程列表：

```powershell
python scripts\canvas_helper.py --env-file canvas_config_to_fill.txt list-courses
```

查看未来 30 天作业：

```powershell
python scripts\canvas_helper.py --env-file canvas_config_to_fill.txt due-soon --days 30
```

生成作业选择计划：

```powershell
python scripts\canvas_helper.py --env-file canvas_config_to_fill.txt make-work-plan --days 30
```

会生成：

```text
assignment_work_plan.json
assignment_work_plan.md
```

编辑 `assignment_work_plan.json` 中每个作业的 `owner`：

```text
skill      交给 skill 自动收集、解析、生成草稿
self       用户自己完成
skip       暂时跳过
done       已提交
undecided  尚未决定
```

只收集 `owner=skill` 的作业：

```powershell
python scripts\canvas_helper.py --env-file canvas_config_to_fill.txt collect-selected --plan assignment_work_plan.json --out-dir assignment_work
```

收集单个作业：

```powershell
python scripts\canvas_helper.py --env-file canvas_config_to_fill.txt collect-assignment --course-id 123 --assignment-id 456 --out-dir assignment_work
```

查看单个作业详情：

```powershell
python scripts\canvas_helper.py --env-file canvas_config_to_fill.txt show-assignment --course-id 123 --assignment-id 456
```

查看提交状态：

```powershell
python scripts\canvas_helper.py --env-file canvas_config_to_fill.txt show-submission --course-id 123 --assignment-id 456
```

## 本地作业工作包

收集作业后，会在 `assignment_work/` 下生成每个作业的文件夹。通常包含：

```text
assignment.json
description.html
description.txt
links.json
downloads/
draft_prompt.md
draft_answer.md
self_check.md
```

其中：

- `description.txt` 是作业说明文本。
- `downloads/` 保存从 Canvas 下载的附件。
- `draft_prompt.md` 给 AI 生成草稿时使用。
- `draft_answer.md` 是答案草稿。
- `self_check.md` 是自检清单。

这些文件可能包含课程资料和个人作业内容，不应上传到公开仓库。

## 解析作业并生成草稿

推荐流程：

```text
检查未来30天作业
生成作业选择计划
选择 owner=skill 的作业
收集选中作业
解析附件和说明
生成 draft_answer.md
生成 self_check.md
人工检查和修改
确认后提交
```

如果作业文件中缺少外部数据、教材数据或老师另发的数据，skill 不应编造数据，而应在 `self_check.md` 中标记为待补充。

## 提交作业

提交前必须人工确认。

提交文本：

```powershell
python scripts\canvas_helper.py --env-file canvas_config_to_fill.txt submit-text --course-id 123 --assignment-id 456 --body final_answer.md --confirm-submit
```

提交 URL：

```powershell
python scripts\canvas_helper.py --env-file canvas_config_to_fill.txt submit-url --course-id 123 --assignment-id 456 --url https://example.com/final-work --confirm-submit
```

提交文件：

```powershell
python scripts\canvas_helper.py --env-file canvas_config_to_fill.txt submit-file --course-id 123 --assignment-id 456 --file final.pdf --confirm-submit
```

多个文件：

```powershell
python scripts\canvas_helper.py --env-file canvas_config_to_fill.txt submit-file --course-id 123 --assignment-id 456 --file report.pdf --file code.zip --confirm-submit
```

不加 `--confirm-submit` 时，脚本会拒绝提交。

## 不要上传到 GitHub 的文件

`.gitignore` 已经忽略这些内容：

```text
.env
canvas_config_to_fill.txt
assignment_work*/
assignment_work_plan.json
assignment_work_plan.md
*.log
__pycache__/
*.pyc
```

上传前请确认 `git status` 中没有真实 token 或作业资料。

## 上传到 GitHub

示例：

```powershell
cd path\to\canvas-assignment-assistant
git init
git add SKILL.md README.md .gitignore .env.example canvas_config_to_fill.example.txt agents references scripts
git status
git commit -m "Add Canvas assignment assistant skill"
git branch -M main
git remote add origin https://github.com/gary-sanders-jr/auto-homework-skill.git
git push -u origin main
```

如果 `git status` 中出现 `.env`、`canvas_config_to_fill.txt` 或 `assignment_work/`，不要提交它们。

## 说明

不同学校可能对 Canvas 页面、SSO、外部工具、测验、文件下载和提交方式做了定制。如果某个作业不在标准 Canvas API 中，应使用浏览器 fallback，并保持人工确认。
