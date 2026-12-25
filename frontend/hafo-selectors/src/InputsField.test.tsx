import { afterEach, describe, expect, it } from "vitest";

import "./index";
import { act, fakeHass, get, mount, press, type } from "./test-helpers";
import type { Mounted } from "./test-helpers";
import type { Input } from "./types";

afterEach(() => {
  document.body.replaceChildren();
});

function show(value: Input[] | undefined, more = {}): Mounted {
  const selector = { hafo_inputs: { domains: ["sensor"], forecast_domains: ["sensor", "weather"] } };
  return mount("ha-selector-hafo_inputs", { hass: fakeHass(), selector, value, ...more });
}

const box = ({ root }: Mounted, label: string): HTMLInputElement => get(root, `input[aria-label='${label}']`);
const labels = ({ root }: Mounted): (string | null)[] =>
  Array.from(root.querySelectorAll("input"), (input) => input.getAttribute("aria-label"));
const optionTexts = ({ root }: Mounted): string[] =>
  Array.from(root.querySelectorAll("[role=option] .entity-name"), (option) => option.textContent);

const FORECAST = "Forecast of Outdoor temperature (optional)";

describe("the inputs", () => {
  it("start with an empty box, and ask what forecasts an input once there is one", () => {
    const field = show(undefined);
    expect(labels(field)).toEqual(["Label 1"]);
    type(box(field, "Label 1"), "sensor.temperature");
    expect(field.reported).toEqual([[{ equation: "sensor.temperature", forecasts: [] }]]);
    expect(labels(field)).toEqual(["Label 1", `${FORECAST} 1`, "Label 2"]);
  });

  it("take the value of a weather entity as a forecast, but not as an input", () => {
    const field = show([{ equation: "sensor.temperature", forecasts: [] }]);
    type(box(field, "Label 2"), "home");
    expect(optionTexts(field)).toEqual([]);

    type(box(field, `${FORECAST} 1`), "home te");
    expect(optionTexts(field)).toEqual(["Home temperature"]);
    press(box(field, `${FORECAST} 1`), "Enter");
    const input = { equation: "sensor.temperature", forecasts: ["weather.home.temperature"] };
    expect(field.reported.at(-1)).toEqual([input, { equation: "home", forecasts: [] }]);
    expect(get(field.root, ".nested .note").textContent).toBe("Home temperature");
  });

  it("keep the forecasts of the others when one is removed", () => {
    const solar = { equation: "sensor.solar", forecasts: ["sensor.solar * 2"] };
    const field = show([{ equation: "sensor.temperature", forecasts: ["weather.home.temperature"] }, solar]);
    act(() => get(field.root, "[aria-label='Remove Outdoor temperature']").click());
    expect(field.reported).toEqual([[solar]]);
    expect(field.root.activeElement).toBe(box(field, "Label 1"));

    act(() => get(field.root, ".nested .remove").click());
    expect(field.reported.at(-1)).toEqual([{ equation: "sensor.solar", forecasts: [] }]);
  });

  it("lose the last one when it is emptied, unless something forecasts it", () => {
    const field = show([{ equation: "sensor.solar", forecasts: ["sensor.solar"] }]);
    type(box(field, "Label 1"), "");
    expect(field.reported.at(-1)).toEqual([{ equation: "", forecasts: ["sensor.solar"] }]);
    type(get(field.root, ".nested input"), "");
    expect(field.reported.at(-1)).toEqual([]);
  });
});

describe("a weather entity", () => {
  it("is offered for each value it has, and what it can only forecast", () => {
    const localize = (key: string): string => (key.includes(".humidity.") ? "Humidity" : key);
    const states = { "weather.home": { state: "sunny", attributes: { friendly_name: "Home", humidity: 40 } } };
    const field = show([{ equation: "sensor.a", forecasts: [] }], { hass: fakeHass({ localize, states }) });
    type(get(field.root, ".nested input"), "weather.home");
    expect(optionTexts(field)).toEqual(["Home humidity", "Home precipitation", "Home precipitation probability"]);
  });

  it("is searched for by its ID until that is complete", () => {
    const field = show([{ equation: "sensor.a", forecasts: [] }]);
    const box = get<HTMLInputElement>(field.root, ".nested input");
    type(box, "weather.home.");
    expect(optionTexts(field)).toEqual(["Home temperature", "Home precipitation", "Home precipitation probability"]);
    type(box, "weather.home.te");
    expect(optionTexts(field)).toEqual(["Home temperature"]);
    type(box, "weather.home.temperature");
    expect(optionTexts(field)).toEqual([]);
  });

  it("goes by its ID while there is no such entity", () => {
    const field = show([{ equation: "sensor.a", forecasts: ["weather.gone.temperature"] }], { hass: null });
    expect(get(field.root, ".nested .note").textContent).toBe("weather.gone.temperature");
    act(() => get(field.root, ".nested input").focus());
    expect(optionTexts(field)).toEqual([]);
  });
});
