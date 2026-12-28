# Boosted trees forecaster

The boosted trees forecaster learns effects that start suddenly, or that depend on two things at once.
A heater that comes on below some temperature, but only in the morning, is an example of both.

## How it works

It looks at up to a year of hourly history and builds 100 small decision trees, afresh every hour.
Each tree asks four questions, such as whether it is after 16:00 or warmer than 28 °C.
Each one corrects what the trees before it got wrong.

The questions can be about:

- the hour of the day, and whether it is a weekend
- what the output has been doing over the last week
- each input, now and over the last three hours and the last day

Recent hours count most: an hour counts half as much for every three months since.

The forecast starts from the latest reading and eases into what was learned.
It stays within the range the output has been seen in.
Rare spikes, such as a price that jumps to a hundred times its usual level for an hour, are cut down before learning.
The [advanced settings](../configuration.md#advanced) change what counts as a spike.

The [likely range](../likely-range.md) comes from how far off what was learned is for each past hour.
The trees fit the past more closely than they can forecast, so that range is a little too narrow.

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

| Sensor                     |     Error | Inputs                           |
| -------------------------- | --------: | -------------------------------- |
| House load                 | 30% lower | Outdoor temperature              |
| House load, without inputs | 24% lower | None                             |
| Solar power                | 34% lower | Outdoor temperature and humidity |
| Grid import                | 23% lower | Outdoor temperature              |

## Settings

| Setting          | Description                       | Default |
| ---------------- | --------------------------------- | ------- |
| What to forecast | The outputs                       | -       |
| Affected by      | What helps to explain the outputs | None    |
| Days to forecast | How many days ahead to forecast   | 3       |

An output needs three weeks of hourly statistics.

## Next steps

<div class="grid cards" markdown>

- :material-cog:{ .lg .middle } **Configuration**

    ---

    Set up a forecast, and write equations for its inputs and outputs.

    [:material-arrow-right: Configuration](../configuration.md)

</div>
