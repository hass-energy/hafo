# Configuration

HAFO creates forecast helpers through the Home Assistant UI.

## Creating a Forecast Helper

1. Go to **Settings** → **Devices & Services** → **Helpers**
2. Click **Create Helper**
3. Search for **Forecast** and select it
4. Choose how to forecast, see [Forecasters](forecasters/index.md)
5. Choose what to forecast, what affects it, and the other settings
6. Click **Submit**

The first time after installing HAFO, step 3 asks you to reload the page, so that it has everything the form needs.
Start again after that.
If the box for what to forecast is missing later on, reload the page as well.

## Configuration Options

### What to forecast

These are the outputs of the forecast.
Each output gets a forecast sensor of its own.

Type part of a name to find a sensor.
It needs hourly statistics in the recorder, which every sensor with a state class has.

An output can also be an equation of several sensors, with `+`, `-`, `*`, `/`, numbers and parentheses.
For example, this forecasts what the house uses apart from the air conditioner and the car:

```
sensor.house_load - (sensor.air_conditioner + sensor.car_charger)
```

Units are converted where they can be, so one sensor can be in W and another in kW.
The result is in the unit of the first one.
An hour that any of the sensors has no reading for is left out.

A graph shows the last week of each output.
Every forecaster learns from the output's own history, so it doesn't have to be an input as well.

### Affected by

These are the inputs of the forecast: other things that help to explain the outputs, such as the outdoor temperature.
They are written the same way as outputs, and all outputs use all of them.
Only forecasters that learn from inputs ask for this, and it can be left empty.

Each input is one thing, such as the outdoor temperature, with a box for each half of its graph:

- **Past** is what it was until now, from the hourly statistics of a sensor.
- **Next days** is what it is going to be, from something that has a forecast of it.

For the outdoor temperature, that is your own sensor and the temperature of a weather entity.
A sensor that has both fills both boxes.

**Next days** can be left empty.
The input then follows its usual pattern, which is the average of its last few days at the same hour.
So do the hours that a forecast doesn't cover, which are the dashed part of the graph.

The graph shows the last week and the next one, and pointing at an hour tells where it is from.
Below each forecast is how many of the next hours it is used for.

The plus below a box adds another to it, such as one sensor with the forecast of today and another with that of tomorrow.
Where several know the same time, the first of them counts, and the others fill in the times that it doesn't know.
An equation of several forecasts only knows the times that all of them cover.
The input is in the unit of the first sensor with history.

These have a forecast that HAFO can read:

- **Weather entities** with an hourly forecast.
    The list offers each of their values on its own, such as `weather.home.temperature` or `weather.home.cloud_coverage`.
    The rain of `weather.home.precipitation` is in mm or inches per hour, like a sensor of how hard it rains.

- **Sensors with a `forecast` attribute** that is a list of points with a `time` and a `value`.
    HAFO's own sensors have one, so one forecast can explain another.
    The values are joined by straight lines, or each holds until the next when the entity's `interpolation_mode` is `previous`.

- **Sensors of these integrations**:

    | Integration               | What it forecasts                      |
    | ------------------------- | -------------------------------------- |
    | AEMO NEM Data             | Electricity price                      |
    | Amber Electric            | Electricity price                      |
    | Amber2MQTT                | Electricity price                      |
    | EMHASS                    | Whatever the sensor is about           |
    | Flow Power                | Electricity price                      |
    | HAEO                      | Whatever the sensor is about           |
    | Nord Pool                 | Electricity price                      |
    | Open-Meteo Solar Forecast | Solar power, from the sensors of a day |
    | Solcast                   | Solar power, from the sensors of a day |
    | Volcast                   | Solar power                            |

Solar integrations have a sensor for each day.
Put your own solar power sensor in **Past**, and today's forecast, tomorrow's and so on in **Next days**, to cover all of the days to forecast.
These sensors show the energy of a day in kWh, but HAFO reads the power of each hour from them, so they go with a sensor in W or kW.
When there are several for a day, such as one for each side of the roof, add them up in an equation:

```
sensor.today_east + sensor.today_west
```

Forecasts can have any interval, such as 5 or 30 minutes, and HAFO turns them into the average of each hour.

An equation in **Past** where only some of the sensors have a forecast still counts with those, and only the others follow their usual pattern.

### Days to forecast

How many days ahead to forecast.
Every forecaster but Repeat past days asks for this.

### Days to repeat

Only for Repeat past days.

How many of the past days to repeat.
The forecast is just as many days long.

| Days to repeat | Best For                                         |
| -------------- | ------------------------------------------------ |
| 1-3            | Highly variable data, recent patterns only       |
| 7 (default)    | Weekly patterns (weekday vs weekend differences) |
| 14-30          | Patterns that repeat over more than a week       |

**Example:** With 7 days, the power usage from last Monday 2pm becomes the forecast for next Monday 2pm.

### Advanced

These are hidden until you open the **Advanced** section.
Every forecaster has these, and [Chronos-3](forecasters/chronos-3.md#settings) also has the days of history to look at.

| Setting       | Description                  | Default   |
| ------------- | ---------------------------- | --------- |
| Lowest value  | The least the outputs can be | Automatic |
| Highest value | The most the outputs can be  | Automatic |

Each is one of these:

- **Automatic**: only rare spikes in the history are cut down, so that they don't distort the forecast for weeks.
    How far a reading can go depends on the forecaster, and Repeat past days has no limit.
- **None**: every reading counts in full.
- **Number**: readings past it count as if they were at it, and the forecast and its likely range never go past it.

A lowest value of 0 keeps the forecast of a sensor that is never negative, such as solar power, from going below 0.

HAFO can't tell a fault from something that is rare but real, and you can.
An electricity price can jump to a hundred times its usual level, which Automatic would cut down.
With the most the price can be as the highest value, such a jump counts in full, and a faulty reading of thousands doesn't.

They are in the unit of the outputs, and apply to the average of each hour, as that is what the recorder keeps.
For an equation they apply to its result, not to each of its sensors.
Outputs that need different ones go in helpers of their own.

## Modifying Settings

To change the configuration after creation:

1. Go to **Settings** → **Devices & Services** → **Helpers**
2. Find your forecast helper and click **Configure**
3. Choose **Settings**
4. Adjust them, and click **Submit**

### Changing the forecaster

Choose **Forecaster** instead of **Settings**, and pick another one.
Its settings open, and nothing changes until you click **Submit**.

The sensors stay the same, with their entity IDs and their history.
So does every setting that the new forecaster also has.

A forecaster that doesn't learn from inputs ignores them.
HAFO keeps them, so they are there again when you go back to one that does.

To compare two forecasters, create another helper instead.

### Changing an output

Changing an equation makes a new sensor for it and removes the old one, as they measure different things.

## Multiple Forecasters

The outputs of one helper share its settings.
Create another helper for a forecast with different ones.
