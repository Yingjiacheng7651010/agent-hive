# Work plan, contract, evidence and recovery

Use this for a complex or resumable request, in the approved workspace only. Use a chat table if files are unavailable; plan-only does not imply writing a file.

Start with goal, scope, constraints, assumptions, architecture and interfaces, data flows, risks, tools/permissions and final acceptance criteria. Keep a task ledger:

| ID | Goal | Depends on | Owner/model | Allowed write scope | Artifact | Acceptance check | Status | Evidence |
|---|---|---|---|---|---|---|---|---|
| A | implement search | none | actual implementer | search.py | search.py | CLI emits JSON results | pending | |
| B | design acceptance tests | none | actual verifier | test_search.py | test_search.py | cases cover agreed contract | pending | |
| C | integrated verification | A, B | chief | none | result report | actual CLI and suite output | pending | |

Allowed states: pending, running, review, passed, revise, blocked, skipped. A dependency must pass before a dependent task starts. If a prerequisite changes or is invalidated, reopen affected verification; never silently waive it. Record actual user approval for consequential choices, relevant capabilities and estimates separately from observed consumption. A record is not itself permission.

## Work-package handoff

Give the worker: ID and objective; necessary interface/data/context pointers; expected artifact or output format; allowed read/write scope; dependencies and checks; known constraints and repair limit. Do not hand over the entire conversation or credentials. For worker returns, ask for ID, output paths/results, each check and actual evidence, unresolved issues/limitations, actual model or service if known, and resource usage if exposed. Preserve clear ownership; no worker modifies another's files without an explicitly serialized scope change.

## Review and recovery

Before accepting, verify the contract structure and actual artifact, then compare content and check results. Tests must execute through the real entry point where possible. A skipped check or unsupported host cannot be marked passed. When rejecting, identify exact failure, location, expected behavior, reproduction and next correction. Preserve IDs, accepted artifacts and real failure history. Default two targeted repair rounds; stop or request a new authorized plan after exhaustion. Reassignment is not a reset of the budget.

When resuming: reread the saved ledger and current user instruction, check files/results, verify permissions and resource limits remain valid, mark stale work for recheck, and schedule only unmet ready tasks. Do not automatically retry a previously sent email, push, purchase or other potentially completed external action. Final report must state acceptance results and blockers; report unverified checks explicitly.

## Optional machine-readable ledger

Use only for complex execution with a Python 3 runtime; otherwise use the same concepts in prose. The local helper checks JSON shape, dependency order, overlapping write scopes, gate status, recorded evidence and remaining repair capacity. It is read-only, offline, and does not execute commands, verify artifact content, select a model, grant permissions or determine whether evidence is true. Inspect actual files and results independently.

Create a JSON ledger using this minimal example (task scope paths use forward slashes, relative to one approved project; directory scopes end without a slash; empty scope means read-only):

```json
{
  "mode": "execute",
  "goal": "Deliver offline search with independently checked tests",
  "repair_limit": 2,
  "tasks": [
    {
      "id": "A", "objective": "Implement search", "owner": "chief",
      "depends_on": [], "write_scope": ["search.py"],
      "artifact": "search.py", "checks": [{"id": "cli", "requirement": "CLI returns expected JSON"}],
      "status": "pending", "repairs_used": 0, "approval": "not-required", "evidence": []
    },
    {
      "id": "B", "objective": "Verify CLI", "owner": "chief",
      "depends_on": ["A"], "write_scope": [],
      "artifact": "verification report", "checks": [{"id": "test", "requirement": "Run acceptance cases"}],
      "status": "pending", "repairs_used": 0, "approval": "not-required", "evidence": []
    }
  ]
}
```

For an approved task set `approval: "approved"` and `approval_record` to the real approval reference. Pending/denied approvals are not runnable. For a passed task, include each check once as `{"check_id":"cli","result":"pass","detail":"actual command + exit and relevant observed output"}`. Also accepted evidence result values are fail, skipped and unverified; none can establish a pass. When a fix is dispatched, increment `repairs_used`; keep history in a separate report. At limit, mark failure blocked rather than creating a new ID to bypass it.

Run `python <skill-folder>/scripts/check_plan.py <ledger.json>` (or root compatibility copy). Exit 0 means the recorded plan is structurally consistent; JSON output shows a conservative ready wave, tasks waiting, blocked tasks and passed IDs. Exit 2 means invalid input. Interpret `ready` only as a planning aid: the chief checks real scope, permissions, tools, file aliases/symlinks and resource limits before every dispatch. No task is ready in plan/advisory mode.
