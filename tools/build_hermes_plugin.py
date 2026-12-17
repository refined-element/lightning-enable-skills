#!/usr/bin/env python3
"""Build the Hermes plugin package in ``hermes-plugin/`` from ``skills/``.

The Hermes plugin catalog installs one directory at a pinned commit. That
directory has to contain the skills it ships, so ``hermes-plugin/skills/`` is a
copy of the bundled skills, not a symlink (Hermes refuses symlinks that leave
the package). This script is the only way that copy should change:

    python3 tools/build_hermes_plugin.py          # rebuild hermes-plugin/skills
    python3 tools/build_hermes_plugin.py --check  # exit 1 if it is out of date

``tests/test_hermes_plugin.py`` runs the check, so a skill edit without a
rebuild fails CI instead of shipping a stale copy to Hermes users.

Standard library only. Runs no network calls and executes nothing it copies.
"""
from __future__ import annotations

import argparse
import filecmp
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = REPO_ROOT / "skills"
PLUGIN_SKILLS_DIR = REPO_ROOT / "hermes-plugin" / "skills"

# Skills shipped in the Hermes plugin. design-a-shirt is left out: it drives one
# storefront rather than general L402 buying or selling, so it stays available
# from this repo without being installed for every Hermes user of the plugin.
EXCLUDED = {"design-a-shirt"}

IGNORED_NAMES = {"__pycache__", ".DS_Store", ".pytest_cache"}


def bundled_skills() -> list[str]:
    return sorted(
        p.name
        for p in SKILLS_DIR.iterdir()
        if p.is_dir() and (p / "SKILL.md").is_file() and p.name not in EXCLUDED
    )


def _files(root: Path) -> set[Path]:
    out = set()
    for p in root.rglob("*"):
        if any(part in IGNORED_NAMES or part.endswith(".pyc") for part in p.parts):
            continue
        if p.is_file():
            out.add(p.relative_to(root))
    return out


def differences() -> list[str]:
    problems: list[str] = []
    expected = bundled_skills()
    present = (
        sorted(p.name for p in PLUGIN_SKILLS_DIR.iterdir() if p.is_dir())
        if PLUGIN_SKILLS_DIR.is_dir()
        else []
    )
    for name in sorted(set(expected) ^ set(present)):
        problems.append(f"skill set differs: {name}")
    for name in set(expected) & set(present):
        src, dst = SKILLS_DIR / name, PLUGIN_SKILLS_DIR / name
        src_files, dst_files = _files(src), _files(dst)
        for rel in sorted(src_files ^ dst_files):
            problems.append(f"{name}/{rel}: present on one side only")
        for rel in sorted(src_files & dst_files):
            if not filecmp.cmp(src / rel, dst / rel, shallow=False):
                problems.append(f"{name}/{rel}: content differs")
    return problems


def build() -> None:
    if PLUGIN_SKILLS_DIR.exists():
        shutil.rmtree(PLUGIN_SKILLS_DIR)
    PLUGIN_SKILLS_DIR.mkdir(parents=True)
    ignore = shutil.ignore_patterns(*IGNORED_NAMES, "*.pyc")
    for name in bundled_skills():
        shutil.copytree(SKILLS_DIR / name, PLUGIN_SKILLS_DIR / name, ignore=ignore)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if hermes-plugin/skills is stale")
    args = parser.parse_args(argv)
    if args.check:
        problems = differences()
        for line in problems:
            print(line, file=sys.stderr)
        if problems:
            print("hermes-plugin/skills is stale: run python3 tools/build_hermes_plugin.py", file=sys.stderr)
            return 1
        print(f"hermes-plugin/skills is current ({len(bundled_skills())} skills)")
        return 0
    build()
    print(f"built hermes-plugin/skills ({len(bundled_skills())} skills)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
