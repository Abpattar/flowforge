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
    before = set(glob.glob(os.path.join(args.out_dir, "**", "*.mp4"), recursive=True))
    cfg = MODEL_MAP.get(args.model, MODEL_MAP["veo-lite"])

    cmd = [
        "gflow", "video", "t2v", args.prompt,
        "--model", cfg["model"],
        "--aspect", args.aspect,
        "--duration", str(args.duration),
        "--resolution", cfg["resolution"],
        "--count", str(args.count),
        "--browser-visibility", "headless",
    ]
    # gflow reads GFLOW_CLI_OUTPUT_DIR for where to write; --output json gives structured result when supported
    env = os.environ.copy()
    env["GFLOW_CLI_OUTPUT_DIR"] = os.path.abspath(args.out_dir)

    print("RUN:", " ".join(cmd), flush=True)
    proc = subprocess.run(cmd, env=env, text=True, capture_output=True)
    print(proc.stdout)
    if proc.returncode != 0:
        print(proc.stderr, file=sys.stderr)
        # some gflow versions print result to stdout even on nonzero; still try to locate output
        # but surface the error
    # prefer parsing JSON stdout if present
    video = None
    for line in (proc.stdout or "").splitlines()[::-1]:
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                d = json.loads(line)
                # try common shapes
                video = d.get("video_path") or d.get("path") or d.get("output")
                if not video and isinstance(d.get("files"), list) and d["files"]:
                    video = d["files"][0]
            except Exception:
                pass
            if video:
                break
    if not video:
        after = set(glob.glob(os.path.join(args.out_dir, "**", "*.mp4"), recursive=True))
        new = list(after - before)
        video = max(new, key=os.path.getmtime) if new else newest_mp4(args.out_dir)

    if not video or not os.path.exists(video):
        print("ERROR: no output video found. gflow rc=" + str(proc.returncode), file=sys.stderr)
        print(proc.stderr, file=sys.stderr)
        sys.exit(proc.returncode or 2)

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
