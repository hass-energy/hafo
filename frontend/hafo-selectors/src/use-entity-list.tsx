import { useEffect, useMemo, useRef, useState } from "preact/hooks";
import type { JSX } from "preact";

import type { Translate } from "./i18n";
import { filterOptions, offeredEntities } from "./search";
import type { EntityOption } from "./search";
import type { SelectorHass } from "./types";

/** The most matches the list renders; a narrower search shows the rest. */
const MAX_OPTIONS = 100;
/** The active option while none is, so that Enter picks nothing until the user has moved or typed. */
const NO_OPTION = -1;

let idCounter = 0;

/** What a list offers, and what it says about that. */
export interface Offer {
  /** What the box shows while it is empty. */
  placeholder: string;
  /** Return whether to offer an entity. */
  accepts: (entityId: string) => boolean;
  /** What to say when nothing offered matches. */
  noMatches: string;
}

export interface EntityListOptions {
  hass: SelectorHass | null;
  /** Domains of the entities offered. */
  domains: string[];
  offer: Offer;
  /** The words to look for. */
  query: string;
  label: string;
  /** The entity the list opens at. */
  chosen?: string | undefined;
  t: Translate;
  onChoose: (option: EntityOption) => void;
}

export interface EntityList {
  open: boolean;
  /** Open the list, at the first match when the user has typed. */
  show: (typed?: boolean) => void;
  close: () => void;
  /** What the text box the list belongs to needs. */
  inputProps: Pick<
    JSX.IntrinsicElements["input"],
    "role" | "aria-expanded" | "aria-controls" | "aria-autocomplete" | "aria-activedescendant" | "onBlur" | "onKeyDown"
  >;
  element: JSX.Element | null;
}

/**
 * The list of entities below a text box that searches them.
 *
 * The arrow keys move through it, Enter picks, and Escape closes it. The list
 * sits in the flow of the form, so a dialog grows to fit it instead of clipping it.
 */
export function useEntityList(props: EntityListOptions): EntityList {
  const { hass, domains, offer, query, label, chosen, t, onChoose } = props;
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(NO_OPTION);
  const [listId] = useState(() => {
    idCounter += 1;
    return `hafo-entities-${idCounter}`;
  });
  const list = useRef<HTMLUListElement>(null);

  // Sorting is the slow part, and Home Assistant replaces hass on every state change, so the order
  // is kept while the list is open
  const hasHass = hass !== null;
  const find = (): EntityOption[] => offeredEntities(hass, domains).filter(({ entityId }) => offer.accepts(entityId));
  const offered = useMemo(() => (open ? find() : []), [open, hasHass, domains.join()]);
  const matches = useMemo(() => filterOptions(offered, query), [offered, query]);
  const options = matches.slice(0, MAX_OPTIONS);

  const show = (typed = false): void => {
    if (typed) {
      setActive(0);
    } else if (!open) {
      const index = find().findIndex((option) => option.entityId === chosen);
      setActive(index < MAX_OPTIONS ? index : NO_OPTION);
    }
    closeOnRelease.current = false;
    setOpen(true);
  };

  const close = (): void => {
    setOpen(false);
    setActive(NO_OPTION);
  };

  const choose = (option: EntityOption): void => {
    close();
    onChoose(option);
  };

  useEffect(() => {
    if (open) {
      list.current?.querySelector(".option.active")?.scrollIntoView({ block: "nearest" });
    }
  }, [open, active, query]);

  // Closing the list moves what is below it, so a press there keeps it open until its click has landed
  const pressed = useRef(false);
  const closeOnRelease = useRef(false);
  useEffect(() => {
    if (!open) {
      return undefined;
    }
    pressed.current = false;
    const press = (): void => {
      pressed.current = true;
    };
    const release = (): void => {
      pressed.current = false;
      if (closeOnRelease.current) {
        closeOnRelease.current = false;
        setTimeout(close, 0);
      }
    };
    document.addEventListener("pointerdown", press, true);
    document.addEventListener("pointerup", release, true);
    document.addEventListener("pointercancel", release, true);
    return () => {
      document.removeEventListener("pointerdown", press, true);
      document.removeEventListener("pointerup", release, true);
      document.removeEventListener("pointercancel", release, true);
    };
  }, [open]);

  const onBlur = (): void => {
    if (pressed.current) {
      closeOnRelease.current = true;
    } else {
      close();
    }
  };

  const onKeyDown = (event: KeyboardEvent): void => {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      if (!open) {
        show();
        return;
      }
      const step = event.key === "ArrowDown" ? 1 : -1;
      setActive((index) => Math.min(Math.max(index + step, 0), options.length - 1));
    } else if (event.key === "Enter" && open) {
      // Picking must not also submit the form around the field
      event.preventDefault();
      event.stopPropagation();
      const option = options[active];
      if (option !== undefined) {
        choose(option);
      }
    } else if (event.key === "Escape" && open) {
      // Closing the list must not also close the dialog around the form
      event.preventDefault();
      event.stopPropagation();
      close();
    }
  };

  const element = open ? (
    <div class="options" onMouseDown={(event) => event.preventDefault()}>
      <ul ref={list} id={listId} role="listbox" aria-label={label}>
        {options.map((option, index) => (
          <li
            key={option.entityId}
            id={`${listId}-${index}`}
            role="option"
            class={`option${index === active ? " active" : ""}`}
            aria-selected={option.entityId === chosen}
            onClick={() => choose(option)}
          >
            <span class="entity-name">{option.name}</span>
            <span class="entity-id">{option.entityId}</span>
          </li>
        ))}
      </ul>
      <div class="options-note" role="status">
        {matches.length === 0
          ? offer.noMatches
          : matches.length > options.length &&
            t("entities.options.more_matches", { shown: String(options.length), count: String(matches.length) })}
      </div>
    </div>
  ) : null;

  return {
    open,
    show,
    close,
    inputProps: {
      role: "combobox",
      "aria-expanded": open,
      "aria-controls": open ? listId : undefined,
      "aria-autocomplete": "list",
      "aria-activedescendant": open && options[active] !== undefined ? `${listId}-${active}` : undefined,
      onBlur,
      onKeyDown,
    },
    element,
  };
}
