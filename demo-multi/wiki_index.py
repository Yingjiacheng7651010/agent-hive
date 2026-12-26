"""Offline Markdown paragraph indexing, deduplication and citation search."""

import argparse
import json
from pathlib import Path
import re
import stat
import sys


_ATX = re.compile(r"^ {0,3}#{1,6}(?:\s|$)")
_SETEXT = re.compile(r"^ {0,3}(?:=+|-+)\s*$")


def _is_link(info):
    # Windows junctions are reparse points too; do not traverse them.
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0)
        & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    )


def _markdown_files(root):
    info = root.lstat()
    if _is_link(info) or not stat.S_ISDIR(info.st_mode):
        raise ValueError("root must be a regular directory, not a link")
    pending = [root]
    files = []
    while pending:
        directory = pending.pop()
        for path in directory.iterdir():
            info = path.lstat()
            if _is_link(info):
                continue
            if stat.S_ISDIR(info.st_mode):
                pending.append(path)
            elif stat.S_ISREG(info.st_mode) and path.suffix == ".md":
                files.append(path)
    return sorted(files, key=lambda path: path.relative_to(root).as_posix())


def _heading_only(lines):
    if all(_ATX.match(line) for line in lines):
        return True
    # A standalone Setext-style title is also a heading-only block.
    return len(lines) == 2 and not _ATX.match(lines[0]) and bool(_SETEXT.match(lines[1]))


def _paragraphs(path):
    block = []
    start = 0
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if line.strip():
            if not block:
                start = number
            block.append(line)
        elif block:
            if not _heading_only(block):
                yield start, " ".join("\n".join(block).split())
            block = []
    if block and not _heading_only(block):
        yield start, " ".join("\n".join(block).split())


def build_index(root: Path) -> list[dict]:
    """Return normalized passages in first-occurrence order, retaining all citations."""
    root = Path(root)
    entries = {}
    for path in _markdown_files(root):
        relative = path.relative_to(root).as_posix()
        for line, text in _paragraphs(path):
            entry = entries.setdefault(text, {"text": text, "sources": []})
            entry["sources"].append({"file": relative, "line": line})
    return list(entries.values())


def search(index, query: str) -> list[dict]:
    """Return passages containing every whitespace-separated, casefolded term."""
    terms = query.casefold().split()
    if not terms:
        raise ValueError("query must contain a non-whitespace search term")
    return [entry for entry in index if all(term in entry["text"].casefold() for term in terms)]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Directory of UTF-8 Markdown documents")
    parser.add_argument("query", help="Whitespace-separated search terms")
    args = parser.parse_args(argv)
    try:
        result = search(build_index(args.root), args.query)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
