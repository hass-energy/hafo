---
name: integration
description: Home Assistant integration patterns in custom_components/hafo/ — the hourly ForecastCoordinator, setup and unload in __init__.py, forecast sensors and their attributes, reading recorder statistics, reading published forecasts of weather entities and other integrations, and errors with translations. Use when changing how forecasts are scheduled, read, exposed, or stored, or when adding a format of forecast that inputs can read.
---

# Home Assistant integration development

## Coordinator

`ForecastCoordinator` in [`coordinator.py`](../../../custom_components/hafo/coordinator.py) belongs to one config entry, and forecasts all of its outputs.

- It has no `update_interval`. It runs once an hour, a minute past, as that is when the recorder has added up the last hour.
- `async_get_problems()` gathers all that a forecast needs. The setup form uses it too, to check settings.
- An output that can't be forecast is left out with a warning. The update only fails when none can be.
- Forecasting runs in the executor, and so does everything that reads the recorder, with the recorder's own executor.

## Reading

- History is the hourly statistics of the recorder, which outlast its states. An entity without them has no history.
- Readings of a sensor that got stuck count as unknown; see `stuck.py`.
- Published forecasts are combined at 5 minutes and averaged to hours at the end.
- A format of published forecast is one entry in `FORMATS` in [`published.py`](../../../custom_components/hafo/published.py).
    Test it with an example of what the integration really publishes.

Everything read from Home Assistant can be missing or malformed, so check it where it is read and nowhere else.

## Sensors

- Each output has one sensor, whose unique ID is made from the entry's ID and the output.
    Changing an output gives it a new sensor, as it measures something else.
- Its state is the forecast of the current hour.
- The `forecast` attribute is a list of points with `time`, `value`, `p10`, `p50` and `p90`.
    HAEO reads the `time` and `value` of it, so those must stay.
- `interpolation_mode` is `previous`, as each value is the average of the hour that starts at its time.
- The series is in `_unrecorded_attributes`, as it is too large for the recorder.

## Errors

Raise a `ForecastError` with a `Reason` for anything that keeps a forecast from being made.
Its message is in `en.json` and says what the user can do; see the `translations` skill.

- `UpdateFailed`: the coordinator raises it, with the translation of the `ForecastError`
- `ConfigEntryNotReady`: the first refresh raises it by itself, so Home Assistant tries again

Never raise an exception that shows up as "unknown error".

## Setup and unload

`async_setup_entry()` keeps the coordinator in `entry.runtime_data`.
Register every cleanup with `entry.async_on_unload()`.
`async_remove_entry()` removes what a forecast had downloaded, unless another one needs it.
