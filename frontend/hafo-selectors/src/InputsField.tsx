import type { JSX } from "preact";

import { withNames } from "./equation";
import { edited, EquationList } from "./EquationList";
import { Field } from "./Field";
import type { FieldContext } from "./selector-element";
import type { Input, InputsSelectorConfig } from "./types";

const isEmpty = ({ equation, forecasts }: Input): boolean => equation === "" && forecasts.length === 0;

/** A list of equations of entities, each with a list of equations that forecast it below. */
export function InputsField(context: FieldContext<InputsSelectorConfig, Input[]>): JSX.Element {
  const { config, value: inputs = [], hass, label, helper, required, disabled, t, onChange } = context;

  const change = (position: number, changes: Partial<Input>): void => {
    const input = { equation: "", forecasts: [], ...inputs[position], ...changes };
    onChange(edited(inputs, position, input, isEmpty));
  };

  const forecastsOf = (position: number, { equation, forecasts }: Input): JSX.Element => {
    const title = t("inputs.options.forecast", { name: withNames(hass, equation) });
    return (
      <div class="nested" role="group" aria-label={title}>
        <div class="label" aria-hidden="true">
          {title}
        </div>
        <EquationList
          hass={hass}
          equations={forecasts}
          domains={config.forecast_domains}
          label={title}
          disabled={disabled}
          t={t}
          onEdit={(index, forecast) =>
            change(position, { forecasts: edited(forecasts, index, forecast, (item) => item === "") })
          }
          onRemove={(index) => change(position, { forecasts: forecasts.filter((_, other) => other !== index) })}
        />
      </div>
    );
  };

  return (
    <Field label={label} helper={helper} required={required} disabled={disabled}>
      <EquationList
        hass={hass}
        equations={inputs.map(({ equation }) => equation)}
        domains={config.domains}
        label={label}
        disabled={disabled}
        t={t}
        onEdit={(position, equation) => change(position, { equation })}
        onRemove={(position) => onChange(inputs.filter((_, index) => index !== position))}
        below={(position) => {
          const input = inputs[position];
          return input && forecastsOf(position, input);
        }}
      />
    </Field>
  );
}
