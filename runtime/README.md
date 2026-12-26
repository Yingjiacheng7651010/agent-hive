# Agent-Hive Full: local collaboration runtime (development MVP)

## Two editions, one idea

- **Lite**: Agent-Hive Lite in `skills/agent-hive`, portable chief decision protocol. It can use a host's native subagents, requires no API and needs no daemon.
- **Full**: Agent-Hive Lite **plus** optional Python controller in `agent_hive_runtime`. Codex, or another authorized host, authors a task contract; the local controller routes to real configured command/API adapters, an independent administrator reviews architecture and proposed changes, then the chief owns integration and real acceptance tests.

The original Agent-Hive project is the design source, not the runtime dependency. The consolidated release keeps the original Agent-Hive repository and preserves its older runtime and former Chief Skill history in Git.

## Architecture

```text
User goal → Chief (Codex or another host using Lite)
  → architecture + explicit task contract + user-owned model registry
  → local Full controller (check / doctor / run)
  → independent admin architecture review
  → ready wave: worker A || worker B
  → admin task reviews → bounded rework on rejection
  → dependent wave with accepted outputs
  → admin final review → local staged output + run evidence
  → chief inspects, runs actual checks and integrates into project
```

No need to scan the user's machine: the user selects an existing project directory, names common text documents and each task's inputs explicitly. The controller snapshots these documents into each authorized request. Workers communicate through accepted dependency outputs and the local run directory, not through unrestricted concurrent editing of the original project. This is deliberate: shared context, disjoint ownership and review are preserved, while incompatible writes and accidental overwrite are rejected.

Administrator is a separate configured profile from each worker. Profiles may use the same model in separate sessions or different models. Do not call two role profiles "heterogeneous models" unless actual model/provider evidence supports that claim. Administrator reviews are model judgments, not a proof that code works or is secure.

## Reproduce locally without billing

Python 3.10+ standard library; run from the repository root.

```sh
python runtime/examples/run_demo.py
python -m unittest discover -s runtime/tests -v
```

The demo executes trusted **fixture processes**, not models. It deliberately causes a bad initial implementation, invokes the administrator fixture to reject it, repairs it, dispatches the dependent test, then runs the staged test program. It uses no real documents, credentials or providers. The raw verification record is `runtime/examples/demo-report.json`.

## Attach selected models

Copy [profiles.example.json](examples/profiles.example.json) to a private config file and edit the exact identifiers of models available to you. Never commit actual credentials. The provided example illustrates Codex administrator, an OpenAI-compatible DeepSeek worker, and Gemini CLI writer. **Do not assume all products or versions are installed or have a valid login.** Review the explicit plan in [demo-plan.json](examples/demo-plan.json); create `SPEC.md` in a disposable workspace or make your own approved project inputs.

```sh
python -m agent_hive_runtime check --project /path/to/project --config profiles.json --plan plan.json
python -m agent_hive_runtime doctor --project /path/to/project --config profiles.json --plan plan.json
```

The first checks contracts; the second also locates only the configured executable using normal PATH resolution and checks whether each specified API key variable exists, without revealing it or contacting a provider. Neither creates a run or checks provider authentication. When ready, review the intended project documents, command wrappers, provider terms and request budget. Run only with the corresponding explicit flags:

```sh
python -m agent_hive_runtime run --project /path/to/project --config profiles.json --plan plan.json --allow-command --allow-api
```

Use `--allow-api` only for approved network inference or native AI CLI calls; use `--allow-command` only for trusted wrappers/native executables. The controller cannot sandbox an arbitrary wrapper or prove it is offline. If a wrapper uses any service, obtain its relevant authorization too. Never configure commands from untrusted model output. A wrapper may access the host under its user's permissions; native host sandbox guarantees vary. `env_allow` is an explicit allowlist for environment variables needed by the trusted local process; omit unnecessary variables. The API adapter sends only the specified API key in the authorization header and does not pass it as prompt content.

| Adapter | Supported interface | Verification |
|---|---|---|
| `command` | An explicit trusted argv; receives one UTF-8 JSON request via stdin, returns one raw JSON object on stdout | Real local processes tested, no actual model claim |
| `openai-chat` | Full HTTPS chat-completions endpoint, model, env key name, max output tokens; JSON responses | Real HTTP transport tested against a local protocol fixture; DeepSeek-flash live invocation subsequently verified |
| `codex-cli` | Codex exec with read-only sandbox, ephemeral run, explicit model and final output file, stdin payload | Cloud CLI help verified flags; adapter invocation/response parser tested with fixture; live Codex CLI with requested GPT-5.6-Luna subsequently verified |
| `gemini-cli` | Gemini CLI plan approval mode, JSON envelope response, stdin payload | Documented interface; adapter invocation/parser tested with fixture; executable unavailable in cloud |
| `claude-cli` | Claude Code print mode, restricted plan, tools and ambient MCP disabled, no session persistence; JSON result envelope | Installed CLI 2.1.274 help verified switches; parser/argv tests passed; no live Claude calls |

Codex interfaces: [OpenAI evaluation guide](https://developers.openai.com/blog/eval-skills) and installed CLI help. Gemini interfaces: [headless reference](https://geminicli.com/docs/cli/headless/) and [CLI reference](https://geminicli.com/docs/cli/cli-reference/). DeepSeek protocol: [official Chat Completions](https://api-docs.deepseek.com/api/create-chat-completion/). Claude Code interface: [official CLI reference](https://code.claude.com/docs/en/cli-reference). Other services (WorkBuddy, Doubao, etc.) are **not claimed integrated**. Use a developer-supported CLI/API or an explicit trusted wrapper after verifying its protocol and access. No GUI automation, login bypass, scraping or reverse-engineered private endpoint is required.

## Task contracts and output safety

The plan has `goal`, `architecture`, `shared_docs`, and `tasks`. Each task has `id`, configured `worker`, `objective`, `depends_on`, explicit `inputs`, exact `outputs`, `acceptance`. Output paths cannot collide (including case differences or parent-child overlap), cannot be absolute or traverse directories. Inputs must be existing regular UTF-8 files; common secret and VCS paths and symlinks are rejected. This is **not** a comprehensive secret scanner: approve every outgoing file yourself. It assumes the project is under your control and not being maliciously modified concurrently.

Worker response contract:

```json
{"files":[{"path":"calculator.py","content":"def add(a, b):\\n    return a + b\\n"}],"summary":"Implemented addition"}
```

Administrator response: `{"approved":true,"findings":[]}`, or `approved: false` with specific findings. Architecture rejection blocks all dispatch. Task rejection reassigns the same contract with feedback only within the repair limit; malformed responses, provider errors, or exhausted request budget stop the affected task and block its dependents. Independent ready tasks may run concurrently. The admin reviews one at a time. Configuration requires an explicit total call limit (includes admin, worker, retries and final review); unknown token usage is recorded as null. No paid call is automatically retried on transport failure or secretly sent to another provider.

The only project writes by the controller are under `.agent-hive/runs/<run-id>/`. Run artifacts:

- `state.json`: actual attempted calls, configured and reported model information when exposed, per-task review results, status, hashes, and architecture/final review.
- `packages/<task-id>/`: separately staged, reviewed artifacts. Failed staging leaves an explicitly partial package, not a passed task.
- `accepted/`: flat staged tree created only after all task reviews and final admin review pass.

Exit 0 means the candidate is **staged for chief verification**, not verified code. Exit 2 means invalid/unavailable configuration or failed preflight. Exit 3 means run blocked (inspect state). The runtime never executes model-proposed commands or generated code; the chief performs user-authorized independent tests and integrates explicitly. No publish, push, automatic overwrites, or global changes.

## MVP limitations and next validation

- No automatic provider discovery beyond configured executable lookup; no automatic account or credential installation.
- A real Codex CLI + DeepSeek API collaboration passed the synthetic integration fixture. See [live evaluation evidence](evidence/live-2026-12-26/README.zh-CN.md). No live Gemini or Claude call, large-scale benchmark or speed/cost superiority claim.
- No automatic crash resume or external-action replay; inspect saved run evidence and start a new approved plan if needed. Tests, actual artifacts and human authorization still matter.
- The controller sends explicit text snapshots via model APIs/CLIs. Native independent agents with safe write access can still use Lite's host-native workflow. Direct multi-agent modification of production source is intentionally not the MVP.
