import { NextRequest } from "next/server";

const backendBase =
  process.env.API_BASE_URL ?? "http://127.0.0.1:8001";

export async function POST(request: NextRequest) {
  const body = await request.text();
  const headers = new Headers();
  for (const key of [
    "cookie",
    "authorization",
    "content-type",
    "accept",
    "x-csrf-token",
  ]) {
    const value = request.headers.get(key);
    if (value) headers.set(key, value);
  }

  const upstream = await fetch(`${backendBase}/api/chat`, {
    method: "POST",
    headers,
    body,
    cache: "no-store",
    signal: request.signal,
  });

  return new Response(upstream.body, {
    status: upstream.status,
    headers: {
      "Content-Type":
        upstream.headers.get("content-type") ??
        "text/event-stream; charset=utf-8",
      "Cache-Control": "no-cache, no-transform",
      "X-Accel-Buffering": "no",
    },
  });
}
