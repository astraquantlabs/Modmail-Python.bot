import { afterEach, describe, expect, it } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import DashboardFrame from "../src/components/DashboardFrame";

afterEach(cleanup);

describe("Programming Bot dashboard frame", () => {
  it("provides original workspace navigation and identifies the active section", () => {
    render(
      <MemoryRouter initialEntries={["/dashboard/installations"]}>
        <DashboardFrame activeSection="installations" title="Installations">
          <h1>Installation workspace</h1>
        </DashboardFrame>
      </MemoryRouter>
    );

    expect(screen.getByRole("navigation", { name: "Dashboard navigation" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Overview/ })).toHaveAttribute("href", "/dashboard");
    expect(screen.getByRole("link", { name: /Servers/ })).toHaveAttribute("href", "/dashboard/servers");
    expect(screen.getByRole("link", { name: /Installations/ })).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("heading", { name: "Installation workspace" })).toBeInTheDocument();
  });

  it("opens and closes its mobile navigation with an accessible control", () => {
    render(
      <MemoryRouter>
        <DashboardFrame activeSection="overview" title="Overview">
          <p>Workspace content</p>
        </DashboardFrame>
      </MemoryRouter>
    );

    const toggle = screen.getByRole("button", { name: "Open dashboard navigation", hidden: true });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    fireEvent.click(screen.getByRole("button", { name: "Close dashboard navigation", hidden: true }));
    expect(screen.getByRole("button", { name: "Open dashboard navigation" })).toHaveAttribute("aria-expanded", "false");
  });
});
