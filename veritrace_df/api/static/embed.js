/**
 * VeriTrace DF — Drop-In Embeddable Deepfake Scanner Widget
 *
 * Usage on ANY website (2 lines of HTML):
 *   <div id="veritrace-df-widget"></div>
 *   <script src="http://127.0.0.1:5000/embed.js" data-api="http://127.0.0.1:5000"></script>
 */
(function () {
  const scriptEl = document.currentScript || document.querySelector('script[src*="embed.js"]');
  const apiBase = (scriptEl && scriptEl.getAttribute("data-api")) || (window.location.origin);
  const targetId = (scriptEl && scriptEl.getAttribute("data-target")) || "veritrace-df-widget";
  const host = document.getElementById(targetId);
  if (!host) return;

  const shadow = host.attachShadow({ mode: "open" });
  shadow.innerHTML = `
    <style>
      .vt-box {
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
        background: #0f172a;
        color: #e2e8f0;
        border: 1px solid #334155;
        border-radius: 12px;
        padding: 16px;
        max-width: 460px;
        box-shadow: 0 10px 25px rgba(0,0,0,0.35);
      }
      .vt-title { font-weight: 700; font-size: 15px; margin: 0 0 4px; color: #38bdf8; }
      .vt-sub { font-size: 12px; color: #94a3b8; margin: 0 0 12px; }
      .vt-row { display: flex; gap: 8px; align-items: center; margin-top: 8px; }
      .vt-file, .vt-url { flex: 1; font-size: 12px; color: #cbd5e1; }
      .vt-url { background: #070d19; border: 1px solid #334155; border-radius: 6px; padding: 7px 9px; color: #e2e8f0; }
      .vt-btn {
        background: #38bdf8;
        color: #082f49;
        border: none;
        border-radius: 8px;
        padding: 8px 14px;
        font-weight: 700;
        font-size: 12px;
        cursor: pointer;
      }
      .vt-btn:disabled { opacity: 0.5; cursor: not-allowed; }
      .vt-out { margin-top: 12px; font-size: 12px; border-top: 1px solid #1e293b; padding-top: 10px; display: none; }
      .vt-verdict { font-size: 15px; font-weight: 800; margin-bottom: 4px; }
      .vt-real { color: #22c55e; }
      .vt-warn { color: #f59e0b; }
      .vt-fake { color: #ef4444; }
      .vt-meta { color: #94a3b8; font-size: 11px; word-break: break-all; }
      .vt-spin { display: inline-block; width: 12px; height: 12px; border: 2px solid rgba(56,189,248,0.25); border-top-color: #38bdf8; border-radius: 50%; animation: vt-r 0.8s linear infinite; vertical-align: middle; margin-right: 6px; }
      @keyframes vt-r { to { transform: rotate(360deg); } }
    </style>
    <div class="vt-box">
      <div class="vt-title">VeriTrace DF Live Scanner</div>
      <div class="vt-sub">Multi-AI deepfake check (Image · Video · Audio)</div>
      <div class="vt-row">
        <input class="vt-file" type="file" id="vtFile" accept="image/*,video/*,audio/*" />
        <button class="vt-btn" id="vtBtn" disabled>Scan File</button>
      </div>
      <div class="vt-row">
        <input class="vt-url" type="url" id="vtUrl" placeholder="Or paste direct image/media URL..." />
        <button class="vt-btn" id="vtUrlBtn">Scan Link</button>
      </div>
      <div class="vt-out" id="vtOut"></div>
    </div>
  `;

  const fileInput = shadow.getElementById("vtFile");
  const btn = shadow.getElementById("vtBtn");
  const urlInput = shadow.getElementById("vtUrl");
  const urlBtn = shadow.getElementById("vtUrlBtn");
  const out = shadow.getElementById("vtOut");

  function showResult(data) {
    const risk = data.summary && data.summary.overall_risk;
    const verdict = (data.summary && data.summary.verdict) || "";
    const signals = (data.summary && data.summary.evidence_signals) || [];
    const cls = risk === null || risk === undefined ? "vt-warn" : risk >= 0.50 ? "vt-fake" : risk >= 0.30 ? "vt-warn" : "vt-real";
    const label = verdict === "LIKELY_FAKE" ? "LIKELY AI / FAKE"
      : verdict === "SUSPICIOUS" ? "SUSPICIOUS — REVIEW"
      : verdict === "LIKELY_REAL" ? "LIKELY REAL"
      : (risk === null || risk === undefined ? "TRIAGE ONLY" : risk >= 0.50 ? "LIKELY AI / FAKE" : risk >= 0.30 ? "SUSPICIOUS — REVIEW" : "LIKELY REAL");
    const pct = risk === null || risk === undefined ? "N/A" : `${(risk * 100).toFixed(1)}% fake risk`;
    const sha = (data.custody && data.custody.sha256) ? data.custody.sha256.slice(0, 16) + "…" : "N/A";
    const visSubs = (data.models && data.models.visual && data.models.visual.sub_models) || [];
    const audSubs = (data.models && data.models.audio && data.models.audio.sub_models) || [];
    const miniRows = [...visSubs, ...audSubs]
      .filter((m) => m.loaded && typeof m.risk_score === "number")
      .map((m) => `<div>${m.model.split("/").pop()}: <strong>${(m.risk_score * 100).toFixed(1)}%</strong> (${m.label || ""})</div>`)
      .join("");
    const sigHtml = signals.length ? `<div style="margin-top:6px;color:#fbbf24;">${signals.join(" · ")}</div>` : "";
    out.innerHTML = `
      <div class="vt-verdict ${cls}">${label} (${pct})</div>
      <div class="vt-meta">SHA-256: ${sha}</div>
      ${miniRows ? `<div style="margin-top:6px;font-size:11px;color:#cbd5e1;">${miniRows}</div>` : ""}
      ${sigHtml}
    `;
  }

  fileInput.addEventListener("change", () => {
    btn.disabled = !(fileInput.files && fileInput.files.length);
  });

  btn.addEventListener("click", async () => {
    const file = fileInput.files[0];
    if (!file) return;
    btn.disabled = true;
    btn.textContent = "Scanning...";
    out.style.display = "block";
    out.innerHTML = `<span class="vt-spin"></span><span class="vt-meta">Running AI ensemble on ${file.name}...</span>`;
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("operator", "web-widget");
      const res = await fetch(`${apiBase.replace(/\/$/, "")}/analyze`, { method: "POST", body: fd });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Scan failed");
      showResult(data);
    } catch (err) {
      out.innerHTML = `<div class="vt-verdict vt-fake">Error</div><div class="vt-meta">${err.message}</div>`;
    } finally {
      btn.disabled = false;
      btn.textContent = "Scan File";
    }
  });

  urlBtn.addEventListener("click", async () => {
    const url = (urlInput.value || "").trim();
    if (!url) return;
    urlBtn.disabled = true;
    urlBtn.textContent = "Scanning...";
    out.style.display = "block";
    out.innerHTML = `<span class="vt-spin"></span><span class="vt-meta">Fetching &amp; scanning direct link...</span>`;
    try {
      const res = await fetch(`${apiBase.replace(/\/$/, "")}/analyze/url`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url, operator: "web-widget-url" }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "URL scan failed");
      showResult(data);
    } catch (err) {
      out.innerHTML = `<div class="vt-verdict vt-fake">Error</div><div class="vt-meta">${err.message}</div>`;
    } finally {
      urlBtn.disabled = false;
      urlBtn.textContent = "Scan Link";
    }
  });
})();
