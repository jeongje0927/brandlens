"""Vercel Python Serverless Function entrypoint.

Vercel 의 `@vercel/python` 런타임은 이 파일의 WSGI `app` 을 그대로 호출한다.
로컬에서는 `python3 app.py` 로 실행한다.

GenRank.com API v2 호출은 전부 genrank_api.py 의 genrank_get() 한 곳을 지난다:
    GENRANK_BASE = "https://www.genrank.com/api/v2"
    requests.get(f"{GENRANK_BASE}/{path}", headers={"Authorization": f"Bearer {GENRANK_API_KEY}"})
구조: app.py(라우팅) · genrank_api.py(API 클라이언트) · trace_engine.py(역추적 계산)
      · trace_brief.py(투고 가이드·초안·.md·.ics) · trace_render.py(SSR) · trace_pages.py(페이지·SEO·API)
      · public/styles.css·app.js(화면) · README.md(빠른 안내)
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app import app  # noqa: E402,F401
