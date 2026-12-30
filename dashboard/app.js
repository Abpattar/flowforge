(function () {
  const CFG = Object.assign({ WEB_APP_URL: "", SHEET_CSV_URL: "", GH_REPO: "" }, window.FLOWFORGE_CONFIG || {});
  const $ = (id) => document.getElementById(id);
  const jobsBody = $("jobsBody");
  const msg = $("formMsg");
  const conn = $("conn");

  function esc(s) { return String(s ?? "").replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }

  function creditEstimate(model, duration) {
    const d = Number(duration) || 8;
    if (model === "omni-720p") return d * 3;
    if (model === "omni-360p") return d * 1;
    return 10; // veo-lite flat per clip
  }

  function updateEstimate() {
    const model = $("model").value;
    const dur = $("duration").value;
    const est = creditEstimate(model, dur);
    $("estimate").textContent = `Est. ~${est} credits this run (Pro: 1000/mo + 50/day)`;
  }
  ["model","duration"].forEach(id => $(id).addEventListener("change", updateEstimate));
  updateEstimate();

  function statusPill(s) {
    const v = String(s || "UNKNOWN").toUpperCase();
    const cls = {QUEUED:"q", GENERATING:"run", CAPTIONING:"run", UPLOADING:"run", DONE:"ok", FAILED:"err"}[v] || "q";
    return `<span class="status ${cls}"><span class="s-dot"></span>${esc(v)}</span>`;
  }

  function short(s, n=90){ s=String(s||""); return s.length>n ? s.slice(0,n-1)+"…" : s; }

  function render(jobs) {
    if (!jobs || !jobs.length) {
      jobsBody.innerHTML = '<tr><td colspan="6" class="empty">No jobs yet. Submit a prompt above.</td></tr>';
      return;
    }
    jobsBody.innerHTML = jobs.map(j => {
      const prompt = esc(short(j.prompt || j.title || ""));
      const title = j.title ? `<div class="sub">${esc(short(j.title,70))}</div>` : "";
      const model = esc(j.model || "veo-lite");
      const credits = esc(j.credits_est || creditEstimate(j.model, j.duration));
      const yt = j.youtube_url ? `<a class="link" href="${esc(j.youtube_url)}" target="_blank" rel="noopener">YouTube ↗</a>` : '<span class="muted">—</span>';
      const log = j.log_url ? `<a class="link muted" href="${esc(j.log_url)}" target="_blank" rel="noopener">log</a>` : "";
      const err = j.error ? `<div class="errtxt">${esc(short(j.error,80))}</div>` : "";
      const busy = ["QUEUED","GENERATING","CAPTIONING","UPLOADING"].includes(String(j.status||"").toUpperCase());
      const btn = busy
        ? `<span class="muted">running…</span>`
        : `<button class="btn tiny" data-regen="${esc(j.id)}">Regenerate</button>`;
      return `<tr>
        <td>${statusPill(j.status)}${err}</td>
        <td><div class="prompt">${prompt}</div>${title}</td>
        <td><code>${model}</code><div class="sub">${esc(j.aspect||"16:9")} · ${esc(j.duration||"8")}s</div></td>
        <td>${credits}</td>
        <td>${yt} ${log}</td>
        <td>${btn}</td>
      </tr>`;
    }).join("");

    jobsBody.querySelectorAll("[data-regen]").forEach(btn => {
      btn.addEventListener("click", () => regenerate(btn.getAttribute("data-regen"), btn));
    });
  }

  async function fetchJobs() {
    if (CFG.WEB_APP_URL) {
      const r = await fetch(CFG.WEB_APP_URL + (CFG.WEB_APP_URL.includes("?") ? "&" : "?") + "action=list", {method:"GET"});
      const data = await r.json();
      if (!data.ok) throw new Error(data.error || "web app error");
      return data.jobs || [];
    }
    if (CFG.SHEET_CSV_URL) {
      const r = await fetch(CFG.SHEET_CSV_URL, {cache:"no-store"});
      const text = await r.text();
      return parseCSV(text);
    }
    return null;
  }

  function parseCSV(text) {
    // minimal CSV parser (handles quoted fields)
    const rows = [];
    let i=0, field="", row=[], inQ=false;
    while (i < text.length) {
      const c = text[i];
      if (inQ) {
        if (c === '"' && text[i+1] === '"') { field+='"'; i+=2; continue; }
        if (c === '"') { inQ=false; i++; continue; }
        field += c; i++; continue;
      } else {
        if (c === '"') { inQ=true; i++; continue; }
        if (c === ',') { row.push(field); field=""; i++; continue; }
        if (c === '\n' || c === '\r') { if (c==='\r' && text[i+1]==='\n') i++; row.push(field); field=""; if (row.some(x=>x!=='')) rows.push(row); row=[]; i++; continue; }
        field += c; i++; continue;
      }
    }
    if (field.length || row.length) { row.push(field); rows.push(row); }
    if (!rows.length) return [];
    const headers = rows[0].map(h => h.trim());
    return rows.slice(1).filter(r=>r.some(x=>String(x).trim()!=="")).map(r => {
      const o={}; headers.forEach((h,idx)=>o[h]= (r[idx]??"").trim()); return o;
    }).reverse();
  }

  async function refresh() {
    try {
      const jobs = await fetchJobs();
      if (jobs === null) {
        conn.textContent = "configure config.js";
        conn.className = "pill warn";
        jobsBody.innerHTML = '<tr><td colspan="6" class="empty">Set <code>WEB_APP_URL</code> (or <code>SHEET_CSV_URL</code>) in <code>dashboard/config.js</code>.</td></tr>';
        return;
      }
      conn.textContent = "connected";
      conn.className = "pill ok";
      render(jobs);
    } catch (e) {
      conn.textContent = "error";
      conn.className = "pill err";
      console.error(e);
    }
  }

  async function postAction(payload) {
    if (!CFG.WEB_APP_URL) throw new Error("WEB_APP_URL not configured in dashboard/config.js");
    const r = await fetch(CFG.WEB_APP_URL, {
      method: "POST",
      headers: {"Content-Type": "text/plain;charset=utf-8"}, // Apps Script web app friendly
      body: JSON.stringify(payload)
    });
    const data = await r.json();
    if (!data.ok) throw new Error(data.error || "request failed");
    return data;
  }

  $("createForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    msg.textContent = ""; msg.className = "msg full";
    const prompt = $("prompt").value.trim();
    if (!prompt) return;
    const payload = {
      action: "create",
      prompt,
      title: $("title").value.trim(),
      model: $("model").value,
      aspect: $("aspect").value,
      duration: $("duration").value,
      privacy: $("privacy").value,
      credits_est: String(creditEstimate($("model").value, $("duration").value))
    };
    $("submitBtn").disabled = true;
    try {
      await postAction(payload);
      msg.textContent = "Queued. Automation started — watch status below.";
      msg.classList.add("ok");
      $("prompt").value = ""; $("title").value = "";
      await refresh();
    } catch (err) {
      msg.textContent = "Failed: " + err.message;
      msg.classList.add("err");
    } finally {
      $("submitBtn").disabled = false;
    }
  });

  async function regenerate(jobId, btn) {
    if (!jobId) return;
    btn.disabled = true; btn.textContent = "Queuing…";
    try { await postAction({action:"regenerate", job_id: jobId}); await refresh(); }
    catch (e) { alert("Regenerate failed: " + e.message); btn.disabled = false; btn.textContent = "Regenerate"; }
  }

  $("refreshBtn").addEventListener("click", refresh);
  refresh();
  setInterval(refresh, 15000);
})();
