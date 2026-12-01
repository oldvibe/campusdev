"""Summarise CPython trace output without requiring a downloaded package."""
from __future__ import annotations

import re
from pathlib import Path
import sys


EXECUTED = re.compile(r"^\s*\d+:")
MISSING = re.compile(r"^>>>>>>")


def main() -> int:
    report_dir = Path(sys.argv[1] if len(sys.argv) > 1 else ".coverage-trace")
    files = [path for path in report_dir.rglob("*.cover") if "campusdev" in path.name]
    executed = total = 0
    for path in files:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if EXECUTED.match(line):
                total += 1
                executed += 1
            elif MISSING.match(line):
                total += 1
    percent = 100 * executed / total if total else 0.0
    print(f"Trace coverage: {executed}/{total} executable annotated lines ({percent:.1f}%).")
    print(f"Detailed trace data: {report_dir}")
    return 0 if total else 1


if __name__ == "__main__":
    raise SystemExit(main())
