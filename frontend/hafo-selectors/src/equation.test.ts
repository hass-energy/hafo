import { describe, expect, it } from "vitest";

import { isSearch, termAt, withNames } from "./equation";
import { fakeHass } from "./test-helpers";

describe("termAt", () => {
  it.each([
    ["house lo", 8, { text: "house lo", start: 0, end: 8 }],
    ["sensor.a - ac ph + 2", 12, { text: "ac ph", start: 11, end: 16 }],
    ["sensor.a - (ac)", 14, { text: "ac", start: 12, end: 14 }],
    ["sensor.a - ", 11, { text: "", start: 11, end: 11 }],
    ["", 0, { text: "", start: 0, end: 0 }],
  ])("finds what is between the symbols in %j at %i", (equation, position, term) => {
    expect(termAt(equation, position)).toEqual(term);
  });
});

describe("isSearch", () => {
  it.each([
    ["sensor.solar", false],
    ["sensor.sol", true],
    ["House", true],
    ["2.5", false],
    ["", false],
  ])("%j: %s", (text, expected) => {
    expect(isSearch(fakeHass(), { text, start: 0, end: text.length })).toBe(expected);
  });
});

describe("withNames", () => {
  it.each([
    ["sensor.source", "House load"],
    ["sensor.source - (sensor.solar + sensor.gone) * 2 / 3", "House load − (Solar + sensor.gone) × 2 ÷ 3"],
    [" ", ""],
  ])("reads %j as %j", (equation, expected) => {
    expect(withNames(fakeHass(), equation)).toBe(expected);
  });

  it("leaves the symbols in a name as they are", () => {
    const states = { "sensor.ac": { state: "1", attributes: { friendly_name: "A/C - upstairs" } } };
    expect(withNames(fakeHass({ states }), "sensor.ac / 2")).toBe("A/C - upstairs ÷ 2");
  });
});
