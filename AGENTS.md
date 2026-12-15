# AGENTS.md

<!-- BEGIN SHARED CORE: copied unchanged from htflynn0/engineering-handbook. Propose changes there, not here. -->

## Shared rules for AI agents (core v2)

These rules apply to every repo owned by htflynn0. You work on GitHub as `htflynn0-bot` (Write access only).
htflynn0 reviews and approves every change and is the only one who merges.
Repo-specific instructions are in [This repo](#this-repo) at the end of this file; if they conflict with the core, ask.

### The handbook

The [engineering handbook](https://htflynn0.github.io/engineering-handbook/) is the source of truth.
Read the Markdown source directly when you need detail:

- [Standards](https://github.com/htflynn0/engineering-handbook/tree/main/docs/standards) - Python, Git & PRs, CI/CD, security, docs, testing
- [AI-use policy](https://github.com/htflynn0/engineering-handbook/blob/main/docs/principles/ai-use-policy.md)
- [ADR template](https://github.com/htflynn0/engineering-handbook/blob/main/docs/architecture/adr/template.md)

If you can't reach the handbook, follow the rules in this file and say so in the pull request.
Where a standard is still marked TODO, follow the repo's existing conventions; if there are none, propose a choice and
list it under **Decisions needing review** in the pull request. Don't decide silently.
If a standard doesn't fit this repo, ask; an agreed exception is recorded under **Exceptions** in [This repo](#this-repo).

### Git

- **Never commit or push to `main`.** Create a branch named `<type>/<short-description>` (e.g. `feat/add-search`) before your first commit.
- **Commits and pull request titles follow [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/):** `feat`, `fix`, `docs`, `chore`, `ci`, `refactor`, `test`, `build`, with a lowercase description.
  Pull requests are squash-merged, so the **title** becomes the commit on `main` - make it a clear summary of the whole change.
- **Never** force-push (any branch), run `git reset --hard` or `git clean -f`, discard uncommitted work, delete branches, or rewrite history.
  To update a branch, merge `main` into it - don't rebase pushed commits.
- **Never** merge or approve a pull request, create tags or releases, or write to the GitHub API. Reading is fine.

### Pull requests

- One logical change per pull request. If the work grows beyond that, stop and propose a split.
- Run the repo's checks locally first (see [This repo](#this-repo)). Don't open a pull request with failing checks unless you explain why.
- The description uses these sections; leave out any that would be empty:
  - **What** - the change, briefly.
  - **Why** - the problem it solves.
  - **How tested** - the commands you ran and their results.
  - **Decisions needing review** - choices you made that htflynn0 should confirm.
  - **Out of scope / follow-ups**
- If you changed `.claude/`, `.github/workflows/`, `AGENTS.md` or `CLAUDE.md`, say so at the top of the description.

### When to stop and ask

Stop and ask htflynn0 (in the conversation, or as a pull request comment when running unattended) before you:

- make a **significant decision**: add a dependency, add a service or tool, change a data model or public interface, or do anything hard to reverse - these may need an ADR;
- change scope, or delete or rewrite a large amount of code;
- edit `.claude/`, `.github/workflows/`, `AGENTS.md` or `CLAUDE.md` when the task didn't ask for it;
- do anything listed under **Never** above.

If a guardrail blocks a command, **stop**: don't retry variants or look for a way round it. Report the command and why you needed it.
For everything else, proceed and record your assumptions in the pull request.

### Guardrails

- **GitHub enforces the hard limits:** your account can't merge, approve its own pull requests or change settings, and rulesets on `main` require a pull request, passing checks and htflynn0's approval.
- **Locally**, a Claude Code hook (`.claude/hooks/`) blocks destructive Git and `gh` commands on a best-effort basis.

### Security

- Never commit secrets, tokens or personal data, and never echo them in output.
- If you find a secret or personal data in files, output or history, stop and tell htflynn0 - see the
  [vulnerability-alert playbook](https://github.com/htflynn0/engineering-handbook/blob/main/docs/playbooks/vulnerability-alert.md).
- Pin GitHub Actions to full commit SHAs ([CI/CD standard](https://github.com/htflynn0/engineering-handbook/blob/main/docs/standards/ci-cd.md)).

### Transparency

When you create or substantially rewrite a README, include a short "How this was built" note saying AI agents were used,
under these rules.

<!-- END SHARED CORE -->

## This repo

`htflynn0/python-project-template`: the starting point for new Python repos. It sets up the toolchain and checks from
the [Python](https://github.com/htflynn0/engineering-handbook/blob/main/docs/standards/python.md) and
[Testing](https://github.com/htflynn0/engineering-handbook/blob/main/docs/standards/testing.md) standards, so a new repo
starts compliant. When you change something here, ask whether it belongs in the handbook first - the template follows
the handbook, not the other way round.

### Checks

Run before opening a pull request:

```bash
scripts/check.sh
```

It checks formatting and lint (Ruff), types (mypy, strict), runs the tests with coverage (pytest), audits the workflows
(zizmor), lints Markdown and, if `lychee` is installed, checks links. The PR title check and the tests on Python 3.15
run only in CI.
To run it before every push automatically, turn on the repo's hook once per clone: `git config core.hooksPath .githooks`.
Markdown style: underscores for emphasis (`_text_`), `-` for lists, a language on every code block.

### Conventions

- Files copied from the handbook (the shared core above, `.claude/`, `tests/test_git_guard.py`, the pull request
  template) stay identical to the handbook's. Change them there first, then copy them here, keeping the hook
  executable. The hook is linted as Python 3.9 (`per-file-target-version` in `pyproject.toml`), because it runs on
  whatever Python the machine has.
- `.github/rulesets/*.json` are rulesets exported from this repo's live settings, unchanged, for new repos to import.
  If a ruleset changes, htflynn0 re-exports it; `scripts/verify-settings.sh` fails when the files and the live rules
  differ.
- The example package `src/python_project_template/` is a placeholder: a new repo renames it and replaces its code.

### Exceptions

None.
