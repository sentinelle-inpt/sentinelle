import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

const EMAIL = "demo@sentinelle.ma", PASSWORD = "Demo2026!";

async function login(page: Page, lang: string, theme: string) {
  await page.addInitScript(([l, t]) => {
    localStorage.setItem("sentinelle.language", l);
    localStorage.setItem("sentinelle.theme", t);
  }, [lang, theme]);
  await page.goto("/login");
  await page.locator('input[type="email"]').fill(EMAIL);
  await page.locator('input[type="password"]').fill(PASSWORD);
  await page.locator('button[type="submit"]').click();
  await expect(page.locator("aside nav")).toBeVisible();
}

for (const [lang, dir, theme, projects] of [
  ["en", "ltr", "light", "Projects"], ["fr", "ltr", "dark", "Projets"],
  ["ar", "rtl", "light", "المشاريع"], ["ar", "rtl", "dark", "المشاريع"],
]) {
  test(`shell works and is accessible: ${lang}, ${theme}`, async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("response", (r) => { if (r.url().includes("/api/") && r.status() >= 400) errors.push(`${r.status()} ${r.url()}`); });
    await login(page, lang, theme);
    await expect(page.locator("html")).toHaveAttribute("dir", dir);
    expect(await page.locator("html").evaluate((e) => e.classList.contains("dark"))).toBe(theme === "dark");
    const side = (await page.locator("aside").boundingBox())!;
    expect(side.x > 300).toBe(dir === "rtl");                       // the sidebar moves to the right in Arabic
    const scan = async (name: string) => {
      const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
      expect(violations.map((v) => `${name}: ${v.id}: ${v.nodes.slice(0, 3).map((n) => n.target).join(" ")}`)).toEqual([]);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      expect(overflow, `${name} scrolls sideways`).toBeLessThanOrEqual(1);
    };
    await page.waitForLoadState("networkidle");
    await scan("home");
    await page.locator("aside").getByRole("link", { name: projects }).click();
    await page.waitForLoadState("networkidle");
    await scan("projects");
    await page.locator('main input[type="search"]').fill("(demo)");      // the gallery names only the project in front
    await page.locator("main a", { hasText: "(demo)" }).first().click();
    for (const tab of ["overview", "configuration", "collection", "executions", "data", "analysis", "dashboards", "documents", "alerts", "agents", "reports"]) {
      const link = page.locator(`main nav a[href$="/${tab}"]`);
      await link.click();
      await expect(link).toHaveAttribute("aria-current", "page");      // the new screen is shown, not still loading
      await page.waitForLoadState("networkidle");
      await scan(tab);
    }
    expect(errors).toEqual([]);
  });
}

test("command palette opens with the keyboard and finds a project", async ({ page }) => {
  await login(page, "en", "light");
  await page.keyboard.press("Control+k");
  await page.keyboard.type("smartphones");
  await expect(page.getByRole("option", { name: /^Smartphones.*\(demo\)/ })).toBeVisible();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/projects\/[0-9a-f-]{36}/);
});

test("small screens use a menu drawer", async ({ page }) => {
  await login(page, "en", "light");
  await page.setViewportSize({ width: 390, height: 800 });
  await expect(page.getByRole("button", { name: "Search" })).toBeVisible();      // icon only: still has a name
  await page.getByRole("button", { name: "Menu" }).click();
  await page.getByRole("dialog").getByRole("link", { name: "Projects" }).click();
  await expect(page).toHaveURL(/\/projects$/);
  await expect(page.getByRole("dialog")).toBeHidden();
});

test("a project can start from a template, whatever the AI settings", async ({ page }) => {
  await login(page, "en", "light");
  await page.goto("/projects/new");
  const use = page.getByRole("button", { name: /^Use this template: SaaS/ });
  await expect(use).toBeVisible();
  await page.waitForLoadState("networkidle");
  const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
  expect(violations.map((v) => `${v.id}: ${v.nodes.slice(0, 3).map((n) => n.target).join(" ")}`)).toEqual([]);
  await use.click();
  await expect(page).toHaveURL(/\/projects\/[0-9a-f-]{36}\/configuration$/);
  await expect(page.getByRole("cell", { name: "Tasklane pricing", exact: true })).toBeVisible();
  const id = page.url().split("/")[4];
  const token = await page.evaluate(() => localStorage.getItem("sentinelle.token"));
  const removed = await page.request.delete(`/api/projects/${id}`, { headers: { Authorization: `Bearer ${token}` } });
  expect(removed.status()).toBe(204);                                  // leaves the demo account as it was
});

test("a visitor sees the public page, then logs in", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Suivez les prix");
  await page.waitForLoadState("networkidle");
  const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
  expect(violations.map((v) => `${v.id}: ${v.nodes.slice(0, 3).map((n) => n.target).join(" ")}`)).toEqual([]);
  await page.getByRole("button", { name: "Produit suivant" }).click();
  await page.getByRole("button", { name: /^Ouvrir le relevé ↗/ }).click();
  await expect(page.getByRole("heading", { name: /NovaTech/ })).toBeVisible();
  await page.getByRole("link", { name: /Se connecter/ }).first().click();
  await expect(page).toHaveURL(/\/login$/);
  await page.goto("/projects");
  await expect(page).toHaveURL(/\/login$/);                             // private pages stay private
});

for (const [path, theme] of [["/login", "light"], ["/register", "dark"]]) {
  test(`${path} is accessible: ${theme}`, async ({ page }) => {
    await page.addInitScript((t) => { localStorage.setItem("sentinelle.language", "en"); localStorage.setItem("sentinelle.theme", t); }, theme);
    await page.goto(path);
    await expect(page.locator("form")).toBeVisible();
    const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
    expect(violations.map((v) => `${v.id}: ${v.nodes.slice(0, 3).map((n) => n.target).join(" ")}`)).toEqual([]);
  });
}

test("the archive searches, changes view and deletes a project", async ({ page }) => {
  await login(page, "en", "light");
  const token = await page.evaluate(() => localStorage.getItem("sentinelle.token"));
  const name = `Archive check ${Date.now()}`;
  const made = await page.request.post("/api/projects", { headers: { Authorization: `Bearer ${token}` }, data: { name } });
  expect(made.ok()).toBe(true);
  await page.goto("/projects");
  const caption = page.locator(".caption h2");
  const first = await caption.textContent();
  await page.getByRole("button", { name: "Next project" }).click();
  await expect(caption).not.toHaveText(first!);
  await page.keyboard.press("ArrowLeft");
  await expect(caption).toHaveText(first!);
  await page.getByRole("searchbox", { name: "Search projects" }).fill(name);
  await expect(caption).toHaveText(name);
  await page.getByRole("button", { name: "Grid view" }).click();
  await expect(page.locator(".gridMode .catalogRow")).toHaveCount(1);
  await page.getByRole("button", { name: "List view" }).click();
  page.on("dialog", (d) => void d.accept());
  await page.getByRole("button", { name: `Delete ${name}` }).click();
  await expect(page.getByText("No matching projects.")).toBeVisible();
});
