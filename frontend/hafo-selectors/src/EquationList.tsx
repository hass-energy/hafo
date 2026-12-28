import { mdiClose } from "@mdi/js";
import { useRef } from "preact/hooks";
import type { ComponentChildren, JSX } from "preact";

import { withNames } from "./equation";
import { EquationBox } from "./EquationBox";
import { Icon } from "./icons";
import type { Translate } from "./i18n";
import type { SelectorHass } from "./types";

export interface EquationListProps {
  hass: SelectorHass | null;
  equations: string[];
  domains: string[];
  /** Return the name of the box at a position. */
  labelOf: (position: number) => string;
  disabled: boolean;
  t: Translate;
  onEdit: (position: number, equation: string) => void;
  onRemove: (position: number) => void;
  /** Return what to say about an equation, besides its names. */
  about?: (equation: string) => string;
  /** Return what goes below an equation. */
  below?: (equation: string, name: string) => ComponentChildren;
  /** What goes above the empty box. */
  hint?: ComponentChildren;
}

/** Boxes for equations of entities, with an empty box below them that adds one. */
export function EquationList(props: EquationListProps): JSX.Element {
  const { hass, equations, domains, labelOf, disabled, t, onEdit, onRemove, about, below, hint } = props;
  const list = useRef<HTMLUListElement>(null);

  const remove = (position: number): void => {
    onRemove(position);
    // The boxes after it move up by one, so its box becomes the next one's
    list.current?.children[position]?.querySelector("input")?.focus();
  };

  return (
    <ul class="equations" ref={list}>
      {[...equations, ""].map((equation, position) => (
        // The equation changes as it is typed, and has nothing else to know it by
        <li key={position}>
          {position === equations.length && hint}
          <div class="equation-row">
            <EquationBox
              hass={hass}
              value={equation}
              domains={domains}
              label={labelOf(position)}
              disabled={disabled}
              t={t}
              onChange={(next) => onEdit(position, next)}
            />
            {position < equations.length && (
              <button
                type="button"
                class="remove"
                disabled={disabled}
                aria-label={t("equations.options.remove", { name: withNames(hass, equation) })}
                onClick={() => remove(position)}
              >
                <Icon path={mdiClose} />
              </button>
            )}
          </div>
          <div class="note">{[withNames(hass, equation), about?.(equation)].filter(Boolean).join(" · ")}</div>
          {position < equations.length && below?.(equation, labelOf(position))}
        </li>
      ))}
    </ul>
  );
}

/** Return a list with one of its items replaced or added, without the empty ones at its end. */
export function edited<Item>(items: Item[], position: number, item: Item, isEmpty: (item: Item) => boolean): Item[] {
  const next = [...items];
  next[position] = item;
  // The empty box is not part of the value, so emptying the last one leaves only one
  while (next.length > 0 && isEmpty(next[next.length - 1] as Item)) {
    next.pop();
  }
  return next;
}
