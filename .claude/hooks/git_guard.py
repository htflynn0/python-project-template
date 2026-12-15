#!/usr/bin/env python3
"""Claude Code PreToolUse hook: block destructive Git and GitHub CLI commands.

This is a best-effort tripwire that catches agent mistakes. It is not a
security boundary: GitHub's ruleset on `main` is the real enforcement.

Input: the tool call as JSON on stdin. Exit 2 blocks the call (stderr is shown
to the agent); exit 0 allows it. It fails closed: if it can't read the input,
or can't safely parse a command that mentions git or gh, it blocks.

Tests: tests/test_git_guard.py. Rules for agents: AGENTS.md.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys

PROTECTED_BRANCHES = {"main", "master"}
GUARDED_TOOLS = {"Bash", "PowerShell"}
MAX_DEPTH = 5

# Commands whose arguments are plain text, e.g. `echo git push -f`.
TEXT_COMMANDS = {"echo", "printf", "write-output", "write-host"}
# Flags after which the next argument is itself a command line.
COMMAND_STRING_FLAGS = {"-c", "-command", "/c", "-encodedcommand"}

GIT_GLOBAL_OPTS_WITH_VALUE = {
    "-C",
    "-c",
    "--git-dir",
    "--work-tree",
    "--namespace",
    "--config-env",
}
KNOWN_GIT_COMMANDS = set(
    """
    add am apply archive bisect blame branch bundle cat-file checkout cherry
    cherry-pick clean clone commit config count-objects describe diff difftool fetch
    filter-branch filter-repo format-patch fsck gc grep help init log ls-files
    ls-remote ls-tree maintenance merge merge-base mergetool mv notes prune pull
    push range-diff rebase reflog remote repack replace reset restore rev-list
    rev-parse revert rm shortlog show show-branch show-ref sparse-checkout stash
    status submodule switch symbolic-ref tag update-index update-ref var
    verify-commit version whatchanged worktree
    """.split()  # noqa: SIM905 - a word list is easier to scan than quoted strings
)

GH_GLOBAL_OPTS_WITH_VALUE = {"-R", "--repo", "--hostname"}
WRITE_HTTP_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


class BlockedError(Exception):
    """Raised with the reason a command is blocked."""


# ------------------------------------------------------------ helpers


def command_name(token: str) -> str:
    r"""`/usr/bin/git`, `C:\...\git.exe`, `\git` -> `git`."""
    name = token.replace("\\", "/").rsplit("/", 1)[-1].lower()
    return name.removesuffix(".exe")


def short_flags(args: list[str]) -> str:
    """All letters from short flags, e.g. ['-xdf', '-n'] -> 'xdfn'."""
    return "".join(a[1:] for a in args if re.fullmatch(r"-[A-Za-z]+", a))


def run_git(cwd: str | None, *args: str) -> str | None:
    """Run a read-only git command; return its output, or None if it fails."""
    if cwd and not os.path.isdir(cwd):
        return None
    try:
        out = subprocess.run(  # noqa: S603 - an argument list, no shell
            ["git", *args],  # noqa: S607 - the same git the agent runs, from PATH
            cwd=cwd or None,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip() if out.returncode == 0 else None


def current_branch(cwd: str | None) -> str | None:
    """Return the checked-out branch, or None if it can't be read."""
    return run_git(cwd, "rev-parse", "--abbrev-ref", "HEAD")


def require_feature_branch(cwd: str | None, action: str) -> None:
    """Block ``action`` unless a feature branch is checked out (fails closed)."""
    branch = current_branch(cwd)
    if branch is None:
        raise BlockedError(f"can't tell which branch you're on, so {action} is blocked")
    if branch in PROTECTED_BRANCHES:
        raise BlockedError(
            f"{action} on '{branch}' is not allowed - use a feature branch"
        )


# ------------------------------------------------------------ parsing


def check_command(command: str, cwd: str | None, depth: int = 0) -> None:
    """Split a shell line into simple commands and check each one."""
    if depth > MAX_DEPTH:
        raise BlockedError("command is nested too deeply to check")
    # Backticks are command substitution in sh; newlines separate commands.
    text = command.replace("`", " ; ").replace("\r", " ").replace("\n", " ; ")
    lexer = shlex.shlex(text, posix=True, punctuation_chars="();&|")
    lexer.whitespace_split = True
    tokens = list(lexer)  # ValueError on unbalanced quotes -> fail closed in main()

    segment: list[str] = []
    for tok in tokens + [";"]:
        if tok and all(c in "();&|" for c in tok):
            if segment:
                check_segment(segment, cwd, depth)
            segment = []
        else:
            segment.append(tok)


def check_segment(tokens: list[str], cwd: str | None, depth: int) -> None:
    """Check one simple command, including command lines nested inside it."""
    # Nested command lines: bash -c "...", pwsh -Command "...", eval "..." and $(...).
    for i, tok in enumerate(tokens):
        prev = tokens[i - 1].lower() if i else ""
        if (
            "$(" in tok
            or prev in COMMAND_STRING_FLAGS
            or (i and command_name(tokens[0]) == "eval")
        ):
            check_command(tok, cwd, depth + 1)

    if command_name(tokens[0]) in TEXT_COMMANDS:
        return
    # Find git/gh anywhere, so wrappers (sudo, env, xargs, nohup ...) can't hide it.
    for i, tok in enumerate(tokens):
        name = command_name(tok)
        if name == "git":
            check_git(tokens[i + 1 :], cwd, depth)
            return
        if name == "gh":
            check_gh(tokens[i + 1 :])
            return


# ------------------------------------------------------------ git


def check_git(args: list[str], cwd: str | None, depth: int) -> None:
    """Check a git command line (the arguments after ``git``), following aliases."""
    i = 0
    while i < len(args) and args[i].startswith("-"):
        opt = args[i]
        value = args[i + 1] if i + 1 < len(args) else ""
        if opt == "-C":
            cwd = os.path.join(cwd or ".", value)
        if opt == "-c" and value.lower().startswith("alias."):
            raise BlockedError(
                "defining git aliases on the command line is not allowed"
            )
        i += 2 if opt in GIT_GLOBAL_OPTS_WITH_VALUE else 1
    if i >= len(args):
        return
    sub, rest = args[i], args[i + 1 :]

    if sub not in KNOWN_GIT_COMMANDS:
        alias = run_git(cwd, "config", "--get", f"alias.{sub}")
        if alias is None:
            return  # not a command git knows; it will just fail
        if alias.startswith("!"):
            raise BlockedError(
                f"git alias '{sub}' runs a shell command and can't be checked"
            )
        if depth > MAX_DEPTH:
            raise BlockedError("git aliases are nested too deeply to check")
        check_git(shlex.split(alias) + rest, cwd, depth + 1)
        return

    checker = GIT_CHECKS.get(sub)
    if checker:
        checker(rest, cwd)


def git_push(args: list[str], cwd: str | None) -> None:
    """Block force-pushes, remote deletions, tag pushes and pushes to main."""
    opts_with_value = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}
    flags: list[str] = []
    positional: list[str] = []
    has_repo_opt = False
    skip = False
    for a in args:
        if skip:
            skip = False
        elif a in opts_with_value:
            skip = True
            has_repo_opt |= a == "--repo"
        elif a.startswith("--repo="):
            has_repo_opt = True
        elif a.startswith("-"):
            flags.append(a)
        else:
            positional.append(a)

    if any(
        f in ("--force", "--force-if-includes") or f.startswith("--force-with-lease")
        for f in flags
    ) or ("f" in short_flags(flags)):
        raise BlockedError("force-push is not allowed")
    if any(
        f in ("--delete", "--prune", "--mirror") for f in flags
    ) or "d" in short_flags(flags):
        raise BlockedError("deleting remote branches is not allowed")
    if "--all" in flags:
        raise BlockedError("`git push --all` is not allowed - push one feature branch")
    if any(f in ("--tags", "--follow-tags") for f in flags):
        raise BlockedError(
            "pushing tags is not allowed - releases are cut by the owner"
        )

    refspecs = positional if has_repo_opt else positional[1:]
    if not refspecs:
        require_feature_branch(cwd, "pushing")
        return
    for ref in refspecs:
        if ref.startswith("+"):
            raise BlockedError("force-push (+refspec) is not allowed")
        src, _, dst = ref.partition(":")
        if not src and dst:
            raise BlockedError("deleting remote branches is not allowed")
        target = (dst or src).removeprefix("refs/heads/")
        if target.startswith("refs/tags/") or src.startswith("refs/tags/"):
            raise BlockedError(
                "pushing tags is not allowed - releases are cut by the owner"
            )
        if target in ("HEAD", "@"):
            require_feature_branch(cwd, "pushing HEAD")
        elif target in PROTECTED_BRANCHES:
            raise BlockedError(
                f"pushing directly to '{target}' is not allowed - open a pull request"
            )


def git_reset(args: list[str], cwd: str | None) -> None:
    """Block ``git reset --hard``."""
    if "--hard" in args:
        raise BlockedError("`git reset --hard` is not allowed - it discards work")


def git_clean(args: list[str], cwd: str | None) -> None:
    """Block ``git clean -f``."""
    if "--force" in args or "f" in short_flags(args):
        raise BlockedError("`git clean -f` is not allowed - it deletes untracked files")


def git_branch(args: list[str], cwd: str | None) -> None:
    """Block deleting, force-moving or force-renaming branches."""
    if any(a in ("--delete", "--force") for a in args) or set(short_flags(args)) & set(
        "dDfMC"
    ):
        raise BlockedError(
            "deleting, force-moving or force-renaming branches is not allowed"
        )


def git_checkout(args: list[str], cwd: str | None) -> None:
    """Block checkouts that discard uncommitted changes."""
    if any(a in ("-f", "--force", "-B", "--", ".") for a in args):
        raise BlockedError(
            "this `git checkout` discards uncommitted changes - not allowed"
        )


def git_switch(args: list[str], cwd: str | None) -> None:
    """Block switches that discard changes or reset a branch."""
    if any(
        a in ("-f", "--force", "--discard-changes", "-C", "--force-create")
        for a in args
    ):
        raise BlockedError(
            "this `git switch` discards changes or resets a branch - not allowed"
        )


def git_restore(args: list[str], cwd: str | None) -> None:
    """Allow only ``git restore --staged``; anything else discards changes."""
    staged = any(a in ("--staged", "-S") for a in args)
    worktree = any(a in ("--worktree", "-W") for a in args)
    if not staged or worktree:
        raise BlockedError(
            "`git restore` discards uncommitted changes - "
            "only `git restore --staged` is allowed"
        )


def git_stash(args: list[str], cwd: str | None) -> None:
    """Block ``git stash drop`` and ``git stash clear``."""
    if args and args[0] in ("drop", "clear"):
        raise BlockedError(f"`git stash {args[0]}` discards work - not allowed")


def git_update_ref(args: list[str], cwd: str | None) -> None:
    """Block deleting refs with ``git update-ref``."""
    if "-d" in args or "--stdin" in args:
        raise BlockedError("deleting refs with `git update-ref` is not allowed")


def git_reflog(args: list[str], cwd: str | None) -> None:
    """Block expiring or deleting reflog entries."""
    if args and args[0] in ("expire", "delete"):
        raise BlockedError(
            "expiring the reflog is not allowed - it destroys recovery points"
        )


def git_gc(args: list[str], cwd: str | None) -> None:
    """Block ``git gc --prune``."""
    if any(a.startswith("--prune") for a in args):
        raise BlockedError(
            "`git gc --prune` is not allowed - it destroys recovery points"
        )


def git_rewrite_history(args: list[str], cwd: str | None) -> None:
    """Block history rewrites (filter-branch, filter-repo)."""
    raise BlockedError("rewriting history (filter-branch / filter-repo) is not allowed")


def git_commit_like(args: list[str], cwd: str | None) -> None:
    """Block commands that create commits on a protected branch."""
    require_feature_branch(cwd, "committing")


def git_config(args: list[str], cwd: str | None) -> None:
    """Block defining git aliases, which could hide a blocked command."""
    reading = any(
        a in ("--get", "--get-all", "--get-regexp", "-l", "--list") for a in args
    )
    if not reading and any(a.lower().startswith("alias.") for a in args):
        raise BlockedError("defining git aliases is not allowed")


GIT_CHECKS = {
    "push": git_push,
    "reset": git_reset,
    "clean": git_clean,
    "branch": git_branch,
    "checkout": git_checkout,
    "switch": git_switch,
    "restore": git_restore,
    "stash": git_stash,
    "update-ref": git_update_ref,
    "reflog": git_reflog,
    "gc": git_gc,
    "filter-branch": git_rewrite_history,
    "filter-repo": git_rewrite_history,
    "commit": git_commit_like,
    "cherry-pick": git_commit_like,
    "revert": git_commit_like,
    "am": git_commit_like,
    "config": git_config,
}


# ------------------------------------------------------------ gh


def check_gh(args: list[str]) -> None:
    """Check a GitHub CLI command line (the arguments after ``gh``)."""
    i = 0
    while i < len(args) and args[i].startswith("-"):
        i += 2 if args[i] in GH_GLOBAL_OPTS_WITH_VALUE else 1
    if i >= len(args):
        return
    sub, rest = args[i], args[i + 1 :]
    action = ""
    j = 0
    while j < len(
        rest
    ):  # first positional after the subcommand, skipping `-R owner/repo`
        if rest[j] in GH_GLOBAL_OPTS_WITH_VALUE:
            j += 2
        elif rest[j].startswith("-"):
            j += 1
        else:
            action = rest[j]
            break

    if sub == "pr" and action == "merge":
        raise BlockedError("merging pull requests is owner-only")
    if (
        sub == "pr"
        and action == "review"
        and any(a in ("--approve", "-a") for a in rest)
    ):
        raise BlockedError("approving pull requests is owner-only")
    if sub == "api":
        gh_api(rest)
    if sub == "repo" and action in ("delete", "edit", "rename", "archive", "unarchive"):
        raise BlockedError(f"`gh repo {action}` changes repo settings - owner-only")
    if sub in ("secret", "variable") and action in ("set", "delete", "remove"):
        raise BlockedError(f"changing {sub}s is owner-only")
    if sub == "auth" and action in ("token", "login", "logout", "refresh", "switch"):
        raise BlockedError("GitHub authentication is owner-only")
    if sub == "release" and action in (
        "create",
        "delete",
        "edit",
        "upload",
        "delete-asset",
    ):
        raise BlockedError("releases are cut by the owner")
    if sub == "ruleset" and action not in ("", "list", "view", "check"):
        raise BlockedError("changing rulesets is owner-only")


def gh_api(args: list[str]) -> None:
    """Block ``gh api`` write calls and GraphQL mutations."""
    method = None
    sends_fields = False
    for i, a in enumerate(args):
        if a in ("-X", "--method") and i + 1 < len(args):
            method = args[i + 1]
        elif a.startswith("--method="):
            method = a.split("=", 1)[1]
        elif a.startswith("-X") and len(a) > 2:
            method = a[2:]
        elif a in ("-f", "-F", "--field", "--raw-field", "--input") or a.startswith(
            ("--field=", "--raw-field=", "--input=")
        ):
            sends_fields = True
    if "graphql" in args:
        if any("mutation" in a.lower() for a in args):
            raise BlockedError("GraphQL mutations are owner-only")
        return
    # gh api sends POST by default when fields are given.
    method = (method or ("POST" if sends_fields else "GET")).upper()
    if method in WRITE_HTTP_METHODS:
        raise BlockedError(f"write calls to the GitHub API ({method}) are owner-only")


# ------------------------------------------------------------ entry point


def block(reason: str) -> int:
    """Print why a call is blocked; return the exit code that blocks it."""
    print(
        f"Blocked by git guardrail: {reason}. "
        "See AGENTS.md. Don't retry variants - tell htflynn0 what you need and why.",
        file=sys.stderr,
    )
    return 2


def main() -> int:
    """Read the tool call from stdin; return 2 to block it or 0 to allow it."""
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return block("couldn't read the tool call, so it was blocked to be safe")
    if payload.get("tool_name") not in GUARDED_TOOLS:
        return 0
    command = str((payload.get("tool_input") or {}).get("command") or "")
    try:
        check_command(command, payload.get("cwd"))
    except BlockedError as exc:
        return block(str(exc))
    except Exception as exc:  # noqa: BLE001 - fail closed on anything unexpected
        if re.search(r"\b(git|gh)\b", command):
            return block(f"couldn't parse the command safely ({type(exc).__name__})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
