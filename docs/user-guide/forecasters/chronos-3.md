# Chronos-3 forecaster

[Chronos-3](https://huggingface.co/amazon/chronos-3-mini) is a forecasting model from Amazon.
It has already learned what many thousands of series tend to do, so it needs only a few days of your history to be useful.

It runs inside Home Assistant, on any computer Home Assistant runs on.
Your readings stay there.

## How it works

The model looks at the last four weeks of an output and its inputs, and at the future values of the inputs.
Nothing is trained on your computer.

The model forecasts how likely each outcome is, not only the average.
That is where the [likely range](../likely-range.md) comes from.

Its inputs work the same way as those of [Regression](regression.md), and are optional too.

## How good is it

These are errors compared to repeating last week, from 120 past forecasts of 48 hours for each sensor in one home.
The outdoor temperature had a simulated forecast here, so yours will differ.

| Sensor                     | Regression | Chronos-3 | Inputs                           |
| -------------------------- | ---------: | --------: | -------------------------------- |
| House load                 |  30% lower | 35% lower | Outdoor temperature              |
| House load, without inputs |  23% lower | 29% lower | None                             |
| Solar power                |  32% lower | 41% lower | Outdoor temperature and humidity |
| Grid import                |  24% lower | 26% lower | Outdoor temperature              |

## The download

HAFO downloads the model the first time a Chronos-3 forecast is created.
That is 93 MB from huggingface.co, which can take a few minutes on a slow connection.
The forecast shows that it is still being downloaded, and starts on its own soon after.
All forecasts share it, and removing the last one that uses it deletes it.

It is kept in `.cache/hafo/` in your configuration folder.
Recent versions of Home Assistant leave that folder out of backups, so HAFO downloads the model again after one is restored.

## How much work it is

Each output is forecast once an hour.
That takes a fraction of a second on a recent computer.
Expect it to take a few seconds on a small one such as a Raspberry Pi.

## Settings

| Setting       | Description                       | Default |
| ------------- | --------------------------------- | ------- |
| Inputs        | What helps to explain the outputs | None    |
| Outputs       | What to forecast                  | -       |
| Forecast days | How many days ahead to forecast   | 3       |

An output needs three days of hourly statistics in the last four weeks.

## Next steps

<div class="grid cards" markdown>

- :material-cog:{ .lg .middle } **Configuration**

    ---

    Set up a forecast, and write equations for its inputs and outputs.

    [:material-arrow-right: Configuration](../configuration.md)

</div>
