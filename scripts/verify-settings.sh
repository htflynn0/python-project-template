#!/usr/bin/env bash
# Check a repo's GitHub settings against the new-repo playbook, using read-only `gh api` calls.
# Usage: scripts/verify-settings.sh [OWNER/REPO]   (defaults to this repo)
#
# Expected rulesets come from .github/rulesets/*.json, the files imported into the repo.
# Settings a Write-access account can't read are listed at the end, to confirm on screen.
# Needs the network and a `gh` sign-in, so it isn't part of scripts/check.sh or CI.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

repo=${1:-$(gh repo view --json nameWithOwner --jq .nameWithOwner)}
failures=0

pass() { printf 'PASS  %s\n' "$1"; }
fail() { printf 'FAIL  %s\n' "$1"; failures=$((failures + 1)); }
expect() { # expect DESCRIPTION ACTUAL EXPECTED
  if [ "$2" = "$3" ]; then pass "$1"; else fail "$1 (got '$2', want '$3')"; fi
}

printf 'Checking %s\n\n' "$repo"

# Merging: squash only, PR title and description, delete head branches.
merge=$(gh api "repos/$repo" --jq '[.allow_squash_merge, .allow_merge_commit, .allow_rebase_merge,
  .squash_merge_commit_title, .squash_merge_commit_message, .delete_branch_on_merge] | map(tostring) | join(" ")')
expect "merging: squash only, PR title and description, delete head branches" \
  "$merge" "true false false PR_TITLE PR_BODY true"

# Rulesets: each file's ruleset exists, is active and applies to main.
active_on_main=$(gh api "repos/$repo/rules/branches/main" --jq '[.[].ruleset_id] | unique | map(tostring) | join(" ")')
shopt -s nullglob
ruleset_files=(.github/rulesets/*.json)
if [ ${#ruleset_files[@]} -eq 0 ]; then
  fail "rulesets: no .github/rulesets/*.json in $(pwd) to compare against (run this from a repo that has them, such as a clone of python-project-template)"
fi
for file in "${ruleset_files[@]}"; do
  name=$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["name"])' "$file")
  id=$(gh api "repos/$repo/rulesets" --jq ".[] | select(.name == \"$name\") | .id")
  if [ -z "$id" ]; then
    fail "ruleset '$name' exists (import $file)"
    continue
  fi
  enforcement=$(gh api "repos/$repo/rulesets/$id" --jq .enforcement)
  expect "ruleset '$name' is active" "$enforcement" "active"
  case " $active_on_main " in
    *" $id "*) pass "ruleset '$name' applies to main" ;;
    *) fail "ruleset '$name' applies to main (does it have a target branch?)" ;;
  esac
  # The live rules must match the file's rules exactly.
  live_rules=$(gh api "repos/$repo/rulesets/$id" --jq '.rules')
  if python3 -c 'import json, sys; a = json.load(open(sys.argv[1]))["rules"]; b = json.loads(sys.argv[2]); sys.exit(a != b)' \
    "$file" "$live_rules"; then
    pass "ruleset '$name' rules match $file"
  else
    fail "ruleset '$name' rules match $file (re-import the file)"
  fi
done

# Private vulnerability reporting (SECURITY.md relies on it).
pvr=$(gh api "repos/$repo/private-vulnerability-reporting" --jq .enabled)
expect "private vulnerability reporting is on" "$pvr" "true"

cat <<'EOF'

CONFIRM ON SCREEN (a Write-access account can't read these):
  - Rulesets: "Require approval" bypass list is Repository admin, for pull requests only
  - Advanced Security: Dependabot alerts, malware alerts and security updates on; secret scanning and push protection on
  - Actions > General: actions must be pinned to a full-length commit SHA; workflow permissions read-only,
    and Actions can't create or approve pull requests
EOF

if [ "$failures" -gt 0 ]; then
  printf '\n%d check(s) failed.\n' "$failures"
  exit 1
fi
printf '\nAll readable settings match.\n'
