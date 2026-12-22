import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./deployed",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 900_000,
  expect: { timeout: 15_000 },
  reporter: [["list"]],
  outputDir: process.env.MINI_ECOMMERCE_EVIDENCE_DIR ?? "test-results",
  use: {
    headless: false,
    actionTimeout: 15_000,
    navigationTimeout: 120_000,
    trace: "off",
    screenshot: "off",
    video: "off",
  },
});
