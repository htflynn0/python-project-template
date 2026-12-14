#!/usr/bin/env bash
# Run the same checks as CI (.github/workflows/ci.yml) before opening a pull request, stopping at the first failure.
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

step "Workflow audit (zizmor)"
uv run --locked zizmor --offline --persona auditor .github/workflows

step "Markdown lint (markdownlint-cli2, same version as CI)"
uvx --from nodejs-wheel npx --yes markdownlint-cli2@0.24.2 "**/*.md"

step "Link check (lychee, offline - same as CI)"
if command -v lychee >/dev/null 2>&1; then
  repo=$(gh repo view --json nameWithOwner --jq .nameWithOwner 2>/dev/null || true)
  if [ -n "$repo" ]; then
    lychee --offline --no-progress \
      --exclude "^https://github.com/$repo/actions/" \
      --remap "^https://github.com/$repo/(blob|tree)/main/ file://$PWD/" \
      './*.md' './.github/*.md'
  else
    echo "SKIPPED: couldn't work out the GitHub repo name (is gh signed in?); CI runs this check anyway."
  fi
else
  echo "SKIPPED: lychee isn't installed. Install it from https://github.com/lycheeverse/lychee/releases"
  echo "         (CI runs this check anyway; the PR title check also runs only in CI.)"
fi

printf '\nAll local checks passed.\n'
