---
name: testing
description: Test standards for HAFO — the tests/ directory, the recorded_hass fixture and recorder helpers, coverage decision tree, bug-fix TDD, function-style and parametrized tests, tests that run every forecaster, walkthroughs in a real Home Assistant, the usability benchmark with a small model, and tests of the form's elements. Use when writing, fixing, or reorganizing tests, when deciding how to cover new code, or when checking that a change to the form works for users.
---

# Testing standards

[Testing](../../../docs/developer-guide/testing.md) explains how to run each kind of test.

## Where tests live

- `tests/test_{module}.py` tests the module of that name.
- `tests/guides/` runs the walkthroughs, and `tools/ux_bench/` the usability benchmark.
- `frontend/hafo-selectors/src/*.test.tsx` test the form's elements, with vitest.

Every Python test has 5 seconds, and fails on a warning.
Fix what causes the warning. Only ignore one that comes from Home Assistant itself, in `pyproject.toml`.

## Addressing uncovered lines

Work through this decision tree in order:

1. **Can this code be removed?** Dead code, unreachable branches, or checks that upstream validation already prevents should be deleted rather than tested.
2. **Can stricter types eliminate this code?** If a branch exists only because a type is too wide, fix the types, even if the fix is far up the call chain.
3. **Can I add a parametrized case to an existing test?**
4. **Can I combine related tests into a new parametrized test?**
5. **Finally, write a bespoke test** that exercises a realistic scenario.

## Judging an existing test

- **Behavior**: what does it validate that a user or a caller relies on? A test that has no answer should go.
- **Redundancy**: does another test already cover it? Combine them.
- **Type overlap**: a test that proves what pyright guarantees is redundant.
- **Over-mocking**: a test that only proves that its mocks were called tests nothing.
- **Flakiness**: it must not depend on the time, randomness, the order of tests, or the network.

## Bug-fix TDD

1. **RED**: write a test that reproduces the bug, and see it fail for the expected reason.
2. **GREEN**: make the smallest change that passes it.
3. **Verify**: run all of the tests.

## Test style

- Use functions, not classes.
- Parametrize rather than writing many similar tests, and give the cases readable ids.
- Say in the docstring what holds, such as "A forecast never leaves the limits".
- Access properties directly, without checks for None. A missing one should fail the test.

## Forecasters

Parametrize over `FORECASTERS`, or a selection of it by class attribute such as `uses_inputs`, rather than naming forecasters.
A new one is then tested without anybody having to think of it.

Use a series whose right answer is known, such as one that repeats exactly or depends on an input in a known way.
Test gaps, constant values, and daylight saving too.

## Home Assistant

- Request `recorded_hass` before anything that uses `hass`. It has a recorder in memory, and stands still at `NOW`.
- `async_add_sensor()` in `tests/recorder.py` gives a sensor statistics, and `async_setup_forecast()` sets up a forecast.
- Mock what reaches out of Home Assistant, such as a download, and nothing else.
- Test the form through `hass.config_entries.flow`, with the errors as well as what works.

## Walkthroughs

`uv run check guide` runs them in a real Home Assistant with a browser, which needs `uv run playwright install firefox` once.
Run it after a change to the form.
Follow a change in a walkthrough with `check_forecast()`, as a screenshot doesn't fail when it shows the wrong thing.

## Usability benchmark

`uv run python -m tools.ux_bench.run` has a small model set up forecasts from a goal in plain words.
Use it when a change to the form could make it harder to understand.

- It costs money and uses the account of whoever runs it, so ask first.
- Run each task several times, before and after the change. One run says little.
- Read the model's doubts even when it got there, as they point at what to improve.
- Improve the structure of the form, such as its steps, labels and defaults. Don't coach the model through it with more text.
- The model reads the page as text, so it says nothing about how something looks. Look at that yourself.
