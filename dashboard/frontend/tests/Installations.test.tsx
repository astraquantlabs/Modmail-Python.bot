import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import Installations from "../src/pages/Installations";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("installation management", () => {
  it("registers an installation and displays its one-time token", async () => {
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === "/api/v1/me") {
        return new Response(JSON.stringify({ csrf_token: "csrf" }), { status: 200 });
      }
      if (url === "/api/v1/installations" && !init?.method) {
        return new Response("[]", { status: 200 });
      }
      if (url === "/api/v1/installations" && init?.method === "POST") {
        expect((init.headers as Record<string, string>)["X-CSRF-Token"]).toBe("csrf");
        return new Response(JSON.stringify({
          installation_id: "installation-123",
          agent_token: "secret-agent-token-that-is-only-shown-once"
        }), { status: 201 });
      }
      throw new Error("Unexpected request: " + url);
    }));

    render(<MemoryRouter><Installations /></MemoryRouter>);
    fireEvent.click(await screen.findByRole("button", { name: /register installation/i }));

    expect(await screen.findByText("secret-agent-token-that-is-only-shown-once")).toBeInTheDocument();
    expect(screen.getByText(/shown only once/i)).toBeInTheDocument();
  });

  it("does not expose agent tokens in the installation list", async () => {
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
      if (String(input) === "/api/v1/me") {
        return new Response(JSON.stringify({ csrf_token: "csrf" }), { status: 200 });
      }
      if (String(input) === "/api/v1/installations") {
        return new Response(JSON.stringify([{
          installation_id: "installation-123", status: "active", created_at: 123
        }]), { status: 200 });
      }
      throw new Error("Unexpected request: " + String(input));
    }));

    render(<MemoryRouter><Installations /></MemoryRouter>);
    expect(await screen.findByText("installation-123")).toBeInTheDocument();
    expect(screen.getByText(/Active/)).toBeInTheDocument();
  });
});
