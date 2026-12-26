# Testing

HAFO uses pytest for testing with the `pytest-homeassistant-custom-component` plugin.

## Running the checks

`uv run check` runs everything that CI does, apart from what needs GitHub or a browser:

```bash
uv run check                    # everything that runs locally
uv run check --fast             # Ruff, Pyright and the tests
uv run check --fix              # fix the formatting first
uv run check pyright            # one of them
uv run check test -- -k solar   # with arguments of its own
uv run check --list             # what there is
```

`tools/check.py` defines them, and CI runs the same script, so what passes here passes there.
Add a new one there and in `.github/workflows/ci.yml`; a test fails when only one of them has it.

## Running Tests

Run all tests, on every core of the computer:

```bash
uv run pytest -n auto
```

Run with coverage:

```bash
uv run pytest --cov=custom_components/hafo --cov-report=html
```

Run a specific test file:

```bash
uv run pytest tests/test_forecasters.py
```

Run a specific test:

```bash
uv run pytest tests/test_forecasters.py::test_shift_leaves_out_hours_without_a_reading
```

Test the form's elements:

```bash
uv run check frontend
```

## Writing Tests

### Fixtures

Use the `hass` fixture from `pytest-homeassistant-custom-component`:

```python
async def test_something(hass: HomeAssistant) -> None:
    """Test description."""
    # Test code here
```

### Filling the Recorder

`tests/recorder.py` gives sensors history in an in-memory recorder.
Request the `recorded_hass` fixture before anything that uses `hass`, as the recorder has to be set up first.

```python
async def test_forecast(recorded_hass: HomeAssistant) -> None:
    await async_add_sensor(recorded_hass, "sensor.load", [2.0] * 200, name="Load")
    entry = await async_setup_forecast(recorded_hass, ["sensor.load"])
```

### Test Categories

1. **Unit Tests**: Test individual functions and classes
2. **Integration Tests**: Test component setup and teardown
3. **Config Flow Tests**: Test the configuration UI

## Walkthroughs

The [walkthroughs](../walkthroughs/index.md) are tests as well.
Each one runs in a real Home Assistant with a web server and a browser, so it fails when a step can't be done or doesn't do what the page says.
It also takes the screenshots for the page.

They take longer than the other tests, so they only run when asked for:

```bash
uv run playwright install firefox
uv run check guide
```

To run one walkthrough:

```bash
uv run python -m tools.guides.runner docs/walkthroughs/solar.md
```

The steps are in the page's Markdown, in blocks that the documentation shows as a slideshow:

````markdown
```guide
add_forecast("chronos_3", outputs=["Solar power"], lowest=0)
check_forecast("Solar power", lowest=0)
```
````

`tools/guides/steps.py` has everything a block can do.
Follow a change with `check_forecast`, as a screenshot doesn't fail when it shows the wrong thing.

Home Assistant runs in the made-up home of `tools/demo_home.py`, whose clock stands still.
The model that Chronos-3 needs is downloaded once, and kept in `.cache/hafo/`.

The screenshots are not committed.
Without them, the documentation shows a note in their place.

## Usability benchmark

This finds out how easy the form is for someone who sees it for the first time.
Haiku, a small Claude model, gets a goal in plain words and has to reach it in a browser, without any documentation.
A small model stumbles over an unclear label where a large one works out what was meant.

```bash
uv run python -m tools.ux_bench.run
uv run python -m tools.ux_bench.run --task solar --repeats 3
```

This needs the `claude` command, and uses the account it is logged in to.
It isn't part of the automated tests, as it costs money and no two runs are the same.

`tools/ux_bench/tasks.py` has the goals, and the settings that each should lead to.
Write a goal the way a user would say it, without the words of the form.

The report says which goals were met, how many actions that took, and where the model wasn't sure.
It goes in `.ux-bench/`, along with every page the model saw.
Read the model's doubts even when it got there, as they point at what to improve.
Improve the structure of the form rather than adding text that explains it.

## Coverage

Coverage is enforced on changed lines via Codecov.
Aim for comprehensive test coverage of new code.
