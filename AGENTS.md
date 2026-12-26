# HAFO agent instructions

This repository contains **HAFO** (Home Assistant Forecaster), a Python 3.13+ Home Assistant custom component.
It creates helper sensors that forecast an output, such as the power a house uses, from its recorder history and from a list of inputs, such as the temperature.

## Project overview

There are several ways of forecasting, called forecasters, and the user picks one for each forecast.
HAEO, the energy optimizer, can read the forecasts.

### Project structure

- **`custom_components/hafo/`** is the integration.
    - **`forecasters/`** has the ways of forecasting. They work on arrays of hourly values, and never import Home Assistant.
    - The modules beside it read history and forecasts from Home Assistant, evaluate equations of entities, schedule the forecasts, and provide the form and the sensors.
    - **`www/`** is built from `frontend/` and committed. Never edit it by hand.
- **`frontend/hafo-selectors/`** is the source of the form's own elements, in Preact and TypeScript.
- **`tests/`** has all of the Python tests.
- **`tools/`** has the developer commands: the checks, the walkthroughs, and the usability benchmark.
- **`docs/`** is the documentation, which has the walkthroughs in it.

The [architecture guide](docs/developer-guide/architecture.md) describes each module and how they interact.

## Development tools

- **Package manager**: uv (use `uv sync` for dependencies, `uv run` to execute tools)
- **Testing**: pytest, with a `guide` marker for the walkthroughs, and vitest for the form's elements
- **Linting/Formatting**: Ruff (Python), ESLint (TypeScript), Prettier (JSON and TypeScript), mdformat (Markdown)
- **Type checking**: Pyright and TypeScript, both strict
- **Documentation**: Zensical builds `docs/` from `mkdocs.yml`

## Agent behavioral rules

These rules apply to all AI agent interactions with this codebase:

### Design principles

**Simple over configurable**: Prefer the simpler option, and one convention that works the same everywhere over options that need case-by-case logic.
A setting has to earn its place in the form, with a default that suits most sensors.

**Composition over complexity**: Build features by composing small, focused components rather than adding conditional logic to existing code.

**Check at the boundary**: The form checks its settings, and the code that reads from Home Assistant checks what it reads.
Everything after that assumes valid data.

**Attributes, not enumeration**: Tell kinds of things apart by an attribute of the thing itself, not by listing the kinds where the distinction is used.
Adding or deleting a forecaster should not mean searching for every place that names it.

- Forecasters are found by being in their package, and describe themselves with class attributes.
- The same applies to documentation: describe the pattern, and leave each kind to its own page.

### Small pull requests

Do one thing in each pull request.
When one change needs another, stack their pull requests rather than combining them.

### Clean changes

When making changes, don't leave behind comments describing what was once there.
Comments should always describe code as it exists without reference to former code.

### Commit messages

Use plain English commit messages without conventional commit prefixes (`feat:`, `fix:`, `refactor:`, etc.).
Write a short summary line in imperative mood, followed by a blank line and bullet points if needed.

### API evolution

When making changes, don't leave behind backwards-compatible interfaces for internal APIs.
There should always be a complete clean changeover.

What users have saved is different: settings of a released version have to be migrated, and their sensors keep their entity IDs.

### Error context

The main branch is always clean with no errors or warnings.
Any errors, warnings, or test failures you encounter are directly related to recent changes in the current branch/PR.
These issues must be fixed as part of the work - they indicate problems introduced by the changes being made.

### Property access

Always assume that accessed properties/fields which should exist do exist directly.
Rely on errors occurring if they do not when they indicate a coding error and not a possibly None value.
This is especially true in tests where you have added entities and then must access them later.
Having None checks there reduces readability and makes the test more fragile to passing unexpectedly.

### Private data

Never commit anybody's recorder history, entity names, or other details of their home.
Tests, documentation, and screenshots use the made-up home of `tools/demo_home.py`, or made-up sensors.

### Code review guidelines

When reviewing code, leave out what Ruff, Pyright, ESLint, and the formatters already catch, such as unused imports, type errors, and style.

Focus review comments on:

- Logic errors and bugs
- Architectural concerns
- Performance issues
- Security vulnerabilities
- Code clarity and maintainability
- Missing tests or documentation

## Universal code standards

- **Python**: 3.13+ with modern features (pattern matching, `str | None` syntax, f-strings, dataclasses)
- **Type hints**: Required on all functions and methods
- **Typing philosophy**: Type at boundaries, use TypedDict/TypeGuard for narrowing, prefer types over runtime checks
- **Language**: American English for all code, comments, and documentation
- **Testing**: pytest with coverage enforced by codecov on changed lines

### Version matching

The version number must be the same in `pyproject.toml` and `custom_components/hafo/manifest.json`.
The `update-version` skill changes both.

## Skills

Detailed standards and workflows live in `.agents/skills/`, one directory per skill, each with a `SKILL.md`.
They follow the [Agent Skills](https://agentskills.io) open standard, so Copilot, Cursor, Claude Code, Codex, and other compatible agents all read the same files.

Skills load on demand: an agent sees only each skill's name and description until a task matches, then reads the full instructions.
That means **the description decides whether the rule is followed at all**.
Write descriptions that name the subject and say when to use it.

Read the skill covering an area before changing code in it.
`python` applies to nearly all work in this repository.

## Verification

Run `uv run check` before considering work complete.
It runs every CI job that can run locally: ruff, pyright, mdformat, prettier, version consistency, tests, the form elements' checks and bundle, and the documentation build.
`--fast` runs ruff, pyright, and the tests.

- `uv run check guide` runs the walkthroughs in a browser, and is not part of it as it is slow. Run it after changing the form or a walkthrough.
- `hassfest` is not part of it either, but the `lint` skill shows how to run it. Do so after changing translations or the manifest.
- HACS validation runs only in GitHub Actions.

## Self-maintenance

When the user provides feedback about systemic corrections (coding patterns, style issues, architectural decisions, or recurring mistakes), update the appropriate instruction file to capture that feedback for future sessions.

The `agent-setup` skill explains how the skills are organized and how to add one.
