import { defineConfig, devices } from "@playwright/test";
import { BASE_URL, CLASS_CODE, PASSWORD, PORT } from "./e2e/helpers.js";

export default defineConfig({
  testDir: "e2e",
  // Všechny testy sdílejí jeden server a změny na něm překreslují stránky všem, proto běží po jednom.
  workers: 1,
  forbidOnly: !!process.env.CI,
  reporter: "list",
  use: {
    ...devices["Desktop Chrome"],
    baseURL: BASE_URL,
    contextOptions: { reducedMotion: "reduce" }, // nečekat na animace
    trace: "retain-on-failure",
  },
  webServer: {
    command: "npm run build && exec python3 e2e/server.py",
    url: BASE_URL,
    env: { E2E_PORT: String(PORT), E2E_PASSWORD: PASSWORD, E2E_CLASS_CODE: CLASS_CODE },
    reuseExistingServer: false,
    gracefulShutdown: { signal: "SIGTERM", timeout: 5000 }, // server.py po sobě smaže dočasná data
  },
});
