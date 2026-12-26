# Agent-Hive Lite：宿主适配（仅项目级）

Agent-Hive Lite 的唯一正文是 `skills/agent-hive/SKILL.md`，连同该目录内的 references、scripts 等辅助资源一起移植。适配器只是把标准 Skill 文件放到宿主已经支持的项目级目录，不包含独立模型、账户、凭据、权限扩展或调度后台。

## 快速安装

从 Agent-Hive Lite 仓库根目录运行，`--project` 指向你已经创建且控制的目标项目，而不是用户主目录：

```powershell
python scripts/install_skill.py --list-hosts
python scripts/install_skill.py --host codex --project "C:\path\to\my-project" --dry-run
python scripts/install_skill.py --host codex --project "C:\path\to\my-project"
```

Linux/macOS 将路径改为实际目录即可；需要 Python 3.9+，标准库即可。先 dry-run 检查输出的完整目标路径，再执行真正的复制。

安装器不会启动宿主、调用模型、联网、修改全局设置、覆盖已有同名 Skill 或复制为符号链接。它会检查现有项目和源/目标路径，拒绝文件系统根、用户主目录、用户配置目录、符号链接、Windows reparse point 以及已存在的同名目标。请只在你控制的普通本地项目中运行；不要在其他进程同时修改相关目录时安装。若复制过程中遇到权限或 I/O 错误，会报告新建目录可能不完整，不自动删除任何文件。检查后自行归档或移除这个新建目录再尝试。升级时也先保留旧目录，不能无条件覆盖。

## 文档确认的安装位置

下表只列项目级路径，均相对于目标项目根目录，完整末尾为 `agent-hive/SKILL.md`。产品资料于 2026-12-25 核对。复制已用标准库测试；**没有在每一种宿主启动真实模型验证自动发现、触发或子智能体能力**。实际加载受宿主版本、权限、信任设置、同名技能优先级及会话所选工作区影响。

| `--host` | 项目级 Skill 目录 | 官方文档 / 注意事项 |
| --- | --- | --- |
| `codex` | `.agents/skills/` | [Build skills](https://developers.openai.com/codex/skills)。Codex CLI/IDE 用 `$agent-hive` 显式选取；如果未发现，重新启动会话。 |
| `claude-code` | `.claude/skills/` | [Extend Claude with skills](https://code.claude.com/docs/en/skills)。Claude Code 可用 `/agent-hive`；云端会话不是自动读取本机文件。 |
| `cursor` | `.cursor/skills/` | [原 Cursor Agent Skills 文档](https://cursor.com/docs/context/skills) 现重定向到 [Grok Build Agents Window](https://docs.grok.com/build/agents-window/skills)，其中列出该项目目录。适用于该工作界面及支持此路径的 Cursor 版本；勿假定终端版本也读此路径。 |
| `opencode` | `.opencode/skills/` | [OpenCode Skills](https://opencode.ai/docs/skills/)；当前文档支持用 `@agent-hive` 明确请求。 |
| `gemini-cli` | `.gemini/skills/` | [Managing Agent Skills](https://geminicli.com/docs/cli/using-agent-skills/)；工作区中用 `/skills list`、`/skills reload` 核对，遵守激活授权。 |
| `qwen-code` | `.qwen/skills/` | [Qwen Code Agent Skills](https://qwenlm.github.io/qwen-code-docs/en/users/features/skills/)；用 `/skills` 查看。 |
| `github-copilot` | `.github/skills/` | [Copilot CLI Agent Skills](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-skills)。云端 Agent 需能访问包含 Skill 的仓库版本，安装器不会提交或上传。 |
| `cline` | `.cline/skills/` | [Cline Skills](https://docs.cline.bot/customization/skills)；从 Skills 菜单核对是否发现。 |
| `roo-code` | `.roo/skills/` | [Roo Code Skills](https://docs.roocode.com/features/skills)；目录名应与 Skill 的 name 一致。 |
| `windsurf` | `.windsurf/skills/` | 原 [Windsurf Cascade Skills](https://docs.windsurf.com/windsurf/cascade/skills) 文档现指向 [Devin Local Customizations](https://docs.devin.ai/desktop/devin-local/customizations)，明确保留该路径兼容；限仍支持此目录的版本。 |
| `devin-local` | `.devin/skills/` | [Devin Local Customizations](https://docs.devin.ai/desktop/devin-local/customizations)。本地项目限定；可用 `/agent-hive`。 |
| `grok-build` | `.grok/skills/` | [Grok Build Skills](https://docs.grok.com/build/agents-window/skills) 的 Skill directories 区分了终端 UI 和 Agents Window；本 ID 选择终端 UI 的项目路径；Agents Window 可使用 `cursor` ID 对应的兼容路径。 |
| `openclaw` | `skills/` | [OpenClaw Skills](https://docs.openclaw.ai/tools/skills)；目标必须是单独的 Agent workspace。默认位于用户级 `~/.openclaw/` 下的 workspace 会被此保守安装器拒绝，可改用自己的独立 workspace 或通过 OpenClaw 原生的 workspace 安装方式，保持全局配置不动。 |

短 ID：`claude`、`gemini`、`qwen`、`copilot`、`roo`、`devin`、`grok` 分别对应相应的标准 ID。只需安装到你实际使用的宿主路径；不要为了兼容性在同一个项目盲目复制多个相同名称的 Skill。某些宿主会同时扫描多个约定目录。

## 无原生项目安装适配的其他 AI

ChatGPT 普通聊天、Claude 网页端、Cindy 等不在上面的自动复制列表中。它们可能各有上传 Skill 或插件的功能，但不能假定能读取本机目录或直接运行派发与检索工具。对于可以读取附件或项目上下文的 AI，可手动提供 canonical `SKILL.md` 和需要的相关文件，明确请求：

> 请读取 Agent-Hive Lite 的说明及当前任务所需参考文件，依照其工作流程完成以下目标。未获授权的操作和不可用能力不得假装已经执行。

仅聊天能力的宿主应输出计划、可执行步骤和诚实的限制；不要把文本模拟称为真实工具执行或真实多智能体协作。使用具备工具的宿主时才可验证实际执行路径。

## 检验

在本仓库根目录运行：

```powershell
python -m unittest discover -s scripts -p test_install_skill.py -v
```

测试覆盖所有已列宿主的项目路径（真实临时目录复制及 dry-run）、canonical Skill 的真实 CLI 复制、重复安装拒绝、其他技能保留、非法项目路径、reparse point 拒绝逻辑及符号链接。Windows 无符号链接创建权限时，实际 symlink 测试会显式跳过；模拟 reparse point 检查仍执行。没有任何测试安装到真实用户配置、调用或授权其他宿主。
