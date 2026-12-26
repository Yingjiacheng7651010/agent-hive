"""A bounded local collaboration controller. Model outputs remain staged."""
from __future__ import annotations
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import threading
import uuid

from .adapters import HiveError, invoke, parse_object, validate_endpoint

MAX_FILE = 64_000
MAX_CONTEXT = 240_000
MAX_TASKS = 30
PRIVATE_PARTS = {".git", ".agent-hive", ".ssh", ".aws", ".codex", ".agents",
                 ".claude", ".gemini", "credentials", "secrets", "__pycache__"}


def require(condition, message):
    if not condition:
        raise HiveError(message)


def ident(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}", value))


def text(value):
    return isinstance(value, str) and bool(value.strip())


def path_parts(value):
    require(text(value) and "\\" not in value and ":" not in value, "invalid relative path")
    parts = value.split("/")
    for part in parts:
        lower = part.casefold()
        require(part not in {"", ".", ".."} and not part.endswith((" ", ".")) and
                not any(ord(c) < 32 or c in '<>"|?*' for c in part), "invalid path component")
        require(lower not in PRIVATE_PARTS and not lower.startswith(".env") and
                not lower.endswith((".pem", ".key", ".pfx", ".p12")) and
                lower.split(".")[0] not in {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1,10)), *(f"lpt{i}" for i in range(1,10))},
                "protected or invalid path component")
    return tuple(parts)


def safe_kind(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    require(not stat.S_ISLNK(info.st_mode) and not
            getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400),
            "symbolic link or reparse point refused")
    if stat.S_ISDIR(info.st_mode):
        return "dir"
    if stat.S_ISREG(info.st_mode):
        return "file"
    raise HiveError("non-regular filesystem entry refused")


def project_root(root):
    root = root.absolute()
    for item in reversed((root, *root.parents)):
        require(safe_kind(item) == "dir", "project must be an existing real directory")
    require(root != Path(root.anchor) and root != Path.home().absolute(), "choose a specific project")
    return root


def read_document(root, name):
    parts = path_parts(name)
    current = root
    for part in parts[:-1]:
        current /= part
        require(safe_kind(current) == "dir", "input parent must be a real directory")
    current /= parts[-1]
    require(safe_kind(current) == "file", "input must be a regular file")
    with current.open("rb") as f:
        raw = f.read(MAX_FILE + 1)
    require(len(raw) <= MAX_FILE, "input file exceeds size limit")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeError:
        raise HiveError("only explicit UTF-8 text inputs supported") from None


def read_json(path):
    require(safe_kind(path) == "file", "config/plan must be regular file")
    with path.open("rb") as f:
        raw = f.read(1_000_001)
    require(len(raw) <= 1_000_000, "configuration too large")
    try:
        return parse_object(raw.decode("utf-8-sig"))
    except UnicodeError:
        raise HiveError("invalid configuration encoding") from None


def names(values):
    require(isinstance(values, list) and len(values) <= 100, "expected bounded explicit path list")
    result = {}
    for value in values:
        parts = path_parts(value)
        key = "/".join(p.casefold() for p in parts)
        require(key not in result, "duplicate path")
        result[key] = value
    return list(result.values())


def validate(config, plan):
    require(isinstance(config, dict) and isinstance(plan, dict), "config and plan must be objects")
    profiles = config.get("profiles")
    require(isinstance(profiles, dict) and 1 <= len(profiles) <= 20, "profiles required")
    for name, profile in profiles.items():
        require(ident(name) and isinstance(profile, dict) and text(profile.get("model")), "invalid profile")
        kind = profile.get("kind")
        require(kind in ("command", "openai-chat", "codex-cli", "gemini-cli", "claude-cli"), "unsupported adapter")
        timeout = profile.get("timeout_seconds", 90)
        require(type(timeout) is int and 1 <= timeout <= 300, "invalid timeout")
        if kind == "command":
            argv = profile.get("argv")
            require(isinstance(argv, list) and bool(argv) and all(text(x) and "\x00" not in x for x in argv),
                    "command must be explicit argv")
        elif kind in {"codex-cli", "gemini-cli", "claude-cli"}:
            require(text(profile.get("executable", kind.split("-")[0])), "invalid executable")
            require(not profile["model"].startswith("-"), "invalid model identifier")
        else:
            validate_endpoint(profile.get("endpoint"))
            require(isinstance(profile.get("api_key_env"), str) and
                    re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", profile["api_key_env"]), "invalid key environment name")
            cap = profile.get("max_tokens", 2048)
            require(type(cap) is int and 1 <= cap <= 8192, "invalid max_tokens")
        if kind != "openai-chat":
            env_allow = profile.get("env_allow", [])
            require(isinstance(env_allow, list) and len(env_allow) <= 12 and all(
                isinstance(x, str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", x) for x in env_allow),
                "invalid explicit command environment allowance")
    reviewer = config.get("reviewer")
    require(ident(reviewer) and reviewer in profiles, "separate reviewer profile required")
    cap = config.get("max_calls")
    require(type(cap) is int and 1 <= cap <= 200, "explicit max_calls 1..200 required")
    repairs = config.get("repair_rounds", 1)
    require(type(repairs) is int and 0 <= repairs <= 2, "repair_rounds 0..2")
    concurrency = config.get("concurrency", 2)
    require(type(concurrency) is int and 1 <= concurrency <= 4, "concurrency 1..4")
    require(text(plan.get("goal")) and text(plan.get("architecture")), "goal and architecture required")
    names(plan.get("shared_docs", []))
    tasks = plan.get("tasks")
    require(isinstance(tasks, list) and 1 <= len(tasks) <= MAX_TASKS, "invalid task count")
    table, outputs = {}, {}
    for task in tasks:
        require(isinstance(task, dict), "invalid task")
        tid = task.get("id")
        require(ident(tid) and tid not in table, "duplicate or invalid task ID")
        table[tid] = task
        worker = task.get("worker")
        require(ident(worker) and worker in profiles and worker != reviewer, "worker must differ from reviewer profile")
        require(text(task.get("objective")), "task objective required")
        deps = task.get("depends_on")
        require(isinstance(deps, list) and all(ident(dep) for dep in deps) and len(set(deps)) == len(deps)
                and tid not in deps, "invalid dependencies")
        names(task.get("inputs", []))
        paths = names(task.get("outputs"))
        require(bool(paths), "explicit output file list required")
        for output in paths:
            key = tuple(p.casefold() for p in path_parts(output))
            require(not any(key[:len(other)] == other or other[:len(key)] == key for other in outputs),
                    "output ownership conflict")
            outputs[key] = tid
        criteria = task.get("acceptance")
        require(isinstance(criteria, list) and bool(criteria) and len(criteria) <= 20 and all(text(x) for x in criteria),
                "acceptance criteria required")
    waiting = set(table)
    waves = []
    while waiting:
        require(all(d in table for tid in waiting for d in table[tid]["depends_on"]), "unknown dependency")
        ready = sorted(tid for tid in waiting if not set(table[tid]["depends_on"]) & waiting)
        require(bool(ready), "dependency cycle")
        waves.append(ready)
        waiting.difference_update(ready)
    return table, waves


class Budget:
    def __init__(self, maximum):
        self.maximum = maximum
        self.calls = []
        self.lock = threading.Lock()

    def claim(self, profile, stage, task):
        with self.lock:
            require(len(self.calls) < self.maximum, "request budget exhausted")
            record = {"number": len(self.calls) + 1, "profile": profile, "stage": stage,
                      "task": task, "status": "attempted", "tokens": None, "reported_model": None}
            self.calls.append(record)
            return record


def reviewer_response(result):
    require(set(result) == {"approved", "findings"} and type(result["approved"]) is bool
            and isinstance(result["findings"], list) and len(result["findings"]) <= 20
            and all(text(f) and len(f) <= 1000 for f in result["findings"]),
            "reviewer response must have approved boolean and findings strings")
    require(result["approved"] or result["findings"], "rejection must contain actionable findings")
    return result


def worker_response(result, expected):
    require(set(result) == {"files", "summary"} and text(result["summary"]) and len(result["summary"]) <= 3000
            and isinstance(result["files"], list), "invalid worker response")
    files = {}
    for item in result["files"]:
        require(isinstance(item, dict) and set(item) == {"path", "content"}
                and isinstance(item["path"], str) and isinstance(item["content"], str),
                "invalid proposed file")
        name = item["path"]
        path_parts(name)
        require(name in expected and name not in files, "unauthorized or duplicate output")
        try:
            byte_count = len(item["content"].encode("utf-8"))
        except UnicodeError:
            raise HiveError("invalid UTF-8 in proposed artifact") from None
        require(byte_count <= MAX_FILE, "proposed output too large")
        files[name] = item["content"]
    require(set(files) == set(expected), "missing required output")
    require(sum(len(c.encode("utf-8")) for c in files.values()) <= MAX_CONTEXT, "combined outputs too large")
    return files


def context_size(value):
    require(len(json.dumps(value, ensure_ascii=False).encode("utf-8")) <= MAX_CONTEXT,
            "context exceeds limit; narrow approved input files")


def make_dir(path):
    kind = safe_kind(path)
    if kind is None:
        path.mkdir()
    else:
        require(kind == "dir", "run directory conflict")


def stage(root, name, content):
    current = root
    for part in path_parts(name)[:-1]:
        current /= part
        make_dir(current)
    dest = root.joinpath(*path_parts(name))
    require(safe_kind(dest) is None, "refusing to overwrite staged output")
    with dest.open("x", encoding="utf-8", newline="") as f:
        f.write(content)
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def run(project, config, plan, *, allow_api=False, allow_command=False):
    project = project_root(project)
    table, waves = validate(config, plan)
    profiles = config["profiles"]
    used = {config["reviewer"], *(t["worker"] for t in table.values())}
    for name in used:
        p = profiles[name]
        require((p["kind"] in {"command", "codex-cli", "gemini-cli", "claude-cli"} and allow_command
                 and (p["kind"] == "command" or allow_api)) or (p["kind"] == "openai-chat" and allow_api),
                "adapter not authorized; use explicit opt-in for the chosen adapter(s)")
        if p["kind"] == "openai-chat":
            require(bool(os.environ.get(p["api_key_env"])), "required API key not configured")
    # Read only explicit files before any calls; snapshots are bounded and not
    # written to audit logs. Context comes from immutable in-memory copies.
    shared = {name: read_document(project, name) for name in names(plan.get("shared_docs", []))}
    inputs = {tid: {name: read_document(project, name) for name in names(task.get("inputs", []))}
              for tid, task in table.items()}
    for tid in table:
        context_size({"shared": shared, "inputs": inputs[tid]})
    base = project / ".agent-hive"
    make_dir(base)
    runs = base / "runs"
    make_dir(runs)
    run_dir = runs / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:10])
    run_dir.mkdir()
    packages = run_dir / "packages"
    packages.mkdir()
    budget = Budget(config["max_calls"])
    reviewer = config["reviewer"]
    results = {tid: {"status": "pending", "worker": t["worker"], "reviewer": reviewer, "attempts": []}
               for tid, t in table.items()}
    state = {"goal": plan["goal"], "status": "in_progress", "architecture_review": None,
             "final_review": None, "waves": waves, "tasks": results,
             "profiles": {name: {"kind": profiles[name]["kind"], "configured_model": profiles[name]["model"]}
                          for name in sorted(used)}, "calls": budget.calls,
             "integration": "staged only; chief must inspect and run real acceptance tests"}
    draft_files = {}
    review_lock = threading.Lock()

    def save():
        temp = run_dir / "state.tmp"
        temp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temp, run_dir / "state.json")

    def call(name, payload, stage_name, task_id=None):
        context_size(payload)
        rec = budget.claim(name, stage_name, task_id)
        try:
            with tempfile.TemporaryDirectory(prefix="hive-adapter-") as work:
                result, usage = invoke(profiles[name], payload, Path(work),
                                       allow_api=allow_api, allow_command=allow_command)
            rec.update(status="returned", **usage)
            return result
        except HiveError:
            rec["status"] = "failed"
            raise

    def review(stage_name, payload, task_id=None):
        with review_lock:
            return reviewer_response(call(reviewer, {"stage": stage_name,
                "response_contract": {"approved": "boolean", "findings": "actionable strings"},
                "instructions": "Independently review architecture/contract or proposed outputs. Reject unresolved defects; do not claim tests were run.",
                **payload}, stage_name, task_id))

    plan_summary = {"goal": plan["goal"], "architecture": plan["architecture"],
                    "tasks": list(table.values()), "shared_docs": shared}
    save()
    try:
        state["architecture_review"] = review("architecture_review", plan_summary)
    except HiveError as exc:
        state.update(status="blocked", reason=str(exc))
        save()
        return run_dir, state
    if not state["architecture_review"]["approved"]:
        state.update(status="blocked", reason="architecture rejected; revise plan before dispatch")
        save()
        return run_dir, state
    save()

    def work(tid):
        task = table[tid]
        row = results[tid]
        dependencies = {dep: draft_files[dep] for dep in task["depends_on"]}
        feedback = []
        previous = {}
        for _ in range(config.get("repair_rounds", 1) + 1):
            attempt = {"number": len(row["attempts"]) + 1}
            row["attempts"].append(attempt)
            try:
                payload = {"stage": "work", "goal": plan["goal"], "architecture": plan["architecture"],
                           "contract": task, "shared_docs": shared, "inputs": inputs[tid],
                           "dependency_outputs": dependencies, "prior_proposal": previous,
                           "review_feedback": feedback,
                           "response_contract": {"files": [{"path": "exact declared output", "content": "UTF-8 text"}],
                                                 "summary": "concise factual summary"}}
                response = call(task["worker"], payload, "work", tid)
                files = worker_response(response, task["outputs"])
                decision = review("task_review", {"goal": plan["goal"], "architecture": plan["architecture"],
                                  "contract": task, "shared_docs": shared, "inputs": inputs[tid],
                                  "dependency_outputs": dependencies, "proposed_files": files}, tid)
                attempt["review"] = decision
                if decision["approved"]:
                    return files, response["summary"]
                feedback = decision["findings"]
                previous = files
            except HiveError as exc:
                attempt["error"] = str(exc)
                return None, "adapter or contract failed; no blind retry"
        return None, "review rejected after bounded repairs"

    for wave in waves:
        ready = [tid for tid in wave if all(results[dep]["status"] == "reviewed" for dep in table[tid]["depends_on"])]
        for tid in wave:
            results[tid]["status"] = "running" if tid in ready else "blocked"
        save()
        with ThreadPoolExecutor(max_workers=config.get("concurrency", 2)) as pool:
            futures = {tid: pool.submit(work, tid) for tid in ready}
            for tid in ready:
                files, summary = futures[tid].result()
                if files is None:
                    results[tid].update(status="blocked", reason=summary)
                else:
                    # Only the controller stages accepted files; no worker can
                    # choose destinations beyond its exact output contract.
                    package = packages / tid
                    temporary = packages / (tid + ".partial")
                    temporary.mkdir()
                    try:
                        hashes = {name: stage(temporary, name, content) for name, content in files.items()}
                        os.rename(temporary, package)
                    except (OSError, HiveError, UnicodeError):
                        results[tid].update(status="blocked", reason="staging failed; partial package not accepted")
                        continue
                    draft_files[tid] = files
                    results[tid].update(status="reviewed", summary=summary, output_sha256=hashes,
                                        package="packages/" + tid)
        save()
    if all(row["status"] == "reviewed" for row in results.values()):
        try:
            state["final_review"] = review("final_review", {"goal": plan["goal"], "architecture": plan["architecture"],
                "contracts": list(table.values()), "shared_docs": shared, "proposed_outputs": draft_files})
            if state["final_review"]["approved"]:
                temporary = run_dir / "candidate.partial"
                temporary.mkdir()
                for files in draft_files.values():
                    for name, content in files.items():
                        stage(temporary, name, content)
                os.rename(temporary, run_dir / "accepted")
                state["status"] = "staged_for_chief"
            else:
                state["status"] = "blocked"
        except (HiveError, OSError, UnicodeError) as exc:
            state.update(status="blocked", reason=str(exc) if isinstance(exc, HiveError) else "integration staging failed")
    else:
        state.update(status="blocked", reason="one or more task contracts not accepted")
    save()
    return run_dir, state
