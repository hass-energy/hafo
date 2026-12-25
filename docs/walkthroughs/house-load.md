# House load

This walkthrough forecasts what a house uses, apart from its air conditioner.
That is useful when something else decides when the air conditioner runs, such as [HAEO](https://haeo.io/).

It needs three sensors with a few weeks of history:

- **House load**: the power the whole house uses
- **Air conditioner**: the power the air conditioner uses, which is part of the house load
- **Outdoor temperature**

## Create the forecast

Choose **Regression**, which can learn from other sensors.
[Forecasters](../user-guide/forecasters/index.md) compares it with the others.

The outdoor temperature is an **input**, as it helps to explain what the house uses.

The **output** is an equation: the house load minus the air conditioner.
Type the start of a sensor's name and pick it from the list, type a minus, and pick the other one.
One of these sensors is in kW and the other in W, which HAFO takes care of.

```guide
add_forecast("regression", inputs=["Outdoor temperature"], outputs=["House load - Air conditioner"])
check_forecast(
    "House load - Air conditioner",
    inputs=["sensor.outdoor_temperature"],
    outputs=["sensor.house_load - sensor.air_conditioner"],
)
```

## See the result

The forecast is a new sensor.
Its state is what the forecast says for now, and its `forecast` attribute has every hour of the coming days.

```guide
show_forecast("House load - Air conditioner")
```

## Next steps

- [Inputs](../user-guide/configuration.md#inputs): where the temperature of the coming days comes from
- [Regression](../user-guide/forecasters/regression.md): how it learns from the temperature
- [Likely range](../user-guide/likely-range.md): how far off the forecast may be
