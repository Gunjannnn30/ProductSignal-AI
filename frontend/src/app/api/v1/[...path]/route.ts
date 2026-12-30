import { NextRequest, NextResponse } from "next/server";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

const MAX_BODY_BYTES = 6 * 1024 * 1024; // 6 MB (covers 5 MB CSV limit + multipart overhead)
const UPSTREAM_TIMEOUT_MS = 45_000;

function resolveBackendBase(): string | null {
  let raw =
    process.env.API_PROXY_TARGET?.trim() ||
    process.env.INTERNAL_API_URL?.trim() ||
    (process.env.NODE_ENV === "development" ? "http://127.0.0.1:8000" : "");
  if (!raw) return null;
  // Render `fromService.property: hostport` returns `service-name:10000` without a scheme.
  if (!raw.startsWith("http://") && !raw.startsWith("https://")) {
    raw = `http://${raw}`;
  }
  try {
    const parsed = new URL(raw);
    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") return null;
    return parsed.origin;
  } catch {
    return null;
  }
}

function isSafePathSegments(segments: string[]): boolean {
  if (!segments.length) return false;
  return segments.every(
    (seg) =>
      seg.length > 0 &&
      seg !== "." &&
      seg !== ".." &&
      !seg.includes("\\") &&
      !seg.includes("://") &&
      !seg.includes("\0")
  );
}

async function proxy(
  req: NextRequest,
  context: { params: Promise<{ path: string[] }> }
): Promise<NextResponse> {
  const backendBase = resolveBackendBase();
  if (!backendBase) {
    return NextResponse.json(
      { detail: "API_PROXY_TARGET is not configured on the frontend server." },
      { status: 503 }
    );
  }

  const { path } = await context.params;
  if (!isSafePathSegments(path)) {
    return NextResponse.json({ detail: "Invalid API path." }, { status: 400 });
  }

  const search = req.nextUrl.search || "";
  const encodedPath = path.map(encodeURIComponent).join("/");
  const targetUrl = new URL(`${backendBase}/api/v1/${encodedPath}${search}`);
  // Guard against host override / open-proxy redirection
  if (targetUrl.origin !== backendBase) {
    return NextResponse.json({ detail: "Blocked upstream origin." }, { status: 400 });
  }

  const contentLength = Number(req.headers.get("content-length") || "0");
  if (contentLength > MAX_BODY_BYTES) {
    return NextResponse.json(
      { detail: "Request payload exceeds maximum allowed size (6 MB)." },
      { status: 413 }
    );
  }

  const headers = new Headers();
  for (const [k, v] of req.headers.entries()) {
    const lower = k.toLowerCase();
    if (lower === "host" || lower === "connection" || lower === "content-length") continue;
    headers.set(k, v);
  }

  const method = req.method.toUpperCase();
  let body: ArrayBuffer | undefined;
  if (method !== "GET" && method !== "HEAD") {
    body = await req.arrayBuffer();
    if (body.byteLength > MAX_BODY_BYTES) {
      return NextResponse.json(
        { detail: "Request payload exceeds maximum allowed size (6 MB)." },
        { status: 413 }
      );
    }
  }

  let upstream: Response;
  try {
    upstream = await fetch(targetUrl.toString(), {
      method,
      headers,
      body,
      redirect: "manual",
      signal: AbortSignal.timeout(UPSTREAM_TIMEOUT_MS),
    });
  } catch (err) {
    const isTimeout = err instanceof Error && err.name === "TimeoutError";
    return NextResponse.json(
      {
        detail: isTimeout
          ? "Backend API request timed out."
          : "Backend API is temporarily unavailable.",
      },
      { status: isTimeout ? 504 : 502 }
    );
  }

  const respHeaders = new Headers();
  upstream.headers.forEach((v, k) => {
    const lower = k.toLowerCase();
    if (
      lower === "content-encoding" ||
      lower === "transfer-encoding" ||
      lower === "content-length" ||
      lower === "set-cookie"
    ) {
      return;
    }
    respHeaders.append(k, v);
  });

  // Preserve EVERY Set-Cookie header (e.g. ps_session + ps_csrf) cleanly
  const setCookies =
    typeof upstream.headers.getSetCookie === "function"
      ? upstream.headers.getSetCookie()
      : [];
  for (const cookie of setCookies) {
    respHeaders.append("set-cookie", cookie);
  }

  const data = await upstream.arrayBuffer();
  return new NextResponse(data, {
    status: upstream.status,
    statusText: upstream.statusText,
    headers: respHeaders,
  });
}

export {
  proxy as GET,
  proxy as POST,
  proxy as PUT,
  proxy as PATCH,
  proxy as DELETE,
  proxy as OPTIONS,
};
