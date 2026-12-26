# 原生插件 / 扩展安装（Agent-Hive Lite）

所有适配器复用唯一的 `skills/agent-hive/SKILL.md` 及同目录中的参考资料。没有绑定特定模型，没有新增 MCP、自动执行 hooks、常驻服务或权限升级。各宿主的工具、授权、网络和额度仍由其自身控制。以下是供使用者选择执行的安装命令，本项目不会自动运行它们。

> 请先在 PowerShell 进入本仓库根目录，或将下述 `.` 改为仓库的完整路径。首次安装时阅读宿主的信任和权限提示。不要同时通过插件与独立 Skill 两种方式重复安装同名 Skill。

## Codex CLI / ChatGPT 桌面 Codex

- 插件清单：`.codex-plugin/plugin.json`；其中 `skills` 指向 `./skills/`，`interface` 包含原生展示信息和图标。
- 本地市场：`.agents/plugins/marketplace.json`，插件源是仓库根目录。
- CLI（手动安装到使用者当前 Codex 配置）：

```powershell
codex plugin marketplace add .
codex plugin list --available --marketplace agent-hive-marketplace
codex plugin add agent-hive@agent-hive-marketplace
```

桌面版：添加本地市场后，重新启动 ChatGPT 桌面应用，打开 Plugins Directory（插件目录），选择 Agent-Hive Marketplace，再安装 Agent-Hive Lite。新开 Codex 会话，在 `/skills` 选择 Agent-Hive Lite，或输入 `$agent-hive` 主动选择；普通自然语言触发取决于宿主对描述字段的判断。

原生可见线索：插件目录的 Agent-Hive Lite 名称和图标、技能选择器及宿主支持的技能引用。插件不承诺额外的弹窗、系统提示条或后台动作。是否实际调用必须依据宿主工具轨迹 / 已加载的技能信息，而非仅凭一段回复。

官方资料：[Package your plugin](https://developers.openai.com/plugins/build/plugins)、[Build skills](https://developers.openai.com/plugins/build/skills)、[Testing Agent Skills](https://developers.openai.com/blog/eval-skills)。CLI 的 `plugin add` 语法已用本机 `--help` 核对。

## Claude Code

插件清单：`.claude-plugin/plugin.json`；本地市场：`.claude-plugin/marketplace.json`。默认 `skills/` 目录由 Claude Code 自动扫描。

只做一个会话的本地试用（不安装到用户级）：

```powershell
claude --plugin-dir .
```

可选择正式安装；如需仅限项目本地，使用明确的 `--scope local`（请在预期的项目目录执行，并把路径换成 Agent-Hive Lite 仓库根目录）：

```powershell
claude plugin marketplace add . --scope local
claude plugin install agent-hive@agent-hive-marketplace --scope local
```

启动新会话后，输入 `/agent-hive:agent-hive` 加上任务目标；`/skills` 或 `/` 菜单可查看命令，在 `/plugin` 查看插件。看到原生命令说明已发现组件，但模型真正执行仍需观察真实会话。安装后未强制触发子智能体或开放工具。

官方资料：[Plugin manifest reference](https://code.claude.com/docs/en/plugins/manifest-reference)、[Install and manage plugins](https://code.claude.com/docs/en/plugins/install)、[Agent Skills](https://code.claude.com/docs/en/skills)。本机 CLI 已核对上述安装子命令帮助。

## Gemini CLI

扩展清单：`gemini-extension.json`；宿主自动查找根目录 `skills/`。可先将扩展安装到本机 Gemini CLI：

```powershell
gemini extensions install .
```

重新启动 CLI，执行 `/extensions list` 查看扩展，执行 `/skills list` 确认 `agent-hive`。直接请求“使用 agent-hive 技能，完成以下目标：……”；宿主识别时会调用 `activate_skill`，支持的版本会显示原生活动/授权提示。不同版本的界面有所不同。

如果只需要当前工作区的单个 Skill，而非扩展，可在实际项目目录执行 `gemini skills link <Agent-Hive Lite 仓库绝对路径>/skills/agent-hive --scope workspace`，然后使用 `/skills reload`。这与扩展式安装二选一。

官方资料：[Extension reference](https://geminicli.com/docs/extensions/reference/)、[Agent Skills](https://geminicli.com/docs/cli/skills/)、[Managing Agent Skills](https://geminicli.com/docs/cli/using-agent-skills/)。

## Qwen Code

扩展清单：`qwen-extension.json`，Skills 路径为 `skills`。本地安装：

```powershell
qwen extensions install .
```

重新启动会话，使用 `/skills` 确认已发现扩展提供的技能。正式扩展命名空间为 `/agent-hive:agent-hive`，加上任务目标即可显式调用。Qwen Code 会在列表中标出所属扩展；自动触发和工具能力受宿主实际版本、配置与授权限制。如果仅采用单个独立 Skill，可按官方说明使用项目级技能目录，避免重复安装。

官方资料：[Qwen Code Extensions](https://qwenlm.github.io/qwen-code-docs/en/users/extension/introduction/)、[Agent Skills](https://qwenlm.github.io/qwen-code-docs/en/users/features/skills/)。

## 当前验证结果（本地 Windows，2026-12-25）

| 宿主 | 已验证 | 未验证 |
| --- | --- | --- |
| Codex CLI 0.148.0 | 通过隔离临时配置目录注册本地市场并列出可用插件；识别 `agent-hive@agent-hive-marketplace`、版本 `0.2.0` 与仓库路径；返回 `installed: false`、`enabled: false` | 模型实际调用、桌面界面显示、真实安装 |
| Claude Code 2.1.274 | `claude plugin validate --strict .claude-plugin/plugin.json` 和 `claude plugin validate --strict .claude-plugin/marketplace.json` 均通过 | 模型实际调用、界面显示、真实安装 |
| Gemini CLI | 官方文档支持的配置格式和共用技能路径静态校验 | 本机未安装 CLI，未做真实安装 / 模型调用 |
| Qwen Code | 官方文档支持的配置格式和共用技能路径静态校验 | 本机未安装 CLI，未做真实安装 / 模型调用 |

所有测试均未使用模型额度，未安装插件到当前用户配置，未发布到任何外部目录。实际效果与无技能基线的对照评估，需要单独完成。
