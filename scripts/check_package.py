"""Fail on drift or broken paths in the distributable skill package."""
from pathlib import Path
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "skills" / "agent-hive"


def check():
    assert (ROOT / "SKILL.md").read_bytes() == (CORE / "SKILL.md").read_bytes(), "root mirror drift"
    for file in (CORE / "references").glob("*.md"):
        assert (ROOT / "references" / file.name).read_bytes() == file.read_bytes(), f"reference mirror drift: {file.name}"
    for file in (CORE / "scripts").glob("*.py"):
        assert (ROOT / "scripts" / file.name).read_bytes() == file.read_bytes(), f"helper mirror drift: {file.name}"
    text = (CORE / "SKILL.md").read_text(encoding="utf-8")
    assert re.match(r"^---\nname: agent-hive\ndescription: .+\n", text), "frontmatter missing"
    for link in re.findall(r"\[[^\]]+\]\(((?:references|scripts)/[^)]+)\)", text):
        assert (CORE / link).is_file(), f"missing skill resource {link}"
    for reference in (CORE / "references").glob("*.md"):
        for link in re.findall(r"\[[^\]]+\]\(([^)]+)\)", reference.read_text(encoding="utf-8")):
            if "://" not in link and not link.startswith("#"):
                assert (reference.parent / link.split("#")[0]).is_file(), f"broken reference link {link}"
    ui = (CORE / "agents" / "openai.yaml").read_text(encoding="utf-8")
    assert 'display_name: "Agent-Hive Lite"' in ui and '$agent-hive' in ui, "UI metadata incomplete"
    manifests = [ROOT / n for n in (".codex-plugin/plugin.json", ".claude-plugin/plugin.json", "gemini-extension.json", "qwen-extension.json", "plugin.json") if (ROOT / n).is_file()]
    assert len(manifests) >= 3, "missing distribution manifests"
    for path in manifests:
        obj = json.loads(path.read_text(encoding="utf-8-sig"))
        assert obj.get("name"), f"missing name in {path.name}"
        assert not obj.get("hooks"), f"unexpected executable hooks in {path.name}"
        skills = obj.get("skills")
        if isinstance(skills, str):
            assert (ROOT / skills).exists(), f"missing skills path {skills} in {path}"
        if isinstance(skills, list):
            for value in skills:
                if isinstance(value, str):
                    assert (ROOT / value).exists(), f"missing skills path {value}"
    print(f"PASS: mirrored core, references, UI metadata, {len(manifests)} manifest(s) parse with no configured hooks.")
    print("NOTE: structural validation only; individual hosts must still be tested at runtime.")


if __name__ == "__main__":
    try:
        check()
    except (AssertionError, OSError, ValueError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        sys.exit(1)
