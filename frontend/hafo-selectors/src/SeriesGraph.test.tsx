import { afterEach, describe, expect, it } from "vitest";

import "./index";
import type { InputPreview } from "./sources";
import { act, fakeHass, get, mount, type } from "./test-helpers";
import type { Mounted } from "./test-helpers";
import type { Input, SelectorHass } from "./types";

afterEach(() => {
  document.body.replaceChildren();
});

const SENSOR = "sensor.temperature";
const WEATHER = "weather.home.temperature";
/** A Monday, at 22:00 where the home is. */
const START = Date.UTC(2026, 5, 15, 12) / 1000;
const PREVIEW: Omit<InputPreview, "input"> = {
  start: START,
  past: [10, 20],
  ahead: [30, 20, 20, null],
  sources: [WEATHER, WEATHER, null, null],
  unit: "°C",
};

/** Wait for two answers, and the effects that ask for them. */
const wait = (): Promise<unknown> => new Promise((resolve) => setTimeout(resolve, 80));

/** Show an input with what Home Assistant answers about it, and return what it was asked. */
async function show(
  value: Input[],
  answer: () => Promise<unknown>,
  states: SelectorHass["states"] = {}
): Promise<Mounted & { asked: unknown[] }> {
  const asked: unknown[] = [];
  const callWS = (message: Record<string, unknown>): Promise<unknown> => {
    if (message["type"] !== "hafo/preview_input") {
      return Promise.resolve([SENSOR, "sensor.humidity"].map((id) => ({ statistic_id: id })));
    }
    asked.push(message["input"]);
    return answer();
  };
  const selector = { hafo_inputs: { domains: ["sensor", "weather"], forecast_attributes: ["forecast"] } };
  const hass = fakeHass({ callWS, config: { time_zone: "Australia/Sydney" } });
  Object.assign(hass.states, states);
  const field = mount("ha-selector-hafo_inputs", { hass, selector, value });
  await wait();
  return { ...field, asked };
}

const texts = ({ root }: Mounted, selector: string): string[] =>
  Array.from(root.querySelectorAll(selector), (element) => element.textContent);

/** Move the pointer to a share of the plot's width. */
function pointAt({ root }: Mounted, share: number): void {
  const plot = get(root, ".plot");
  plot.getBoundingClientRect = () => new DOMRect(100, 0, 600, 96);
  act(() => plot.dispatchEvent(new MouseEvent("pointermove", { clientX: 100 + 600 * share, bubbles: true })));
}

describe("the graph of an input", () => {
  it("draws what was measured, forecast and follows the usual pattern, each from where the last one ends", async () => {
    const field = await show([[SENSOR, WEATHER]], () => Promise.resolve(PREVIEW));
    const lines = Array.from(field.root.querySelectorAll(".plot path"), (line) => [
      line.getAttribute("class"),
      line.getAttribute("d"),
    ]);
    expect(lines).toEqual([
      ["measured", "M0.5 1L1.5 0.5"],
      ["predicted", "M1.5 0.5L2.5 0L3.5 0.5"],
      ["usual", "M3.5 0.5L4.5 0.5"],
    ]);
    expect(texts(field, ".legend span")).toEqual(["Measured", "Forecast", "Usual pattern"]);
    expect(texts(field, ".scale")).toEqual(["10 °C – 30 °C"]);
    expect(texts(field, ".days span")).toEqual(["Tue"]);
  });

  it("says how many hours each forecast is used for", async () => {
    const field = await show([[SENSOR, WEATHER, "sensor.solar"]], () => Promise.resolve(PREVIEW));
    expect(texts(field, ".note").filter(Boolean)).toEqual([
      "Outdoor temperature",
      "Home temperature · used for 2 of the next 4 hours",
      "Solar · used for 0 of the next 4 hours",
    ]);
  });

  it("shows a sensor with a forecast in both boxes, wherever it was chosen", async () => {
    const answer = { ...PREVIEW, sources: ["sensor.humidity", "sensor.humidity", null, null] };
    const hass = { "sensor.humidity": { state: "1", attributes: { friendly_name: "Humidity", forecast: [] } } };
    const slots = (field: Mounted): string[] => texts(field, ".slot").slice(0, 2);
    const past = await show([["sensor.humidity"]], () => Promise.resolve(answer), hass);
    expect(slots(past)).toEqual(["PastHumidity", "Next daysHumidity · used for 2 of the next 4 hours"]);
    document.body.replaceChildren();

    const next = await show([[WEATHER, "sensor.humidity"]], () => Promise.resolve(answer), hass);
    expect(slots(next)[0]).toBe("PastHumidity");
    expect(next.root.querySelectorAll("input[aria-label='Label 1, past']")).toHaveLength(1);
  });

  it.each([
    [0, "10 °C Mon 10:00 PM · Measured"],
    [0.4, "30 °C Tue 12:00 AM · Home temperature"],
    [0.7, "20 °C Tue 2:00 AM · Usual pattern"],
    [1, "? Tue 3:00 AM · Usual pattern"],
  ])("tells about the hour at %f of its width", async (share, expected) => {
    const field = await show([[SENSOR, WEATHER]], () => Promise.resolve(PREVIEW));
    pointAt(field, share);
    expect(texts(field, ".legend span")[0]?.replaceAll("\u202f", " ")).toBe(expected);
    act(() => get(field.root, ".plot").dispatchEvent(new MouseEvent("pointerleave")));
    expect(texts(field, ".legend span")).toEqual(["Measured", "Forecast", "Usual pattern"]);
  });

  it("shows a value that never changes in the middle", async () => {
    const field = await show([[SENSOR]], () =>
      Promise.resolve({ ...PREVIEW, past: [5, 5], ahead: [5], sources: [null] })
    );
    expect(get(field.root, ".plot path").getAttribute("d")).toBe("M0.5 0.5L1.5 0.5");
    expect(texts(field, ".scale")).toEqual(["5 °C"]);
  });

  it("keeps every digit of a whole number, such as an air pressure", async () => {
    const field = await show([[SENSOR]], () =>
      Promise.resolve({
        ...PREVIEW,
        past: [1013.2, -1008.4],
        ahead: [0.1234, 21.37],
        sources: [null, null],
        unit: null,
      })
    );
    expect(texts(field, ".scale")).toEqual(["-1,008 – 1,013"]);
    pointAt(field, 0.6);
    expect(texts(field, ".legend b")).toEqual(["0.123"]);
    pointAt(field, 0.9);
    expect(texts(field, ".legend b")).toEqual(["21.4"]);
  });

  it("stays while a source is added, which says how much it is used once that is known", async () => {
    let answers = 0;
    const field = await show([[SENSOR, WEATHER]], () =>
      answers++ ? new Promise(() => undefined) : Promise.resolve(PREVIEW)
    );
    act(() => get(field.root, "[aria-label='Add another to Label 1, next days']").click());
    type(get<HTMLInputElement>(field.root, "input[aria-label='Label 1, next days, source 2']"), "sensor.solar");
    await wait();
    expect(texts(field, ".plot path")).toHaveLength(3);
    expect(texts(field, ".note").filter(Boolean)).toEqual([
      "Outdoor temperature",
      "Home temperature · used for 2 of the next 4 hours",
      "Solar",
    ]);
  });

  it("isn't that of an input that was removed", async () => {
    let answers = 0;
    const field = await show([[SENSOR], ["sensor.humidity"]], () =>
      answers++ ? new Promise(() => undefined) : Promise.resolve(PREVIEW)
    );
    expect(texts(field, ".plot path")).toHaveLength(3);
    act(() => get(field.root, "[aria-label='Remove Outdoor temperature']").click());
    await wait();
    expect(texts(field, ".plot")).toHaveLength(1);
    expect(texts(field, ".plot path")).toEqual([]);
  });

  it("keeps its place until there is an answer, and goes when there is nothing to show", async () => {
    expect(texts(await show([[SENSOR]], () => new Promise(() => undefined)), ".plot")).toHaveLength(1);
    document.body.replaceChildren();
    expect(texts(await show([[SENSOR]], () => Promise.resolve(null)), ".plot")).toEqual([]);
    document.body.replaceChildren();
    expect(texts(await show([[SENSOR]], () => Promise.reject(new Error("offline"))), ".plot")).toEqual([]);
  });

  it("is only there with history, and leaves out what is still being typed", async () => {
    const without = await show([[WEATHER]], () => Promise.resolve(PREVIEW));
    expect([without.asked, texts(without, ".plot")]).toEqual([[], []]);
    document.body.replaceChildren();

    const field = await show([[SENSOR, "sensor.hum"]], () => Promise.resolve(PREVIEW));
    expect(field.asked).toEqual([[SENSOR]]);
    type(get<HTMLInputElement>(field.root, "input[aria-label='Label 1, next days']"), "sensor.humi");
    await wait();
    expect(field.asked).toHaveLength(1);
    type(get<HTMLInputElement>(field.root, "input[aria-label='Label 1, next days']"), WEATHER);
    await wait();
    expect(field.asked.at(-1)).toEqual([SENSOR, WEATHER]);
  });
});

describe("the graph of what to forecast", () => {
  const showOutput = async (value: string, answer: () => Promise<unknown>): Promise<Mounted & { asked: unknown[] }> => {
    const asked: unknown[] = [];
    const callWS = (message: Record<string, unknown>): Promise<unknown> => {
      asked.push(message["input"]);
      return answer();
    };
    const hass = fakeHass({ callWS, config: { time_zone: "Australia/Sydney" } });
    const selector = { hafo_equations: { domains: ["sensor"] } };
    const field = mount("ha-selector-hafo_equations", { hass, selector, value: [value] });
    await wait();
    return { ...field, asked };
  };

  it("draws its history, and leaves the hours ahead empty", async () => {
    const field = await showOutput(SENSOR, () => Promise.resolve(PREVIEW));
    expect(field.asked).toEqual([[SENSOR]]);
    expect(Array.from(field.root.querySelectorAll(".plot path"), (line) => line.getAttribute("d"))).toEqual([
      "M0.5 1L1.5 0",
    ]);
    expect(texts(field, ".scale")).toEqual(["10 °C – 20 °C"]);
    expect(texts(field, "span.to-forecast")).toEqual(["To forecast"]);
    expect(get(field.root, "rect.to-forecast").getAttribute("x")).toBe("2");

    pointAt(field, 0);
    expect(texts(field, ".legend b")).toEqual(["10 °C"]);
    pointAt(field, 0.9);
    expect(texts(field, ".legend span")).toEqual(["Measured"]);
  });

  it("is only there with history, and once the equation is written", async () => {
    expect(texts(await showOutput(SENSOR, () => Promise.resolve(null)), ".plot")).toEqual([]);
    document.body.replaceChildren();
    const field = await showOutput("sensor.temp", () => Promise.resolve(PREVIEW));
    expect([field.asked, texts(field, ".plot")]).toEqual([[], []]);
  });
});
