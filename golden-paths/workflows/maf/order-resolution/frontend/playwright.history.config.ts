import { defineConfig, devices } from "@playwright/test";

const baseURL = "http://127.0.0.1:4175";

export default defineConfig({
  testDir: "../verification/tests/frontend/e2e",
  testMatch: [
    "history.spec.ts",
    "activity-live.spec.ts",
    "durable-events.spec.ts",
    "optional-adapters.spec.ts",
    "protocol-context.spec.ts",
  ],
  outputDir: "test-results-history",
  workers: 1,
  retries: 0,
  reporter: [["list"]],
  use: {
    ...devices["Desktop Chrome"],
    baseURL,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  webServer: {
    command: "npm exec vite -- .. --config vite.config.ts --host 127.0.0.1 --port 4175",
    url: baseURL + "/verification/tests/frontend/e2e/activity-live.html",
    reuseExistingServer: false,
  },
});
