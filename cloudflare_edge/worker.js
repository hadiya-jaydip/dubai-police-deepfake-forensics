/**
 * VeriTrace DF — Cloudflare Worker Ephemeral API Gateway
 *
 * Sits in front of a GPU/Python VeriTrace DF backend (`env.GPU_BACKEND_URL`).
 * Zero-retention design:
 *   - No KV, D1, R2, or Cache API storage of raw media.
 *   - Multipart uploads and JSON responses are streamed straight through.
 *   - Restricts CORS to WordPress (*.wpcomstaging.com, *.wordpress.com)
 *     and Cloudflare Pages (https://veritrace-df.pages.dev).
 *
 * Environment bindings (configured via `cf` CLI / dashboard secrets):
 *   - GPU_BACKEND_URL (required): Base URL of the Python/GPU backend
 *       e.g. "https://your-space.hf.space" or "https://<pod-id>-7860.proxy.runpod.net"
 *   - BACKEND_API_KEY (optional secret): Shared token forwarded as
 *       `X-VeriTrace-Key` to the GPU backend when set.
 *   - ALLOWED_ORIGINS (optional): Comma-separated extra exact origins.
 */

const EXACT_ALLOWED_ORIGINS = new Set([
  "https://veritrace-df.pages.dev",
]);

const SUFFIX_ALLOWED_HOSTS = [
  ".wpcomstaging.com",
  ".wordpress.com",
];

// Route allowlist -> allowed HTTP methods
const ROUTE_METHODS = new Map([
  ["/health", new Set(["GET", "HEAD"])],
  ["/api/blueprint/status", new Set(["GET", "HEAD"])],
  ["/analyze", new Set(["POST"])],
  ["/analyze/url", new Set(["POST"])],
  ["/api/demux-batch", new Set(["POST"])],
  ["/api/temp-scans", new Set(["GET", "DELETE"])],
  ["/api/cleanup", new Set(["POST"])],
]);

const ALLOWED_REQUEST_HEADERS = [
  "Content-Type",
  "Accept",
  "Authorization",
  "X-VeriTrace-Key",
  "X-Requested-With",
];

const UPSTREAM_FORWARD_HEADERS = [
  "content-type",
  "accept",
  "accept-language",
  "authorization",
  "x-veritrace-key",
  "x-requested-with",
];

function parseExtraOrigins(env) {
  const raw = typeof env?.ALLOWED_ORIGINS === "string" ? env.ALLOWED_ORIGINS : "";
  if (!raw.trim()) return [];
  return raw
    .split(",")
    .map((s) => s.trim().replace(/\/+$/, ""))
    .filter(Boolean);
}

function isAllowedOrigin(origin, env) {
  if (!origin) return false;
  let parsed;
  try {
    parsed = new URL(origin);
  } catch {
    return false;
  }
  if (parsed.protocol !== "https:") return false;

  const normalized = parsed.origin;
  if (EXACT_ALLOWED_ORIGINS.has(normalized)) return true;
  if (parseExtraOrigins(env).includes(normalized)) return true;

  const host = parsed.hostname.toLowerCase();
  return SUFFIX_ALLOWED_HOSTS.some((suffix) => host.endsWith(suffix) && host.length > suffix.length);
}

function buildCorsHeaders(request, env, allowedMethods) {
  const origin = request.headers.get("Origin") || "";
  const headers = new Headers();
  headers.set("Vary", "Origin");

  if (isAllowedOrigin(origin, env)) {
    headers.set("Access-Control-Allow-Origin", origin);
    headers.set("Access-Control-Allow-Methods", [...allowedMethods, "OPTIONS"].join(", "));
    headers.set("Access-Control-Allow-Headers", ALLOWED_REQUEST_HEADERS.join(", "));
    headers.set("Access-Control-Max-Age", "86400");
  }
  return headers;
}

function jsonResponse(payload, status, request, env, allowedMethods = ["GET", "POST", "DELETE"]) {
  const headers = buildCorsHeaders(request, env, allowedMethods);
  headers.set("Content-Type", "application/json; charset=utf-8");
  headers.set("Cache-Control", "no-store");
  headers.set("X-VeriTrace-Edge", "cloudflare-worker-ephemeral");
  headers.set("X-Content-Type-Options", "nosniff");
  return new Response(JSON.stringify(payload, null, 2), { status, headers });
}

function normalizeBackendBaseUrl(env) {
  const raw = typeof env?.GPU_BACKEND_URL === "string" ? env.GPU_BACKEND_URL.trim() : "";
  if (!raw) return null;
  try {
    const parsed = new URL(raw);
    if (parsed.protocol !== "https:" && parsed.protocol !== "http:") return null;
    return parsed.origin + parsed.pathname.replace(/\/+$/, "");
  } catch {
    return null;
  }
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const pathname = url.pathname.replace(/\/+$/, "") || "/";
    const allowedMethods = ROUTE_METHODS.get(pathname);

    if (!allowedMethods) {
      return jsonResponse(
        {
          error: "route_not_found",
          message: `Path '${pathname}' is not exposed by the VeriTrace DF edge gateway.`,
          allowed_routes: [...ROUTE_METHODS.keys()],
        },
        404,
        request,
        env
      );
    }

    // Handle CORS preflight without touching the GPU backend
    if (request.method === "OPTIONS") {
      const origin = request.headers.get("Origin") || "";
      if (origin && !isAllowedOrigin(origin, env)) {
        return jsonResponse(
          {
            error: "origin_not_allowed",
            message: "CORS origin is not in the VeriTrace DF allowlist.",
          },
          403,
          request,
          env,
          [...allowedMethods]
        );
      }
      const headers = buildCorsHeaders(request, env, [...allowedMethods]);
      headers.set("Cache-Control", "no-store");
      return new Response(null, { status: 204, headers });
    }

    if (!allowedMethods.has(request.method)) {
      const resp = jsonResponse(
        {
          error: "method_not_allowed",
          message: `Method '${request.method}' is not allowed on '${pathname}'.`,
          allowed_methods: [...allowedMethods, "OPTIONS"],
        },
        405,
        request,
        env,
        [...allowedMethods]
      );
      resp.headers.set("Allow", [...allowedMethods, "OPTIONS"].join(", "));
      return resp;
    }

    const backendBase = normalizeBackendBaseUrl(env);
    if (!backendBase) {
      return jsonResponse(
        {
          error: "backend_not_configured",
          message:
            "GPU_BACKEND_URL is not configured on this Cloudflare Worker yet. " +
            "Set it to your RunPod, Vast.ai, or Hugging Face Spaces VeriTrace DF URL.",
          endpoint: pathname,
          zero_retention: true,
        },
        503,
        request,
        env,
        [...allowedMethods]
      );
    }

    // Ephemeral pass-through proxy: never buffers or stores media in Worker/KV/D1
    const upstreamUrl = `${backendBase}${pathname}${url.search}`;
    const upstreamHeaders = new Headers();
    for (const name of UPSTREAM_FORWARD_HEADERS) {
      const value = request.headers.get(name);
      if (value) upstreamHeaders.set(name, value);
    }
    const origin = request.headers.get("Origin");
    if (origin) upstreamHeaders.set("X-Forwarded-Origin", origin);

    const clientIp = request.headers.get("CF-Connecting-IP");
    if (clientIp) upstreamHeaders.set("X-Forwarded-For", clientIp);

    if (typeof env?.BACKEND_API_KEY === "string" && env.BACKEND_API_KEY.trim()) {
      upstreamHeaders.set("X-VeriTrace-Key", env.BACKEND_API_KEY.trim());
    }

    const hasBody = request.method !== "GET" && request.method !== "HEAD";
    const upstreamInit = {
      method: request.method,
      headers: upstreamHeaders,
      body: hasBody ? request.body : undefined,
      redirect: "manual",
    };

    let upstreamResp;
    try {
      upstreamResp = await fetch(upstreamUrl, upstreamInit);
    } catch (err) {
      return jsonResponse(
        {
          error: "backend_unreachable",
          message: "Failed to reach the VeriTrace DF GPU backend.",
          detail: err instanceof Error ? err.message : String(err),
          endpoint: pathname,
        },
        502,
        request,
        env,
        [...allowedMethods]
      );
    }

    // Stream response straight back with CORS and strict no-store headers
    const responseHeaders = buildCorsHeaders(request, env, [...allowedMethods]);
    const contentType = upstreamResp.headers.get("Content-Type");
    if (contentType) responseHeaders.set("Content-Type", contentType);
    const contentDisposition = upstreamResp.headers.get("Content-Disposition");
    if (contentDisposition) responseHeaders.set("Content-Disposition", contentDisposition);
    responseHeaders.set("Cache-Control", "no-store");
    responseHeaders.set("X-VeriTrace-Edge", "cloudflare-worker-ephemeral");
    responseHeaders.set("X-Content-Type-Options", "nosniff");

    return new Response(request.method === "HEAD" ? null : upstreamResp.body, {
      status: upstreamResp.status,
      statusText: upstreamResp.statusText,
      headers: responseHeaders,
    });
  },
};
