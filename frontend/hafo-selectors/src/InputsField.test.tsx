import { afterEach, describe, expect, it } from "vitest";

import "./index";
import { act, fakeHass, get, mount, press, type } from "./test-helpers";
import type { Mounted } from "./test-helpers";
import type { Input, SelectorHass } from "./types";

afterEach(() => {
  document.body.replaceChildren();
});

const SENSOR = "sensor.temperature";
const WEATHER = "weather.home.temperature";
const PAST = "Label 1, past";
const NEXT = "Label 1, next days";
const STATISTICS = [SENSOR, "sensor.solar"].map((id) => ({ statistic_id: id }));

function show(value: Input[] | undefined, hass: Partial<SelectorHass> | null = {}): Mounted {
  const selector = { hafo_inputs: { domains: ["sensor", "weather"], forecast_attributes: ["forecast"] } };
  const callWS = ({ type: question }: Record<string, unknown>): Promise<unknown> =>
    Promise.resolve(question === "hafo/preview_input" ? null : STATISTICS);
  return mount("ha-selector-hafo_inputs", { hass: hass && fakeHass({ callWS, ...hass }), selector, value });
}

/** Show the field, and wait until it knows which entities have statistics. */
async function showWithStatistics(value: Input[], hass: Partial<SelectorHass> = {}): Promise<Mounted> {
  const field = show(value, hass);
  await new Promise((resolve) => setTimeout(resolve, 20));
  return field;
}

const box = ({ root }: Mounted, label: string): HTMLInputElement => get(root, `input[aria-label='${label}']`);
const texts = ({ root }: Mounted, selector: string): string[] =>
  Array.from(root.querySelectorAll(selector), (element) => element.textContent).filter((text) => text !== "");
const labels = ({ root }: Mounted): (string | null)[] =>
  Array.from(root.querySelectorAll("input"), (input) => input.getAttribute("aria-label"));

describe("the inputs", () => {
  it("start with a box for the past and one for the next days, and offer more once one is used", () => {
    const field = show(undefined);
    expect(labels(field)).toEqual([PAST, NEXT]);
    expect(texts(field, ".slot .label")).toEqual(["Past", "Next days"]);
    expect(Array.from(field.root.querySelectorAll("input"), (input) => input.placeholder)).toEqual([
      "Choose a sensor",
      "Usual pattern",
    ]);
    type(box(field, PAST), SENSOR);
    expect(field.reported).toEqual([[[SENSOR]]]);
    expect(labels(field)).toEqual([PAST, NEXT, "Label 2, past", "Label 2, next days"]);
  });

  it("offer only sensors with a history for the past, and only forecasts for the next days", async () => {
    const field = await showWithStatistics([]);
    act(() => box(field, PAST).focus());
    expect(texts(field, "[role=option] .entity-name")).toEqual(["Outdoor temperature", "Solar"]);
    type(box(field, PAST), "humi");
    expect(texts(field, ".options-note")).toEqual(["No match has a history"]);

    type(box(field, NEXT), "home te");
    expect(texts(field, "[role=option] .entity-name")).toEqual(["Home temperature"]);
    press(box(field, NEXT), "Enter");
    expect(field.reported.at(-1)).toEqual([["humi", WEATHER]]);
    type(box(field, NEXT), "outdoor");
    expect(texts(field, ".options-note")).toEqual(["No match has a forecast"]);
  });

  it("take another for the same box from a button, and keep the cursor when it is emptied", () => {
    const field = show([[SENSOR, WEATHER]]);
    act(() => get(field.root, `[aria-label='Add another to ${NEXT}']`).click());
    const added = box(field, `${NEXT}, source 2`);
    expect(field.root.activeElement).toBe(added);
    type(added, "sensor.solar");
    expect(field.reported.at(-1)).toEqual([[SENSOR, WEATHER, "sensor.solar"]]);
    type(added, "");
    expect(field.reported.at(-1)).toEqual([[SENSOR, WEATHER]]);
    expect(field.root.activeElement).toBe(box(field, `${NEXT}, source 2`));
  });

  it("keep what else is known of one when a box is cleared, and go with the last of it", () => {
    const field = show([[SENSOR, WEATHER], ["sensor.solar"]]);
    act(() => get(field.root, "[aria-label='Remove Outdoor temperature']").click());
    expect(field.reported.at(-1)).toEqual([[WEATHER], ["sensor.solar"]]);
    expect(field.root.activeElement).toBe(box(field, PAST));

    act(() => get(field.root, "[aria-label='Remove Home temperature']").click());
    expect(field.reported.at(-1)).toEqual([["sensor.solar"]]);
    expect(box(field, PAST).value).toBe("sensor.solar");
  });

  it("lose the last one when it is emptied", () => {
    const field = show([[SENSOR], ["sensor.solar", WEATHER]]);
    type(box(field, "Label 2, past"), "");
    expect(field.reported.at(-1)).toEqual([[SENSOR], [WEATHER]]);
    type(box(field, "Label 2, next days"), "");
    expect(field.reported.at(-1)).toEqual([[SENSOR]]);
  });
});

describe("the box that something is in", () => {
  const boxes = (field: Mounted): string[][] =>
    Array.from(field.root.querySelectorAll(".input:first-child .slot"), (slot) =>
      Array.from(slot.querySelectorAll("input"), (input) => input.value).filter((value) => value !== "")
    );

  it.each([
    [[SENSOR, WEATHER], [SENSOR], [WEATHER]],
    [[WEATHER, SENSOR], [SENSOR], [WEATHER]],
    [["sensor.solar"], ["sensor.solar"], []],
    [["sensor.source", "sensor.solar"], ["sensor.source"], ["sensor.solar"]],
    // Were the last one in the first box, it would count before the second
    [["sensor.source", "sensor.solar", SENSOR], ["sensor.source"], ["sensor.solar", SENSOR]],
  ])("is found from what is saved, as with %j", (input, past, next) => {
    expect(boxes(show([input]))).toEqual([past, next]);
  });

  it("is the one it is typed in, whatever it knows", async () => {
    const field = await showWithStatistics([[SENSOR]]);
    type(box(field, NEXT), "sensor.humidity");
    expect(boxes(field)).toEqual([[SENSOR], ["sensor.humidity"]]);
    expect(texts(field, ".note")).toEqual(["Outdoor temperature", "Humidity · has no forecast that HAFO can use"]);
  });

  it("still asks for the real sensor when a forecast with a history of its own is picked first", async () => {
    const field = await showWithStatistics([]);
    type(box(field, NEXT), "sensor.solar");
    expect(texts(field, ".input:first-child .slot:first-child .note")).toEqual(["Solar"]);
    expect(box(field, PAST).placeholder).toBe("Choose a sensor");
    type(box(field, PAST), "sensor.source");
    expect(field.reported.at(-1)).toEqual([["sensor.source", "sensor.solar"]]);
  });
});

describe("what is wrong with an equation", () => {
  it.each([
    [["sensor.humidity"], ["Humidity · has no history that HAFO can use"]],
    [["sensor.humi"], ["sensor.humi"]],
    [[SENSOR], ["Outdoor temperature"]],
  ])("is known from what %j has", async (input, notes) => {
    expect(texts(await showWithStatistics([input]), ".note")).toEqual(notes);
  });

  it("is that a weather entity has no hourly forecast", async () => {
    const daily = { state: "sunny", attributes: { friendly_name: "Home", temperature: 20, supported_features: 1 } };
    const field = await showWithStatistics([[WEATHER]], { states: { "weather.home": daily } });
    expect(texts(field, ".note")).toEqual(["Home temperature · has no forecast that HAFO can use"]);
  });

  it("isn't known without the statistics", async () => {
    const field = await showWithStatistics([["sensor.humidity"]], {
      callWS: () => Promise.reject(new Error("offline")),
    });
    expect(texts(field, ".note")).toEqual(["Humidity"]);
  });
});

describe("a weather entity", () => {
  const options = (field: Mounted, text: string): string[] => {
    type(box(field, NEXT), text);
    return texts(field, "[role=option] .entity-name");
  };

  it("is offered for each value it has, and what it can only forecast", () => {
    const localize = (key: string): string => (key.includes(".humidity.") ? "Humidity" : key);
    const attributes = { friendly_name: "Home", humidity: 40, supported_features: 2 };
    const states = { "weather.home": { state: "sunny", attributes } };
    const names = ["Home humidity", "Home precipitation", "Home precipitation probability"];
    expect(options(show([], { localize, states }), "weather.home")).toEqual(names);
  });

  it("is searched for by its ID until that is complete", () => {
    const field = show([]);
    const names = ["Home temperature", "Home precipitation", "Home precipitation probability"];
    expect(options(field, "weather.home.")).toEqual(names);
    expect(options(field, "weather.home.te")).toEqual(["Home temperature"]);
    expect(options(field, WEATHER)).toEqual([]);
  });

  it("goes by its ID while there is no such entity", () => {
    const field = show([["weather.gone.temperature"]], null);
    expect(texts(field, ".note")).toEqual(["weather.gone.temperature"]);
    act(() => box(field, NEXT).focus());
    expect(texts(field, "[role=option] .entity-name")).toEqual([]);
  });
});
