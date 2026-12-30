#!/usr/bin/env python3
"""Transcribe a video to SRT/VTT using faster-whisper (free, local)."""
import argparse, os, subprocess
from pathlib import Path

def format_ts(seconds, sep=","):
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"

def write_srt(segments, path):
    with open(path, "w", encoding="utf-8") as f:
        for i, seg in enumerate(segments, 1):
            f.write(f"{i}\n{format_ts(seg.start, ',')} --> {format_ts(seg.end, ',')}\n{seg.text.strip()}\n\n")

def write_vtt(segments, path):
    with open(path, "w", encoding="utf-8") as f:
        f.write("WEBVTT\n\n")
        for seg in segments:
            f.write(f"{format_ts(seg.start, '.')} --> {format_ts(seg.end, '.')}\n{seg.text.strip()}\n\n")

def extract_audio(video, out_wav):
    cmd = ["ffmpeg", "-y", "-i", video, "-vn", "-ac", "1", "-ar", "16000", "-f", "wav", out_wav]
    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--video", required=True)
    p.add_argument("--out-dir", required=True)
    p.add_argument("--model", default=os.environ.get("WHISPER_MODEL", "small"))
    p.add_argument("--language", default=os.environ.get("WHISPER_LANG", "en"))
    args = p.parse_args()

    out = Path(args.out_dir); out.mkdir(parents=True, exist_ok=True)
    wav = str(out / "audio.wav")
    extract_audio(args.video, wav)

    from faster_whisper import WhisperModel
    model = WhisperModel(args.model, device="cpu", compute_type="int8")
    segments_iter, info = model.transcribe(wav, language=args.language or None, vad_filter=True)
    segments = list(segments_iter)

    # fallback: if no speech detected, make a single caption so upload still works
    if not segments:
        class S: pass
        s = S(); s.start = 0.0; s.end = 5.0; s.text = (Path(args.video).stem.replace('_',' ')[:80] or "Video")
        segments = [s]

    write_srt(segments, str(out / "captions.srt"))
    write_vtt(segments, str(out / "captions.vtt"))
    transcript = " ".join(s.text.strip() for s in segments).strip()
    (out / "transcript.txt").write_text(transcript, encoding="utf-8")
    print(json_path(str(out / "captions.srt"), str(out / "captions.vtt"), transcript, info))

def json_path(srt, vtt, transcript, info):
    import json
    return json.dumps({"srt": srt, "vtt": vtt, "transcript": transcript[:500], "language": getattr(info, "language", None)})

if __name__ == "__main__":
    main()
