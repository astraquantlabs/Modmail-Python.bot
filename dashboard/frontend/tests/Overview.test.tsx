import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import App from "../src/App";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("dashboard overview", () => {
  it("renders measured API uptime and does not invent bot runtime metrics", async () => {
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url === "/api/v1/me") {
        return new Response(JSON.stringify({
          id: "123", username: "tester", avatar: null, csrf_token: "csrf-token"
        }), { status: 200, headers: { "Content-Type": "application/json" } });
      }
      if (url === "/api/v1/guilds") {
        return new Response("[]", { status: 200 });
      }
      if (url === "/api/v1/overview") {
        return new Response(JSON.stringify({
          api: { status: "ready", uptime_seconds: 120 },
          bot: { status: "not_connected", metrics_available: false }
        }), { status: 200, headers: { "Content-Type": "application/json" } });
      }
      throw new Error("Unexpected request: " + url);
    }));

    render(
      <MemoryRouter initialEntries={["/dashboard"]}>
        <App />
      </MemoryRouter>
    );

    expect(await screen.findByText("Connected")).toBeInTheDocument();
    expect(screen.getByText("AI helpers: ChatGPT (OpenAI) · Claude (Anthropic)")).toBeInTheDocument();
    expect(screen.getByText("API uptime: 120 seconds")).toBeInTheDocument();
    expect(screen.getByText("Not connected")).toBeInTheDocument();
    expect(screen.getByText("No bot runtime or remote agent is connected")).toBeInTheDocument();
  });
});
