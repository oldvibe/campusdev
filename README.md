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
Prototype v0.3.0. Adoption and external contributions are not yet established. Feedback and reproducible bug reports are welcome.

See CONTRIBUTING.md for contribution guidance and ROADMAP.md for planned work.

## Version 0.3.0 — additional commands

Run `python3 -m campusdev COMMAND` (or `campusdev COMMAND` after installation).

| Command | Purpose |
| --- | --- |
| `cleanup` | Preview old logs in CampusDev's own cache only |
| `cleanup --apply` | Delete eligible logs only after typing DELETE |
| `docker` | Local Docker version, Compose and container status |
| `ports` | Local listening TCP/UDP sockets via ss; no network scanning |
| `memory` | Linux system memory and top processes by RSS |
| `cpp` | Check C/C++ compiler and debugging tool versions |
| `setup` | User-space setup recommendations, no automatic installation |
| `dashboard` | Interactive numbered terminal menu |
| `project --path .` | Detect build manifests and required tools, without running builds |
| `git-assistant --path .` | Explain local Git status and suggest next steps |

Cleanup does not delete browser, IDE, npm or Maven caches. It is intentionally limited to user-owned regular log files older than seven days in `~/.cache/campusdev`. Dashboard cleanup is preview-only. Docker checks require an installed CLI and access to the configured daemon. Memory figures are system-visible, not a per-user quota. Git advice is based on locally cached state.

## Terminal experience (v0.3.0)

Interactive terminals now show a colored command center, storage and RAM gauges,
readable sizes, status indicators and structured diagnostic sections. Redirected
output retains JSON by default for scripts. Use `--json` to explicitly select JSON,
`--pretty` to force the formatted report, and `--no-color` or `NO_COLOR=1` for plain text.

```sh
python3 -m campusdev dashboard
python3 -m campusdev doctor --pretty
python3 -m campusdev disk --json
```
