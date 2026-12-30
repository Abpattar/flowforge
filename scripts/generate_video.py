#!/usr/bin/env python3
"""Run gflow to generate a Flow video and emit the output path as JSON.

Uses gflow-cli (drives your Google Flow account/credits). Requires a restored
GFLOW_CLI_HOME profile and Chrome/Playwright available on the runner.
"""
import argparse, json, os, subprocess, sys, time, glob

MODEL_MAP = {
    "veo-lite":  {"model": "veo-lite",        "resolution": "720p"},
    "omni-720p": {"model": "omni-1.2-flash",  "resolution": "720p"},
    "omni-360p": {"model": "omni-1.2-flash",  "resolution": "360p"},
}


def newest_mp4(root):
    files = glob.glob(os.path.join(root, "**", "*.mp4"), recursive=True)
    return max(files, key=os.path.getmtime) if files else None


def _extract_saved_path(stdout):
    for line in (stdout or "").splitlines()[::-1]:
        s = line.strip()
        if s.lower().startswith("saved:"):
            p = s.split(":", 1)[1].strip()
            if p:
                return p
        if s.startswith("{") and s.endswith("}"):
            try:
                d = json.loads(s)
                p = d.get("video_path") or d.get("path") or d.get("output")
                if not p and isinstance(d.get("files"), list) and d["files"]:
                    p = d["files"][0]
                if p:
                    return p
            except Exception:
                pass
    return None


def run_gflow(cmd, env, out_dir, before):
    print("RUN:", " ".join(cmd), flush=True)
    proc = subprocess.run(cmd, env=env, text=True, capture_output=True)
    if proc.stdout:
        print(proc.stdout)
    if proc.returncode != 0 and proc.stderr:
        print(proc.stderr, file=sys.stderr)
    video = _extract_saved_path(proc.stdout)
    if video and not os.path.isabs(video):
        cwd_candidate = os.path.abspath(video)
        out_candidate = os.path.abspath(os.path.join(out_dir, os.path.basename(video)))
        if os.path.exists(cwd_candidate):
            video = cwd_candidate
        elif os.path.exists(out_candidate):
            video = out_candidate
        else:
            video = cwd_candidate
    if not video or not os.path.exists(video):
        after = set(glob.glob(os.path.join(out_dir, "**", "*.mp4"), recursive=True))
        after |= set(glob.glob(os.path.join(os.getcwd(), "tmp", "**", "*.mp4"), recursive=True))
        after |= set(glob.glob(os.path.join(os.getcwd(), "*.mp4"), recursive=True))
        new = [p for p in (after - before) if os.path.exists(p)]
        if new:
            video = max(new, key=os.path.getmtime)
        else:
            video = newest_mp4(out_dir) or newest_mp4(os.path.join(os.getcwd(), "tmp")) or newest_mp4(os.getcwd())
    return proc, video


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--prompt", required=True)
    p.add_argument("--model", default="veo-lite")
    p.add_argument("--aspect", default="16:9")
    p.add_argument("--duration", default="8")
    p.add_argument("--out-dir", default=os.environ.get("GFLOW_CLI_OUTPUT_DIR", "out"))
    p.add_argument("--count", default="1")
    args = p.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    cfg = MODEL_MAP.get(args.model, MODEL_MAP["veo-lite"])

    base = ["gflow", "video", "t2v", args.prompt, "--model", cfg["model"], "--aspect", args.aspect, "--count", str(args.count), "--browser-visibility", "headless"]
    env = os.environ.copy()
    env["GFLOW_CLI_OUTPUT_DIR"] = os.path.abspath(args.out_dir)

    attempts = [
        base + ["--duration", str(args.duration), "--resolution", cfg["resolution"]],
        base + ["--resolution", cfg["resolution"]],
        base + ["--duration", str(args.duration)],
        base,
    ]

    seen = set()
    last_proc = None
    video = None
    for cmd in attempts:
        key = tuple(cmd)
        if key in seen:
            continue
        seen.add(key)
        before = set(glob.glob(os.path.join(args.out_dir, "**", "*.mp4"), recursive=True))
        proc, video = run_gflow(cmd, env, args.out_dir, before)
        last_proc = proc
        if video and os.path.exists(video):
            break
        err = ((proc.stdout or "") + "\n" + (proc.stderr or "")).lower()
        retryable = proc.returncode != 0 and any(s in err for s in [
            "no duration control", "duration control offering", "no resolution row",
            "resolution", "configuration error", "requested flow ui mode unavailable",
            "browser sandbox unavailable", "headless",
        ])
        if not retryable:
            # one generic fallback: try plain command once more
            if cmd != base:
                continue
            break

    if not video or not os.path.exists(video):
        rc = last_proc.returncode if last_proc else 2
        print("ERROR: no output video found. gflow rc=" + str(rc), file=sys.stderr)
        if last_proc and last_proc.stderr:
            print(last_proc.stderr, file=sys.stderr)
        sys.exit(rc or 2)

    result = {
        "video_path": os.path.abspath(video),
        "model": args.model,
        "aspect": args.aspect,
        "duration": args.duration,
        "resolution": cfg["resolution"],
        "prompt": args.prompt,
    }
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
