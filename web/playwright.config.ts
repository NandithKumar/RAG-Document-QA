import { defineConfig } from "@playwright/test";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
const folder = mkdtempSync(join(tmpdir(), "folio-test-"));
const baseURL = "http://127.0.0.1:8199";
export default defineConfig({
  testDir: "./tests",
  workers: 1,
  timeout: 100000,
  expect: { timeout: 15000 },
  use: {
    baseURL,
    launchOptions: { executablePath: process.env.CHROMIUM_PATH },
  },
  webServer: {
    cwd: "..",
    command: 'python app.py --port 8199 --data "' + folder + '"',
    url: baseURL,
    timeout: 30000,
  },
});
