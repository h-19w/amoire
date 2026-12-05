/* Theme switch and the ⌘K / Ctrl-K shortcut for the closet search. */
(function () {
  "use strict";

  var root = document.documentElement;

  function isNight() {
    return root.getAttribute("data-theme") === "night";
  }

  function paintToggle(button) {
    button.setAttribute("aria-pressed", isNight() ? "true" : "false");
    button.setAttribute("title", isNight() ? "Switch to day" : "Switch to night");
  }

  document.addEventListener("DOMContentLoaded", function () {
    var button = document.querySelector("[data-theme-toggle]");
    if (button) {
      paintToggle(button);
      button.addEventListener("click", function () {
        var next = isNight() ? "day" : "night";
        root.setAttribute("data-theme", next);
        try { localStorage.setItem("amoire-theme", next); } catch (e) {}
        paintToggle(button);
      });
    }

    // ⌘K / Ctrl-K focuses the search field if the page has one
    document.addEventListener("keydown", function (event) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        var field = document.querySelector(".nav-search input, .filterbar input[type=search]");
        if (field) { event.preventDefault(); field.focus(); field.select(); }
      }
    });
  });
})();
