import { useState } from "preact/hooks";
import type { JSX } from "preact";

import { entitiesIn, withNames } from "./equation";
import { edited, EquationList } from "./EquationList";
import { Field } from "./Field";
import type { FieldContext } from "./selector-element";
import { SeriesGraph } from "./SeriesGraph";
import { hasForecast, knowledgeOf, useInputPreview, useStatistics } from "./sources";
import type { Input, InputsSelectorConfig, SelectorHass } from "./types";
import type { Offer } from "./use-entity-list";

const isBlank = (equation: string): boolean => equation === "";
const isEmpty = (input: Input): boolean => input.length === 0;

/** The equations of an input, by which box they are in. */
interface Slots {
  past: string[];
  next: string[];
}
type Slot = keyof Slots;

const joined = ({ past, next }: Slots): Input => [...new Set([...past, ...next])].filter((item) => !isBlank(item));

/**
 * Return which box each equation goes in, without changing which of them counts first for any time.
 *
 * A sensor of its own comes first, also when it has a forecast.
 */
function slotsOf(hass: SelectorHass | null, input: Input, forecastAttributes: string[]): Slots {
  const slots: Slots = { past: [], next: [] };
  input.forEach((equation, position) => {
    const entities = entitiesIn(equation);
    const isWeather = entities.some((id) => id.startsWith("weather."));
    const isForecast = entities.length > 0 && entities.every((id) => hasForecast(hass, id, forecastAttributes));
    const isNext = isWeather || (isForecast && position > 0) || slots.next.some((other) => !other.includes("weather."));
    slots[isNext ? "next" : "past"].push(equation);
  });
  return slots;
}

interface InputCardProps {
  context: FieldContext<InputsSelectorConfig, Input[]>;
  name: string;
  input: Input;
  statistics: ReadonlySet<string> | null;
  onChange: (input: Input) => void;
  onRemove: () => void;
}

/** What one input was next to what it is going to be, and what the two add up to. */
function InputCard({ context, name, input, statistics, onChange, onRemove }: InputCardProps): JSX.Element {
  const { config, hass, disabled, t } = context;
  // An equation stays in the box it is typed in, whatever it turns out to know
  const [typed, setTyped] = useState<{ input: Input; slots: Slots } | null>(null);
  const isTyped = typed !== null && typed.input.join("\n") === input.join("\n");
  const slots = isTyped ? typed.slots : slotsOf(hass, input, config.forecast_attributes);

  const knows = (equation: string): ReturnType<typeof knowledgeOf> =>
    knowledgeOf(hass, equation, statistics, config.forecast_attributes);
  const written = input.filter((equation) => knows(equation) !== null);
  const isMeasured = (equation: string): boolean => knows(equation)?.history === true;
  const hasHistory = written.some(isMeasured);
  const preview = useInputPreview(hass, written, hasHistory);

  const change = (slot: Slot, equations: string[]): Input => {
    const next = { ...slots, [slot]: equations };
    setTyped({ input: joined(next), slots: next });
    return joined(next);
  };

  /** Return how much of the hours ahead an equation tells, or "" while that isn't known. */
  const used = (equation: string): string => {
    // An answer from before this was added doesn't tell
    if (preview?.input.includes(equation) !== true) {
      return "";
    }
    const hours = preview.sources.filter((source) => source === equation).length;
    return t("inputs.options.used", { hours: String(hours), total: String(preview.sources.length) });
  };
  const about: Record<Slot, (equation: string) => string> = {
    past: (equation) => (knows(equation)?.history === false ? t("inputs.options.no_history") : ""),
    next: (equation) => {
      const isUsed = preview?.sources.includes(equation) === true;
      return isUsed || knows(equation)?.forecast !== false ? used(equation) : t("inputs.options.no_forecast");
    },
  };

  // What is in the other box, and knows about this time as well
  const also: Record<Slot, string[]> = {
    past: slots.past.some(isMeasured) ? [] : slots.next.filter(isMeasured).slice(0, 1),
    next: slots.past.filter((equation) => preview?.sources.includes(equation) === true),
  };
  const offers: Record<Slot, Offer> = {
    past: {
      placeholder: t("inputs.options.choose"),
      accepts: (id) => statistics?.has(id) ?? true,
      noMatches: t("inputs.options.no_past_matches"),
    },
    next: {
      placeholder: t("inputs.options.usual"),
      accepts: (id) => hasForecast(hass, id, config.forecast_attributes),
      noMatches: t("inputs.options.no_next_matches"),
    },
  };

  const box = (slot: Slot): JSX.Element => {
    const label = t(`inputs.options.${slot}_box`, { name });
    return (
      <div class="slot">
        <div class="label" aria-hidden="true">
          {t(`inputs.options.${slot}`)}
        </div>
        {also[slot].map((equation) => (
          <div key={equation} class="note">
            {[withNames(hass, equation), slot === "next" && used(equation)].filter(Boolean).join(" · ")}
          </div>
        ))}
        <EquationList
          hass={hass}
          equations={slots[slot]}
          domains={config.domains}
          labelOf={(position) =>
            position === 0 ? label : t("inputs.options.source", { name: label, number: String(position + 1) })
          }
          disabled={disabled}
          t={t}
          onEdit={(position, equation) => onChange(change(slot, edited(slots[slot], position, equation, isBlank)))}
          onRemove={(position) => {
            const left = change(
              slot,
              slots[slot].filter((_, other) => other !== position)
            );
            if (left.length > 0) {
              onChange(left);
            } else {
              onRemove();
            }
          }}
          about={about[slot]}
          offer={offers[slot]}
          addLabel={t("inputs.options.add", { name: label })}
          // The history of a forecast sensor is seldom that of the real thing, so the past still asks for a sensor
          isFilled={slots[slot].length > 0 || (slot === "next" && also.next.length > 0)}
        />
      </div>
    );
  };

  return (
    <li class="input" role="group" aria-label={name}>
      <div class="slots">
        {box("past")}
        {box("next")}
      </div>
      {hasHistory && preview !== null && <SeriesGraph hass={hass} name={name} preview={preview} t={t} />}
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
