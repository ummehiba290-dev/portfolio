/* Pure estimator math + accessible browser interaction. */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.ProjectEstimator = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";
  const ARCHITECTURES = Object.freeze({
    nextjs: { label: "Full-Stack Next.js App", base: 2500, days: 14, tier: "Full-Stack Next.js App" },
    agents: { label: "AI Agent & Autonomous Bot Suite", base: 1800, days: 10, tier: "AI Agent & Autonomous Bot Suite" },
    workflow: { label: "Enterprise Workflow Automation", base: 1200, days: 7, tier: "Enterprise Workflow Automation" },
    modernization: { label: "Custom Enterprise Modernization", base: 4500, days: 21, tier: "Custom Enterprise Modernization" }
  });
  const ADDONS = Object.freeze({
    database: { label: "Production Database & Auth Integration", price: 350 },
    payments: { label: "Crypto / Stripe Payment Pipeline", price: 450 },
    rag: { label: "Custom LLM / RAG Vector Pipeline", price: 750 }
  });
  function calculateEstimate(architectureKey, accelerated, selectedAddons) {
    const architecture = ARCHITECTURES[architectureKey];
    if (!architecture) throw new RangeError("Unknown project architecture");
    const keys = Array.from(new Set(selectedAddons || []));
    const unknown = keys.filter(key => !Object.prototype.hasOwnProperty.call(ADDONS, key));
    if (unknown.length) throw new RangeError("Unknown project add-on");
    const addonTotal = keys.reduce((sum, key) => sum + ADDONS[key].price, 0);
    const subtotal = architecture.base + addonTotal;
    const accelerationFee = accelerated ? Math.round(subtotal * 0.25) : 0;
    const investment = subtotal + accelerationFee;
    const days = accelerated ? Math.max(1, Math.ceil(architecture.days * 0.6)) : architecture.days;
    return {
      architecture: architecture.label,
      tier: architecture.tier,
      base: architecture.base,
      addons: keys.map(key => ADDONS[key].label),
      addonTotal,
      accelerationFee,
      accelerated: Boolean(accelerated),
      investment,
      days
    };
  }
  function formatCurrency(value) {
    return "$" + Math.round(value).toLocaleString("en-US");
  }
  function initProjectEstimator(doc) {
    const root = doc.getElementById("project-estimator");
    if (!root) return;
    let architecture = "nextjs";
    let accelerated = false;
    const checkedAddons = () => Array.from(root.querySelectorAll(".estimator-addon input:checked"), input => input.value);
    const investment = root.querySelector("#estimator-investment");
    const days = root.querySelector("#estimator-days");
    const update = () => {
      const estimate = calculateEstimate(architecture, accelerated, checkedAddons());
      investment.textContent = formatCurrency(estimate.investment);
      days.textContent = estimate.days + (estimate.days === 1 ? " Day" : " Days");
      root.dataset.estimate = JSON.stringify(estimate);
    };
    root.querySelectorAll("[data-architecture]").forEach(button => {
      button.addEventListener("click", () => {
        architecture = button.dataset.architecture;
        root.querySelectorAll("[data-architecture]").forEach(item => {
          const selected = item === button;
          item.classList.toggle("is-selected", selected);
          item.setAttribute("aria-pressed", String(selected));
        });
        update();
      });
    });
    root.querySelectorAll("[data-delivery]").forEach(button => {
      button.addEventListener("click", () => {
        accelerated = button.dataset.delivery === "accelerated";
        root.querySelectorAll("[data-delivery]").forEach(item => {
          const selected = item === button;
          item.classList.toggle("is-selected", selected);
          item.setAttribute("aria-pressed", String(selected));
        });
        update();
      });
    });
    root.querySelectorAll(".estimator-addon input").forEach(input => input.addEventListener("change", update));
    const lock = root.querySelector("#estimator-lock");
    lock.addEventListener("click", () => {
      const estimate = calculateEstimate(architecture, accelerated, checkedAddons());
      const delivery = estimate.accelerated ? "Accelerated Sprint" : "Standard Timeline";
      const addonText = estimate.addons.length ? estimate.addons.join(", ") : "None";
      const breakdown = [
        "Architecture: " + estimate.architecture,
        "Delivery: " + delivery,
        "Add-Ons: " + addonText,
        "Base Investment: " + formatCurrency(estimate.base),
        "Add-On Investment: " + formatCurrency(estimate.addonTotal),
        "Accelerated Sprint Premium: " + formatCurrency(estimate.accelerationFee),
        "Estimated Investment: " + formatCurrency(estimate.investment),
        "Target Delivery: " + estimate.days + (estimate.days === 1 ? " Day" : " Days")
      ].join(". ");
      const form = doc.getElementById("inquiry-form");
      const tier = form && form.querySelector('[name="project_tier"]');
      const brief = form && form.querySelector('[name="project_brief"]');
      if (!form || !tier || !brief) return;
      tier.value = estimate.tier;
      brief.value = breakdown;
      form.scrollIntoView({ behavior: "smooth", block: "start" });
      brief.focus({ preventScroll: true });
    });
    update();
  }
  return { ARCHITECTURES, ADDONS, calculateEstimate, formatCurrency, initProjectEstimator };
});
if (typeof document !== "undefined") {
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", () => ProjectEstimator.initProjectEstimator(document), { once: true });
  else ProjectEstimator.initProjectEstimator(document);
}
