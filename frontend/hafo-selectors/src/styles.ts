/** Styles for the selectors, drawn from Home Assistant's theme variables. */
export const SELECTOR_STYLES = `
:host {
  display: block;
  color: var(--primary-text-color);
  font-family: var(--ha-font-family-body, Roboto, sans-serif);
}
.field { display: flex; flex-direction: column; gap: 8px; }
.field.disabled { opacity: 0.6; }
.label { font-size: 0.875rem; color: var(--secondary-text-color); }
.helper { font-size: 0.75rem; color: var(--secondary-text-color); }
.icon { width: 18px; height: 18px; fill: currentColor; flex: none; }
.note { margin: 0; font-size: 0.8125rem; line-height: 1.4; color: var(--secondary-text-color); overflow-wrap: anywhere; }
.note:empty { display: none; }

.combobox input {
  box-sizing: border-box; width: 100%; height: 44px; padding: 0 12px; font: inherit; color: var(--primary-text-color);
  background: var(--input-fill-color, var(--secondary-background-color));
  border: none; border-bottom: 1px solid var(--input-idle-line-color, var(--secondary-text-color));
  border-radius: 4px 4px 0 0; text-overflow: ellipsis;
}
.combobox input::placeholder { color: var(--secondary-text-color); opacity: 1; }
.combobox input:focus-visible, button:focus-visible {
  outline: 2px solid var(--primary-color); outline-offset: 1px;
}

.options {
  margin-top: 4px; border: 1px solid var(--divider-color); border-radius: 8px; background: var(--card-background-color);
}
.options ul { list-style: none; margin: 0; padding: 4px 0; max-height: 280px; overflow-y: auto; }
.options ul:empty { display: none; }
.option {
  display: flex; flex-direction: column; padding: 6px 12px; cursor: pointer; border-left: 3px solid transparent;
}
.option:hover { background: var(--secondary-background-color); }
.option.active { background: var(--secondary-background-color); border-left-color: var(--primary-color); }
.option[aria-selected="true"] .entity-name { font-weight: 500; }
.options-note { font-size: 0.8125rem; color: var(--secondary-text-color); }
.options-note:not(:empty) { padding: 8px 12px; }

.entity-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.entity-id {
  font-size: 0.75rem; color: var(--secondary-text-color); overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}

.equations { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 8px; }
.equation-row { display: flex; align-items: flex-start; gap: 4px; }
.equation-row .combobox { flex: 1; min-width: 0; }
.equations .note { padding: 4px 12px 0; }
.inputs { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 12px; }
.input { padding: 12px; border: 1px solid var(--divider-color); border-radius: 8px; }
.input .hint { margin-bottom: 4px; }
.remove {
  display: inline-flex; align-items: center; justify-content: center; flex: none; width: 44px; height: 44px; padding: 0;
  border: none; border-radius: 50%; background: none; color: var(--secondary-text-color); cursor: pointer;
}
.remove:hover:not(:disabled) { background: var(--secondary-background-color); }
.remove:disabled { cursor: default; }
`;
