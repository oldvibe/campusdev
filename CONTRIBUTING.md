# Contributing to CampusDev

Thank you for helping make restricted Linux environments easier to understand.
Small, focused pull requests are easiest to review.

## Development workflow

1. Create a branch and make a narrowly scoped change.
2. Preserve the core guarantees: no sudo, no telemetry, no network probing, no
   untrusted project-script execution, and no implicit destructive action.
3. Add deterministic tests. Mock commands and use temporary directories rather
   than asserting the contributor's machine state.
4. Run `make check`; run `make coverage` when changing core diagnostic or safety
   code. Run `make build` before release-related work.
5. Describe Linux/Python versions and manually tested commands in the PR.

Do not commit `__pycache__`, virtual environments, build artefacts, personal
paths, credentials, or screenshots that reveal private information.

## Design principles

- Label partial, inaccessible, logical, quota, and filesystem measurements
  accurately. Do not fill gaps with estimated values unless they are labelled.
- Every external command needs fixed arguments, a timeout, safe output handling,
  and a useful unavailable/permission error path.
- New deletion behavior requires dry-run output, an explicit allow-list,
  confirmation, and deletion-time revalidation. General recursive cache removal
  will not be accepted.
- Keep the dependency-free CLI usable before adding a library dependency.
- Keep JSON output stable where practical; it is part of the automation surface.

## Reporting issues

Use the issue templates and redact paths, remote URLs, tokens, and personal
system details. Report security vulnerabilities according to [SECURITY.md](SECURITY.md),
not in a public issue.
