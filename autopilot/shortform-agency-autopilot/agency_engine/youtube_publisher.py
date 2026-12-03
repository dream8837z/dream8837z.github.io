"""YouTube Data API v3 Auto-Publisher for Shortform Agency Autopilot (reuses existing OAuth2 .env)."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List

from agency_engine.config import BASE_DIR, AgencyConfig

KST = timezone(timedelta(hours=9))
OAUTH_TOKEN_URL = "https://oauth2.googleapis.com/token"
YOUTUBE_UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"
YOUTUBE_COMMENT_URL = "https://www.googleapis.com/youtube/v3/commentThreads?part=snippet"
YOUTUBE_CHANNELS_URL = "https://www.googleapis.com/youtube/v3/channels?part=contentDetails&mine=true"
YOUTUBE_PLAYLIST_ITEMS_URL = "https://www.googleapis.com/youtube/v3/playlistItems?part=snippet&maxResults=50&playlistId="
SHARED_ENV_PATH = BASE_DIR.parent / "youtube-shorts-autopilot" / ".env"
REF_REPO = "dream8837z.github.io"
_SECRET_PATTERNS = (re.compile(r"ya29\.[\w.-]+"), re.compile(r"1//[\w.-]+"), re.compile(r"Bearer\s+[\w.-]+"))


class NeedsReauth(RuntimeError):
    """Credential expired/revoked (invalid_grant) or missing scope (insufficient_scope)."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class LookupFailed(RuntimeError):
    """Pre-upload duplicate lookup failed or returned an unexpected schema (fail-closed)."""


def mask(text: Any, secrets: List[str] | None = None) -> str:
    """Remove tokens/secrets from any text that may reach logs, summaries or artifacts."""
    out = str(text)
    for sec in secrets or []:
        if sec and len(sec) >= 6:
            out = out.replace(sec, "***")
    for rx in _SECRET_PATTERNS:
        out = rx.sub("***", out)
    return out


def _http_error_reason(exc: urllib.error.HTTPError) -> str:
    try:
        body = exc.read().decode("utf-8", errors="ignore")
    except Exception:
        body = ""
    low = body.lower()
    if "invalid_grant" in low:
        return "invalid_grant"
    if exc.code == 403 and ("insufficientpermissions" in low or "insufficient" in low and "scope" in low or "access_token_scope_insufficient" in low):
        return "insufficient_scope"
    if exc.code == 401 and "invalid_token" in low:
        return "invalid_grant"
    return ""


def write_token_health(status: str, reason: str = "") -> Dict[str, str]:
    """token_health artifact payload: keys status, reason, ts only (plan 7.3)."""
    health = {"status": status, "reason": reason, "ts": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    out_dir = os.getenv("RUNNER_TEMP")
    if out_dir:
        try:
            Path(out_dir, "token_health.json").write_text(json.dumps(health), encoding="utf-8")
        except OSError:
            pass
    return health


def _load_env_file(path: Path) -> Dict[str, str]:
    env: Dict[str, str] = {}
    if not path.exists():
        return env
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def _get_youtube_creds() -> Dict[str, str]:
    merged = _load_env_file(SHARED_ENV_PATH)
    merged.update(_load_env_file(BASE_DIR / ".env"))
    for key in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"):
        if os.getenv(key):
            merged[key] = os.getenv(key, "")
    return {
        "client_id": merged.get("YOUTUBE_CLIENT_ID", "").strip(),
        "client_secret": merged.get("YOUTUBE_CLIENT_SECRET", "").strip(),
        "refresh_token": merged.get("YOUTUBE_REFRESH_TOKEN", "").strip(),
    }


def _refresh_access_token(creds: Dict[str, str]) -> str:
    body = urllib.parse.urlencode(
        {
            "client_id": creds["client_id"],
            "client_secret": creds["client_secret"],
            "refresh_token": creds["refresh_token"],
            "grant_type": "refresh_token",
        }
    ).encode("utf-8")
    req = urllib.request.Request(OAUTH_TOKEN_URL, data=body, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        reason = _http_error_reason(exc)
        if reason:
            raise NeedsReauth(reason) from None
        raise RuntimeError(f"OAuth2 token endpoint HTTP {exc.code}") from None
    token = data.get("access_token", "")
    if not token:
        raise RuntimeError("Empty OAuth2 access_token returned")
    return token


def _api_get(token: str, url: str) -> Dict[str, Any]:
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        reason = _http_error_reason(exc)
        if reason:
            raise NeedsReauth(reason) from None
        raise LookupFailed(f"HTTP {exc.code}") from None
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise LookupFailed(type(exc).__name__) from None


def ref_token(item: Dict[str, Any], day: str) -> str:
    slot = re.sub(r"[^A-Za-z0-9_-]", "", str(item.get("client_id") or item.get("slot") or "0"))[:40] or "0"
    return f"ref:{REF_REPO}-{day}-{slot}"


def todays_ref_tokens(token: str, now: datetime | None = None) -> set:
    """Plan 7.4: channels.list(mine) -> uploads playlist -> today's (KST) items' ref tokens.

    Raises LookupFailed on any failure or schema mismatch (caller uploads nothing), NeedsReauth on 403 scope.
    """
    today = (now or datetime.now(KST)).astimezone(KST).date()
    ch = _api_get(token, YOUTUBE_CHANNELS_URL)
    try:
        uploads = ch["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    except (KeyError, IndexError, TypeError):
        raise LookupFailed("channels schema") from None
    pl = _api_get(token, YOUTUBE_PLAYLIST_ITEMS_URL + urllib.parse.quote(str(uploads)))
    if not isinstance(pl.get("items"), list):
        raise LookupFailed("playlistItems schema")
    found = set()
    for it in pl["items"]:
        try:
            snip = it["snippet"]
            published = datetime.fromisoformat(str(snip["publishedAt"]).replace("Z", "+00:00"))
            desc = str(snip.get("description") or "")
        except (KeyError, TypeError, ValueError):
            raise LookupFailed("playlistItem schema") from None
        if published.astimezone(KST).date() == today:
            found.update(re.findall(r"ref:[\w.-]+-\d{8}-[\w-]+", desc))
    return found


def _upload_single_video(token: str, item: Dict[str, Any]) -> Dict[str, Any]:
    mp4_path = Path(item["mp4_path"])
    video_bytes = mp4_path.read_bytes()

    snippet_body = json.dumps(
        {
            "snippet": {
                "title": item["youtube_title"][:100],
                "description": (item["youtube_description"][:4900] + ("\n\n" + item["ref_token"] if item.get("ref_token") else "")),
                "tags": item.get("tags") or [item.get("client_name", "Shorts"), item.get("industry", "리뷰"), "Shorts"],
                "categoryId": str(item.get("category_id") or "22"),
                "defaultLanguage": "ko",
                "defaultAudioLanguage": "ko",
            },
            "status": {
                "privacyStatus": item.get("privacy_status", "public"),
                "selfDeclaredMadeForKids": False,
            },
        },
        ensure_ascii=False,
    ).encode("utf-8")

    init_req = urllib.request.Request(
        YOUTUBE_UPLOAD_URL,
        data=snippet_body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Length": str(len(video_bytes)),
            "X-Upload-Content-Type": "video/mp4",
        },
        method="POST",
    )
    with urllib.request.urlopen(init_req, timeout=30) as init_resp:
        upload_url = init_resp.headers.get("Location", "")
    if not upload_url:
        raise RuntimeError("Missing YouTube resumable upload Location header")

    put_req = urllib.request.Request(
        upload_url,
        data=video_bytes,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "video/mp4",
            "Content-Length": str(len(video_bytes)),
        },
        method="PUT",
    )
    with urllib.request.urlopen(put_req, timeout=180) as put_resp:
        uploaded = json.loads(put_resp.read().decode("utf-8"))

    video_id = uploaded.get("id", "")
    comment_ok = False
    if video_id and item.get("pinned_comment"):
        try:
            c_body = json.dumps(
                {
                    "snippet": {
                        "videoId": video_id,
                        "topLevelComment": {"snippet": {"textOriginal": item["pinned_comment"]}},
                    }
                },
                ensure_ascii=False,
            ).encode("utf-8")
            c_req = urllib.request.Request(
                YOUTUBE_COMMENT_URL,
                data=c_body,
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(c_req, timeout=15):
                comment_ok = True
        except Exception:
            comment_ok = False

    return {
        "client_id": item["client_id"],
        "status": "UPLOADED",
        "video_id": video_id,
        "shorts_url": f"https://www.youtube.com/shorts/{video_id}" if video_id else "",
        "comment_posted": comment_ok,
        "uploaded_at_kst": datetime.now(KST).isoformat(timespec="seconds"),
    }


def publish_latest_queue(
    max_uploads: int = 1,
    dry_run: bool = False,
    config: AgencyConfig | None = None,
) -> Dict[str, Any]:
    cfg = config or AgencyConfig()
    q_dir = cfg.output_dir / "publish_queue"
    q_files = sorted(q_dir.glob("*_youtube_shorts_queue.json"))
    if not q_files:
        return {"ok": False, "error": "No publish queue found"}

    q_path = q_files[-1]
    items: List[Dict[str, Any]] = json.loads(q_path.read_text(encoding="utf-8"))
    creds = _get_youtube_creds()
    creds_ready = all(bool(creds[k]) for k in ("client_id", "client_secret", "refresh_token"))

    results: List[Dict[str, Any]] = []
    ok = True
    error_msg = ""
    action_required = ""
    reauth_reason = ""
    health_status = "skipped"

    if dry_run or not creds_ready:
        mode = "DRY_RUN" if dry_run else "AWAITING_OAUTH"
        for item in items[:max_uploads]:
            results.append(
                {
                    "client_id": item["client_id"],
                    "status": "DRY_RUN_VERIFIED" if dry_run else "AWAITING_OAUTH_TOKEN",
                    "mp4_exists": Path(item["mp4_path"]).exists(),
                    "title": item["youtube_title"],
                    "funnel_utm_url": item["funnel_utm_url"],
                }
            )
    else:
        secrets = [creds["client_secret"], creds["refresh_token"]]
        try:
            token = _refresh_access_token(creds)
            secrets.append(token)
            existing = todays_ref_tokens(token)
        except NeedsReauth as exc:
            ok = False
            mode = "NEEDS_REAUTH"
            reauth_reason = exc.reason
            error_msg = f"needs_reauth: {exc.reason}"
            action_required = "Re-issue the YouTube OAuth refresh token (see runbook) and update the repository secret"
        except LookupFailed as exc:
            ok = False
            mode = "LOOKUP_FAILED"
            health_status = "unknown"
            error_msg = mask(f"duplicate lookup failed ({exc}); uploaded nothing", secrets)
        except Exception as exc:  # noqa: BLE001 - transient (5xx/timeout): unknown, never ok
            ok = False
            mode = "OAUTH_REFRESH_FAILED"
            health_status = "unknown"
            error_msg = mask(exc, secrets)
        else:
            mode = "LIVE_UPLOAD"
            health_status = "ok"
            uploaded_count = 0
            day = datetime.now(KST).strftime("%Y%m%d")
            for item in items:
                if item.get("upload_status") == "UPLOADED" or uploaded_count >= max_uploads:
                    continue
                item["ref_token"] = ref_token(item, day)
                if item["ref_token"] in existing:
                    item["upload_status"] = "UPLOADED"
                    results.append({"client_id": item.get("client_id", ""), "status": "SKIPPED_DUPLICATE"})
                    continue
                try:
                    res = _upload_single_video(token, item)
                    item["upload_status"] = "UPLOADED"
                    item["shorts_url"] = res["shorts_url"]
                    results.append(res)
                    uploaded_count += 1
                except urllib.error.HTTPError as exc:
                    reason = _http_error_reason(exc)
                    ok = False
                    if reason:
                        mode, reauth_reason = "NEEDS_REAUTH", reason
                        error_msg = f"needs_reauth: {reason}"
                    else:
                        error_msg = f"upload HTTP {exc.code}"
                    results.append({"client_id": item.get("client_id", ""), "status": "UPLOAD_FAILED", "error": error_msg})
                    break
                except Exception as exc:  # noqa: BLE001
                    ok = False
                    error_msg = mask(exc, secrets)
                    results.append({"client_id": item.get("client_id", ""), "status": "UPLOAD_FAILED", "error": error_msg})
            q_path.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")

    summary: Dict[str, Any] = {
        "ok": ok,
        "creds_ready": creds_ready,
        "mode": mode,
        "queue_file": str(q_path),
        "results": results,
    }
    if error_msg:
        summary["error"] = error_msg
    if action_required:
        summary["action_required"] = action_required
    if reauth_reason:
        health = write_token_health("needs_reauth", reauth_reason)
    else:
        health = write_token_health(health_status if not dry_run else "skipped", "" if health_status == "ok" else mode.lower())
    summary["token_health"] = health

    log_path = q_dir / "last_publish_result.json"
    log_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description="Publish queued Shortform Agency reels to YouTube Shorts")
    p.add_argument("--max", type=int, default=1)
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    out = publish_latest_queue(max_uploads=a.max, dry_run=a.dry_run)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    # last stdout line = machine-readable status for the workflow report step (plan H-02)
    health = out.get("token_health") or {"status": "unknown", "reason": "no_queue"}
    if "token_health" not in out:
        health = write_token_health("unknown", "no_queue")
    print(json.dumps({"status": health["status"], "reason": health["reason"]}))
