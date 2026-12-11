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

        const populateSelect = (selectEl, placeholder) => {
          const frag = document.createDocumentFragment();
          frag.appendChild(new Option(placeholder, ""));
          tasks.forEach((t) => {
            const label = `${t.code} — ${t.title} (${String(t.status || "").replace("_", " ")})`;
            frag.appendChild(new Option(label, String(t.id)));
          });
          selectEl.replaceChildren(frag);
        };

        populateSelect(predSelect, "Select prerequisite task...");
        populateSelect(succSelect, "Select dependent task...");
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
