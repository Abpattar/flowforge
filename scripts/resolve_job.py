#!/usr/bin/env python3
"""Resolve job inputs for the workflow.

- If JOB_ID and PROMPT are provided (workflow_dispatch), use them.
- Else poll SHEET_CSV_URL for the first row with status == QUEUED.
Exports outputs via GITHUB_OUTPUT.
"""
import csv, io, json, os, sys, urllib.request

def out(k, v):
    path = os.environ.get("GITHUB_OUTPUT")
    line = f"{k}={v}\n"
    if path:
        with open(path, "a") as f: f.write(line)
    print(line, end="")

def main():
    job_id = os.environ.get("JOB_ID", "").strip()
    prompt = os.environ.get("PROMPT", "").strip()
    title = os.environ.get("TITLE", "").strip()
    model = os.environ.get("MODEL", "veo-lite").strip() or "veo-lite"
    aspect = os.environ.get("ASPECT", "16:9").strip() or "16:9"
    duration = os.environ.get("DURATION", "8").strip() or "8"
    privacy = os.environ.get("PRIVACY", "private").strip() or "private"

    if job_id and prompt:
        out("skip", "false"); out("job_id", job_id); out("prompt", prompt.replace("\n"," "))
        out("title", (title or prompt)[:95].replace("\n"," ")); out("model", model)
        out("aspect", aspect); out("duration", duration); out("privacy", privacy)
        return 0

    sheet = os.environ.get("SHEET_CSV_URL", "").strip()
    if not sheet:
        print("No JOB_ID/PROMPT and no SHEET_CSV_URL; nothing to do.")
        out("skip", "true")
        return 0

    with urllib.request.urlopen(sheet, timeout=30) as r:
        text = r.read().decode("utf-8", errors="replace")
    rows = list(csv.DictReader(io.StringIO(text)))
    queued = [r for r in rows if (r.get("status") or "").strip().upper() == "QUEUED"]
    if not queued:
        print("No QUEUED jobs found.")
        out("skip", "true")
        return 0
    r = queued[0]
    out("skip", "false")
    out("job_id", (r.get("id") or "").strip())
    prompt = (r.get("prompt") or "").strip().replace("\n"," ")
    out("prompt", prompt)
    out("title", ((r.get("title") or "").strip() or prompt)[:95])
    out("model", ((r.get("model") or "veo-lite").strip()))
    out("aspect", ((r.get("aspect") or "16:9").strip()))
    out("duration", ((r.get("duration") or "8").strip()))
    out("privacy", ((r.get("privacy") or "private").strip()))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
