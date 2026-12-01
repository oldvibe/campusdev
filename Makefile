PYTHON ?= python3
VENV ?= .venv
VENV_PYTHON := $(VENV)/bin/python
TARGET_PATH ?= .

.DEFAULT_GOAL := help
.PHONY: help setup run doctor disk memory docker git ports project cpp cleanup test coverage lint format check build install uninstall clean fclean re version ci

help: ## Show the available CampusDev commands
	@awk 'BEGIN {FS = ":.*##"; printf "\nCampusDev developer toolkit\n\nUsage: make <target>\n\nTargets:\n"} /^[a-zA-Z][a-zA-Z0-9_-]*:.*##/ {printf "  %-12s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

setup: ## Create a local virtual environment and install CampusDev
	@$(PYTHON) -m venv $(VENV)
	@$(VENV_PYTHON) -m pip install --no-build-isolation -e .

run: ## Start the interactive dashboard
	@$(PYTHON) -m campusdev dashboard

doctor: ## Show system health diagnostics
	@$(PYTHON) -m campusdev doctor --pretty

disk: ## Analyze storage for TARGET_PATH (default: current directory)
	@$(PYTHON) -m campusdev disk --path "$(TARGET_PATH)" --pretty

memory: ## Analyze memory and top accessible processes
	@$(PYTHON) -m campusdev memory --pretty

docker: ## Run read-only Docker diagnostics
	@$(PYTHON) -m campusdev docker --pretty

git: ## Run read-only Git diagnostics for TARGET_PATH
	@$(PYTHON) -m campusdev git-assistant --path "$(TARGET_PATH)" --pretty

ports: ## Display local listening ports; never scans the network
	@$(PYTHON) -m campusdev ports --pretty

project: ## Detect project manifests and requirements for TARGET_PATH
	@$(PYTHON) -m campusdev project --path "$(TARGET_PATH)" --pretty

cpp: ## Check C/C++ compilers and debugging tools
	@$(PYTHON) -m campusdev cpp --pretty

cleanup: ## Preview the narrow, safe cleanup allow-list
	@$(PYTHON) -m campusdev cleanup --pretty

test: ## Run all automated tests
	@$(PYTHON) -m unittest discover -s tests -v

coverage: ## Generate a stdlib trace coverage report in .coverage-trace
	@$(PYTHON) tools/clean.py --coverage-only
	@$(PYTHON) -m trace --count --missing --coverdir .coverage-trace tools/run_tests.py
	@$(PYTHON) tools/coverage_report.py .coverage-trace

lint: ## Check Python syntax, trailing whitespace and line length
	@$(PYTHON) tools/quality.py

format: ## Apply the project's dependency-free whitespace formatter
	@$(PYTHON) tools/quality.py --format

check: lint test ## Run the local quality gate and test suite

build: ## Build a wheel into dist without sudo
	@$(PYTHON) -m pip wheel --no-deps --no-build-isolation --wheel-dir dist .

install: setup ## Install CampusDev into the dedicated local environment

uninstall: ## Remove CampusDev from the dedicated local environment only
	@if test -x "$(VENV_PYTHON)"; then $(VENV_PYTHON) -m pip uninstall -y campusdev-toolkit; else echo "No dedicated environment at $(VENV)."; fi

clean: ## Remove known generated artefacts and project caches
	@$(PYTHON) tools/clean.py

fclean: clean ## Remove generated artefacts and the dedicated local environment
	@$(PYTHON) tools/clean.py --venv

re: fclean setup ## Perform a clean local rebuild

version: ## Display the installed source version
	@$(PYTHON) -m campusdev --version

ci: lint test build ## Run local CI verification steps
