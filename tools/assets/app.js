(function () {
  "use strict";

  // Mobile menu
  var toggle = document.querySelector(".menu-toggle");
  var menu = document.getElementById("menu");
  if (toggle && menu) {
    var closeMenu = function () {
      menu.classList.remove("open");
      toggle.setAttribute("aria-expanded", "false");
    };
    toggle.addEventListener("click", function () {
      var open = menu.classList.toggle("open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
    menu.addEventListener("click", function (event) {
      if (event.target.closest("a")) closeMenu();
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && menu.classList.contains("open")) {
        closeMenu();
        toggle.focus();
      }
    });
  }

  // Every code block is a prompt: give it a copy button.
  // Hand-written blocks already sit inside .promptbox and stay as they are.
  var counter = 0;
  document.querySelectorAll("pre").forEach(function (block) {
    if (block.closest(".promptbox")) return;
    if (!block.id) block.id = "block-" + counter++;
    var box = document.createElement("div");
    box.className = "promptbox";
    block.parentNode.insertBefore(box, block);
    box.appendChild(block);
    var button = document.createElement("button");
    button.type = "button";
    button.className = "copy";
    button.setAttribute("data-copy", "#" + block.id);
    button.setAttribute("aria-label", "Copiar este bloco");
    button.textContent = "Copiar";
    box.appendChild(button);
  });

  // Copy buttons
  document.querySelectorAll("[data-copy]").forEach(function (button) {
    button.addEventListener("click", function () {
      var target = document.querySelector(button.getAttribute("data-copy"));
      if (!target) return;
      var text = target.innerText || target.textContent || "";
      var done = function () {
        var before = button.textContent;
        button.textContent = "Copiado";
        button.setAttribute("data-state", "done");
        setTimeout(function () {
          button.textContent = before;
          button.removeAttribute("data-state");
        }, 1800);
      };
      var failed = function () {
        button.textContent = "Seleccione e copie";
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done, function () {
          var area = document.createElement("textarea");
          area.value = text;
          document.body.appendChild(area);
          area.select();
          try { document.execCommand("copy"); done(); } catch (e) { failed(); }
          document.body.removeChild(area);
        });
      } else {
        var area = document.createElement("textarea");
        area.value = text;
        document.body.appendChild(area);
        area.select();
        try { document.execCommand("copy"); done(); } catch (e) { failed(); }
        document.body.removeChild(area);
      }
    });
  });

  // Match the catalogue locally, including archive references and URLs.
  var filters = document.querySelectorAll("[data-filter]");
  var sources = Array.from(document.querySelectorAll(".source"));
  var query = document.getElementById("source-query");
  var region = document.getElementById("source-region");
  if (filters.length && sources.length && query && region) {
    var normalize = function (value) {
      return value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
    };
    var level = "all";
    var index = sources.map(function (row) { return normalize(row.textContent); });
    var regions = Array.from(new Set(sources.map(function (row) { return row.dataset.region; })));
    regions.sort(function (a, b) { return a.localeCompare(b, "pt"); });
    regions.forEach(function (name) { region.add(new Option(name, name)); });
    var apply = function () {
      var tokens = normalize(query.value).split(/\s+/);
      var visible = 0;
      sources.forEach(function (row, i) {
        var match = (level === "all" || row.dataset.level === level) &&
          (!region.value || row.dataset.region === region.value) &&
          tokens.every(function (term) { return index[i].includes(term); });
        row.classList.toggle("hidden", !match);
        if (match) visible++;
      });
      document.getElementById("source-count").textContent = String(visible);
      filters.forEach(function (b) {
        b.setAttribute("aria-pressed", String(b.dataset.filter === level));
      });
    };
    filters.forEach(function (button) {
      button.addEventListener("click", function () { level = button.dataset.filter; apply(); });
    });
    query.addEventListener("input", apply);
    region.addEventListener("change", apply);
    document.getElementById("source-clear").addEventListener("click", function () {
      query.value = region.value = "";
      level = "all";
      apply();
      query.focus();
    });
    apply();
  }

  // Mark the current link in the menu
  var here = location.pathname.replace(/index\.html$/, "");
  document.querySelectorAll("nav.menu a").forEach(function (a) {
    var destination = new URL(a.href, location.href).pathname.replace(/index\.html$/, "");
    if (destination === here) a.setAttribute("aria-current", "page");
  });
})();
