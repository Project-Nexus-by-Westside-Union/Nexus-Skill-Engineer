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
URI_SCHEME_RE = re.compile(r"^[a-z][a-z0-9+.-]+:", re.IGNORECASE)
BLOCK_SCALAR_RE = re.compile(r"^([|>])([+-]?\d*|\d*[+-]?)(?:\s+#.*)?$")
WINDOWS_PATH_RE = re.compile(r"(?:[A-Za-z]:\\|(?:references|scripts|assets|agents)\\)")
SECRET_PATTERNS = (
    ("private-key", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----")),
    ("github-token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b")),
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
)
ALLOWED_ENV_FILES = {".env.example", ".env.sample", ".env.template"}
CORE_KEYS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
}
SKIP_DIRS = {
    ".git",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "dist",
    "build",
    ".DS_Store",
    "Thumbs.db",
}


def unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        return value[1:-1]
    return re.sub(r"\s+#.*$", "", value).strip()


def _fold_block_lines(raw_lines: list[str], style: str, chomp: str) -> str:
    non_empty = [line for line in raw_lines if line.strip()]
    if not non_empty:
        return ""
    indent = min(len(line) - len(line.lstrip(" ")) for line in non_empty)
    stripped = [line[indent:] if len(line) >= indent else "" for line in raw_lines]

    if style == "|":
        text = "\n".join(stripped)
    else:
        paragraphs: list[str] = []
        current: list[str] = []
        for line in stripped:
            if not line.strip():
                if current:
                    paragraphs.append(" ".join(current))
                    current = []
                else:
                    paragraphs.append("")
            else:
                current.append(line.strip())
        if current:
            paragraphs.append(" ".join(current))
        text = "\n\n".join(paragraphs)

    if chomp == "-":
        return text.rstrip("\n")
    if chomp == "+":
        return text + "\n"
    return text.rstrip("\n")


def parse_frontmatter(text: str) -> tuple[dict[str, str], list[str], str]:
    text = text.removeprefix("\ufeff")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, ["SKILL.md must start with YAML frontmatter delimited by ---"], text
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        return {}, ["SKILL.md frontmatter has no closing --- delimiter"], text

    fields: dict[str, str] = {}
    errors: list[str] = []
    fm_lines = lines[1:end]
    idx = 0
    while idx < len(fm_lines):
        line = fm_lines[idx]
        if not line.strip() or line.lstrip().startswith("#"):
            idx += 1
            continue
        if line.startswith((" ", "\t")):
            idx += 1
            continue

        match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not match:
            errors.append(f"Could not parse top-level frontmatter line: {line!r}")
            idx += 1
            continue

        key, raw_value = match.groups()
        if key in fields:
            errors.append(f"Duplicate top-level frontmatter key: {key!r}")

        raw_stripped = raw_value.strip()
        block_match = BLOCK_SCALAR_RE.fullmatch(raw_stripped)
        if block_match:
            style = block_match.group(1)
            modifier = block_match.group(2)
            chomp = "-" if "-" in modifier else ("+" if "+" in modifier else "")
            idx += 1
            block_lines: list[str] = []
            while idx < len(fm_lines):
                sub = fm_lines[idx]
                if not sub.strip() or sub.startswith((" ", "\t")):
                    block_lines.append(sub)
                    idx += 1
                else:
                    break
            fields[key] = _fold_block_lines(block_lines, style, chomp).strip()
            continue

        value = unquote(raw_value)
        idx += 1
        if value and not (len(raw_stripped) >= 2 and raw_stripped[0] == raw_stripped[-1] and raw_stripped[0] in {'"', "'"}):
            cont_parts = [value]
            while idx < len(fm_lines):
                sub = fm_lines[idx]
                if sub.startswith((" ", "\t")) and sub.strip() and not sub.lstrip().startswith("#"):
                    cont_parts.append(sub.strip())
                    idx += 1
                else:
                    break
            value = " ".join(cont_parts)
        fields[key] = value

    return fields, errors, "\n".join(lines[end + 1 :])


def strip_fenced_code_blocks(text: str) -> str:
    out: list[str] = []
    fence_char: str | None = None
    fence_len = 0
    for line in text.splitlines():
        stripped = line.lstrip(" ")
        leading_spaces = len(line) - len(stripped)
        if fence_char is None:
            m = re.match(r"^(`{3,}|~{3,})", stripped)
            if leading_spaces <= 3 and m:
                fence_char = m.group(1)[0]
                fence_len = len(m.group(1))
                out.append("")
                continue
            out.append(line)
        else:
            if (
                leading_spaces <= 3
                and stripped.startswith(fence_char * fence_len)
                and stripped.strip(fence_char).strip() == ""
            ):
                fence_char = None
                fence_len = 0
            out.append("")
    return "\n".join(out)


def parse_link_target(raw: str) -> str:
    target = raw.strip()
    if target.startswith("<") and ">" in target:
        target = target[1 : target.index(">")].strip()
    else:
        parts = target.split(None, 1)
        target = parts[0] if parts else ""
    target = target.split("#", 1)[0].split("?", 1)[0].strip()
    return target


def add(items: list[dict[str, str]], code: str, message: str) -> None:
    items.append({"code": code, "message": message})


def _result(
    root: Path,
    name: str,
    metrics: dict[str, int],
    errors: list[dict[str, str]],
    warnings: list[dict[str, str]],
    advice: list[dict[str, str]],
    fail_on_warning: bool = False,
) -> dict[str, object]:
    passed = not errors and (not fail_on_warning or not warnings)
    return {
        "path": str(root),
        "name": name,
        "metrics": metrics,
        "errors": errors,
        "warnings": warnings,
        "advice": advice,
        "passed": passed,
    }


def _is_env_secret_file(path: Path) -> bool:
    name = path.name
    if name in ALLOWED_ENV_FILES:
        return False
    return name == ".env" or name.startswith(".env.")


def audit(
    root: Path,
    strict_portable: bool,
    allow_dir_mismatch: bool = False,
    fail_on_warning: bool = False,
) -> dict[str, object]:
    root = root.resolve()
    skill_file = root / "SKILL.md"
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    advice: list[dict[str, str]] = []
    empty_metrics = {"skill_md_lines": 0, "files": 0, "relative_links_checked": 0}

    if not skill_file.is_file():
        add(errors, "missing-skill-md", f"No SKILL.md found at {skill_file}")
        return _result(root, "", empty_metrics, errors, warnings, advice, fail_on_warning)

    try:
        text = skill_file.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        add(errors, "invalid-utf8", f"SKILL.md is not valid UTF-8: {exc}")
        return _result(root, "", empty_metrics, errors, warnings, advice, fail_on_warning)

    fields, parse_errors, body = parse_frontmatter(text)
    for message in parse_errors:
        add(errors, "frontmatter-parse", message)

    name = fields.get("name", "")
    description = fields.get("description", "")
    compatibility = fields.get("compatibility", "")

    if not name:
        add(errors, "missing-name", "Frontmatter requires a non-empty name")
    elif len(name) > 64 or not NAME_RE.fullmatch(name):
        add(errors, "invalid-name", "Name must be 1-64 lowercase letters, numbers, or single hyphens")
    elif name != root.name and not allow_dir_mismatch:
        hint = " (case mismatch)" if name.lower() == root.name.lower() else ""
        add(
            errors,
            "name-directory-mismatch",
            f"Name {name!r} does not match directory {root.name!r}{hint}",
        )

    if not description:
        add(errors, "missing-description", "Frontmatter requires a non-empty description")
    else:
        if len(description) > 1024:
            add(errors, "description-too-long", f"Description is {len(description)} characters; maximum is 1024")
        if not re.search(r"\b(use|uses|when|for)\b", description, re.IGNORECASE):
            add(warnings, "weak-trigger-language", "Description may not say clearly when the skill should activate")
        if re.match(r"\s*(I|we|you)\b", description, re.IGNORECASE):
            add(warnings, "description-voice", "Prefer a third-person description that begins with the capability")

    if compatibility and len(compatibility) > 500:
        add(errors, "compatibility-too-long", f"Compatibility is {len(compatibility)} characters; maximum is 500")

    if strict_portable:
        for key in sorted(set(fields) - CORE_KEYS):
            add(warnings, "host-frontmatter", f"Top-level field {key!r} is not in the shared Agent Skills core")

    line_count = len(text.splitlines())
    if line_count > 500:
        add(warnings, "entrypoint-too-long", f"SKILL.md has {line_count} lines; keep it under 500")

    prose_body = strip_fenced_code_blocks(body)
    if WINDOWS_PATH_RE.search(prose_body):
        add(warnings, "backslash-path", "SKILL.md contains a Windows-style file path; portable paths use forward slashes")

    checked_links = 0
    linked_paths: set[str] = set()
    for raw_target in LINK_RE.findall(prose_body):
        target = parse_link_target(raw_target)
        if not target or URI_SCHEME_RE.match(target):
            continue
        checked_links += 1
        if target.startswith("/") or ".." in Path(target).parts:
            add(errors, "unsafe-reference", f"Reference leaves the skill root: {target}")
            continue
        resolved = root / target
        try:
            resolved_real = resolved.resolve()
        except OSError as exc:
            add(errors, "missing-reference", f"Referenced file cannot be resolved ({target}): {exc}")
            continue
        if not resolved_real.is_relative_to(root):
            add(errors, "unsafe-reference", f"Reference resolves outside the skill root: {target}")
            continue
        if not resolved.exists():
            add(errors, "missing-reference", f"Referenced file does not exist: {target}")
        else:
            linked_paths.add(resolved_real.relative_to(root).as_posix())
        if len(Path(target).parts) > 2:
            add(warnings, "deep-reference", f"Keep references one level deep from SKILL.md: {target}")

    reference_dir = root / "references"
    if reference_dir.is_dir():
        for path in sorted(reference_dir.rglob("*.md")):
            rel = path.relative_to(root).as_posix()
            try:
                ref_text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError as exc:
                add(errors, "invalid-utf8", f"{rel} is not valid UTF-8: {exc}")
                continue
            ref_lines = ref_text.splitlines()
            if len(ref_lines) > 100 and not re.search(r"^##?\s+(contents|table of contents)\b", ref_text, re.I | re.M):
                add(warnings, "long-reference-no-toc", f"{rel} has {len(ref_lines)} lines and no contents heading")
            if rel not in linked_paths and rel not in body:
                add(warnings, "unlinked-reference", f"Reference file is not linked from SKILL.md: {rel}")

    scripts_dir = root / "scripts"
    if scripts_dir.is_dir():
        for path in sorted(p for p in scripts_dir.rglob("*") if p.is_file()):
            if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
                continue
            rel = path.relative_to(root).as_posix()
            if path.suffix in {".py", ".sh", ".js", ".mjs"}:
                first = path.read_text(encoding="utf-8", errors="replace").splitlines()[:1]
                if not first or not first[0].startswith("#!"):
                    add(advice, "script-no-shebang", f"Executable helper has no shebang: {rel}")

    file_count = 0
    for path in sorted(root.rglob("*")):
        rel_path = path.relative_to(root)
        if any(part in SKIP_DIRS for part in rel_path.parts):
            continue
        if not path.is_file():
            continue
        file_count += 1
        rel_posix = rel_path.as_posix()
        if _is_env_secret_file(path):
            add(errors, "secret-file", f"Environment secret file should not be stored in a skill: {rel_posix}")
            continue
        if path.suffix.lower() in {".md", ".txt", ".yaml", ".yml", ".json", ".py", ".sh", ".js", ".ts", ".toml"}:
            try:
                content = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            for label, pattern in SECRET_PATTERNS:
                if pattern.search(content):
                    add(errors, "possible-secret", f"Potential {label} found in {rel_posix}")

    if checked_links == 0 and any((root / subdir).is_dir() for subdir in ("references", "scripts", "assets")):
        add(advice, "resources-not-linked", "Supporting directories exist; confirm SKILL.md explains when to read or run them")

    metrics = {"skill_md_lines": line_count, "files": file_count, "relative_links_checked": checked_links}
    return _result(root, name, metrics, errors, warnings, advice, fail_on_warning)


def print_text(result: dict[str, object]) -> None:
    state = "PASS" if result.get("passed") else "FAIL"
    print(f"{state}: {result['path']}")
    metrics = result.get("metrics")
    if isinstance(metrics, dict) and metrics:
        print("Metrics: " + ", ".join(f"{key}={value}" for key, value in metrics.items()))
    for label in ("errors", "warnings", "advice"):
        items = result.get(label, [])
        if isinstance(items, list) and items:
            print(f"{label.title()} ({len(items)}):")
            for item in items:
                print(f"  - [{item['code']}] {item['message']}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skill", type=Path, help="Path to a skill directory")
    parser.add_argument("--strict-portable", action="store_true", help="Warn about non-core top-level frontmatter fields")
    parser.add_argument(
        "--allow-dir-mismatch",
        action="store_true",
        help="Do not fail when the directory name differs from frontmatter name (useful for repo checkouts)",
    )
    parser.add_argument("--fail-on-warning", action="store_true", help="Exit non-zero if any warnings are reported")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args()

    result = audit(
        args.skill,
        strict_portable=args.strict_portable,
        allow_dir_mismatch=args.allow_dir_mismatch,
        fail_on_warning=args.fail_on_warning,
    )
    if args.format == "json":
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print_text(result)
    return 0 if result.get("passed") else 1


if __name__ == "__main__":
    sys.exit(main())
