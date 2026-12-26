"""Inspect package.json scripts without installing or executing commands."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

NODE_TARGET = re.compile(
    r"(?:^|(?<=[;&|])|\s)node\s+(?:(?P<quote>['\"])(?P<quoted>[^'\"]+\.m?js)(?P=quote)|"
    r"(?P<bare>[^\s'\";&|]+\.m?js))(?=\s|$|[;&|])"
)
SHELL_META = re.compile(r"(?:&&|\|\||[|;])")


def audit(data: object, root: Path) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    if not isinstance(data, dict):
        return [{"level": "error", "message": "package.json top level must be an object"}]
    scripts = data.get("scripts", {})
    if not isinstance(scripts, dict):
        return [{"level": "error", "message": "scripts must be an object"}]
    base = root.resolve()
    for name, command in scripts.items():
        if not isinstance(name, str) or not name.strip():
            findings.append({"level": "error", "message": "script names must be non-empty strings"})
            continue
        if not isinstance(command, str) or not command.strip():
            findings.append({"level": "error", "message": f"script '{name}' must have a non-empty command string"})
            continue
        if SHELL_META.search(command):
            findings.append({"level": "review", "message": f"script '{name}' contains shell chaining or piping; review portability"})
        for match in NODE_TARGET.finditer(command):
            target_name = match.group("quoted") or match.group("bare")
            target = (base / target_name).resolve()
            if target != base and base not in target.parents:
                findings.append({"level": "error", "message": f"script '{name}' node target escapes package directory"})
            elif not target.is_file():
                findings.append({"level": "error", "message": f"script '{name}' node target does not exist: {target_name}"})
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit package.json scripts without installing or running them.")
    parser.add_argument("package_json", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        data = json.loads(args.package_json.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read package.json: {exc}", file=sys.stderr)
        return 2
    findings = audit(data, args.package_json.resolve().parent)
    errors = [f for f in findings if f["level"] == "error"]
    if args.json:
        print(json.dumps({"findings": findings, "valid": not errors}, ensure_ascii=False, indent=2))
    elif findings:
        for item in findings:
            print(f"{item['level'].upper()}: {item['message']}")
    else:
        print("OK: package scripts have no structural findings")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
