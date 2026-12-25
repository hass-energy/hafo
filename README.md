<p align="center">
    <img src="docs/assets/logo.svg" alt="HAFO Logo" width="512">
</p>

# HAFO - Home Assistant Forecaster

[![hacs_badge](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://github.com/hacs/integration) [![GitHub Release](https://img.shields.io/github/release/hass-energy/hafo.svg)](https://github.com/hass-energy/hafo/releases) [![License](https://img.shields.io/github/license/hass-energy/hafo.svg)](LICENSE) [![Documentation](https://img.shields.io/badge/docs-latest-blue.svg)](https://hass-energy.github.io/hafo/)

HAFO (Home Assistant Forecaster) is a custom integration that creates forecast helper sensors using various forecasting engines.
It transforms data from different sources into future predictions, making it easy to forecast values for sensors that don't have native forecast support.

## 🎯 Project Philosophy

HAFO follows the Unix philosophy: **do one thing and do it well**.

### What HAFO Does

- ✅ **Forecast generation** from multiple forecasting engines
- ✅ **Helper sensor creation** with forecast attributes
- ✅ **A likely range** around each forecast, from its 10% to its 90% point
- ✅ **Integration** with Home Assistant's sensor ecosystem

### What HAFO Doesn't Do

HAFO focuses exclusively on forecasting and **will not** add features outside this scope:

- ❌ **Energy optimization** - Use [HAEO](https://github.com/hass-energy/haeo) for that
- ❌ **Device control** - Use Home Assistant automations
- ❌ **External API integrations** - Use dedicated integrations for external forecast services

This focused approach means:

- Better integration with the HA ecosystem
- Simpler, more maintainable codebase
- Users can choose best-in-class solutions for each component
- HAFO does forecasting exceptionally well

## 📚 Documentation

**[Read the full documentation →](https://hass-energy.github.io/hafo/)**

- **[Installation Guide](https://hass-energy.github.io/hafo/user-guide/installation/)** - Get started with HAFO
- **[Configuration Guide](https://hass-energy.github.io/hafo/user-guide/configuration/)** - Set up your forecasters
- **[Forecasters](https://hass-energy.github.io/hafo/user-guide/forecasters/)** - Available forecasting engines
- **[Developer Guide](https://hass-energy.github.io/hafo/developer-guide/)** - Contribute to HAFO

## ✨ Features

- **Multiple Forecasting Engines**: Choose the best algorithm for your data
- **Helper-based Design**: Easy to add and configure via the UI
- **HAEO Compatible**: Output format matches HAEO for seamless integration
- **Recorder Integration**: Leverage Home Assistant's built-in statistics
- **Extensible Architecture**: Add new forecasting engines easily

## 📦 Installation

### HACS Installation (Recommended)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=hass-energy&repository=hafo&category=integration)

1. Open HACS in your Home Assistant instance
2. Click on "Integrations"
3. Click the three dots in the top right corner
4. Select "Custom repositories"
5. Add this repository URL: `https://github.com/hass-energy/hafo`
6. Select "Integration" as the category
7. Click "Add"
8. Search for "HAFO" and click "Download"
9. Restart Home Assistant

### Manual Installation

1. Download the latest release from the [releases page](https://github.com/hass-energy/hafo/releases)
2. Extract the `hafo` folder to your `custom_components` directory
3. Restart Home Assistant

## 🔮 Forecasting Engines

### Historical Shift

Projects past patterns into the future by shifting historical data forward.
Best for data with repeating patterns (daily, weekly cycles).

- Fetches hourly statistics from the recorder
- Shifts data forward by configurable number of days

### Typical Week

Averages what usually happens at each hour of the day, counting recent days and days of the same kind most.
Best for anything with a daily rhythm.

### Regression

Learns the effect of the time of day and of inputs such as the outdoor temperature, and adds them up.
Best when something with a forecast drives the output.

### Chronos-3

Uses what a model from Amazon has learned from many thousands of other series.
The most accurate on most sensors, and downloads 93 MB once.

### Boosted Trees

Learns steps and combinations of the time and the inputs, with many small decision trees.
Worth trying when an effect starts suddenly, or depends on two things at once.

### Similar Days

Finds the past days whose inputs were most like those of the coming day, and averages them.
Easy to explain, and works from ten days of history.

_More forecasting engines coming soon!_

## 🎯 How It Works

HAFO creates forecast helper sensors that:

1. **Load Data**: Retrieves data from the configured source
2. **Apply Forecaster**: Runs the selected forecasting engine
3. **Generate Output**: Creates forecast points in HAEO-compatible format
4. **Update Regularly**: Refreshes the forecast hourly

### Example Use Cases

- **Load Forecasting**: Predict home power consumption from historical patterns
- **Temperature Patterns**: Forecast indoor temperatures based on past data
- **Usage Prediction**: Estimate resource usage (water, gas) from history
- **Integration with [HAEO](https://github.com/hass-energy/haeo)**: Provide load forecasts for energy optimization

### Using with HAEO

HAFO is designed to work seamlessly with [HAEO (Home Assistant Energy Optimizer)](https://github.com/hass-energy/haeo).
Use HAFO to generate load forecasts, then configure HAEO to use those forecasts for optimal energy management:

1. Create a HAFO forecast helper for your load sensor
2. Configure HAEO to use the HAFO sensor as its load forecast source
3. HAEO will use the forecast to optimize battery charging, grid import/export, and more

See the [HAEO documentation](https://haeo.io/) for details on energy optimization.

## ⚙️ Configuration

### Creating a Forecast Helper

1. Go to **Settings** → **Devices & Services** → **Helpers**
2. Click **Create Helper**
3. Search for **Forecast** and select it
4. Configure your forecast helper:
    - **Outputs**: The sensors to forecast, or equations of several, such as the house's load minus the air conditioner
    - **Inputs**: What helps to explain the outputs, for engines that learn from it
    - **History Days** or **Forecast Days**: How many of the past days to repeat, or how many days ahead to forecast

## 📊 Forecast Data Format

The sensor provides forecast data in HAEO-compatible format:

```yaml
state: 2.5 # Current/nearest forecast value
attributes:
  output: sensor.home_power
  history_days: 7
  last_forecast_update: '2025-01-15T10:00:00+00:00'
  forecast:
    - time: '2025-01-15T10:00:00+00:00'
      value: 2.5
      p10: 1.9 # Lower than this 1 time in 10
      p50: 2.6
      p90: 3.4 # Lower than this 9 times in 10
    - time: '2025-01-15T11:00:00+00:00'
      value: 3.1
      p10: 2.2
      p50: 3.1
      p90: 4.5
    # ... more forecast points
```

## 🤝 Contributing

Contributions are welcome! Please see [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
