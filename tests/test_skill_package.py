# Author: Marcos de Castro
# X/Twitter: @oMarcosdeCastro
# SPDX-License-Identifier: Apache-2.0
"""Package checks: Agent Skills spec limits, version parity, links, portability."""
from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "deep-research"
SKILL_MD = SKILL_DIR / "SKILL.md"
MANIFESTS = [
    ROOT / "plugin.json",
    ROOT / ".claude-plugin" / "plugin.json",
    ROOT / ".codex-plugin" / "plugin.json",
    ROOT / ".cursor-plugin" / "plugin.json",
]
MARKETPLACES = [ROOT / ".claude-plugin" / "marketplace.json", ROOT / ".agents" / "plugins" / "marketplace.json"]
SKIP_DIRS = {".git", "node_modules", "__pycache__"}
# The public skill must not depend on one machine's paths. Maintainers can add
# private names (local skills, folders) through an environment variable, so the
# list itself never ships: DEEP_RESEARCH_DENYLIST="name-a|name-b".
MACHINE_PATHS = r"(?:/Users|/home|~)/|[A-Za-z]:[\\/](?i:Users)[\\/]"
EXTRA = os.environ.get("DEEP_RESEARCH_DENYLIST", "").strip()
LOCAL_ONLY = re.compile(MACHINE_PATHS + (f"|{EXTRA}" if EXTRA else ""))


def frontmatter(path: Path) -> tuple[dict[str, str], dict[str, str], list[str]]:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not match:
        raise AssertionError(f"{path} has no frontmatter")
    top: dict[str, str] = {}
    meta: dict[str, str] = {}
    raw: list[str] = match.group(1).splitlines()
    section = None
    for line in raw:
        if "\t" in line:
            raise AssertionError(f"tab in frontmatter: {line!r}")
        if not line.strip():
            continue
        if line.startswith("  "):
            if section != "metadata":
                raise AssertionError(f"unexpected indented line: {line!r}")
            key, _, value = line.strip().partition(": ")
            meta[key] = value
        else:
            key, _, value = line.partition(":")
            section = key if not value.strip() else None
            top[key] = value.strip()
    return top, meta, raw


def unquote(value: str) -> str:
    return value[1:-1] if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'" else value


def markdown_files() -> list[Path]:
    """Tracked Markdown files only, so ignored local folders never count."""
    try:
        listed = subprocess.run(["git", "ls-files", "-z", "--", "*.md"], cwd=ROOT,
                                capture_output=True, check=True).stdout.decode().split("\0")
        files = [ROOT / name for name in listed if name]
        if files:
            return files
    except (OSError, subprocess.CalledProcessError):
        pass
    return [p for p in ROOT.rglob("*.md") if not SKIP_DIRS.intersection(p.relative_to(ROOT).parts)]


class SpecTests(unittest.TestCase):
    def setUp(self) -> None:
        self.top, self.meta, self.raw = frontmatter(SKILL_MD)

    def test_name(self) -> None:
        name = self.top["name"]
        self.assertRegex(name, r"^[a-z0-9]+(-[a-z0-9]+)*$")
        self.assertLessEqual(len(name), 64)
        self.assertEqual(name, SKILL_DIR.name)

    def test_lengths(self) -> None:
        self.assertTrue(1 <= len(unquote(self.top["description"])) <= 1024)
        self.assertLessEqual(len(unquote(self.top.get("compatibility", ""))), 500)

    def test_unquoted_scalars_have_no_colon_space(self) -> None:
        for line in self.raw:
            key, _, value = line.strip().partition(": ")
            if value and value[0] not in "\"'":
                self.assertNotIn(": ", value, f"quote the value of {key}")

    def test_metadata_values_are_strings(self) -> None:
        for key, value in self.meta.items():
            self.assertRegex(value, r'^".*"$', f"metadata.{key} must be a quoted string")
        self.assertEqual(unquote(self.meta["author"]), "Marcos de Castro")

    def test_body_budget(self) -> None:
        text = SKILL_MD.read_text(encoding="utf-8")
        self.assertLessEqual(len(text.splitlines()), 500)
        self.assertLess(len(text) / 4, 5000, "SKILL.md body should stay under ~5000 tokens")


class PackageTests(unittest.TestCase):
    def test_machine_path_detection(self) -> None:
        for root in ("/Users", "/home", "~", "C:/Users", "D:/users"):
            path = "/".join((root, "9example", "notes.md"))
            with self.subTest(root=root):
                self.assertRegex(path, MACHINE_PATHS)
                if ":" in root:
                    self.assertRegex(path.replace("/", "\\"), MACHINE_PATHS)
        self.assertNotRegex("references/report-template.md", MACHINE_PATHS)

    def test_versions_match(self) -> None:
        _, meta, _ = frontmatter(SKILL_MD)
        version = unquote(meta["version"])
        for path in MANIFESTS:
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["version"], version, path)
        for path in MARKETPLACES:
            data = json.loads(path.read_text(encoding="utf-8"))
            if "metadata" in data:
                self.assertEqual(data["metadata"]["version"], version, path)
            self.assertTrue(data["plugins"], path)
            for plugin in data["plugins"]:
                self.assertEqual(plugin["version"], version, path)
        yaml_text = (SKILL_DIR / "agents" / "openai.yaml").read_text(encoding="utf-8")
        self.assertIn(f'version: "{version}"', yaml_text)
        self.assertIn(f"## [{version}]", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))
        self.assertIn(f"\n- {version} ", SKILL_MD.read_text(encoding="utf-8"), "add a Version Baseline entry")
        agent = (SKILL_DIR / "scripts" / "citation_http.py").read_text(encoding="utf-8")
        self.assertIn(f"citation-check/{version.rpartition('.')[0]})", agent)

    def test_scripts_use_the_standard_library_only(self) -> None:
        scripts = list((SKILL_DIR / "scripts").glob("*.py"))
        allowed = sys.stdlib_module_names | {path.stem for path in scripts}
        for path in scripts:
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                names = [alias.name for alias in node.names] if isinstance(node, ast.Import) else []
                if isinstance(node, ast.ImportFrom):
                    names = [node.module or ""]
                for name in names:
                    self.assertIn(name.split(".")[0], allowed, path.name)

    def test_manifest_names(self) -> None:
        for path in MANIFESTS + MARKETPLACES:
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["name"], "deep-research-optimized", path)

    def test_relative_links_resolve(self) -> None:
        link = re.compile(r"\]\(([^)\s]+)\)|src=\"([^\"]+)\"")
        for path in markdown_files():
            text = re.sub(r"```.*?```", "", path.read_text(encoding="utf-8"), flags=re.S)
            for match in link.finditer(text):
                target = (match.group(1) or match.group(2)).split("#")[0]
                if not target or re.match(r"^[a-z]+:", target):
                    continue
                self.assertTrue((path.parent / target).exists(), f"{path.relative_to(ROOT)} -> {target}")

    def test_public_skill_has_no_local_dependencies(self) -> None:
        for path in SKILL_DIR.rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                hit = LOCAL_ONLY.search(path.read_text(encoding="utf-8"))
                self.assertIsNone(hit, f"{path.relative_to(ROOT)} mentions {hit and hit.group(0)}")

    def test_attribution_in_every_skill_file(self) -> None:
        for path in SKILL_DIR.rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                text = path.read_text(encoding="utf-8")
                self.assertIn("Marcos de Castro", text, path)
                self.assertIn("@oMarcosdeCastro", text, path)


if __name__ == "__main__":
    unittest.main()
