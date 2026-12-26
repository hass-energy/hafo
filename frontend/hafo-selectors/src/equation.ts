import { describeEntity, isKnown } from "./search";
import type { SelectorHass } from "./types";

const ENTITY = /weather\.[a-z0-9_]+\.[a-z_]+|[a-z][a-z0-9_]*\.[a-z0-9_]+/g;
const SYMBOLS = /[-+*/()]/;
const NUMBER = /^[\d.]+$/;

/** The part of an equation between two symbols. */
export interface Term {
  text: string;
  start: number;
  end: number;
}

/** Return the term at a position in an equation, without the spaces around it. */
export function termAt(equation: string, position: number): Term {
  let start = position;
  while (start > 0 && !SYMBOLS.test(equation.charAt(start - 1))) {
    start -= 1;
  }
  let end = position;
  while (end < equation.length && !SYMBOLS.test(equation.charAt(end))) {
    end += 1;
  }
  const term = equation.slice(start, end);
  const text = term.trim();
  start += term.length - term.trimStart().length;
  return { text, start: text === "" ? position : start, end: text === "" ? position : start + text.length };
}

/** Return whether a term is still being searched for, as a number and the ID of an entity there is are not. */
export function isSearch(hass: SelectorHass | null, term: Term): boolean {
  return term.text !== "" && !NUMBER.test(term.text) && !isKnown(hass, term.text);
}

/** Return the IDs of the entities in an equation. */
export function entitiesIn(equation: string): string[] {
  return equation.match(ENTITY) ?? [];
}

/** Return an equation as it is read: with names in place of entity IDs, and typographic symbols. */
export function withNames(hass: SelectorHass | null, equation: string): string {
  // Names can hold the same symbols, so only the text between the entities is changed
  const entities = entitiesIn(equation);
  return equation
    .split(ENTITY)
    .map((between, index) => {
      const entityId = entities[index];
      const symbols = between.replaceAll("-", "\u2212").replaceAll("*", "×").replaceAll("/", "÷");
      return symbols + (entityId === undefined ? "" : describeEntity(hass, entityId).name);
    })
    .join("")
    .trim();
}
