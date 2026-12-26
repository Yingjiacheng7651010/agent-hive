#!/usr/bin/env python3
"""Copy the canonical Agent-Hive Lite into an explicitly selected project.

No host executable is invoked, no global config is changed, and existing skill
directories are never overwritten. Use --dry-run to validate and preview.
"""
import argparse
import os
from pathlib import Path
import shutil
import stat
import sys

SKILL_NAME = "agent-hive"
SOURCE = Path(__file__).resolve().parent.parent / "skills" / SKILL_NAME

# Paths checked against each vendor's project/workspace skill documentation.
HOSTS = {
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
ALIASES = {
    "claude": "claude-code",
    "gemini": "gemini-cli",
    "qwen": "qwen-code",
    "copilot": "github-copilot",
    "roo": "roo-code",
    "devin": "devin-local",
    "grok": "grok-build",
}
# Also prevent an explicitly selected home or user config directory from being
# mistaken for a project. Other target folders remain the user's responsibility.
HOME_CONFIG_DIRS = {".agents", ".codex", ".claude", ".cursor", ".opencode",
                    ".gemini", ".qwen", ".github", ".copilot", ".cline",
                    ".clinerules", ".roo", ".windsurf", ".devin", ".grok",
                    ".openclaw", ".config", "AppData"}


class InstallError(ValueError):
    """Unsafe or unusable install input."""


def _kind(path):
    """No link following; includes Windows junctions and dangling links."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if (stat.S_ISLNK(info.st_mode) or
            getattr(info, "st_file_attributes", 0) &
            getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)):
        raise InstallError(f"Symbolic link or reparse point is not allowed: {path}")
    if stat.S_ISDIR(info.st_mode):
        return "directory"
    if stat.S_ISREG(info.st_mode):
        return "file"
    raise InstallError(f"Special filesystem entry is not allowed: {path}")


def _absolute(path):
    raw = Path(path).expanduser()
    if ".." in raw.parts:
        raise InstallError("Use an explicit project path without '..' segments.")
    if os.name == "nt" and (raw.drive.startswith("\\\\") or
                             (raw.drive and not raw.is_absolute())):
        raise InstallError("Use an ordinary absolute local path, not UNC/device or drive-relative paths.")
    return raw if raw.is_absolute() else Path.cwd() / raw


def _require_real_dir(path):
    # Inspect root and every component, rather than resolving a link away.
    for part in reversed((path, *path.parents)):
        if _kind(part) != "directory":
            raise InstallError(f"Expected an existing directory: {part}")
    return path.resolve(strict=True)


def _project_root(project):
    project = _require_real_dir(_absolute(project))
    home = Path.home().resolve()
    if project == Path(project.anchor) or project == home:
        raise InstallError("The filesystem root or your home is not a project. Select a specific project directory.")
    try:
        rel = project.relative_to(home)
    except ValueError:
        rel = None
    if rel is not None and rel.parts and rel.parts[0].casefold() in {
            name.casefold() for name in HOME_CONFIG_DIRS}:
        raise InstallError(f"Refusing to install inside a user-level configuration directory: {project}")
    if ".git" in (part.casefold() for part in project.parts):
        raise InstallError("Refusing to install inside Git internals.")
    return project


def _source_entries(source):
    """Enumerate trusted regular files/directories without traversing links."""
    if _kind(source / "SKILL.md") != "file":
        raise InstallError(f"Missing canonical SKILL.md: {source}")
    entries = []

    def walk(directory):
        for child in sorted(directory.iterdir(), key=lambda p: p.name):
            kind = _kind(child)
            # Build artifacts do not belong in a packaged skill.
            if child.name in {".git", "__pycache__"} or child.suffix in {".pyc", ".pyo"}:
                continue
            if kind is None:
                raise InstallError(f"Source changed during inspection: {child}")
            entries.append((child.relative_to(source), kind))
            if kind == "directory":
                walk(child)

    walk(source)
    return entries


def _check_destination_parents(project, destination):
    path = project
    for part in destination.relative_to(project).parts[:-1]:
        path = path / part
        kind = _kind(path)
        if kind is not None and kind != "directory":
            raise InstallError(f"Host skill parent is not a directory: {path}")


def install(host, project, *, dry_run=False, source=SOURCE):
    """Return the exact destination; raise on conflicts or unsafe paths."""
    host = ALIASES.get(host, host)
    if host not in HOSTS:
        raise InstallError(f"Unknown host: {host}")
    project = _project_root(project)
    source = _require_real_dir(_absolute(source))
    if project == source or source in project.parents:
        raise InstallError("Do not install a skill inside its own canonical source.")
    entries = _source_entries(source)
    destination = project / HOSTS[host] / SKILL_NAME
    if source == destination or destination in source.parents:
        raise InstallError("Do not install over the canonical source.")
    _check_destination_parents(project, destination)
    if _kind(destination) is not None:
        raise InstallError(f"Destination already exists; nothing overwritten: {destination}")
    if dry_run:
        return destination

    # Make only the approved host path. Exclusive creation also rejects a
    # competing install that appeared since preflight. Recheck ancestor links
    # before each write; use only projects you control (no concurrent tampering).
    parent = project
    for part in destination.relative_to(project).parts[:-1]:
        parent /= part
        _require_real_dir(parent.parent)
        kind = _kind(parent)
        if kind is None:
            parent.mkdir()
        elif kind != "directory":
            raise InstallError(f"Host skill parent is not a directory: {parent}")
    _require_real_dir(destination.parent)
    destination.mkdir(exist_ok=False)

    try:
        for rel, kind in entries:
            original = source / rel
            target = destination / rel
            _require_real_dir(target.parent)
            _require_real_dir(original.parent)
            if _kind(original) != kind:
                raise InstallError(f"Source changed since preflight: {original}")
            if kind == "directory":
                target.mkdir(exist_ok=False)
            else:
                # Never overwrite, including if a file appeared unexpectedly.
                with original.open("rb") as reader, target.open("xb") as writer:
                    shutil.copyfileobj(reader, writer)
    except (OSError, InstallError) as exc:
        # Do not recursively delete files on a failed copy. Leave partial
        # output identified so the user may inspect/remove it deliberately.
        raise InstallError(f"Copy stopped at {destination}; partial new destination may remain. {exc}") from exc
    return destination


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Project-only. For unsupported hosts, manually tell the agent to read SKILL.md. "
               "See adapters/skill-hosts.md for product-specific notes.",
    )
    parser.add_argument("--host", choices=sorted(set(HOSTS) | set(ALIASES)),
                        help="host to install for")
    parser.add_argument("--project", type=Path, help="existing target project directory")
    parser.add_argument("--dry-run", action="store_true", help="validate and print the destination without copying")
    parser.add_argument("--list-hosts", action="store_true", help="list supported host IDs and relative paths")
    args = parser.parse_args(argv)
    if args.list_hosts:
        for host, path in HOSTS.items():
            print(f"{host}: {path}/{SKILL_NAME}/")
        return 0
    if args.host is None or args.project is None:
        parser.error("--host and --project are required unless listing hosts")
    try:
        destination = install(args.host, args.project, dry_run=args.dry_run)
    except (InstallError, OSError) as exc:
        print(f"Install refused: {exc}", file=sys.stderr)
        return 2
    print(f"{'Dry run; would install' if args.dry_run else 'Installed'}: {destination}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
