# Architecture

CampusDev is intentionally small and layered so it can run on restricted Linux
workstations without Rich, Textual, psutil, root, or a daemon.

```text
CLI (__main__) ──> collectors (/proc + fixed local commands)
       │                    │
       ├──────────> storage (bounded safe traversal + quota)
       ├──────────> advanced (Docker, Git, project, cleanup policy)
       └──────────> ui (responsive ANSI/plain terminal renderer)
```

- `campusdev.__main__` owns argument validation, JSON-vs-terminal selection,
  compatibility helpers, and the dashboard event loop.
- `collectors.py` reads local Linux interfaces and invokes fixed, non-mutating
  commands with a timeout. It returns partial data rather than raising for
  normal access limitations.
- `storage.py` traverses directories without following symlinks. It de-duplicates
  regular files by `(device, inode)`, bounds depth/time, reports cancellation,
  recognises common development artefacts, and keeps quota separate.
- `advanced.py` composes higher-level diagnostics and contains the cleanup
  allow-list plus deletion-time revalidation.
- `ui.py` contains no data-collection logic. It honours `NO_COLOR`, a dumb
  terminal, terminal width, and sanitises diagnostic output before printing.

External command invocations use argument arrays, fixed command names, captured
output, and timeouts. CampusDev does not interpolate user paths into a shell.

## Extension guide

Add a collector before adding a screen. Give every unavailable or incomplete
measurement an explicit field and accompanying scope/note. Add deterministic
tests that mock commands or use temporary directories. New cleanup targets need
a narrow user-owned allow-list, dry-run representation, explicit confirmation,
and deletion-time checks; broad recursive deletion is not acceptable.
