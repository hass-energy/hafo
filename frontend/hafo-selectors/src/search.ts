import type { SelectorHass } from "./types";

/** An entity the user can pick, with what they recognize it by. */
export interface EntityOption {
  entityId: string;
  name: string;
}

const WEATHER = "weather";
/** What a weather entity can forecast, which is offered when it also has it for now. */
const WEATHER_VALUES = [
  "temperature",
  "apparent_temperature",
  "dew_point",
  "humidity",
  "cloud_coverage",
  "uv_index",
  "wind_speed",
  "wind_gust_speed",
  "pressure",
];
/** What a weather entity can only forecast. */
const WEATHER_ONLY_FORECAST = ["precipitation", "precipitation_probability"];

/** Return what a value of a weather entity is called. */
function weatherValueName(hass: SelectorHass, value: string): string {
  const key = `component.weather.entity_component._.state_attributes.${value}.name`;
  const name = hass.localize(key);
  return name === "" || name === key ? value.replaceAll("_", " ") : name.toLowerCase();
}

/** Return the IDs that stand for an entity in an equation: its own, or one for each value a weather entity forecasts. */
function idsOf(hass: SelectorHass, entityId: string): string[] {
  if (domainOf(entityId) !== WEATHER) {
    return [entityId];
  }
  const attributes = hass.states[entityId]?.attributes ?? {};
  return [...WEATHER_VALUES.filter((value) => value in attributes), ...WEATHER_ONLY_FORECAST].map(
    (value) => `${entityId}.${value}`
  );
}

/** Return whether an ID stands for an entity that there is, and is complete. */
export function isKnown(hass: SelectorHass | null, id: string): boolean {
  const [domain, name, value] = id.split(".");
  const isComplete =
    domain === WEATHER ? [...WEATHER_VALUES, ...WEATHER_ONLY_FORECAST].includes(value ?? "") : value === undefined;
  return isComplete && `${domain}.${name}` in (hass?.states ?? {});
}

/** Describe an entity by its friendly name, or by its ID when it has none. */
export function describeEntity(hass: SelectorHass | null, entityId: string): EntityOption {
  const [domain, id, value] = entityId.split(".");
  const name = hass?.states[`${domain}.${id}`]?.attributes["friendly_name"];
  if (hass === null || typeof name !== "string" || name === "") {
    return { entityId, name: entityId };
  }
  return { entityId, name: value === undefined ? name : `${name} ${weatherValueName(hass, value)}` };
}

function domainOf(entityId: string): string {
  return entityId.split(".")[0] ?? "";
}

/** Return every entity of some domains, sorted by name. */
export function offeredEntities(hass: SelectorHass | null, domains: string[]): EntityOption[] {
  if (hass === null) {
    return [];
  }
  const collator = new Intl.Collator(hass.language);
  return Object.keys(hass.states)
    .filter((entityId) => domains.includes(domainOf(entityId)))
    .flatMap((entityId) => idsOf(hass, entityId))
    .map((entityId) => describeEntity(hass, entityId))
    .sort((a, b) => collator.compare(a.name, b.name) || collator.compare(a.entityId, b.entityId));
}

/** Keep the options whose name or entity ID contains every word of the query, with the closest names first. */
export function filterOptions(options: EntityOption[], query: string): EntityOption[] {
  const wanted = query.trim().toLowerCase();
  if (wanted === "") {
    return options;
  }
  const words = wanted.split(/\s+/);
  const begins = (option: EntityOption): number =>
    option.name.toLowerCase().startsWith(wanted) || option.entityId.startsWith(wanted) ? 0 : 1;
  return options
    .filter((option) => {
      const haystack = `${option.name} ${option.entityId}`.toLowerCase();
      return words.every((word) => haystack.includes(word));
    })
    .sort((a, b) => begins(a) - begins(b) || a.name.length - b.name.length);
}
