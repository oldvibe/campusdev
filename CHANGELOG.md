# Changelog

All notable changes are documented here. This project uses a lightweight
Keep-a-Changelog-style format.

## 0.4.0 — 2026-12-01

### Added

- Responsive terminal command center with NO_COLOR/plain-terminal support.
- CPU, memory, system, network, advanced storage, Docker, Git, project, C/C++,
  and environment diagnostics.
- Bounded, cancellable, hard-link-aware storage traversal and developer artefact
  detection.
- Guarded cleanup accounting that distinguishes estimated and actual reclaimed
  bytes.
- Makefile, stdlib quality/coverage helpers, architecture documentation,
  security policy, conduct policy, issue templates, and CI workflow.

### Changed

- JSON is clean and automatically selected when output is redirected.
- Git remote URLs redact URL credentials before display.
- Docker and socket permission failures are explicit unavailable states.

### Security

- Cleanup revalidates candidate file identity and ownership through a
  no-follow directory descriptor before unlinking.
