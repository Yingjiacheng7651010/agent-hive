"""Behavioral checks for the deterministic ledger helper, not model behavior."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "skills" / "agent-hive" / "scripts" / "check_plan.py"
SPEC = importlib.util.spec_from_file_location("ledger", CLI)
ledger = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ledger)


def task(ident, depends=(), writes=(), **overrides):
    return dict(id=ident, objective="Create or check output", owner="chief",
                depends_on=list(depends), write_scope=list(writes), artifact=f"result {ident}",
                checks=[{"id": "test", "requirement": "observable result"}],
                status="pending", approval="not-required", evidence=[], repairs_used=0) | overrides


def plan(*tasks, mode="execute", limit=2):
    return {"mode": mode, "goal": "Test goal", "repair_limit": limit, "tasks": list(tasks)}


def passing(t):
    t = copy.deepcopy(t)
    t["status"] = "passed"
    t["evidence"] = [{"check_id": c["id"], "result": "pass", "detail": "actual result recorded"}
                     for c in t["checks"]]
    return t


class LedgerTests(unittest.TestCase):
    def test_ready_waves_and_dependency_gate(self):
        a, b, c = task("A", writes=["src/a.py"]), task("B", writes=["test.py"]), task("C", ["A", "B"])
        self.assertEqual(ledger.check_plan(plan(a, b, c))["ready"], ["A", "B"])
        self.assertEqual(ledger.check_plan(plan(passing(a), b, c))["ready"], ["B"])
        self.assertEqual(ledger.check_plan(plan(passing(a), passing(b), c))["ready"], ["C"])
        self.assertTrue(ledger.check_plan(plan(passing(a), passing(b), passing(c)))["all_passed_recorded"])

    def test_modes_never_dispatch(self):
        for mode in ("plan", "advisory"):
            with self.subTest(mode=mode):
                self.assertEqual(ledger.check_plan(plan(task("A"), mode=mode))["ready"], [])

    def test_pending_and_denied_approval(self):
        a = task("A", approval="pending")
        b = task("B", approval="denied")
        result = ledger.check_plan(plan(a, b, task("C", ["B"])))
        self.assertEqual(result["ready"], [])
        self.assertIn("A", result["waiting"])
        self.assertEqual(set(result["blocked"]), {"B", "C"})

    def test_approval_requires_real_record_field(self):
        with self.assertRaises(ledger.PlanError):
            ledger.check_plan(plan(task("A", approval="approved")))
        self.assertEqual(ledger.check_plan(plan(task("A", approval="approved", approval_record="user decision ref")))["ready"], ["A"])

    def test_running_without_approval_invalid(self):
        with self.assertRaises(ledger.PlanError):
            ledger.check_plan(plan(task("A", status="running", approval="pending")))

    def test_invalid_graphs(self):
        for value in (plan(task("A", ["B"])), plan(task("A", ["B"]), task("B", ["A"])),
                      plan(task("A", ["A"])), plan(task("A"), task("A")),
                      plan(task("A", ["B", "B"]), task("B"))):
            with self.subTest(value=value), self.assertRaises(ledger.PlanError):
                ledger.check_plan(value)

    def test_blocked_or_skipped_propagate(self):
        for state in ("blocked", "skipped"):
            result = ledger.check_plan(plan(task("A", status=state), task("B", ["A"]),
                                            task("C", ["B"]), task("D")))
            self.assertEqual(result["ready"], ["D"])
            self.assertEqual(set(result["blocked"]), {"A", "B", "C"})

    def test_scope_conflict_serialized(self):
        result = ledger.check_plan(plan(task("A", writes=["SRC"]), task("B", writes=["src/core.py"]),
                                        task("C", writes=["docs/guide.md"]), task("D")))
        self.assertEqual(result["ready"], ["A", "C", "D"])
        self.assertIn("B", result["waiting"])

    def test_overlapping_active_tasks_invalid(self):
        with self.assertRaises(ledger.PlanError):
            ledger.check_plan(plan(task("A", writes=["src"], status="running"),
                                   task("B", writes=["src/x"], status="review")))

    def test_running_blocks_new_conflicting_scope(self):
        result = ledger.check_plan(plan(task("A", writes=["src/x"]),
                                        task("B", writes=["src"], status="running"),
                                        task("C", writes=["other"])))
        self.assertEqual(result["ready"], ["C"])

    def test_invalid_write_scope_paths(self):
        for path in ("../elsewhere", "a/../x", "/x", "C:/x", "a\\x", "x//y", "foo.", "foo/*", "."):
            with self.subTest(path=path), self.assertRaises(ledger.PlanError):
                ledger.check_plan(plan(task("A", writes=[path])))

    def test_pass_requires_all_real_recorded_checks(self):
        a = task("A", status="passed")
        for evidence in ([], [{"check_id": "test", "result": "fail", "detail": "failed"}],
                         [{"check_id": "test", "result": "skipped", "detail": "no tools"}],
                         [{"check_id": "test", "result": "pass", "detail": ""}],
                         [{"check_id": "other", "result": "pass", "detail": "output"}]):
            with self.subTest(evidence=evidence), self.assertRaises(ledger.PlanError):
                ledger.check_plan(plan(a | {"evidence": evidence}))

    def test_dependency_cannot_be_bypassed_by_passed_status(self):
        with self.assertRaises(ledger.PlanError):
            ledger.check_plan(plan(task("A"), passing(task("B", ["A"]))))

    def test_repairs_exhausted_requires_blocked(self):
        self.assertEqual(ledger.check_plan(plan(task("A", status="revise", repairs_used=1)))["ready"], ["A"])
        with self.assertRaises(ledger.PlanError):
            ledger.check_plan(plan(task("A", status="revise", repairs_used=2)))
        self.assertEqual(ledger.check_plan(plan(task("A", status="blocked", repairs_used=2)))["ready"], [])

    def test_malformed_types_fail_cleanly(self):
        for value in (None, [], {"mode": []}, plan(task("A", status=[])), plan(task("A", repairs_used=True)),
                      plan(task("A", approval=[])), plan(task("A", writes=[None]))):
            with self.subTest(value=value), self.assertRaises(ledger.PlanError):
                ledger.check_plan(value)

    def test_cli_real_installed_entrypoint_and_read_only(self):
        import install_skill
        with tempfile.TemporaryDirectory(prefix=".chief-ledger-test-", dir=ROOT) as path:
            project = Path(path).resolve()
            directory = install_skill.install("codex", project)
            path = project / "ledger.json"
            path.write_text(json.dumps(plan(task("A"))), encoding="utf-8")
            before = path.read_bytes()
            result = subprocess.run([sys.executable, str(directory / "scripts" / "check_plan.py"),
                                     str(path)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["ready"], ["A"])
            self.assertEqual(path.read_bytes(), before)
            path.write_text('{"mode":"execute","mode":"plan"}', encoding="utf-8")
            result = subprocess.run([sys.executable, str(directory / "scripts" / "check_plan.py"),
                                     str(path)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 2)
            self.assertIn("duplicate JSON key", result.stderr)


if __name__ == "__main__":
    unittest.main()
