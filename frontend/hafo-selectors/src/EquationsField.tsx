import type { JSX } from "preact";

import { edited, EquationList } from "./EquationList";
import { Field } from "./Field";
import type { FieldContext } from "./selector-element";
import type { EquationsSelectorConfig } from "./types";

const isEmpty = (equation: string): boolean => equation === "";

/** A list of equations of entities. */
export function EquationsField(context: FieldContext<EquationsSelectorConfig, string[]>): JSX.Element {
  const { config, value: equations = [], hass, label, helper, required, disabled, t, onChange } = context;
  return (
    <Field label={label} helper={helper} required={required} disabled={disabled}>
      <EquationList
        hass={hass}
        equations={equations}
        domains={config.domains}
        labelOf={(position) => `${label} ${position + 1}`}
        disabled={disabled}
        t={t}
        onEdit={(position, equation) => onChange(edited(equations, position, equation, isEmpty))}
        onRemove={(position) => onChange(equations.filter((_, index) => index !== position))}
      />
    </Field>
  );
}
