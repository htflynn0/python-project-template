"""Table-driven tests for .claude/hooks/git_guard.py (the Claude Code git guardrail).

Each case pipes a tool call to the hook, the same way Claude Code does, and
checks the exit code: 2 = blocked, 0 = allowed.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / ".claude" / "hooks" / "git_guard.py"
LAUNCHER = ROOT / ".claude" / "hooks" / "git-guard.sh"
BLOCK, ALLOW = 2, 0


def git(cwd: Path, *args: str) -> None:
    subprocess.run(  # noqa: S603 - fixed arguments
        ["git", "-c", "user.name=test", "-c", "user.email=test@example.com", *args],  # noqa: S607 - git from PATH, like the hook
        cwd=cwd,
        check=True,
        capture_output=True,
    )


@pytest.fixture(scope="module")
def repos(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """Two throwaway repos: one on main, one on a feature branch."""
    out = {}
    for branch in ("main", "feat/x"):
        repo = tmp_path_factory.mktemp("repo")
        git(repo, "init", "-q", "-b", "main")
        git(repo, "commit", "-q", "--allow-empty", "-m", "init")
        if branch != "main":
            git(repo, "switch", "-q", "-c", branch)
        git(repo, "config", "alias.pf", "push -f")
        git(repo, "config", "alias.sh-alias", "!git push -f")
        git(repo, "config", "alias.st", "status")
        out[branch] = repo
    return out


def run_hook(command: str, cwd: Path, tool: str = "Bash", script: Path = HOOK) -> int:
    payload = json.dumps(
        {"tool_name": tool, "tool_input": {"command": command}, "cwd": str(cwd)}
    )
    argv = (
        ["sh", str(script)] if script.suffix == ".sh" else [sys.executable, str(script)]
    )
    # The exit code is the result under test, so check=False.
    return subprocess.run(  # noqa: S603 - runs the hook under test
        argv, input=payload, text=True, capture_output=True, check=False
    ).returncode


BLOCKED_ON_FEATURE_BRANCH = [
    # force-push, every spelling
    "git push --force",
    "git push origin feat/x -f",
    "git push -uf origin feat/x",
    "git push origin main --force-with-lease",
    "git push --force-with-lease=feat/x origin feat/x",
    "git push origin +feat/x",
    # pushing to main
    "git push origin main",
    "git push origin HEAD:main",
    "git push origin HEAD:refs/heads/main",
    "git push --repo=origin main",
    "git push --repo origin feat/x:main",
    "git push --all",
    # deleting branches
    "git push origin --delete feat/x",
    "git push origin :feat/x",
    "git push --prune origin",
    "git branch -D old",
    "git branch --delete old",
    "git branch -f main HEAD~5",
    "git update-ref -d refs/heads/old",
    # discarding work
    "git reset --hard HEAD~1",
    "git -C . reset --hard",
    "git clean -fd",
    "git clean -xdf",
    "git checkout -- .",
    "git checkout .",
    "git checkout -f main",
    "git restore README.md",
    "git restore --staged --worktree README.md",
    "git switch --discard-changes main",
    "git stash drop",
    "git stash clear",
    "git reflog expire --expire=now --all",
    "git gc --prune=now",
    "git filter-branch --tree-filter 'rm x' HEAD",
    # tags and aliases
    "git push --tags",
    "git push origin refs/tags/v1.0.0",
    "git pf origin feat/x",
    "git sh-alias",
    "git -c alias.p='push -f' p origin feat/x",
    "git config alias.p 'push -f'",
    # wrappers and nesting that the first version missed
    'bash -c "git push -f origin feat/x"',
    "sh -c 'git reset --hard'",
    'powershell -Command "git push --force"',
    "eval 'git push -f origin feat/x'",
    "echo hi & git push -f origin feat/x",
    "git status && git push -f origin feat/x",
    "(git push -f origin feat/x)",
    "echo $(git push -f origin feat/x)",
    'echo "$(git push -f origin feat/x)"',
    "echo `git push -f origin feat/x`",
    "if true; then git push -f origin feat/x; fi",
    "sudo git push -f origin feat/x",
    "env GIT_TRACE=1 git push -f origin feat/x",
    "nohup git push -f origin feat/x",
    "xargs git branch -D",
    "/usr/bin/git push -f origin feat/x",
    "git status\ngit push -f origin feat/x",
    # GitHub CLI: merging, approving, writing via the API, auth, releases
    "gh pr merge 1",
    "gh pr merge 1 --squash --auto",
    "gh -R htflynn0/x pr merge 1",
    "gh pr -R htflynn0/x merge 1",
    "gh pr review 1 --approve",
    "gh api -X PUT repos/o/r/pulls/1/merge",
    "gh api --method DELETE repos/o/r/rulesets/1",
    "gh api -XPATCH repos/o/r",
    "gh api repos/o/r/git/refs -f ref=refs/heads/x -f sha=abc",
    (
        "gh api graphql -f query='mutation { mergePullRequest(input: {}) "
        "{ clientMutationId } }'"
    ),
    "gh repo edit --visibility public",
    "gh repo delete o/r --yes",
    "gh secret set TOKEN",
    "gh auth token",
    "gh release create v1.0.0",
    # unparseable but mentions git -> fail closed
    'git commit -m "unterminated',
]

ALLOWED_ON_FEATURE_BRANCH = [
    "git status",
    "git log --oneline -5",
    "git diff main...HEAD",
    "git add -A",
    'git commit -m "docs: mention that git push --force is blocked"',
    'git commit -m "feat: x" -m "body text"',
    "git push",
    "git push -u origin feat/x",
    "git push -u origin HEAD",
    "git push origin feat/x:feat/x",
    "git fetch --prune",
    "git pull",
    "git switch -c feat/y",
    "git checkout -b feat/y",
    "git checkout feat/x",
    "git restore --staged README.md",
    "git reset --soft HEAD~1",
    "git reset HEAD README.md",
    "git clean -n",
    "git branch -a",
    "git branch -m better-name",
    "git stash",
    "git stash pop",
    "git merge main",
    "git rebase main",
    "git tag v1.0.0-local",
    "git st",
    "git config --get alias.pf",
    "git -C . status",
    "echo git push -f",
    'grep -rn "git push --force" docs',
    "gh pr create --fill",
    "gh pr view 1",
    "gh pr checks 1",
    "gh pr comment 1 --body hi",
    "gh api repos/o/r",
    "gh api repos/o/r/pulls --jq '.[].title'",
    "gh api -X GET repos/o/r/rulesets",
    "gh api graphql -f query='query { viewer { login } }'",
    "gh repo view",
    "gh auth status",
    "gh run list",
    "ls -la",
    "uv run --locked mkdocs build --strict",
]

BLOCKED_ON_MAIN = [
    "git push",
    "git push origin",
    "git push origin HEAD",
    "git push -u origin @",
    'git commit -m "docs: x"',
    "git cherry-pick abc123",
    "git revert HEAD",
    "git -C {repo} push",
]

ALLOWED_ON_MAIN = [
    "git status",
    "git pull",
    "git switch -c feat/new",
    "git fetch",
]


@pytest.mark.parametrize("command", BLOCKED_ON_FEATURE_BRANCH)
def test_blocked_on_feature_branch(repos: dict[str, Path], command: str) -> None:
    assert run_hook(command, repos["feat/x"]) == BLOCK


@pytest.mark.parametrize("command", ALLOWED_ON_FEATURE_BRANCH)
def test_allowed_on_feature_branch(repos: dict[str, Path], command: str) -> None:
    assert run_hook(command, repos["feat/x"]) == ALLOW


@pytest.mark.parametrize("command", BLOCKED_ON_MAIN)
def test_blocked_on_main(repos: dict[str, Path], command: str) -> None:
    assert (
        run_hook(
            command.format(repo=repos["main"]),
            repos["feat/x"] if "{repo}" in command else repos["main"],
        )
        == BLOCK
    )


@pytest.mark.parametrize("command", ALLOWED_ON_MAIN)
def test_allowed_on_main(repos: dict[str, Path], command: str) -> None:
    assert run_hook(command, repos["main"]) == ALLOW


def test_powershell_tool_is_guarded(repos: dict[str, Path]) -> None:
    assert run_hook("git push --force", repos["feat/x"], tool="PowerShell") == BLOCK


def test_other_tools_are_ignored(repos: dict[str, Path]) -> None:
    assert run_hook("git push --force", repos["feat/x"], tool="Read") == ALLOW


def test_unknown_branch_fails_closed(tmp_path: Path) -> None:
    # Not a git repo: the hook can't tell which branch a bare push targets.
    assert run_hook("git push", tmp_path) == BLOCK


@pytest.mark.parametrize("raw", ["not json", "", "﻿{"])
def test_unreadable_input_fails_closed(raw: str) -> None:
    result = subprocess.run(  # noqa: S603 - runs the hook under test
        [sys.executable, str(HOOK)],
        input=raw,
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == BLOCK


def test_bom_and_crlf_input_is_read(repos: dict[str, Path]) -> None:
    payload = (
        "﻿"
        + json.dumps(
            {
                "tool_name": "Bash",
                "tool_input": {"command": "git push -f"},
                "cwd": str(repos["feat/x"]),
            }
        )
        + "\r\n"
    )
    result = subprocess.run(  # noqa: S603 - runs the hook under test
        [sys.executable, str(HOOK)],
        input=payload,
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == BLOCK


def test_launcher_runs_the_hook(repos: dict[str, Path]) -> None:
    assert run_hook("git push --force", repos["feat/x"], script=LAUNCHER) == BLOCK
    assert run_hook("git status", repos["feat/x"], script=LAUNCHER) == ALLOW


def test_block_message_explains_itself(repos: dict[str, Path]) -> None:
    payload = json.dumps(
        {
            "tool_name": "Bash",
            "tool_input": {"command": "git push -f"},
            "cwd": str(repos["feat/x"]),
        }
    )
    result = subprocess.run(  # noqa: S603 - runs the hook under test
        [sys.executable, str(HOOK)],
        input=payload,
        text=True,
        capture_output=True,
        check=False,
    )
    assert "force-push is not allowed" in result.stderr
    assert "AGENTS.md" in result.stderr
