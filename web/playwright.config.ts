import { defineConfig } from "@playwright/test";

const SITE = "http://localhost:3010";
const API = "http://127.0.0.1:8010";

export default defineConfig({
  testDir: "./e2e",
  outputDir: ".e2e/results",
  // The tests share one throwaway database, so they run one at a time.
  workers: 1,
  fullyParallel: false,
  timeout: 60_000,
  reporter: [["list"]],
  use: {
    baseURL: SITE,
    locale: "ar-EG",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    { name: "setup", testMatch: /auth\.setup\.ts/ },
    { name: "site", testMatch: /\.spec\.ts/, dependencies: ["setup"] },
  ],
  webServer: [
    {
      command: "node e2e/prepare-backend.mjs",
      url: `${API}/api/health/`,
      reuseExistingServer: false,
      timeout: 120_000,
      stdout: "ignore",
      stderr: "pipe",
    },
    {
      command: "npm run build && npx next start -p 3010",
      url: `${SITE}/sign-in`,
      reuseExistingServer: false,
      timeout: 300_000,
      env: { API_URL: API, NEXT_TELEMETRY_DISABLED: "1" },
    },
  ],
});
