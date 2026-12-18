(() => {
  "use strict";
  const fields = {
    discovered: "total_runs_completed",
    validated: "lifetime_dispatches_count",
    sent: "engine_ramp_capacity",
    replies: "system_health_status",
    deals: "verified_service_availability",
    payment: "last_cycle_timestamp"
  };
  const fallback = {
    total_runs_completed: 0,
    lifetime_dispatches_count: 0,
    engine_ramp_capacity: "Unavailable",
    system_health_status: "UNKNOWN",
    verified_service_availability: "NOT_MEASURED",
    last_cycle_timestamp: "Unavailable"
  };
  const updated = document.getElementById("updated");
  const privacyStatus = document.getElementById("privacy-status");
  const format = value => Math.max(0, Math.floor(value)).toLocaleString();
  const animate = (element, target) => {
    const duration = 650;
    const start = performance.now();
    const tick = now => {
      const progress = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - progress, 3);
      element.textContent = format(target * eased);
      if (progress < 1) requestAnimationFrame(tick);
      else element.textContent = format(target);
    };
    requestAnimationFrame(tick);
  };
  const render = (data, isFallback) => {
    Object.entries(fields).forEach(([id, key]) => {
      const element = document.getElementById(id);
      const value = data && data[key];
      if (id === "discovered" || id === "validated") {
        const numeric = typeof value === "number" && Number.isFinite(value) && value >= 0 ? value : fallback[key];
        animate(element, numeric);
      } else if (id === "payment") {
        const date = value ? new Date(value) : null;
        element.textContent = date && !Number.isNaN(date.getTime()) ? date.toLocaleString() : fallback[key];
      } else {
        element.textContent = typeof value === "string" && value.length <= 80 ? value : fallback[key];
      }
    });
    if (isFallback) {
      updated.textContent = "Live metrics are temporarily unavailable. Showing safe fallback values.";
      privacyStatus.dataset.state = "fallback";
    } else {
      const timestamp = data.last_cycle_timestamp;
      const date = timestamp ? new Date(timestamp) : null;
      updated.textContent = "Latest aggregate workflow update · " +
        (date && !Number.isNaN(date.getTime()) ? date.toLocaleString() : "timestamp unavailable");
      privacyStatus.dataset.state = "success";
    }
  };
  const fallbackTimer = window.setTimeout(() => render(fallback, true), 8000);
  const metricsUrl = new URL("./public_metrics.json", window.location.href);
  metricsUrl.searchParams.set("t", String(Date.now()));
  fetch(metricsUrl.toString(), {
    method: "GET",
    cache: "no-store",
    headers: { "Cache-Control": "no-cache", "Pragma": "no-cache" }
  })
    .then(response => {
      if (!response.ok) throw new Error("Metrics request failed");
      return response.json();
    })
    .then(data => {
      if (!data || typeof data !== "object") throw new Error("Metrics payload is invalid");
      window.clearTimeout(fallbackTimer);
      render(data, false);
    })
    .catch(() => {
      window.clearTimeout(fallbackTimer);
      render(fallback, true);
    });
})();
