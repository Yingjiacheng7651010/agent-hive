# Chief decision and expert routing

Read for complex delegation, multi-model requests, capability inventory, external experts or explicit cost limits. This is a host-agnostic decision method, not a launcher or API gateway.

## Capability and permission first

Inventory only what the current host already exposes or the user specifically identified. Prefer host-provided tool descriptions/model catalog and relevant verified project instructions, then user-supplied details and narrow authorized probes. If external agent location is unknown, ask for an entry point; do not enumerate the entire machine or search credentials. No agent/tool access: explain the limitation and use advisory handoffs.

For each nontrivial candidate, record a compact capability card when it changes a routing decision:

| Field | Meaning |
|---|---|
| Candidate and invocation | Actual native worker, current chief, or approved API/CLI; use exact exposed identifiers |
| Capability evidence | Relevant documentation, real prior result or narrowly scoped test; distinguish unknown from verified |
| Fit and boundaries | Role, required tools, input/output, allowed data and write scope |
| Model | Actual selectable model, or host default/unknown; do not infer model from role |
| Cost/time | Available quota, budget or estimate and its uncertainty; compare handoff and integration overhead |
| Availability | Ready, unavailable, restricted; note required approval |

Do not pre-register imaginary GPT, Claude, Gemini or DeepSeek agents. When a host supports subagents but not per-worker selection, valid same-model role collaboration is still useful. An unavailable requested model is a blocker if the user requires it; do not silently substitute. Otherwise select the best permitted option and report the choice when relevant.

## Route a contract, not a job title

For each task compare chief-direct execution against the real candidates. A specialist must have suitable capability and permission; use delegation when expected quality, independent checking or net time/cost justifies handoff. Evidence missing is not capability proof. A capable chief can implement, test and review sequentially without pretending they are independent agents. Dynamic role examples:

- Architect/chief: design, interfaces, approval, task graph, integration.
- Implementer: own a specific write scope and implement against a contract.
- Tester/reviewer: verify against independent acceptance criteria; avoid editing the implementation when independence matters.
- Researcher: read only the evidence necessary; cite sources and label inference.
- Security reviewer: when consequential trust boundaries exist, inspect data flow, least privilege, tool inputs, credentials, risky writes and external effects; distinguish concrete findings from untested concerns.

There is no required team size. Stronger models can make dispatch needless. Use different actual models only when supported, authorized and justified by capability, cost or independence. No paid API is required by Chief Skill. Do not make a provider call without the relevant permission, available credentials and a defined request.

## Resource and failure controls

Use user-specified hard ceilings (requests, time, tokens, spend) and track measured usage where exposed; mark unavailable telemetry unknown. Candidate routing may use estimates but never present them as invoices. Before consuming a paid or restricted resource, confirm the relevant authorized budget; stop before an unapproved overrun. A host-managed subscription does not mean unlimited access.

On worker failure: capture error, retry a narrow reversible action only if it is safe and within the repair and cost limits, or reassign to a verified permitted candidate. Do not blindly replay external mutations or send the same request in parallel. When a required capability or budget is unavailable, stop the affected task and its dependents; continue unrelated ready work if useful. Prefer user-visible concise blockers over endless retries.

## Batch record (when useful)

Task ID | selected owner/model | why this candidate over chief/alternatives | availability and estimated/known cost | permission | dependencies | allowed scope

Hand off only after prerequisites pass; send minimal input pointers, acceptance criteria and boundary. Record actual tool/model evidence after return. If permission or model evidence cannot be verified, say so rather than claiming multi-model execution.
