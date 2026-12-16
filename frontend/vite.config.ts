/// <reference types="vitest/config" />
import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
import { assetBase, assetUrls } from "./assetBase.ts";

// In development the API runs on :8000 and Vite forwards /api to it.
// In production set VITE_API_URL to the API's origin (or serve both from one origin).
// ASSET_BASE_URL (optional, at build time): the built JS, CSS, fonts and images in assets/ load from there,
// such as a CDN. Unset: from this app, as before. See assetBase.ts.
export default defineConfig(({ mode }) => {
  const assets = assetUrls(assetBase(loadEnv(mode, ".", "ASSET_BASE_URL").ASSET_BASE_URL));
  return {
    plugins: [react()],
    ...(assets ? { experimental: { renderBuiltUrl: assets } } : {}),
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
  };
});
