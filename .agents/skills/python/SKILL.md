---
name: python
description: Python coding standards for HAFO — modern syntax, type hints, async patterns, error handling, logging, docstrings, and lint suppression rules. Use when writing or modifying any Python code in this repository.
---

# Python coding standards

## Language requirements

- Python 3.13+ required
- Use modern features:
    - Pattern matching (`match`/`case`)
    - Type hints with modern union syntax: `str | None` not `Optional[str]`
    - f-strings (preferred over `%` or `.format()`)
    - Dataclasses for data containers
    - Walrus operator (`:=`) where it improves readability

## Type hints

- Add type hints to ALL functions and methods, and to variables whose type isn't clear from their value
- Use modern union syntax: `str | None` not `Optional[str]`
- Use `type` aliases for complex types:
    ```python
    type MyConfigEntry = ConfigEntry[MyClient]
    ```

## Typing philosophy

Type objects at boundaries as early as possible.
Use TypedDict and TypeGuard to narrow types early and use throughout.
Prefer the type system over runtime checks - tests should never verify things the type checker can identify.

`typing.Any` and `typing.cast` are banned.
Instead, in this order:

1. The precise type, such as a `TypedDict` for a dictionary with known keys. A forecast's settings are a `Settings` from `settings.py`.
2. A `TypeVar`, or a `Protocol` for something that isn't ours.
3. `object`, narrowed with `isinstance` before use. This suits what other integrations publish, which can be anything.

Where a signature of Home Assistant needs `Any`, such as `user_input: dict[str, Any]`, add `# noqa: TID251` to the import with the reason in parentheses.

## Async programming

- All external I/O must be async
- Avoid `await` in loops - use `asyncio.gather()` instead:
    ```python
    # ❌ Bad
    for item in items:
        await process(item)

    # ✅ Good
    await asyncio.gather(*[process(item) for item in items])
    ```
- Never block the event loop:
    - Use `asyncio.sleep()` not `time.sleep()`
    - Use executor for blocking I/O: `await hass.async_add_executor_job(fn, args)`
- Use `@callback` decorator for event loop safe functions

## Error handling

- **Fail loudly**: Never log an error/warning and continue as if nothing happened.
    If something fails that should succeed, raise an exception. Silent failures hide bugs.
- **Raise a `ForecastError`** for anything that keeps a forecast from being made, with a `Reason` that has a message for the user.
    The `integration` skill explains which exceptions of Home Assistant it turns into.
- Keep try blocks minimal - only wrap code that can throw:
    ```python
    # ✅ Good
    try:
        found = evaluate(output, history)
    except ForecastError as error:
        errors[output] = error
        continue

    # Go on outside of the try block
    problem = Problem(calendar, found.values, rows)
    ```
- Never catch `Exception`. Name what can go wrong, so that a mistake in the code still shows.
- Chain exceptions with `from`:
    ```python
    try:
        data = await client.fetch()
    except ApiError as err:
        raise UpdateFailed("API error") from err
    ```

## Logging

- No periods at end of messages
- No integration names (added automatically)
- No sensitive data (keys, tokens, passwords)
- Use lazy logging:
    ```python
    _LOGGER.debug("Processing data: %s", variable)
    ```
- Debug level for non-user-facing messages

## Code style

- Formatting: Ruff
- Linting: Ruff
- Type checking: Pyright
- American English for all code and comments
- Sentence case for messages
- Order conditions so a bare `return`, `continue`, or `break` is not needed: guard the work with the condition, or filter the items before the loop.
    Use a bare keyword only when the restructured version would be clearly harder to read.

### Lint suppressions

`# noqa`, `# type: ignore`, and `# pyright: ignore` are tools of last resort.
Before adding one, try to restructure the code so the lint rule is satisfied naturally.
Only suppress when there is genuinely no reasonable alternative.

Every `# noqa` comment must include an explicit reason explaining why the suppression is necessary and why the code cannot be restructured to avoid it.
The reason goes in parentheses after the rule code:

```python
# ✅ Good - genuine need with reason
raise ValueError(msg)  # noqa: TRY004 (ValueError is appropriate here, not TypeError)

# ❌ Bad - no reason
raise ValueError(msg)  # noqa: TRY004

# ❌ Bad - could have been avoided by restructuring
from .foo import bar  # noqa: PLC0415 (only needed here)
# ↑ If the import works at module level, just move it there
```

**Exception for deferred imports (PLC0415)**: Ruff's isort (`force-sort-within-sections`) strips inline reasons from import lines.
For PLC0415, put the reason on the preceding comment line and keep the noqa bare.
The reason must explain a genuine constraint (circular import, conditional availability, etc.) — not just preference:

```python
# ✅ Good - genuine circular import, reason on preceding line
# Avoid circular import with parent package
from .internals import _private  # noqa: PLC0415

# ❌ Bad - no actual constraint, just move it to module level
# Only used in one function
from .internals import _private  # noqa: PLC0415
```

An argument that an interface requires but a method doesn't use (`ARG`) needs no reason.

Never import a private (`_name`) symbol from another module.
Make it public when it is genuinely part of the module's interface.

## Docstrings

- Required for all public functions and methods
- Short and concise file headers:
    ```python
    """Keep a forecast up to date."""
    ```
- Method docstrings describe what, not how:
    ```python
    async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
        """Set up HAFO from a config entry."""
    ```
