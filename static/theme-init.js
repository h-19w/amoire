/* Runs before first paint so the saved theme does not flash.
   External file because the Content-Security-Policy forbids inline script. */
(function () {
  try {
    var saved = localStorage.getItem("amoire-theme");
    if (saved === "night" || saved === "day") {
      document.documentElement.setAttribute("data-theme", saved);
    } else if (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches) {
      document.documentElement.setAttribute("data-theme", "night");
    }
  } catch (e) {
    /* private mode: fall through to the light default */
  }
})();
