import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test-setup.ts"],
    exclude: ["e2e/**", "node_modules/**", "dist/**"],
  },
  build: {
    // MapLibre GL is ~800 kB minified — expected; suppress the noise.
    chunkSizeWarningLimit: 900,
    rollupOptions: {
      output: {
        // Split heavy vendor chunks to improve initial load time.
        // MapLibre GL + its deps account for ~800 kB of JS.
        manualChunks: {
          maplibre: ["maplibre-gl"],
          vendor: ["react", "react-dom", "@tanstack/react-query"],
        },
      },
    },
  },
  server: {
    host: "0.0.0.0",
    port: 5173,
    proxy: {
      // Proxy API calls to the backend during local development
      "/api/v1": {
        target: "http://localhost:8000",
        changeOrigin: true,
      },
    },
  },
});
