# CampusDev

A small, read-only Linux diagnostic toolkit for students working on shared or restricted development machines. Independent project; not affiliated with 42 or 1337.

## Quick start
Python 3.9+ is required. No sudo or third-party runtime dependencies.

```sh
python3 -m campusdev doctor
python3 -m campusdev disk --path "$HOME"
python3 -m campusdev git --path .
python3 -m campusdev cache
```

Run these commands from the repository root. Optional installation in a virtual environment: `python3 -m venv .venv`, `source .venv/bin/activate`, `python -m pip install .`.

- `doctor`: available tools and home filesystem space.
- `disk`: filesystem capacity for a selected path (not a user quota).
- `git`: branch and changed-entry count without optional Git index writes.
- `cache`: approximate logical sizes of common cache directories; does not follow symlinks or delete files. Large directories may take time to scan. Permission errors can make totals incomplete.

Output is JSON for scripting. Diagnostics are local; no telemetry. Review paths and branch names before sharing output.

## Testing
`python3 -m unittest discover -s tests -v`

## Status
Initial prototype v0.1.0. Adoption and external contributions are not yet established. Feedback and reproducible bug reports are welcome.

See CONTRIBUTING.md for contribution guidance and ROADMAP.md for planned work.
