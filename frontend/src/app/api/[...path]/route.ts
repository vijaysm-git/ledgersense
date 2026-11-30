import { cookies } from "next/headers";
import { NextResponse } from "next/server";
import { timingSafeEqual } from "node:crypto";

export const runtime = "nodejs";

type RouteContext = { params: Promise<{ path: string[] }> };

function matchesConfiguredToken(candidate: string, configured: string): boolean {
  const candidateBytes = Buffer.from(candidate);
  const configuredBytes = Buffer.from(configured);
  return candidateBytes.length === configuredBytes.length
    && timingSafeEqual(candidateBytes, configuredBytes);
}

async function proxy(request: Request, context: RouteContext): Promise<Response> {
  const configured = process.env.LEDGERSENSE_API_TOKEN ?? "";
  const { path } = await context.params;
  const isHealthCheck = path.length === 1 && path[0] === "health";
  const session = (await cookies()).get("ledger_session")?.value ?? "";

  if (configured.length < 32) {
    return NextResponse.json({ detail: "API authentication is not configured." }, { status: 503 });
  }
  if (!isHealthCheck && !matchesConfiguredToken(session, configured)) {
    return NextResponse.json({ detail: "Authentication required." }, { status: 401 });
  }

  const backend = process.env.LEDGERSENSE_BACKEND_URL ?? "http://127.0.0.1:8000";
  const target = new URL(
    `/api/${path.map((part) => encodeURIComponent(part)).join("/")}${new URL(request.url).search}`,
    backend,
  );
  const headers = new Headers();
  const contentType = request.headers.get("content-type");
  const tenantId = request.headers.get("x-tenant-id");
  const forwardedFor = request.headers.get("x-forwarded-for");
  if (contentType) headers.set("content-type", contentType);
  if (tenantId) headers.set("x-tenant-id", tenantId);
  if (forwardedFor) headers.set("x-forwarded-for", forwardedFor);
  if (!isHealthCheck) headers.set("authorization", `Bearer ${configured}`);

  const method = request.method.toUpperCase();
  const body = method === "GET" || method === "HEAD" ? undefined : await request.arrayBuffer();
  try {
    const upstream = await fetch(target, { method, headers, body, cache: "no-store" });
    const responseHeaders = new Headers();
    for (const name of ["content-type", "content-disposition", "www-authenticate"]) {
      const value = upstream.headers.get(name);
      if (value) responseHeaders.set(name, value);
    }
    responseHeaders.set("Cache-Control", "no-store");
    return new Response(upstream.body, { status: upstream.status, headers: responseHeaders });
  } catch {
    return NextResponse.json({ detail: "The LedgerSense backend is unavailable." }, { status: 502 });
  }
}

export const GET = proxy;
export const POST = proxy;
export const PUT = proxy;
export const DELETE = proxy;
