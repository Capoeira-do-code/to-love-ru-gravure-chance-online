"use strict";
// CSS alone handles the switch. Persist the Club theme when storage is available.
(() => {
  const studio = document.getElementById("studio");
  function readTheme() {
    try { studio.checked = localStorage.getItem("tlr-theme") !== "sakura"; } catch {}
  }
  readTheme();
  window.addEventListener("pageshow", readTheme);
  window.addEventListener("storage", (event) => {
    if (event.key === "tlr-theme") readTheme();
  });
  studio.addEventListener("change", () => {
    try { localStorage.setItem("tlr-theme", studio.checked ? "studio" : "sakura"); } catch {}
  });
})();
