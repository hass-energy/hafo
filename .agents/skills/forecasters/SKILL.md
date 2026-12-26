---
name: forecasters
description: Development of forecasters, the ways of forecasting in custom_components/hafo/forecasters/ — the Forecaster base class and its class attributes, Problem and Forecast arrays, quantiles and the likely range, limits and spikes, downloads such as model weights, and measuring accuracy. Use when adding, changing, tuning, or removing a forecaster, when a forecast or its likely range looks wrong, or when comparing how accurate forecasters are.
---

# Forecaster development

A forecaster turns the past hours of an output, and the past and future of its inputs, into the hours ahead.
See [the architecture](../../../docs/developer-guide/architecture.md) for how the rest of HAFO uses it.

## Found by being there

Every module in `forecasters/` is loaded, and each subclass of `Forecaster` in it is in `FORECASTERS`.
There is no list to add one to, and removing one is deleting its module and its words.

A forecaster describes itself with the class attributes that [`base.py`](../../../custom_components/hafo/forecasters/base.py) documents.
The setup form, the coordinator, and the tests work from those.
Never name a forecaster outside of its own module, its translations, and its page of the documentation.
When the rest of HAFO needs to know something new about forecasters, add a class attribute with a default to the base class.

## What it works on

- `Problem` has an array of hourly averages for the output, a row for each input, and the local time of every hour.
- Unknown hours are NaN, in the output as well as the inputs, and every forecaster has to cope with any of them.
- An input is known for the hours ahead too, since `inputs.py` fills in what no forecast covers.
- Hours are those of UTC. Use the `Calendar` for the time of day and the kind of day, so that daylight saving is right.
- Modules in `forecasters/` don't import Home Assistant, and work on arrays only. `tests/test_imports.py` lists what of HAFO they may use.
- `_forecast()` runs in the executor, so it can take a while but must not touch `hass`.

Override `_forecast()`, never `forecast()`, which applies the limits before and after it.

## Rules

- Use NumPy, on whole arrays rather than in a loop over hours. It is the only requirement; see the `manifest` skill.
- Work in the unit of the output. A forecast must scale with it, so don't compare with a constant that only suits kW.
- Return the average to expect as `values`, not the median, as users add forecasts up.
- Return a row for each of `QUANTILES`, and NaN where there is no telling. They never cross.
- A forecaster that can forecast the past gets its range from `quantiles_from_errors()`.
- Give the same answer for the same problem. Seed anything random.
- Keep the time and memory of a small computer such as a Raspberry Pi in mind.

## Adding one

1. Create a module with a frozen dataclass that subclasses `Forecaster`.
2. Add its name to `menu_options` and a line about it to `menu_option_descriptions`; see the `translations` skill.
3. Add a page in `docs/user-guide/forecasters/`, and add that to `mkdocs.yml` and to the table in the `index.md` beside it.
4. Run the tests. Most of `tests/test_forecasters.py` runs every forecaster in `FORECASTERS`, so a new one is tested by being there.
    Add tests for what is particular to it.

Before that, show that it is worth having: it should beat the ones there are on something users have.
Each one is another choice in the form, and more to maintain.

## Its page of the documentation

- Someone has to be able to understand it without having read the page of any other forecaster.
- Compare its accuracy with one baseline only, the one that every page uses: repeating last week.
- Say what the numbers were measured on.

## Measuring accuracy

- Replay past forecasts, each made only from what was known at its time. That includes the forecasts of its inputs.
- Compare with repeating last week, over many forecasts and several sensors.
- Treat small differences as ties, as the scores come from few homes.
- An average hides rare events. Score the hours of an event on their own when the change is about those.
- Check the share of hours inside the likely range too, which should be 80%.
- Never commit anybody's recorder history. Only scores go in the documentation and in pull requests.

## Downloads

A forecaster that needs a file has a `Download` as its `download`, with the SHA-256 of the file.
`downloads.py` fetches it in the background, checks it, and removes it with the last forecast that uses it.
Pin the URL to a revision, so that the file can't change.
