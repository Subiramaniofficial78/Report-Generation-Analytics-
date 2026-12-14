/**
 * Global client-side utilities for CSRF headers and Chart.js defaults.
 */
(function () {
  window.ReportPulse = window.ReportPulse || {};

  window.ReportPulse.getCsrfToken = function () {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
  };

  window.ReportPulse.palette = [
    "#4f46e5",
    "#06b6d4",
    "#10b981",
    "#f59e0b",
    "#ec4899",
    "#8b5cf6",
    "#64748b",
  ];

  if (typeof Chart !== "undefined") {
    Chart.defaults.font.family = '"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif';
    Chart.defaults.color = "#64748b";
  }
})();
