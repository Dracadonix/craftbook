/*
  Fixitbook "Check my vehicle": safety recalls for one vehicle, straight from
  NHTSA (the US National Highway Traffic Safety Administration).

  - Uses NHTSA's public, documented recall API (api.nhtsa.gov). No key needed.
  - Nothing is stored or collected: the visitor's browser asks NHTSA only when
    they choose a year, make and model, and the answer is shown, not saved.
  - Service bulletins and other manufacturer communications have no public API,
    so we link to NHTSA's own page for the vehicle, which lists them.
  - All text from NHTSA is inserted with textContent, never as HTML.
*/
(function () {
  "use strict";

  var API = "https://api.nhtsa.gov";
  var form = document.getElementById("vehicle-form");
  if (!form) return;

  var yearSelect = document.getElementById("v-year");
  var makeSelect = document.getElementById("v-make");
  var modelSelect = document.getElementById("v-model");
  var status = document.getElementById("vehicle-status");
  var results = document.getElementById("vehicle-results");
  var nhtsaLink = document.getElementById("vehicle-nhtsa-link");

  function el(tag, text, className) {
    var node = document.createElement(tag);
    if (text != null) node.textContent = text;
    if (className) node.className = className;
    return node;
  }

  function say(text, kind) {
    status.textContent = text;
    status.className = kind ? "notice notice--" + kind : "results-status";
  }

  /* NHTSA's API sometimes answers "504 timed out"; try once more before giving up. */
  function getJSON(path, tries) {
    tries = tries == null ? 2 : tries;
    return fetch(API + path).then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    }).catch(function (err) {
      if (tries > 1) return new Promise(function (res) { setTimeout(res, 1500); }).then(function () { return getJSON(path, tries - 1); });
      throw err;
    });
  }

  function fill(select, values, placeholder) {
    select.replaceChildren(new Option(placeholder, ""));
    values.forEach(function (v) { select.add(new Option(v, v)); });
    select.disabled = !values.length;
  }

  function unique(list) {
    var seen = {}, out = [];
    list.forEach(function (v) { if (v && !seen[v]) { seen[v] = true; out.push(v); } });
    return out.sort(function (a, b) { return a.localeCompare(b); });
  }

  /* NHTSA sends dates as dd/mm/yyyy. Show them as e.g. "21 Nov 2012". */
  var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  function niceDate(text) {
    var m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(text || "");
    if (!m || +m[2] < 1 || +m[2] > 12) return text || "";
    return +m[1] + " " + MONTHS[+m[2] - 1] + " " + m[3];
  }

  function vehiclePage(year, make, model) {
    return "https://www.nhtsa.gov/vehicle/" + encodeURIComponent(year) + "/" +
      encodeURIComponent(make) + "/" + encodeURIComponent(model);
  }

  /* Years: this year + 1 down to 1949 (NHTSA's oldest recall records). */
  var thisYear = new Date().getFullYear();
  var years = [];
  for (var y = thisYear + 1; y >= 1949; y--) years.push(String(y));
  fill(yearSelect, years, "Choose a year");
  fill(makeSelect, [], "Choose a year first");
  fill(modelSelect, [], "Choose a make first");

  yearSelect.addEventListener("change", function () {
    fill(makeSelect, [], "Loading makes…");
    fill(modelSelect, [], "Choose a make first");
    results.replaceChildren(); nhtsaLink.hidden = true;
    if (!yearSelect.value) { fill(makeSelect, [], "Choose a year first"); return; }
    var year = yearSelect.value;
    getJSON("/products/vehicle/makes?modelYear=" + encodeURIComponent(year) + "&issueType=r").then(function (d) {
      if (yearSelect.value !== year) return;
      var makes = unique((d.results || []).map(function (r) { return r.make; }));
      fill(makeSelect, makes, makes.length ? "Choose a make" : "No recalls listed for this year");
      say("");
    }).catch(function () {
      fill(makeSelect, [], "Couldn’t load makes");
      say("NHTSA’s service didn’t answer. Please try again in a minute, or use NHTSA’s own recall lookup (link below).", "error");
    });
  });

  makeSelect.addEventListener("change", function () {
    fill(modelSelect, [], "Loading models…");
    results.replaceChildren(); nhtsaLink.hidden = true;
    if (!makeSelect.value) { fill(modelSelect, [], "Choose a make first"); return; }
    var year = yearSelect.value, make = makeSelect.value;
    getJSON("/products/vehicle/models?modelYear=" + encodeURIComponent(year) + "&make=" + encodeURIComponent(make) + "&issueType=r").then(function (d) {
      if (makeSelect.value !== make) return;
      var models = unique((d.results || []).map(function (r) { return r.model; }));
      fill(modelSelect, models, models.length ? "Choose a model" : "No models listed");
      say("");
    }).catch(function () {
      fill(modelSelect, [], "Couldn’t load models");
      say("NHTSA’s service didn’t answer. Please try again in a minute.", "error");
    });
  });

  modelSelect.addEventListener("change", function () { results.replaceChildren(); nhtsaLink.hidden = true; });

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    var year = yearSelect.value, make = makeSelect.value, model = modelSelect.value;
    if (!year || !make || !model) { say("Choose a year, make and model first.", "warning"); return; }
    results.replaceChildren();
    say("Asking NHTSA…");
    nhtsaLink.href = vehiclePage(year, make, model);
    nhtsaLink.textContent = "Service bulletins, complaints and full recall details for the " + year + " " + make + " " + model + " on NHTSA";
    nhtsaLink.hidden = false;
    getJSON("/recalls/recallsByVehicle?make=" + encodeURIComponent(make) + "&model=" + encodeURIComponent(model) +
      "&modelYear=" + encodeURIComponent(year)).then(function (d) {
      showRecalls(d.results || [], year + " " + make + " " + model);
    }).catch(function () {
      say("NHTSA’s service didn’t answer. Please try again in a minute, or open NHTSA’s page for this vehicle below.", "error");
    });
  });

  function showRecalls(list, name) {
    // Newest first. NHTSA campaign numbers start with the two-digit year, so sort by the date instead.
    function key(r) { var m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(r.ReportReceivedDate || ""); return m ? m[3] + m[2] + m[1] : ""; }
    list = list.slice().sort(function (a, b) { return key(b).localeCompare(key(a)); });
    if (!list.length) {
      say("NHTSA lists no safety recalls for the " + name + ". That covers vehicles sold in the USA; still check with the maker for your exact vehicle.", "success");
      return;
    }
    say(list.length + (list.length === 1 ? " safety recall" : " safety recalls") + " for the " + name +
      ". A recall is fixed free by a dealer: check with the maker whether it was already done on your vehicle (they need your VIN).", "warning");
    list.forEach(function (r) {
      var li = el("li", null, "card recall-card");
      li.appendChild(el("p", [r.Component, niceDate(r.ReportReceivedDate)].filter(Boolean).join(" · "), "card__kicker"));
      li.appendChild(el("h3", "NHTSA campaign " + (r.NHTSACampaignNumber || "(no number)"), "card__title h4"));
      if (r.parkIt) li.appendChild(el("p", "Park it: NHTSA and the maker say don’t drive this vehicle until it is fixed.", "recall-alert"));
      if (r.parkOutSide) li.appendChild(el("p", "Park outside: this vehicle could catch fire. Park it outside, away from buildings, until it is fixed.", "recall-alert"));
      [["What’s wrong", r.Summary], ["The risk", r.Consequence], ["The fix", r.Remedy]].forEach(function (pair) {
        if (!pair[1]) return;
        var p = el("p");
        p.appendChild(el("strong", pair[0] + ": "));
        p.appendChild(document.createTextNode(pair[1]));
        li.appendChild(p);
      });
      if (r.Manufacturer) li.appendChild(el("p", "Maker: " + r.Manufacturer, "card__meta"));
      results.appendChild(li);
    });
  }
})();
