"""Inspect package.json scripts without installing or executing commands."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

NODE_TARGET = re.compile(
    r"^\s*(?:(?:[A-Za-z_][A-Za-z0-9_]*=\S*)\s+)*node\s+"
    r"(?:'([^']+\.m?js)'|\"([^\"]+\.m?js)\"|([^\s'\";&|]+\.m?js))(?=\s|$)"
)
DYNAMIC_TARGET = re.compile(
    r"\$(?:[A-Za-z_][A-Za-z0-9_]*|\{[^}]*\}|\()|`|%[A-Za-z_][A-Za-z0-9_]*%|![A-Za-z_][A-Za-z0-9_]*!"
)


def shell_commands(command: str) -> list[str]:
    """Split simple shell command chains without splitting quoted text."""
    commands: list[str] = []
    start = 0
    quote: str | None = None
    escaped = False
    index = 0
    while index < len(command):
        char = command[index]
        if escaped:
            escaped = False
        elif char == "\\" and quote != "'":
            escaped = True
        elif quote is not None:
            if char == quote:
                quote = None
        elif char in "'\"`":
            quote = char
        elif char in "&;|":
            commands.append(command[start:index])
            if index + 1 < len(command) and command[index + 1] == char:
                index += 1
            start = index + 1
        index += 1
    commands.append(command[start:])
    return commands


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
        if len(shell_commands(command)) > 1:
            findings.append({"level": "review", "message": f"script '{name}' contains shell chaining or piping; review portability"})
        for segment in shell_commands(command):
            match = NODE_TARGET.match(segment)
            if match is None:
                continue
            target_text = next(group for group in match.groups() if group is not None)
            # Shell expansions cannot be resolved as package-relative files
            # without executing the script's shell.
            if DYNAMIC_TARGET.search(target_text):
                continue
            target = (base / target_text).resolve()
            if target != base and base not in target.parents:
                findings.append({"level": "error", "message": f"script '{name}' node target escapes package directory"})
            elif not target.is_file():
                findings.append({"level": "error", "message": f"script '{name}' node target does not exist: {target_text}"})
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
