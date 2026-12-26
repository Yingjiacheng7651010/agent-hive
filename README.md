# Agent-Hive | 蜂群

**One chief, one shared project, real coordinated execution.**

**一个首脑、一个共享项目、多模型协作与独立验收。**

Agent-Hive integrates the original contract-driven design and the former Chief Skill into one repository. It is deliberately lightweight: modern models handle planning and implementation; Agent-Hive supplies collaboration contracts, routing, control and evidence. No always-on service or LangGraph installation is needed.

## Two editions · 两种版本

| Edition | What it provides | What it requires |
|---|---|---|
| **Lite** | Portable chief-agent Skill: architecture, expert/model routing decisions, task contracts, bounded execution, evidence-based acceptance and recovery | Any host that can load skill instructions; native agents/tools only if available |
| **Full** | Lite + local orchestration controller: configured CLI/API adapters, independent administrator, dependency waves, explicit shared documents, review and bounded repair, request budget, staged outputs | Python 3.10+; authorized and available model interfaces |

Lite addresses capable modern models without unnecessary overhead. Full is for actual heterogeneous model collaboration, including external local CLIs, not merely role-playing inside one model.

## Lite: install Agent-Hive Skill

Copy the canonical [skills/agent-hive](skills/agent-hive/SKILL.md) directory intact, or use the project-local installer:

```sh
python scripts/install_skill.py --host codex --project /path/to/project --dry-run
python scripts/install_skill.py --host codex --project /path/to/project
```

See [13 project-local host paths](adapters/skill-hosts.md), [native plugin/extension setup](adapters/plugins.md). In Codex use `$agent-hive`; other hosts use their supported skill invocation. Read the root SKILL.md and references manually on text-only hosts. Native skill UI depends on the host; no always-on hooks and no automatic permission changes.

**Migration:** the previous skill identifier `chief-skill` is replaced by `agent-hive`. If you installed the old skill, remove or disable its old project-local copy yourself before enabling the new skill; this installer refuses to overwrite existing folders. The original Chief Skill repository and code history remain intact.

## Full: local multi-model coordination

```text
User goal → Chief → architecture + task contracts
                   ↓
            Administrator approves architecture
                   ↓
     ready independent workers (native CLI / API)
                   ↓
       administrator reviews output → bounded repair
                   ↓
       accepted dependencies → final integration candidate
                   ↓
         chief independently tests and integrates
```

Run the no-API reproducible demo:

```sh
python runtime/examples/run_demo.py
python -m unittest discover -s runtime/tests -v
```

For real models, read the [Full runtime guide](runtime/README.md), edit the private [example model registry](runtime/examples/profiles.example.json), and author a plan for explicitly chosen project inputs. The `check` and `doctor` commands do not send model requests. `run` requires explicit adapter permissions, including `--allow-api` for network inference and `--allow-command` for trusted commands and native CLIs.

Supported adapters and evidence:

| Interface | State |
|---|---|
| Generic command (JSON stdin/stdout) | Real isolated local process tested |
| OpenAI-compatible chat-completions (DeepSeek) | Real DeepSeek-flash worker tested |
| Codex CLI | Real CLI using requested GPT-5.6-Luna administrator tested |
| Gemini CLI | Documented CLI contract + tests; live provider unverified |
| Claude Code CLI | Installed CLI 2.1.274 interface checked; restricted plan, tools/MCP disabled; fixture tests pass; no live Claude inference yet |

Other products such as WorkBuddy and Doubao require a documented and authorized compatible interface; they are not advertised as integrated.

## Real evaluation · 实测

The [December 26 real-model evidence](runtime/evidence/live-2026-12-26/README.zh-CN.md) records a small synthetic Python project. Codex approved architecture, implementation, tests and final candidate; DeepSeek implemented the function and its dependent test package. The chief checked hashes and ran five generated unit tests plus six independent numeric assertions. All passed. Six successful controller calls plus two failed GPT-6.3-Astra attempts are retained; DeepSeek returned model ID and 2,183 tokens, native CLI token usage is unknown. No claim of universal model compatibility, performance improvement or real-world reliability from this one test.

The separate [local fixture report](runtime/examples/demo-report.json) demonstrates bounded rejection and repair, dependency scheduling and actual staged test execution without model charges. See [behavioral evaluation protocol](evals/README.md).

## Security and boundaries

The controller uses only explicitly named UTF-8 text inputs, separated ownership, request ceilings and independent administrator reviews. It stages candidate files in a dedicated project run directory without overwriting the original source. It does not run generated commands, grant permissions, create API credentials, or automatically push/publish. A model review is not a security or correctness guarantee; the chief must inspect and execute the real acceptance tests. Trusted CLI wrappers are not OS sandboxes. Do not place sensitive data in external model inputs without authorization.

## Repository history

- Original Agent-Hive v0.2.0 and later historical changes: [legacy/pre-lite-full](https://github.com/Yingjiacheng7651010/agent-hive/tree/legacy/pre-lite-full). The original commit history stays in this repository.
- Chief Skill history is incorporated as a Git merge parent, not rewritten.
- Agent-Hive v0.3.0 unifies both editions. The old standalone runtime is intentionally not the default code path anymore.

MIT license. Inspired by [Superpowers](https://github.com/obra/superpowers) for staged coordination and [Ponytail](https://github.com/DietrichGebert/ponytail) for concise skill engineering; original implementation and history preserved.
