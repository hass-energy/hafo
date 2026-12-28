import { useEffect, useRef, useState } from "preact/hooks";
import type { JSX } from "preact";

import { isSearch, termAt } from "./equation";
import type { Translate } from "./i18n";
import type { SelectorHass } from "./types";
import { useEntityList } from "./use-entity-list";
import type { Offer } from "./use-entity-list";

export interface EquationBoxProps {
  hass: SelectorHass | null;
  value: string;
  domains: string[];
  label: string;
  disabled: boolean;
  /** What to offer, or every entity of the domains when left out. */
  offer?: Offer | undefined;
  t: Translate;
  onChange: (equation: string) => void;
}

/**
 * A text box for an equation of entities.
 *
 * Whatever is typed between two symbols searches the entities, and picking one
 * puts its ID there.
 */
export function EquationBox(props: EquationBoxProps): JSX.Element {
  const { hass, value, domains, label, disabled, t, onChange } = props;
  const {
    offer = {
      placeholder: t("entities.options.search_placeholder"),
      accepts: () => true,
      noMatches: t("entities.options.no_matches"),
    },
  } = props;
  const input = useRef<HTMLInputElement>(null);
  const [position, setPosition] = useState(0);
  // Where the cursor goes once the box shows a picked entity
  const moveTo = useRef<number | null>(null);
  const term = termAt(value, position);

  const list = useEntityList({
    hass,
    domains,
    offer,
    // A finished term isn't searched for, so the list has every entity to replace it with
    query: isSearch(hass, term) ? term.text : "",
    label,
    chosen: term.text,
    t,
    onChoose: ({ entityId }) => {
      moveTo.current = term.start + entityId.length;
      setPosition(moveTo.current);
      onChange(value.slice(0, term.start) + entityId + value.slice(term.end));
    },
  });

  useEffect(() => {
    if (moveTo.current !== null) {
      input.current?.setSelectionRange(moveTo.current, moveTo.current);
      moveTo.current = null;
    }
  });

  /** Follow the cursor, and offer entities where one can go. */
  const follow = (typed: boolean): void => {
    const text = input.current?.value ?? "";
    const at = input.current?.selectionStart ?? text.length;
    setPosition(at);
    const current = termAt(text, at);
    if (isSearch(hass, current)) {
      list.show(typed);
    } else if (current.text === "" && !/\)\s*$/.test(text.slice(0, at))) {
      if (typed) {
        // Nothing is typed to match, so Enter must not pick the first entity
        list.close();
      }
      list.show();
    } else {
      list.close();
    }
  };

  return (
    <div class="combobox">
      <input
        ref={input}
        type="text"
        class="equation"
        aria-label={label}
        autocomplete="off"
        autocapitalize="off"
        spellcheck={false}
        disabled={disabled}
        placeholder={offer.placeholder}
        value={value}
        onFocus={() => follow(false)}
        onClick={() => follow(false)}
        onKeyUp={(event) => {
          if (["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) {
            follow(false);
          }
        }}
        onInput={(event) => {
          onChange(event.currentTarget.value);
          follow(true);
        }}
        {...list.inputProps}
      />
      {list.element}
    </div>
  );
}
