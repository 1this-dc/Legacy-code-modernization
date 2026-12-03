/* Dashboard controller: fetch once per view, render, no polling. */
(function () {
  "use strict";

  var state = { programs: [], graph: null, equivalence: null, selected: null };
  var authToken = "";
  var authAttempts = 0;
  try { authToken = sessionStorage.getItem("xray-api-token") || ""; } catch (e) { authToken = ""; }

  function el(id) { return document.getElementById(id); }
  function requestToken() {
    var value = window.prompt("Enter the local X-Ray API token");
    if (!value) return false;
    authToken = value;
    try { sessionStorage.setItem("xray-api-token", value); } catch (e) { /* private mode */ }
    return true;
  }
  function authHeaders(headers) {
    if (authToken) headers.Authorization = "Bearer " + authToken;
    return headers;
  }
  function authFetch(url, options) {
    var requestOptions = Object.assign({}, options || {});
    requestOptions.headers = authHeaders(Object.assign({}, requestOptions.headers || {}));
    return fetch(url, requestOptions).then(function (response) {
      if (response.status === 401 && authAttempts < 2) {
        authAttempts += 1;
        if (requestToken()) return authFetch(url, options);
      }
      if (!response.ok) throw new Error(url + " -> " + response.status);
      authAttempts = 0;
      return response;
    });
  }
  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }
  function getJSON(url) {
    return authFetch(url, { headers: authHeaders({ accept: "application/json" }) })
      .then(function (response) { return response.json(); });
  }

  /* ---- navigation -------------------------------------------------- */
  function show(view) {
    ["graph", "diff", "parity"].forEach(function (name) {
      el("view-" + name).classList.toggle("hidden", name !== view);
    });
    document.querySelectorAll(".view-tab").forEach(function (tab) {
      var active = tab.getAttribute("data-view") === view;
      tab.setAttribute("aria-selected", active ? "true" : "false");
      tab.classList.toggle("border-verified", active);
      tab.classList.toggle("bg-panel", active);
      tab.classList.toggle("border-transparent", !active);
      tab.classList.toggle("text-muted", !active);
    });
    if (view === "graph" && !state.graph) loadGraph();
    if (view === "diff" && !state.selected) loadProgram(state.programs[0] && state.programs[0].name);
    if (view === "parity" && !state.equivalence) loadParity();
  }

  /* ---- graph ------------------------------------------------------- */
  function loadGraph() {
    getJSON("/api/graph").then(function (graph) {
      state.graph = graph;
      var programs = graph.nodes.filter(function (n) { return n.kind === "program"; }).length;
      el("graph-counts").textContent =
        graph.nodes.length + " nodes · " + graph.edges.length + " edges · " + programs + " programs";
      el("tab-graph-meta").textContent = graph.nodes.length + " nodes";
      XRayGraph.render(graph, selectNode);
      renderDead(graph.dead);
    }).catch(fail);
  }

  function renderDead(dead) {
    var list = el("dead-list");
    list.innerHTML = "";
    if (!dead.length) {
      list.innerHTML = '<li class="text-muted">None found in this snapshot.</li>';
      return;
    }
    dead.forEach(function (item) {
      var li = document.createElement("li");
      li.className = "border-l-2 border-amber pl-2 text-amber";
      li.textContent = item.program + " · " + item.paragraph;
      li.title = item.reason + " (" + item.file + ":" + item.line + ")";
      list.appendChild(li);
    });
  }

  function selectNode(node) {
    var detail = el("node-detail");
    if (!node) {
      detail.innerHTML = '<p class="text-muted">Select a node to inspect its edges and status.</p>';
      return;
    }
    var graph = state.graph;
    var out = graph.edges.filter(function (e) { return e.source === node.id; });
    var into = graph.edges.filter(function (e) { return e.target === node.id; });
    var rows = out.concat(into).map(function (e) {
      var other = e.source === node.id ? e.target : e.source;
      var direction = e.source === node.id ? "→" : "←";
      return '<li class="flex justify-between gap-2 border-b border-rule py-1 font-mono text-[11px]">' +
        '<span class="text-muted">' + esc(e.kind) + " " + direction + "</span>" +
        "<span>" + esc(other) + "</span></li>";
    }).join("");
    detail.innerHTML =
      '<p class="font-mono text-[13px]">' + esc(node.label) + "</p>" +
      '<p class="text-[11px] text-muted">' + esc(node.kind) +
      (node.dead ? ' · <span class="text-amber">unreachable</span>' : "") + "</p>" +
      '<ul class="mt-3">' + (rows || '<li class="text-[11px] text-muted">No edges.</li>') + "</ul>";
  }

  /* ---- rule inspector ---------------------------------------------- */
  function loadPrograms() {
    return getJSON("/api/programs").then(function (programs) {
      state.programs = programs;
      el("tab-diff-meta").textContent = programs.length + " programs";
      var tabs = el("program-tabs");
      tabs.innerHTML = "";
      programs.forEach(function (program) {
        var button = document.createElement("button");
        button.type = "button";
        button.className = "border border-rule px-2 py-1 font-mono text-[11px] text-muted hover:text-ink";
        button.textContent = program.name;
        button.addEventListener("click", function () { loadProgram(program.name); });
        tabs.appendChild(button);
      });
    });
  }

  function loadProgram(name) {
    if (!name) return;
    getJSON("/api/programs/" + encodeURIComponent(name)).then(function (program) {
      state.selected = program;
      el("cobol-file").textContent = program.file;
      el("cobol-pane").innerHTML = numbered(program.cobol);
      el("java-pane").innerHTML = program.java
        ? numbered(program.java)
        : '<span class="text-muted">No service emitted for this program.</span>';
      renderRules(program);
    }).catch(fail);
  }

  function numbered(text) {
    var lines = String(text).split("\n");
    return lines.map(function (line, index) {
      var n = String(index + 1).padStart(3, " ");
      var hit = /COMPUTE|ROUNDED|EXEC SQL|COPY /.test(line);
      return '<span class="' + (hit ? "bg-amber/10" : "") + '"><span class="select-none pr-4 text-muted">' +
        n + "</span>" + esc(line) + "</span>";
    }).join("\n");
  }

  function renderRules(program) {
    var pane = el("rule-pane");
    pane.innerHTML = "";
    (program.rules || []).forEach(function (rule, index) {
      var card = document.createElement("article");
      card.className = "border border-rule bg-panel p-3";
      card.innerHTML =
        '<p class="font-serif text-[15px] leading-snug">' + esc(rule.title) + "</p>" +
        '<p class="mt-2 font-mono text-[11px] leading-relaxed">' + esc(rule.statement) + "</p>" +
        '<p class="mt-2 flex items-center justify-between font-mono text-[10px] text-muted">' +
        "<span>" + esc(rule.citation) + "</span>" +
        "<span>" + (rule.rounded ? "ROUNDED" : "TRUNCATE") + " · scale " + rule.scale + "</span></p>";
      pane.appendChild(card);
    });
    if (!program.rules || !program.rules.length) {
      pane.innerHTML = '<p class="text-sm text-muted">No money-path rule found in this program.</p>';
    }
    var dead = (program.dead_paragraphs || []).map(function (d) {
      return '<p class="mt-3 border-l-2 border-amber pl-2 font-mono text-[11px] text-amber">' +
        "unreachable · " + esc(d.paragraph) + "</p>";
    }).join("");
    if (dead) pane.insertAdjacentHTML("beforeend", dead);
  }

  /* ---- parity ------------------------------------------------------ */
  function junitBadge(junit) {
    if (!junit || (junit.mode !== "junit" && junit.mode !== "maven")) {
      return "JUnit 5: " + ((junit && junit.detail) || "not run");
    }
    var text = "JUnit 5: " + junit.passed + "/" + junit.tests + " passed";
    if (junit.failed) text += " · " + junit.failed + " failed";
    if (junit.skipped) text += " · " + junit.skipped + " skipped";
    if (typeof junit.duration_seconds === "number") {
      text += " · " + junit.duration_seconds.toFixed(3) + "s";
    }
    return text;
  }

  function loadParity() {
    getJSON("/api/equivalence").then(function (data) {
      state.equivalence = data;
      el("parity-percent").textContent = data.percent.toFixed(2) + "%";
      el("parity-oracle").textContent = data.oracle;
      el("parity-detail").textContent =
        data.passed + " / " + data.total + " vectors · " +
        (data.cases_run || data.total) + " cases · " + data.fields_compared + " fields compared";
      el("tab-parity-meta").textContent = data.percent.toFixed(2) + "%";
      el("parity-rows").innerHTML = data.rows.map(function (row) {
        var ok = row.status === "pass";
        return "<tr class=\"border-b border-rule/60\">" +
          "<td class=\"py-1.5 pr-4\">" + esc(row.program) + "</td>" +
          "<td class=\"py-1.5 pr-4\">" + esc(row.case_id) + "</td>" +
          "<td class=\"py-1.5 pr-4\">" + esc(row.field) + "</td>" +
          "<td class=\"py-1.5 pr-4 text-right\">" + esc(row.input) + "</td>" +
          "<td class=\"py-1.5 pr-4 text-right\">" + esc(row.expected) + "</td>" +
          "<td class=\"py-1.5 pr-4 text-right\">" + esc(row.actual) + "</td>" +
          "<td class=\"py-1.5 pr-4 text-right\">" + esc(row.delta) + "</td>" +
          "<td class=\"py-1.5\"><span class=\"" + (ok ? "text-verified" : "text-oxblood") + "\">" +
          (ok ? "pass" : "fail") + "</span></td></tr>";
      }).join("");
      el("junit-note").textContent = junitBadge(data.junit);
    }).catch(fail);
  }

  function downloadEvidence(event) {
    event.preventDefault();
    authFetch("/api/evidence?download=1", { headers: authHeaders({}) }).then(function (response) {
      return response.blob().then(function (blob) {
        var url = URL.createObjectURL(blob);
        var link = document.createElement("a");
        link.href = url;
        link.download = "evidence.json";
        document.body.appendChild(link);
        link.click();
        link.remove();
        URL.revokeObjectURL(url);
      });
    }).catch(fail);
  }

  function fail(error) {
    el("graph-counts").textContent = "unavailable";
    if (String(error || "").indexOf("-> 401") !== -1) {
      el("snapshot-hash").textContent = "authentication required";
      return;
    }
    console.error(error);
  }

  /* ---- theme ------------------------------------------------------- */
  function applyTheme(dark) {
    document.documentElement.classList.toggle("dark", dark);
    try { localStorage.setItem("xray-theme", dark ? "dark" : "light"); } catch (e) { /* private mode */ }
  }

  /* ---- boot -------------------------------------------------------- */
  function boot() {
    var stored = null;
    try { stored = localStorage.getItem("xray-theme"); } catch (e) { stored = null; }
    applyTheme(stored === "dark");

    getJSON("/api/overview").then(function (overview) {
      el("snapshot-hash").textContent = "sha256 · " + overview.sha256.slice(0, 12);
    }).catch(function () { /* header detail is non-essential */ }).then(function () {
      return loadPrograms();
    }).then(loadGraph).catch(fail);
    document.querySelectorAll(".view-tab").forEach(function (tab) {
      tab.addEventListener("click", function () { show(tab.getAttribute("data-view")); });
    });
    el("theme-toggle").addEventListener("click", function () {
      applyTheme(!document.documentElement.classList.contains("dark"));
      if (state.graph) XRayGraph.render(state.graph, selectNode);
    });
    el("relayout").addEventListener("click", function () { XRayGraph.relayout(); });
    if (el("export-evidence")) {
      el("export-evidence").addEventListener("click", downloadEvidence);
    }
  }

  document.addEventListener("DOMContentLoaded", boot);
})();
