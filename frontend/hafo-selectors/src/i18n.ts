import strings from "../strings.json";
import type { SelectorHass } from "./types";

type Section = typeof strings;

/** A selector string's key, such as `equations.options.remove`. */
export type StringKey = {
  [Name in keyof Section]: `${Name}.options.${Extract<keyof Section[Name]["options"], string>}`;
}[keyof Section];

/** Look up a selector string by its key, filling in the placeholders it takes. */
export type Translate = (key: StringKey, values?: Record<string, string>) => string;

/** Where the integration's selector strings live in Home Assistant's translations. */
const TRANSLATION_PREFIX = "component.hafo.selector.";

const ENGLISH: ReadonlyMap<string, string> = new Map(
  Object.entries(strings).flatMap(([section, { options }]) =>
    Object.entries(options).map(([key, text]): [string, string] => [`${section}.options.${key}`, text])
  )
);

/** Return Home Assistant's translation of a key below the integration's selectors, or "" when it has none. */
function localized(hass: SelectorHass | null, key: string, values?: Record<string, string>): string {
  const fullKey = `${TRANSLATION_PREFIX}${key}`;
  const text = hass?.localize(fullKey, values) ?? "";
  return text === fullKey ? "" : text;
}

/** Return a selector string in the user's language, or in English when it has no translation. */
export function translate(hass: SelectorHass | null, key: StringKey, values: Record<string, string> = {}): string {
  const text = localized(hass, key, values);
  if (text !== "") {
    return text;
  }
  return (ENGLISH.get(key) ?? key).replace(/\{(\w+)\}/g, (placeholder, name: string) => values[name] ?? placeholder);
}
