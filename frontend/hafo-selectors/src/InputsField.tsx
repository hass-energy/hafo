import type { JSX } from "preact";

import { edited, EquationList } from "./EquationList";
import { Field } from "./Field";
import type { StringKey } from "./i18n";
import type { FieldContext } from "./selector-element";
import { SeriesGraph } from "./SeriesGraph";
import { knowledgeOf, useInputPreview, useStatistics } from "./sources";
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

interface InputCardProps {
  context: FieldContext<InputsSelectorConfig, Input[]>;
  name: string;
  input: Input;
  statistics: ReadonlySet<string> | null;
  onChange: (input: Input) => void;
  onRemove: () => void;
}

/** Everything that knows about one input, and what that adds up to. */
function InputCard({ context, name, input, statistics, onChange, onRemove }: InputCardProps): JSX.Element {
  const { config, hass, disabled, t } = context;
  const found = input.map((equation) => knowledgeOf(hass, equation, statistics, config.forecast_attributes));
  const known = found.filter((item) => item !== null);
  // An equation that is still being typed doesn't count yet, but keeps its place
  const usable = input.map((equation, index) => (found[index] ? equation : ""));
  const preview = useInputPreview(
    hass,
    usable,
    known.some(({ history }) => history)
  );

  const about = (equation: string): string => {
    const knowledge = found[input.indexOf(equation)];
    if (!knowledge) {
      return "";
    }
    const hours = preview?.sources.filter((source) => source === equation).length ?? 0;
    // An answer from before this was added doesn't tell
    const used =
      preview && preview.input.includes(equation) && (knowledge.forecast || hours > 0)
        ? t("inputs.options.used", { hours: String(hours), total: String(preview.sources.length) })
        : "";
    return [t(describe(knowledge)), used].filter(Boolean).join(", ");
  };

  return (
    <li class="input" role="group" aria-label={name}>
      <EquationList
        hass={hass}
        equations={input}
        domains={config.domains}
        labelOf={(index) => (index === 0 ? name : t("inputs.options.source", { name, number: String(index + 1) }))}
        disabled={disabled}
        t={t}
        onEdit={(index, equation) => onChange(edited(input, index, equation, isBlank))}
        onRemove={(index) => {
          const next = input.filter((_, other) => other !== index);
          if (next.length > 0) {
            onChange(next);
          } else {
            onRemove();
          }
        }}
        about={about}
        hint={input.length > 0 && <div class="note hint">{t(missing(known))}</div>}
      />
      {known.some(({ history }) => history) && preview !== null && (
        <SeriesGraph hass={hass} name={name} preview={preview} t={t} />
      )}
    </li>
  );
}

/** A list of inputs, each a list of equations for the same thing. */
export function InputsField(context: FieldContext<InputsSelectorConfig, Input[]>): JSX.Element {
  const { value: inputs = [], hass, label, helper, required, disabled, onChange } = context;
  const statistics = useStatistics(hass);
  return (
    <Field label={label} helper={helper} required={required} disabled={disabled}>
      <ul class="inputs">
        {[...inputs, []].map((input, position) => (
          // An input changes as it is typed, and has nothing else to know it by
          <InputCard
            key={position}
            context={context}
            name={`${label} ${position + 1}`}
            input={input}
            statistics={statistics}
            onChange={(next) => onChange(edited(inputs, position, next, isEmpty))}
            onRemove={() => onChange(inputs.filter((_, other) => other !== position))}
          />
        ))}
      </ul>
    </Field>
  );
}
