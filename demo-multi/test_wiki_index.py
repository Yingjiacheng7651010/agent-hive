"""Independent acceptance tests for the public wiki_index contract."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from wiki_index import build_index, search

CLI = Path(__file__).with_name("wiki_index.py")


class WikiIndexAcceptance(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "docs"
        self.root.mkdir()

    def write(self, relative, content, *, bom=False):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8-sig" if bom else "utf-8")
        return path

    def run_cli(self, root, query):
        return subprocess.run(
            [sys.executable, str(CLI), str(root), query],
            capture_output=True,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            check=False,
        )

    def test_duplicate_merge_normalizes_whitespace_preserves_sources(self):
        self.write("z.md", "Same  phrase\ncontinued.\n\nSame phrase continued.\n")
        self.write("a.md", "# Heading\n\nSame phrase  continued.\n\nDifferent sentence.")
        expected = {
            "text": "Same phrase continued.",
            "sources": [
                {"file": "a.md", "line": 3},
                {"file": "z.md", "line": 1},
                {"file": "z.md", "line": 4},
            ],
        }
        self.assertEqual(build_index(self.root), [
            expected,
            {"text": "Different sentence.", "sources": [{"file": "a.md", "line": 5}]},
        ])

    def test_nested_files_order_and_non_markdown_excluded(self):
        self.write("z.md", "Third\n\nFourth")
        self.write("nested/b.md", "Second")
        self.write("a.md", "First")
        self.write("skip.txt", "Should never appear")
        self.assertEqual(build_index(self.root), [
            {"text": "First", "sources": [{"file": "a.md", "line": 1}]},
            {"text": "Second", "sources": [{"file": "nested/b.md", "line": 1}]},
            {"text": "Third", "sources": [{"file": "z.md", "line": 1}]},
            {"text": "Fourth", "sources": [{"file": "z.md", "line": 3}]},
        ])

    def test_utf8_bom_and_chinese_with_line_numbers(self):
        self.write("utf8.md", "# 中文标题\n\n知识库支持中文检索。\n", bom=True)
        self.assertEqual(build_index(self.root), [
            {"text": "知识库支持中文检索。", "sources": [{"file": "utf8.md", "line": 3}]}
        ])

    def test_case_sensitive_merge_and_casefold_search(self):
        self.write("one.md", "Python supports SQLite.\n\npython supports sqlite.\n\nPython only.")
        index = build_index(self.root)
        self.assertEqual(len(index), 3)
        self.assertEqual(search(index, "  pYtHoN   SQLIte "), index[:2])
        self.assertEqual(search(index, "missing"), [])

    def test_search_rejects_empty_and_whitespace(self):
        index = build_index(self.root)
        for query in ("", " ", "\t\n"):
            with self.subTest(query=query), self.assertRaises(ValueError):
                search(index, query)

    def test_heading_only_and_empty_documents_excluded(self):
        self.write("headings.md", "# Heading\n## Second heading\n\n### Last heading\n")
        self.write("blank.md", " \n\n\t\n")
        self.assertEqual(build_index(self.root), [])

    def test_cli_valid_query_and_no_hits(self):
        self.write("中文.md", "# 标题\n\n中文知识库 Python。")
        result = self.run_cli(self.root, "python")
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", errors="replace"))
        self.assertEqual(json.loads(result.stdout.decode("utf-8")), [
            {"text": "中文知识库 Python。", "sources": [{"file": "中文.md", "line": 3}]}
        ])
        no_hit = self.run_cli(self.root, "unknown")
        self.assertEqual(no_hit.returncode, 0)
        self.assertEqual(json.loads(no_hit.stdout.decode("utf-8")), [])

    def test_cli_invalid_root_and_query_exit_two(self):
        for root, query in ((self.root / "missing", "x"), (self.root, "  ")):
            with self.subTest(root=root, query=query):
                result = self.run_cli(root, query)
                self.assertEqual(result.returncode, 2, result.stderr.decode("utf-8", errors="replace"))

    def test_cli_invalid_utf8_exit_two(self):
        (self.root / "broken.md").write_bytes(b"\xff\xfe\xff")
        result = self.run_cli(self.root, "broken")
        self.assertEqual(result.returncode, 2, result.stderr.decode("utf-8", errors="replace"))

    def test_symlink_files_and_directories_are_not_followed(self):
        outside = Path(self.temp.name) / "outside"
        outside.mkdir()
        target = outside / "external.md"
        target.write_text("Must not appear", encoding="utf-8")
        try:
            (self.root / "alias.md").symlink_to(target)
            (self.root / "alias-dir").symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"Symlinks unavailable: {exc}")
        self.write("safe.md", "Included")
        self.assertEqual(build_index(self.root), [
            {"text": "Included", "sources": [{"file": "safe.md", "line": 1}]}
        ])


if __name__ == "__main__":
    unittest.main()
