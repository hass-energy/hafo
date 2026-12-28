import { mdiClose, mdiPlus } from "@mdi/js";
import { useEffect, useRef, useState } from "preact/hooks";
import type { ComponentChildren, JSX } from "preact";

import { withNames } from "./equation";
import { EquationBox } from "./EquationBox";
import { Icon } from "./icons";
import type { Translate } from "./i18n";
import type { SelectorHass } from "./types";
import type { Offer } from "./use-entity-list";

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
  /** What the boxes offer, or every entity of the domains when left out. */
  offer?: Offer;
  /** The name of a button that takes the place of the empty box while there is something. */
  addLabel?: string;
  /** Whether there is something without any equation. */
  isFilled?: boolean;
}

/** Boxes for equations of entities, with an empty box below them that adds one. */
export function EquationList(props: EquationListProps): JSX.Element {
  const { hass, equations, domains, labelOf, disabled, t, onEdit, onRemove, about, below, offer } = props;
  const { addLabel, isFilled = equations.length > 0 } = props;
  const list = useRef<HTMLUListElement>(null);
  const [isAdding, setIsAdding] = useState(false);
  const hasEmptyBox = addLabel === undefined || !isFilled || isAdding;

  const focus = (position: number): void =>
    list.current?.children[position]?.querySelector<HTMLElement>("input, button")?.focus();

  const edit = (position: number, equation: string): void => {
    // Emptying the last box leaves it there to type in
    setIsAdding(equation === "" && position >= equations.length - 1);
    onEdit(position, equation);
  };

  const remove = (position: number): void => {
    onRemove(position);
    // The boxes after it move up by one, so its box becomes the next one's
    focus(position);
  };

  useEffect(() => {
    if (isAdding) {
      focus(equations.length);
    }
  }, [isAdding]);

  return (
    <ul class="equations" ref={list}>
      {[...equations, ""].map((equation, position) => (
        // The equation changes as it is typed, and has nothing else to know it by
        <li key={position}>
          {position < equations.length || hasEmptyBox ? (
            <div class="equation-row">
              <EquationBox
                hass={hass}
                value={equation}
                domains={domains}
                label={labelOf(position)}
                disabled={disabled}
                offer={offer}
                t={t}
                onChange={(next) => edit(position, next)}
              />
              {position < equations.length && (
                <button
                  type="button"
                  class="round"
                  disabled={disabled}
                  aria-label={t("equations.options.remove", { name: withNames(hass, equation) })}
                  onClick={() => remove(position)}
                >
                  <Icon path={mdiClose} />
                </button>
              )}
            </div>
          ) : (
            <button
              type="button"
              class="round"
              disabled={disabled}
              aria-label={addLabel}
              title={addLabel}
              onClick={() => setIsAdding(true)}
            >
              <Icon path={mdiPlus} />
            </button>
          )}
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
