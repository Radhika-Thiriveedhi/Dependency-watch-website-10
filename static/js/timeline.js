/* Schedule Gantt Timeline Renderer */

(function () {
  document.addEventListener("DOMContentLoaded", () => {
    const mount = document.getElementById("project-timeline-mount");
    if (!mount) return;

    const projectId = mount.getAttribute("data-project-id");

    async function loadTimeline() {
      try {
        const resp = await fetch(`/api/projects/${projectId}/timeline`);
        const data = await resp.json();
        renderTimeline(data);
      } catch (_err) {
        const p = document.createElement("p"); p.className = "text-terracotta"; p.textContent = "Unable to load project schedule timeline."; mount.replaceChildren(p);
      }
    }

    function parseDate(iso) {
      if (!iso) return null;
      const [y, m, d] = iso.split("-").map(Number);
      return new Date(y, m - 1, d);
    }

    function dayDiff(a, b) {
      return Math.round((b - a) / 86400000);
    }

    function renderTimeline(data) {
      const items = data.timeline_items || [];
      if (!items.length) {
        const wrap = document.createElement("div"); wrap.className = "empty-state"; const msg = document.createElement("p"); msg.className = "text-muted"; msg.textContent = "Add tasks to render the project schedule timeline."; wrap.appendChild(msg); mount.replaceChildren(wrap);
        return;
      }

      const dates = [];
      items.forEach((it) => {
        if (it.start_date) dates.push(parseDate(it.start_date));
        if (it.due_date) dates.push(parseDate(it.due_date));
        if (it.projected_end) dates.push(parseDate(it.projected_end));
      });
      if (data.project && data.project.deadline) dates.push(parseDate(data.project.deadline));

      const minDate = new Date(Math.min(...dates));
      const maxDate = new Date(Math.max(...dates));
      const totalSpan = Math.max(7, dayDiff(minDate, maxDate) + 2);

      let html = `<div class="timeline-shell">`;
      items.forEach((it) => {
        const s = parseDate(it.start_date) || minDate;
        const e = parseDate(it.due_date) || s;
        const leftPct = Math.max(0, (dayDiff(minDate, s) / totalSpan) * 100);
        const durDays = Math.max(1, dayDiff(s, e) + 1);
        const widthPct = Math.min(100 - leftPct, Math.max(4, (durDays / totalSpan) * 100));

        const delayDays = Number(it.delay_days || 0);
        const delayPct = delayDays > 0 ? Math.min(100 - leftPct - widthPct, (delayDays / totalSpan) * 100) : 0;

        let barClass = "is-normal";
        if (it.status === "completed") barClass = "is-completed";
        else if (it.is_critical) barClass = "is-critical";

        html += `
          <div class="timeline-row">
            <div class="timeline-label">
              <div><a href="/tasks/${it.id}"><strong>${window.DW.escapeHtml(it.title)}</strong></a></div>
              <div class="text-muted" style="font-size:12px;">
                <span class="mono">${window.DW.escapeHtml(it.code)}</span> • ${window.DW.escapeHtml(it.start_date || "")} → ${window.DW.escapeHtml(it.due_date || "")}
                ${it.is_critical ? '<span class="text-terracotta">• Critical</span>' : ""}
              </div>
            </div>
            <div class="timeline-track">
              <div class="timeline-bar ${barClass}" style="left:${leftPct.toFixed(2)}%;width:${widthPct.toFixed(2)}%;" title="${window.DW.escapeHtml(it.title)} (${durDays}d)">
                ${durDays}d
              </div>
              ${
                delayPct > 0
                  ? `<div class="timeline-delay-tail" style="left:${(leftPct + widthPct).toFixed(2)}%;width:${delayPct.toFixed(2)}%;" title="+${delayDays}d projected delay"></div>`
                  : ""
              }
            </div>
          </div>
        `;
      });
      html += `</div>`;
      mount.innerHTML = html;
    }

    loadTimeline();
  });
})();
