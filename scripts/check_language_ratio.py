#!/usr/bin/env python
"""Check that Python stays above the required share of the repository's bytes.

GitHub Linguist computes language statistics by byte count and excludes files
marked ``linguist-vendored`` or ``linguist-documentation`` in .gitattributes.
This script reproduces that calculation locally so the team can see the number
before pushing -- the project has to stay above 50% Python.

Usage:
    python scripts/check_language_ratio.py [--threshold 50] [--root .]
"""

from __future__ import annotations

import argparse
import fnmatch
import sys
from collections import defaultdict
from pathlib import Path

# Extension (or exact file name) -> language name, mirroring Linguist's
# mapping for the file types this project actually uses.
LANGUAGE_BY_SUFFIX = {
    ".py": "Python",
    ".pyi": "Python",
    ".vue": "Vue",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".json": "JSON",
    ".html": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".toml": "TOML",
    ".yml": "YAML",
    ".yaml": "YAML",
    ".ini": "INI",
    ".cfg": "INI",
    ".txt": "Text",
    ".sh": "Shell",
    ".bat": "Batchfile",
    ".cmd": "Batchfile",
    ".sql": "SQL",
}

# Files Linguist does not count towards the language statistics.
DOCUMENTATION_SUFFIXES = {".md", ".markdown", ".rst", ".txt"}
BINARY_SUFFIXES = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".ico",
    ".pdf",
    ".zip",
    ".gz",
    ".woff",
    ".woff2",
    ".ttf",
    ".eot",
    ".mp3",
    ".mp4",
    ".webm",
    ".exe",
    ".dll",
    ".db",
    ".sqlite",
}

# Directories that never contain hand-written source.
SKIPPED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".idea",
    ".vscode",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "dist",
    "build",
    ".vite",
    "static",
    ".mise",
}


def parse_gitattributes(root: Path) -> tuple[list[str], list[str]]:
    """Return the vendored and documentation patterns declared in .gitattributes."""
    vendored: list[str] = []
    documentation: list[str] = []
    path = root / ".gitattributes"
    if not path.exists():
        return vendored, documentation

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        pattern, attribute = parts[0], parts[1]
        if attribute == "linguist-vendored":
            vendored.append(pattern)
        elif attribute == "linguist-documentation":
            documentation.append(pattern)
    return vendored, documentation


def matches_any(path: Path, root: Path, patterns: list[str]) -> bool:
    """True when the path matches any of the given glob patterns."""
    relative = path.relative_to(root).as_posix()
    name = path.name
    for pattern in patterns:
        if fnmatch.fnmatch(relative, pattern) or fnmatch.fnmatch(name, pattern):
            return True
        # Support a leading directory prefix such as "frontend/dist/**".
        prefix = pattern.split("/**", 1)[0]
        if pattern.endswith("/**") and (relative == prefix or relative.startswith(prefix + "/")):
            return True
    return False


def language_of(path: Path) -> str | None:
    """Language name for a file, or None when Linguist would not count it."""
    suffix = path.suffix.lower()
    if suffix in BINARY_SUFFIXES:
        return None
    if suffix in DOCUMENTATION_SUFFIXES:
        return None
    if path.name in {"Dockerfile", "Makefile"}:
        return path.name
    return LANGUAGE_BY_SUFFIX.get(suffix)


def collect(root: Path, vendored: list[str], documentation: list[str]) -> dict[str, int]:
    """Total the bytes per language across the repository."""
    totals: dict[str, int] = defaultdict(int)
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIPPED_DIRS for part in path.relative_to(root).parts):
            continue
        if matches_any(path, root, vendored) or matches_any(path, root, documentation):
            continue
        language = language_of(path)
        if language is None:
            continue
        totals[language] += path.stat().st_size
    return dict(totals)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--threshold", type=float, default=50.0, help="minimum Python percentage")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args(argv)

    root = args.root.resolve()
    vendored, documentation = parse_gitattributes(root)
    totals = collect(root, vendored, documentation)

    total_bytes = sum(totals.values())
    python_bytes = totals.get("Python", 0)
    percentage = (python_bytes / total_bytes * 100) if total_bytes else 0.0

    print(f"Repository: {root}")
    print(f"Counted {total_bytes:,} bytes across {len(totals)} languages\n")
    for language, size in sorted(totals.items(), key=lambda item: -item[1]):
        share = size / total_bytes * 100 if total_bytes else 0.0
        marker = " <-" if language == "Python" else ""
        print(f"  {language:<12} {size:>9,} bytes  {share:>5.1f}%{marker}")

    print(f"\nPython share: {percentage:.1f}% (threshold {args.threshold:.1f}%)")

    if percentage < args.threshold:
        print("FAIL: Python is below the required share of the repository.")
        return 1
    print("OK: Python is above the required share of the repository.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
