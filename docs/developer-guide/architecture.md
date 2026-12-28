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

`EquationsSelector` is a list of equations of entities, and `InputsSelector` a list of inputs, each with the equations that tell its history or its forecast.
The form shows those in two boxes, and stores them as one list, as an equation can tell both.
Home Assistant shows them with elements that HAFO brings along.
Their source is in `frontend/hafo-selectors/`, and is built into `custom_components/hafo/www/`.

### History (`equation.py`, `history.py`, `stuck.py`)

`equation.py` reads an equation, and `history.py` works it out from the hourly statistics of its entities.
`stuck.py` finds the hours that only repeat a value because an entity stopped updating, and those count as unknown.

### Published forecasts (`published.py`)

Reads the forecasts of weather entities, and those in the attributes of other entities.
Each format such an attribute can have is an entry in `FORMATS`, so reading another takes one more.

### Inputs (`inputs.py`)

Puts the history and the forecast of each input together, and fills in the hours that have neither.
`preview.py` sends the result to the form, which draws it as a graph.

### Downloads (`downloads.py`)

Downloads the file a forecaster needs, which its `download` attribute describes, and removes it with the last forecast that uses it.
A forecast that was changed to another forecaster leaves the file, which is then removed with the last forecast of all.
The one there is holds the weights of Chronos-3.
Its network is in `forecasters/network.py` and needs only NumPy.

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
Each is found by being in the package, and `create_forecaster()` in `coordinator.py` returns the one a helper is set up with.

### Sensor (`sensor.py`)

Exposes the forecast data to Home Assistant.
Provides the forecast as both state (current value) and attributes (full series).
Each point of the series has its likely range next to its value.

## Data Flow

1. **Configuration**: User creates a forecast helper via the config flow
2. **Fetching**: The coordinator reads the outputs' history from the recorder
3. **Forecasting**: The forecaster turns each output's history into its next hours
4. **Exposure**: The sensors of each output expose its forecast

Note: Forecast cycling (repeating patterns to fill longer horizons) is **not** done by HAFO.
Consumers of the forecast (like HAEO) are responsible for cycling data to meet their specific horizon requirements.

## Adding New Forecasters

Every module in `forecasters/` is loaded, and every `Forecaster` in it is offered in the setup form.
Its class attributes say what it is called and which settings it needs, so nothing else in the code has to know about it.

To add a new forecasting algorithm:

1. Create a module in `forecasters/` with a subclass of `Forecaster`
2. Set its class attributes, which `base.py` describes, and write its `_forecast()`
3. Add its name and a line about it to the `menu_options` in `translations/en.json`
4. Add documentation
