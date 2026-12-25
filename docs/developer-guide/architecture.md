# Architecture

HAFO follows a simple, focused architecture designed for extensibility.

## Overview

```mermaid
flowchart TD
    subgraph HA[Home Assistant]
        CF[Config Flow] --> FC[Forecaster Coordinator]
        FC --> FS[Forecast Sensor]
        FC --> RS[Recorder Statistics]
    end
```

## Components

### Config Flow (`config_flow.py`)

Handles the UI configuration for creating forecast helpers.
Uses Home Assistant's helper pattern for entity creation.

### Form elements (`frontend.py`, `frontend/hafo-selectors/`)

`EquationsSelector` is a list of equations of entities, which any field that needs one can use.
Home Assistant shows it with an element that HAFO brings along.
Its source is in `frontend/hafo-selectors/`, and is built into `custom_components/hafo/www/`.

### History (`equation.py`, `history.py`, `stuck.py`)

`equation.py` reads an equation, and `history.py` works it out from the hourly statistics of its entities.
`stuck.py` finds the hours that only repeat a value because an entity stopped updating, and those count as unknown.

### Published forecasts (`published.py`)

Reads the `forecast` attribute of entities, as the future values of inputs.

### Model (`model.py`)

Downloads the file that Chronos-3 forecasts with.
The network itself is in `forecasters/network.py` and needs only NumPy.

### Coordinator (`coordinator.py`)

Reads the history of every output and runs the forecaster on it.
It does so once an hour, a minute past, as that is when the recorder has added up the last hour.
Nothing a forecast is made from changes in between.

### Forecasters (`forecasters/`)

A forecaster turns the past hours of an output, and the past and future of its inputs, into the hours ahead.
It works on arrays of hourly values and knows nothing of the recorder, so it can be tested on its own.
It also gives the 10%, 50% and 90% points of what is likely.
Those of `HistoricalShift`, `Regression` and `BoostedTrees` come from `quantiles_from_errors()`, which any forecaster that can also forecast the past can use.
Those of `TypicalWeek` and `SimilarDays` are the quantiles of what they average, and `Chronos3` forecasts them itself.
`create_forecaster()` in `coordinator.py` returns the one a helper is set up with.

### Sensor (`sensor.py`)

Exposes the forecast data to Home Assistant.
Provides the forecast as both state (current value) and attributes (full series).
The low and high end of the likely range have sensors too, which are disabled by default.

## Data Flow

1. **Configuration**: User creates a forecast helper via the config flow
2. **Fetching**: The coordinator reads the outputs' history from the recorder
3. **Forecasting**: The forecaster turns each output's history into its next hours
4. **Exposure**: The sensors of each output expose its forecast

Note: Forecast cycling (repeating patterns to fill longer horizons) is **not** done by HAFO.
Consumers of the forecast (like HAEO) are responsible for cycling data to meet their specific horizon requirements.

## Adding New Forecasters

To add a new forecasting algorithm:

1. Create a class in `forecasters/` with what the `Forecaster` protocol asks for
2. Return it from `create_forecaster()` in `coordinator.py`
3. Add its settings to the config flow
4. Add documentation
