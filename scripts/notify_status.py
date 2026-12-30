#!/usr/bin/env python3
"""POST a status update to the Apps Script web app (which updates the Sheet)."""
import argparse, json, os, sys, urllib.request

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--job-id", required=True)
    p.add_argument("--status", required=True)
    p.add_argument("--youtube-url", default="")
    p.add_argument("--log-url", default="")
    p.add_argument("--error", default="")
    args = p.parse_args()

    url = os.environ.get("STATUS_WEBHOOK_URL")
    secret = os.environ.get("STATUS_WEBHOOK_SECRET", "")
    if not url:
        print("STATUS_WEBHOOK_URL not set; skipping status update", file=sys.stderr)
        return 0
    payload = {
        "action": "updateStatus",
        "secret": secret,
        "job_id": args.job_id,
        "status": args.status,
        "youtube_url": args.youtube_url,
        "log_url": args.log_url,
        "error": args.error,
    }
    data = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            print(r.read().decode())
    except Exception as e:
        print(f"status update failed: {e}", file=sys.stderr)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
