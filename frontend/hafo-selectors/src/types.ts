/** The config of the `hafo_equations` selector. */
export interface EquationsSelectorConfig {
  /** Domains of the entities offered. */
  domains: string[];
}

/** The config of the `hafo_inputs` selector. */
export interface InputsSelectorConfig extends EquationsSelectorConfig {
  /** Attributes that an entity has a forecast in. */
  forecast_attributes: string[];
}

/** Equations for the same thing, each of which tells what it was, what it is going to be, or both. */
export type Input = string[];

/** The config each selector type takes. */
export interface SelectorConfigs {
  hafo_equations: EquationsSelectorConfig;
  hafo_inputs: InputsSelectorConfig;
}

export interface EntityStateLike {
  state: string;
  attributes: Record<string, unknown>;
}

/** The parts of Home Assistant's `hass` object the selectors use. */
export interface SelectorHass {
  states: Record<string, EntityStateLike | undefined>;
  language?: string;
  config?: { time_zone: string };
  /** Return the translation of a key, or "" when there is none. */
  localize: (key: string, values?: Record<string, string>) => string;
  /** Ask Home Assistant something over its websocket. */
  callWS: (message: Record<string, unknown>) => Promise<unknown>;
}
