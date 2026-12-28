# Typical week forecaster

The typical week forecaster averages what usually happens at each hour of the day.

## How it works

Each hour ahead is the average of the past hours at the same time of day, over up to 180 days.
Two things decide how much a past hour counts:

- **Age**: an hour counts half as much for every three weeks since.
- **Kind of day**: weekdays count for a third as much toward a weekend, and the other way around.

Rare spikes, such as a price that jumps to a hundred times its usual level for an hour, are cut down first.
Otherwise they would raise the forecast for weeks.
The [advanced settings](../configuration.md#advanced) change what counts as a spike.

The [likely range](../likely-range.md) comes from how spread out those past hours are, counted the same way.

## When to use

It suits anything with a daily rhythm.
One odd day hardly changes the forecast.

It doesn't know about the weather or anything else that is about to change.

## How good is it

The baseline is to repeat last week, which is what [Repeat past days](historical-shift.md) does.
In tests on one home's sensors, the error of Typical week was 19% lower than that.

## Settings

| Setting          | Description                     | Default |
| ---------------- | ------------------------------- | ------- |
| What to forecast | The outputs                     | -       |
| Days to forecast | How many days ahead to forecast | 3       |

An output needs a day of hourly statistics, and a week before both weekdays and a weekend are in them.

## Next steps

<div class="grid cards" markdown>

- :material-cog:{ .lg .middle } **Configuration**

    ---

    Set up a forecast, and write equations for its outputs.

    [:material-arrow-right: Configuration](../configuration.md)

</div>
