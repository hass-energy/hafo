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
One with a forecast counts with that, and any other with what it usually is at each hour, which often says little.
[Configuration](../configuration.md#affected-by) has which forecasts HAFO can read.

The inputs are optional.
Without them the forecast follows from the time and the output's own history.

## How good is it

The baseline is to repeat last week, which is what [Repeat past days](historical-shift.md) does.
This is how much lower the error was than that, in 120 past forecasts of 48 hours for each sensor in one home.
The outdoor temperature had a simulated forecast here, so yours will differ.

| Sensor      | Without inputs | With inputs | Inputs                           |
| ----------- | -------------: | ----------: | -------------------------------- |
| House load  |      23% lower |   30% lower | Outdoor temperature              |
| Solar power |      23% lower |   32% lower | Outdoor temperature and humidity |
| Grid import |      24% lower |   24% lower | Outdoor temperature              |

## Settings

| Setting          | Description                       | Default |
| ---------------- | --------------------------------- | ------- |
| What to forecast | The outputs                       | -       |
| Affected by      | What helps to explain the outputs | None    |
| Days to forecast | How many days ahead to forecast   | 3       |

An output needs two weeks of hourly statistics.

## Next steps

<div class="grid cards" markdown>

- :material-cog:{ .lg .middle } **Configuration**

    ---

    Set up a forecast, and write equations for its inputs and outputs.

    [:material-arrow-right: Configuration](../configuration.md)

</div>
