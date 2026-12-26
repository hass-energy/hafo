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
  it("start with an empty box, and ask for more about an input once there is one", () => {
    const field = show(undefined);
    expect(labels(field)).toEqual(["Label 1"]);
    type(box(field, "Label 1"), SENSOR);
    expect(field.reported).toEqual([[[SENSOR]]]);
    expect(labels(field)).toEqual(["Label 1", "Label 1, source 2", "Label 2"]);
  });

  it("take a sensor and the value of a weather entity for the same thing", () => {
    const field = show([[SENSOR]]);
    type(box(field, "Label 1, source 2"), "home te");
    expect(texts(field, "[role=option] .entity-name")).toEqual(["Home temperature"]);
    press(box(field, "Label 1, source 2"), "Enter");
    expect(field.reported.at(-1)).toEqual([[SENSOR, WEATHER]]);
  });

  it("keep the others when a source is removed, and go with their last one", () => {
    const field = show([[SENSOR, WEATHER], ["sensor.solar"]]);
    act(() => get(field.root, "[aria-label='Remove Outdoor temperature']").click());
    expect(field.reported.at(-1)).toEqual([[WEATHER], ["sensor.solar"]]);
    expect(field.root.activeElement).toBe(box(field, "Label 1"));

    act(() => get(field.root, "[aria-label='Remove Home temperature']").click());
    expect(field.reported.at(-1)).toEqual([["sensor.solar"]]);
    expect(field.root.activeElement).toBe(box(field, "Label 1"));
  });

  it("lose the last one when it is emptied, but keep one that has another source", () => {
    const field = show([[SENSOR], ["sensor.solar", WEATHER]]);
    type(box(field, "Label 2"), "");
    expect(field.reported.at(-1)).toEqual([[SENSOR], ["", WEATHER]]);
    type(box(field, "Label 2, source 2"), "");
    expect(field.reported.at(-1)).toEqual([[SENSOR]]);
  });
});

describe("what an input still needs", () => {
  const FORECAST = "Add a forecast of this input, such as from a weather entity (optional)";
  const HISTORY = "Add a sensor that has measured this input until now";
  const ANY = "Add another source of this input, such as the forecast of another day (optional)";

  it.each([
    [[SENSOR], ["Outdoor temperature · has history"], FORECAST],
    [[WEATHER], ["Home temperature · has a forecast"], HISTORY],
    [[SENSOR, WEATHER], ["Outdoor temperature · has history", "Home temperature · has a forecast"], ANY],
    [["sensor.solar"], ["Solar · has history and a forecast"], ANY],
    [["sensor.solar - sensor.temperature"], ["Solar \u2212 Outdoor temperature · has history"], FORECAST],
    [["sensor.humidity"], ["Humidity · has no history or forecast that HAFO can use"], HISTORY],
    [["sensor.humi"], ["sensor.humi"], FORECAST],
  ])("is known from what the sources %j have", async (input, notes, hint) => {
    const field = await showWithStatistics([input]);
    expect(texts(field, ".note:not(.hint)")).toEqual(notes);
    expect(texts(field, ".hint")).toEqual([hint]);
  });

  it("isn't covered by a weather entity without an hourly forecast", async () => {
    const daily = { state: "sunny", attributes: { friendly_name: "Home", temperature: 20, supported_features: 1 } };
    const field = await showWithStatistics([[WEATHER]], { states: { "weather.home": daily } });
    expect(texts(field, ".note:not(.hint)")).toEqual([
      "Home temperature · has no history or forecast that HAFO can use",
    ]);
  });

  it("isn't known without the statistics", async () => {
    const field = await showWithStatistics([[SENSOR]], { callWS: () => Promise.reject(new Error("offline")) });
    expect(texts(field, ".note:not(.hint)")).toEqual(["Outdoor temperature"]);
  });
});

describe("a weather entity", () => {
  const options = (field: Mounted, text: string): string[] => {
    type(box(field, "Label 1"), text);
    return texts(field, "[role=option] .entity-name");
  };

  it("is offered for each value it has, and what it can only forecast", () => {
    const localize = (key: string): string => (key.includes(".humidity.") ? "Humidity" : key);
    const states = { "weather.home": { state: "sunny", attributes: { friendly_name: "Home", humidity: 40 } } };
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
    expect(texts(field, ".note:not(.hint)")).toEqual(["weather.gone.temperature"]);
    act(() => box(field, "Label 1").focus());
    expect(texts(field, "[role=option] .entity-name")).toEqual([]);
  });
});
