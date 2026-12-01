"""Remove only known generated files within this repository."""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil


ROOT = Path(__file__).resolve().parents[1]
GENERATED = ("build", "dist", ".pytest_cache", ".coverage-trace")


def remove(path: Path) -> None:
    if not path.exists() and not path.is_symlink():
        return
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink()
    print(f"removed {path.relative_to(ROOT)}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--venv", action="store_true")
    parser.add_argument("--coverage-only", action="store_true")
    args = parser.parse_args()
    if args.coverage_only:
        remove(ROOT / ".coverage-trace")
        return 0
    for name in GENERATED:
        remove(ROOT / name)
    for base in (ROOT / "campusdev", ROOT / "tests", ROOT / "tools"):
        if base.exists():
            for path in base.rglob("__pycache__"):
                remove(path)
    for path in ROOT.glob("*.egg-info"):
        remove(path)
    if args.venv:
        remove(ROOT / ".venv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
