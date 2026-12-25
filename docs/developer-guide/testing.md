# Testing

HAFO uses pytest for testing with the `pytest-homeassistant-custom-component` plugin.

## Running Tests

Run all tests:

```bash
uv run pytest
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

Test the form's elements, from `frontend/hafo-selectors/`:

```bash
npm run check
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

## Coverage

Coverage is enforced on changed lines via Codecov.
Aim for comprehensive test coverage of new code.
