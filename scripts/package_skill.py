#!/usr/bin/env python3
"""Create a deterministic, content-addressed ZIP for an Agent Skill."""

from __future__ import annotations

import argparse
import hashlib
import os
import stat
import sys
import zipfile
from pathlib import Path


SKIP_PARTS = {".git", "__pycache__", "dist", "build", ".DS_Store"}
FIXED_ZIP_TIME = (2020, 1, 1, 0, 0, 0)


def included_files(root: Path) -> list[Path]:
    files = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if any(part in SKIP_PARTS for part in rel.parts) or path.suffix in {".pyc", ".pyo"}:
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
        digest.update(b"\x01" if os.access(path, os.X_OK) else b"\x00")
    return digest.hexdigest()


def write_zip(root: Path, files: list[Path], destination: Path) -> None:
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files:
            rel = Path(root.name) / path.relative_to(root)
            info = zipfile.ZipInfo(rel.as_posix(), FIXED_ZIP_TIME)
            mode = path.stat().st_mode
            permissions = 0o755 if mode & stat.S_IXUSR else 0o644
            info.external_attr = (stat.S_IFREG | permissions) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, path.read_bytes(), compresslevel=9)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skill", type=Path, help="Path to a skill directory")
    parser.add_argument("--output-dir", type=Path, required=True, help="Directory for ZIP and checksum")
    parser.add_argument("--force", action="store_true", help="Replace the same content-addressed output path")
    args = parser.parse_args()

    root = args.skill.resolve()
    if not (root / "SKILL.md").is_file():
        print(f"error: no SKILL.md found at {root}", file=sys.stderr)
        return 2

    files = included_files(root)
    if not files:
        print("error: skill contains no packageable files", file=sys.stderr)
        return 2

    digest = content_hash(root, files)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    destination = args.output_dir / f"{root.name}-{digest[:12]}.zip"
    checksum = destination.with_suffix(destination.suffix + ".sha256")

    if destination.exists() and not args.force:
        print(f"unchanged: {destination}")
        print(f"sha256: {hashlib.sha256(destination.read_bytes()).hexdigest()}")
        return 0

    write_zip(root, files, destination)
    zip_digest = hashlib.sha256(destination.read_bytes()).hexdigest()
    checksum.write_text(f"{zip_digest}  {destination.name}\n", encoding="utf-8")
    print(f"created: {destination}")
    print(f"checksum: {checksum}")
    print(f"sha256: {zip_digest}")
    print(f"source-content-sha256: {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
