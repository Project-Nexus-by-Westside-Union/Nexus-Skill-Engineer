#!/usr/bin/env python3
"""Audit an Agent Skill for core validity and portable-authoring risks."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
CORE_KEYS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
}
SKIP_DIRS = {".git", "__pycache__", "dist", "build", ".DS_Store"}


def unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        return value[1:-1]
    return value


def parse_frontmatter(text: str) -> tuple[dict[str, str], list[str], str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, ["SKILL.md must start with YAML frontmatter delimited by ---"], text
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        return {}, ["SKILL.md frontmatter has no closing --- delimiter"], text

    fields: dict[str, str] = {}
    errors: list[str] = []
    for line in lines[1:end]:
        if not line.strip() or line.startswith((" ", "\t", "#")):
            continue
        match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if match:
            key, value = match.groups()
            fields[key] = unquote(value)
        else:
            errors.append(f"Could not parse top-level frontmatter line: {line!r}")
    return fields, errors, "\n".join(lines[end + 1 :])


def add(items: list[dict[str, str]], code: str, message: str) -> None:
    items.append({"code": code, "message": message})


def audit(root: Path, strict_portable: bool) -> dict[str, object]:
    root = root.resolve()
    skill_file = root / "SKILL.md"
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    advice: list[dict[str, str]] = []

    if not skill_file.is_file():
        add(errors, "missing-skill-md", f"No SKILL.md found at {skill_file}")
        return {"path": str(root), "errors": errors, "warnings": warnings, "advice": advice}

    text = skill_file.read_text(encoding="utf-8")
    fields, parse_errors, body = parse_frontmatter(text)
    for message in parse_errors:
        add(errors, "frontmatter-parse", message)

    name = fields.get("name", "")
    description = fields.get("description", "")
    if not name:
        add(errors, "missing-name", "Frontmatter requires a non-empty name")
    elif len(name) > 64 or not NAME_RE.fullmatch(name):
        add(errors, "invalid-name", "Name must be 1-64 lowercase letters, numbers, or single hyphens")
    elif name != root.name:
        add(errors, "name-directory-mismatch", f"Name {name!r} does not match directory {root.name!r}")

    if not description:
        add(errors, "missing-description", "Frontmatter requires a non-empty description")
    else:
        if len(description) > 1024:
            add(errors, "description-too-long", f"Description is {len(description)} characters; maximum is 1024")
        if not re.search(r"\b(use|uses|when|for)\b", description, re.IGNORECASE):
            add(warnings, "weak-trigger-language", "Description may not say clearly when the skill should activate")
        if re.match(r"\s*(I|we|you)\b", description, re.IGNORECASE):
            add(warnings, "description-voice", "Prefer a third-person description that begins with the capability")

    if strict_portable:
        for key in sorted(set(fields) - CORE_KEYS):
            add(warnings, "host-frontmatter", f"Top-level field {key!r} is not in the shared Agent Skills core")

    line_count = len(text.splitlines())
    if line_count > 500:
        add(warnings, "entrypoint-too-long", f"SKILL.md has {line_count} lines; keep it under 500")

    windows_path = re.search(r"(?:[A-Za-z]:\\\\|(?:references|scripts|assets|agents)\\\\)", body)
    if windows_path:
        add(warnings, "backslash-path", "SKILL.md contains a Windows-style file path; portable paths use forward slashes")

    checked_links = 0
    for target in LINK_RE.findall(body):
        target = target.strip().split("#", 1)[0]
        if not target or re.match(r"^[a-z]+://", target, re.IGNORECASE) or target.startswith("mailto:"):
            continue
        checked_links += 1
        if target.startswith("/") or ".." in Path(target).parts:
            add(errors, "unsafe-reference", f"Reference leaves the skill root: {target}")
            continue
        resolved = root / target
        if not resolved.exists():
            add(errors, "missing-reference", f"Referenced file does not exist: {target}")
        if len(Path(target).parts) > 2:
            add(warnings, "deep-reference", f"Keep references one level deep from SKILL.md: {target}")

    reference_dir = root / "references"
    if reference_dir.is_dir():
        for path in sorted(reference_dir.rglob("*.md")):
            rel = path.relative_to(root).as_posix()
            ref_text = path.read_text(encoding="utf-8")
            ref_lines = ref_text.splitlines()
            if len(ref_lines) > 100 and not re.search(r"^##?\s+(contents|table of contents)\b", ref_text, re.I | re.M):
                add(warnings, "long-reference-no-toc", f"{rel} has {len(ref_lines)} lines and no contents heading")

    scripts_dir = root / "scripts"
    if scripts_dir.is_dir():
        for path in sorted(p for p in scripts_dir.rglob("*") if p.is_file()):
            rel = path.relative_to(root).as_posix()
            if path.suffix in {".py", ".sh", ".js", ".mjs"}:
                first = path.read_text(encoding="utf-8", errors="replace").splitlines()[:1]
                if not first or not first[0].startswith("#!"):
                    add(advice, "script-no-shebang", f"Executable helper has no shebang: {rel}")

    file_count = sum(
        1
        for path in root.rglob("*")
        if path.is_file() and not any(part in SKIP_DIRS for part in path.relative_to(root).parts)
    )
    if checked_links == 0 and any((root / name).is_dir() for name in ("references", "scripts", "assets")):
        add(advice, "resources-not-linked", "Supporting directories exist; confirm SKILL.md explains when to read or run them")

    return {
        "path": str(root),
        "name": name,
        "metrics": {"skill_md_lines": line_count, "files": file_count, "relative_links_checked": checked_links},
        "errors": errors,
        "warnings": warnings,
        "advice": advice,
        "passed": not errors,
    }


def print_text(result: dict[str, object]) -> None:
    state = "PASS" if result.get("passed") else "FAIL"
    print(f"{state}: {result['path']}")
    metrics = result.get("metrics")
    if metrics:
        print("Metrics: " + ", ".join(f"{key}={value}" for key, value in metrics.items()))
    for label in ("errors", "warnings", "advice"):
        items = result.get(label, [])
        if items:
            print(f"{label.title()} ({len(items)}):")
            for item in items:
                print(f"  - [{item['code']}] {item['message']}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skill", type=Path, help="Path to a skill directory")
    parser.add_argument("--strict-portable", action="store_true", help="Warn about non-core top-level frontmatter fields")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args()

    result = audit(args.skill, args.strict_portable)
    if args.format == "json":
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print_text(result)
    return 0 if result.get("passed") else 1


if __name__ == "__main__":
    sys.exit(main())
