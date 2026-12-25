# Troubleshooting

Common issues and solutions for HAFO.

## The form has no box for the outputs

**Symptom**: The form only asks for the history days.

**Cause**: The page was opened before HAFO was first used, and doesn't have its form elements yet.

**Solution**: Reload the page, twice if the box is still missing, and open the form again.

## No Forecast Data

**Symptom**: The forecast sensor shows "unavailable" or has no forecast attribute.

**Possible causes**:

1. **Recorder not ready**: The recorder integration hasn't finished initializing.

    - **Solution**: Wait a few minutes after Home Assistant starts.

2. **No historical data**: An entity in the output doesn't have enough history.

    - **Solution**: Wait for the recorder to collect more. The page of each [forecaster](forecasters/index.md) says how much it needs.

3. **Entity not recorded**: An entity in the output is excluded from the recorder.

    - **Solution**: Check your recorder configuration and ensure the entity is included.

## Forecast Values Seem Wrong

**Symptom**: The forecast values don't match expectations.

**Possible causes**:

1. **Wrong history period**: The history period captured unusual events.

    - **Solution**: Increase `history_days` to smooth out anomalies.

2. **Recent changes**: Your usage patterns have changed recently.

    - **Solution**: Wait for new patterns to be captured in history.

3. **Missing data**: Gaps in the historical data.

    - **Solution**: Check that every entity in the output was available during the history period.

4. **A stuck sensor**: An entity went on reporting the same value for days.

    - **Solution**: Wait. Once a sensor has four months of history, HAFO recognizes such times and leaves them out.
        Until then the forecast gets better as they are further in the past.

## Sensor Not Updating

**Symptom**: The `last_forecast_update` attribute is stale.

**Possible causes**:

1. **Coordinator error**: An error occurred during the last update.

    - **Solution**: Check the Home Assistant logs for errors.

2. **System overload**: Home Assistant is under heavy load.

    - **Solution**: Check system resources and reduce load if needed.

## Debug Logging

To enable debug logging for HAFO, add this to your `configuration.yaml`:

```yaml
logger:
  default: info
  logs:
    custom_components.hafo: debug
```

Then restart Home Assistant and check the logs for detailed information.

## Getting Help

If you're still having issues:

1. Check the [GitHub Issues](https://github.com/hass-energy/hafo/issues) for similar problems
2. Open a new issue with:
    - Your Home Assistant version
    - HAFO version
    - Debug logs
    - Steps to reproduce
