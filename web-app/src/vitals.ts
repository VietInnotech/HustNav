/**
 * Web Vitals reporting for HustNav.
 *
 * Measures Core Web Vitals (LCP, INP, CLS) per NFR-01 targets:
 *   LCP ≤ 2.5 s, INP ≤ 200 ms, CLS ≤ 0.1
 *
 * In development: logs to console.
 * In production: can be extended to POST to an analytics endpoint.
 */

import type { Metric } from "web-vitals";
import { onCLS, onINP, onLCP } from "web-vitals";

const NFR_THRESHOLDS: Record<string, number> = {
  LCP: 2500, // ms
  INP: 200, // ms
  CLS: 0.1, // unitless
};

function reportMetric(metric: Metric): void {
  const threshold = NFR_THRESHOLDS[metric.name];
  const passes = threshold != null ? metric.value <= threshold : true;
  const status = passes ? "PASS" : "WARN";

  // Development: console output
  if (import.meta.env.DEV) {
    console.log(
      `[WebVitals] ${metric.name}: ${metric.value.toFixed(2)} [${status}]`,
    );
  }

  // Production: send to analytics endpoint if configured
  const endpoint = import.meta.env.VITE_VITALS_ENDPOINT;
  if (endpoint) {
    const body = JSON.stringify({
      name: metric.name,
      value: metric.value,
      rating: metric.rating,
      delta: metric.delta,
      id: metric.id,
      navigationType: metric.navigationType,
    });
    // Use sendBeacon for reliability on page unload
    if (navigator.sendBeacon) {
      navigator.sendBeacon(endpoint, body);
    } else {
      fetch(endpoint, { method: "POST", body, keepalive: true }).catch(
        () => {},
      );
    }
  }
}

/**
 * Initialize Web Vitals measurement.
 * Call once at app startup.
 */
export function initWebVitals(): void {
  onLCP(reportMetric);
  onINP(reportMetric);
  onCLS(reportMetric);
}
