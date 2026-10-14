import { defineConfig } from "@playwright/test";
export default defineConfig({ testDir: "./tests/browser", timeout: 45000, use: { baseURL: process.env.BASE_URL || "http://127.0.0.1:3000", headless: true, viewport: { width: 1200, height: 900 } }, workers: 1, reporter: "list" });
