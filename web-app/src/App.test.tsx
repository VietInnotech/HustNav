import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToString } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { App } from "./App";
import { I18nProvider } from "./i18n";

function renderApp() {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return renderToString(
    <QueryClientProvider client={qc}>
      <I18nProvider>
        <App />
      </I18nProvider>
    </QueryClientProvider>,
  );
}

describe("App", () => {
  it("renders the app title", () => {
    const html = renderApp();
    expect(html).toContain("HustNav");
  });

  it("renders bilingual language toggle", () => {
    const html = renderApp();
    // Default language is Vietnamese, so toggle should show "English"
    expect(html).toContain("English");
  });

  it("renders search input", () => {
    const html = renderApp();
    // Search placeholder in Vietnamese
    expect(html).toContain("Tìm phòng");
  });
});
