import type { SelectorHass } from "./types";

/** An entity the user can pick, with what they recognize it by. */
export interface EntityOption {
  entityId: string;
  name: string;
}

/** Describe an entity by its friendly name, or by its ID when it has none. */
export function describeEntity(hass: SelectorHass | null, entityId: string): EntityOption {
  const name = hass?.states[entityId]?.attributes["friendly_name"];
  return { entityId, name: typeof name === "string" && name !== "" ? name : entityId };
}

function domainOf(entityId: string): string {
  return entityId.split(".")[0] ?? "";
}

/** Return every entity of some domains, sorted by name. */
export function offeredEntities(hass: SelectorHass | null, domains: string[]): EntityOption[] {
  const collator = new Intl.Collator(hass?.language);
  return Object.keys(hass?.states ?? {})
    .filter((entityId) => domains.includes(domainOf(entityId)))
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
