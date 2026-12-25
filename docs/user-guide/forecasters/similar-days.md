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

Its inputs work the same way as those of [Regression](regression.md).

## How good is it

These are errors compared to repeating last week, from 120 past forecasts of 48 hours for each sensor in one home.
The outdoor temperature had a simulated forecast here, so yours will differ.

| Sensor                     | Regression | Similar days | Inputs                           |
| -------------------------- | ---------: | -----------: | -------------------------------- |
| House load                 |  30% lower |    20% lower | Outdoor temperature              |
| House load, without inputs |  23% lower |    16% lower | None                             |
| Solar power                |  32% lower |    27% lower | Outdoor temperature and humidity |
| Grid import                |  24% lower |    19% lower | Outdoor temperature              |

## Settings

| Setting       | Description                       | Default |
| ------------- | --------------------------------- | ------- |
| Inputs        | What helps to explain the outputs | None    |
| Outputs       | What to forecast                  | -       |
| Forecast days | How many days ahead to forecast   | 3       |

An output needs ten days of hourly statistics.

## Next steps

<div class="grid cards" markdown>

- :material-cog:{ .lg .middle } **Configuration**

    ---

    Set up a forecast, and write equations for its inputs and outputs.

    [:material-arrow-right: Configuration](../configuration.md)

</div>
