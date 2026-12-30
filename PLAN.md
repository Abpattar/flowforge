# FlowForge — Concrete Build Plan

## Goal
Web prompt -> Google Flow (AI Pro credits) generates video -> auto captions + thumbnail -> auto upload to YouTube. Only user action per video: submit prompt (and optionally pick model/regenerate). Visible status/logs.

## Chosen method (best given constraints)
- **Flow bridge (only option for Flow Pro credits):** `gflow-cli` driving Chrome headlessly with your signed-in Flow profile. Unofficial/no public Flow API; pinned + paced + 1-at-a-time.
- **Orchestrator (no server):** GitHub Actions (`workflow_dispatch` + 10-min poll fallback). Live logs = visible working.
- **Control plane (free):** Google Sheet (queue/db) + Apps Script Web App (relay) + GitHub Pages dashboard (UI).
- **Media:** ffmpeg + faster-whisper (captions) + Pillow (thumbnail). All free/local on runner.
- **Publish:** YouTube Data API v3 resumable upload + thumbnail + captions (OAuth refresh token). Free quota.

Rejected alternatives: n8n (needs server) — no. Official Veo API — clean but paid-per-second and NOT Flow credits. Pipedream/Make — can’t drive Flow browser+ffmpeg reliably within free/no-server constraints.

## End-to-end flow
1. User submits prompt on dashboard -> Apps Script appends QUEUED row to Sheet and dispatches `generate.yml`.
2. Actions restores gflow profile secret -> `gflow video t2v` generates mp4 using Flow (Pro credits) -> status GENERATING.
3. ffmpeg extracts audio -> faster-whisper -> `captions.srt/.vtt` + transcript; ffmpeg+Pillow -> `thumbnail.jpg` -> status CAPTIONING/UPLOADING.
4. `youtube_upload.py` uploads video (resumable) + sets thumbnail + uploads captions via Data API.
5. Actions posts DONE + YouTube URL back to Sheet via Apps Script; dashboard polls and shows it. On error -> FAILED with log link.

## Status model
QUEUED -> GENERATING -> CAPTIONING -> UPLOADING -> DONE | FAILED

## Dashboard (GitHub Pages)
- Form: prompt, title, model (veo-lite / omni-720p / omni-360p), aspect, duration, privacy.
- Shows credit estimate per selection.
- Jobs table: status, prompt/title, model, credits, YouTube/log links, Regenerate button.
- Reads from Apps Script `?action=list` (or published Sheet CSV); writes via POST to Apps Script.

## Models (Pro budget: 1000/mo + 50/day)
- `veo-lite` (default): 8s 720p, 10 credits/clip (~100/mo from monthly pool).
- `omni-1.2-flash` 720p: 3 credits/sec.
- `omni-1.2-flash` 360p: 1 credit/sec.
No rerolls (each costs credits). Extend/upscale = extra.

## Build order
- [x] Scaffold repo + dashboard + scripts + workflow + Apps Script
- [ ] YOU: create GitHub repo from this folder / push; enable Actions + Pages (/dashboard)
- [ ] YOU: Flow login + export profile secret (`GFLOW_PROFILE_B64`)
- [ ] YOU: YouTube Cloud project + OAuth refresh token secrets
- [ ] YOU: Sheet + Apps Script deploy + secrets (`STATUS_WEBHOOK_URL/SECRET`)
- [ ] Test 1: manual workflow_dispatch with a short prompt (private) — confirm gflow runs on runner
- [ ] Test 2: dashboard submit -> end-to-end -> YouTube private upload
- [ ] Harden: pin gflow version, add retry/backoff for upload, add credit-guard note in UI

## What I need from you (one-time)
1. **Google AI Pro account already logged into Flow** (you said you have it) — do the one-time `gflow auth login --browser chrome` locally and give me/put the base64 profile into secret `GFLOW_PROFILE_B64` (don’t paste secrets into chat; paste into GitHub Secrets).
2. **A YouTube channel** (same or chosen Google account) + Google Cloud project with YouTube Data API v3 enabled; run `scripts/youtube_auth.py` locally and store `YT_CLIENT_ID/SECRET/REFRESH_TOKEN` as secrets.
3. **A Google Sheet** with `jobs` tab + Apps Script deployed as Web App; store `STATUS_WEBHOOK_URL` + `STATUS_WEBHOOK_SECRET` secrets. Share the Sheet “publish to web (CSV)” URL as `SHEET_CSV_URL` if you want poll fallback.
4. **A GitHub repo** to host this (Actions + Pages). Tell me the `owner/repo` so we set `GH_REPO` in `dashboard/config.js`.
5. Confirm: default privacy `private`? default model `veo-lite`? (I set both.)

## Risks / guardrails
- Flow automation unofficial: may break / WAF cooldown (hours). No ban observed, not guaranteed. Mitigation: concurrency=1, pinned gflow, no rerolls, paced.
- Session expiry: re-export profile. (`gflow auth renew` may help.)
- Quotas: YT 100 uploads/day; 10k units/day. Credits limited.
- 8s clips native; longer = chain/extend (extra credits) — phase 2.
