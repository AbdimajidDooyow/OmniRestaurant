import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  timeout: 120000,
  use: {
    baseURL: process.env.OMNI_BROWSER_URL || "http://127.0.0.1:5173",
    channel: process.env.OMNI_BROWSER_CHANNEL || "chrome",
    headless: true,
  },
});
