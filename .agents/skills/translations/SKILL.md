---
name: translations
description: User-facing strings in custom_components/hafo/translations/en.json — the setup form's labels, help and errors, the words for each forecaster, the messages of errors, and the texts of HAFO's own form elements, which strings.json has a copy of. Use when adding, renaming, or removing any user-visible string, setting, forecaster, or error, or when a translation test fails.
---

# Translation and user-facing text

HAFO uses `translations/en.json`, as custom integrations do, not the `strings.json` of core integrations.

## Writing style

- **Clarity**: write for people who aren't native English speakers, and who have never used HAFO.
- **Case**: sentence case for labels and messages.
- **Abbreviations**: avoid them.
- **Labels** say what a setting is. Give it a `data_description` only when its label can't, in one short line. The rest goes in the documentation.
- **Errors** say what is wrong in the user's terms, and what to do about it. Name the entity or the setting that it is about.

The usability benchmark shows which words people stumble over; see the `testing` skill.

## Where strings go

- `config.step.user` and `options.step.forecaster`: the menu, with `menu_options` and `menu_option_descriptions` for each forecaster, which has the same words in both
- `config.step.settings` and `options.step.settings`: the form, which has the same words in both
- `options.step.init`: the choice between changing the settings and the forecaster
- `exceptions`: a message for each `Reason` and each `Fault` of an equation. The form shows these too, through the error `equation`.
- `selector`: the choices of the limits, and the texts of HAFO's own form elements

The elements carry a copy of their texts in `frontend/hafo-selectors/strings.json`, for when translations haven't loaded.
Change both, and build the bundle with `uv run check bundle`.

## Checks

`tests/test_translations.py` fails when:

- an error has no message, or a message has no error
- a forecaster has no name or description, or a setting no label
- the first step has no description, which hassfest asks for
- the two flows use different words
- the copy in `strings.json` differs

Delete a string in the same change that stops using it.
Hassfest checks the structure of the file; the `lint` skill shows how to run it.

## Names of sensors

A sensor is named after its output, with the names of its entities, so there is nothing to translate.
