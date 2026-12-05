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

/* Landing-page weather picker: chip opens a searchable city list, the
   refresh button cycles the suggestion note. Purely presentational on the
   landing page; the dashboard wires the same markup to the server. */
(function () {
  "use strict";
  document.addEventListener("DOMContentLoaded", function () {
    var bar = document.querySelector("[data-wx]");
    if (!bar) return;

    var pop = bar.querySelector("[data-wx-pop]");
    var input = bar.querySelector("[data-wx-q]");
    var list = bar.querySelector("[data-wx-list]");
    var chip = bar.querySelector("[data-wx-open]");
    var cityOut = bar.querySelector("[data-wx-city]");
    var condOut = bar.querySelector("[data-wx-cond]");

    function close() { pop.hidden = true; }
    function open() {
      pop.hidden = false;
      if (input) { input.value = ""; filter(""); input.focus(); }
    }

    chip.addEventListener("click", function (e) {
      e.stopPropagation();
      pop.hidden ? open() : close();
    });

    document.addEventListener("click", function (e) {
      if (!bar.contains(e.target)) close();
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") close();
    });

    function filter(term) {
      var q = term.trim().toLowerCase();
      list.querySelectorAll(".wx-row").forEach(function (row) {
        row.style.display = row.dataset.city.toLowerCase().indexOf(q) > -1 ? "" : "none";
      });
    }
    if (input) input.addEventListener("input", function () { filter(input.value); });

    list.addEventListener("click", function (e) {
      var row = e.target.closest(".wx-row");
      if (!row) return;
      list.querySelectorAll(".wx-row").forEach(function (r) { r.classList.remove("on"); });
      row.classList.add("on");
      cityOut.textContent = row.dataset.city;
      condOut.textContent = row.dataset.cond;
      close();
    });

    bar.querySelector("[data-wx-refresh]").addEventListener("click", function () {
      var icon = this.querySelector("svg");
      if (icon) {
        icon.style.transition = "transform .45s ease";
        icon.style.transform = "rotate(360deg)";
        setTimeout(function () { icon.style.transition = "none"; icon.style.transform = "none"; }, 460);
      }
    });
  });
})();
