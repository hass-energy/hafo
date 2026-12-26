import type { JSX } from "preact";

import { edited, EquationList } from "./EquationList";
import { Field } from "./Field";
import type { StringKey } from "./i18n";
import type { FieldContext } from "./selector-element";
import { knowledgeOf, useStatistics } from "./sources";
import type { Knowledge } from "./sources";
import type { Input, InputsSelectorConfig } from "./types";

const isBlank = (equation: string): boolean => equation === "";
const isEmpty = (input: Input): boolean => input.length === 0;

/** Return the words for what an equation tells. */
function describe({ history, forecast }: Knowledge): StringKey {
  if (history) {
    return forecast ? "inputs.options.both" : "inputs.options.history";
  }
  return forecast ? "inputs.options.forecast" : "inputs.options.neither";
}

/** Return the words for what is best added to an input, given what its equations tell so far. */
function missing(known: Knowledge[]): StringKey {
  if (known.length > 0 && !known.some(({ history }) => history)) {
    return "inputs.options.add_history";
  }
  return known.some(({ forecast }) => forecast) ? "inputs.options.add_any" : "inputs.options.add_forecast";
}

/** A list of inputs, each a list of equations for the same thing. */
export function InputsField(context: FieldContext<InputsSelectorConfig, Input[]>): JSX.Element {
  const { config, value: inputs = [], hass, label, helper, required, disabled, t, onChange } = context;
  const statistics = useStatistics(hass);
  const knowledge = (equation: string): Knowledge | null =>
    knowledgeOf(hass, equation, statistics, config.forecast_attributes);

  return (
    <Field label={label} helper={helper} required={required} disabled={disabled}>
      <ul class="inputs">
        {[...inputs, []].map((input, position) => {
          const name = `${label} ${position + 1}`;
          const known = input.map(knowledge).filter((item) => item !== null);
          const change = (next: Input): void => onChange(edited(inputs, position, next, isEmpty));
          return (
            // An input changes as it is typed, and has nothing else to know it by
            <li key={position} class="input" role="group" aria-label={name}>
              <EquationList
                hass={hass}
                equations={input}
                domains={config.domains}
                labelOf={(index) =>
                  index === 0 ? name : t("inputs.options.source", { name, number: String(index + 1) })
                }
                disabled={disabled}
                t={t}
                onEdit={(index, equation) => change(edited(input, index, equation, isBlank))}
                onRemove={(index) => {
                  const next = input.filter((_, other) => other !== index);
                  if (next.length > 0) {
                    change(next);
                  } else {
                    onChange(inputs.filter((_, other) => other !== position));
                  }
                }}
                about={(equation) => {
                  const found = knowledge(equation);
                  return found === null ? "" : t(describe(found));
                }}
                hint={input.length > 0 && <div class="note hint">{t(missing(known))}</div>}
              />
            </li>
          );
        })}
      </ul>
    </Field>
  );
}
