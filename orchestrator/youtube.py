"""YouTube Data API v3: OAuth, PRIVATE upload, captions, thumbnail, verification.

privacyStatus is hard-coded to "private". There is deliberately no code path that sets anything else."""
from __future__ import annotations

import time
from pathlib import Path

from .core import CREDENTIALS, Manifest, PipelineError, load_config, now_iso, read_json, retry, sha256, write_json

SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.force-ssl"]
CLIENT_SECRET = CREDENTIALS / "youtube_client_secret.json"
TOKEN = CREDENTIALS / "youtube_token.json"
PRIVACY = "private"


def credentials(interactive: bool = True):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow

    creds = None
    if TOKEN.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES)
    if creds and creds.valid:
        return creds
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    else:
        if not interactive:
            raise PipelineError("YouTube not authorised: run `python -m orchestrator auth` once (opens a browser)")
        flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRET), SCOPES)
        creds = flow.run_local_server(port=0, open_browser=True, prompt="consent",
                                      authorization_prompt_message="Opening browser for YouTube authorisation: {url}")
    TOKEN.write_text(creds.to_json(), encoding="utf-8")
    return creds


def service(interactive: bool = False):
    from googleapiclient.discovery import build
    return build("youtube", "v3", credentials=credentials(interactive), cache_discovery=False)


def whoami() -> dict:
    yt = service()
    r = yt.channels().list(part="snippet,status", mine=True).execute()
    items = r.get("items", [])
    if not items:
        raise PipelineError("authorised account has no YouTube channel")
    ch = items[0]
    return {"channel_id": ch["id"], "title": ch["snippet"]["title"], "custom_url": ch["snippet"].get("customUrl"),
            "long_uploads": ch.get("status", {}).get("longUploadsStatus")}


def check_channel() -> dict:
    """The authorised channel must be the one named in config (youtube.expected_channel_id/title)."""
    cfg = load_config()["youtube"]
    me = whoami()
    if cfg.get("expected_channel_id") and me["channel_id"] != cfg["expected_channel_id"]:
        raise PipelineError(f"authorised channel {me['title']} ({me['channel_id']}) is not the expected "
                            f"{cfg.get('expected_channel_title')} ({cfg['expected_channel_id']}); upload refused")
    if cfg.get("expected_channel_title") and me["title"] != cfg["expected_channel_title"]:
        raise PipelineError(f"authorised channel title '{me['title']}' != expected '{cfg['expected_channel_title']}'")
    return me


def _gate(m: Manifest) -> Path:
    """Refuse to upload anything incomplete or unchecked."""
    final = m.dir / "render" / "final.mp4"
    must = ["research", "script", "storyboard", "visuals", "narration", "compose", "render", "mix", "thumbnail", "metadata",
            "qc", "visual_review"]
    if m.data["stages"].get("visuals", {}).get("status") != "done":
        raise PipelineError("visuals stage is not done (Magic Hour assets missing); upload refused")
    m.require(*must)
    qc = read_json(m.dir / "reports" / "qc_report.json")
    vr = read_json(m.dir / "reports" / "visual_review.json")
    digest = sha256(final)
    if not qc.get("passed"):
        raise PipelineError("QC report did not pass; upload refused")
    if not vr.get("passed"):
        raise PipelineError("visual review did not pass; upload refused")
    if qc.get("sha256") != digest or vr.get("sha256") != digest:
        raise PipelineError("final.mp4 changed after QC/visual review; re-run qc and review")
    return final


def upload(m: Manifest) -> dict:
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    existing = m.data.get("youtube", {})
    if existing.get("video_id") and existing.get("sha256") == sha256(m.dir / "render" / "final.mp4"):
        print(f"already uploaded as {existing['video_id']}; skipping re-upload")
        return existing
    final = _gate(m)
    channel = check_channel()
    m.log(f"upload channel verified: {channel['title']} ({channel['channel_id']})")
    cfg = load_config()["youtube"]
    meta = read_json(m.dir / "metadata" / "metadata.json")
    yt = service()
    body = {
        "snippet": {
            "title": meta["title"], "description": meta["description"], "tags": meta.get("tags", []),
            "categoryId": cfg["category_id"], "defaultLanguage": cfg["default_language"],
            "defaultAudioLanguage": cfg["default_language"],
        },
        "status": {
            "privacyStatus": PRIVACY,
            "selfDeclaredMadeForKids": bool(cfg["made_for_kids"]),
            "containsSyntheticMedia": bool(cfg.get("contains_synthetic_media", True)),
            "embeddable": True,
        },
    }
    media = MediaFileUpload(str(final), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media, notifySubscribers=False)
    resp, errors = None, 0
    while resp is None:
        try:
            status, resp = req.next_chunk()
            if status:
                print(f"upload {status.progress() * 100:.0f}%", flush=True)
        except HttpError as e:
            if e.resp.status in (500, 502, 503, 504) and errors < 6:
                errors += 1
                time.sleep(2 ** errors)
                continue
            raise
        except (ConnectionError, TimeoutError, OSError):
            if errors < 6:
                errors += 1
                time.sleep(2 ** errors)
                continue
            raise
    vid = resp["id"]
    rec = {"video_id": vid, "url": f"https://youtu.be/{vid}", "studio_url": f"https://studio.youtube.com/video/{vid}/edit",
           "uploaded_at": now_iso(), "sha256": sha256(final), "requested_privacy": PRIVACY, "extras": {}}
    m.data["youtube"] = rec
    m.save()

    # captions (non-fatal extras are recorded, never hidden)
    srt = m.dir / "captions" / "captions.en.srt"
    if cfg.get("upload_captions") and srt.exists():
        try:
            retry(lambda: yt.captions().insert(
                part="snippet", body={"snippet": {"videoId": vid, "language": "en", "name": "English", "isDraft": False}},
                media_body=MediaFileUpload(str(srt), mimetype="application/octet-stream")).execute(), 3, "captions upload")
            rec["extras"]["captions"] = "uploaded"
        except Exception as e:  # noqa: BLE001
            rec["extras"]["captions"] = f"FAILED: {str(e)[:300]}"
    th = m.dir / "thumbnail" / "thumbnail.jpg"
    try:
        retry(lambda: yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(th), mimetype="image/jpeg")).execute(),
              3, "thumbnail upload")
        rec["extras"]["thumbnail"] = "uploaded"
    except Exception as e:  # noqa: BLE001
        rec["extras"]["thumbnail"] = f"FAILED (custom thumbnails need a phone-verified channel): {str(e)[:300]}"
    m.data["youtube"] = rec
    m.save()
    return rec


def verify(m: Manifest, wait_s: int = 120) -> dict:
    rec = m.data.get("youtube", {})
    vid = rec.get("video_id")
    if not vid:
        raise PipelineError("no uploaded video id in manifest")
    yt = service()
    deadline = time.time() + wait_s
    while True:
        r = yt.videos().list(part="status,snippet,processingDetails,contentDetails", id=vid).execute()
        items = r.get("items", [])
        if not items:
            raise PipelineError(f"YouTube does not return video {vid}")
        st = items[0]["status"]
        if st.get("privacyStatus") != PRIVACY:
            # never leave it public/unlisted: force private, then fail loudly
            yt.videos().update(part="status", body={"id": vid, "status": {"privacyStatus": PRIVACY,
                               "selfDeclaredMadeForKids": False}}).execute()
            raise PipelineError(f"video {vid} was '{st.get('privacyStatus')}'; forced to private. Investigate.")
        up = st.get("uploadStatus")
        if up in ("rejected", "failed", "deleted"):
            raise PipelineError(f"YouTube upload status: {up} {st.get('rejectionReason') or st.get('failureReason')}")
        if up in ("processed", "uploaded") and (up == "processed" or time.time() > deadline):
            break
        time.sleep(10)
    exp = load_config()["youtube"].get("expected_channel_id")
    if exp and items[0]["snippet"].get("channelId") != exp:
        raise PipelineError(f"video {vid} belongs to channel {items[0]['snippet'].get('channelId')}, expected {exp}")
    v = {"verified_at": now_iso(), "video_id": vid, "privacyStatus": st["privacyStatus"], "uploadStatus": up,
         "url": f"https://youtu.be/{vid}", "studio_url": f"https://studio.youtube.com/video/{vid}/edit",
         "channel_id": items[0]["snippet"].get("channelId"), "channel_title": items[0]["snippet"].get("channelTitle"),
         "title": items[0]["snippet"]["title"], "duration": items[0].get("contentDetails", {}).get("duration"),
         "processing": items[0].get("processingDetails", {}).get("processingStatus")}
    write_json(m.dir / "reports" / "youtube_verification.json", v)
    rec["verification"] = v
    m.data["youtube"] = rec
    m.save()
    return v
