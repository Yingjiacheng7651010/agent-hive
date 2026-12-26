from pathlib import Path
import argparse
import json


def paragraphs(path):
    block, start = [], 0
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if line.strip():
            if not block:
                start = number
            block.append(line.strip())
        elif block:
            yield start, " ".join(block)
            block = []
    if block:
        yield start, " ".join(block)


def search(root, query):
    terms = query.casefold().split()
    if not terms:
        raise ValueError("query cannot be empty")
    hits = []
    for path in sorted(root.rglob("*.md")):
        if not path.is_file() or path.is_symlink():
            continue
        for line, passage in paragraphs(path):
            if all(term in passage.casefold() for term in terms):
                hits.append({"source": path.relative_to(root).as_posix(), "line": line, "text": passage})
    return hits


def main():
    parser = argparse.ArgumentParser(description="Offline Markdown passage search with source references")
    parser.add_argument("query")
    parser.add_argument("--root", type=Path, default=Path(__file__).parent / "samples")
    args = parser.parse_args()
    if not args.root.is_dir():
        parser.error("root must be a directory")
    try:
        hits = search(args.root, args.query)
    except (ValueError, UnicodeError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(hits, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
