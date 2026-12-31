# CampusDev

[![CI](https://github.com/oldvibe/campusdev/actions/workflows/ci.yml/badge.svg)](https://github.com/oldvibe/campusdev/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**Local Linux diagnostics for developers on shared and restricted machines.**

CampusDev is a dependency-free Linux developer toolkit for students using
shared, restricted, or low-resource machines. It turns local system facts into
a readable terminal dashboard and keeps JSON output clean for shell automation.
It is an independent project and is not affiliated with 42 or 1337.

> CampusDev reads local system state. It does not send telemetry, require sudo,
> scan a network, execute project scripts, fetch Git remotes, or make Docker
> changes. Its cleanup command is intentionally much narrower than a general
> cache remover.

## Highlights

- **Operational visibility:** inspect compute, process, storage, Docker, Git and local networking from one terminal.
- **Automation-friendly:** structured JSON for redirected output and human-readable views for interactive use.
- **Restricted environments:** no daemon, sudo, runtime dependencies or remote service required.
- **Conservative by design:** bounded scans, explicit partial results, read-only diagnostics and narrowly scoped cleanup.

## Quick start

Python 3.9+ and Linux are required. No runtime package needs to be downloaded.

```sh
git clone https://github.com/oldvibe/campusdev.git
cd campusdev
python3 -m campusdev dashboard
python3 -m campusdev doctor --pretty
python3 -m campusdev disk --path "$HOME" --depth 4 --pretty
python3 -m campusdev project --path . --pretty
```

For a dedicated user-local installation:

```sh
make setup
.venv/bin/campusdev dashboard
```

Use `NO_COLOR=1`, `--no-color`, or `TERM=dumb` for a plain terminal. Redirected
diagnostics produce JSON by default; `--json` explicitly selects it and
`--pretty` forces the formatted view. Do not combine `--json` with an
interactive dashboard or `cleanup --apply`.

## Commands

| Command | What it does |
| --- | --- |
| `dashboard [--watch --interval 1]` | Health overview and keyboard-numbered command center; watch mode refreshes local snapshots. |
| `doctor` | System, CPU, memory, home filesystem, and development-tool health. |
| `cpu` | CPU model, physical/logical cores when exposed, short-interval total/per-core usage, load, and top visible processes. |
| `memory` | RAM/swap usage plus top visible processes by memory. |
| `disk` / `storage` | Mounted filesystem capacity, bounded logical directory scan, largest accessible files/directories, developer artefacts, and quota when exposed. |
| `cache` | Read-only logical sizes for recognised user developer caches. |
| `network` | Local interfaces, addresses where `ip` is available, interface counters, and local listening ports. |
| `ports` | Local listening TCP/UDP sockets via `ss`; no network probe is sent. |
| `docker` | Client/daemon/Compose availability, containers, images, volumes, networks, and Docker disk report; never removes anything. |
| `git` | Local porcelain Git status with staged, unstaged, untracked, conflict, and ahead/behind counts. |
| `git-assistant` | Read-only Git overview, credential-redacted remotes, recent commits, stashes, branches, and safe advice. |
| `project` | Detects Python, Node/TypeScript, Angular, Java/Maven/Gradle, C/C++/CMake/Make, Go, Rust, and Compose manifests without running them. |
| `cpp` | GCC, Clang, CC, C++, Make, GDB, Valgrind, and Norminette availability/version checks. |
| `setup` | Bash/Zsh, PATH, virtual environment, Git identity, and installed-tool recommendations; changes nothing. |
| `system` | OS, kernel, architecture, host, uptime, current shell, and current user. |
| `cleanup` | Dry-run preview of CampusDev's own old logs only. |

Useful storage options are `--path PATH`, `--depth N`, `--limit N`, `--sort`
(`size`, `name`, or `percent`), and `--time-limit SECONDS`. A time or depth limit returns an honest *partial* scan;
CampusDev never invents the unscanned size. `--time-limit 0` disables the time
cap. The Python API also accepts a cancellation event in `scan_directory()` for
integrators building a different front end.

## Architecture

~~~mermaid
flowchart LR
  CLI[CLI and dashboard] --> collectors[Linux collectors]
  CLI --> storage[Storage traversal]
  CLI --> advanced[Project, Git, Docker and cleanup]
  collectors --> state[Local system state]
  storage --> files[Local filesystem]
  advanced --> state
  CLI --> ui[Terminal renderer / JSON output]
~~~

| Module | Responsibility |
| --- | --- |
| [`__main__.py`](campusdev/__main__.py) | Argument parsing, routing, output selection and dashboard event loop |
| [`collectors.py`](campusdev/collectors.py) | Linux system facts and bounded local commands |
| [`storage.py`](campusdev/storage.py) | Directory traversal, inode de-duplication, limits and quota |
| [`advanced.py`](campusdev/advanced.py) | Higher-level diagnostics and cleanup validation |
| [`ui.py`](campusdev/ui.py) | Responsive ANSI/plain-terminal rendering |

See the [architecture and extension guide](docs/ARCHITECTURE.md) for details.

## Safe cleanup

`cleanup` is dry-run by default. The only supported deletion target is a
user-owned, unlinked regular `*.log` file older than seven days in
`~/.cache/campusdev`. Before deletion it checks every candidate again by
directory file descriptor, owner, inode, device, type, link count, modification
time, and `O_NOFOLLOW`; it then asks the user to type `DELETE`.

```sh
python3 -m campusdev cleanup --pretty
python3 -m campusdev cleanup --apply
```

It never deletes browser, IDE, npm, Maven, Gradle, project, Git, credential, or
configuration data. This conservative scope is deliberate.

## Make targets

`make` and `make help` show the current target reference. The most common
targets are `setup`, `run`, `doctor`, `disk`, `memory`, `docker`, `git`,
`ports`, `project`, `cpp`, `cleanup`, `test`, `coverage`, `lint`, `format`,
`check`, `build`, `install`, `uninstall`, `clean`, `fclean`, `re`, `version`,
and `ci`. Pass a path to Make commands with `TARGET_PATH=/some/project`.

The project deliberately uses a stdlib quality gate and trace report so these
targets work without downloading a formatter, linter, or coverage package.
`make coverage` writes its detailed data to `.coverage-trace/`; generated data
is removed by `make clean`.

## Accuracy and limits

- CPU use is a short `/proc/stat` sample, not a fabricated rolling graph.
- Memory and process data are system-visible; containers/cgroups and permissions
  can restrict what is visible.
- Directory values are *logical* unique regular-file sizes. Symlinks are not
  followed; hard links are counted once. They are not filesystem allocation or
  quota figures.
- Quota is shown only if a system `quota -s` invocation succeeds. Filesystem
  capacity and directory size are always labelled separately.
- Docker, `ss`, `ip`, Git, and tool diagnostics degrade to actionable
  unavailable/error states when a command is absent or access is denied.
- Screenshots are intentionally not included: the interface adapts to terminal
  dimensions and colour support, so static captures would not be a reliable
  representation of every environment.

## Development

```sh
make test
make check
make coverage
make build
```

See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md),
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/INSTALLATION.md](docs/INSTALLATION.md),
and [ROADMAP.md](ROADMAP.md).

CI verifies the project on Python 3.9, 3.10, 3.11 and 3.12 on Linux. Automated tests cover CLI output, collectors, storage, terminal rendering and advanced diagnostics. See [CHANGELOG.md](CHANGELOG.md) for release history and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) for community expectations.

## License

MIT License. Copyright (c) 2026 CampusDev contributors. See [LICENSE](LICENSE).
