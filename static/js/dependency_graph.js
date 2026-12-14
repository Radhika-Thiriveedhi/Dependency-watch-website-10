/* Interactive SVG Dependency DAG Viewer (Non-blue Forest Pine, Terracotta & Charcoal palette) */

(function () {
  document.addEventListener("DOMContentLoaded", () => {
    const svg = document.getElementById("dependency-svg");
    if (!svg) return;

    const projectId = svg.getAttribute("data-project-id");
    const inspector = document.getElementById("graph-node-inspector");
    const criticalToggle = document.getElementById("toggle-critical-only");
    const zoomInBtn = document.getElementById("graph-zoom-in");
    const zoomOutBtn = document.getElementById("graph-zoom-out");
    const resetBtn = document.getElementById("graph-reset-view");

    let graphPayload = null;
    let selectedNodeId = null;
    let highlightCriticalOnly = false;
    let viewBox = { x: -20, y: -20, w: 980, h: 460 };

    const STATUS_COLORS = {
      completed: { fill: "#E6F2EC", stroke: "#1F5E43", badge: "#1F5E43" },
      in_progress: { fill: "#FDF2DF", stroke: "#B56C0D", badge: "#B56C0D" },
      blocked: { fill: "#FCECE8", stroke: "#B84A2E", badge: "#B84A2E" },
      waiting: { fill: "#F3F0E8", stroke: "#75726A", badge: "#75726A" },
    };

    function renderSvgMessage(msg, fillColor, fontSize) {
      const textEl = document.createElementNS("http://www.w3.org/2000/svg", "text");
      textEl.setAttribute("x", "40");
      textEl.setAttribute("y", "65");
      textEl.setAttribute("fill", fillColor);
      textEl.setAttribute("font-size", String(fontSize));
      textEl.textContent = msg;
      svg.replaceChildren(textEl);
    }

    function applyViewBox() {
      svg.setAttribute("viewBox", `${viewBox.x} ${viewBox.y} ${viewBox.w} ${viewBox.h}`);
    }

    async function loadGraph() {
      try {
        const resp = await fetch(`/api/projects/${projectId}/graph`);
        graphPayload = await resp.json();
        renderGraph();
      } catch (err) {
        renderSvgMessage("Failed to load dependency graph.", "#9E2A2B", 14);
      }
    }

    function getReachableDownstream(startId) {
      const downstream = new Set();
      if (!graphPayload || !startId) return downstream;
      const adj = {};
      graphPayload.edges.forEach((e) => {
        adj[e.source] = adj[e.source] || [];
        adj[e.source].push(e.target);
      });
      const q = [...(adj[startId] || [])];
      while (q.length) {
        const curr = q.shift();
        if (downstream.has(curr) || curr === startId) continue;
        downstream.add(curr);
        (adj[curr] || []).forEach((nxt) => q.push(nxt));
      }
      return downstream;
    }

    function renderGraph() {
      if (!graphPayload) return;
      const nodes = graphPayload.nodes || [];
      const edges = graphPayload.edges || [];

      if (nodes.length === 0) {
        renderSvgMessage("No tasks in this project yet. Add tasks and link dependencies to render the network.", "#75726A", 15);
        return;
      }

      // Group nodes by topological layer for clean left-to-right layout
      const layers = {};
      let maxLayer = 0;
      nodes.forEach((n) => {
        const l = n.layer || 0;
        maxLayer = Math.max(maxLayer, l);
        layers[l] = layers[l] || [];
        layers[l].push(n);
      });

      const nodeW = 200;
      const nodeH = 74;
      const colGap = 270;
      const rowGap = 108;
      const positions = {};

      let maxRows = 1;
      Object.keys(layers).forEach((lKey) => {
        const colNodes = layers[lKey];
        maxRows = Math.max(maxRows, colNodes.length);
        colNodes.forEach((n, rowIdx) => {
          positions[n.id] = {
            x: 32 + Number(lKey) * colGap,
            y: 34 + rowIdx * rowGap,
          };
        });
      });

      const contentW = Math.max(920, (maxLayer + 1) * colGap + 60);
      const contentH = Math.max(430, maxRows * rowGap + 60);
      if (!svg.dataset.initialized) {
        viewBox = { x: 0, y: 0, w: contentW, h: contentH };
        svg.dataset.initialized = "1";
        applyViewBox();
      }

      const downstreamSet = selectedNodeId ? getReachableDownstream(selectedNodeId) : new Set();

      const defs = `
        <defs>
          <marker id="arrow-normal" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#75726A" />
          </marker>
          <marker id="arrow-critical" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#B84A2E" />
          </marker>
          <marker id="arrow-cycle" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#9E2A2B" />
          </marker>
        </defs>
      `;

      let edgeMarkup = "";
      edges.forEach((edge) => {
        const src = positions[edge.source];
        const dst = positions[edge.target];
        if (!src || !dst) return;

        const isDimmed =
          highlightCriticalOnly && !edge.is_critical && !edge.in_cycle;
        const isImpactHighlighted =
          selectedNodeId &&
          (edge.source === selectedNodeId || downstreamSet.has(edge.source)) &&
          downstreamSet.has(edge.target);

        const x1 = src.x + nodeW;
        const y1 = src.y + nodeH / 2;
        const x2 = dst.x;
        const y2 = dst.y + nodeH / 2;

        let pathD;
        if (x2 >= x1 - 10) {
          const dx = Math.max(45, (x2 - x1) * 0.5);
          pathD = `M ${x1} ${y1} C ${x1 + dx} ${y1}, ${x2 - dx} ${y2}, ${x2} ${y2}`;
        } else {
          // Back-edge curve (circular loop!)
          const arcY = Math.min(y1, y2) - 54;
          pathD = `M ${src.x + nodeW / 2} ${src.y} C ${src.x + nodeW / 2} ${arcY}, ${dst.x + nodeW / 2} ${arcY}, ${dst.x + nodeW / 2} ${dst.y}`;
        }

        let stroke = "#8A867C";
        let width = 2;
        let marker = "url(#arrow-normal)";
        let dash = edge.is_blocking ? "" : "5 4";

        if (edge.in_cycle) {
          stroke = "#9E2A2B";
          width = 3;
          marker = "url(#arrow-cycle)";
          dash = "";
        } else if (edge.is_critical || isImpactHighlighted) {
          stroke = "#B84A2E";
          width = 2.8;
          marker = "url(#arrow-critical)";
          dash = "";
        }

        const opacity = isDimmed ? 0.2 : 1;
        const midX = (x1 + x2) / 2;
        const midY = x2 >= x1 - 10 ? (y1 + y2) / 2 - 7 : Math.min(y1, y2) - 32;

        edgeMarkup += `
          <g opacity="${opacity}">
            <path d="${pathD}" fill="none" stroke="${stroke}" stroke-width="${width}" stroke-dasharray="${dash}" marker-end="${marker}" />
            <rect x="${midX - 14}" y="${midY - 10}" width="28" height="16" rx="4" fill="#FFFFFF" stroke="${stroke}" stroke-width="0.8" />
            <text x="${midX}" y="${midY + 2}" text-anchor="middle" font-size="10" font-weight="700" fill="${stroke}">${window.DW.escapeHtml(edge.dependency_type)}</text>
          </g>
        `;
      });

      let nodeMarkup = "";
      nodes.forEach((n) => {
        const pos = positions[n.id];
        if (!pos) return;
        const palette = STATUS_COLORS[n.status] || STATUS_COLORS.waiting;
        const isSelected = n.id === selectedNodeId;
        const isDownstream = downstreamSet.has(n.id);
        const isDimmed =
          highlightCriticalOnly && !n.is_critical && !n.in_cycle;

        let borderCol = palette.stroke;
        let borderWidth = 1.6;
        if (n.in_cycle) {
          borderCol = "#9E2A2B";
          borderWidth = 3;
        } else if (isSelected || isDownstream) {
          borderCol = "#B84A2E";
          borderWidth = 2.8;
        } else if (n.is_critical) {
          borderCol = "#B84A2E";
          borderWidth = 2.2;
        }

        const shortTitle = n.title.length > 23 ? n.title.slice(0, 22) + "…" : n.title;
        const statusText = n.status.replace("_", " ").toUpperCase();
        const tag = n.in_cycle
          ? "CYCLE"
          : n.is_critical
          ? "CRITICAL"
          : n.out_degree >= 2
          ? "BOTTLENECK"
          : statusText;

        nodeMarkup += `
          <g class="dw-graph-node" data-node-id="${n.id}" transform="translate(${pos.x}, ${pos.y})" style="cursor:pointer;" opacity="${isDimmed ? 0.25 : 1}">
            <rect width="${nodeW}" height="${nodeH}" rx="9" fill="${palette.fill}" stroke="${borderCol}" stroke-width="${borderWidth}" />
            <text x="12" y="21" font-size="11" font-weight="700" fill="#59564E">${window.DW.escapeHtml(n.code)} • ${n.duration}d</text>
            <rect x="${nodeW - 84}" y="9" width="74" height="17" rx="8" fill="${borderCol}" />
            <text x="${nodeW - 47}" y="21" text-anchor="middle" font-size="9" font-weight="700" fill="#FFFFFF">${window.DW.escapeHtml(tag)}</text>
            <text x="12" y="43" font-size="13" font-weight="700" fill="#1F211E">${window.DW.escapeHtml(shortTitle)}</text>
            <text x="12" y="61" font-size="11" fill="#4C4F49">Risk ${n.risk_score}/100 • ${n.out_degree} dep(s)</text>
          </g>
        `;
      });

      svg.innerHTML = defs + edgeMarkup + nodeMarkup;

      svg.querySelectorAll(".dw-graph-node").forEach((el) => {
        el.addEventListener("click", (e) => {
          e.stopPropagation();
          const nid = Number(el.getAttribute("data-node-id"));
          selectedNodeId = selectedNodeId === nid ? null : nid;
          renderGraph();
          updateInspector(nid);
        });
      });
    }

    function updateInspector(nodeId) {
      if (!inspector || !graphPayload) return;
      const node = graphPayload.nodes.find((n) => n.id === nodeId);
      if (!node) return;
      const downstream = getReachableDownstream(nodeId);
      inspector.innerHTML = `
        <div class="stack-md">
          <div>
            <span class="mono text-muted">${window.DW.escapeHtml(node.code)}</span>
            <h3 style="margin-top:4px;">${window.DW.escapeHtml(node.title)}</h3>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <span class="badge badge-${window.DW.escapeHtml(node.status)}">${window.DW.escapeHtml(node.status.replace("_", " "))}</span>
            <span class="badge badge-${window.DW.escapeHtml(node.risk_level)}">Risk ${node.risk_score}/100</span>
            ${node.is_critical ? '<span class="badge badge-terracotta">Critical Path</span>' : ""}
            ${node.in_cycle ? '<span class="badge badge-critical">Cycle Involved</span>' : ""}
          </div>
          <div style="font-size:13px;color:#4C4F49;">
            <div><strong>Assignee:</strong> ${window.DW.escapeHtml(node.assignee)}</div>
            <div><strong>Duration:</strong> ${node.duration} days</div>
            <div><strong>Due date:</strong> ${window.DW.escapeHtml(node.due_date || "—")}</div>
            <div><strong>Direct dependents:</strong> ${node.out_degree}</div>
            <div><strong>Downstream blast radius:</strong> ${downstream.size} task(s)</div>
          </div>
          <div style="display:flex;flex-direction:column;gap:8px;">
            <a class="btn btn-primary btn-sm" href="/tasks/${node.id}">Open Task Details</a>
            <a class="btn btn-secondary btn-sm" href="/risks/impact/${node.id}">Simulate Delay Ripple</a>
          </div>
        </div>
      `;
    }

    if (criticalToggle) {
      criticalToggle.addEventListener("change", () => {
        highlightCriticalOnly = criticalToggle.checked;
        renderGraph();
      });
    }

    if (zoomInBtn) {
      zoomInBtn.addEventListener("click", () => {
        viewBox.w = Math.max(400, viewBox.w * 0.85);
        viewBox.h = Math.max(220, viewBox.h * 0.85);
        applyViewBox();
      });
    }

    if (zoomOutBtn) {
      zoomOutBtn.addEventListener("click", () => {
        viewBox.w = Math.min(2400, viewBox.w * 1.18);
        viewBox.h = Math.min(1400, viewBox.h * 1.18);
        applyViewBox();
      });
    }

    if (resetBtn) {
      resetBtn.addEventListener("click", () => {
        delete svg.dataset.initialized;
        selectedNodeId = null;
        renderGraph();
      });
    }

    // Drag-to-pan on SVG canvas
    let panning = false;
    let startPt = { x: 0, y: 0 };
    svg.addEventListener("mousedown", (e) => {
      if (e.target.closest(".dw-graph-node")) return;
      panning = true;
      startPt = { x: e.clientX, y: e.clientY };
    });
    window.addEventListener("mousemove", (e) => {
      if (!panning) return;
      const dx = (e.clientX - startPt.x) * (viewBox.w / svg.clientWidth);
      const dy = (e.clientY - startPt.y) * (viewBox.h / svg.clientHeight);
      startPt = { x: e.clientX, y: e.clientY };
      viewBox.x -= dx;
      viewBox.y -= dy;
      applyViewBox();
    });
    window.addEventListener("mouseup", () => {
      panning = false;
    });

    loadGraph();
  });
})();
