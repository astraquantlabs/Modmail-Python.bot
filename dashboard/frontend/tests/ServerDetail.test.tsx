import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import App from "../src/App";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("server detail", () => {
  it("shows verified Discord access and bot installation status", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url === "/api/v1/guilds/42") {
        return new Response(JSON.stringify({
          id: "42",
          name: "Python Community",
          icon: null,
          owner: true
        }), { status: 200, headers: { "Content-Type": "application/json" } });
      }
      if (url === "/api/v1/guilds/42/bot-status") {
        return new Response(JSON.stringify({ status: "installed" }), {
          status: 200,
          headers: { "Content-Type": "application/json" }
        });
      }
      if (url === "/api/v1/guilds/42/settings") {
        return new Response(JSON.stringify({
          staff_role: 101,
          automod: { spam: true, links: true, caps: false },
          security: { anti_nuke: { enabled: true } }
        }), { status: 200, headers: { "Content-Type": "application/json" } });
      }
      if (url === "/api/v1/me") {
        return new Response(JSON.stringify({ csrf_token: "csrf-test-token" }), { status: 200 });
      }
      if (url === "/api/v1/guilds/42/settings/history") {
        return new Response(JSON.stringify([]), { status: 200 });
      }
      throw new Error("Unexpected request: " + url);
    });
    vi.stubGlobal("fetch", fetchMock);

    render(
      <MemoryRouter initialEntries={["/dashboard/servers/42"]}>
        <App />
      </MemoryRouter>
    );

    expect(await screen.findByRole("heading", { name: "Python Community" })).toBeInTheDocument();
    expect(screen.getByText("AI helpers: ChatGPT (OpenAI) · Claude (Anthropic)")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByText("installed")).toBeInTheDocument());
    expect(screen.getByText("Server owner")).toBeInTheDocument();
    expect(screen.getByText("2 enabled")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "AutoMod controls" })).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: "Enable spam" })).toBeChecked();
    expect(fetchMock).toHaveBeenCalledTimes(5);
  });

  it("shows a clear message when Discord permissions have been revoked", async () => {
    vi.stubGlobal("fetch", vi.fn(async () =>
      new Response(JSON.stringify({ detail: "Server not found or access denied." }), {
        status: 404,
        headers: { "Content-Type": "application/json" }
      })
    ));

    render(
      <MemoryRouter initialEntries={["/dashboard/servers/42"]}>
        <App />
      </MemoryRouter>
    );

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "This server is no longer available to your Discord account."
    );
  });
});
