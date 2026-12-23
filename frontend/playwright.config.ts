import { defineConfig } from "@playwright/test";

// Needs a running stack with the demo seeded. APP_URL defaults to the Docker stack.
export default defineConfig({
  testDir: "e2e",
  timeout: 45_000,
  workers: 2,
  reporter: "list",
  use: { baseURL: process.env.APP_URL ?? "http://localhost:5183", locale: "en-GB", trace: "retain-on-failure" },
});
