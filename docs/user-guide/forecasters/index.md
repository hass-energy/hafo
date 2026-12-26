# Forecasters

HAFO provides forecasting algorithms that transform historical entity data into future predictions.

## Available Forecasters

| Forecaster                              | How it works                                                                      | Uses inputs |
| --------------------------------------- | --------------------------------------------------------------------------------- | ----------- |
| [Chronos-3](chronos-3.md)               | Uses what a model from Amazon learned from many other series                      | Yes         |
| [Regression](regression.md)             | Learns the effect of the time and of each input, and adds them up                 | Yes         |
| [Boosted trees](boosted-trees.md)       | Asks many small questions about the time and the inputs, each correcting the last | Yes         |
| [Similar days](similar-days.md)         | Finds the past days most like the coming one, and averages them                   | Yes         |
| [Typical week](typical-week.md)         | Averages what usually happens at each hour, counting recent and like days most    | No          |
| [Repeat past days](historical-shift.md) | Repeats the past days as they were                                                | No          |

## Choosing a Forecaster

Choose Chronos-3 for the most accurate forecast on most sensors.
It downloads 93 MB once.
Choose Regression to do without the download, or for the least work for Home Assistant.
Choose Typical week with less than two weeks of history and no download.
Choose Repeat past days when you want to see exactly what a forecast came from.

You can [change the forecaster](../configuration.md#changing-the-forecaster) of a forecast later on, and keep its sensors.

## How Forecasts Work

All forecasters in HAFO follow a similar pattern:

1. **Data Collection**: Fetch historical data from the recorder
2. **Transformation**: Apply the forecasting algorithm
3. **Output**: Provide the forecast and its [likely range](../likely-range.md) as sensor attributes

The forecast is refreshed hourly to incorporate new data.
