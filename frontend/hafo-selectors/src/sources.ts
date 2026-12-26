import { useEffect, useState } from "preact/hooks";

import { entitiesIn } from "./equation";
import { isKnown } from "./search";
import type { SelectorHass } from "./types";

/** Whether an equation tells what something was, and what it is going to be. */
export interface Knowledge {
  history: boolean;
  forecast: boolean;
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

function hasForecast(hass: SelectorHass, id: string, attributes: string[]): boolean {
  const [domain, name, value] = id.split(".");
  const found = hass.states[`${domain}.${name}`]?.attributes ?? {};
  return value === undefined
    ? attributes.some((attribute) => attribute in found)
    : (Number(found["supported_features"]) & FORECAST_HOURLY) !== 0;
}

/** Return what an equation tells, or null while that isn't clear, as with an entity that is still being typed. */
export function knowledgeOf(
  hass: SelectorHass | null,
  equation: string,
  statistics: ReadonlySet<string> | null,
  forecastAttributes: string[]
): Knowledge | null {
  const entities = entitiesIn(equation);
  if (hass === null || statistics === null || entities.length === 0 || !entities.every((id) => isKnown(hass, id))) {
    return null;
  }
  return {
    history: entities.every((id) => statistics.has(id)),
    forecast: entities.every((id) => hasForecast(hass, id, forecastAttributes)),
  };
}
