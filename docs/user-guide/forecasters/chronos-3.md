# Chronos-3 forecaster

[Chronos-3](https://huggingface.co/amazon/chronos-3-mini) is a forecasting model from Amazon.
It has already learned what many thousands of series tend to do, so it needs only a few days of your history to be useful.

It runs inside Home Assistant, on any computer Home Assistant runs on.
Your readings stay there.

## How it works

The model looks at the last eight weeks of an output and its inputs, unless you set it to another number of days, and at the future values of the inputs.
Nothing is trained on your computer.

The model forecasts how likely each outcome is, not only the average.
That is where the [likely range](../likely-range.md) comes from.

Extreme spikes, such as a price that jumps to a hundred times its usual level for an hour, are cut down first.
The [advanced settings](../configuration.md#advanced) change that.

## Inputs

An input helps when its future is known better than the output's, such as the outdoor temperature.
One with a forecast counts with that, and any other with what it usually is at each hour, which often says little.
[Configuration](../configuration.md#affected-by) has which forecasts HAFO can read.

The inputs are optional.
Without them the forecast follows from the output's own history.

## How good is it

The baseline is to repeat last week, which is what [Repeat past days](historical-shift.md) does.
This is how much lower the error was than that, in 120 past forecasts of 48 hours for each sensor in one home.
The model was shown four weeks of history.
The outdoor temperature had a simulated forecast here, so yours will differ.

| Sensor                     |     Error | Inputs                           |
| -------------------------- | --------: | -------------------------------- |
| House load                 | 35% lower | Outdoor temperature              |
| House load, without inputs | 29% lower | None                             |
| Solar power                | 41% lower | Outdoor temperature and humidity |
| Grid import                | 26% lower | Outdoor temperature              |

## How much history to show it

The model can only learn a pattern that it has seen about four times.

| Days of history | Longest pattern it learns well | Time | Memory while it forecasts |
| --------------: | ------------------------------ | ---: | ------------------------: |
|              28 | A week                         |  0.2 |                     20 MB |
|              56 | Two weeks                      |  0.3 |                     37 MB |
|             112 | Most of a four-week one        |  0.7 |                     70 MB |
|             341 | Not tested past four weeks     |  3.7 |                    206 MB |

The times are in seconds, for one output with one input on a recent Mac.
Every input adds to both.

More days made little difference to sensors without such a long pattern, and did no harm where habits had changed since.
It doesn't learn what happens once a year, even from several years.

The model itself takes up to 93 MB more, which all forecasts share.

## The download

HAFO downloads the model for the first forecast that uses Chronos-3.
That is 93 MB from huggingface.co, which can take a few minutes on a slow connection.
The forecast shows that it is still being downloaded, and starts on its own soon after.
All forecasts share it.
HAFO deletes it when you remove the last one that uses it.
Changing a forecast to another forecaster keeps it, so you can change back without another download.
It then stays until you remove your last forecast.

It is kept in `.cache/hafo/` in your configuration folder.
Recent versions of Home Assistant leave that folder out of backups, so HAFO downloads the model again after one is restored.

## How much work it is

Each output is forecast once an hour.
With the usual 56 days, that takes a fraction of a second on a recent computer.
Expect it to take a few seconds on a small one such as a Raspberry Pi.

## Settings

| Setting          | Description                       | Default |
| ---------------- | --------------------------------- | ------- |
| What to forecast | The outputs                       | -       |
| Affected by      | What helps to explain the outputs | None    |
| Days to forecast | How many days ahead to forecast   | 3       |

These are in the **Advanced** section:

| Setting         | Description                                     | Default   |
| --------------- | ----------------------------------------------- | --------- |
| Days of history | How many past days the model is shown, 7 to 341 | 56        |
| Lowest value    | The least the outputs can be                    | Automatic |
| Highest value   | The most the outputs can be                     | Automatic |

An output needs three days of hourly statistics within the days of history.

## Next steps

<div class="grid cards" markdown>

- :material-cog:{ .lg .middle } **Configuration**

    ---

    Set up a forecast, and write equations for its inputs and outputs.

    [:material-arrow-right: Configuration](../configuration.md)

</div>
