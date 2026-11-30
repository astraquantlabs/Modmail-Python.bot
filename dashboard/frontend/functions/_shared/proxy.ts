export interface PagesProxyEnv {
  API_ORIGIN?: string;
}

function configuredOrigin(value: string | undefined): string | null {
  if (!value) return null;
  try {
    const parsed = new URL(value);
    const localHttp = parsed.protocol === "http:" &&
      ["localhost", "127.0.0.1", "[::1]"].includes(parsed.hostname);
    if (
      (parsed.protocol !== "https:" && !localHttp) ||
      parsed.username ||
      parsed.password ||
      parsed.pathname !== "/" ||
      parsed.search ||
      parsed.hash
    ) return null;
    return parsed.origin;
  } catch {
    return null;
  }
}

/**
 * Reverse-proxy dashboard API traffic to the separately hosted FastAPI service.
 * The upstream is configured by a Pages environment binding, never by user input.
 */
export async function proxyApiRequest(
  request: Request,
  env: PagesProxyEnv
): Promise<Response> {
  const origin = configuredOrigin(env.API_ORIGIN);
  if (!origin) {
    return Response.json(
      { detail: "Dashboard API origin is not configured safely." },
      { status: 503 }
    );
  }

  const incoming = new URL(request.url);
  if (!incoming.pathname.startsWith("/api/") && !incoming.pathname.startsWith("/auth/")) {
    return new Response("Not found", { status: 404 });
  }

  const headers = new Headers(request.headers);
  for (const name of ["host", "content-length", "connection", "transfer-encoding"]) {
    headers.delete(name);
  }
  headers.set("X-Forwarded-Host", incoming.host);
  headers.set("X-Forwarded-Proto", incoming.protocol.slice(0, -1));

  const target = new URL(incoming.pathname + incoming.search, origin);
  const hasBody = request.method !== "GET" && request.method !== "HEAD";
  const init = {
    method: request.method,
    headers,
    body: hasBody ? request.body : undefined,
    redirect: "manual" as RequestRedirect,
    // Cloudflare Workers support streaming request bodies.
    duplex: "half"
  } as RequestInit & { duplex: "half" };

  try {
    const upstream = await fetch(new Request(target, init));
    const responseHeaders = new Headers(upstream.headers);
    // OAuth callbacks and authenticated API responses must never be cached at the edge.
    responseHeaders.set("Cache-Control", "no-store");
    responseHeaders.set("X-Content-Type-Options", "nosniff");
    return new Response(upstream.body, {
      status: upstream.status,
      statusText: upstream.statusText,
      headers: responseHeaders
    });
  } catch {
    return Response.json(
      { detail: "Dashboard API is temporarily unavailable." },
      { status: 502 }
    );
  }
}
