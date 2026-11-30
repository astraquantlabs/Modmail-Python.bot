import { afterEach, describe, expect, it, vi } from "vitest";
import { proxyApiRequest } from "../functions/_shared/proxy";

afterEach(() => vi.unstubAllGlobals());

describe("Cloudflare Pages API proxy", () => {
  it("forwards API methods, cookies, CSRF headers and query strings", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const upstream = input instanceof Request ? input : new Request(input, init);
      expect(upstream.url).toBe("https://bot.example/api/v1/guilds/42/settings?view=full");
      expect(upstream.method).toBe("PUT");
      expect(upstream.headers.get("cookie")).toBe("dashboard_session=session-value");
      expect(upstream.headers.get("x-csrf-token")).toBe("csrf-value");
      expect(await upstream.text()).toBe('{"automod":{"spam":false}}');
      return new Response('{"saved":true}', {
        status: 200,
        headers: { "Content-Type": "application/json", "X-Upstream": "api" }
      });
    });
    vi.stubGlobal("fetch", fetchMock);

    const request = new Request(
      "https://pages.example/api/v1/guilds/42/settings?view=full",
      {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
          Cookie: "dashboard_session=session-value",
          "X-CSRF-Token": "csrf-value"
        },
        body: '{"automod":{"spam":false}}'
      }
    );

    const response = await proxyApiRequest(request, { API_ORIGIN: "https://bot.example" });

    expect(response.status).toBe(200);
    expect(response.headers.get("x-upstream")).toBe("api");
    expect(response.headers.get("cache-control")).toBe("no-store");
    expect(response.headers.get("x-content-type-options")).toBe("nosniff");
    expect(await response.json()).toEqual({ saved: true });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("preserves upstream OAuth redirects and Set-Cookie headers", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(null, {
      status: 303,
      headers: {
        Location: "https://pages.example/dashboard",
        "Set-Cookie": "dashboard_session=abc; HttpOnly; Secure; SameSite=Lax; Path=/"
      }
    })));

    const response = await proxyApiRequest(
      new Request("https://pages.example/auth/discord/callback?code=abc"),
      { API_ORIGIN: "https://bot.example" }
    );

    expect(response.status).toBe(303);
    expect(response.headers.get("location")).toBe("https://pages.example/dashboard");
    expect(response.headers.get("set-cookie")).toContain("dashboard_session=abc");
  });

  it.each([
    {},
    { API_ORIGIN: "http://public-api.example" },
    { API_ORIGIN: "https://user:pass@bot.example" },
    { API_ORIGIN: "https://bot.example/base/path" }
  ])("rejects unsafe or missing API origins", async env => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    const response = await proxyApiRequest(
      new Request("https://pages.example/api/v1/health"),
      env
    );

    expect(response.status).toBe(503);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("returns a generic gateway error when the API host is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw new Error("private network detail"); }));

    const response = await proxyApiRequest(
      new Request("https://pages.example/api/v1/health"),
      { API_ORIGIN: "https://bot.example" }
    );

    expect(response.status).toBe(502);
    expect(await response.text()).not.toContain("private network detail");
  });
});
