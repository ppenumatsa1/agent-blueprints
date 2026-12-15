import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
  test: {
    environment: "jsdom",
    dir: fileURLToPath(new URL("../verification/tests/frontend/unit", import.meta.url)),
    include: ["**/*.test.{ts,tsx}"],
    setupFiles: ["../verification/tests/frontend/unit/setup.ts"],
  },
});
