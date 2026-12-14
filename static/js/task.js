/* Interactive Task Board & quick status transition logic */

(function () {
  document.addEventListener("DOMContentLoaded", () => {
    const statusSelectors = document.querySelectorAll(".js-task-status-select");
    if (!statusSelectors.length) return;

    statusSelectors.forEach((selectEl) => {
      selectEl.dataset.prevValue = selectEl.value;
      selectEl.addEventListener("change", async () => {
        const taskId = selectEl.getAttribute("data-task-id");
        const nextStatus = selectEl.value;
        selectEl.disabled = true;
        const prevStatus = selectEl.dataset.prevValue;

        try {
          const resp = await fetch(`/tasks/${taskId}/status`, {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              "X-CSRFToken": window.DW.getCsrfToken(),
            },
            body: JSON.stringify({ status: nextStatus }),
          });
          const data = await resp.json();
          if (!resp.ok || !data.ok) {
            selectEl.value = prevStatus;
            window.DW.showToast(data.error || "Unable to change task status.", "warning");
            return;
          }

          selectEl.dataset.prevValue = nextStatus;
          const unblocked = data.newly_unblocked || [];
          if (unblocked.length > 0) {
            window.DW.showToast(
              `Updated! Unblocked downstream task(s): ${unblocked.join(", ")}.`,
              "success"
            );
          } else {
            window.DW.showToast("Task status updated.", "success");
          }

          if (selectEl.getAttribute("data-reload-on-change") === "true") {
            setTimeout(() => window.location.reload(), 550);
          }
        } catch (err) {
          selectEl.value = prevStatus;
          window.DW.showToast("Network error updating task status.", "danger");
        } finally {
          selectEl.disabled = false;
        }
      });
    });
  });
})();
