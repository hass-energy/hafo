# House load

This walkthrough forecasts what a house uses, apart from its air conditioner.
That is useful when something else decides when the air conditioner runs, such as [HAEO](https://haeo.io/).

It needs three sensors with a few weeks of history:

- **House load**: the power the whole house uses
- **Air conditioner**: the power the air conditioner uses, which is part of the house load
- **Outdoor temperature**

It also uses a weather entity for how warm the coming days will be.
Most weather integrations have one, such as the one that Home Assistant sets up for your home.

## Create the forecast

Choose **Chronos-3**, which is the most accurate for most sensors.
HAFO downloads its model of 93 MB the first time, and [Forecasters](../user-guide/forecasters/index.md) has the ones that need no download.

**What to forecast** is an equation: the house load minus the air conditioner.
Type the start of a sensor's name and pick it from the list, type a minus, and pick the other one.
One of these sensors is in kW and the other in W, which HAFO takes care of.
The graph below it shows the history that the forecast is made from.

It is **affected by** the outdoor temperature.
Your own sensor knows what that was until now, and the weather entity what it is going to be, so both go into the same box.
The graph below them shows the two joined together.

```guide
add_forecast(
    "chronos_3",
    outputs=["House load - Air conditioner"],
    inputs=[["Outdoor temperature", "Home temperature"]],
)
check_forecast(
    "House load - Air conditioner",
    inputs=[["sensor.outdoor_temperature", "weather.home.temperature"]],
    outputs=["sensor.house_load - sensor.air_conditioner"],
)
```

## See the result

The forecast is a new sensor.
The first one can take a few minutes to appear, until the model is downloaded.

Its state is what the forecast says for now, and its `forecast` attribute has every hour of the coming days.

```guide
show_forecast("House load - Air conditioner")
```

## Next steps

- [Affected by](../user-guide/configuration.md#affected-by): what else can forecast an input, and what happens without it
- [Chronos-3](../user-guide/forecasters/chronos-3.md): how it works, and how much history to show it
- [Likely range](../user-guide/likely-range.md): how far off the forecast may be
