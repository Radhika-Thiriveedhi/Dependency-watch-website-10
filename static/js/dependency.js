/* Live dependency builder: reloads project tasks and warns on circular loops before submit */

(function () {
  document.addEventListener("DOMContentLoaded", () => {
    const projectSelect = document.getElementById("dep-project-select");
    const predSelect = document.getElementById("dep-pred-select");
    const succSelect = document.getElementById("dep-succ-select");
    const warningBox = document.getElementById("cycle-precheck-warning");
    const warningText = document.getElementById("cycle-precheck-text");

    if (!projectSelect || !predSelect || !succSelect) return;

    async function refreshProjectTasks(projectId) {
      try {
        const resp = await fetch(`/api/projects/${projectId}/tasks`);
        const data = await resp.json();
        const tasks = data.tasks || [];

        const buildOptions = (placeholder) => {
          let html = `<option value="">${placeholder}</option>`;
          tasks.forEach((t) => {
            html += `<option value="${t.id}">${window.DW.escapeHtml(t.code)} — ${window.DW.escapeHtml(t.title)} (${window.DW.escapeHtml(t.status.replace("_", " "))})</option>`;
          });
          return html;
        };

        predSelect.innerHTML = buildOptions("Select prerequisite task...");
        succSelect.innerHTML = buildOptions("Select dependent task...");
        if (warningBox) warningBox.style.display = "none";
      } catch (err) {
        window.DW.showToast("Could not load tasks for selected project.", "danger");
      }
    }

    async function runCyclePrecheck() {
      const projectId = projectSelect.value;
      const predId = predSelect.value;
      const succId = succSelect.value;

      if (!projectId || !predId || !succId) {
        if (warningBox) warningBox.style.display = "none";
        return;
      }

      if (predId === succId) {
        if (warningBox && warningText) {
          warningText.textContent = "A task cannot depend on itself.";
          warningBox.style.display = "block";
        }
        return;
      }

      try {
        const resp = await fetch("/api/dependencies/check-cycle", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": window.DW.getCsrfToken(),
          },
          body: JSON.stringify({
            project_id: Number(projectId),
            predecessor_task_id: Number(predId),
            successor_task_id: Number(succId),
          }),
        });
        const data = await resp.json();
        if (data.creates_cycle && warningBox && warningText) {
          warningText.textContent = `Circular loop detected: ${data.chain}`;
          warningBox.style.display = "block";
        } else if (warningBox) {
          warningBox.style.display = "none";
        }
      } catch (_err) {
        // Ignore transient errors during typing/selection
      }
    }

    projectSelect.addEventListener("change", () => refreshProjectTasks(projectSelect.value));
    predSelect.addEventListener("change", runCyclePrecheck);
    succSelect.addEventListener("change", runCyclePrecheck);
  });
})();
