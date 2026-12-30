/**
 * Venguard Jh Security — Firebase Auth & Numeric-Only Telemetry Client
 * Created by Jaydip Hadiya
 *
 * Features:
 * - Reads Firebase config from window.VENGUARD_FIREBASE_CONFIG or localStorage
 *   ('venguard_firebase_config').
 * - Dynamically loads Firebase v10 modular SDK from gstatic.com only when
 *   valid configuration is provided.
 * - Supports Google Sign-In (GoogleAuthProvider + signInWithPopup + signOut +
 *   onAuthStateChanged). Never fakes a real Google sign-in without credentials.
 * - Records STRICTLY numeric/enum scan metrics ONLY (no images, media bytes,
 *   filenames, URLs, or free-text content) to Firestore `metrics` + updates
 *   `users/{uid}` numeric counters using increment(1) and rolling averages.
 * - Falls back gracefully to Local Demo Mode (localStorage strictly numeric
 *   counters, labeled "Local Metrics" vs "Cloud Synced").
 * - Provides clean institutional UI helpers: Configure Firebase modal,
 *   auth/status header widget, and splash/loading screen controller.
 */
(function (global) {
  "use strict";

  const FIREBASE_VERSION = "10.14.1";
  const CDN_BASE = `https://www.gstatic.com/firebasejs/${FIREBASE_VERSION}`;
  const CONFIG_STORAGE_KEY = "venguard_firebase_config";
  const METRICS_STORAGE_KEY = "venguard_local_metrics";
  const REQUIRED_KEYS = ["apiKey", "authDomain", "projectId", "appId"];
  const ALL_KEYS = [
    "apiKey",
    "authDomain",
    "projectId",
    "storageBucket",
    "messagingSenderId",
    "appId"
  ];

  const ALLOWED_CHANNELS = new Set([
    "upload",
    "image",
    "video",
    "audio",
    "monitor",
    "url",
    "api",
    "embed",
    "batch",
    "other"
  ]);

  const ALLOWED_VERDICTS = new Set([
    "authentic",
    "low_risk",
    "suspicious",
    "high_risk",
    "manipulated",
    "inconclusive",
    "error",
    "unknown"
  ]);

  const HIGH_RISK_VERDICTS = new Set(["high_risk", "manipulated", "suspicious"]);

  const GOOGLE_ICON_SVG =
    '<svg class="vg-google-icon" viewBox="0 0 24 24" aria-hidden="true">' +
    '<path fill="#4285F4" d="M23.49 12.27c0-.79-.07-1.54-.19-2.27H12v4.51h6.47c-.29 1.48-1.14 2.73-2.4 3.58v3h3.86c2.26-2.09 3.56-5.17 3.56-8.82z"/>' +
    '<path fill="#34A853" d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.86-3c-1.08.72-2.45 1.16-4.07 1.16-3.13 0-5.78-2.11-6.73-4.96H1.29v3.09C3.26 21.3 7.31 24 12 24z"/>' +
    '<path fill="#FBBC05" d="M5.27 14.29c-.25-.72-.38-1.49-.38-2.29s.14-1.57.38-2.29V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.98-3.09z"/>' +
    '<path fill="#EA4335" d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.98 3.09c.95-2.85 3.6-4.96 6.73-4.96z"/>' +
    "</svg>";

  const GEAR_ICON_SVG =
    '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    '<circle cx="12" cy="12" r="3"></circle>' +
    '<path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h.01a1.65 1.65 0 0 0 .99-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51h.01a1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v.01a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"></path>' +
    "</svg>";

  const SHIELD_SVG =
    '<svg class="vg-shield-svg" viewBox="0 0 64 72" fill="none" aria-hidden="true">' +
    '<path d="M32 3L6 13.5V33.5C6 50.8 17.1 63.4 32 69C46.9 63.4 58 50.8 58 33.5V13.5L32 3Z" fill="currentColor" fill-opacity="0.12" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round"/>' +
    '<path d="M32 10L12 18V33C12 46.8 20.6 57.1 32 62C43.4 57.1 52 46.8 52 33V18L32 10Z" fill="none" stroke="currentColor" stroke-opacity="0.35" stroke-width="1.2" stroke-linejoin="round"/>' +
    '<text x="32" y="42" text-anchor="middle" fill="currentColor" font-size="20" font-weight="700" letter-spacing="1.5" font-family="-apple-system, BlinkMacSystemFont, Segoe UI, Inter, Roboto, sans-serif">VH</text>' +
    "</svg>";

  // Internal runtime state
  let sdk = null;
  let firebaseApp = null;
  let firebaseAuth = null;
  let firestoreDb = null;
  let activeConfig = null;
  let configSource = null; // "window" | "localStorage" | null
  let currentUser = null;
  let initialized = false;
  let initPromise = null;
  let authUnsubscribe = null;
  let lastError = null;
  let modalEl = null;
  const listeners = new Set();
  const mountedWidgets = new Set();

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function safeReadStorage(key) {
    try {
      return global.localStorage ? global.localStorage.getItem(key) : null;
    } catch (_err) {
      return null;
    }
  }

  function safeWriteStorage(key, value) {
    try {
      if (global.localStorage) {
        global.localStorage.setItem(key, value);
      }
      return true;
    } catch (_err) {
      return false;
    }
  }

  function safeRemoveStorage(key) {
    try {
      if (global.localStorage) {
        global.localStorage.removeItem(key);
      }
    } catch (_err) {
      // ignore storage access errors
    }
  }

  function normalizeConfig(raw) {
    if (!raw || typeof raw !== "object") return null;
    const out = {};
    for (const key of ALL_KEYS) {
      const val = typeof raw[key] === "string" ? raw[key].trim() : "";
      out[key] = val;
    }
    return out;
  }

  function isValidConfig(cfg) {
    if (!cfg || typeof cfg !== "object") return false;
    for (const key of REQUIRED_KEYS) {
      const val = typeof cfg[key] === "string" ? cfg[key].trim() : "";
      if (!val) return false;
      if (/^(your_|replace_|example|placeholder|xxx|<)/i.test(val)) return false;
    }
    return true;
  }

  function resolveConfig() {
    if (isValidConfig(global.VENGUARD_FIREBASE_CONFIG)) {
      return {
        config: normalizeConfig(global.VENGUARD_FIREBASE_CONFIG),
        source: "window"
      };
    }

    const stored = safeReadStorage(CONFIG_STORAGE_KEY);
    if (stored) {
      try {
        const parsed = JSON.parse(stored);
        if (isValidConfig(parsed)) {
          return {
            config: normalizeConfig(parsed),
            source: "localStorage"
          };
        }
      } catch (_err) {
        // Ignore malformed localStorage payload
      }
    }

    return { config: null, source: null };
  }

  function defaultLocalStats() {
    return {
      totalScans: 0,
      totalAnomalies: 0,
      highRiskCount: 0,
      avgRiskScore: 0,
      avgLatencyMs: 0,
      lastScanTimestamp: 0,
      channelCounts: {},
      verdictCounts: {}
    };
  }

  function sanitizeCountMap(obj, allowSet) {
    const clean = {};
    if (!obj || typeof obj !== "object") return clean;
    for (const key of Object.keys(obj)) {
      const k = key.toLowerCase();
      if (!allowSet.has(k)) continue;
      const n = Number(obj[key]);
      if (Number.isFinite(n) && n >= 0) {
        clean[k] = Math.floor(n);
      }
    }
    return clean;
  }

  function readLocalStats() {
    const raw = safeReadStorage(METRICS_STORAGE_KEY);
    if (!raw) return defaultLocalStats();
    try {
      const p = JSON.parse(raw);
      return {
        totalScans: Math.max(0, Math.floor(Number(p.totalScans) || 0)),
        totalAnomalies: Math.max(0, Math.floor(Number(p.totalAnomalies) || 0)),
        highRiskCount: Math.max(0, Math.floor(Number(p.highRiskCount) || 0)),
        avgRiskScore: Number.isFinite(Number(p.avgRiskScore))
          ? clamp(Number(p.avgRiskScore), 0, 100, 2)
          : 0,
        avgLatencyMs: Number.isFinite(Number(p.avgLatencyMs))
          ? Math.max(0, Math.round(Number(p.avgLatencyMs)))
          : 0,
        lastScanTimestamp: Math.max(0, Math.floor(Number(p.lastScanTimestamp) || 0)),
        channelCounts: sanitizeCountMap(p.channelCounts, ALLOWED_CHANNELS),
        verdictCounts: sanitizeCountMap(p.verdictCounts, ALLOWED_VERDICTS)
      };
    } catch (_err) {
      return defaultLocalStats();
    }
  }

  function writeLocalStats(stats) {
    safeWriteStorage(METRICS_STORAGE_KEY, JSON.stringify(stats));
    return stats;
  }

  function clamp(num, min, max, decimals) {
    const bounded = Math.min(max, Math.max(min, num));
    if (typeof decimals === "number") {
      const f = Math.pow(10, decimals);
      return Math.round(bounded * f) / f;
    }
    return bounded;
  }

  /**
   * Strictly extracts ONLY numeric and allowlisted enum telemetry.
   * No images, media bytes, filenames, URLs, or free-text fields ever pass through.
   */
  function sanitizeMetricPayload(input) {
    const src = input && typeof input === "object" ? input : {};
    const rawRisk = Number(src.riskScore);
    const rawLatency = Number(src.latencyMs);
    const rawAnomalies = Number(src.anomalyCount);

    const rawChannel = typeof src.channel === "string" ? src.channel.trim().toLowerCase() : "other";
    const rawVerdict = typeof src.verdict === "string" ? src.verdict.trim().toLowerCase() : "unknown";

    const riskScore = Number.isFinite(rawRisk) ? clamp(rawRisk, 0, 100, 2) : 0;
    const latencyMs = Number.isFinite(rawLatency) ? Math.max(0, Math.round(rawLatency)) : 0;
    const anomalyCount = Number.isFinite(rawAnomalies) ? Math.max(0, Math.floor(rawAnomalies)) : 0;
    const channel = ALLOWED_CHANNELS.has(rawChannel) ? rawChannel : "other";
    const verdict = ALLOWED_VERDICTS.has(rawVerdict) ? rawVerdict : "unknown";

    return {
      riskScore,
      latencyMs,
      anomalyCount,
      channel,
      verdict,
      schemaVersion: 1
    };
  }

  function computeNextStats(prev, metric) {
    const prevCount = prev.totalScans;
    const nextCount = prevCount + 1;
    const avgRiskScore = clamp(
      (prev.avgRiskScore * prevCount + metric.riskScore) / nextCount,
      0,
      100,
      2
    );
    const avgLatencyMs = Math.round(
      (prev.avgLatencyMs * prevCount + metric.latencyMs) / nextCount
    );
    const isHighRisk = HIGH_RISK_VERDICTS.has(metric.verdict) || metric.riskScore >= 70;
    const channelCounts = Object.assign({}, prev.channelCounts);
    channelCounts[metric.channel] = (channelCounts[metric.channel] || 0) + 1;
    const verdictCounts = Object.assign({}, prev.verdictCounts);
    verdictCounts[metric.verdict] = (verdictCounts[metric.verdict] || 0) + 1;

    return {
      totalScans: nextCount,
      totalAnomalies: prev.totalAnomalies + metric.anomalyCount,
      highRiskCount: prev.highRiskCount + (isHighRisk ? 1 : 0),
      avgRiskScore,
      avgLatencyMs,
      lastScanTimestamp: Date.now(),
      channelCounts,
      verdictCounts
    };
  }

  function recordLocalMetric(metric) {
    const prev = readLocalStats();
    const next = computeNextStats(prev, metric);
    return writeLocalStats(next);
  }

  async function loadFirebaseSdk() {
    if (sdk) return sdk;
    const [appMod, authMod, fsMod] = await Promise.all([
      import(`${CDN_BASE}/firebase-app.js`),
      import(`${CDN_BASE}/firebase-auth.js`),
      import(`${CDN_BASE}/firebase-firestore.js`)
    ]);
    sdk = { app: appMod, auth: authMod, firestore: fsMod };
    return sdk;
  }

  function isCloudActive() {
    return Boolean(activeConfig && firebaseAuth && firestoreDb);
  }

  function isCloudSynced() {
    return Boolean(isCloudActive() && currentUser);
  }

  function getState() {
    const configured = Boolean(activeConfig);
    const mode = isCloudSynced() ? "cloud" : "local";
    const syncLabel = isCloudSynced() ? "Cloud Synced" : "Local Metrics";
    const stats = readLocalStats();
    return {
      configured,
      configSource,
      ready: initialized,
      mode,
      syncLabel,
      user: currentUser
        ? {
            uid: currentUser.uid,
            displayName: currentUser.displayName || "Analyst",
            email: currentUser.email || "",
            photoURL: currentUser.photoURL || ""
          }
        : null,
      stats,
      error: lastError
    };
  }

  function emitStateChange() {
    const state = getState();
    for (const cb of listeners) {
      try {
        cb(state);
      } catch (_err) {
        // isolate subscriber errors
      }
    }
    try {
      global.dispatchEvent(new CustomEvent("venguard:statechange", { detail: state }));
    } catch (_err) {
      // ignore if CustomEvent unavailable
    }
    refreshMountedWidgets();
  }

  function onStateChange(callback) {
    if (typeof callback !== "function") return function () {};
    listeners.add(callback);
    try {
      callback(getState());
    } catch (_err) {
      // ignore
    }
    return function () {
      listeners.delete(callback);
    };
  }

  async function init(forceReload) {
    if (initPromise && !forceReload) return initPromise;

    initPromise = (async () => {
      if (authUnsubscribe) {
        try {
          authUnsubscribe();
        } catch (_err) {
          // ignore
        }
        authUnsubscribe = null;
      }

      lastError = null;
      const resolved = resolveConfig();
      activeConfig = resolved.config;
      configSource = resolved.source;

      if (!activeConfig) {
        firebaseApp = null;
        firebaseAuth = null;
        firestoreDb = null;
        currentUser = null;
        initialized = true;
        emitStateChange();
        return getState();
      }

      try {
        const mods = await loadFirebaseSdk();
        const existingApps = mods.app.getApps ? mods.app.getApps() : [];
        const appName = "venguard-jh-security";
        const found = existingApps.find((a) => a.name === appName);
        if (found) {
          await mods.app.deleteApp(found);
        }

        firebaseApp = mods.app.initializeApp(activeConfig, appName);
        firebaseAuth = mods.auth.getAuth(firebaseApp);
        firestoreDb = mods.firestore.getFirestore(firebaseApp);

        await new Promise((resolveAuth) => {
          let first = true;
          authUnsubscribe = mods.auth.onAuthStateChanged(
            firebaseAuth,
            (user) => {
              currentUser = user || null;
              emitStateChange();
              if (first) {
                first = false;
                resolveAuth();
              }
            },
            (err) => {
              lastError = err && err.message ? err.message : "Authentication listener error";
              currentUser = null;
              emitStateChange();
              if (first) {
                first = false;
                resolveAuth();
              }
            }
          );
        });
      } catch (err) {
        lastError = err && err.message ? err.message : "Failed to initialize Firebase SDK";
        firebaseApp = null;
        firebaseAuth = null;
        firestoreDb = null;
        currentUser = null;
      }

      initialized = true;
      emitStateChange();
      return getState();
    })();

    return initPromise;
  }

  async function signInWithGoogle() {
    await init();
    if (!isCloudActive()) {
      openConfigModal("Configure your Firebase project credentials to enable Google Sign-In.");
      return { ok: false, reason: "firebase_not_configured" };
    }

    lastError = null;
    try {
      const provider = new sdk.auth.GoogleAuthProvider();
      provider.setCustomParameters({ prompt: "select_account" });
      const result = await sdk.auth.signInWithPopup(firebaseAuth, provider);
      currentUser = result.user || null;
      emitStateChange();
      return { ok: true, user: getState().user };
    } catch (err) {
      lastError = err && err.message ? err.message : "Google sign-in failed";
      emitStateChange();
      return { ok: false, reason: "auth_error", error: lastError };
    }
  }

  async function signOut() {
    if (!firebaseAuth || !sdk) {
      currentUser = null;
      emitStateChange();
      return { ok: true };
    }
    try {
      await sdk.auth.signOut(firebaseAuth);
      currentUser = null;
      lastError = null;
      emitStateChange();
      return { ok: true };
    } catch (err) {
      lastError = err && err.message ? err.message : "Sign-out failed";
      emitStateChange();
      return { ok: false, error: lastError };
    }
  }

  async function writeCloudMetric(metric) {
    const fs = sdk.firestore;
    const uid = currentUser.uid;
    const isHighRisk = HIGH_RISK_VERDICTS.has(metric.verdict) || metric.riskScore >= 70;

    // 1. Append strictly numeric/enum scan record to `metrics`
    const metricDoc = {
      uid,
      riskScore: metric.riskScore,
      latencyMs: metric.latencyMs,
      anomalyCount: metric.anomalyCount,
      channel: metric.channel,
      verdict: metric.verdict,
      schemaVersion: 1,
      createdAt: fs.serverTimestamp()
    };
    const metricRef = await fs.addDoc(fs.collection(firestoreDb, "metrics"), metricDoc);

    // 2. Atomically update `users/{uid}` numeric counters using increment(1) + rolling average
    const userRef = fs.doc(firestoreDb, "users", uid);
    await fs.runTransaction(firestoreDb, async (tx) => {
      const snap = await tx.get(userRef);
      const existing = snap.exists() ? snap.data() : {};
      const prevCount = Math.max(0, Math.floor(Number(existing.totalScans) || 0));
      const prevAvgRisk = Number.isFinite(Number(existing.avgRiskScore))
        ? Number(existing.avgRiskScore)
        : 0;
      const prevAvgLatency = Number.isFinite(Number(existing.avgLatencyMs))
        ? Number(existing.avgLatencyMs)
        : 0;

      const nextCount = prevCount + 1;
      const nextAvgRisk = clamp(
        (prevAvgRisk * prevCount + metric.riskScore) / nextCount,
        0,
        100,
        2
      );
      const nextAvgLatency = Math.round(
        (prevAvgLatency * prevCount + metric.latencyMs) / nextCount
      );

      tx.set(
        userRef,
        {
          totalScans: fs.increment(1),
          totalAnomalies: fs.increment(metric.anomalyCount),
          highRiskCount: fs.increment(isHighRisk ? 1 : 0),
          avgRiskScore: nextAvgRisk,
          avgLatencyMs: nextAvgLatency,
          lastRiskScore: metric.riskScore,
          lastLatencyMs: metric.latencyMs,
          lastScanAt: fs.serverTimestamp(),
          updatedAt: fs.serverTimestamp(),
          channelCounts: {
            [metric.channel]: fs.increment(1)
          },
          verdictCounts: {
            [metric.verdict]: fs.increment(1)
          }
        },
        { merge: true }
      );
    });

    return metricRef.id;
  }

  /**
   * Records strictly numeric/enum scan metadata ONLY.
   * No images, media bytes, filenames, or URLs are accepted or transmitted.
   */
  async function recordScanMetric(payload) {
    const metric = sanitizeMetricPayload(payload);
    const localStats = recordLocalMetric(metric);
    let synced = false;
    let docId = null;
    let syncError = null;

    if (!initialized) {
      await init();
    }

    if (isCloudSynced()) {
      try {
        docId = await writeCloudMetric(metric);
        synced = true;
        lastError = null;
      } catch (err) {
        syncError = err && err.message ? err.message : "Cloud telemetry write failed";
        lastError = syncError;
      }
    }

    const result = {
      synced,
      mode: synced ? "cloud" : "local",
      syncLabel: synced ? "Cloud Synced" : "Local Metrics",
      metric,
      docId,
      stats: localStats,
      error: syncError
    };

    try {
      global.dispatchEvent(new CustomEvent("venguard:metric", { detail: result }));
    } catch (_err) {
      // ignore
    }
    emitStateChange();
    return result;
  }

  function resetLocalStats() {
    const cleared = writeLocalStats(defaultLocalStats());
    emitStateChange();
    return cleared;
  }

  function parseConfigText(text) {
    const trimmed = String(text || "").trim();
    if (!trimmed) return null;
    // Direct JSON parse first
    try {
      return normalizeConfig(JSON.parse(trimmed));
    } catch (_err) {
      // Fallback: extract key/value pairs from pasted Firebase JS snippet
      const extracted = {};
      let matched = 0;
      for (const key of ALL_KEYS) {
        const re = new RegExp(`["']?${key}["']?\\s*:\\s*["']([^"']+)["']`);
        const m = trimmed.match(re);
        if (m && m[1]) {
          extracted[key] = m[1].trim();
          matched += 1;
        }
      }
      return matched >= 4 ? extracted : null;
    }
  }

  async function saveConfig(cfg) {
    const normalized = normalizeConfig(cfg);
    if (!isValidConfig(normalized)) {
      return {
        ok: false,
        error: "Please provide valid apiKey, authDomain, projectId, and appId values."
      };
    }
    safeWriteStorage(CONFIG_STORAGE_KEY, JSON.stringify(normalized));
    lastError = null;
    const state = await init(true);
    return { ok: true, state };
  }

  async function clearConfig() {
    safeRemoveStorage(CONFIG_STORAGE_KEY);
    if (global.VENGUARD_FIREBASE_CONFIG && isValidConfig(global.VENGUARD_FIREBASE_CONFIG)) {
      // Window-level config remains active until removed from firebase.config.js
      lastError = null;
      const state = await init(true);
      return { ok: true, state, windowConfigStillActive: true };
    }
    lastError = null;
    const state = await init(true);
    return { ok: true, state, windowConfigStillActive: false };
  }

  // ---- Configure Firebase Modal ----

  function ensureModal() {
    if (modalEl && document.body.contains(modalEl)) return modalEl;

    const backdrop = document.createElement("div");
    backdrop.id = "venguard-firebase-modal";
    backdrop.className = "vg-modal-backdrop";
    backdrop.hidden = true;
    backdrop.setAttribute("role", "dialog");
    backdrop.setAttribute("aria-modal", "true");
    backdrop.setAttribute("aria-labelledby", "vg-fb-modal-title");

    backdrop.innerHTML =
      '<div class="vg-modal">' +
      '  <div class="vg-modal-head">' +
      '    <div class="vg-modal-title-wrap">' +
      '      <span class="vg-shield-sm" aria-hidden="true">' + SHIELD_SVG + "</span>" +
      "      <div>" +
      '        <h3 id="vg-fb-modal-title" class="vg-modal-title">Configure Firebase</h3>' +
      '        <p class="vg-modal-sub">Venguard Jh Security &middot; Google Sign-In &amp; Cloud Metrics</p>' +
      "      </div>" +
      "    </div>" +
      '    <button type="button" class="vg-icon-btn" data-vg-action="close" aria-label="Close dialog">&times;</button>' +
      "  </div>" +
      '  <div class="vg-modal-body">' +
      '    <div class="vg-alert vg-alert--info" id="vg-fb-notice" hidden></div>' +
      '    <div class="vg-alert vg-alert--error" id="vg-fb-error" hidden></div>' +
      '    <div class="vg-privacy-note">' +
      "      <strong>Numeric-only telemetry guarantee:</strong> Only aggregated numeric scores, latency, " +
      "      anomaly counts, channel, and verdict enums are synced to Firestore. Images, media bytes, " +
      "      filenames, and URLs are never uploaded." +
      "    </div>" +
      '    <div class="vg-field">' +
      '      <label class="vg-label" for="vg-fb-paste">Quick paste Firebase config JSON or JS object</label>' +
      '      <textarea id="vg-fb-paste" class="vg-textarea" rows="3" placeholder=\'{"apiKey":"...","authDomain":"...","projectId":"...","appId":"..."}\'></textarea>' +
      '      <button type="button" class="vg-btn vg-btn--ghost vg-btn--sm" data-vg-action="parse">Parse into fields</button>' +
      "    </div>" +
      '    <div class="vg-grid-2">' +
      fieldHtml("apiKey", "API Key *", "AIza...") +
      fieldHtml("authDomain", "Auth Domain *", "your-project.firebaseapp.com") +
      fieldHtml("projectId", "Project ID *", "your-project-id") +
      fieldHtml("appId", "App ID *", "1:000000:web:...") +
      fieldHtml("storageBucket", "Storage Bucket", "your-project.appspot.com") +
      fieldHtml("messagingSenderId", "Messaging Sender ID", "000000000000") +
      "    </div>" +
      '    <div class="vg-stats-row" id="vg-fb-local-summary"></div>' +
      "  </div>" +
      '  <div class="vg-modal-foot">' +
      '    <button type="button" class="vg-btn vg-btn--danger" data-vg-action="clear">Use Local Mode</button>' +
      '    <div class="vg-modal-foot-right">' +
      '      <button type="button" class="vg-btn vg-btn--ghost" data-vg-action="close">Cancel</button>' +
      '      <button type="button" class="vg-btn vg-btn--primary" data-vg-action="save">Save &amp; Connect</button>' +
      "    </div>" +
      "  </div>" +
      "</div>";

    backdrop.addEventListener("click", (ev) => {
      if (ev.target === backdrop) {
        closeConfigModal();
        return;
      }
      const btn = ev.target.closest("[data-vg-action]");
      if (!btn) return;
      const action = btn.getAttribute("data-vg-action");
      if (action === "close") closeConfigModal();
      if (action === "parse") handleParseClick(backdrop);
      if (action === "save") handleSaveClick(backdrop);
      if (action === "clear") handleClearClick(backdrop);
    });

    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape" && modalEl && !modalEl.hidden) {
        closeConfigModal();
      }
    });

    document.body.appendChild(backdrop);
    modalEl = backdrop;
    return modalEl;
  }

  function fieldHtml(key, label, placeholder) {
    return (
      '<div class="vg-field">' +
      `<label class="vg-label" for="vg-fb-${key}">${escapeHtml(label)}</label>` +
      `<input id="vg-fb-${key}" data-vg-field="${key}" type="text" class="vg-input" autocomplete="off" spellcheck="false" placeholder="${escapeHtml(placeholder)}" />` +
      "</div>"
    );
  }

  function setModalAlert(el, selector, message) {
    const node = el.querySelector(selector);
    if (!node) return;
    if (message) {
      node.textContent = message;
      node.hidden = false;
    } else {
      node.textContent = "";
      node.hidden = true;
    }
  }

  function handleParseClick(el) {
    setModalAlert(el, "#vg-fb-error", "");
    const raw = el.querySelector("#vg-fb-paste").value;
    const parsed = parseConfigText(raw);
    if (!parsed) {
      setModalAlert(el, "#vg-fb-error", "Could not detect valid Firebase config fields in the pasted text.");
      return;
    }
    for (const key of ALL_KEYS) {
      const input = el.querySelector(`[data-vg-field="${key}"]`);
      if (input && parsed[key]) input.value = parsed[key];
    }
    setModalAlert(el, "#vg-fb-notice", "Fields populated. Click Save & Connect to initialize Firebase.");
  }

  async function handleSaveClick(el) {
    setModalAlert(el, "#vg-fb-error", "");
    const candidate = {};
    for (const key of ALL_KEYS) {
      const input = el.querySelector(`[data-vg-field="${key}"]`);
      candidate[key] = input ? input.value.trim() : "";
    }
    const res = await saveConfig(candidate);
    if (!res.ok) {
      setModalAlert(el, "#vg-fb-error", res.error);
      return;
    }
    if (res.state && res.state.error) {
      setModalAlert(el, "#vg-fb-error", `Saved, but Firebase returned: ${res.state.error}`);
      return;
    }
    closeConfigModal();
  }

  async function handleClearClick(el) {
    const res = await clearConfig();
    if (res.windowConfigStillActive) {
      setModalAlert(
        el,
        "#vg-fb-notice",
        "Cleared localStorage config, but window.VENGUARD_FIREBASE_CONFIG is still loaded from firebase.config.js."
      );
      return;
    }
    closeConfigModal();
  }

  function openConfigModal(noticeText) {
    const el = ensureModal();
    const resolved = resolveConfig();
    const cfg = resolved.config || {};
    for (const key of ALL_KEYS) {
      const input = el.querySelector(`[data-vg-field="${key}"]`);
      if (input) input.value = cfg[key] || "";
    }
    const stats = readLocalStats();
    const summaryEl = el.querySelector("#vg-fb-local-summary");
    if (summaryEl) {
      const label = isCloudSynced() ? "Cloud Synced" : "Local Metrics";
      summaryEl.innerHTML =
        `<span class="vg-sync-badge ${isCloudSynced() ? "vg-sync-badge--cloud" : "vg-sync-badge--local"}">${escapeHtml(label)}</span>` +
        `<span class="vg-num">Scans: <strong>${stats.totalScans}</strong></span>` +
        `<span class="vg-num">Avg Risk: <strong>${stats.avgRiskScore.toFixed(1)}</strong></span>` +
        `<span class="vg-num">Avg Latency: <strong>${stats.avgLatencyMs} ms</strong></span>`;
    }
    setModalAlert(el, "#vg-fb-error", lastError || "");
    setModalAlert(
      el,
      "#vg-fb-notice",
      noticeText || (activeConfig ? `Active config source: ${configSource}` : "Running in Local Demo Mode until Firebase credentials are provided.")
    );
    el.hidden = false;
    document.body.classList.add("vg-modal-open");
  }

  function closeConfigModal() {
    if (!modalEl) return;
    modalEl.hidden = true;
    document.body.classList.remove("vg-modal-open");
  }

  // ---- Header Auth Widget ----

  function buildAuthWidgetMarkup(state) {
    const badgeClass = state.mode === "cloud" ? "vg-sync-badge--cloud" : "vg-sync-badge--local";
    const badge = `<span class="vg-sync-badge ${badgeClass}" title="Telemetry storage mode"><span class="vg-sync-dot"></span>${escapeHtml(state.syncLabel)}</span>`;
    const gearBtn = `<button type="button" class="vg-icon-btn" data-vg-widget="config" title="Configure Firebase" aria-label="Configure Firebase">${GEAR_ICON_SVG}</button>`;

    if (!state.configured) {
      return (
        `<div class="vg-auth-widget">` +
        badge +
        `<button type="button" class="vg-btn vg-btn--secondary vg-btn--sm" data-vg-widget="config">Configure Firebase</button>` +
        `</div>`
      );
    }

    if (state.user) {
      const name = state.user.displayName || "Analyst";
      const initials = name
        .split(/\s+/)
        .slice(0, 2)
        .map((s) => s.charAt(0).toUpperCase())
        .join("") || "VH";
      const avatar = state.user.photoURL
        ? `<img class="vg-user-avatar" src="${escapeHtml(state.user.photoURL)}" alt="" referrerpolicy="no-referrer" />`
        : `<span class="vg-user-avatar vg-user-avatar--fallback">${escapeHtml(initials)}</span>`;
      return (
        `<div class="vg-auth-widget">` +
        badge +
        `<div class="vg-user-pill" title="${escapeHtml(state.user.email || name)}">` +
        avatar +
        `<span class="vg-user-name">${escapeHtml(name)}</span>` +
        `<button type="button" class="vg-pill-action" data-vg-widget="signout">Sign out</button>` +
        `</div>` +
        gearBtn +
        `</div>`
      );
    }

    return (
      `<div class="vg-auth-widget">` +
      badge +
      `<button type="button" class="vg-google-btn" data-vg-widget="signin">${GOOGLE_ICON_SVG}<span>Sign in with Google</span></button>` +
      gearBtn +
      `</div>`
    );
  }

  function renderWidgetElement(container) {
    const state = getState();
    container.innerHTML = buildAuthWidgetMarkup(state);
    if (!container._vgBound) {
      container.addEventListener("click", (ev) => {
        const trigger = ev.target.closest("[data-vg-widget]");
        if (!trigger) return;
        const action = trigger.getAttribute("data-vg-widget");
        if (action === "config") openConfigModal();
        if (action === "signin") signInWithGoogle();
        if (action === "signout") signOut();
      });
      container._vgBound = true;
    }
  }

  function renderAuthWidget(target) {
    const el = typeof target === "string" ? document.querySelector(target) : target;
    if (!el) return null;
    mountedWidgets.add(el);
    renderWidgetElement(el);
    return el;
  }

  function refreshMountedWidgets() {
    for (const el of mountedWidgets) {
      if (document.body.contains(el)) {
        renderWidgetElement(el);
      } else {
        mountedWidgets.delete(el);
      }
    }
  }

  // ---- Splash / Loading Screen Controller ----

  function ensureSplash() {
    let el = document.getElementById("venguard-splash");
    if (el) return el;

    el = document.createElement("div");
    el.id = "venguard-splash";
    el.className = "vg-splash";
    el.setAttribute("role", "status");
    el.setAttribute("aria-live", "polite");
    el.innerHTML =
      '<div class="vg-splash-card">' +
      `  <div class="vg-shield">${SHIELD_SVG}</div>` +
      '  <div class="vg-splash-eyebrow">Digital Media Forensics</div>' +
      '  <h2 class="vg-splash-brand">Venguard Jh Security</h2>' +
      '  <div class="vg-progress" aria-hidden="true"><div class="vg-progress-bar" id="vg-splash-bar"></div></div>' +
      '  <p class="vg-splash-status" id="vg-splash-status">Initializing forensic modules&hellip;</p>' +
      '  <div class="vg-splash-credit">Created by Jaydip Hadiya</div>' +
      "</div>";
    document.body.appendChild(el);
    return el;
  }

  function updateSplashProgress(percent, statusText) {
    const el = document.getElementById("venguard-splash");
    if (!el) return;
    const bar = el.querySelector("#vg-splash-bar") || el.querySelector(".vg-progress-bar");
    const status = el.querySelector("#vg-splash-status") || el.querySelector(".vg-splash-status");
    if (bar && typeof percent === "number") {
      bar.style.width = `${clamp(percent, 0, 100)}%`;
    }
    if (status && typeof statusText === "string") {
      status.textContent = statusText;
    }
  }

  function hideSplash(delayMs) {
    const el = document.getElementById("venguard-splash");
    if (!el) return;
    const wait = Number.isFinite(Number(delayMs)) ? Math.max(0, Number(delayMs)) : 0;
    setTimeout(() => {
      el.classList.add("vg-splash--hidden");
      setTimeout(() => {
        el.setAttribute("aria-hidden", "true");
        el.hidden = true;
      }, 420);
    }, wait);
  }

  function showSplash(options) {
    const opts = options || {};
    const el = ensureSplash();
    el.hidden = false;
    el.removeAttribute("aria-hidden");
    el.classList.remove("vg-splash--hidden");
    if (typeof opts.percent === "number" || typeof opts.status === "string") {
      updateSplashProgress(opts.percent, opts.status);
    }
    if (opts.autoHideMs) {
      hideSplash(opts.autoHideMs);
    }
    return el;
  }

  // Expose public API
  global.VenguardFirebase = {
    version: "1.0.0",
    init,
    isConfigured: () => Boolean(activeConfig),
    isCloudSynced,
    getMode: () => (isCloudSynced() ? "cloud" : "local"),
    getConfig: () => resolveConfig(),
    getState,
    getLocalStats: readLocalStats,
    getStats: readLocalStats,
    resetLocalStats,
    saveConfig,
    clearConfig,
    signInWithGoogle,
    signOut,
    recordScanMetric,
    sanitizeMetricPayload,
    onStateChange,
    openConfigModal,
    closeConfigModal,
    renderAuthWidget,
    showSplash,
    updateSplashProgress,
    hideSplash
  };

  // Auto-initialize once DOM is ready so state is immediately usable
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => {
      init();
    });
  } else {
    init();
  }
})(window);
