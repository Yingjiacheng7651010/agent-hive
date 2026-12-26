"""Project-only installer acceptance tests; no agent or paid API invoked."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

try:
    from scripts import install_skill as installer
except ImportError:
    import install_skill as installer

CLI = Path(__file__).with_name("install_skill.py").resolve()


class InstallerTests(unittest.TestCase):
    def setUp(self):
        # On Windows, the default temporary directory may live under AppData,
        # which the project-only installer deliberately rejects. Put disposable
        # project fixtures under the checked-out repository instead.
        temp = tempfile.TemporaryDirectory(
            prefix=".chief-install-test-", dir=CLI.parent.parent
        )
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.project = self.root / "my project"
        self.project.mkdir()
        self.source = self.root / "canonical"
        self.source.mkdir()
        self.skill_bytes = b"---\nname: agent-hive\ndescription: A local test skill.\n---\n"
        (self.source / "SKILL.md").write_bytes(self.skill_bytes)
        (self.source / "references").mkdir()
        (self.source / "references" / "flow.md").write_bytes(b"reference\n")

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(CLI), *map(str, args)],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"},
        )

    def test_all_hosts_have_declared_project_paths(self):
        expected = {
            "codex": ".agents/skills",
            "claude-code": ".claude/skills",
            "cursor": ".cursor/skills",
            "opencode": ".opencode/skills",
            "gemini-cli": ".gemini/skills",
            "qwen-code": ".qwen/skills",
            "github-copilot": ".github/skills",
            "cline": ".cline/skills",
            "roo-code": ".roo/skills",
            "windsurf": ".windsurf/skills",
            "devin-local": ".devin/skills",
            "grok-build": ".grok/skills",
            "openclaw": "skills",
        }
        self.assertEqual(installer.HOSTS, expected)
        for host, rel in expected.items():
            with self.subTest(host=host):
                result = installer.install(host, self.project, source=self.source, dry_run=True)
                self.assertEqual(result, self.project / rel / "agent-hive")
                self.assertFalse(result.exists())
        self.assertEqual(list(self.project.iterdir()), [])

    def test_all_hosts_actual_fixture_copies(self):
        for host, rel in installer.HOSTS.items():
            with self.subTest(host=host):
                target = self.root / host
                target.mkdir()
                destination = installer.install(host, target, source=self.source)
                self.assertEqual(destination, target / rel / "agent-hive")
                self.assertEqual((destination / "SKILL.md").read_bytes(), self.skill_bytes)

    def test_all_hosts_copy_canonical_routing_and_helper(self):
        for host in installer.HOSTS:
            with self.subTest(host=host):
                target = self.root / ("canonical-" + host)
                target.mkdir()
                destination = installer.install(host, target)
                for rel in ("SKILL.md", "references/work-plan.md", "references/routing.md",
                            "scripts/check_plan.py"):
                    self.assertEqual((destination / rel).read_bytes(),
                                     (installer.SOURCE / rel).read_bytes())

    def test_reparse_point_refused_even_without_symlink_privilege(self):
        parent = self.project / ".agents"
        parent.mkdir()
        real_lstat = Path.lstat

        def fake_lstat(path, *args, **kwargs):
            actual = real_lstat(path, *args, **kwargs)
            if path == parent:
                return SimpleNamespace(st_mode=actual.st_mode, st_file_attributes=0x400)
            return actual

        with patch.object(Path, "lstat", fake_lstat), self.assertRaises(installer.InstallError):
            installer.install("codex", self.project, source=self.source)
        self.assertEqual(list(parent.iterdir()), [])

    def test_install_copies_entire_skill_without_unrelated_changes(self):
        other = self.project / "keep.txt"
        other.write_bytes(b"untouched")
        destination = installer.install("codex", self.project, source=self.source)
        self.assertEqual((destination / "SKILL.md").read_bytes(), self.skill_bytes)
        self.assertEqual((destination / "references" / "flow.md").read_bytes(), b"reference\n")
        self.assertEqual({p.name for p in self.project.iterdir()}, {"keep.txt", ".agents"})
        self.assertEqual(other.read_bytes(), b"untouched")

    def test_existing_destination_never_overwritten(self):
        destination = self.project / ".agents" / "skills" / "agent-hive"
        destination.mkdir(parents=True)
        original = destination / "SKILL.md"
        original.write_bytes(b"existing")
        for dry in (True, False):
            with self.subTest(dry=dry), self.assertRaises(installer.InstallError):
                installer.install("codex", self.project, dry_run=dry, source=self.source)
        self.assertEqual(original.read_bytes(), b"existing")

    def test_existing_other_skill_is_preserved(self):
        other = self.project / ".claude" / "skills" / "other" / "SKILL.md"
        other.parent.mkdir(parents=True)
        other.write_bytes(b"keep")
        destination = installer.install("claude", self.project, source=self.source)
        self.assertEqual(destination, self.project / ".claude" / "skills" / "agent-hive")
        self.assertEqual(other.read_bytes(), b"keep")

    def test_parent_file_conflict_is_refused(self):
        (self.project / ".agents").write_bytes(b"not directory")
        with self.assertRaises(installer.InstallError):
            installer.install("codex", self.project, source=self.source)
        self.assertEqual((self.project / ".agents").read_bytes(), b"not directory")

    def test_invalid_root_target_and_missing_source_are_refused(self):
        for path in (self.project / "nonexistent", Path.home(), Path(self.root.anchor), self.source):
            with self.subTest(path=path), self.assertRaises(installer.InstallError):
                installer.install("codex", path, source=self.source)
        with self.assertRaises(installer.InstallError):
            installer.install("codex", self.project / ".." / self.project.name, source=self.source)
        (self.source / "SKILL.md").unlink()
        with self.assertRaises(installer.InstallError):
            installer.install("codex", self.project, source=self.source)
        self.assertEqual(list(self.project.iterdir()), [])

    def test_refuses_home_and_appdata_even_when_existing(self):
        fake_home = self.root / "fake-home"
        appdata_project = fake_home / "AppData" / "Local" / "Temp" / "existing-project"
        appdata_project.mkdir(parents=True)
        with patch.object(Path, "home", return_value=fake_home):
            for destination in (fake_home, appdata_project):
                with self.subTest(destination=destination), self.assertRaises(installer.InstallError):
                    installer.install("codex", destination, source=self.source)
        self.assertEqual(list(appdata_project.iterdir()), [])
        self.assertFalse((fake_home / ".agents").exists())

    def test_unknown_host_is_refused(self):
        with self.assertRaises(installer.InstallError):
            installer.install("not-a-host", self.project, source=self.source)
        self.assertEqual(list(self.project.iterdir()), [])

    def test_build_cache_files_excluded(self):
        cache = self.source / "__pycache__"
        cache.mkdir()
        (cache / "temp.pyc").write_bytes(b"cache")
        (self.source / "leftover.pyc").write_bytes(b"cache")
        destination = installer.install("gemini", self.project, source=self.source)
        self.assertFalse((destination / "__pycache__").exists())
        self.assertFalse((destination / "leftover.pyc").exists())

    def symlink_or_skip(self, link, target, *, directory=False):
        try:
            link.symlink_to(target, target_is_directory=directory)
        except (NotImplementedError, OSError) as exc:
            self.skipTest(f"Symlink creation unavailable: {exc}")

    def test_refuses_destination_parent_symlink(self):
        outside = self.root / "outside"
        outside.mkdir()
        self.symlink_or_skip(self.project / ".agents", outside, directory=True)
        with self.assertRaises(installer.InstallError):
            installer.install("codex", self.project, source=self.source)
        self.assertEqual(list(outside.iterdir()), [])

    def test_refuses_dangling_destination_symlink(self):
        parent = self.project / ".agents" / "skills"
        parent.mkdir(parents=True)
        missing = self.root / "missing-target"
        self.symlink_or_skip(parent / "agent-hive", missing, directory=True)
        with self.assertRaises(installer.InstallError):
            installer.install("codex", self.project, source=self.source)
        self.assertFalse(missing.exists())

    def test_refuses_source_symlink(self):
        outside = self.root / "external.md"
        outside.write_bytes(b"do not copy this")
        self.symlink_or_skip(self.source / "references" / "external.md", outside)
        with self.assertRaises(installer.InstallError):
            installer.install("codex", self.project, source=self.source)
        self.assertEqual(list(self.project.iterdir()), [])

    def test_actual_cli_dry_run_and_full_copy(self):
        dry = self.run_cli("--host", "copilot", "--project", self.project, "--dry-run")
        self.assertEqual(dry.returncode, 0, dry.stderr)
        destination = self.project / ".github" / "skills" / "agent-hive"
        self.assertIn(str(destination), dry.stdout)
        self.assertFalse(destination.exists())
        real = self.run_cli("--host", "copilot", "--project", self.project)
        self.assertEqual(real.returncode, 0, real.stderr)
        self.assertIn(str(destination), real.stdout)
        self.assertEqual((destination / "SKILL.md").read_bytes(), (installer.SOURCE / "SKILL.md").read_bytes())
        self.assertEqual(
            self.run_cli("--host", "copilot", "--project", self.project).returncode, 2
        )

    def test_actual_cli_list_and_unknown_host(self):
        listed = self.run_cli("--list-hosts")
        self.assertEqual(listed.returncode, 0, listed.stderr)
        for host, path in installer.HOSTS.items():
            self.assertIn(f"{host}: {path}/agent-hive/", listed.stdout)
        wrong = self.run_cli("--host", "not-a-host", "--project", self.project)
        self.assertEqual(wrong.returncode, 2)
        self.assertEqual(list(self.project.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
