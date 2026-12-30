#!/usr/bin/env python3
"""Upload video to YouTube (resumable) + set thumbnail + upload captions.
Uses OAuth2 refresh token (no interactive flow at runtime).
"""
import argparse, json, os, sys
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request

SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.force-ssl"]

def get_service():
    creds = Credentials(
        token=None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        scopes=SCOPES,
    )
    creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)

def upload_video(youtube, video, title, description, tags, privacy, category="22", made_for_kids=False):
    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:4900],
            "tags": [t for t in tags if t][:30],
            "categoryId": category,
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": bool(made_for_kids),
        },
    }
    media = MediaFileUpload(video, chunksize=8 * 1024 * 1024, resumable=True, mimetype="video/*")
    req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        status, response = req.next_chunk()
        if status:
            print(f"upload {int(status.progress()*100)}%", flush=True)
    return response["id"]

def set_thumbnail(youtube, video_id, thumb_path):
    if not thumb_path or not os.path.exists(thumb_path):
        return False
    media = MediaFileUpload(thumb_path, mimetype="image/jpeg")
    youtube.thumbnails().set(videoId=video_id, media_body=media).execute()
    return True

def upload_captions(youtube, video_id, caption_path, language="en", name="English"):
    if not caption_path or not os.path.exists(caption_path):
        return False
    body = {"snippet": {"videoId": video_id, "language": language, "name": name, "isDraft": False}}
    media = MediaFileUpload(caption_path, mimetype="application/octet-stream", resumable=False)
    youtube.captions().insert(part="snippet", body=body, media_body=media, sync=False).execute()
    return True

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--video", required=True)
    p.add_argument("--title", required=True)
    p.add_argument("--description", default="")
    p.add_argument("--tags", default="")
    p.add_argument("--privacy", default="private", choices=["private","unlisted","public"])
    p.add_argument("--thumbnail", default="")
    p.add_argument("--captions", default="")
    p.add_argument("--category", default="22")
    args = p.parse_args()

    tags = [t.strip() for t in args.tags.split(",") if t.strip()]
    yt = get_service()
    video_id = upload_video(yt, args.video, args.title, args.description, tags, args.privacy, args.category)
    thumb_ok = caption_ok = False
    try: thumb_ok = set_thumbnail(yt, video_id, args.thumbnail)
    except Exception as e: print(f"thumbnail failed: {e}", file=sys.stderr)
    try: caption_ok = upload_captions(yt, video_id, args.captions)
    except Exception as e: print(f"caption failed: {e}", file=sys.stderr)

    print(json.dumps({
        "video_id": video_id,
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "thumbnail_set": thumb_ok,
        "captions_uploaded": caption_ok,
    }))

if __name__ == "__main__":
    main()
