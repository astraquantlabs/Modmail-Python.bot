/** Same-origin proxy from Cloudflare Pages to the self-hosted dashboard API. */
export function dashboardApiTarget(requestUrl: string, apiOrigin: string): string {
  let origin: URL;
  try {
    origin = new URL(apiOrigin);
  } catch {
    throw new Error("DASHBOARD_API_ORIGIN must be a valid URL.");
  }
  if (
    !["https:", "http:"].includes(origin.protocol) ||
    origin.username ||
    origin.password ||
    origin.pathname !== "/" ||
    origin.search ||
    origin.hash
  ) {
    throw new Error("DASHBOARD_API_ORIGIN must be an HTTP(S) origin without credentials or a path.");
  }

  const incoming = new URL(requestUrl);
  if (!incoming.pathname.startsWith("/api/") && !incoming.pathname.startsWith("/auth/")) {
    throw new Error("Only dashboard API and authentication routes may be proxied.");
  }
  return new URL(incoming.pathname + incoming.search, origin.origin).toString();
}

export async function proxyDashboardRequest(
  request: Request,
  apiOrigin: string,
  fetcher: typeof fetch = fetch,
): Promise<Response> {
  const target = dashboardApiTarget(request.url, apiOrigin);
  const headers = new Headers(request.headers);
  headers.delete("host");
  const init: RequestInit = {
    method: request.method,
    headers,
    redirect: "manual",
  };
  if (request.method !== "GET" && request.method !== "HEAD") {
    init.body = request.body;
  }
  return fetcher(new Request(target, init));
}
