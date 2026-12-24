"""왜 우리만 빠졌지? — AI 답변 역추적기 · GenRank.com API v2 클라이언트 (서버 전용).
모든 GenRank.com 호출은 이 파일의 genrank_get() 하나를 지난다:
    GET {GENRANK_BASE}/{path}   (GENRANK_BASE = https://www.genrank.com/api/v2)
    Authorization: Bearer <GENRANK_API_KEY 환경변수>
ETag(If-None-Match) + TTL 메모리 캐시, 429/5xx 시 만료 캐시로 저하(stale-if-error),
latest_week()는 /runs?language=ko 로 최신 완료 측정 주를 읽어 새 주에 갱신한다.
"""
from __future__ import annotations

import copy
import html
import json
import math
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone, timedelta
from urllib.parse import quote, urlencode

import requests

import threading
import time
from datetime import date, datetime, timezone, timedelta
from urllib.parse import urlencode

import requests

try:  # 할당량 소진·장애 시 마지막 성공 응답(stale-if-error) 폴백 — 실시간 호출이 성공하면 쓰이지 않는다
    from snapshot_cache import snapshot_get as _snapshot_get
except Exception:  # pragma: no cover
    def _snapshot_get(ckey):
        return None


GENRANK_BASE = os.environ.get("GENRANK_API_BASE", "https://www.genrank.com/api/v2").rstrip("/")


CACHE_TTL = int(os.environ.get("GENRANK_CACHE_TTL", "1800"))          # 일반 응답 캐시 (초)


CACHE_TTL_LONG = int(os.environ.get("GENRANK_CACHE_TTL_LONG", "21600"))  # 카테고리 목록 등 (초)


UPSTREAM_TIMEOUT = float(os.environ.get("GENRANK_TIMEOUT", "15"))


SNAPSHOT_HITS = {"n": 0}  # 스냅샷 폴백으로 답한 횟수 (화면에 "지연 안내" 배너를 띄우기 위한 표시)


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, retry_after=None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.retry_after = retry_after


_cache_lock = threading.Lock()


_cache: dict[str, dict] = {}


def _api_key() -> str:
    # 키는 오직 서버 환경변수에서만 읽는다. 절대 반환/로깅하지 않는다.
    return (os.environ.get("GENRANK_API_KEY") or "").strip()


def _prune_cache_locked():
    now = time.time()
    for k in [k for k, v in _cache.items() if v["expires"] <= now]:
        _cache.pop(k, None)
    if len(_cache) > 700:
        # 오래된 것부터 절반 제거
        for k, _ in sorted(_cache.items(), key=lambda kv: kv[1]["expires"])[: len(_cache) // 2]:
            _cache.pop(k, None)


def _cache_store(key: str, data, etag, ttl: int):
    with _cache_lock:
        _cache[key] = {"expires": time.time() + ttl, "etag": etag, "data": data}
        if len(_cache) > 900:
            _prune_cache_locked()


def genrank_get(path: str, params=None, ttl: int | None = None):
    """GenRank API v2 GET. params 는 dict 또는 (key, value) 튜플 리스트."""
    key = _api_key()
    if not key:
        raise ApiError(
            503,
            "SERVER_KEY_MISSING",
            "서버에 GENRANK_API_KEY 환경변수가 설정되어 있지 않습니다. 서버 환경변수에 API 키를 넣고 다시 시작하세요.",
        )
    if isinstance(params, dict):
        pairs = [(k, v) for k, v in params.items() if v is not None]
    else:
        pairs = [(k, v) for k, v in (params or []) if v is not None]
    ckey = path + "?" + urlencode(pairs)
    now = time.time()
    with _cache_lock:
        cached = _cache.get(ckey)
    if cached and cached["expires"] > now:
        return cached["data"]

    headers = {
        "Authorization": f"Bearer {key}",
        "Accept": "application/json",
        "User-Agent": "WhyLeftOut/1.0 (GenRank.com contest dev track)",
    }
    if cached and cached.get("etag"):
        headers["If-None-Match"] = cached["etag"]

    try:
        resp = requests.get(f"{GENRANK_BASE}/{path}", params=pairs, headers=headers, timeout=UPSTREAM_TIMEOUT)
    except requests.RequestException as exc:
        if cached:
            return cached["data"]
        snap = _snapshot_get(ckey)
        if snap is not None:
            SNAPSHOT_HITS["n"] += 1
            return snap  # 마지막 성공 스냅샷으로 저하
        raise ApiError(502, "UPSTREAM_UNREACHABLE", f"GenRank.com API에 연결하지 못했습니다 ({type(exc).__name__}).")

    if resp.status_code == 304 and cached:
        with _cache_lock:
            cached["expires"] = time.time() + (ttl or CACHE_TTL)
        return cached["data"]

    if resp.status_code == 200:
        try:
            data = resp.json()
        except ValueError:
            raise ApiError(502, "BAD_UPSTREAM", "GenRank.com 응답을 해석하지 못했습니다.")
        _cache_store(ckey, data, resp.headers.get("ETag"), ttl or CACHE_TTL)
        return data

    # 오류 응답
    code, message, retry = None, None, None
    try:
        body = resp.json()
        code = body.get("code")
        message = body.get("error")
        retry = body.get("retry_after_seconds")
    except ValueError:
        pass
    if resp.status_code in (301, 302):  # 안전장치 (requests가 보통 자동 추적)
        if cached:
            return cached["data"]
    if resp.status_code in (500, 502, 503, 504):
        if cached:
            return cached["data"]  # 마지막 성공 응답으로 완만하게 저하
        snap = _snapshot_get(ckey)
        if snap is not None:
            SNAPSHOT_HITS["n"] += 1
            return snap
    if resp.status_code == 429:
        if cached:
            return cached["data"]  # 한도 초과 시 마지막 성공 응답(만료된 캐시라도)으로 저하
        snap = _snapshot_get(ckey)
        if snap is not None:
            SNAPSHOT_HITS["n"] += 1
            return snap
    if retry is None:
        hdr = resp.headers.get("Retry-After")
        if hdr and hdr.isdigit():
            retry = int(hdr)
    code = code or "UPSTREAM_ERROR"
    message = message or f"GenRank.com API 오류 (HTTP {resp.status_code})"
    raise ApiError(resp.status_code, code, message, retry)


KST = timezone(timedelta(hours=9))


def _week_label(week_start, lang="ko") -> str:
    try:
        d = date.fromisoformat(str(week_start)[:10])
    except Exception:
        return str(week_start or "")
    if lang == "en":
        return f"Week of {d.strftime('%b')} {d.day}, {d.year}"
    return f"{d.year}년 {d.month}월 {d.day}일 주"


def _to_kst_str(iso):
    if not iso:
        return None
    try:
        dt = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(KST).strftime("%Y-%m-%d %H:%M KST")
    except Exception:
        return None


_week_cache: dict = {}


_week_cache_at: dict = {}


def pick_week(data: dict, lang="ko"):
    """ /runs 응답(dict)에서 최신 '완료' 주간 측정 주를 고른다 — 저장 응답에도 같은 규칙을 쓴다."""
    runs = (data or {}).get("runs") or []
    completed = [r for r in runs if r.get("scope") == "national" and r.get("status") == "completed" and r.get("week_start")]
    completed.sort(key=lambda r: r.get("week_start") or "", reverse=True)
    running = next((r for r in runs if r.get("status") == "running"), None)
    latest = completed[0] if completed else None
    if not latest:
        return None
    ws = latest["week_start"][:10]
    d = date.fromisoformat(ws)
    label = _week_label(ws, lang)
    return {
        "week_start": ws,
        "week_end": (d + timedelta(days=6)).isoformat(),
        "status": "completed",
        "status_label": "완료" if lang == "ko" else "completed",
        "label": label,
        "label_full": label + (" · 완료" if lang == "ko" else " · completed"),
        "completed_at": latest.get("completed_at"),
        "completed_at_kst": _to_kst_str(latest.get("completed_at")),
        "questions_total": latest.get("questions_total"),
        "questions_completed": latest.get("questions_completed"),
        "running": bool(running),
        "methodology_version": ((data or {}).get("meta") or {}).get("methodology_version"),
        "source_url": "https://www.genrank.com/api/v2/runs?language=" + lang,
    }


def latest_week(lang="ko") -> dict:
    """GenRank.com /runs?language=ko 에서 최신 '완료' 주간 측정 주를 가져온다."""
    now = time.time()
    if _week_cache.get(lang) and now - _week_cache_at.get(lang, 0) < 300:
        return _week_cache[lang]
    info = None
    try:
        data = genrank_get("runs", {"language": lang, "weeks": 8}, ttl=300)
        try:  # 새 주를 실제 응답으로 받았으면 메모리 스냅샷도 그 주로 갱신한다(새 주 자동 갱신)
            from snapshot_cache import remember as _remember
            _remember("runs?" + urlencode({"language": lang, "weeks": 8}), data)
        except Exception:
            pass
        info = pick_week(data, lang)
        if info is None:
            info = None
        runs = []
    except ApiError:
        info = None
    if not info:
        today = datetime.now(KST).date()
        ws_date = today - timedelta(days=(today.weekday() + 1) % 7)
        ws = ws_date.isoformat()
        label = _week_label(ws, lang)
        info = {
            "week_start": ws, "week_end": (ws_date + timedelta(days=6)).isoformat(),
            "status": "unknown", "status_label": "확인 중" if lang == "ko" else "checking",
            "label": label, "label_full": label + (" · 확인 중" if lang == "ko" else " · checking"),
            "completed_at": None, "completed_at_kst": None, "questions_total": None,
            "questions_completed": None, "running": False, "methodology_version": None,
            "source_url": "https://www.genrank.com/api/v2/runs?language=" + lang,
        }
    _week_cache[lang] = info
    _week_cache_at[lang] = now
    return info


def completed_weeks(lang="ko", n: int = 6) -> list[str]:
    """완료된 주간 측정 주(week_start) 목록, 최신순. /runs?language=ko 응답에서 읽는다(주간 변동 비교용)."""
    try:
        data = genrank_get("runs", {"language": lang, "weeks": 8}, ttl=300)
        runs = data.get("runs") or []
        ws = sorted({r.get("week_start") for r in runs
                     if r.get("scope") == "national" and r.get("status") == "completed" and r.get("week_start")}, reverse=True)
        if ws:
            return ws[:n]
    except ApiError:
        pass
    return [latest_week(lang).get("week_start")]
