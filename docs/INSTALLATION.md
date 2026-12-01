# Installation

CampusDev supports Linux with Python 3.9 or newer and has no third-party
runtime dependency. It never needs sudo for its core diagnostics.

## Run from a checkout

```sh
git clone https://github.com/oldvibe/campusdev.git
cd campusdev
python3 -m campusdev doctor --pretty
```

## Dedicated local environment

```sh
make setup
.venv/bin/campusdev dashboard
```

`make setup` creates only `./.venv` and installs the local checkout there. It
does not alter Bash/Zsh files, install operating-system packages, or use sudo.

## Build a wheel

```sh
make build
python3 -m venv /tmp/campusdev-venv
/tmp/campusdev-venv/bin/pip install dist/campusdev_toolkit-*.whl
```

The wheel command uses the currently installed build backend without build
isolation; this keeps the default project workflow from requiring a download.
Use `make uninstall` to uninstall only from the dedicated `./.venv`.
