---
name: lint
description: Run every CI gate locally — ruff lint and format, pyright, mdformat, prettier, version consistency, tests, the form elements' checks and bundle, docs build — and fix whatever fails. Use before committing, before opening a pull request, when asked to lint, format, type check, verify, or make CI pass, and when diagnosing a red CI run.
---

# Lint, format, and type check

`tools/check.py` defines every gate once.
`.github/workflows/ci.yml` invokes it rather than repeating the commands, so a gate can't pass locally and fail in CI because the two drifted apart.
Don't run the underlying tools individually; run the gate.

## Step 1: run the gates

```bash
uv run check          # every gate that runs locally
uv run check --fast   # ruff, pyright and the tests
uv run check --list   # gate names and what each covers
```

It prints one line per gate, and output only for failures.

Some gates don't run by default, and are listed with the reason:

- `guide` is slow and needs a browser. CI always runs it.
    Run `uv run check guide` after touching the form, a page with ```` ```guide ```` blocks, or `tools/guides/`.
- `hassfest` and `hacs` are only available as GitHub Actions.
    Hassfest can still be run by hand; see [Running hassfest](#running-hassfest).

## Step 2: fix what failed

Apply the mechanical fixes first:

```bash
uv run check --fix
```

Everything that still fails needs a real change:

- **Ruff lint**: restructure the code so that the rule is satisfied naturally.
    `# noqa` is a last resort and carries a reason in parentheses; see the `python` skill.
- **Pyright**: it is strict. Fix the types rather than ignoring the error.
- **Tests**: every test has 5 seconds, so a hang shows up as a timeout. A warning fails one too.
- **Bundle**: the check has built it again already, so commit it.
- **Docs build**: a broken link or `#anchor` fails it, with the file and line.
- **Version consistency**: `pyproject.toml` and `manifest.json` must have the same version, and `homeassistant>=X` in `pyproject.toml` must equal `homeassistant` in `hacs.json`.
    Run `uv lock` after changing either.

The main branch is always clean, so any failure belongs to the current branch and must be fixed rather than worked around.

## Running hassfest

Hassfest validates the manifest and translations against Home Assistant's schemas.
Run it after changing either.
Its script is not in the `homeassistant` package, so fetch it from Home Assistant's source at the version the venv has:

```bash
version=$(uv run python -c "import homeassistant.const as c; print(c.__version__)")
git clone --quiet --depth 1 --filter=blob:none --sparse --branch "$version" \
    https://github.com/home-assistant/core /tmp/hacore
git -C /tmp/hacore sparse-checkout set script
cd /tmp/hacore && PATH="$OLDPWD/.venv/bin:$PATH" \
    python -m script.hassfest --integration-path "$OLDPWD/custom_components/hafo"
```

CI runs the latest Home Assistant's hassfest, so a rule added since the pinned version can still fail there.

## Running a single gate

```bash
uv run check pyright
uv run check test -- -k solar      # arguments after -- go to the gate's command
```

## Changing what CI checks

1. Add a `Gate` to `GATES` in `tools/check.py` with its check command, and its autofix command if it has one.
2. Add a job to `.github/workflows/ci.yml` that runs `python3 tools/check.py <name>`, and add that job to the `ci-passed` needs list.

`tests/test_check_gates.py` fails when only one of the two has it.

CI invokes the script as `python3 tools/check.py` rather than `uv run check`, because some jobs set up only Node.
It uses the standard library only, so keep it that way.

On pull requests, reviewdog annotates the diff after a gate failed.
Keep it after the gate: it fixes the files to find out what to say, and the gate would then pass.

Coverage is not a gate; codecov enforces it on changed lines. See the `coverage` skill.
