# Likely range

Every forecast comes with a range that the output is likely to stay in.

Each point of the `forecast` attribute has three values next to its `value`:

| Key   | Meaning                                                       |
| ----- | ------------------------------------------------------------- |
| `p10` | The output is expected to be lower than this 1 time in 10     |
| `p50` | The output is as likely to be higher than this as to be lower |
| `p90` | The output is expected to be lower than this 9 times in 10    |

So the output should be between `p10` and `p90` in 8 hours out of 10.

```yaml
forecast:
  - time: '2025-01-15T10:00:00+00:00'
    value: 2.5
    p10: 1.7
    p50: 2.3
    p90: 3.6
```

The `value` is the average to expect.
It is above `p50` for an output that is mostly low and sometimes very high, as many loads are.

A point has no range until there is enough history to tell how far off a forecast tends to be.

## How well it holds

HAFO doesn't promise that exactly 8 hours in 10 are inside.
This is the share that was, in 240 past forecasts of 48 hours for sensors of one home:

| Forecaster                                          | Inside the range |
| --------------------------------------------------- | ---------------: |
| [Similar days](forecasters/similar-days.md)         |              75% |
| [Boosted trees](forecasters/boosted-trees.md)       |              74% |
| [Chronos-3](forecasters/chronos-3.md)               |              81% |
| [Regression](forecasters/regression.md)             |              79% |
| [Typical week](forecasters/typical-week.md)         |              76% |
| [Repeat past days](forecasters/historical-shift.md) |              74% |

## Sensors for the low and high end

Each output also has a **Forecast 10%** and a **Forecast 90%** sensor.
They have the same format as the forecast itself, for anything that reads a forecast from a sensor, such as [HAEO](https://haeo.io/).
Give HAEO the 90% sensor of a load, or the 10% sensor of solar power, for a plan that is prepared for a bad hour.

Both are disabled until you need them:

1. Open **Settings** → **Devices & Services** → **HAFO Forecast** and select the entities of the helper
2. Select the sensor, then its settings
3. Turn on **Enabled**

!!! warning "A whole day is rarely at one end"

    The range is for each hour on its own.
    A day in which every hour is at its `p90` almost never happens, so adding up the 90% sensor exaggerates how high a day can be.

## Next steps

<div class="grid cards" markdown>

- :material-chart-line:{ .lg .middle } **Forecasters**

    ---

    How each forecaster works, and how to choose one.

    [:material-arrow-right: Forecasters](forecasters/index.md)

</div>
