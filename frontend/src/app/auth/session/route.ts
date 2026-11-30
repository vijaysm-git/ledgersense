import { timingSafeEqual } from "node:crypto";
import { NextResponse } from "next/server";

export const runtime = "nodejs";

function matchesConfiguredToken(candidate: string, configured: string): boolean {
  const candidateBytes = Buffer.from(candidate);
  const configuredBytes = Buffer.from(configured);
  return candidateBytes.length === configuredBytes.length
    && timingSafeEqual(candidateBytes, configuredBytes);
}

export async function POST(request: Request) {
  const configured = process.env.LEDGERSENSE_API_TOKEN ?? "";
  if (configured.length < 32) {
    return NextResponse.json({ detail: "Authentication is not configured." }, { status: 503 });
  }

  let token = "";
  try {
    const body: unknown = await request.json();
    if (typeof body === "object" && body !== null && "token" in body && typeof body.token === "string") {
      token = body.token;
    }
  } catch {
    return NextResponse.json({ detail: "Invalid sign-in request." }, { status: 400 });
  }

  if (!matchesConfiguredToken(token, configured)) {
    return NextResponse.json({ detail: "Invalid shared secret." }, { status: 401 });
  }

  const response = NextResponse.json({ authenticated: true });
  response.cookies.set("ledger_session", token, {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "strict",
    path: "/",
    maxAge: 8 * 60 * 60,
  });
  response.headers.set("Cache-Control", "no-store");
  return response;
}

export async function DELETE() {
  const response = NextResponse.json({ authenticated: false });
  response.cookies.set("ledger_session", "", {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "strict",
    path: "/",
    maxAge: 0,
  });
  response.headers.set("Cache-Control", "no-store");
  return response;
}
