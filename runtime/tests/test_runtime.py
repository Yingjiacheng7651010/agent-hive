"""Local controller tests; no production account, API key or model used."""
import copy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from agent_hive_runtime import core, adapters

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "runtime/examples/mock_worker.py"
PLAN = json.loads((ROOT / "runtime/examples/demo-plan.json").read_text())


def config(max_calls=12):
    return {"max_calls": max_calls, "concurrency": 2, "repair_rounds": 1, "reviewer": "admin",
            "profiles": {role: {"kind": "command", "model": "fixture-" + role,
                                "argv": [sys.executable, str(FIXTURE)]}
                         for role in ("admin", "implementer", "writer")}}


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name).resolve()
        self.project = self.root / "project"
        self.project.mkdir()
        (self.project / "SPEC.md").write_text("add returns the sum.", encoding="utf-8")
        self.config = config()
        self.plan = copy.deepcopy(PLAN)

    def test_real_local_cli_processes_and_rework(self):
        run, state = core.run(self.project, self.config, self.plan, allow_command=True)
        self.assertEqual(state["status"], "staged_for_chief")
        self.assertEqual(len(state["calls"]), 10)
        self.assertEqual(len(state["tasks"]["implementation"]["attempts"]), 2)
        self.assertEqual(state["calls"][0]["stage"], "architecture_review")
        self.assertEqual(state["waves"], [["implementation", "notes"], ["tests"]])
        self.assertEqual((run / "accepted/calculator.py").read_text(), "def add(a, b):\n    return a + b\n")
        self.assertFalse((self.project / "calculator.py").exists())
        self.assertEqual(json.loads((run / "state.json").read_text())["status"], "staged_for_chief")

    def test_no_explicit_permission_no_calls_or_writes(self):
        with self.assertRaises(core.HiveError):
            core.run(self.project, self.config, self.plan)
        self.assertEqual([p.name for p in self.project.iterdir()], ["SPEC.md"])

    def test_cycles_and_missing_dependency(self):
        for deps in (["tests"], ["missing"]):
            value = copy.deepcopy(self.plan)
            value["tasks"][0]["depends_on"] = deps
            with self.subTest(deps=deps), self.assertRaises(core.HiveError):
                core.validate(self.config, value)

    def test_scope_collision_and_traversal(self):
        for path in ("Calculator.py", "calculator.py/child", "../private.txt", "C:/foo", ".env"):
            value = copy.deepcopy(self.plan)
            value["tasks"][1]["outputs"] = [path]
            with self.subTest(path=path), self.assertRaises(core.HiveError):
                core.validate(self.config, value)

    def test_reviewer_not_worker(self):
        self.plan["tasks"][0]["worker"] = self.config["reviewer"]
        with self.assertRaises(core.HiveError):
            core.validate(self.config, self.plan)

    def test_budget_exhausted_never_exceeds_limit(self):
        _, state = core.run(self.project, config(3), self.plan, allow_command=True)
        self.assertEqual(state["status"], "blocked")
        self.assertEqual(len(state["calls"]), 3)
        self.assertNotEqual(state["tasks"]["tests"]["status"], "reviewed")

    def test_missing_input_fails_before_calls(self):
        self.plan["shared_docs"] = ["missing.md"]
        with self.assertRaises(core.HiveError):
            core.run(self.project, self.config, self.plan, allow_command=True)
        self.assertFalse((self.project / ".agent-hive").exists())

    def test_secret_and_symlink_inputs_refused(self):
        (self.project / ".env").write_text("fake-secret", encoding="utf-8")
        with self.assertRaises(core.HiveError):
            core.read_document(self.project, ".env")
        external = self.root / "outside.md"
        external.write_text("outside", encoding="utf-8")
        try:
            (self.project / "link.md").symlink_to(external)
        except OSError:
            self.skipTest("symlink not available")
        with self.assertRaises(core.HiveError):
            core.read_document(self.project, "link.md")

    def test_existing_project_file_unmodified(self):
        path = self.project / "calculator.py"
        path.write_text("existing", encoding="utf-8")
        _, state = core.run(self.project, self.config, self.plan, allow_command=True)
        self.assertEqual(state["status"], "staged_for_chief")
        self.assertEqual(path.read_text(), "existing")

    def test_worker_cannot_write_extra_file(self):
        bad = {"summary": "unexpected", "files": [{"path": "outside.py", "content": "no"}]}
        with self.assertRaises(core.HiveError):
            core.worker_response(bad, ["calculator.py"])

    def test_reviewer_malformed_or_empty_rejection_refused(self):
        for response in ({"approved": "true", "findings": []}, {"approved": False, "findings": []},
                         {"approved": True, "findings": [], "extra": "x"}):
            with self.subTest(response=response), self.assertRaises(core.HiveError):
                core.reviewer_response(response)

    def test_architecture_rejection_never_dispatches(self):
        with patch.object(core, "invoke", return_value=({"approved": False, "findings": ["missing interface"]},
                                                        {"tokens": None, "reported_model": None})):
            _, state = core.run(self.project, self.config, self.plan, allow_command=True)
        self.assertEqual(state["status"], "blocked")
        self.assertEqual(len(state["calls"]), 1)
        self.assertTrue(all(t["status"] == "pending" for t in state["tasks"].values()))

    def test_cli_check_no_dispatch(self):
        conf = self.root / "config.json"
        pl = self.root / "plan.json"
        conf.write_text(json.dumps(self.config))
        pl.write_text(json.dumps(self.plan))
        result = subprocess.run([sys.executable, "-m", "agent_hive_runtime", "check",
                                 "--project", str(self.project), "--config", str(conf), "--plan", str(pl)],
                                cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["waves"], [["implementation", "notes"], ["tests"]])
        self.assertFalse((self.project / ".agent-hive").exists())

    def test_final_admin_rejection_blocks_integrated_candidate(self):
        def route(profile, payload, cwd, **kwargs):
            if payload["stage"] == "work":
                result = {"summary": "fixture", "files": [{"path": name, "content": "fixture"}
                          for name in payload["contract"]["outputs"]]}
            elif payload["stage"] == "final_review":
                result = {"approved": False, "findings": ["integration conflict"]}
            else:
                result = {"approved": True, "findings": []}
            return result, {"tokens": None, "reported_model": None}
        with patch.object(core, "invoke", side_effect=route):
            output, state = core.run(self.project, self.config, self.plan, allow_command=True)
        self.assertEqual(state["status"], "blocked")
        self.assertFalse((output / "accepted").exists())
        self.assertTrue((output / "packages/implementation/calculator.py").exists())

    def test_doctor_reports_presence_not_credentials(self):
        self.config["profiles"]["writer"] = {"kind": "openai-chat", "model": "fixture",
            "api_key_env": "HIVE_TEST_KEY", "endpoint": "https://example.org/chat/completions"}
        conf, pl = self.root / "config.json", self.root / "plan.json"
        conf.write_text(json.dumps(self.config))
        pl.write_text(json.dumps(self.plan))
        with patch.dict(os.environ, {"HIVE_TEST_KEY": "DUMMY_DO_NOT_PRINT"}):
            proc = subprocess.run([sys.executable, "-m", "agent_hive_runtime", "doctor",
                                   "--project", str(self.project), "--config", str(conf), "--plan", str(pl)],
                                  cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("DUMMY_DO_NOT_PRINT", proc.stdout)
        self.assertTrue(json.loads(proc.stdout)["profiles"]["writer"]["key_environment_present"])
        self.assertFalse((self.project / ".agent-hive").exists())

    def test_parallel_ready_workers_share_only_approved_doc(self):
        ready = threading.Barrier(2, timeout=4)
        names = []
        def route(profile, payload, cwd, **kwargs):
            if payload["stage"] == "work" and payload["contract"]["id"] in {"implementation","notes"}:
                self.assertEqual(set(payload["shared_docs"]), {"SPEC.md"})
                names.append(payload["contract"]["id"])
                ready.wait()
            if payload["stage"] == "work":
                return ({"summary": "fixture", "files": [{"path": name, "content": "fixture"}
                          for name in payload["contract"]["outputs"]]}, {"tokens": None, "reported_model": None})
            return {"approved": True, "findings": []}, {"tokens": None, "reported_model": None}
        with patch.object(core, "invoke", side_effect=route):
            _, state = core.run(self.project, self.config, self.plan, allow_command=True)
        self.assertEqual(state["status"], "staged_for_chief")
        self.assertEqual(set(names), {"implementation", "notes"})


class AdapterTests(unittest.TestCase):
    def test_transport_actual_loopback_chat_http(self):
        captured = []
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                captured.append((self.path, self.headers.get("Authorization"), payload))
                body = json.dumps({"model": "fixture-model", "choices": [{"finish_reason": "stop",
                    "message": {"content": '{"approved":true,"findings":[]}'}}], "usage": {"total_tokens": 23}}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            def log_message(self, *args):
                pass
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            profile = {"kind": "openai-chat", "model": "requested-fixture", "api_key_env": "HIVE_TEST_KEY",
                       "endpoint": f"http://127.0.0.1:{server.server_port}/chat/completions"}
            with patch.dict(os.environ, {"HIVE_TEST_KEY": "test-placeholder"}):
                with tempfile.TemporaryDirectory() as d:
                    result, usage = adapters.invoke(profile, {"stage": "architecture_review"}, Path(d), allow_api=True)
            self.assertTrue(result["approved"])
            self.assertEqual(usage["tokens"], 23)
            self.assertEqual(usage["reported_model"], "fixture-model")
            self.assertEqual(captured[0][0], "/chat/completions")
            self.assertEqual(captured[0][1], "Bearer test-placeholder")
            self.assertEqual(captured[0][2]["model"], "requested-fixture")
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

    def test_http_redirect_refused_without_second_request(self):
        paths = []
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                paths.append(self.path)
                self.rfile.read(int(self.headers["Content-Length"]))
                self.send_response(307)
                self.send_header("Location", "/other/chat/completions")
                self.end_headers()
            def log_message(self, *args):
                pass
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            profile = {"kind": "openai-chat", "model": "fixture",
                       "api_key_env": "HIVE_TEST_KEY",
                       "endpoint": f"http://127.0.0.1:{server.server_port}/chat/completions"}
            with patch.dict(os.environ, {"HIVE_TEST_KEY": "test-placeholder"}):
                with self.assertRaises(adapters.HiveError):
                    adapters.invoke(profile, {}, Path("."), allow_api=True)
            self.assertEqual(paths, ["/chat/completions"])
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

    def test_api_no_permission_and_endpoint_validation(self):
        bad = ["http://example.org/chat/completions", "https://x:y@example.org/chat/completions",
               "https://example.org/chat/completions?token=x", "https://example.org/other"]
        for value in bad:
            with self.subTest(value=value), self.assertRaises(adapters.HiveError):
                adapters.validate_endpoint(value)
        with self.assertRaises(adapters.HiveError):
            adapters.invoke({"kind":"openai-chat"}, {}, Path("."))

    def test_native_codex_constructs_read_only_command(self):
        with tempfile.TemporaryDirectory() as temp:
            def fake(argv, **kwargs):
                self.assertIn("read-only", argv)
                self.assertIn("--ignore-user-config", argv)
                self.assertIn("--ephemeral", argv)
                self.assertNotIn("--dangerously-bypass-approvals-and-sandbox", argv)
                self.assertNotIn("PRIVATE DOCUMENT", " ".join(argv))
                self.assertFalse(kwargs["shell"])
                path = Path(argv[argv.index("--output-last-message") + 1])
                path.write_text('{"approved":true,"findings":[]}', encoding="utf-8")
                return subprocess.CompletedProcess(argv, 0, b"")
            with patch.object(adapters.subprocess, "run", side_effect=fake):
                result, usage = adapters.invoke({"kind":"codex-cli","model":"test-model"},
                    {"doc":"PRIVATE DOCUMENT"}, Path(temp), allow_command=True, allow_api=True)
            self.assertTrue(result["approved"])
            self.assertIsNone(usage["reported_model"])

    def test_native_gemini_passes_doc_via_stdin(self):
        def fake(argv, **kwargs):
            self.assertIn("plan", argv)
            self.assertIn("json", argv)
            self.assertNotIn("PRIVATE DOCUMENT", " ".join(argv))
            self.assertIn(b"PRIVATE DOCUMENT", kwargs["input"])
            return subprocess.CompletedProcess(argv, 0,
                       b'{"response":"{\\"approved\\":true,\\"findings\\":[]}"}')
        with tempfile.TemporaryDirectory() as temp, patch.object(adapters.subprocess, "run", side_effect=fake):
            result, _ = adapters.invoke({"kind":"gemini-cli","model":"test-model"},
                    {"doc":"PRIVATE DOCUMENT"}, Path(temp), allow_command=True, allow_api=True)
        self.assertTrue(result["approved"])

    def test_claude_cli_restricted_stdin_and_response(self):
        def fake(argv, **kwargs):
            self.assertIn("--restricted", argv)
            self.assertIn("--strict-mcp-config", argv)
            self.assertIn("--no-session-persistence", argv)
            self.assertIn("--no-chrome", argv)
            self.assertEqual(argv[argv.index("--tools") + 1], "")
            self.assertNotIn("PRIVATE DOCUMENT", " ".join(argv))
            self.assertIn(b"PRIVATE DOCUMENT", kwargs["input"])
            mcp_path = Path(argv[argv.index("--mcp-config") + 1])
            self.assertEqual(json.loads(mcp_path.read_text(encoding="utf-8")), {"mcpServers": {}})
            body = {"subtype":"success","is_error":False,
                    "result":json.dumps({"approved":True,"findings":[]}),
                    "modelUsage":{"fixture-claude":{}}}
            return subprocess.CompletedProcess(argv, 0, json.dumps(body).encode())
        with tempfile.TemporaryDirectory() as temp, patch.object(adapters.subprocess, "run", side_effect=fake):
            result, usage = adapters.invoke({"kind":"claude-cli","model":"fixture"},
                    {"doc":"PRIVATE DOCUMENT"}, Path(temp), allow_command=True, allow_api=True)
        self.assertTrue(result["approved"])
        self.assertEqual(usage["reported_model"], "fixture-claude")

    def test_claude_cli_error_envelope_refused(self):
        body = {"subtype":"error","is_error":True,"result":json.dumps({"approved":True,"findings":[]})}
        with tempfile.TemporaryDirectory() as temp, patch.object(adapters.subprocess, "run",
            return_value=subprocess.CompletedProcess(["claude"],0,json.dumps(body).encode())):
            with self.assertRaises(adapters.HiveError):
                adapters.invoke({"kind":"claude-cli","model":"fixture"}, {}, Path(temp),
                                allow_command=True, allow_api=True)

    def test_duplicate_json_refused(self):
        with self.assertRaises(adapters.HiveError):
            adapters.parse_object('{"approved":true,"approved":false}')

    def test_native_cli_requires_both_authorizations(self):
        for kind in ("codex-cli", "gemini-cli", "claude-cli"):
            with self.subTest(kind=kind), self.assertRaises(adapters.HiveError):
                adapters.invoke({"kind": kind, "model": "fixture"}, {}, Path("."), allow_command=True)


if __name__ == "__main__":
    unittest.main()
