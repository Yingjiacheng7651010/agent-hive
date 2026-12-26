"""Deterministic local process fixture. This is NOT a model."""
import json
import sys

request = json.load(sys.stdin)
stage = request["stage"]
if stage == "work":
    task = request["contract"]
    if task["id"] == "implementation":
        # Deliberate first proposal defect; administrator rejects it.
        code = "def add(a, b):\n    return a - b\n" if not request["review_feedback"] else "def add(a, b):\n    return a + b\n"
        files = [{"path": "calculator.py", "content": code}]
    elif task["id"] == "tests":
        assert "return a + b" in request["dependency_outputs"]["implementation"]["calculator.py"]
        files = [{"path": "test_calculator.py",
                  "content": "import unittest\nfrom calculator import add\n\nclass TestAdd(unittest.TestCase):\n    def test_add(self):\n        self.assertEqual(add(2, 3), 5)\n"}]
    else:
        files = [{"path": path, "content": "Shared context: " + next(iter(request["shared_docs"].values()), "")}
                 for path in task["outputs"]]
    print(json.dumps({"files": files, "summary": "Fixture proposal; not an AI model."}))
else:
    files = request.get("proposed_files", {})
    if stage == "task_review" and "return a - b" in files.get("calculator.py", ""):
        print(json.dumps({"approved": False, "findings": ["add must return the sum, not the difference"]}))
    else:
        print(json.dumps({"approved": True, "findings": []}))
