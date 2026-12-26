---
name: coverage
description: Analyze test coverage for the current branch and add tests for uncovered lines, using the remove-first decision tree before writing new tests. Use when asked about coverage, when codecov reports a drop on changed lines or a failing patch target, or when deciding what tests a change still needs.
---

# Code coverage analysis

Check coverage for the current branch and decide what each uncovered line needs: deletion, a stricter type, or a test.

## Step 1: run coverage

Run the tests with coverage.
`uv run check test` measures it as well when CI runs it, but only shows its output when a test fails:

```bash
uv run pytest --cov=custom_components/hafo --cov-branch --cov-report=term-missing
```

Add `--cov-report=html` and open `htmlcov/index.html` for a line-by-line view.

To run only the tests a branch changed, list them against `origin/main`, since a local `main` may be stale.
`xargs -r` runs nothing when no test changed, rather than the whole suite:

```bash
git fetch origin main
git diff origin/main...HEAD --name-only -z --diff-filter=AM -- 'tests/test_*.py' | \
    xargs -0 -r uv run pytest --cov=custom_components/hafo --cov-branch --cov-report=term-missing
```

## Coverage philosophy

- Test behavior and edge cases, not percentages: a covered line that no assertion checks proves nothing.
- Simplify before testing: code with fewer branches needs fewer tests, so removing a branch beats covering it.
- Read an uncovered line as a signal: usually an untested edge case, an error path, or the other side of a branch, and sometimes code no input can reach, which should be deleted.
- Cover what matters first:
    1. Forecasters, and the history and inputs they work from
    2. Error handling paths
    3. Edge cases and boundaries
    4. New features on the branch

The `testing` skill's decision tree says what each uncovered line needs; it is not repeated here.

## Step 2: what codecov enforces

Coverage on the lines a pull request changes must not be lower than that of `main`, and its `codecov/patch` check is required to merge.
All of `custom_components/hafo` is covered now, so a change needs all of its lines covered.

Codecov can also report lines outside the diff whose coverage changed indirectly, such as a branch that a refactor made unreachable.

## Step 3: decide what each uncovered line needs

Work through the decision tree in the `testing` skill, in order: remove the code, tighten the types, add a parametrized case, combine tests, and only then write a bespoke test.
If no input can reach a line, the line is unreachable: delete it rather than testing it.

## Step 4: where cases go

Add a case to an existing list before writing a new test function:

- **Forecasters**: the lists of cases in `tests/test_forecasters.py`, most of which run every forecaster in `FORECASTERS`
- **Formats of published forecasts**: the cases in `tests/test_published.py`
- **Everything else**: the `tests/test_{module}.py` of the module

## Step 5: verify and summarize

Re-run the coverage command, then `uv run check`.
Report the coverage of the changed files, the cases added, and any code removed as unreachable.
