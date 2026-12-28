import { useEffect, useState } from "preact/hooks";

import { entitiesIn } from "./equation";
import { isKnown } from "./search";
import type { Input, SelectorHass } from "./types";

/** Whether an equation tells what something was, and what it is going to be. */
export interface Knowledge {
  history: boolean;
  forecast: boolean;
}

/** The values of an input in the hours around now, null where they are unknown. */
export interface InputPreview {
  /** The equations it was made from. */
  input: Input;
  /** When the first hour starts, in seconds since the epoch. */
  start: number;
  past: (number | null)[];
  ahead: (number | null)[];
  /** The equation that forecasts each hour ahead, or null where the input follows its usual pattern. */
  sources: (string | null)[];
  unit: string | null;
}

/** The bit of a weather entity's features that says it has an hourly forecast. */
const FORECAST_HOURLY = 2;

/** Return the IDs of the entities that have hourly averages in the recorder, or null until they are known. */
export function useStatistics(hass: SelectorHass | null): ReadonlySet<string> | null {
  const [ids, setIds] = useState<ReadonlySet<string> | null>(null);
  const hasHass = hass !== null;
  useEffect(() => {
    hass
      ?.callWS({ type: "recorder/list_statistic_ids", statistic_type: "mean" })
      .then((found) => setIds(new Set((found as { statistic_id: string }[]).map((item) => item.statistic_id))))
      // Without them, the boxes only don't say what an entity has
      .catch(() => undefined);
    // Home Assistant replaces hass on every state change, and the statistics hardly ever change
  }, [hasHass]);
  return ids;
}

/**
 * Return what is known of an input, null when nothing can be shown, or undefined until the first answer.
 *
 * What was shown stays until the next answer, so a graph of it doesn't come and go. It doesn't when it was of another
 * input, which can take the place of one that is removed.
 */
export function useInputPreview(
  hass: SelectorHass | null,
  input: Input,
  isWanted: boolean
): InputPreview | null | undefined {
  const [preview, setPreview] = useState<InputPreview | null | undefined>(undefined);
  useEffect(() => {
    if (!isWanted) {
      setPreview(undefined);
      return undefined;
    }
    let isCurrent = true;
    const show = (found: InputPreview | null): void => {
      if (isCurrent) {
        setPreview(found);
      }
    };
    hass
      ?.callWS({ type: "hafo/preview_input", input })
      .then((found) => show(found === null ? null : { ...(found as Omit<InputPreview, "input">), input }))
      .catch(() => show(null));
    return () => {
      isCurrent = false;
    };
    // Home Assistant replaces hass on every state change, and the values only change each hour
  }, [isWanted, JSON.stringify(input)]);
  const isOfAnother = preview != null && !preview.input.some((equation) => equation !== "" && input.includes(equation));
  return isOfAnother ? undefined : preview;
}

/** Return whether an entity publishes a forecast. */
export function hasForecast(hass: SelectorHass | null, id: string, attributes: string[]): boolean {
  const [domain, name, value] = id.split(".");
  const found = hass?.states[`${domain}.${name}`]?.attributes ?? {};
  return value === undefined
    ? attributes.some((attribute) => attribute in found)
    : (Number(found["supported_features"]) & FORECAST_HOURLY) !== 0;
}

/** Return whether there are entities in an equation, and none that is still being typed. */
export function isWritten(hass: SelectorHass | null, equation: string): boolean {
  const entities = entitiesIn(equation);
  return entities.length > 0 && entities.every((id) => isKnown(hass, id));
}

/** Return what an equation tells, or null while that isn't clear, as with an entity that is still being typed. */
export function knowledgeOf(
  hass: SelectorHass | null,
  equation: string,
  statistics: ReadonlySet<string> | null,
  forecastAttributes: string[]
): Knowledge | null {
  if (hass === null || statistics === null || !isWritten(hass, equation)) {
    return null;
  }
  const entities = entitiesIn(equation);
  return {
    history: entities.every((id) => statistics.has(id)),
    forecast: entities.every((id) => hasForecast(hass, id, forecastAttributes)),
  };
}
