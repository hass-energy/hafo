---
name: manifest
description: Home Assistant manifest requirements for custom_components/hafo/manifest.json and hacs.json — required fields, key order, config_flow, iot_class, dependencies and after_dependencies, requirements, and HACS compatibility. Use when editing manifest.json or hacs.json, or changing integration metadata, requirements, dependencies, or version.
---

# Manifest requirements

[`custom_components/hafo/manifest.json`](../../../custom_components/hafo/manifest.json) defines integration metadata for Home Assistant.
Read it before changing it, and run hassfest afterwards as the `lint` skill describes.
Hassfest requires `domain` and `name` first and the remaining keys in alphabetical order.

## Required fields

All integrations must include:

- **domain**: Integration domain name (lowercase, underscores only)
- **name**: Human-readable display name
- **codeowners**: GitHub usernames with `@` prefix for notification
- **integration_type**: `helper`, which puts HAFO in the list of helpers
- **documentation**: URL to documentation
- **requirements**: Python package dependencies with version constraints
- **version**: The release version, which must equal `version` in `pyproject.toml`; change it only through the `update-version` skill

## Config flow

Set `config_flow: true` when the integration has UI-based configuration.
This enables the integration to appear in the "Create helper" dialog.

## IoT class

HAFO is `calculated`, as it works everything out from what Home Assistant already has.

## Dependencies

`dependencies` lists integrations that must be set up before HAFO; use an empty array if there are none.
`after_dependencies` lists integrations HAFO uses when present and must load after, without requiring them.
Add an integration there when HAFO starts importing from it.

## Requirements

Home Assistant OS installs requirements from wheels, and can't compile one.
Check that a package has a wheel for musl Linux on both `x86_64` and `aarch64` before adding it.
NumPy is the only requirement, so prefer writing something small with it over adding a package.

## HACS compatibility

For HACS distribution:

- Version field must be present
- Requirements must use valid PyPI package names
- `hacs.json` `homeassistant` is the minimum Home Assistant version and must equal the `homeassistant>=` pin in `pyproject.toml`; the version gate checks this
- Documentation URL must be accessible
- Issue tracker URL is recommended
