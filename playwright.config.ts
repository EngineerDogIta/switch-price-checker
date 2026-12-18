import fs from "node:fs";
import { chromium, defineConfig } from "@playwright/test";

const usaNoSandbox = Boolean(process.env.CI || process.env.SE_PREZZI_NO_SANDBOX);
const browserCustom = process.env.SE_PREZZI_BROWSER;
const browserBundledEsiste = (() => {
  try {
    return fs.existsSync(chromium.executablePath());
  } catch {
    return false;
  }
})();
const chromeSistema = [
  "/usr/bin/google-chrome",
  "/usr/bin/google-chrome-stable",
  "/usr/bin/chromium",
  "/usr/bin/chromium-browser",
].find((p) => fs.existsSync(p));

const executablePath = browserCustom || (browserBundledEsiste ? undefined : chromeSistema);

export default defineConfig({
  testDir: "./pipeline/e2e",
  timeout: 30_000,
  retries: process.env.CI ? 1 : 0,
  reporter: "list",
  use: {
    browserName: "chromium",
    headless: true,
    launchOptions: {
      ...(executablePath ? { executablePath } : {}),
      args: [
        "--allow-file-access-from-files",
        ...(usaNoSandbox ? ["--no-sandbox", "--disable-setuid-sandbox"] : []),
      ],
    },
  },
});
