import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import i18n from "../../i18n";
import PlanPage from "./PlanPage";
import StartPage from "./StartPage";

const run = { id: "r1", project_id: null as string | null, agent: "planner", status: "done", error: null as string | null, result: {}, input_tokens: 1000, output_tokens: 500, cost_usd: 0.014,
  created_at: "2026-12-23T10:00:00Z", finished_at: null, question: null, steps: [] };
const suggestion = (id: string, proposed: object) => ({ id, kind: "", proposed, reason: `why ${id}`, confidence: "low", status: "proposed" });
const plan = { run, objective: "Follow laptops", name: "Laptops", industry: "", warnings: ["Price history starts now."], suggestions: [
  suggestion("c1", { kind: "competitor", name: "Shop A", website: null }),
  suggestion("c2", { kind: "competitor", name: "Shop B", website: null }),
  suggestion("e1", { kind: "entity_type", key: "laptop", label: "Laptop", name_from: "model", ignore_words: [], variant_on: [], match_threshold: 95, attributes: [
    { key: "model", label: "Model", type: "string", metric: false, required: true }, { key: "price", label: "Price", type: "money", metric: true, required: false },
    { key: "ram", label: "Memory", type: "quantity", metric: true, required: false }] }),
  suggestion("k1", { kind: "kpi", label: "Average memory", metric: "ram", aggregation: "avg" })] };

let sent: { path: string; body: { name: string; items: { suggestion_id: string | null; item: Record<string, unknown> }[] } }[];
function serve(routes: Record<string, unknown>) {
  sent = [];
  vi.stubGlobal("fetch", vi.fn(async (path: string, init?: RequestInit) => {
    if (init?.method === "POST") sent.push({ path, body: JSON.parse(String(init.body)) });
    return new Response(JSON.stringify(routes[path] ?? []), { status: 200 });
  }));
}
const show = (at: string) => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={[at]}><Routes>
    <Route path="/projects/new" element={<StartPage />} /><Route path="/projects/new/plan/:runId" element={<PlanPage />} />
    <Route path="/projects/:id/*" element={<p>project page</p>} />
  </Routes></MemoryRouter></QueryClientProvider>);

beforeEach(() => i18n.changeLanguage("en"));

describe("plan review", () => {
  it("sends the kept, edited and added lines, and nothing else", async () => {
    serve({ "/api/plans/r1": plan, "/api/plans/r1/project": { id: "p1" } });
    const user = userEvent.setup();
    show("/projects/new/plan/r1");
    expect(await screen.findByText("Price history starts now.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Remove: Shop A" }));
    await user.click(screen.getByRole("button", { name: "Edit: Shop B" }));
    await user.type(screen.getByLabelText("Name"), " Maroc");
    await user.click(screen.getByRole("button", { name: "Add: Keywords" }));
    const create = screen.getByRole("button", { name: "Create the project" });
    expect(create).toBeDisabled();                                   // the new keyword is empty
    await user.type(screen.getByLabelText("Keyword"), "promo");
    await user.click(create);
    await screen.findByText("project page");
    const items = sent[0].body.items;
    expect(items.map((i) => i.suggestion_id)).toEqual(["c2", "e1", "k1", null]);
    expect(items[0].item.name).toBe("Shop B Maroc");
    expect(items[3].item).toEqual({ kind: "keyword", text: "promo" });
  });
  it("blocks a figure whose measure was removed, until it is restored or removed", async () => {
    serve({ "/api/plans/r1": plan });
    const user = userEvent.setup();
    show("/projects/new/plan/r1");
    await user.click(await screen.findByRole("button", { name: "Edit: Laptop" }));
    await user.click(screen.getByRole("button", { name: "Remove: Memory" }));
    expect(screen.getByText(/no longer collected/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Create the project" })).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "Remove: Average memory" }));
    expect(screen.getByRole("button", { name: "Create the project" })).toBeEnabled();
  });
  it("explains a failure and does not offer a used plan again", async () => {
    serve({ "/api/plans/r1": { ...plan, suggestions: [], run: { ...run, status: "failed", error: "The AI budget of this month is used up." } } });
    const first = show("/projects/new/plan/r1");
    expect(await screen.findByRole("alert")).toHaveTextContent("budget of this month");
    first.unmount();
    serve({ "/api/plans/r1": { ...plan, run: { ...run, project_id: "p1" } } });
    show("/projects/new/plan/r1");
    expect(await screen.findByRole("link", { name: "Open the project" })).toHaveAttribute("href", "/projects/p1");
    expect(screen.queryByRole("button", { name: "Create the project" })).toBeNull();
  });
});

describe("start page", () => {
  const template = { key: "x", icon: "", demo: true, industry: "", name: { en: "Phones" }, description: { en: "Demo" }, config: {}, sources: [{ name: "S", url: "http://demo-sites/a" }] };
  it("works from a template when the AI is off", async () => {
    serve({ "/api/llm/status": { enabled: false, models: {}, spent_usd: 0, budget_usd: 20, embeddings: "" }, "/api/templates": [template], "/api/projects": { id: "p2" } });
    show("/projects/new");
    expect(await screen.findByText(/switched off/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Propose a plan" })).toBeDisabled();
    await userEvent.click(await screen.findByRole("button", { name: "Use this template: Phones" }));
    await screen.findByText("project page");
    await waitFor(() => expect(sent.map((s) => s.path)).toEqual(["/api/projects", "/api/projects/p2/sources"]));
  });
  it("sends the objective when the AI is on", async () => {
    serve({ "/api/llm/status": { enabled: true, models: {}, spent_usd: 0.014, budget_usd: 20, embeddings: "" }, "/api/plans": run, "/api/plans/r1": plan });
    show("/projects/new");
    const box = await screen.findByLabelText(/Analytical objective/);
    await waitFor(() => expect(box).toBeEnabled());
    await screen.findByText(/US\$0.014/);
    await userEvent.type(box, "Follow laptop prices");
    await userEvent.click(within(document.body).getByRole("button", { name: "Propose a plan" }));
    expect(await screen.findByText("Review the plan")).toBeInTheDocument();
    expect(sent[0].body).toEqual({ objective: "Follow laptop prices", language: "en" });
  });
});
