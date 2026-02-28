/**
 * Vitest setup file — provides browser API stubs for jsdom environment.
 *
 * MapLibre GL JS requires URL.createObjectURL at module load time.
 */

import "@testing-library/jest-dom/vitest";

// Stub URL.createObjectURL / revokeObjectURL for MapLibre worker setup
if (typeof window !== "undefined") {
  window.URL.createObjectURL =
    window.URL.createObjectURL ?? (() => "blob:test");
  window.URL.revokeObjectURL = window.URL.revokeObjectURL ?? (() => {});
}
