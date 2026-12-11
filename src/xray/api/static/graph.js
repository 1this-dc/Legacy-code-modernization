/* Dependency graph rendering. Static after layout: no idle animation loop. */
(function () {
  "use strict";

  var KIND_STYLE = {
    program: { fill: "#131a17", text: "#f3f1eb", shape: "round-rectangle" },
    copybook: { fill: "#fbfaf6", text: "#131a17", shape: "rectangle", dashed: true },
    jcl: { fill: "#39473f", text: "#f3f1eb", shape: "tag" },
    dataset: { fill: "#6b6f66", text: "#f3f1eb", shape: "ellipse" },
    table: { fill: "#1e5b4f", text: "#f3f1eb", shape: "diamond" }
  };

  var cy = null;
  var currentGraph = null;

  function styleFor(ele) {
    var kind = ele.data("kind");
    var base = KIND_STYLE[kind] || KIND_STYLE.dataset;
    var dead = ele.data("dead");
    return {
      "background-color": dead ? "#a9701a" : base.fill,
      "border-width": dead ? 3 : 1,
      "border-color": dead ? "#7a2e2a" : "#131a17",
      "border-style": base.dashed ? "dashed" : "solid",
      "color": dead ? "#131a17" : base.text,
      "shape": base.shape,
      "label": ele.data("label"),
      "font-family": "IBM Plex Mono, monospace",
      "font-size": 10,
      "text-valign": "center",
      "text-halign": "center",
      "text-wrap": "wrap",
      "text-max-width": 96,
      "width": kind === "program" ? 132 : 96,
      "height": kind === "program" ? 34 : 28,
      "padding": 4
    };
  }

  function elementData(graph) {
    var nodes = graph.nodes.map(function (n) {
      return { data: { id: n.id, label: n.label, kind: n.kind, dead: !!n.dead } };
    });
    var edges = graph.edges.map(function (e, i) {
      return {
        data: {
          id: "e" + i,
          source: e.source,
          target: e.target,
          kind: e.kind,
          label: e.kind
        }
      };
    });
    return nodes.concat(edges);
  }

  function layoutOptions(count) {
    /* Large estates skip force simulation entirely: placement beats beauty. */
    if (count > 400) {
      return { name: "grid", animate: false, fit: true, padding: 24 };
    }
    return { name: "cose", animate: false, fit: true, padding: 24, numIter: 600, nodeRepulsion: 12000 };
  }

  function render(graph, onSelect) {
    currentGraph = graph;
    var container = document.getElementById("cy");
    var empty = document.getElementById("graph-empty");
    if (cy) {
      cy.destroy();
      cy = null;
    }
    if (!graph.nodes.length) {
      empty.classList.remove("hidden");
      return null;
    }
    empty.classList.add("hidden");
    cy = cytoscape({
      container: container,
      elements: elementData(graph),
      style: [
        {
          selector: "node",
          style: {
            "background-color": function (ele) {
              return styleFor(ele)["background-color"];
            },
            "border-width": function (ele) { return styleFor(ele)["border-width"]; },
            "border-color": function (ele) { return styleFor(ele)["border-color"]; },
            "border-style": function (ele) { return styleFor(ele)["border-style"]; },
            color: function (ele) { return styleFor(ele).color; },
            shape: function (ele) { return styleFor(ele).shape; },
            label: "data(label)",
            "font-family": "IBM Plex Mono, monospace",
            "font-size": 10,
            "text-valign": "center",
            "text-halign": "center",
            "text-wrap": "wrap",
            "text-max-width": 96,
            width: function (ele) { return ele.data("kind") === "program" ? 132 : 96; },
            height: function (ele) { return ele.data("kind") === "program" ? 34 : 28; }
          }
        },
        {
          selector: "edge",
          style: {
            width: 1,
            "line-color": "#d3cec2",
            "target-arrow-color": "#d3cec2",
            "target-arrow-shape": "triangle",
            "arrow-scale": 0.7,
            "curve-style": "bezier",
            "font-family": "IBM Plex Mono, monospace",
            "font-size": 8,
            color: "#6b6f66",
            "text-rotation": "autorotate",
            label: "data(label)",
            "text-opacity": 0.75
          }
        },
        { selector: "node:selected", style: { "border-width": 3, "border-color": "#1e5b4f" } }
      ],
      layout: layoutOptions(graph.nodes.length),
      hideEdgesOnViewport: true,
      textureOnViewport: true,
      motionBlur: false,
      pixelRatio: 1,
      boxSelectionEnabled: false
    });

    cy.on("tap", "node", function (event) {
      if (onSelect) onSelect(event.target.data());
    });
    cy.on("tap", function (event) {
      if (event.target === cy && onSelect) onSelect(null);
    });

    container.setAttribute("data-animation-active", "false");
    return cy;
  }

  function relayout() {
    if (!cy) return;
    cy.layout(layoutOptions(cy.nodes().length)).run();
  }

  window.XRayGraph = { render: render, relayout: relayout, instance: function () { return cy; } };
})();
