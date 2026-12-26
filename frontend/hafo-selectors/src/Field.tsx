import type { ComponentChildren, JSX } from "preact";

import type { FieldContext } from "./selector-element";

type FieldProps = Pick<FieldContext<unknown, unknown>, "label" | "helper" | "required" | "disabled"> & {
  children: ComponentChildren;
};

/** A field of the form, with its label above it and its help text below. */
export function Field({ label, helper, required, disabled, children }: FieldProps): JSX.Element {
  return (
    <div class={`field${disabled ? " disabled" : ""}`} role="group" aria-label={label}>
      <div class="label" aria-hidden="true">
        {label}
        {required ? " *" : ""}
      </div>
      {children}
      {helper !== undefined && helper !== "" && <div class="helper">{helper}</div>}
    </div>
  );
}
