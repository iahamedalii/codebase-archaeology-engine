import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { loadEnv } from "vite";
import { defineConfig } from "vitest/config";

import { securityPolicy } from "./vite-csp";

// In development the browser talks to Vite, and Vite forwards /api to the Flask API. The browser
// therefore sees a single origin and no CORS configuration is needed locally.
const apiTarget = process.env["API_PROXY_TARGET"] ?? "http://127.0.0.1:5000";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, import.meta.dirname, "VITE_");
  return {
    plugins: [react(), tailwindcss(), securityPolicy(env)],
    server: {
      host: "127.0.0.1",
      port: 5173,
      strictPort: true,
      proxy: { "/api": { target: apiTarget, changeOrigin: false } },
    },
    test: {
      environment: "jsdom",
      globals: true,
      setupFiles: ["./src/test/setup.ts"],
      css: false,
      restoreMocks: true,
    },
  };
});
