# Regression forecaster

The regression forecaster learns how much the time of day and each input add to an output, and adds those effects up.

## How it works

It looks at up to a year of hourly history and learns the effect of:

- the hour of the day, on weekdays and at weekends
- what the output has been doing over the last week
- each input, now and over the day before, with a curve that can bend and that can differ by time of day

A house that uses more in the heat but not in mild weather, and more so in the afternoon, fits this well.
Recent hours count most: an hour counts half as much for every two months since.

The forecast starts from the latest reading and eases into what was learned.
It stays within the range the output has been seen in.
Rare spikes, such as a price that jumps to a hundred times its usual level for an hour, are cut down before learning.

The [likely range](../likely-range.md) comes from how far off what was learned is for each past hour.

## Inputs

An input helps when its future is known better than the output's, such as the outdoor temperature.
HAFO finds its future values in one of two ways:

- **From a forecast**: an entity with a `forecast` attribute, which is a list of points with a `time` and a `value`. HAFO's own forecast sensors have one, so one forecast can be an input of another. Its values are joined by straight lines, or each holds until the next when the entity's `interpolation_mode` is `previous`. An equation needs one from each of its entities.
- **From its usual pattern**: the average of its last few days at the same hour. HAFO then learns how much that pattern says about the output, which is often little.

Weather entities provide their forecast in another way, which HAFO doesn't read yet.

The inputs are optional.
Without them the forecast follows from the time and the output's own history.

## How good is it

These are errors compared to repeating last week, from 120 past forecasts of 48 hours for each sensor in one home.
The outdoor temperature had a simulated forecast here, so yours will differ.

| Sensor      | Without inputs | With inputs | Inputs                           |
| ----------- | -------------: | ----------: | -------------------------------- |
| House load  |      23% lower |   30% lower | Outdoor temperature              |
| Solar power |      23% lower |   32% lower | Outdoor temperature and humidity |
| Grid import |      24% lower |   24% lower | Outdoor temperature              |

## Settings

| Setting       | Description                       | Default |
| ------------- | --------------------------------- | ------- |
| Inputs        | What helps to explain the outputs | None    |
| Outputs       | What to forecast                  | -       |
| Forecast days | How many days ahead to forecast   | 3       |

An output needs two weeks of hourly statistics.

## Next steps

<div class="grid cards" markdown>

- :material-cog:{ .lg .middle } **Configuration**

    ---

    Set up a forecast, and write equations for its inputs and outputs.

    [:material-arrow-right: Configuration](../configuration.md)

</div>
