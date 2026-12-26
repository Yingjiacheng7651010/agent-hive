from pathlib import Path
import json
import subprocess
import sys
import unittest
from search import search

ROOT = Path(__file__).parent
SAMPLES = ROOT / "samples"

class SearchTests(unittest.TestCase):
    def test_multidocument(self):
        results = search(SAMPLES, "python")
        self.assertEqual({r["source"] for r in results}, {"chat.md", "project.md"})
        self.assertEqual({r["line"] for r in results}, {3})
    def test_chinese(self):
        results = search(SAMPLES, "知识条目")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["source"], "project.md")
        self.assertEqual(results[0]["line"], 5)
    def test_no_hit(self):
        self.assertEqual(search(SAMPLES, "nonexistent-marker"), [])
    def test_empty(self):
        with self.assertRaises(ValueError):
            search(SAMPLES, " ")
    def test_cli(self):
        result = subprocess.run([sys.executable, str(ROOT / "search.py"), "python"], capture_output=True, check=True, env={**__import__('os').environ, "PYTHONIOENCODING": "utf-8"})
        self.assertEqual(len(json.loads(result.stdout.decode("utf-8"))), 2)

if __name__ == "__main__":
    unittest.main()
