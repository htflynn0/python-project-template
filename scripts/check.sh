#!/usr/bin/env bash
# Run the same checks as CI before opening a pull request, stopping at the first failure.
# Usage: scripts/check.sh   (from anywhere in the repo)
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

step() { printf '\n== %s ==\n' "$1"; }

step "Format (ruff format)"
uv run --locked ruff format --check

step "Lint (ruff check)"
uv run --locked ruff check

step "Types (mypy, strict)"
uv run --locked mypy

step "Tests (pytest, with coverage)"
uv run --locked pytest

step "Markdown lint (markdownlint-cli2)"
uvx --from nodejs-wheel npx --yes markdownlint-cli2@0.24.2 "**/*.md"

printf '\nAll local checks passed.\n'
