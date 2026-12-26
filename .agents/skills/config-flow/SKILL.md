---
name: config-flow
description: The setup and options form of a forecast helper — config_flow.py, its schema and validation, config entry versions and migrations, and HAFO's own form elements, whose selectors are in frontend.py and whose Preact and TypeScript source is in frontend/hafo-selectors/. Use when changing what the form asks, how settings are stored or checked, an error the form shows, or how the boxes for inputs and outputs look or work.
---

# Setup form development

## The flow

`HafoConfigFlow` starts with a menu of the forecasters, and goes on to one form for the settings of the chosen one.
`HafoOptionsFlow` starts with a choice between the two: the same form for the current forecaster, or the same menu to change to another one.

- `_schema()` builds the form of any forecaster from its class attributes, for both flows. Don't write a step for one forecaster.
- A setting that several forecasters can have is a field in `_schema()`. One that only some have in the Advanced section is in `_advanced()`.
- Settings that most people can leave alone go in the Advanced section, with a default that suits most sensors.

## Let the structure explain

The steps, the order of the fields, the labels and the defaults have to make the form clear, not text.

- A field has a label that says what it is, and at most one short line below it. Many need none.
- Explanations, examples and exceptions go in the documentation, which the help button of the form leads to.
- When somebody gets lost, change the structure: split a step, rename a label, show a field where it is looked for. Don't add a sentence that explains it.

## Validation

`_async_check()` tries the settings the way a forecast would, so a form that is accepted leads to a forecast.
Anything that can be wrong is a `Reason` in [`errors.py`](../../../custom_components/hafo/errors.py), which the coordinator raises for the same problem later on.
The form shows it through the error `equation`, whose text is the message of that reason.

Because the form has checked the settings, the rest of HAFO can assume that they are complete and well-formed.

## Stored settings

- `entry.data` has what a forecast was created with, and `entry.options` what it was changed to. Read `{**entry.data, **entry.options}`.
- A forecast that was changed to another forecaster keeps the inputs and days that only the former one has. `settings_in_use()` leaves them out, so forecast and compare with what it returns.
- Changing the shape of settings that a release has saved needs a higher `VERSION`, and a step in `async_migrate_entry()` that keeps the sensors and their entity IDs.
- `OptionsFlowWithReload` starts a forecast again after a change, also one that couldn't start. Don't add an update listener, which only a forecast that did start has.
- Settings that were only ever on `main` need no migration. Look at the last release to tell.

## Form elements

The boxes for equations and inputs are HAFO's own.
Each has a `Selector` in [`frontend.py`](../../../custom_components/hafo/frontend.py), and Home Assistant shows the selector type `X` with the element `ha-selector-X`, which the bundle registers.
Prefer a selector of Home Assistant when it can do the job.

- The source is in `frontend/hafo-selectors/src/`, in Preact and TypeScript.
- The bundle in `custom_components/hafo/www/` is built from it and committed. Never edit it by hand.
    `uv run check bundle` builds it, and fails when that changed it.
- The selector's `__call__` returns the value as it is stored, so the flow saves what it receives.
- What a user submits can still be wrong. The flow checks it, not the element.
- The elements ask Home Assistant for what they show. `preview.py` answers for the graph of an input, through the same code as a forecast, so that the two can't differ.
- A page picks up new elements only when it loads, which is why the form asks for a reload the first time.
- Use the colors of Home Assistant's theme, and check light and dark mode and the width of a phone.

## After a change

Run the walkthroughs with `uv run check guide`, as they use the form in a real browser.
When it changes what a user has to understand, run the usability benchmark; see the `testing` skill.
