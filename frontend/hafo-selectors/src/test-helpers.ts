import { act as preactAct } from "preact/test-utils";

import type { SelectorHass } from "./types";

/** Run a synchronous update; act flushes it before returning. */
export function act(callback: () => void): void {
  void preactAct(callback);
}

const entity = (friendly_name: string, unit_of_measurement?: string, more = {}): SelectorHass["states"][string] => ({
  state: "1",
  attributes: { friendly_name, unit_of_measurement, ...more },
});

/** Return a `hass` without translations, so texts are in English. */
export function fakeHass(overrides: Partial<SelectorHass> = {}): SelectorHass {
  return {
    language: "en",
    localize: () => "",
    callWS: () => Promise.resolve([]),
    states: {
      "sensor.temperature": entity("Outdoor temperature", "°C"),
      "sensor.humidity": entity("Humidity", "%"),
      "sensor.solar": entity("Solar", "kW", { forecast: [] }),
      "sensor.source": entity("House load", "kW"),
      "light.lamp": entity("Lamp"),
      "weather.home": entity("Home", undefined, { temperature: 20, supported_features: 2 }),
    },
    ...overrides,
  };
}

/** A selector element, as Home Assistant renders it. */
export interface Mounted {
  root: ShadowRoot;
  /** The values the element has reported. */
  reported: unknown[];
}

/** Render the element of a selector with some properties. */
export function mount(tag: string, properties: Record<string, unknown>): Mounted {
  const element = document.createElement(tag);
  const reported: unknown[] = [];
  Object.assign(element, { label: "Label", ...properties });
  element.addEventListener("value-changed", (event) => {
    reported.push((event as CustomEvent<{ value: unknown }>).detail.value);
  });
  act(() => document.body.append(element));
  if (element.shadowRoot === null) {
    throw new Error("The element did not render");
  }
  return { root: element.shadowRoot, reported };
}

/** Return the one element that matches, or fail. */
export function get<Type extends Element = HTMLElement>(root: ParentNode, selector: string): Type {
  const element = root.querySelector<Type>(selector);
  if (element === null) {
    throw new Error(`Nothing matches ${selector}`);
  }
  return element;
}

/** Press a key on an element. */
export function press(target: Element, key: string): KeyboardEvent {
  const event = new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true, composed: true });
  act(() => target.dispatchEvent(event));
  return event;
}

/** Type a text into an input in place of what it holds. */
export function type(input: HTMLInputElement, text: string): void {
  act(() => input.focus());
  act(() => {
    input.value = text;
    input.dispatchEvent(new Event("input", { bubbles: true }));
  });
}
