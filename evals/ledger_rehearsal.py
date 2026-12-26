"""Execute a small, deliberate failure/recovery rehearsal without a model/API."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def task(ident, deps, requirement):
    return {"id": ident, "objective": requirement, "owner": "chief (single-process rehearsal)",
            "depends_on": deps, "write_scope": [], "artifact": "observed CLI output",
            "checks": [{"id": "accept", "requirement": requirement}], "status": "pending",
            "repairs_used": 0, "approval": "not-required", "evidence": []}


def main():
    cases = [task("search", [], "two source documents"),
             task("verify", ["search"], "all sources include correct line numbers")]
    plan = {"mode": "execute", "goal": "Verify existing demo search", "repair_limit": 2, "tasks": cases}
    records = []
    with tempfile.TemporaryDirectory(prefix="chief-rehearsal-") as temp:
        ledger = Path(temp) / "ledger.json"

        def inspect(label):
            ledger.write_text(json.dumps(plan), encoding="utf-8")
            res = subprocess.run([sys.executable, str(ROOT / "scripts/check_plan.py"), str(ledger)],
                                 check=True, capture_output=True, text=True)
            state = json.loads(res.stdout)
            records.append({"step": label, "state": state})
            return state

        def run(query):
            proc = subprocess.run([sys.executable, str(ROOT / "demo/search.py"), query],
                                  check=True, capture_output=True)
            hits = json.loads(proc.stdout.decode("utf-8"))
            records.append({"command": ["python", "demo/search.py", query],
                            "exit_code": proc.returncode, "output": hits})
            return hits

        assert inspect("initial")["ready"] == ["search"]
        # Deliberate bad query to exercise acceptance failure, NOT a model error.
        wrong = run("nonexistent-marker")
        assert len(wrong) != 2
        cases[0].update(status="revise", evidence=[{"check_id": "accept", "result": "fail",
                                                     "detail": f"{len(wrong)} hits, expected 2"}])
        state = inspect("failure blocks dependent")
        assert state["ready"] == ["search"] and "verify" in state["waiting"]
        cases[0].update(status="running", repairs_used=1, evidence=[])
        hits = run("Python")
        assert {h["source"] for h in hits} == {"chat.md", "project.md"}
        cases[0].update(status="passed", evidence=[{"check_id": "accept", "result": "pass",
                                                     "detail": "CLI exit 0, two expected source files"}])
        assert inspect("repair accepted")["ready"] == ["verify"]
        # Independently specified assertion, same local process: no subagent claim.
        assert all(h["line"] == 3 for h in hits)
        cases[1].update(status="passed", evidence=[{"check_id": "accept", "result": "pass",
                                                     "detail": "both observed source lines equal 3"}])
        assert inspect("final")["all_passed_recorded"]
    print(json.dumps({"scope": "deterministic ledger + existing CLI, no model or paid API",
                      "records": records}, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
