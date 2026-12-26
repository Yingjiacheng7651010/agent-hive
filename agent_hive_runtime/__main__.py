"""Run a chief-authored plan through an explicitly configured local controller."""
import argparse
import json
import os
import shutil
import sys
from pathlib import Path
from .core import read_json, validate, run, HiveError


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["check", "doctor", "run"])
    p.add_argument("--project", type=Path, required=True)
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--plan", type=Path, required=True)
    p.add_argument("--allow-api", action="store_true",
                   help="authorize configured network inference and transmission of explicitly named project text")
    p.add_argument("--allow-command", action="store_true",
                   help="authorize trusted local command wrappers; not an OS sandbox")
    args = p.parse_args(argv)
    try:
        config, plan = read_json(args.config), read_json(args.plan)
        if args.action in {"check", "doctor"}:
            _, waves = validate(config, plan)
            report = {"status": "valid_contract", "waves": waves,
                      "note": "structure only; no provider calls, files or permissions verified"}
            if args.action == "doctor":
                report["profiles"] = {}
                for name, profile in config["profiles"].items():
                    kind = profile["kind"]
                    if kind == "openai-chat":
                        result = {"key_environment_present": bool(os.environ.get(profile["api_key_env"])),
                                  "network_verified": False}
                    else:
                        exe = profile["argv"][0] if kind == "command" else profile.get("executable", kind.split("-")[0])
                        result = {"executable_found": shutil.which(exe) is not None,
                                  "authenticated_model_verified": False}
                    report["profiles"][name] = {"kind": kind, "configured_model": profile["model"], **result}
            print(json.dumps(report, ensure_ascii=True))
            return 0
        destination, state = run(args.project, config, plan,
                                 allow_api=args.allow_api, allow_command=args.allow_command)
        print(json.dumps({"status": state["status"], "run": str(destination),
                          "calls": len(state["calls"]), "tasks": {k: v["status"] for k,v in state["tasks"].items()},
                          "integration": state["integration"]}, ensure_ascii=True))
        return 0 if state["status"] == "staged_for_chief" else 3
    except (HiveError, OSError, UnicodeError, TypeError, RecursionError) as exc:
        print(f"Refused or blocked: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
