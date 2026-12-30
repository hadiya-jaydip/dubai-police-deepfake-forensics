/**
 * VeriTrace DF — Clean Embeddable Deepfake Scanner Widget
 *
 * Usage on any website:
 *   <div id="veritrace-df-widget"></div>
 *   <script src="http://127.0.0.1:5000/embed.js" data-api="http://127.0.0.1:5000"></script>
 */
(function () {
  const scriptEl = document.currentScript || document.querySelector('script[src*="embed.js"]');
  const apiBase = (scriptEl && scriptEl.getAttribute("data-api")) || window.location.origin;
  const targetId = (scriptEl && scriptEl.getAttribute("data-target")) || "veritrace-df-widget";
  const host = document.getElementById(targetId);
  if (!host) return;

  const shadow = host.attachShadow({ mode: "open" });
  shadow.innerHTML = `
    <style>
      .vt-box {
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Roboto, sans-serif;
        background: #ffffff;
        color: #0f172a;
        border: 1px solid #e2e6ec;
        border-radius: 12px;
        padding: 18px;
        max-width: 480px;
        box-shadow: 0 2px 10px rgba(15, 23, 42, 0.05);
      }
      .vt-title { font-weight: 650; font-size: 15px; margin: 0 0 2px; color: #0f172a; }
      .vt-sub { font-size: 12px; color: #64748b; margin: 0 0 12px; }
      .vt-row { display: flex; gap: 8px; align-items: center; margin-top: 8px; }
      .vt-file, .vt-url { flex: 1; font-size: 12px; color: #334155; }
      .vt-url { background: #fff; border: 1px solid #cdd4df; border-radius: 7px; padding: 7px 10px; }
      .vt-url:focus { outline: none; border-color: #1e3a5f; }
      .vt-btn {
        background: #1e3a5f;
        color: #ffffff;
        border: none;
        border-radius: 7px;
        padding: 8px 13px;
        font-weight: 600;
        font-size: 12px;
        cursor: pointer;
        transition: background 0.16s ease;
      }
      .vt-btn:hover:not(:disabled) { background: #172e4c; }
      .vt-btn:disabled { opacity: 0.45; cursor: not-allowed; }
      .vt-out { margin-top: 12px; font-size: 12px; border-top: 1px solid #e2e6ec; padding-top: 10px; display: none; }
      .vt-verdict { font-size: 14px; font-weight: 700; margin-bottom: 4px; }
      .vt-real { color: #047857; }
      .vt-warn { color: #b45309; }
      .vt-fake { color: #b91c1c; }
      .vt-meta { color: #64748b; font-size: 11px; word-break: break-all; }
      .vt-spin { display: inline-block; width: 12px; height: 12px; border: 2px solid #dbe2ec; border-top-color: #1e3a5f; border-radius: 50%; animation: vt-r 0.8s linear infinite; vertical-align: middle; margin-right: 6px; }
      @keyframes vt-r { to { transform: rotate(360deg); } }
    </style>
    <div class="vt-box">
      <div class="vt-title">VeriTrace DF Scanner</div>
      <div class="vt-sub">Image, video, audio &amp; direct-link verification</div>
      <div class="vt-row">
        <input class="vt-file" type="file" id="vtFile" accept="image/*,video/*,audio/*" />
        <button class="vt-btn" id="vtBtn" disabled>Analyze File</button>
      </div>
      <div class="vt-row">
        <input class="vt-url" type="url" id="vtUrl" placeholder="Or paste direct image / media URL…" />
        <button class="vt-btn" id="vtUrlBtn">Analyze Link</button>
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
    const cls = risk === null || risk === undefined ? "vt-warn" : risk >= 0.50 ? "vt-fake" : risk >= 0.30 ? "vt-warn" : "vt-real";
    const label = risk === null || risk === undefined ? "Triage Complete" : risk >= 0.50 ? "Likely AI / Deepfake" : risk >= 0.30 ? "Suspicious — Review" : "Likely Authentic";
    const pct = risk === null || risk === undefined ? "N/A" : `${(risk * 100).toFixed(1)}% synthetic risk`;
    const sha = (data.custody && data.custody.sha256) ? data.custody.sha256.slice(0, 16) + "…" : "—";
    const visSubs = (data.models && data.models.visual && data.models.visual.sub_models) || [];
    const audSubs = (data.models && data.models.audio && data.models.audio.sub_models) || [];
    const rows = [...visSubs, ...audSubs]
      .filter((m) => m.loaded && typeof m.risk_score === "number")
      .map((m) => `<div>${m.model.split("/").pop()}: <strong>${(m.risk_score * 100).toFixed(1)}%</strong></div>`)
      .join("");
    out.innerHTML = `
      <div class="vt-verdict ${cls}">${label} (${pct})</div>
      <div class="vt-meta">SHA-256: ${sha}</div>
      ${rows ? `<div style="margin-top:6px;font-size:11px;color:#334155;">${rows}</div>` : ""}
    `;
  }

  fileInput.addEventListener("change", () => { btn.disabled = !(fileInput.files && fileInput.files.length); });

  btn.addEventListener("click", async () => {
    const file = fileInput.files[0];
    if (!file) return;
    btn.disabled = true;
    btn.textContent = "Analyzing…";
    out.style.display = "block";
    out.innerHTML = `<span class="vt-spin"></span><span class="vt-meta">Running analysis on ${file.name}…</span>`;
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
      btn.textContent = "Analyze File";
    }
  });

  urlBtn.addEventListener("click", async () => {
    const url = (urlInput.value || "").trim();
    if (!url) return;
    urlBtn.disabled = true;
    urlBtn.textContent = "Analyzing…";
    out.style.display = "block";
    out.innerHTML = `<span class="vt-spin"></span><span class="vt-meta">Fetching &amp; analyzing direct link…</span>`;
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
      urlBtn.textContent = "Analyze Link";
    }
  });
})();
