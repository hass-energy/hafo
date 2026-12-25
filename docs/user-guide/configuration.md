# Configuration

HAFO creates forecast helpers through the Home Assistant UI.

## Creating a Forecast Helper

1. Go to **Settings** → **Devices & Services** → **Helpers**
2. Click **Create Helper**
3. Search for **Forecast** and select it
4. Choose how to forecast, see [Forecasters](forecasters/index.md)
5. Choose the outputs and the other settings
6. Click **Submit**

The first time you open the form after installing HAFO, the box for the outputs can be missing.
Reload the page, twice if it is still missing, and open the form again.

## Configuration Options

### Outputs

What to forecast.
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

### Inputs

What helps to explain the outputs, such as the outdoor temperature.
They are written the same way as outputs, and all outputs use all of them.
Only forecasters that learn from inputs ask for this, and it can be left empty.
See [Regression](forecasters/regression.md) for where their future values come from.

### Forecast days

How many days ahead to forecast.
Every forecaster but Repeat past days asks for this.

### History Days

Only for Repeat past days.

How many days ago to repeat.
The forecast reaches the same number of days ahead.

| History Days | Best For                                         |
| ------------ | ------------------------------------------------ |
| 1-3          | Highly variable data, recent patterns only       |
| 7 (default)  | Weekly patterns (weekday vs weekend differences) |
| 14-30        | Patterns that repeat over more than a week       |

**Example:** With 7 days, the power usage from last Monday 2pm becomes the forecast for next Monday 2pm.

### Advanced

These are hidden until you open the **Advanced** section.
Every forecaster has these, and [Chronos-3](forecasters/chronos-3.md#settings) also has the days of history to look at.

| Setting            | Description                                      | Default |
| ------------------ | ------------------------------------------------ | ------- |
| Lowest real value  | Readings below this are faults, and are left out | None    |
| Highest real value | Readings above this are faults, and are left out | None    |

A sensor that reports nonsense for a moment can mislead a forecast for weeks.
HAFO can't tell a fault from something that is rare but real, and you can.
For example, a house with a 15 kW connection can't use 1,000 kW, but an electricity price can jump to a hundred times its usual level.

Set them well beyond anything that can really happen, not to what is usual.
A setting that would leave out real readings makes the forecast blind to them.

They apply to the average of each hour, as that is what the recorder keeps.
A fault of a second is spread over its hour, so the hour's average can still look real.

They are in the unit of the outputs, and apply to the result of an equation, not to each of its sensors.
Outputs that need different ones go in helpers of their own.

## Modifying Settings

To change the configuration after creation:

1. Go to **Settings** → **Devices & Services** → **Helpers**
2. Find your forecast helper and click **Configure**
3. Adjust the settings
4. Click **Submit**

To forecast in another way, create another helper.

Changing an equation makes a new sensor for it and removes the old one, as they measure different things.

## Multiple Forecasters

The outputs of one helper share its settings.
Create another helper for a forecast with different ones.
