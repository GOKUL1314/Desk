(() => {
  const key = "askpg_theme";
  const systemDark = window.matchMedia("(prefers-color-scheme: dark)");
  let preference;
  try {
    const stored = localStorage.getItem(key);
    if (stored === "light" || stored === "dark") preference = stored;
  } catch {
    // Storage can be unavailable in private browsing.
  }

  function applyTheme() {
    const theme = preference || (systemDark.matches ? "dark" : "light");
    document.documentElement.dataset.theme = theme;
    const button = document.getElementById("theme-toggle");
    if (button) {
      button.title = theme === "dark" ? "Switch to light theme" : "Switch to dark theme";
      button.setAttribute("aria-label", button.title);
    }
  }

  // Apply the palette before the stylesheet loads to avoid a bright flash.
  applyTheme();
  systemDark.addEventListener("change", applyTheme);
  document.addEventListener("DOMContentLoaded", () => {
    applyTheme();
    document.getElementById("theme-toggle").addEventListener("click", () => {
      preference = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      applyTheme();
      try {
        localStorage.setItem(key, preference);
      } catch {
        // The choice still applies for the lifetime of the page.
      }
    });
  });
})();
