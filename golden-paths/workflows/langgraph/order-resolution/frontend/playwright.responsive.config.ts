import { defineConfig, devices } from "@playwright/test";

const baseURL = "http://127.0.0.1:4175";

export default defineConfig({
  testDir: "../verification/tests/frontend/e2e",
  testMatch: "studio-responsive.spec.ts",
  workers: 1,
  use: { ...devices["Desktop Chrome"], baseURL },
  webServer: {
    command: "npm exec vite -- .. --config vite.config.ts --host 127.0.0.1 --port 4175",
    url: baseURL + "/verification/tests/frontend/e2e/studio-fixture.html",
    reuseExistingServer: false,
  },
});
