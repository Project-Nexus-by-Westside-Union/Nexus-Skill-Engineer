#!/usr/bin/env python3
"""Create a deterministic, content-addressed ZIP for an Agent Skill."""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import stat
import sys
import tempfile
import zipfile
from pathlib import Path


NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ALLOWED_ENV_FILES = {".env.example", ".env.sample", ".env.template"}
SKIP_PARTS = {
    ".git",
    ".gitignore",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "dist",
    "build",
    ".DS_Store",
    "Thumbs.db",
}
SKIP_SUFFIXES = {".pyc", ".pyo"}
FIXED_ZIP_TIME = (2020, 1, 1, 0, 0, 0)


def extract_skill_name(skill_file: Path) -> str:
    text = skill_file.read_text(encoding="utf-8").removeprefix("\ufeff")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("SKILL.md must start with YAML frontmatter delimited by ---")
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration as exc:
        raise ValueError("SKILL.md frontmatter has no closing --- delimiter") from exc

    for line in lines[1:end]:
        match = re.match(r"^name:\s*(.*)$", line)
        if match:
            raw = match.group(1).strip()
            if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in {'"', "'"}:
                name = raw[1:-1]
            else:
                name = re.sub(r"\s+#.*$", "", raw).strip()
            if not name or len(name) > 64 or not NAME_RE.fullmatch(name):
                raise ValueError(
                    f"Invalid skill name {name!r}; must be 1-64 lowercase letters, numbers, or single hyphens"
                )
            return name
    raise ValueError("SKILL.md frontmatter is missing a top-level 'name' field")


def is_executable(path: Path) -> bool:
    return bool(path.stat().st_mode & stat.S_IXUSR)


def _is_excluded_env(name: str) -> bool:
    if name in ALLOWED_ENV_FILES:
        return False
    return name == ".env" or name.startswith(".env.")


def included_files(root: Path, output_dir: Path | None = None) -> list[Path]:
    resolved_output = output_dir.resolve() if output_dir is not None else None
    files: list[Path] = []
    for path in root.rglob("*"):
        rel = path.relative_to(root)
        if any(part in SKIP_PARTS for part in rel.parts):
            continue
        if path.suffix in SKIP_SUFFIXES or _is_excluded_env(path.name):
            continue
        if resolved_output is not None:
            try:
                if path.resolve().is_relative_to(resolved_output):
                    continue
            except OSError:
                pass
        if path.is_symlink():
            if not path.exists():
                raise ValueError(f"Refusing to package broken symlink: {rel.as_posix()}")
            resolved_target = path.resolve()
            if not resolved_target.is_relative_to(root):
                raise ValueError(f"Refusing to package symlink outside skill root: {rel.as_posix()}")
            if resolved_target.is_dir():
                continue
        if not path.is_file():
            continue
        files.append(path)
    return sorted(files, key=lambda item: item.relative_to(root).as_posix())


def content_hash(root: Path, files: list[Path]) -> str:
    digest = hashlib.sha256()
    for path in files:
        rel = path.relative_to(root).as_posix().encode("utf-8")
        digest.update(len(rel).to_bytes(4, "big"))
        digest.update(rel)
        data = path.read_bytes()
        digest.update(len(data).to_bytes(8, "big"))
        digest.update(data)
        digest.update(b"\x01" if is_executable(path) else b"\x00")
    return digest.hexdigest()


def write_zip(root: Path, skill_name: str, files: list[Path], destination: Path) -> None:
    fd, tmp_name = tempfile.mkstemp(dir=destination.parent, prefix=f".{destination.name}.", suffix=".tmp")
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for path in files:
                rel = Path(skill_name) / path.relative_to(root)
                info = zipfile.ZipInfo(rel.as_posix(), FIXED_ZIP_TIME)
                info.create_system = 3  # Unix
                permissions = 0o755 if is_executable(path) else 0o644
                info.external_attr = (stat.S_IFREG | permissions) << 16
                info.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(info, path.read_bytes(), compresslevel=9)
        os.replace(tmp_path, destination)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink()
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skill", type=Path, help="Path to a skill directory")
    parser.add_argument("--output-dir", type=Path, required=True, help="Directory for ZIP and checksum")
    parser.add_argument("--force", action="store_true", help="Replace the same content-addressed output path")
    args = parser.parse_args()

    root = args.skill.resolve()
    skill_file = root / "SKILL.md"
    if not skill_file.is_file():
        print(f"error: no SKILL.md found at {root}", file=sys.stderr)
        return 2

    try:
        skill_name = extract_skill_name(skill_file)
        files = included_files(root, output_dir=args.output_dir)
    except (ValueError, UnicodeDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if not files:
        print("error: skill contains no packageable files", file=sys.stderr)
        return 2

    digest = content_hash(root, files)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    destination = args.output_dir / f"{skill_name}-{digest[:12]}.zip"
    checksum = destination.with_suffix(destination.suffix + ".sha256")

    if destination.exists() and not args.force:
        zip_digest = hashlib.sha256(destination.read_bytes()).hexdigest()
        if not checksum.exists():
            checksum.write_text(f"{zip_digest}  {destination.name}\n", encoding="utf-8")
        print(f"unchanged: {destination}")
        print(f"sha256: {zip_digest}")
        return 0

    write_zip(root, skill_name, files, destination)
    zip_digest = hashlib.sha256(destination.read_bytes()).hexdigest()
    checksum.write_text(f"{zip_digest}  {destination.name}\n", encoding="utf-8")
    print(f"created: {destination}")
    print(f"checksum: {checksum}")
    print(f"sha256: {zip_digest}")
    print(f"source-content-sha256: {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
