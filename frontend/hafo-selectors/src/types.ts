/** The config of the `hafo_equations` selector. */
export interface EquationsSelectorConfig {
  /** Domains of the entities offered. */
  domains: string[];
}

/** The config each selector type takes. */
export interface SelectorConfigs {
  hafo_equations: EquationsSelectorConfig;
}

export interface EntityStateLike {
  state: string;
  attributes: Record<string, unknown>;
}

/** The parts of Home Assistant's `hass` object the selectors use. */
export interface SelectorHass {
  states: Record<string, EntityStateLike | undefined>;
  language?: string;
  /** Return the translation of a key, or "" when there is none. */
  localize: (key: string, values?: Record<string, string>) => string;
}
