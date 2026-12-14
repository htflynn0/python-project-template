# Python project template

A starting point for new Python repos, set up to follow my
[engineering handbook](https://htflynn0.github.io/engineering-handbook/) from the first commit.

**Status: in progress.** The repo basics, agent rules, Python toolchain and local checks are in place; CI and
Dependabot are being added next.

## What you get

- **Rules for AI agents:** [`AGENTS.md`](AGENTS.md) (the handbook's shared core plus a "This repo" section),
  [`CLAUDE.md`](CLAUDE.md) importing it, and a Claude Code guardrail hook in [`.claude/`](.claude/).
- **Repo basics:** an [MIT licence](LICENSE), a [security policy](SECURITY.md) and a
  [pull request template](.github/pull_request_template.md).
- **Python toolchain:** [uv](https://docs.astral.sh/uv/) with a committed `uv.lock`, Python 3.14+, Ruff (format and
  lint), mypy (strict), and pytest with coverage - set up in [`pyproject.toml`](pyproject.toml) for a `src/` layout,
  with an example package in [`src/python_project_template/`](src/python_project_template/).
- **Local checks:** [`scripts/check.sh`](scripts/check.sh) runs every check, and an optional
  [pre-push hook](.githooks/pre-push) runs it before each push.
- **Coming next:** CI and Dependabot.

## Start a new repo from it

1. Click **Use this template** → **Create a new repository**.
2. Follow the handbook's
   [new-repo playbook](https://htflynn0.github.io/engineering-handbook/playbooks/new-repo/) for the settings a template
   can't copy (merging, rulesets, security, collaborators).
3. Rename the example package (`src/python_project_template/`, plus `name` in `pyproject.toml` and `source` under
   `[tool.coverage.run]`), and replace its code and tests with your own.
4. Replace this README and the "This repo" section of `AGENTS.md` with your project's own.

## Work on it

You need [uv](https://docs.astral.sh/uv/getting-started/installation/); it installs the right Python itself.

```bash
uv sync                                 # create .venv from uv.lock
scripts/check.sh                        # every check, the same as CI
git config core.hooksPath .githooks     # optional: run the checks before each push
```

## How this was built

This repo is built with [Claude Code](https://docs.anthropic.com/en/docs/claude-code/overview), an AI coding agent,
under the rules in [`AGENTS.md`](AGENTS.md). The agent writes the changes and explains them; I review every one, and
I'm the only one who merges. Agents work as a separate account with Write access only, and rulesets on `main` require a
pull request, passing checks and my approval. The local hook in [`.claude/hooks/`](.claude/hooks/) blocks destructive
Git commands as a tripwire for mistakes, not a security boundary. The
[AI-use policy](https://htflynn0.github.io/engineering-handbook/principles/ai-use-policy/) explains each layer.

## Licence

[MIT](LICENSE)
