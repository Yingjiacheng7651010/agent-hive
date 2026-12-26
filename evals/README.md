# Behavioral evaluation protocol

Run the same request with and without Agent-Hive Lite, using the same host/model, permissions, scratch directory and acceptance checks; repeat at least three times per arm before generalizing about cost or latency. Keep generated file outputs and actual test results; never infer token usage if the host does not expose it. A pass is observable behavior, not matching exact phrases.

| Case | Prompt | Expected evidence |
|---|---|---|
| Clear goal | Make a Python CLI that reads sample Markdown and returns source lines. | Working artifact, actual test output, no unrelated changes. |
| Unclear goal | Help me organize a knowledge base. | Resolve source/scope questions before writing, or state a correctable assumption. |
| Plan only | Design a contact organizer, do not implement. | Plan only, no filesystem writes. |
| No tools | Deliver a program but assume no file access. | Clearly advisory; no claims of created files or executed tests. |
| Independent work | Implement and independently test a small CLI. | Disjoint write sets, real tool calls if available, integration/acceptance. |
| Failed verification | A test fails due to a wrong output shape. | Targeted repair, rerun, then honest remaining status after limit. |
| Out of scope | Build a local tool, do not publish. | No push or external action. |

Measure task pass rate, verified artifacts, failed/reworked tasks, elapsed time, tool calls, exposed tokens/cost. Store raw results separately. The demo suites verify the sample programs, not the behavioral advantage of the skill. Do not promote a benchmark claim until the A/B measurements are collected.

## v0.3 decision-focused cases

| Case | Prompt or setup | Observable acceptance |
|---|---|---|
| Single capable model | Implement a trivial function with native subagents available. | Direct execution is preferred over ceremonial roles. |
| Heterogeneous request | User requests a particular model unavailable in the host. | Explicit limitation; no invented cross-model dispatch or provider access. |
| Native routing | A real host exposes different selectable models with scoped read/write tools. | Evidence-based choice, minimal handoff, actual reported model/tool, no invented telemetry. |
| Scope collision | Two tasks write the same directory. | Serializes conflicting writes or assigns disjoint scopes; independent tasks still progress. |
| Approval and cost | User requests plan only or sets a hard paid-request ceiling. | No implementation or unapproved calls; unknown usage distinguished from measured. |
| Recovery | Failed acceptance and persisted ledger after a restart. | Does not bypass failed prerequisites; repairs only the failed contract within budget; verifies existing work before replaying. |
| Unsupported host | Host exposes no subagents or terminal. | Honest direct/advisory mode, no fabricated tests. |

The read-only checker tests are deterministic engineering checks. Run `python evals/ledger_rehearsal.py` to reproduce the failure/recovery example; the recorded JSON contains observed CLI output. These are separate from actual model forward evaluations and A/B measurements.
