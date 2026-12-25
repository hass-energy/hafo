import { mdiClose } from "@mdi/js";
import { useRef } from "preact/hooks";
import type { JSX } from "preact";

import { withNames } from "./equation";
import { EquationBox } from "./EquationBox";
import { Icon } from "./icons";
import type { FieldContext } from "./selector-element";
import type { EquationsSelectorConfig } from "./types";

/** A list of equations of entities, with an empty box below them that adds one. */
export function EquationsField(context: FieldContext<EquationsSelectorConfig, string[]>): JSX.Element {
  const { config, value: equations = [], hass, label, helper, required, disabled, t, onChange } = context;
  const list = useRef<HTMLUListElement>(null);

  const change = (position: number, equation: string): void => {
    const next = [...equations];
    next[position] = equation;
    // The empty box is not part of the value, so emptying the last equation leaves only one
    while (next.at(-1) === "") {
      next.pop();
    }
    onChange(next);
  };

  const remove = (position: number): void => {
    onChange(equations.filter((_, index) => index !== position));
    // The boxes after it move up by one, so its box becomes the next one's
    list.current?.querySelectorAll("input")[position]?.focus();
  };

  return (
    <div class={`field${disabled ? " disabled" : ""}`} role="group" aria-label={label}>
      <div class="label" aria-hidden="true">
        {label}
        {required ? " *" : ""}
      </div>
      <ul class="equations" ref={list}>
        {[...equations, ""].map((equation, position) => (
          // The equation changes as it is typed, and has nothing else to know it by
          <li key={position}>
            <div class="equation-row">
              <EquationBox
                hass={hass}
                value={equation}
                domains={config.domains}
                label={`${label} ${position + 1}`}
                disabled={disabled}
                t={t}
                onChange={(next) => change(position, next)}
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
            <div class="note">{withNames(hass, equation)}</div>
          </li>
        ))}
      </ul>
      {helper !== undefined && helper !== "" && <div class="helper">{helper}</div>}
    </div>
  );
}
