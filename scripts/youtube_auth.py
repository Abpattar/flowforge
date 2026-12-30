#!/usr/bin/env python3
"""One-time local helper: run OAuth consent and print a refresh token.
Usage: python scripts/youtube_auth.py --client-secrets client_secret.json
"""
import argparse, json
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.force-ssl"]

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--client-secrets", required=True)
    args = p.parse_args()
    flow = InstalledAppFlow.from_client_secrets_file(args.client_secrets, SCOPES)
    creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")
    print("\n=== SAVE THESE AS GITHUB SECRETS ===")
    print("YT_CLIENT_ID=", creds.client_id)
    print("YT_CLIENT_SECRET=", creds.client_secret)
    print("YT_REFRESH_TOKEN=", creds.refresh_token)

if __name__ == "__main__":
    main()
