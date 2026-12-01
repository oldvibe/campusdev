"""Small dependency-free quality gate used by the Makefile.

This is intentionally modest rather than pretending to replace a full linter:
it checks syntax, line length and whitespace consistently on systems where
third-party developer tools cannot be installed.
"""
from __future__ import annotations

import argparse
import ast
from pathlib import Path
import sys


ROOTS = (Path("campusdev"), Path("tests"), Path("tools"))


def python_files() -> list[Path]:
    return sorted(path for root in ROOTS if root.exists() for path in root.rglob("*.py") if "__pycache__" not in path.parts)


def format_files(files: list[Path]) -> None:
    for path in files:
        original = path.read_text(encoding="utf-8")
        formatted = "\n".join(line.rstrip() for line in original.splitlines()) + "\n"
        if original != formatted:
            path.write_text(formatted, encoding="utf-8")
            print(f"formatted {path}")


def check(files: list[Path]) -> int:
    errors: list[str] = []
    for path in files:
        source = path.read_text(encoding="utf-8")
        try:
            ast.parse(source, filename=str(path))
        except SyntaxError as exc:
            errors.append(f"{path}:{exc.lineno}: syntax error: {exc.msg}")
        for number, line in enumerate(source.splitlines(), 1):
            if line.rstrip() != line:
                errors.append(f"{path}:{number}: trailing whitespace")
            if len(line) > 160:
                errors.append(f"{path}:{number}: line exceeds 160 columns ({len(line)})")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"quality gate passed for {len(files)} Python files")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--format", action="store_true", dest="format_files")
    args = parser.parse_args()
    files = python_files()
    if args.format_files:
        format_files(files)
    return check(files)


if __name__ == "__main__":
    raise SystemExit(main())
