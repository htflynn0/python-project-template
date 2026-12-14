#!/usr/bin/env sh
# Launches git_guard.py with whichever Python 3.9+ is available.
# Fails closed: if no usable Python is found, the tool call is blocked.
dir=$(dirname "$0")
for py in python3 python; do
  if command -v "$py" >/dev/null 2>&1 &&
     "$py" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' >/dev/null 2>&1; then
    exec "$py" "$dir/git_guard.py"
  fi
done
echo "Blocked by git guardrail: no Python 3.9+ found to run the check, so the call was blocked to be safe." >&2
exit 2
