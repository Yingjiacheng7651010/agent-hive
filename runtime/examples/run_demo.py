"""Exercise the actual CLI, local processes and review/rework without any API."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
WORKER = Path(__file__).with_name("mock_worker.py").resolve()
COMMAND = [sys.executable, str(WORKER)]
CONFIG = {"max_calls": 12, "concurrency": 2, "repair_rounds": 1,
          "reviewer": "admin", "profiles": {
              role: {"kind": "command", "model": "fixture-" + role, "argv": COMMAND}
              for role in ("admin", "implementer", "writer")}}
PLAN = Path(__file__).with_name("demo-plan.json").resolve()


def main():
    with tempfile.TemporaryDirectory(prefix=".hive-example-", dir=ROOT) as temp:
        root = Path(temp).resolve()
        project = root / "project"
        project.mkdir()
        (project / "SPEC.md").write_text("add returns the sum of its two arguments.", encoding="utf-8")
        config = root / "config.json"
        config.write_text(json.dumps(CONFIG), encoding="utf-8")
        cmd = [sys.executable, "-m", "agent_hive_runtime", "run", "--project", str(project),
               "--config", str(config), "--plan", str(PLAN), "--allow-command"]
        result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError("fixture controller failed: " + result.stderr + result.stdout)
        receipt = json.loads(result.stdout)
        run = Path(receipt["run"])
        state = json.loads((run / "state.json").read_text(encoding="utf-8"))
        assert state["status"] == "staged_for_chief"
        assert len(state["tasks"]["implementation"]["attempts"]) == 2
        assert state["tasks"]["implementation"]["attempts"][0]["review"]["approved"] is False
        assert state["tasks"]["implementation"]["attempts"][1]["review"]["approved"] is True
        assert not (project / "calculator.py").exists()
        # Only the chief runs the staged code; the controller never executed it.
        tests = subprocess.run([sys.executable, "-m", "unittest", "-v", "test_calculator.py"],
                               cwd=run / "accepted", capture_output=True, check=True, text=True)
        print(json.dumps({"scope": "local deterministic process fixtures, not AI models",
                          "state": state, "staged_real_test": {"exit_code": tests.returncode,
                          "output": tests.stderr.strip()}}, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
