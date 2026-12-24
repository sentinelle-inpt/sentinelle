import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import i18n from "../i18n";
import ErrorBoundary from "./ErrorBoundary";
import { Badge, ErrorBox, fmtNum, fmtPercent } from "./ui";

beforeEach(() => i18n.changeLanguage("en"));

describe("ui", () => {
  it("translates known statuses and still shows unknown ones", async () => {
    render(<><Badge value="out_of_stock" /><Badge value="brand_new_state" /></>);
    expect(screen.getByText("out of stock")).toBeInTheDocument();
    expect(screen.getByText("brand new state")).toBeInTheDocument();
  });
  it("announces errors with their details", () => {
    render(<ErrorBox error={{ message: "Not ready", details: ["Add a source"] }} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Not readyAdd a source");
  });
  it("formats numbers for the language", async () => {
    expect(fmtNum(8999.5)).toBe("8,999.5");
    await i18n.changeLanguage("fr");
    expect(fmtNum(8999.5)).toMatch(/^8\s999,5$/);
    expect(fmtPercent(2.3)).toMatch(/^2,3\s%$/);
    expect(fmtNum(null)).toBe("—");
  });
  it("shows a recovery message when a page crashes", () => {
    const quiet = vi.spyOn(console, "error").mockImplementation(() => {});
    const Broken = () => { throw new Error("boom"); };
    render(<ErrorBoundary><Broken /></ErrorBoundary>);
    expect(screen.getByRole("button", { name: "Reload" })).toBeInTheDocument();
    quiet.mockRestore();
  });
});
