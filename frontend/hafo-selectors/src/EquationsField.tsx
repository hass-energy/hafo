import type { JSX } from "preact";

import { edited, EquationList } from "./EquationList";
import { Field } from "./Field";
import type { Translate } from "./i18n";
import type { FieldContext } from "./selector-element";
import { SeriesGraph } from "./SeriesGraph";
import { isWritten, useInputPreview } from "./sources";
import type { EquationsSelectorConfig, SelectorHass } from "./types";

const isEmpty = (equation: string): boolean => equation === "";

interface HistoryProps {
  hass: SelectorHass | null;
  name: string;
  equation: string;
  t: Translate;
}

/** What an equation was, which is what the hours ahead are forecast from. */
function History({ hass, name, equation, t }: HistoryProps): JSX.Element | null {
  const isWanted = isWritten(hass, equation);
  const preview = useInputPreview(hass, [equation], isWanted);
  return isWanted && preview !== null ? (
    <SeriesGraph hass={hass} name={name} preview={preview} isToForecast t={t} />
  ) : null;
}

/** A list of equations of entities to forecast, each with its history. */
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
        below={(equation, name) => <History hass={hass} name={name} equation={equation} t={t} />}
      />
    </Field>
  );
}
