# Similar days forecaster

The similar days forecaster looks for the past days that were most like the coming one, and averages them.

## How it works

It compares each day ahead to every day of the last 13 months or so, by:

- how much each input differs, hour by hour
- how much each input differed over the day before
- whether both are weekdays or both are at the weekend
- how long ago it was

The 20 closest days are averaged, and the closer a day is, the more it counts.

Their spread is the [likely range](../likely-range.md).

Rare spikes, such as a price that jumps to a hundred times its usual level for an hour, are cut down first.
The [advanced settings](../configuration.md#advanced) change what counts as a spike.

## Inputs

An input helps when its future is known better than the output's, such as the outdoor temperature.
One with a forecast counts with that, and any other with what it usually is at each hour, which often says little.
[Configuration](../configuration.md#affected-by) has which forecasts HAFO can read.

The inputs are optional.
Without them the days are chosen by whether they are at the weekend and how long ago they were.

## How good is it

The baseline is to repeat last week, which is what [Repeat past days](historical-shift.md) does.
This is how much lower the error was than that, in 120 past forecasts of 48 hours for each sensor in one home.
The outdoor temperature had a simulated forecast here, so yours will differ.

| Sensor                     |     Error | Inputs                           |
| -------------------------- | --------: | -------------------------------- |
| House load                 | 20% lower | Outdoor temperature              |
| House load, without inputs | 16% lower | None                             |
| Solar power                | 27% lower | Outdoor temperature and humidity |
| Grid import                | 19% lower | Outdoor temperature              |

## Settings

| Setting          | Description                       | Default |
| ---------------- | --------------------------------- | ------- |
| What to forecast | The outputs                       | -       |
| Affected by      | What helps to explain the outputs | None    |
| Days to forecast | How many days ahead to forecast   | 3       |

An output needs ten days of hourly statistics.

## Next steps

<div class="grid cards" markdown>

- :material-cog:{ .lg .middle } **Configuration**

    ---

    Set up a forecast, and write equations for its inputs and outputs.

    [:material-arrow-right: Configuration](../configuration.md)

</div>
