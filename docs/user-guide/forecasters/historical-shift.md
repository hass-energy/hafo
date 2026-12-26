# Repeat past days

This forecaster, also called historical shift, repeats the past days as they were.

## How It Works

The algorithm is straightforward:

1. **Fetch History**: Retrieve the last N days of hourly statistics from the recorder
2. **Shift Forward**: Add N days to each timestamp to project into the future

```mermaid
graph LR
    A[Historical Data<br/>Jan 1-7] --> B[Shift Forward<br/>+7 days]
    B --> C[Forecast<br/>Jan 8-14]
```

## Example

With `history_days: 7`:

| Historical Time    | Forecast Time      | Value  |
| ------------------ | ------------------ | ------ |
| Jan 1, 10:00 (Mon) | Jan 8, 10:00 (Mon) | 2.5 kW |
| Jan 1, 11:00 (Mon) | Jan 8, 11:00 (Mon) | 3.1 kW |
| Jan 2, 10:00 (Tue) | Jan 9, 10:00 (Tue) | 2.8 kW |
| ...                | ...                | ...    |

## When to Use

The Historical Shift forecaster works best for:

- ✅ **Regular patterns**: Daily/weekly cycles (home power usage, temperature)
- ✅ **Stable loads**: Consistent consumption patterns
- ✅ **Short-term forecasting**: 1-14 day horizons

It may not be ideal for:

- ❌ **Highly variable data**: Random or unpredictable values
- ❌ **Trend-following**: Data with strong upward/downward trends
- ❌ **Weather-dependent**: It doesn't know what the weather will do

It is also the baseline that the other forecasters are compared to.
Their pages say how much lower their error is than that of repeating last week.

## Configuration

### Days to repeat

The `history_days` parameter determines both:

1. How much history to fetch
2. How far to shift it forward

| Value | Pattern Captured | Use Case                       |
| ----- | ---------------- | ------------------------------ |
| 1     | Daily cycle only | Very recent patterns           |
| 7     | Weekly cycle     | Weekday vs weekend differences |
| 14    | Two-week cycle   | Smoothing anomalies            |
| 30    | Monthly cycle    | Long-term averaging            |

!!! tip "Recommended: 7 days"

    For most home energy use cases, 7 days captures the weekly pattern effectively.
    Weekday usage differs from weekends, and this is captured with a 7-day window.

## Forecast Attributes

The sensor provides these attributes:

| Attribute              | Description                                        |
| ---------------------- | -------------------------------------------------- |
| `output`               | The entity or equation being forecast              |
| `history_days`         | Number of days the history is shifted by           |
| `last_forecast_update` | When the forecast was last generated               |
| `forecast`             | List of forecast points with time, value and range |

### Forecast Format

The `forecast` attribute contains a list of points:

```yaml
forecast:
  - time: '2025-01-15T10:00:00+00:00'
    value: 2.5
    p10: 1.9
    p50: 2.6
    p90: 3.4
  - time: '2025-01-15T11:00:00+00:00'
    value: 3.1
    p10: 2.2
    p50: 3.1
    p90: 4.5
  - time: '2025-01-15T12:00:00+00:00'
    value: 2.8
    p10: 2.1
    p50: 2.8
    p90: 3.9
```

Each value is the average over the hour that starts at its time.
The [likely range](../likely-range.md) comes from how far off repeating the same number of days was over the last four weeks.
The `interpolation_mode` attribute is `previous`, which tells HAEO to hold each value until the next point.

## Limitations

1. **Hourly Resolution**: Statistics are hourly; finer resolution is not available
2. **Mean Values**: Uses the hourly mean, not min/max/sum
3. **History Required**: Needs at least `history_days` of data in the recorder
4. **No Interpolation**: Values are shifted as-is without smoothing
