# Forecasters

HAFO provides forecasting algorithms that transform historical entity data into future predictions.

## Available Forecasters

| Forecaster                              | How it works                                                                   | Uses inputs |
| --------------------------------------- | ------------------------------------------------------------------------------ | ----------- |
| [Regression](regression.md)             | Learns the effect of the time and of each input, and adds them up              | Yes         |
| [Typical week](typical-week.md)         | Averages what usually happens at each hour, counting recent and like days most | No          |
| [Repeat past days](historical-shift.md) | Copies what happened some days ago                                             | No          |

## Choosing a Forecaster

Choose Regression when something with a forecast drives the output, such as the temperature.
It did best in tests without inputs as well.
Choose Typical week with less than two weeks of history.
Choose Repeat past days when you want to see exactly what a forecast came from.

## How Forecasts Work

All forecasters in HAFO follow a similar pattern:

1. **Data Collection**: Fetch historical data from the recorder
2. **Transformation**: Apply the forecasting algorithm
3. **Output**: Provide the forecast and its [likely range](../likely-range.md) as sensor attributes

The forecast is refreshed hourly to incorporate new data.
