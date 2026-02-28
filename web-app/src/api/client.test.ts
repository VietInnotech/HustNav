/**
 * API client tests — validates error handling and request construction.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "./client";

describe("ApiError", () => {
  it("has correct name", () => {
    const err = new ApiError(404, "Not found");
    expect(err.name).toBe("ApiError");
  });

  it("has correct status", () => {
    const err = new ApiError(422, "Validation failed");
    expect(err.status).toBe(422);
  });

  it("has correct message", () => {
    const err = new ApiError(500, "Server error");
    expect(err.message).toBe("Server error");
  });

  it("is an instance of Error", () => {
    const err = new ApiError(400, "Bad request");
    expect(err).toBeInstanceOf(Error);
  });
});

describe("API client fetch behavior", () => {
  const originalFetch = globalThis.fetch;

  beforeEach(() => {
    // Reset module cache so we can mock fetch
    vi.resetModules();
  });

  afterEach(() => {
    globalThis.fetch = originalFetch;
    vi.restoreAllMocks();
  });

  it("throws ApiError on non-ok response", async () => {
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 404,
      statusText: "Not Found",
      json: () => Promise.resolve({ detail: "Building not found" }),
    });

    // Dynamic import so mocked fetch is picked up
    const { fetchBuildings } = await import("./client");

    await expect(fetchBuildings()).rejects.toThrow("Building not found");
  });

  it("throws ApiError with statusText when json body fails", async () => {
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 502,
      statusText: "Bad Gateway",
      json: () => Promise.reject(new Error("parse error")),
    });

    const { fetchBuildings } = await import("./client");

    await expect(fetchBuildings()).rejects.toThrow("Bad Gateway");
  });

  it("parses successful JSON response", async () => {
    const mockData = [{ id: 1, name: "D9", code: "D9" }];
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(mockData),
    });

    const { fetchBuildings } = await import("./client");
    const result = await fetchBuildings();
    expect(result).toEqual(mockData);
  });

  it("includes Content-Type header in requests", async () => {
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve([]),
    });

    const { fetchBuildings } = await import("./client");
    await fetchBuildings();

    expect(globalThis.fetch).toHaveBeenCalledWith(
      expect.any(String),
      expect.objectContaining({
        headers: expect.objectContaining({
          "Content-Type": "application/json",
        }),
      }),
    );
  });
});
