# Boosted trees forecaster

The boosted trees forecaster learns steps and combinations that adding up effects can't express.

## How it works

It looks at up to a year of hourly history and builds 100 small decision trees, afresh every hour.
Each tree asks four questions, such as whether it is after 16:00 or warmer than 28 °C.
Each one corrects what the trees before it got wrong.

It works from the same things as [Regression](regression.md), and its inputs and [likely range](../likely-range.md) work the same way.
The trees fit the past more closely than they can forecast, so that range is a little too narrow.

## How good is it

These are errors compared to repeating last week, from 120 past forecasts of 48 hours for each sensor in one home.
The outdoor temperature had a simulated forecast here, so yours will differ.

| Sensor                     | Regression | Boosted trees | Inputs                           |
| -------------------------- | ---------: | ------------: | -------------------------------- |
| House load                 |  30% lower |     30% lower | Outdoor temperature              |
| House load, without inputs |  23% lower |     24% lower | None                             |
| Solar power                |  32% lower |     34% lower | Outdoor temperature and humidity |
| Grid import                |  24% lower |     23% lower | Outdoor temperature              |

## Settings

| Setting       | Description                       | Default |
| ------------- | --------------------------------- | ------- |
| Inputs        | What helps to explain the outputs | None    |
| Outputs       | What to forecast                  | -       |
| Forecast days | How many days ahead to forecast   | 3       |

An output needs three weeks of hourly statistics.

## Next steps

<div class="grid cards" markdown>

- :material-cog:{ .lg .middle } **Configuration**

    ---

    Set up a forecast, and write equations for its inputs and outputs.

    [:material-arrow-right: Configuration](../configuration.md)

</div>
