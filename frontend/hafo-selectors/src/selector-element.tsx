import { render } from "preact";
import type { JSX } from "preact";

import { translate } from "./i18n";
import type { Translate } from "./i18n";
import { registerElement } from "./register-element";
import { SELECTOR_STYLES } from "./styles";
import type { SelectorConfigs, SelectorHass } from "./types";

/** What a selector element passes the field it renders. */
export interface FieldContext<Config, Value> {
  config: Config;
  value: Value | undefined;
  hass: SelectorHass | null;
  label: string;
  helper: string | undefined;
  required: boolean;
  disabled: boolean;
  t: Translate;
  onChange: (value: Value) => void;
  /** The selector element the field renders in, which sits in the form. */
  host: HTMLElement;
}

/** A selector's field: what it renders for the properties Home Assistant passes. */
export type SelectorField<Config, Value> = (context: FieldContext<Config, Value>) => JSX.Element | null;

/** The properties `ha-selector` sets on every selector element. */
const PROPERTIES = ["hass", "selector", "value", "label", "helper", "required", "disabled"];

/**
 * Return the element Home Assistant renders for a selector of type `selectorType`, showing `Field`.
 *
 * The element takes the properties `ha-selector` passes to every selector and
 * reports a change with a `value-changed` event, as Home Assistant's own
 * selectors do.
 */
export function selectorElement<Config, Value>(
  selectorType: string,
  Field: SelectorField<Config, Value>
): new () => HafoSelectorElement<Config, Value> {
  return class extends HafoSelectorElement<Config, Value> {
    protected readonly selectorType = selectorType;

    protected renderField(context: FieldContext<Config, Value>): JSX.Element | null {
      return <Field {...context} />;
    }
  };
}

/** Register the element Home Assistant renders for a selector of type `selectorType`, showing `Field`. */
export function defineSelector<Type extends keyof SelectorConfigs, Value>(
  selectorType: Type,
  Field: SelectorField<SelectorConfigs[Type], Value>
): void {
  registerElement(`ha-selector-${selectorType}`, selectorElement(selectorType, Field));
}

/**
 * Return the help text below a field.
 *
 * Setup forms pass it inside a template that renders Markdown, as the
 * template's only value, which this has to be taken out of.
 */
function helperText(helper: unknown): string | undefined {
  const values = typeof helper === "object" && helper !== null && "values" in helper ? helper.values : [helper];
  return Array.isArray(values) ? values.find((value): value is string => typeof value === "string") : undefined;
}

/** A HAFO selector element, with the properties `ha-selector` sets on it. */
export abstract class HafoSelectorElement<Config, Value> extends HTMLElement {
  protected abstract readonly selectorType: string;
  private _hass: SelectorHass | null = null;
  private _selector: Record<string, Config> | null = null;
  private _value: Value | undefined = undefined;
  private _label = "";
  private _helper: string | undefined = undefined;
  private _required = false;
  private _disabled = false;

  set hass(hass: SelectorHass | null) {
    this._hass = hass;
    this.update();
  }
  set selector(selector: Record<string, Config> | null) {
    this._selector = selector;
    this.update();
  }
  get value(): Value | undefined {
    return this._value;
  }
  set value(value: Value | undefined) {
    this._value = value;
    this.update();
  }
  set label(label: string | undefined) {
    this._label = label ?? "";
    this.update();
  }
  set helper(helper: unknown) {
    this._helper = helperText(helper);
    this.update();
  }
  set required(required: boolean) {
    this._required = required;
    this.update();
  }
  set disabled(disabled: boolean) {
    this._disabled = disabled;
    this.update();
  }

  connectedCallback(): void {
    this.adoptProperties();
    this.update();
  }

  disconnectedCallback(): void {
    if (this.shadowRoot !== null) {
      render(null, this.shadowRoot);
    }
  }

  /** Render the field for the selector's config and value. */
  protected abstract renderField(context: FieldContext<Config, Value>): JSX.Element | null;

  /** Pass on properties set before the element was defined, which would otherwise hide the setters. */
  private adoptProperties(): void {
    const element = this as unknown as Record<string, unknown>;
    for (const name of PROPERTIES) {
      if (Object.hasOwn(element, name)) {
        const value = element[name];
        Reflect.deleteProperty(element, name);
        element[name] = value;
      }
    }
  }

  private readonly t: Translate = (key, values) => translate(this._hass, key, values);

  private readonly onChange = (value: Value): void => {
    this._value = value;
    this.update();
    this.dispatchEvent(new CustomEvent("value-changed", { detail: { value }, bubbles: true, composed: true }));
  };

  private update(): void {
    const config = this._selector?.[this.selectorType];
    if (!this.isConnected || config === undefined) {
      return;
    }
    const root = this.shadowRoot ?? this.attachShadow({ mode: "open" });
    render(
      <>
        <style>{SELECTOR_STYLES}</style>
        {this.renderField({
          config,
          value: this._value,
          hass: this._hass,
          label: this._label,
          helper: this._helper,
          required: this._required,
          disabled: this._disabled,
          t: this.t,
          onChange: this.onChange,
          host: this,
        })}
      </>,
      root
    );
  }
}
