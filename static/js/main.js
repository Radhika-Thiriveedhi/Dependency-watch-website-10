/* Global workspace utilities: CSRF header retrieval, mobile nav, alert dismissal */

(function () {
  window.DW = window.DW || {};

  window.DW.getCsrfToken = function () {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
  };

  window.DW.showToast = function (message, category = "info") {
    let container = document.getElementById("dw-toast-stack");
    if (!container) {
      container = document.createElement("div");
      container.id = "dw-toast-stack";
      container.className = "flash-stack";
      const content = document.querySelector(".page-content");
      if (content) {
        content.prepend(container);
      }
    }
    const alert = document.createElement("div");
    alert.className = `alert alert-${category}`;
    const span = document.createElement("span");
    span.textContent = String(message ?? "");
    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "alert-close";
    closeBtn.setAttribute("aria-label", "Close");
    closeBtn.textContent = "\u00d7";
    closeBtn.addEventListener("click", () => alert.remove());
    alert.append(span, closeBtn);
    container.appendChild(alert);
    setTimeout(() => {
      if (alert.parentElement) alert.remove();
    }, 5500);
  };

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }
  window.DW.escapeHtml = escapeHtml;

  document.addEventListener("DOMContentLoaded", () => {
    // Prevent accidental double form submission on POST buttons
    document.querySelectorAll('form[method="POST"], form[method="post"]').forEach((form) => {
      form.addEventListener("submit", (e) => {
        if (e.defaultPrevented || form.dataset.submitting === "1") {
          if (form.dataset.submitting === "1") e.preventDefault();
          return;
        }
        form.dataset.submitting = "1";
      });
    });
    // Mobile sidebar drawer toggle
    const menuBtn = document.getElementById("mobile-menu-toggle");
    const sidebar = document.getElementById("workspace-sidebar");
    if (menuBtn && sidebar) {
      menuBtn.addEventListener("click", () => {
        sidebar.classList.toggle("open");
      });
    }

    // Dismissible flash alerts
    document.querySelectorAll(".alert-close").forEach((btn) => {
      btn.addEventListener("click", () => {
        const box = btn.closest(".alert");
        if (box) box.remove();
      });
    });

    // Confirmation prompts on destructive actions
    document.querySelectorAll("[data-confirm]").forEach((el) => {
      el.addEventListener("submit", (e) => {
        const msg = el.getAttribute("data-confirm");
        if (msg && !window.confirm(msg)) {
          e.preventDefault();
        }
      });
    });
  });
})();
