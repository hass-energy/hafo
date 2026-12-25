import { describe, expect, it, vi } from "vitest";

import { translate } from "./i18n";
import { fakeHass } from "./test-helpers";

describe("translate", () => {
  it("uses Home Assistant's translation, and passes it the placeholders", () => {
    const localize = vi.fn(() => "Entferne Lampe");
    expect(translate(fakeHass({ localize }), "equations.options.remove", { name: "Lampe" })).toBe("Entferne Lampe");
    expect(localize).toHaveBeenCalledWith("component.hafo.selector.equations.options.remove", { name: "Lampe" });
  });

  it("falls back to English when there is no translation", () => {
    expect(translate(fakeHass(), "equations.options.remove", { name: "{name} $& <b>" })).toBe("Remove {name} $& <b>");
    expect(translate(fakeHass({ localize: (key) => key }), "entities.options.no_matches")).toBe("No matching entities");
    expect(translate(null, "entities.options.no_matches")).toBe("No matching entities");
  });
});
