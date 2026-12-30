#!/usr/bin/env python3
"""Unit tests for Nexus Skill Engineer audit and packaging utilities."""

from __future__ import annotations

import importlib.util
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
AUDIT_SCRIPT = REPO_ROOT / "scripts" / "audit_skill.py"
PACKAGE_SCRIPT = REPO_ROOT / "scripts" / "package_skill.py"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


audit_mod = load_module("audit_skill", AUDIT_SCRIPT)
package_mod = load_module("package_skill", PACKAGE_SCRIPT)


def create_skill(
    parent: Path,
    dir_name: str = "sample-skill",
    skill_md: str | None = None,
) -> Path:
    skill_dir = parent / dir_name
    skill_dir.mkdir(parents=True, exist_ok=True)
    if skill_md is None:
        skill_md = (
            "---\n"
            f"name: {dir_name}\n"
            "description: Builds deterministic fixtures. Use when testing skill validation.\n"
            "license: MIT\n"
            "---\n\n"
            "# Sample Skill\n\n"
            "Read [references/guide.md](references/guide.md) when needed.\n"
        )
        ref_dir = skill_dir / "references"
        ref_dir.mkdir(exist_ok=True)
        (ref_dir / "guide.md").write_text("# Guide\n\nShort reference.\n", encoding="utf-8")
    (skill_dir / "SKILL.md").write_text(skill_md, encoding="utf-8")
    return skill_dir


class AuditSkillTests(unittest.TestCase):
    def test_valid_skill_passes_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill_dir = create_skill(Path(tmp))
            result = audit_mod.audit(skill_dir, strict_portable=True)
            self.assertTrue(result["passed"])
            self.assertEqual(result["errors"], [])
            self.assertEqual(result["warnings"], [])
            self.assertEqual(result["metrics"]["relative_links_checked"], 1)

    def test_missing_skill_md_preserves_json_schema(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            empty_dir = Path(tmp) / "empty-skill"
            empty_dir.mkdir()
            result = audit_mod.audit(empty_dir, strict_portable=True)
            self.assertFalse(result["passed"])
            self.assertEqual(result["name"], "")
            self.assertIn("metrics", result)
            self.assertEqual(result["errors"][0]["code"], "missing-skill-md")

    def test_multiline_folded_description_and_bom(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill_md = (
                "\ufeff---\n"
                "name: folded-skill\n"
                "description: >-\n"
                "  Audits multi-line YAML descriptions cleanly.\n"
                "  Use when frontmatter spans several lines.\n"
                "metadata:\n"
                "  author: Westside Union / Nexus Research\n"
                "---\n\n"
                "# Folded Skill\n"
            )
            skill_dir = create_skill(Path(tmp), "folded-skill", skill_md)
            result = audit_mod.audit(skill_dir, strict_portable=True)
            self.assertTrue(result["passed"])
            self.assertEqual(result["warnings"], [])

    def test_duplicate_frontmatter_key_detected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill_md = (
                "---\n"
                "name: dup-skill\n"
                "name: dup-skill\n"
                "description: Use when checking duplicate keys.\n"
                "---\n\n"
                "# Dup\n"
            )
            skill_dir = create_skill(Path(tmp), "dup-skill", skill_md)
            result = audit_mod.audit(skill_dir, strict_portable=False)
            self.assertFalse(result["passed"])
            codes = [item["code"] for item in result["errors"]]
            self.assertIn("frontmatter-parse", codes)

    def test_single_backslash_windows_path_detected_outside_code_fences(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill_md = (
                "---\n"
                "name: win-skill\n"
                "description: Use when validating portable paths.\n"
                "---\n\n"
                "Read references\\guide.md for details.\n"
            )
            skill_dir = create_skill(Path(tmp), "win-skill", skill_md)
            result = audit_mod.audit(skill_dir, strict_portable=True)
            warning_codes = [item["code"] for item in result["warnings"]]
            self.assertIn("backslash-path", warning_codes)

    def test_links_inside_code_fences_ignored_and_titled_links_supported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill_md = (
                "---\n"
                "name: fence-skill\n"
                "description: Use when checking markdown links.\n"
                "---\n\n"
                'See [guide](references/guide.md "Reference Guide") and [alt](<references/guide.md#top>).\n\n'
                "```markdown\n"
                "[fake](references/does-not-exist.md)\n"
                "```\n"
            )
            skill_dir = create_skill(Path(tmp), "fence-skill", skill_md)
            (skill_dir / "references").mkdir()
            (skill_dir / "references" / "guide.md").write_text("# Guide\n", encoding="utf-8")
            result = audit_mod.audit(skill_dir, strict_portable=True)
            self.assertTrue(result["passed"])
            self.assertEqual(result["errors"], [])
            self.assertEqual(result["warnings"], [])

    def test_unlinked_reference_warns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill_dir = create_skill(Path(tmp))
            (skill_dir / "references" / "orphan.md").write_text("# Orphan\n", encoding="utf-8")
            result = audit_mod.audit(skill_dir, strict_portable=True)
            warning_codes = [item["code"] for item in result["warnings"]]
            self.assertIn("unlinked-reference", warning_codes)

    def test_symlink_escape_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            outside = tmp_path / "secret.txt"
            outside.write_text("top-secret", encoding="utf-8")
            skill_dir = create_skill(tmp_path)
            escape_link = skill_dir / "references" / "escape.md"
            escape_link.symlink_to(outside)
            skill_md = (skill_dir / "SKILL.md").read_text(encoding="utf-8") + "\nSee [escape](references/escape.md).\n"
            (skill_dir / "SKILL.md").write_text(skill_md, encoding="utf-8")

            result = audit_mod.audit(skill_dir, strict_portable=True)
            self.assertFalse(result["passed"])
            error_codes = [item["code"] for item in result["errors"]]
            self.assertIn("unsafe-reference", error_codes)

    def test_secret_file_and_secret_content_detected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill_dir = create_skill(Path(tmp))
            (skill_dir / ".env").write_text("API_KEY=secret\n", encoding="utf-8")
            fake_key = "AKIA" + "0123456789ABCDEF"
            (skill_dir / "references" / "guide.md").write_text(f"# Guide\n\n{fake_key}\n", encoding="utf-8")
            result = audit_mod.audit(skill_dir, strict_portable=True)
            self.assertFalse(result["passed"])
            error_codes = [item["code"] for item in result["errors"]]
            self.assertIn("secret-file", error_codes)
            self.assertIn("possible-secret", error_codes)

    def test_allow_dir_mismatch_and_fail_on_warning(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill_md = (
                "---\n"
                "name: my-skill\n"
                "description: Helps audit skills. Use when validating.\n"
                "custom-host-field: true\n"
                "---\n\n"
                "# My Skill\n"
            )
            skill_dir = create_skill(Path(tmp), "My-Skill", skill_md)
            strict_default = audit_mod.audit(skill_dir, strict_portable=True)
            self.assertFalse(strict_default["passed"])
            self.assertIn("case mismatch", strict_default["errors"][0]["message"])

            allowed = audit_mod.audit(skill_dir, strict_portable=True, allow_dir_mismatch=True)
            self.assertTrue(allowed["passed"])
            self.assertEqual(allowed["warnings"][0]["code"], "host-frontmatter")

            fail_warn = audit_mod.audit(
                skill_dir, strict_portable=True, allow_dir_mismatch=True, fail_on_warning=True
            )
            self.assertFalse(fail_warn["passed"])


class PackageSkillTests(unittest.TestCase):
    def test_packages_using_canonical_name_from_repo_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            skill_md = (
                "---\n"
                "name: canonical-skill\n"
                "description: Packages cleanly. Use when testing zip creation.\n"
                "---\n\n"
                "# Canonical Skill\n"
            )
            repo_dir = create_skill(tmp_path, "Canonical-Skill-Repo", skill_md)
            (repo_dir / ".env").write_text("SECRET=1\n", encoding="utf-8")
            (repo_dir / ".env.example").write_text("SECRET=\n", encoding="utf-8")
            script_path = repo_dir / "scripts" / "helper.sh"
            script_path.parent.mkdir()
            script_path.write_text("#!/bin/sh\necho ok\n", encoding="utf-8")
            script_path.chmod(0o755)

            out_dir = repo_dir / "out"
            proc = subprocess.run(
                [sys.executable, str(PACKAGE_SCRIPT), str(repo_dir), "--output-dir", str(out_dir)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            zips = list(out_dir.glob("*.zip"))
            self.assertEqual(len(zips), 1)
            archive_path = zips[0]
            self.assertTrue(archive_path.name.startswith("canonical-skill-"))
            self.assertTrue(archive_path.with_suffix(".zip.sha256").is_file())

            with zipfile.ZipFile(archive_path) as zf:
                names = zf.namelist()
                self.assertIn("canonical-skill/SKILL.md", names)
                self.assertIn("canonical-skill/.env.example", names)
                self.assertNotIn("canonical-skill/.env", names)
                self.assertFalse(any("/out/" in n for n in names))
                info = zf.getinfo("canonical-skill/scripts/helper.sh")
                self.assertEqual(info.create_system, 3)
                self.assertEqual((info.external_attr >> 16) & 0o777, 0o755)

    def test_refuses_symlink_outside_skill_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            outside = tmp_path / "outside.txt"
            outside.write_text("nope", encoding="utf-8")
            skill_dir = create_skill(tmp_path)
            (skill_dir / "leak.txt").symlink_to(outside)
            out_dir = tmp_path / "dist"
            proc = subprocess.run(
                [sys.executable, str(PACKAGE_SCRIPT), str(skill_dir), "--output-dir", str(out_dir)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("outside skill root", proc.stderr)

    def test_packaged_repo_passes_strict_audit_when_extracted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            dist_dir = tmp_path / "dist"
            pkg = subprocess.run(
                [sys.executable, str(PACKAGE_SCRIPT), str(REPO_ROOT), "--output-dir", str(dist_dir)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(pkg.returncode, 0, pkg.stderr)
            zips = list(dist_dir.glob("nexus-skill-engineer-*.zip"))
            self.assertEqual(len(zips), 1)

            extract_dir = tmp_path / "extracted"
            with zipfile.ZipFile(zips[0]) as zf:
                zf.extractall(extract_dir)

            extracted_skill = extract_dir / "nexus-skill-engineer"
            self.assertTrue(extracted_skill.is_dir())
            audit_proc = subprocess.run(
                [
                    sys.executable,
                    str(AUDIT_SCRIPT),
                    str(extracted_skill),
                    "--strict-portable",
                    "--fail-on-warning",
                    "--format",
                    "json",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(audit_proc.returncode, 0, audit_proc.stdout + audit_proc.stderr)
            payload = json.loads(audit_proc.stdout)
            self.assertTrue(payload["passed"])
            self.assertEqual(payload["errors"], [])
            self.assertEqual(payload["warnings"], [])


if __name__ == "__main__":
    unittest.main()
