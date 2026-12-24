"""GenRank.com API v2 마지막 성공 스냅샷 폴백 (stale-if-error, 서버 전용).

genrank_get() 이 업스트림 오류(429 할당량 소진·5xx·연결 실패)를 만났을 때
같은 캐시 키(path?query)의 마지막 성공 응답이 있으면 그것을 돌려준다.
실시간 호출이 200/304 로 성공하면 이 모듈은 관여하지 않는다.
"""
from __future__ import annotations

import copy
import threading

_lock = threading.Lock()
_data = None
_overrides: dict = {}  # 새 측정 주를 GenRank.com 에서 다시 읽어 "저장 응답"을 이 프로세스 안에서 갱신한 것


def remember(ckey: str, doc):
    """새 주를 다시 읽은 응답을 메모리 스냅샷으로 갱신한다(새 주 자동 갱신 — glass_engine.refresh_now / state())."""
    if doc is None:
        return
    with _lock:
        _overrides[ckey] = copy.deepcopy(doc)


def overrides_count() -> int:
    return len(_overrides)


def _load() -> dict:
    global _data
    if _data is None:
        with _lock:
            if _data is None:
                try:
                    from snapshot_data import load
                    _data = load()
                except Exception:
                    _data = {}
    return _data


def snapshot_get(ckey: str):
    """ckey(path?query)에 해당하는 마지막 성공 응답(dict) 또는 None.
    이번 프로세스에서 새 주를 다시 읽어 갱신한 응답(_overrides)이 있으면 그것을 먼저 돌려준다."""
    v = _overrides.get(ckey)
    if v is not None:
        return copy.deepcopy(v)
    d = _load()
    v = d.get(ckey)
    if v is None and "language=en" in ckey:
        v = d.get(ckey.replace("language=en", "language=ko"))
    if v is None and "language=ko" in ckey:
        v = d.get(ckey.replace("language=ko", "language=en"))
    return copy.deepcopy(v) if v is not None else None
