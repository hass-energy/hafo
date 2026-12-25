import { afterEach, describe, expect, it, vi } from "vitest";

import "./index";
import { registerElement, stopElementRetries } from "./register-element";
import { selectorElement } from "./selector-element";
import type { FieldContext } from "./selector-element";
import { act, get, mount } from "./test-helpers";

type Context = FieldContext<{ size: number }, string>;

afterEach(() => {
  document.body.replaceChildren();
});

describe("selectorElement", () => {
  const Field = vi.fn((context: Context) => (
    <button type="button" onClick={() => context.onChange("new")}>
      {context.label} {context.value} {context.config.size}
    </button>
  ));

  it("takes properties set before it was defined, and shows later changes", () => {
    const element = document.createElement("test-late") as HTMLElement & Record<string, unknown>;
    Object.assign(element, { selector: { kind: { size: 3 } }, value: "old", label: "Label" });
    document.body.append(element);
    act(() => customElements.define("test-late", selectorElement("kind", Field)));

    const root = element.shadowRoot!;
    expect(get(root, "button").textContent).toBe("Label old 3");
    act(() => {
      element["label"] = "Other";
      element["helper"] = "Help";
      element["required"] = true;
      element["disabled"] = true;
    });
    expect(get(root, "button").textContent).toBe("Other old 3");
    expect(Field.mock.lastCall?.[0]).toMatchObject({ helper: "Help", required: true, disabled: true });
  });

  it("reports a change with an event that leaves the shadow root", () => {
    customElements.define("test-change", selectorElement("kind", Field));
    const element = document.createElement("test-change") as HTMLElement & Record<string, unknown>;
    Object.assign(element, { selector: { kind: { size: 3 } } });
    document.body.append(element);
    const onChange = vi.fn();
    document.addEventListener("value-changed", onChange, { once: true });
    act(() => get(element.shadowRoot!, "button").click());

    expect((onChange.mock.lastCall?.[0] as CustomEvent).detail).toEqual({ value: "new" });
    expect(element["value"]).toBe("new");
  });

  it.each([
    ["plain text", "Help"],
    ["the template a setup form wraps it in", { strings: ["<ha-markdown .content=", ">"], values: ["Help"] }],
  ])("shows the help it is given as %s", (_, helper) => {
    const { root } = mount("ha-selector-hafo_equations", {
      selector: { hafo_equations: { domains: [] } },
      helper,
    });
    expect(get(root, ".helper").textContent).toBe("Help");
  });

  it("renders nothing for a selector of another type", () => {
    customElements.define("test-other", selectorElement("kind", Field));
    const element = Object.assign(document.createElement("test-other"), { selector: { other: {} } });
    document.body.append(element);

    expect(element.shadowRoot).toBeNull();
  });
});

describe("registerElement", () => {
  it("registers the element again when the registry is replaced, for a while", () => {
    vi.useFakeTimers();
    const defined = new Map<string, CustomElementConstructor>();
    vi.stubGlobal("customElements", {
      get: (tag: string) => defined.get(tag),
      define: (tag: string, constructor: CustomElementConstructor) => defined.set(tag, constructor),
    });
    registerElement("test-replaced", HTMLElement);
    expect(defined.has("test-replaced")).toBe(true);

    defined.clear();
    vi.advanceTimersByTime(50);
    expect(defined.has("test-replaced")).toBe(true);

    vi.advanceTimersByTime(60_000);
    defined.clear();
    vi.advanceTimersByTime(60_000);
    expect(defined.has("test-replaced")).toBe(false);
    stopElementRetries();
    vi.unstubAllGlobals();
    vi.useRealTimers();
  });
});
