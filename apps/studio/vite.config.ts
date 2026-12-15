import path from "node:path";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

const runtimePort = process.env.XERXES_RUNTIME_PORT || "8000";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: `http://127.0.0.1:${runtimePort}`,
        changeOrigin: true,
      },
      "/health": {
        target: `http://127.0.0.1:${runtimePort}`,
        changeOrigin: true,
      },
      "/ws": {
        target: `ws://127.0.0.1:${runtimePort}`,
        ws: true,
      },
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/__tests__/setup.ts"],
  },
});
