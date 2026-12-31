/**
 * VeriTrace DF — Cloudflare Worker Ephemeral API Gateway
 *
 * Sits in front of a GPU/Python VeriTrace DF backend (`env.GPU_BACKEND_URL`)
 * AND provides zero-retention, SSRF-safe media CORS pass-through routes
 * (`/api/fetch-media`, `/api/extract-meta`) so Direct Links and social/news
 * previews work from the browser even before a Cloud GPU backend is attached.
 *
 * Zero-retention design:
 *   - No KV, D1, R2, or Cache API storage of raw media.
 *   - Multipart uploads and JSON responses are streamed straight through.
 *   - Restricts CORS to WordPress (*.wpcomstaging.com, *.wordpress.com)
 *     and Cloudflare Pages (https://veritrace-df.pages.dev).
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
  ["/api/fetch-media", new Set(["GET", "HEAD"])],
  ["/api/extract-meta", new Set(["GET"])],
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

const MAX_MEDIA_BYTES = 25 * 1024 * 1024; // 25 MB hard cap for streaming proxy
const MAX_HTML_BYTES = 512 * 1024;       // 512 KB cap for og: meta extraction
const MAX_REDIRECTS = 3;
const MEDIA_EXT_RE = /\.(png|jpe?g|jfif|webp|gif|bmp|avif|tiff?|mp4|mov|webm|m4v|avi|mkv|ogv|wav|mp3|m4a|ogg|opus|flac|aac|wma)(?:$|\?)/i;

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

function isBlockedHostname(host) {
  const h = host.toLowerCase().replace(/^\[|\]$/g, "");
  if (!h || h === "localhost" || h.endsWith(".localhost") || h.endsWith(".local") || h.endsWith(".internal")) {
    return true;
  }
  // Block IPv4 private/loopback/link-local/metadata literals
  const ipv4 = h.match(/^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$/);
  if (ipv4) {
    const [a, b] = [Number(ipv4[1]), Number(ipv4[2])];
    if (a === 0 || a === 10 || a === 127) return true;
    if (a === 169 && b === 254) return true;
    if (a === 172 && b >= 16 && b <= 31) return true;
    if (a === 192 && b === 168) return true;
    if (a === 100 && b >= 64 && b <= 127) return true;
    if (a >= 224) return true;
  }
  // Block IPv6 loopback, ULA, link-local
  if (h.includes(":")) {
    if (h === "::1" || h === "::" || h.startsWith("fc") || h.startsWith("fd") || h.startsWith("fe80")) {
      return true;
    }
  }
  return false;
}

function validateExternalUrl(raw) {
  if (!raw || typeof raw !== "string") return { error: "Missing 'url' query parameter." };
  let parsed;
  try {
    parsed = new URL(raw.trim());
  } catch {
    return { error: "Invalid URL format." };
  }
  if (parsed.protocol !== "https:" && parsed.protocol !== "http:") {
    return { error: "Only HTTP(S) URLs are allowed." };
  }
  if (parsed.username || parsed.password) {
    return { error: "URLs with embedded credentials are blocked." };
  }
  if (parsed.port && parsed.port !== "80" && parsed.port !== "443") {
    return { error: "Only standard ports 80/443 are allowed." };
  }
  if (isBlockedHostname(parsed.hostname)) {
    return { error: "Private, loopback, or local hostnames are blocked." };
  }
  return { url: parsed.toString() };
}

async function safeFetchExternal(initialUrl, acceptHeader, method = "GET") {
  let currentUrl = initialUrl;
  for (let hop = 0; hop <= MAX_REDIRECTS; hop++) {
    const check = validateExternalUrl(currentUrl);
    if (check.error) return { error: check.error, status: 400 };
    const resp = await fetch(check.url, {
      method,
      redirect: "manual",
      headers: {
        "User-Agent": "Mozilla/5.0 (compatible; VeriTraceDF/3.2; +https://veritrace-df.pages.dev)",
        "Accept": acceptHeader,
      },
    });
    if (resp.status >= 300 && resp.status < 400) {
      const loc = resp.headers.get("Location");
      if (!loc) return { error: "Redirect missing Location header.", status: 502 };
      currentUrl = new URL(loc, check.url).toString();
      continue;
    }
    return { resp, finalUrl: check.url };
  }
  return { error: "Too many redirects.", status: 502 };
}

function decodeHtmlEntities(s) {
  return String(s || "")
    .replace(/&amp;/g, "&")
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .trim();
}

function extractMetaTag(html, keys) {
  for (const key of keys) {
    const re1 = new RegExp(`<meta[^>]+(?:property|name)=["']${key}["'][^>]+content=["']([^"']+)["']`, "i");
    const m1 = html.match(re1);
    if (m1 && m1[1]) return decodeHtmlEntities(m1[1]);
    const re2 = new RegExp(`<meta[^>]+content=["']([^"']+)["'][^>]+(?:property|name)=["']${key}["']`, "i");
    const m2 = html.match(re2);
    if (m2 && m2[1]) return decodeHtmlEntities(m2[1]);
  }
  return null;
}

async function handleFetchMedia(request, env, url) {
  const origin = request.headers.get("Origin") || "";
  if (origin && !isAllowedOrigin(origin, env)) {
    return jsonResponse({ error: "origin_not_allowed", message: "Origin not in allowlist." }, 403, request, env, ["GET", "HEAD"]);
  }
  const target = url.searchParams.get("url") || "";
  const valid = validateExternalUrl(target);
  if (valid.error) {
    return jsonResponse({ error: "invalid_url", message: valid.error }, 400, request, env, ["GET", "HEAD"]);
  }
  let resObj;
  try {
    resObj = await safeFetchExternal(valid.url, "image/*,video/*,audio/*,*/*;q=0.5", request.method === "HEAD" ? "HEAD" : "GET");
  } catch (err) {
    return jsonResponse({ error: "fetch_failed", message: err instanceof Error ? err.message : String(err) }, 502, request, env, ["GET", "HEAD"]);
  }
  if (resObj.error) {
    return jsonResponse({ error: "invalid_redirect", message: resObj.error }, resObj.status || 400, request, env, ["GET", "HEAD"]);
  }
  const { resp, finalUrl } = resObj;
  if (!resp.ok) {
    return jsonResponse(
      { error: "upstream_error", status: resp.status, message: `Remote host returned HTTP ${resp.status}.` },
      resp.status === 404 ? 404 : 502,
      request,
      env,
      ["GET", "HEAD"]
    );
  }
  const ct = (resp.headers.get("Content-Type") || "").toLowerCase();
  const isMediaType = ct.startsWith("image/") || ct.startsWith("video/") || ct.startsWith("audio/");
  const isOctetMedia = ct.startsWith("application/octet-stream") && MEDIA_EXT_RE.test(finalUrl);
  if (!isMediaType && !isOctetMedia) {
    return jsonResponse(
      {
        error: "not_media",
        content_type: ct || "unknown",
        message: "Target URL did not return image, video, or audio content. Use /api/extract-meta for webpage/social links.",
      },
      415,
      request,
      env,
      ["GET", "HEAD"]
    );
  }
  const cl = Number(resp.headers.get("Content-Length") || 0);
  if (cl > MAX_MEDIA_BYTES) {
    return jsonResponse(
      { error: "too_large", message: `Media exceeds ${MAX_MEDIA_BYTES / (1024 * 1024)} MB streaming limit.` },
      413,
      request,
      env,
      ["GET", "HEAD"]
    );
  }
  const headers = buildCorsHeaders(request, env, ["GET", "HEAD"]);
  headers.set("Content-Type", resp.headers.get("Content-Type") || "application/octet-stream");
  if (cl > 0) headers.set("Content-Length", String(cl));
  headers.set("Cache-Control", "no-store");
  headers.set("X-VeriTrace-Edge", "cloudflare-worker-ephemeral");
  headers.set("X-Content-Type-Options", "nosniff");
  headers.set("Access-Control-Expose-Headers", "Content-Type, Content-Length, X-VeriTrace-Edge");
  return new Response(request.method === "HEAD" ? null : resp.body, { status: 200, headers });
}

async function handleExtractMeta(request, env, url) {
  const origin = request.headers.get("Origin") || "";
  if (origin && !isAllowedOrigin(origin, env)) {
    return jsonResponse({ error: "origin_not_allowed", message: "Origin not in allowlist." }, 403, request, env, ["GET"]);
  }
  const target = url.searchParams.get("url") || "";
  const valid = validateExternalUrl(target);
  if (valid.error) {
    return jsonResponse({ error: "invalid_url", message: valid.error }, 400, request, env, ["GET"]);
  }
  let resObj;
  try {
    resObj = await safeFetchExternal(valid.url, "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5", "GET");
  } catch (err) {
    return jsonResponse({ error: "fetch_failed", message: err instanceof Error ? err.message : String(err) }, 502, request, env, ["GET"]);
  }
  if (resObj.error) {
    return jsonResponse({ error: "invalid_redirect", message: resObj.error }, resObj.status || 400, request, env, ["GET"]);
  }
  const { resp, finalUrl } = resObj;
  if (!resp.ok) {
    return jsonResponse({ error: "upstream_error", status: resp.status, message: `Remote page returned HTTP ${resp.status}.` }, 502, request, env, ["GET"]);
  }
  const ct = (resp.headers.get("Content-Type") || "").toLowerCase();
  if (ct.startsWith("image/") || ct.startsWith("video/") || ct.startsWith("audio/")) {
    return jsonResponse({ final_url: finalUrl, direct_media: true, content_type: ct, media_url: finalUrl, media_type: ct.split("/")[0] }, 200, request, env, ["GET"]);
  }
  const buf = await resp.arrayBuffer();
  const html = new TextDecoder("utf-8", { fatal: false }).decode(buf.slice(0, MAX_HTML_BYTES));
  const titleMatch = html.match(/<title[^>]*>([^<]+)<\/title>/i);
  const title = extractMetaTag(html, ["og:title", "twitter:title"]) || (titleMatch ? decodeHtmlEntities(titleMatch[1]) : null);
  const rawImg = extractMetaTag(html, ["og:image:secure_url", "og:image", "twitter:image:src", "twitter:image"]);
  const rawVid = extractMetaTag(html, ["og:video:secure_url", "og:video:url", "og:video", "twitter:player:stream"]);
  const resolve = (u) => { try { return u ? new URL(u, finalUrl).toString() : null; } catch { return null; } };
  const imageUrl = resolve(rawImg);
  const videoUrl = resolve(rawVid);
  return jsonResponse(
    {
      final_url: finalUrl,
      direct_media: false,
      title,
      image_url: imageUrl,
      video_url: videoUrl,
      media_url: imageUrl || videoUrl || null,
      media_type: imageUrl ? "image" : (videoUrl ? "video" : null),
      zero_retention: true,
    },
    200,
    request,
    env,
    ["GET"]
  );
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

    if (request.method === "OPTIONS") {
      const origin = request.headers.get("Origin") || "";
      if (origin && !isAllowedOrigin(origin, env)) {
        return jsonResponse(
          { error: "origin_not_allowed", message: "CORS origin is not in the VeriTrace DF allowlist." },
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

    if (pathname === "/api/fetch-media") return handleFetchMedia(request, env, url);
    if (pathname === "/api/extract-meta") return handleExtractMeta(request, env, url);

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
    let upstreamResp;
    try {
      upstreamResp = await fetch(upstreamUrl, {
        method: request.method,
        headers: upstreamHeaders,
        body: hasBody ? request.body : undefined,
        redirect: "manual",
      });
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
