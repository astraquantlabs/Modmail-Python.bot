import { afterEach, describe, expect, it } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import App from "../src/App";

afterEach(cleanup);

describe("public legal pages", () => {
  it("renders a real privacy notice instead of a placeholder", async () => {
    render(<MemoryRouter initialEntries={["/legal/privacy"]}><App /></MemoryRouter>);

    expect(screen.getByRole("heading", { name: "Privacy notice" })).toBeInTheDocument();
    expect(screen.getByText("Discord sign-in")).toBeInTheDocument();
    expect(screen.getByText(/OAuth access token used server-side/)).toBeInTheDocument();
    expect(screen.getByText("Configuration history")).toBeInTheDocument();
    expect(screen.queryByText(/page is a project information placeholder/i)).not.toBeInTheDocument();
  });

  it("explains the MIT license and operator responsibilities in the terms", () => {
    render(<MemoryRouter initialEntries={["/terms"]}><App /></MemoryRouter>);

    expect(screen.getByText("Software license")).toBeInTheDocument();
    expect(screen.getByText(/Programming Bot is open-source software distributed under the MIT License/)).toBeInTheDocument();
    expect(screen.getByText("Self-hosted operation")).toBeInTheDocument();
  });

  it("publishes community conduct and security rules", () => {
    render(<MemoryRouter initialEntries={["/rules"]}><App /></MemoryRouter>);

    expect(screen.getByText("Treat people respectfully")).toBeInTheDocument();
    expect(screen.getByText("Protect your account")).toBeInTheDocument();
  });

  it("includes the required non-affiliation and no-guarantee legal notice", () => {
    render(<MemoryRouter initialEntries={["/legal"]}><App /></MemoryRouter>);

    expect(screen.getByRole("heading", { name: "Legal notice" })).toBeInTheDocument();
    expect(screen.getByText("Third-party AI names and trademarks")).toBeInTheDocument();
    expect(screen.getByText(/not owned, operated, sponsored, endorsed, certified or officially affiliated/)).toBeInTheDocument();
    expect(screen.getByText("No guarantee against legal claims or platform action")).toBeInTheDocument();
    expect(screen.getByText(/does not.*guarantee that a rights holder will never/)).toBeInTheDocument();
  });

});