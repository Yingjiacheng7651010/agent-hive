#!/usr/bin/env python3
"""Read-only, standard-library contract ledger check. Never executes work."""
import argparse
import json
import re
import sys
from pathlib import Path

STATUSES = {"pending", "running", "review", "passed", "revise", "blocked", "skipped"}
APPROVALS = {"not-required", "pending", "approved", "denied"}
RESULTS = {"pass", "fail", "skipped", "unverified"}
ACTIVE = {"running", "review"}


class PlanError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise PlanError(message)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def identifier(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", value) is not None


def scope(path):
    # Conservative portable lexical comparison. Real containment and symlinks
    # must still be checked by the host; no filesystem paths are opened here.
    require(nonempty(path) and "\\" not in path and ":" not in path, f"invalid write scope: {path!r}")
    parts = path.split("/")
    require(all(p not in ("", ".", "..") and not p.endswith((" ", ".")) and
                not any(ord(c) < 32 or c in '<>"|?*' for c in p) for p in parts),
            f"invalid write scope: {path!r}")
    return tuple(p.casefold() for p in parts)


def overlaps(left, right):
    return any(a[:len(b)] == b or b[:len(a)] == a for a in left for b in right)


def unique_json(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def check_plan(plan):
    require(isinstance(plan, dict), "ledger must be an object")
    mode = plan.get("mode")
    require(isinstance(mode, str) and mode in {"plan", "execute", "advisory"}, "invalid mode")
    require(nonempty(plan.get("goal")), "missing goal")
    limit = plan.get("repair_limit", 2)
    require(type(limit) is int and 0 <= limit <= 5, "repair_limit must be an integer from 0 to 5")
    tasks = plan.get("tasks")
    require(isinstance(tasks, list) and 0 < len(tasks) <= 500, "tasks must contain 1 to 500 items")
    by_id, scopes = {}, {}
    for task in tasks:
        require(isinstance(task, dict), "task must be an object")
        ident = task.get("id")
        require(identifier(ident) and ident not in by_id, f"invalid or duplicate task id: {ident!r}")
        by_id[ident] = task
        for field in ("objective", "owner", "artifact"):
            require(nonempty(task.get(field)), f"{ident}: missing {field}")
        deps = task.get("depends_on")
        require(isinstance(deps, list) and all(identifier(d) for d in deps) and
                len(deps) == len(set(deps)) and ident not in deps, f"{ident}: invalid dependencies")
        writes = task.get("write_scope")
        require(isinstance(writes, list), f"{ident}: write_scope must be a list")
        scopes[ident] = [scope(p) for p in writes]
        require(len(set(scopes[ident])) == len(writes), f"{ident}: duplicate scope")
        status = task.get("status")
        require(isinstance(status, str) and status in STATUSES, f"{ident}: invalid status")
        repairs = task.get("repairs_used", 0)
        require(type(repairs) is int and 0 <= repairs <= limit, f"{ident}: repair limit invalid or exceeded")
        require(status != "revise" or repairs < limit, f"{ident}: repair limit exhausted; mark blocked")
        approval = task.get("approval")
        require(isinstance(approval, str) and approval in APPROVALS, f"{ident}: invalid approval")
        require(approval != "approved" or nonempty(task.get("approval_record")), f"{ident}: approval record missing")
        require(status not in ACTIVE | {"passed"} or approval in {"not-required", "approved"},
                f"{ident}: engaged without recorded approval")
        checks = task.get("checks")
        require(isinstance(checks, list) and bool(checks), f"{ident}: checks required")
        check_ids = set()
        for check in checks:
            require(isinstance(check, dict) and identifier(check.get("id")) and nonempty(check.get("requirement")),
                    f"{ident}: invalid check")
            require(check["id"] not in check_ids, f"{ident}: duplicate check")
            check_ids.add(check["id"])
        evidence = task.get("evidence")
        require(isinstance(evidence, list), f"{ident}: evidence must be a list")
        results = {}
        for item in evidence:
            require(isinstance(item, dict) and identifier(item.get("check_id")) and
                    item["check_id"] in check_ids and item["check_id"] not in results and
                    isinstance(item.get("result"), str) and item["result"] in RESULTS and nonempty(item.get("detail")),
                    f"{ident}: invalid, unknown or duplicate evidence")
            results[item["check_id"]] = item["result"]
        if status == "passed":
            require(set(results) == check_ids and all(r == "pass" for r in results.values()),
                    f"{ident}: passed status requires every recorded check to pass")
    for ident, task in by_id.items():
        for dep in task["depends_on"]:
            require(dep in by_id, f"{ident}: missing dependency {dep}")
    # Kahn topological order; ensures cycles are detected even in blocked tasks.
    remaining = set(by_id)
    order = []
    while remaining:
        wave = sorted(t for t in remaining if not (set(by_id[t]["depends_on"]) & remaining))
        require(bool(wave), "dependency cycle")
        order.extend(wave)
        remaining.difference_update(wave)
    passed = {t for t in order if by_id[t]["status"] == "passed"}
    active = [t for t in order if by_id[t]["status"] in ACTIVE]
    for ident in passed | set(active):
        require(set(by_id[ident]["depends_on"]) <= passed, f"{ident}: prerequisite has not passed")
    for index, ident in enumerate(active):
        require(not any(overlaps(scopes[ident], scopes[other]) for other in active[:index]),
                f"{ident}: concurrent write scope conflict")
    blocked, waiting, ready = {}, {}, []
    for ident in order:
        task = by_id[ident]
        status = task["status"]
        if status in {"blocked", "skipped"} or task["approval"] == "denied":
            blocked[ident] = "task unavailable or approval denied"
        elif status in {"pending", "revise"}:
            if any(d in blocked for d in task["depends_on"]):
                blocked[ident] = "blocked prerequisite"
            elif task["approval"] == "pending":
                waiting[ident] = "approval pending"
            elif not set(task["depends_on"]) <= passed:
                waiting[ident] = "prerequisite not passed"
            elif mode != "execute":
                waiting[ident] = "not in execute mode"
            elif any(overlaps(scopes[ident], scopes[other]) for other in active + ready):
                waiting[ident] = "write scope conflicts with active or selected task"
            else:
                ready.append(ident)
    return {"mode": mode, "ready": ready, "active": active, "passed": sorted(passed),
            "waiting": waiting, "blocked": blocked,
            "all_passed_recorded": len(passed) == len(tasks),
            "note": "Recorded state only; real evidence and permission require independent verification."}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path)
    args = parser.parse_args(argv)
    try:
        with args.ledger.open("rb") as handle:
            raw = handle.read(1_000_001)
        require(len(raw) <= 1_000_000, "ledger too large")
        result = check_plan(json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_json))
    except (OSError, ValueError, RecursionError) as exc:
        print(f"Invalid ledger: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
