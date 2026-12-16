/// <reference types="vitest/config" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development the API runs on :8000 and Vite forwards /api to it.
// In production set VITE_API_URL to the API's origin (or serve both from one origin).
export default defineConfig({
  plugins: [react()],
  server: {
    // changeOrigin off: the API sees the Vite address, so a Google sign-in comes back through Vite too.
    proxy: { "/api": { target: "http://127.0.0.1:8000", changeOrigin: false } },
  },
  test: {
    globals: true,
    environment: "jsdom",
    setupFiles: ["./src/test-setup.ts"],
    // fonts.test.ts reads these two as text (?raw), which Vitest otherwise empties.
    css: { include: [/src\/(fonts|styles)\.css/] },
  },
});
