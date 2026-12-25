# Forecasters

HAFO provides forecasting algorithms that transform historical entity data into future predictions.

## Available Forecasters

| Forecaster                              | How it works                                                                   |
| --------------------------------------- | ------------------------------------------------------------------------------ |
| [Repeat past days](historical-shift.md) | Copies what happened some days ago                                             |
| [Typical week](typical-week.md)         | Averages what usually happens at each hour, counting recent and like days most |

## Choosing a Forecaster

Choose Typical week for anything with a daily rhythm.
Choose Repeat past days when you want to see exactly what a forecast came from.

## How Forecasts Work

All forecasters in HAFO follow a similar pattern:

1. **Data Collection**: Fetch historical data from the recorder
2. **Transformation**: Apply the forecasting algorithm
3. **Output**: Provide the forecast and its [likely range](../likely-range.md) as sensor attributes

The forecast is refreshed hourly to incorporate new data.
