"""BrandLens — 공용 헬퍼 (언어/정수 파싱, 카테고리 키 검증, 이름 추출, 예시 카테고리 목록)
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

from concurrent.futures import ThreadPoolExecutor
import time


APP_DIR = os.path.dirname(os.path.abspath(__file__))
PUBLIC_DIR = os.path.join(APP_DIR, "public")
LANGS = ("ko", "en")


CATEGORY_KEY_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,80}$")


MAX_COMPETITORS = 3


def _lang(args) -> str:
    lang = (args.get("language") or args.get("lang") or "ko").lower()
    return lang if lang in LANGS else "ko"


def _int(v, default, lo, hi):
    try:
        n = int(v)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, n))


def _q(value: str) -> str:
    """URL 경로 세그먼트 인코딩 (슬래시·상위 경로 차단)."""
    value = str(value or "").strip()
    if not value or len(value) > 140 or "/" in value or "\\" in value or ".." in value:
        raise ApiError(400, "VALIDATION_ERROR", "잘못된 식별자입니다.")
    return quote(value, safe="")


def _cat_key(key) -> str:
    key = str(key or "").strip()
    if not CATEGORY_KEY_RE.match(key):
        raise ApiError(400, "VALIDATION_ERROR", "잘못된 카테고리 키입니다.")
    return key


def _name(obj: dict, lang: str) -> str:
    if not obj:
        return ""
    return obj.get("name_ko") if lang == "ko" else (obj.get("name_en") or obj.get("name_ko"))


def _entity_name(entity: dict, lang: str) -> str:
    return entity.get("name") or entity.get("slug") or ""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _optional_future(fut):
    """선택적 호출: 401/403/429 은 그대로 올리고, 나머지 오류는 None 으로 저하."""
    try:
        return fut.result()
    except ApiError as e:
        if e.status in (401, 403, 429):
            raise
        return None


PRESET_CATEGORY_KEYS = [
    "products-food-coffee",
    "products-beauty-skincare",
    "products-home-appliances-major",
    "services-fitness-gyms",
    "services-financial-creditcards",
    "products-fashion-activewear",
    "services-beauty-hair",
    "products-baby-diapering",
]


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    print(f"BrandLens running on http://127.0.0.1:{port} (GenRank API key configured: {bool(_api_key())})")
    app.run(host="127.0.0.1", port=port, debug=False)
