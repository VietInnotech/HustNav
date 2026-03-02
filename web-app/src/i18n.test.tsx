/**
 * i18n tests — validate bilingual completeness and toggle behavior.
 *
 * Invariant 3: Runtime UX for PoC is bilingual (Vietnamese + English).
 * Invariant 4: No automatic translation fallback; all content is explicit data.
 */

import { cleanup, fireEvent, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { renderWithProviders } from "./test-utils";
import { useI18n, type TranslationKey } from "./i18n";

/** Representative set of all translation keys. */
const ALL_KEYS: TranslationKey[] = [
  "app.title",
  "app.subtitle",
  "lang.toggle",
  "search.placeholder",
  "search.no_results",
  "search.hint",
  "search.building",
  "search.room",
  "search.facility",
  "route.calculate",
  "route.no_route",
  "route.distance",
  "route.steps",
  "route.outdoor",
  "route.indoor",
  "route.floor",
  "route.clear",
  "route.start_node",
  "route.use_gps",
  "map.loading",
  "map.floor_select",
  "detail.building",
  "detail.room",
  "detail.facility",
  "detail.floors",
  "detail.type",
  "detail.capacity",
  "detail.go_here",
  "error.api",
  "error.generic",
];

// Simple component that renders all translation values for a given set of keys.
function TranslationDump() {
  const { lang, t, toggleLang } = useI18n();
  return (
    <div>
      <span data-testid="lang">{lang}</span>
      <span data-testid="title">{t("app.title")}</span>
      <span data-testid="toggle-label">{t("lang.toggle")}</span>
      <button data-testid="toggle-btn" onClick={toggleLang}>
        Toggle
      </button>
      {ALL_KEYS.map((key) => (
        <span key={key} data-testid={`key-${key}`}>
          {t(key)}
        </span>
      ))}
    </div>
  );
}

afterEach(cleanup);

describe("i18n", () => {
  it("defaults to Vietnamese", () => {
    renderWithProviders(<TranslationDump />);
    expect(screen.getByTestId("lang").textContent).toBe("vi");
  });

  it("has all keys returning non-empty values in vi", () => {
    renderWithProviders(<TranslationDump />);
    for (const key of ALL_KEYS) {
      const el = screen.getByTestId(`key-${key}`);
      expect(el.textContent, `vi key "${key}" should not be empty`).toBeTruthy();
    }
  });

  it("has all keys returning non-empty values in en", () => {
    renderWithProviders(<TranslationDump />);
    // Switch to English
    fireEvent.click(screen.getByTestId("toggle-btn"));
    for (const key of ALL_KEYS) {
      const el = screen.getByTestId(`key-${key}`);
      expect(el.textContent, `en key "${key}" should not be empty`).toBeTruthy();
    }
  });

  it("toggles from Vietnamese to English", () => {
    renderWithProviders(<TranslationDump />);
    expect(screen.getByTestId("lang").textContent).toBe("vi");
    expect(screen.getByTestId("toggle-label").textContent).toBe("English");

    fireEvent.click(screen.getByTestId("toggle-btn"));

    expect(screen.getByTestId("lang").textContent).toBe("en");
    expect(screen.getByTestId("toggle-label").textContent).toBe("Tiếng Việt");
  });

  it("toggles back from English to Vietnamese", () => {
    renderWithProviders(<TranslationDump />);

    // Switch to English
    fireEvent.click(screen.getByTestId("toggle-btn"));
    expect(screen.getByTestId("lang").textContent).toBe("en");

    // Switch back to Vietnamese
    fireEvent.click(screen.getByTestId("toggle-btn"));
    expect(screen.getByTestId("lang").textContent).toBe("vi");
  });

  it("app.title is consistent across languages", () => {
    renderWithProviders(<TranslationDump />);
    expect(screen.getByTestId("title").textContent).toBe("HustNav");

    fireEvent.click(screen.getByTestId("toggle-btn"));
    expect(screen.getByTestId("title").textContent).toBe("HustNav");
  });
});
