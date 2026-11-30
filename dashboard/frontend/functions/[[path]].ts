import { proxyDashboardRequest } from "./proxy";

interface PagesEnvironment {
  DASHBOARD_API_ORIGIN?: string;
}

interface PagesContext {
  request: Request;
  env: PagesEnvironment;
  next: () => Promise<Response>;
}

/** Proxy only /api/* and /auth/*; static assets and SPA routes remain on Pages. */
export async function onRequest({ request, env, next }: PagesContext): Promise<Response> {
  const pathname = new URL(request.url).pathname;
  if (!pathname.startsWith("/api/") && !pathname.startsWith("/auth/")) {
    return next();
  }
  if (!env.DASHBOARD_API_ORIGIN) {
    return new Response("Dashboard API proxy is not configured.", {
      status: 503,
      headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store" },
    });
  }
  try {
    return await proxyDashboardRequest(request, env.DASHBOARD_API_ORIGIN);
  } catch {
    return new Response("Dashboard API is temporarily unavailable.", {
      status: 502,
      headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store" },
    });
  }
}

import { proxyDashboardRequest } from "./proxy";
