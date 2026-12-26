# Chief Skill multi-agent acceptance plan

Goal: build a small offline Markdown index that consolidates duplicate passages and preserves all source references, plus independently authored tests.

Constraints: Python standard library; synthetic samples only; no network/API; changes limited to demo-multi; no changes to SKILL.md or prior demo.

Task A (implementation): wiki_index.py, deterministic build_index/search/CLI.
Task B (verification): test_wiki_index.py, acceptance tests against documented interface, independent from A.
Dependency: A and B have separate write sets and may execute simultaneously. Final integration depends on both. The chief runs the full test suite and a user-facing CLI invocation, sends any specific failure back to the responsible worker, and reruns before reporting completion.

Acceptance: same normalized paragraphs merge; every occurrence retains path and 1-based line; nested UTF-8 and BOM documents; deterministic ordering; query AND/casefold, empty and no-match behavior; symlinks not followed; actual CLI exit and JSON; no external side effects. Limit fixes to 2 rounds, report unresolved problems honestly.
