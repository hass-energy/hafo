import { afterEach, describe, expect, it } from "vitest";

import "./index";
import { act, fakeHass, get, mount, press, type } from "./test-helpers";
import type { Mounted } from "./test-helpers";

afterEach(() => {
  document.body.replaceChildren();
});

function show(value: string[] | undefined, more = {}): Mounted {
  const selector = { hafo_equations: { domains: ["sensor"] } };
  const hass = fakeHass({ callWS: () => Promise.resolve(null) });
  return mount("ha-selector-hafo_equations", { hass, selector, value, ...more });
}

const boxes = ({ root }: Mounted): HTMLInputElement[] => Array.from(root.querySelectorAll("input"));
const box = (field: Mounted, position: number): HTMLInputElement => {
  const found = boxes(field)[position];
  if (found === undefined) {
    throw new Error(`There is no box ${position}`);
  }
  return found;
};
const texts = (field: Mounted): string[] => boxes(field).map((input) => input.value);
const notes = ({ root }: Mounted): string[] => Array.from(root.querySelectorAll(".note"), (note) => note.textContent);
const optionTexts = ({ root }: Mounted): string[] =>
  Array.from(root.querySelectorAll("[role=option] .entity-name"), (option) => option.textContent);

/** Put the cursor somewhere in a box, as a click does. */
function clickAt(input: HTMLInputElement, position: number): void {
  act(() => input.focus());
  act(() => {
    input.setSelectionRange(position, position);
    input.click();
  });
}

describe("the list", () => {
  it("starts with an empty box, and offers another once it is used", () => {
    const field = show(undefined, { required: true, helper: "Help" });
    expect(texts(field)).toEqual([""]);
    expect(get(field.root, ".label").textContent).toBe("Label *");
    expect(get(field.root, ".helper").textContent).toBe("Help");

    type(box(field, 0), "sensor.source");
    type(box(field, 1), "sensor.solar * 2");

    expect(field.reported.at(-1)).toEqual(["sensor.source", "sensor.solar * 2"]);
    expect(texts(field)).toEqual(["sensor.source", "sensor.solar * 2", ""]);
    expect(notes(field)).toEqual(["House load", "Solar × 2", ""]);
  });

  it("removes an equation, and moves on to the next box", () => {
    const field = show(["sensor.source", "sensor.solar"]);
    act(() => get(field.root, "[aria-label='Remove House load']").click());
    expect(field.reported).toEqual([["sensor.solar"]]);
    expect(texts(field)).toEqual(["sensor.solar", ""]);
    expect(field.root.activeElement).toBe(box(field, 0));
  });

  it("keeps a single empty box when the last equation is deleted", () => {
    const field = show(["sensor.source", "sensor.solar"]);
    type(box(field, 0), "");
    type(box(field, 1), "");
    expect(field.reported).toEqual([["", "sensor.solar"], []]);
    expect(texts(field)).toEqual([""]);
  });

  it("can be disabled", () => {
    const field = show(["sensor.source"], { disabled: true });
    expect(boxes(field).every((input) => input.disabled)).toBe(true);
    expect(get<HTMLButtonElement>(field.root, "[aria-label^=Remove]").disabled).toBe(true);
  });
});

describe("writing an equation", () => {
  it("builds one from names and symbols alone", () => {
    const field = show(undefined);
    type(box(field, 0), "house lo");
    expect(optionTexts(field)).toEqual(["House load"]);
    press(box(field, 0), "Enter");
    expect(field.reported.at(-1)).toEqual(["sensor.source"]);
    expect(field.root.querySelector("[role=listbox]")).toBeNull();

    type(box(field, 0), "sensor.source - (");
    expect(optionTexts(field)).toEqual(["House load", "Humidity", "Outdoor temperature", "Solar"]);
    type(box(field, 0), "sensor.source - (sol");
    act(() => get(field.root, "[role=option]").click());
    type(box(field, 0), `${box(field, 0).value} * 2)`);

    expect(field.reported.at(-1)).toEqual(["sensor.source - (sensor.solar * 2)"]);
    expect(notes(field)[0]).toBe("House load − (Solar × 2)");
  });

  it("replaces only the part the cursor is in, and leaves the cursor behind it", () => {
    const field = show(["sensor.source - hum / 2"]);
    clickAt(box(field, 0), 19);
    expect(optionTexts(field)).toEqual(["Humidity"]);
    press(box(field, 0), "ArrowDown");
    press(box(field, 0), "Enter");

    expect(field.reported).toEqual([["sensor.source - sensor.humidity / 2"]]);
    expect(box(field, 0).selectionStart).toBe("sensor.source - sensor.humidity".length);
  });

  it("offers nothing where no entity can go", () => {
    const field = show(["sensor.source * (2)"]);
    for (const position of [3, 18, 19]) {
      clickAt(box(field, 0), position);
      expect(field.root.querySelector("[role=listbox]")).toBeNull();
    }
  });

  it("lists every entity to replace a finished one with, on an arrow key", () => {
    const field = show(["sensor.solar"]);
    clickAt(box(field, 0), 12);
    press(box(field, 0), "ArrowDown");
    expect(optionTexts(field)).toHaveLength(4);
    expect(get(field.root, "[aria-selected=true]").textContent).toContain("Solar");

    expect(press(box(field, 0), "Escape").defaultPrevented).toBe(true);
    expect(optionTexts(field)).toEqual([]);
  });

  it("picks nothing on Enter when what was typed is deleted", () => {
    const field = show(undefined);
    type(box(field, 0), "so");
    type(box(field, 0), "");
    press(box(field, 0), "Enter");
    expect(field.reported).toEqual([["so"], []]);
  });

  it("follows the cursor when it is moved with the keyboard", () => {
    const field = show(["sensor.source - hum"]);
    clickAt(box(field, 0), 3);
    box(field, 0).setSelectionRange(19, 19);
    act(() => box(field, 0).dispatchEvent(new KeyboardEvent("keyup", { key: "End", bubbles: true })));
    expect(optionTexts(field)).toEqual(["Humidity"]);
  });

  it("offers the closest names first, and says when there are none", () => {
    const states = Object.fromEntries(
      ["AC load", "Load adjusted", "Load"].map((name, index) => [
        `sensor.s${index}`,
        { state: "1", attributes: { friendly_name: name } },
      ])
    );
    const field = show(undefined, { hass: fakeHass({ states }) });
    type(box(field, 0), "load");
    expect(optionTexts(field)).toEqual(["Load", "Load adjusted", "AC load"]);
    type(box(field, 0), "gas");
    expect(get(field.root, ".options-note").textContent).toBe("No matching entities");
  });
});
