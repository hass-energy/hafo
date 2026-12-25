# Solar power

This walkthrough forecasts the power of solar panels.
It makes sure that the forecast is never negative, and changes how far ahead it looks afterwards.

It needs one sensor with a few weeks of history: the power that the panels produce.

## Create the forecast

Choose **Chronos-3**, which is the most accurate for most sensors.
HAFO downloads its model of 93 MB the first time, so the first forecast can take a few minutes to appear.

The **output** is the solar power.

At night an inverter can draw a little power, so its sensor goes slightly below 0.
To keep that out of the forecast, open **Advanced** and choose **Number** for the lowest value.
It starts at 0, which is what is needed here.

```guide
add_forecast("chronos_3", outputs=["Solar power"], lowest=0)
check_forecast("Solar power", outputs=["sensor.solar_power"], lowest=0, highest="auto")
```

## Change the forecast

Every setting can be changed later.
Open the forecast's sensor from the list of helpers, then its settings, and then the options of HAFO.

This makes it look five days ahead, and limits it to the 6 kW that these panels can produce at most.

```guide
change_forecast("Solar power", forecast_days=5, highest=6)
check_forecast("Solar power", forecast_days=5, lowest=0, highest=6)
```

## Next steps

- [Advanced settings](../user-guide/configuration.md#advanced): what Automatic, None and a number do
- [Chronos-3](../user-guide/forecasters/chronos-3.md): how it works, and how much history to show it
