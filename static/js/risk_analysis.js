/* Live Delay Impact Simulator controller */

(function () {
  document.addEventListener("DOMContentLoaded", () => {
    const slider = document.getElementById("impact-delay-slider");
    const taskSelect = document.getElementById("impact-task-select");
    const delayLabel = document.getElementById("impact-delay-value");
    const resultsWrap = document.getElementById("impact-live-results");

    if (!slider || !taskSelect || !resultsWrap) return;

    let debounceTimer = null;

    async function runSimulation() {
      const taskId = taskSelect.value;
      const delayDays = slider.value;
      if (delayLabel) delayLabel.textContent = `${delayDays} day${delayDays === "1" ? "" : "s"}`;
      if (!taskId) return;

      try {
        const resp = await fetch(`/api/risks/impact/${taskId}?delay_days=${delayDays}`);
        if (!resp.ok) return;
        const data = await resp.json();
        renderImpactSummary(data);
      } catch (_err) {
        window.DW.showToast("Could not refresh delay simulation.", "danger");
      }
    }

    function renderImpactSummary(data) {
      const tasksRows = (data.downstream_tasks || [])
        .map((t) => {
          const slipBadge = t.buffer_absorbed
            ? `<span class="badge badge-low">Absorbed by buffer</span>`
            : `<span class="badge badge-critical">+${t.slip_days}d slip</span>`;
          return `
            <tr>
              <td><span class="mono">${window.DW.escapeHtml(t.code)}</span></td>
              <td><a href="/tasks/${t.task_id}">${window.DW.escapeHtml(t.title)}</a></td>
              <td>${t.is_direct ? "Direct" : `Hop ${t.hop_distance}`}</td>
              <td>${window.DW.escapeHtml(t.original_due_date || "—")}</td>
              <td><strong>${window.DW.escapeHtml(t.projected_due_date || "—")}</strong></td>
              <td>${slipBadge}</td>
            </tr>
          `;
        })
        .join("");

      const milestoneList = (data.affected_milestones || [])
        .map(
          (m) => `
          <div class="risk-feed-item">
            <div class="risk-feed-top">
              <strong>${window.DW.escapeHtml(m.title)}</strong>
              <span class="badge badge-critical">+${m.breach_days}d breach</span>
            </div>
            <div class="text-muted" style="font-size:13px;">Target: ${window.DW.escapeHtml(m.target_date || "—")} — ${window.DW.escapeHtml(m.reason)}</div>
          </div>
        `
        )
        .join("");

      resultsWrap.innerHTML = `
        <div class="kpi-grid">
          <div class="kpi-card accent-terracotta">
            <span class="kpi-label">Simulated Slip</span>
            <span class="kpi-value">+${data.delay_days}d</span>
            <span class="kpi-note">On ${window.DW.escapeHtml(data.source_task_title)}</span>
          </div>
          <div class="kpi-card accent-ochre">
            <span class="kpi-label">Downstream Affected</span>
            <span class="kpi-value">${data.downstream_affected_count}</span>
            <span class="kpi-note">${data.downstream_reachable_count} total reachable task(s)</span>
          </div>
          <div class="kpi-card accent-crimson">
            <span class="kpi-label">Milestones Threatened</span>
            <span class="kpi-value">${data.affected_milestones_count}</span>
            <span class="kpi-note">Delivery checkpoints exposed</span>
          </div>
          <div class="kpi-card accent-pine">
            <span class="kpi-label">Project Deadline Slip</span>
            <span class="kpi-value">${data.project_deadline_impact_days > 0 ? `+${data.project_deadline_impact_days}d` : "0d"}</span>
            <span class="kpi-note">Projected end: ${window.DW.escapeHtml(data.max_projected_end_date || "—")}</span>
          </div>
        </div>

        <div class="grid-2" style="margin-top:18px;">
          <div class="card">
            <div class="card-header">
              <h3 class="card-title">Downstream Ripple Chain</h3>
              <span class="badge badge-${window.DW.escapeHtml(data.severity)}">${window.DW.escapeHtml(data.severity)} impact</span>
            </div>
            ${
              tasksRows
                ? `<div class="table-wrap"><table class="data-table"><thead><tr><th>Code</th><th>Task</th><th>Link</th><th>Planned Due</th><th>Projected Due</th><th>Impact</th></tr></thead><tbody>${tasksRows}</tbody></table></div>`
                : `<p class="text-muted">No downstream tasks depend on this task.</p>`
            }
          </div>
          <div class="card">
            <div class="card-header">
              <h3 class="card-title">Affected Project Milestones</h3>
            </div>
            <div class="stack-md">
              ${milestoneList || '<p class="text-muted">No milestone dates are breached by this delay.</p>'}
            </div>
          </div>
        </div>
      `;
    }

    slider.addEventListener("input", () => {
      if (delayLabel) delayLabel.textContent = `${slider.value} day${slider.value === "1" ? "" : "s"}`;
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(runSimulation, 140);
    });

    taskSelect.addEventListener("change", () => {
      runSimulation();
    });
  });
})();
