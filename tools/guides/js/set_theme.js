/**
 * Switch between the light and the dark theme, as the profile page does.
 *
 * An open dialog keeps the state it was opened with, as the theme can't
 * normally change behind it, so anything that still has the other theme's is
 * given the new one.
 */
(dark) => {
  const root = document.querySelector("home-assistant");
  root.dispatchEvent(new CustomEvent("settheme", { detail: { dark } }));
  const visit = (node) => {
    for (const el of node.querySelectorAll("*")) {
      if (el.hass && el.hass.themes?.darkMode !== root.hass.themes.darkMode) {
        el.hass = root.hass;
        el.requestUpdate?.();
      }
      if (el.shadowRoot) visit(el.shadowRoot);
    }
  };
  visit(document);
};
