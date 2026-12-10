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
    alert.innerHTML = `<span>${escapeHtml(message)}</span><button type="button" class="alert-close" aria-label="Close">&times;</button>`;
    alert.querySelector(".alert-close").addEventListener("click", () => alert.remove());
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
