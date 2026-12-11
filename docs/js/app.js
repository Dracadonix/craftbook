/*
  Craftbook front end. Plain JavaScript, no libraries.

  - Loads data/catalog.json (made by `python -m scraper build`). The Fixitbook
    page (fixitbook.html) uses the same script with its own data file and its
    own saved list, set by data-catalog and data-storage-key on <body>.
  - Search and filters run in the browser.
  - Saved projects, statuses, notes and checklists live in localStorage
    (this browser only). Nothing is sent anywhere.
  - All text from the data is inserted with textContent, never as HTML.
*/
(function () {
  "use strict";

  var PAGE = document.body.dataset;
  var STORAGE_KEY = PAGE.storageKey || "craftbook.saved.v1";
  var CATALOG_URL = PAGE.catalog || "data/catalog.json";
  var NOUN = PAGE.noun || "projects";
  var PAGE_SIZE = 30;
  var STATUSES = [
    ["saved", "Saved for later"], ["planning", "Planning"], ["ready", "Ready to start"],
    ["in_progress", "In progress"], ["paused", "Paused"], ["completed", "Completed"], ["abandoned", "Abandoned"]
  ];

  var catalog = { items: [], sources: {}, categories: [] };
  var hobbyNames = {}, categoryNames = {};
  var shown = PAGE_SIZE;
  var lastResults = [];

  function $(sel, root) { return (root || document).querySelector(sel); }
  function el(tag, text, className) {
    var node = document.createElement(tag);
    if (text != null) node.textContent = text;
    if (className) node.className = className;
    return node;
  }
  function safeUrl(url) { return /^https?:\/\//i.test(url || "") ? url : null; }

  /* ---------------- Saved projects (localStorage) ---------------- */

  function loadSaved() {
    try { return JSON.parse(localStorage.getItem(STORAGE_KEY)) || {}; } catch (e) { return {}; }
  }
  var saved = loadSaved();
  function persist() {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(saved)); } catch (e) { /* storage full or blocked */ }
    $("#saved-count").textContent = Object.keys(saved).length ? "(" + Object.keys(saved).length + ")" : "";
  }
  function toggleSave(item) {
    if (saved[item.id]) {
      delete saved[item.id];
    } else {
      saved[item.id] = {
        id: item.id, title: item.title, url: item.url, source: item.source, hobby: item.hobby,
        status: "saved", notes: "", started: "", completed: "", checklist: {},
        materials: (item.materials || []).concat(item.tools || []), savedAt: new Date().toISOString()
      };
    }
    persist();
  }

  /* ---------------- Views ---------------- */

  /* "Guides" is the Discover view with the Type filter set to guides. */
  var DISCOVER_TEXT = null, wasGuides = false;
  function showView() {
    var name = (location.hash || "#discover").slice(1);
    var guides = name === "guides";
    if (guides) name = "discover";
    if (!document.querySelector('[data-view="' + name + '"]')) name = "discover";
    document.querySelectorAll("[data-view]").forEach(function (v) { v.hidden = v.dataset.view !== name; });
    if (name === "discover") {
      var h1 = $("#discover-title"), lead = $("#view-discover .lead");
      if (!DISCOVER_TEXT) DISCOVER_TEXT = [h1.textContent, lead.textContent];
      h1.textContent = guides ? "Guides" : DISCOVER_TEXT[0];
      lead.textContent = guides
        ? "How-to guides and learning books: techniques, tips and references for each craft. Every entry links to its original source."
        : DISCOVER_TEXT[1];
      var typeSelect = $("#f-type");
      if (catalog && typeSelect) {
        if (guides) typeSelect.value = "guide";
        else if (typeSelect.value === "guide" && wasGuides) typeSelect.value = "";
        shown = PAGE_SIZE; render();
      }
      wasGuides = guides;
      name = guides ? "guides" : "discover";
    }
    document.querySelectorAll("[data-view-link]").forEach(function (a) {
      if (a.dataset.viewLink === name) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
    });
    if (name === "saved") renderSaved();
    var nav = $("#site-nav"), toggle = $(".nav-toggle");
    if (!toggle.hidden) { nav.dataset.collapsed = "true"; toggle.setAttribute("aria-expanded", "false"); }
  }

  function setupNav() {
    var toggle = $(".nav-toggle"), nav = $("#site-nav");
    toggle.hidden = false;
    nav.dataset.collapsed = "true";
    toggle.addEventListener("click", function () {
      var open = toggle.getAttribute("aria-expanded") === "true";
      toggle.setAttribute("aria-expanded", String(!open));
      nav.dataset.collapsed = String(open);
    });
    window.addEventListener("hashchange", function () { showView(); $("#main").focus(); });
  }

  /* ---------------- Search and filters ---------------- */

  function fillSelect(select, options) {
    var keep = select.value;
    while (select.options.length > 1) select.remove(1);
    options.forEach(function (o) { select.add(new Option(o[1], o[0])); });
    if (options.some(function (o) { return o[0] === keep; })) select.value = keep;
  }

  function setupFilters() {
    fillSelect($("#f-category"), catalog.categories.map(function (c) { return [c.slug, c.name]; }));
    fillSelect($("#f-source"), Object.keys(catalog.sources).filter(function (k) {
      return catalog.items.some(function (i) { return i.source === k; });
    }).map(function (k) { return [k, catalog.sources[k].name]; }));
    updateHobbyOptions();
    setupCuisineOptions();
    setupAllergenOptions();
    setupTypeOptions();
    setupEraOptions();
    $("#f-nutrition").closest(".field").hidden = !catalog.items.some(function (i) { return i.nutrition; });

    var form = $("#filters");
    var timer;
    form.addEventListener("input", function (e) {
      if (e.target.id === "f-category") updateHobbyOptions();
      clearTimeout(timer);
      timer = setTimeout(function () { shown = PAGE_SIZE; render(); }, 150);
    });
    form.addEventListener("submit", function (e) { e.preventDefault(); });
    form.addEventListener("reset", function () {
      setTimeout(function () { updateHobbyOptions(); shown = PAGE_SIZE; render(); }, 0);
    });
    $("#show-more").addEventListener("click", function () {
      var firstNew = shown;
      shown += PAGE_SIZE;
      render();
      var link = document.querySelectorAll("#results .card__link")[firstNew];
      if (link) link.focus();
    });
  }

  function updateHobbyOptions() {
    var cat = $("#f-category").value;
    var counts = {};
    catalog.items.forEach(function (i) { counts[i.hobby] = (counts[i.hobby] || 0) + 1; });
    var options = [];
    catalog.categories.forEach(function (c) {
      if (cat && c.slug !== cat) return;
      c.hobbies.forEach(function (h) {
        if (counts[h.slug]) options.push([h.slug, h.name + " (" + counts[h.slug] + ")"]);
      });
    });
    fillSelect($("#f-hobby"), options);
  }

  /* Cuisine: one list grouped by region, e.g. "Asian" > "Japanese". */
  function setupCuisineOptions() {
    var select = $("#f-cuisine");
    var regionCounts = {}, cuisineCounts = {};
    catalog.items.forEach(function (i) {
      if (!i.cuisine) return;
      regionCounts[i.cuisine.region] = (regionCounts[i.cuisine.region] || 0) + 1;
      cuisineCounts[i.cuisine.name] = (cuisineCounts[i.cuisine.name] || 0) + 1;
    });
    (catalog.cuisines || []).forEach(function (region) {
      if (!regionCounts[region.name]) return;
      var group = document.createElement("optgroup");
      group.label = region.name;
      group.appendChild(new Option("All " + region.name + " (" + regionCounts[region.name] + ")", "r:" + region.name));
      region.cuisines.forEach(function (name) {
        if (cuisineCounts[name]) group.appendChild(new Option(name + " (" + cuisineCounts[name] + ")", "c:" + name));
      });
      select.appendChild(group);
    });
    select.closest(".field").hidden = !Object.keys(regionCounts).length;
  }

  /* Type: recipes, patterns, books, guides, projects. */
  var TYPE_SINGULAR = { recipe: "Recipe", pattern: "Pattern", book: "Book", guide: "Guide", project: "Project" };
  var TYPE_NAMES = { recipe: "Recipes", pattern: "Patterns", book: "Books", guide: "Guides", project: "Projects" };
  function setupTypeOptions() {
    var counts = {};
    catalog.items.forEach(function (i) { if (i.project_type) counts[i.project_type] = (counts[i.project_type] || 0) + 1; });
    var select = $("#f-type");
    Object.keys(TYPE_NAMES).forEach(function (t) {
      if (counts[t] || t === "guide") select.appendChild(new Option(TYPE_NAMES[t] + " (" + (counts[t] || 0).toLocaleString() + ")", t));
    });
    if (location.hash === "#guides") select.value = "guide";
  }

  /* Era: themes (e.g. Great Depression) and decades, from real publication years only. */
  var eraNames = {};
  function setupEraOptions() {
    var select = $("#f-era");
    var themeCounts = {}, decadeCounts = {};
    catalog.items.forEach(function (i) {
      if (!i.era) return;
      (i.era.themes || []).forEach(function (t) { themeCounts[t] = (themeCounts[t] || 0) + 1; });
      if (i.era.decade) decadeCounts[i.era.decade] = (decadeCounts[i.era.decade] || 0) + 1;
    });
    var themes = document.createElement("optgroup"); themes.label = "Periods";
    (catalog.eras || []).forEach(function (t) {
      eraNames[t.key] = t.name;
      if (themeCounts[t.key]) themes.appendChild(new Option(t.name + " (" + themeCounts[t.key].toLocaleString() + ")", "t:" + t.key));
    });
    if (themes.children.length) select.appendChild(themes);
    var decades = document.createElement("optgroup"); decades.label = "Published in";
    Object.keys(decadeCounts).sort(function (a, b) {
      var ma = a.indexOf("Modern") === 0, mb = b.indexOf("Modern") === 0;
      if (ma !== mb) return ma ? -1 : 1;
      return parseInt(b, 10) - parseInt(a, 10);
    }).forEach(function (d) {
      decades.appendChild(new Option(d + " (" + decadeCounts[d].toLocaleString() + ")", "d:" + d));
    });
    if (decades.children.length) select.appendChild(decades);
    select.closest(".field").hidden = !select.options.length || select.options.length < 2;
  }

  /* Allergens: tick the ones to avoid. */
  var allergenNames = {};
  function setupAllergenOptions() {
    var list = catalog.allergens || [];
    var box = $("#allergen-options");
    list.forEach(function (a) {
      allergenNames[a.key] = a.name;
      var wrap = el("div", null, "field field--check");
      var input = document.createElement("input");
      input.type = "checkbox"; input.id = "allergen-" + a.key; input.name = "allergen"; input.value = a.key;
      var label = el("label", a.name); label.htmlFor = input.id;
      wrap.appendChild(input); wrap.appendChild(label); box.appendChild(wrap);
    });
    $("#allergen-filter").hidden = !list.length;
    $("#diet-filter").hidden = !list.length;
    // The Diet boxes are shortcuts for the matching allergen boxes.
    document.querySelectorAll("#diet-filter input").forEach(function (diet) {
      var twin = $("#allergen-" + diet.dataset.allergen);
      if (!twin) { diet.closest(".field").hidden = true; return; }
      diet.addEventListener("change", function () { twin.checked = diet.checked; });
      twin.addEventListener("change", function () { diet.checked = twin.checked; });
    });
  }

  function avoidedAllergens() {
    return Array.prototype.map.call(document.querySelectorAll("#allergen-options input:checked"), function (b) { return b.value; });
  }

  function searchText(item) {
    if (!item._text) {
      item._text = [item.title, item.description, (item.creator || {}).name, hobbyNames[item.hobby],
        (item.tags || []).join(" "), (item.materials || []).join(" "), (item.tools || []).join(" "),
        item.cuisine ? item.cuisine.name + " " + item.cuisine.region : ""]
        .join(" ").toLowerCase();
    }
    return item._text;
  }

  function filtered() {
    var q = $("#q").value.trim().toLowerCase();
    var words = q ? q.split(/\s+/) : [];
    var cat = $("#f-category").value, hobby = $("#f-hobby").value, source = $("#f-source").value;
    var cuisine = $("#f-cuisine").value, type = $("#f-type").value, era = $("#f-era").value;
    var nutrition = $("#f-nutrition").value;
    var needMaterials = $("#f-materials").checked;
    var avoid = avoidedAllergens();
    var sort = $("#f-sort").value;
    var results = catalog.items.filter(function (i) {
      if (cat && i.category !== cat) return false;
      if (hobby && i.hobby !== hobby) return false;
      if (source && i.source !== source) return false;
      if (type && i.project_type !== type) return false;
      if (nutrition) {
        // Only real nutrition facts printed by the source; nothing is estimated.
        var n = i.nutrition;
        if (!n) return false;
        var protein = typeof n.protein_g === "number" && n.protein_g >= 20;
        var light = typeof n.calories === "number" && n.calories < 400;
        if ((nutrition === "protein" || nutrition === "both") && !protein) return false;
        if ((nutrition === "light" || nutrition === "both") && !light) return false;
      }
      if (era) {
        if (!i.era) return false;
        if (era.indexOf("t:") === 0 ? (i.era.themes || []).indexOf(era.slice(2)) === -1 : i.era.decade !== era.slice(2)) return false;
      }
      if (cuisine) {
        if (!i.cuisine) return false;
        if (cuisine.indexOf("r:") === 0 ? i.cuisine.region !== cuisine.slice(2) : i.cuisine.name !== cuisine.slice(2)) return false;
      }
      if (needMaterials && !(i.materials && i.materials.length)) return false;
      if (avoid.length) {
        var a = i.allergens;
        if (!a) return false;
        var free = a.labelled_free || [];
        if (!a.checked && !avoid.every(function (k) { return free.indexOf(k) !== -1; })) return false;
        if (avoid.some(function (k) { return a.found.indexOf(k) !== -1 || (a.may && a.may[k]); })) return false;
      }
      if (!words.length) return true;
      var text = searchText(i);
      return words.every(function (w) { return text.indexOf(w) !== -1; });
    });
    if (sort === "title") {
      results.sort(function (a, b) { return a.title.localeCompare(b.title); });
    } else if (sort === "newest") {
      results.sort(function (a, b) { return (b.first_seen || "").localeCompare(a.first_seen || ""); });
    } else if (words.length) {
      results.forEach(function (i) {
        var t = i.title.toLowerCase();
        i._score = words.reduce(function (s, w) { return s + (t.indexOf(w) !== -1 ? 2 : 0) + (t.indexOf(w) === 0 ? 1 : 0); }, 0);
      });
      results.sort(function (a, b) { return b._score - a._score || a.title.localeCompare(b.title); });
    }
    return results;
  }

  /* ---------------- Rendering ---------------- */

  function buildCard(item) {
    var node = $("#card-template").content.firstElementChild.cloneNode(true);
    var category = categoryNames[item.category] || "";
    $(".card__kicker", node).textContent = [hobbyNames[item.hobby], TYPE_SINGULAR[item.project_type] || category].filter(Boolean).join(" · ");
    var link = $(".card__link", node);
    link.textContent = item.title;
    var url = safeUrl(item.url);
    if (url) link.href = url;
    link.setAttribute("aria-label", item.title + " (opens the original site in a new tab)");
    var creator = (item.creator || {}).name;
    var sourceName = (catalog.sources[item.source] || {}).name || item.source;
    $(".card__meta", node).textContent = (creator ? "By " + creator + " · " : "") + "from " + sourceName;
    var cuisineLine = $(".card__cuisine", node);
    if (item.cuisine) {
      cuisineLine.appendChild(el("strong", "From: "));
      cuisineLine.appendChild(document.createTextNode(
        item.cuisine.name.indexOf("Other ") === 0 ? item.cuisine.region : item.cuisine.name + " (" + item.cuisine.region + ")"));
    } else cuisineLine.remove();
    var allergenLine = $(".card__allergens", node);
    var al = item.allergens;
    if (al && al.found.length) {
      allergenLine.appendChild(el("strong", "Contains: "));
      allergenLine.appendChild(document.createTextNode(al.found.map(function (k) { return allergenNames[k] || k; }).join(", ")));
      allergenLine.classList.add("card__allergens--found");
    } else if (al && al.checked && !Object.keys(al.may || {}).length) {
      allergenLine.textContent = "No common allergens found in the ingredient list";
    } else allergenLine.remove();
    var mayLine = $(".card__may", node);
    var mayKeys = al ? Object.keys(al.may || {}) : [];
    if (mayKeys.length) {
      mayLine.appendChild(el("strong", "May contain: "));
      mayLine.appendChild(document.createTextNode(mayKeys.map(function (k) {
        return (allergenNames[k] || k) + " (check the " + al.may[k] + ")";
      }).join(", ")));
      mayLine.classList.add("card__allergens--found");
    } else mayLine.remove();
    var freeLine = $(".card__free", node);
    var freeKeys = al ? (al.labelled_free || []).filter(function (k) { return k === "milk" || k === "wheat"; }) : [];
    if (freeKeys.length) {
      freeLine.textContent = "Listed as " + freeKeys.map(function (k) { return k === "milk" ? "dairy-free" : "gluten-free"; }).join(" and ") +
        " by " + ((catalog.sources[item.source] || {}).name || "its source");
    } else freeLine.remove();
    var nutritionLine = $(".card__nutrition", node);
    var nf = item.nutrition;
    if (nf && (typeof nf.calories === "number" || typeof nf.protein_g === "number")) {
      var parts = [];
      if (typeof nf.calories === "number") parts.push(nf.calories + " calories");
      if (typeof nf.protein_g === "number") parts.push(nf.protein_g + " g protein");
      if (typeof nf.carbohydrates_g === "number") parts.push(nf.carbohydrates_g + " g carbs");
      if (typeof nf.total_fat_g === "number") parts.push(nf.total_fat_g + " g fat");
      nutritionLine.appendChild(el("strong", "Per serving: "));
      nutritionLine.appendChild(document.createTextNode(parts.join(" · ")));
    } else nutritionLine.remove();
    var eraLine = $(".card__era", node);
    if (item.era && (item.era.year || (item.era.themes || []).length)) {
      var bits = [];
      if (item.era.year) bits.push("Published " + item.era.year);
      (item.era.themes || []).forEach(function (t) { if (eraNames[t]) bits.push(eraNames[t]); });
      eraLine.appendChild(el("strong", "Era: "));
      eraLine.appendChild(document.createTextNode(bits.join(" · ")));
    } else eraLine.remove();
    var desc = $(".card__desc", node);
    if (item.description) desc.textContent = item.description; else desc.remove();

    var facts = [];
    if (item.difficulty) facts.push("Difficulty " + item.difficulty);
    if (item.estimated_time) facts.push(item.estimated_time);
    if (item.servings) facts.push("Serves " + item.servings);
    var tags = $(".tag-list", node);
    facts.concat((item.tags || []).slice(0, 4)).forEach(function (t) { tags.appendChild(el("li", t, "tag")); });
    if (!tags.children.length) tags.remove();

    var details = $(".card__details", node);
    var body = $(".card__details-body", node);
    if ((item.materials || []).length) {
      body.appendChild(el("h3", item.project_type === "recipe" ? "Ingredients" : "Materials", "h4"));
      var ml = el("ul"); item.materials.forEach(function (m) { ml.appendChild(el("li", m)); }); body.appendChild(ml);
    }
    if ((item.tools || []).length) {
      body.appendChild(el("h3", "Tools and equipment", "h4"));
      var tl = el("ul"); item.tools.forEach(function (m) { tl.appendChild(el("li", m)); }); body.appendChild(tl);
    }
    if (!body.children.length) details.remove();
    else $("summary", node).textContent = item.project_type === "recipe" ? "Ingredients and equipment" : "Materials and tools";

    var button = $(".save-button", node);
    function syncButton() {
      var isSaved = !!saved[item.id];
      button.setAttribute("aria-pressed", String(isSaved));
      button.textContent = isSaved ? "Saved ✓" : "Save";
      button.setAttribute("aria-label", (isSaved ? "Remove from my projects: " : "Save to my projects: ") + item.title);
    }
    button.addEventListener("click", function () { toggleSave(item); syncButton(); });
    syncButton();
    return node;
  }

  function render() {
    lastResults = filtered();
    var list = $("#results");
    list.replaceChildren();
    var frag = document.createDocumentFragment();
    lastResults.slice(0, shown).forEach(function (item) { frag.appendChild(buildCard(item)); });
    list.appendChild(frag);
    var total = catalog.items.length;
    $("#results-status").textContent = lastResults.length === total
      ? total.toLocaleString() + " " + NOUN
      : lastResults.length.toLocaleString() + " of " + total.toLocaleString() + " " + NOUN + " match";
    if (!total) $("#results-status").textContent = "Nothing here yet. The first " + NOUN + " arrive with the next data update.";
    if (!lastResults.length && $("#f-type").value === "guide" && !catalog.items.some(function (i) { return i.project_type === "guide"; })) {
      $("#results-status").textContent = "No guides yet. The first ones arrive with the next data update.";
    }
    $("#show-more").hidden = lastResults.length <= shown;
    updateElsewhere();
  }

  /* Search links to Ravelry, DROPS and Lion Brand, for the yarn crafts.
     These are just links to each site's own search page; nothing is fetched. */
  var YARN_HOBBIES = { knitting: true, crochet: true };
  function updateElsewhere() {
    if (!$("#elsewhere")) return;  // only the Craftbook page has these links
    var cat = $("#f-category").value, hobby = $("#f-hobby").value;
    var q = $("#q").value.trim();
    var show = YARN_HOBBIES[hobby] || (!hobby && cat === "fiber-arts") ||
      (!hobby && !cat && /\b(knit|crochet|yarn|amigurumi|granny square)/i.test(q));
    $("#elsewhere").hidden = !show;
    if (!show) return;
    var term = q || (YARN_HOBBIES[hobby] ? hobby : "");
    var enc = encodeURIComponent(term);
    $("#elsewhere-hint").textContent = term
      ? "Search these sites for “" + term + "”. They open in a new tab."
      : "Browse these sites' pattern collections. They open in a new tab.";
    $("#elsewhere-ravelry").href = "https://www.ravelry.com/patterns/search#query=" + enc +
      (YARN_HOBBIES[hobby] ? "&craft=" + hobby : "");
    $("#elsewhere-drops").href = "https://www.garnstudio.com/search.php?action=search&lang=en&w=" + enc;
    $("#elsewhere-lionbrand").href = term ? "https://www.lionbrand.com/search?q=" + enc : "https://www.lionbrand.com/collections/knit-crochet-patterns-kits";
  }

  /* ---------------- My projects ---------------- */

  function renderSaved() {
    var list = $("#saved-list");
    var filter = $("#saved-status-filter").value;
    list.replaceChildren();
    var entries = Object.keys(saved).map(function (k) { return saved[k]; })
      .sort(function (a, b) { return (b.savedAt || "").localeCompare(a.savedAt || ""); });
    $("#saved-empty").hidden = entries.length > 0;
    entries.filter(function (e) { return !filter || e.status === filter; }).forEach(function (entry) {
      list.appendChild(buildSavedCard(entry));
    });
  }

  function field(labelText, input, id) {
    var wrap = el("div", null, "field");
    var label = el("label", labelText);
    input.id = id; label.htmlFor = id;
    wrap.appendChild(label); wrap.appendChild(input);
    return wrap;
  }

  function buildSavedCard(entry) {
    var li = el("li", null, "card saved-card");
    var h = el("h2", null, "card__title h3");
    var a = el("a", entry.title);
    if (safeUrl(entry.url)) { a.href = entry.url; a.target = "_blank"; a.rel = "noopener"; }
    h.appendChild(a); li.appendChild(h);
    li.appendChild(el("p", [hobbyNames[entry.hobby], (catalog.sources[entry.source] || {}).name].filter(Boolean).join(" · "), "card__meta"));

    var grid = el("div", null, "saved-card__grid");
    var status = document.createElement("select");
    STATUSES.forEach(function (s) { status.add(new Option(s[1], s[0])); });
    status.value = entry.status || "saved";
    status.addEventListener("change", function () { entry.status = status.value; persist(); });
    grid.appendChild(field("Status", status, "status-" + entry.id));

    ["started", "completed"].forEach(function (key) {
      var input = document.createElement("input");
      input.type = "date"; input.value = entry[key] || "";
      input.addEventListener("change", function () { entry[key] = input.value; persist(); });
      grid.appendChild(field(key === "started" ? "Started" : "Finished", input, key + "-" + entry.id));
    });
    li.appendChild(grid);

    var notes = document.createElement("textarea");
    notes.rows = 3; notes.value = entry.notes || "";
    notes.addEventListener("input", function () { entry.notes = notes.value; persist(); });
    li.appendChild(field("Private notes", notes, "notes-" + entry.id));

    if ((entry.materials || []).length) {
      var fs = el("fieldset", null, "checklist");
      fs.appendChild(el("legend", "Materials checklist"));
      entry.materials.forEach(function (m, idx) {
        var row = el("div", null, "field field--check");
        var box = document.createElement("input");
        box.type = "checkbox"; box.id = "chk-" + entry.id + "-" + idx;
        box.checked = !!(entry.checklist || {})[m];
        box.addEventListener("change", function () { entry.checklist = entry.checklist || {}; entry.checklist[m] = box.checked; persist(); });
        var label = el("label", m); label.htmlFor = box.id;
        row.appendChild(box); row.appendChild(label); fs.appendChild(row);
      });
      li.appendChild(fs);
    }

    var remove = el("button", "Remove", "button button--quiet");
    remove.type = "button";
    remove.setAttribute("aria-label", "Remove " + entry.title + " from my projects");
    remove.addEventListener("click", function () {
      delete saved[entry.id]; persist(); renderSaved(); $("#saved-title").focus();
    });
    li.appendChild(remove);
    return li;
  }

  function setupSaved() {
    fillSelect($("#saved-status-filter"), STATUSES);
    $("#saved-status-filter").addEventListener("change", renderSaved);
    $("#saved-title").tabIndex = -1;
    $("#export-saved").addEventListener("click", function () {
      var blob = new Blob([JSON.stringify({ craftbook: 1, saved: saved }, null, 1)], { type: "application/json" });
      var a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = (PAGE.backupName || "craftbook-backup") + "-" + new Date().toISOString().slice(0, 10) + ".json";
      document.body.appendChild(a); a.click(); a.remove();
      $("#backup-status").textContent = "Backup downloaded.";
    });
    $("#import-saved").addEventListener("change", function (e) {
      var file = e.target.files[0];
      if (!file) return;
      if (file.size > 5 * 1024 * 1024) { $("#backup-status").textContent = "That file is too big to be a Craftbook backup."; return; }
      file.text().then(function (text) {
        var data = JSON.parse(text);
        if (!data || data.craftbook !== 1 || typeof data.saved !== "object") throw new Error("not a backup");
        var added = 0;
        Object.keys(data.saved).forEach(function (k) {
          var v = data.saved[k];
          if (v && typeof v.title === "string" && !saved[k]) { saved[k] = v; added++; }
        });
        persist(); renderSaved();
        $("#backup-status").textContent = "Loaded " + added + " project(s). Projects already here were kept as they were.";
      }).catch(function () {
        $("#backup-status").textContent = "That file isn’t a Craftbook backup.";
      });
      e.target.value = "";
    });
  }

  /* ---------------- About ---------------- */

  function renderAbout() {
    var ul = $("#about-sources");
    ul.replaceChildren();
    Object.keys(catalog.sources).forEach(function (k) {
      var s = catalog.sources[k];
      var count = catalog.items.filter(function (i) { return i.source === k; }).length;
      if (!count) return;
      var li = el("li");
      var a = el("a", s.name);
      if (safeUrl(s.homepage)) a.href = s.homepage;
      li.appendChild(a);
      li.appendChild(document.createTextNode(" — " + count.toLocaleString() + " entries. " + (s.license || "")));
      ul.appendChild(li);
    });
    if (!ul.children.length) ul.appendChild(el("li", "No sources collected yet."));
  }

  /* ---------------- Start ---------------- */

  function start() {
    setupNav();
    setupSaved();
    persist();
    showView();
    fetch(CATALOG_URL, { cache: "no-cache" })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (data) {
        catalog = data;
        catalog.categories.forEach(function (c) {
          categoryNames[c.slug] = c.name;
          c.hobbies.forEach(function (h) { hobbyNames[h.slug] = h.name; });
        });
        setupFilters();
        renderAbout();
        render();
        if (!location.hash || location.hash === "#saved") showView();
      })
      .catch(function () {
        $("#results-status").textContent = location.protocol === "file:"
          ? "Open this page through a local web server to load the projects (see the README)."
          : "Sorry, the list of " + NOUN + " didn’t load. Try refreshing the page.";
        $("#results-status").className = "notice notice--error";
      });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
