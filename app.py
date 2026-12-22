"""
BrandLens — AI 검색 브랜드 진단 & 경쟁 인텔리전스 대시보드 (Flask 앱 진입점)
================================================================================
GenRank.com API v2 (https://www.genrank.com/api/v2) 를 서버에서만 호출한다.
- API 클라이언트(requests.get → GENRANK_BASE): genrank_api.py  (genrank_get)
- 진단 계산·JSON API(/api/*):                  diagnosis.py, scoring.py, workflow.py
- SSR 페이지(/, /brand/<slug>, /category/<key>, /question/<slug>, /regions, /robots.txt, /sitemap.xml):
                                               ssr_views.py (+ shell_template.py)
- API 키는 서버 환경변수 GENRANK_API_KEY 에서만 읽는다 (코드·저장소·화면에 키 없음).

로컬 실행:  GENRANK_API_KEY=... python3 app.py   (기본 http://127.0.0.1:8000)
Vercel 배포: api/index.py 가 이 파일의 Flask `app` 을 그대로 노출한다.
"""
from __future__ import annotations

import json
import os

from flask import Flask, Response, jsonify, request, send_from_directory
from genrank_api import (
    _api_key,
    ApiError,
)
from diagnosis import (
    api_brief, api_calendar, api_categories, api_category, api_diagnosis, api_health, api_home, api_models, api_network, api_presets, api_question, api_regions, api_search, api_trend, api_week,
)
from ssr_views import (
    _dispatch_page, _page_cache_headers, _robots_txt, _sitemap_response,
)
from allocator import api_allocate
from diff_tracer import api_diff, api_diff_ics


APP_DIR = os.path.dirname(os.path.abspath(__file__))


PUBLIC_DIR = os.path.join(APP_DIR, "public")


app = Flask(__name__, static_folder=None)
app.config["JSON_AS_ASCII"] = False
try:  # Flask 2.3+
    app.json.ensure_ascii = False
except Exception:  # pragma: no cover
    pass


@app.after_request
def _common_headers(resp: Response):
    # 검색 색인 허용 (Vercel 플랫폼이 붙이는 noindex 를 덮어쓰기 위한 2차 방어)
    resp.headers["X-Robots-Tag"] = "index, follow"
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return resp


@app.errorhandler(ApiError)
def _handle_api_error(err: ApiError):
    payload = {"error": err.message, "code": err.code}
    if err.retry_after is not None:
        payload["retry_after"] = err.retry_after
    resp = jsonify(payload)
    resp.status_code = err.status
    resp.headers["Cache-Control"] = "no-store"
    if err.retry_after is not None:
        resp.headers["Retry-After"] = str(err.retry_after)
    return resp


@app.errorhandler(404)
def _handle_404(_err):
    if request.path.startswith("/api/"):
        return jsonify({"error": "알 수 없는 API 경로입니다.", "code": "NOT_FOUND"}), 404
    try:
        return _dispatch_page("home")
    except Exception:
        return jsonify({"error": "페이지를 찾을 수 없습니다.", "code": "NOT_FOUND"}), 404


@app.errorhandler(500)
def _handle_500(_err):
    return jsonify({"error": "서버 내부 오류가 발생했습니다.", "code": "INTERNAL_ERROR"}), 500


def _sf_response(resp):
    return _page_cache_headers(resp)


API_ROUTES = {
    "health": api_health,
    "presets": api_presets,
    "categories": api_categories,
    "search": api_search,
    "diagnosis": api_diagnosis,
    "question": api_question,
    "network": api_network,
    "trend": api_trend,
    "category": api_category,
    "models": api_models,
    "week": api_week,
    "home": api_home,
    "regions": api_regions,
    "brief": api_brief,
    "calendar.ics": api_calendar,
    "allocate": api_allocate,
    "diff": api_diff,
    "diff.ics": api_diff_ics,
}


def _dispatch_api(name: str):
    fn = API_ROUTES.get(name)
    if fn is None:
        return jsonify({"error": "알 수 없는 API 엔드포인트입니다.", "code": "UNKNOWN_ENDPOINT"}), 404
    resp = fn(request.args)
    if isinstance(resp, tuple):
        resp, status = resp[0], resp[1]
    else:
        status = 200
    if hasattr(resp, "headers"):
        if hasattr(resp, "mimetype") and resp.mimetype in ("text/calendar", "text/markdown"):
            pass  # 파일 응답 헤더는 핸들러가 지정
        elif name == "health":
            resp.headers["Cache-Control"] = "no-store"
        elif status == 200:
            # Vercel CDN 캐시로 업스트림 호출(한도)을 아끼고 새 주 반영은 30분 내로
            resp.headers["Cache-Control"] = "public, max-age=0, s-maxage=1800, stale-while-revalidate=86400"
        else:
            resp.headers["Cache-Control"] = "no-store"
    return resp, status


def _try_page():
    """Vercel rewrite 가 넘겨준 __page 파라미터로 SSR 페이지를 디스패치."""
    page = (request.args.get("__page") or "").strip()
    if page:
        return _dispatch_page(page)
    return None


@app.route("/api/<name>", methods=["GET"])
def api_route(name):
    # Vercel rewrite 는 요청 경로를 함수 경로(/api/index.py)로 바꿔 전달하므로
    # 원래 엔드포인트 이름은 vercel.json 의 rewrite 가 붙여 주는 __ep 쿼리로 받는다.
    if name in ("index.py", "index"):
        ep = (request.args.get("__ep") or "").strip()
        if ep in API_ROUTES:
            return _dispatch_api(ep)
        pg = _try_page()
        if pg is not None:
            return pg
        return _dispatch_page("home")
    return _dispatch_api(name)


def _serve_public(path: str):
    full = os.path.normpath(os.path.join(PUBLIC_DIR, path))
    if full.startswith(PUBLIC_DIR + os.sep) and os.path.isfile(full):
        return send_from_directory(PUBLIC_DIR, path, max_age=300)
    if "." in os.path.basename(path):
        return jsonify({"error": "파일을 찾을 수 없습니다.", "code": "NOT_FOUND"}), 404
    return _dispatch_page("home")


@app.route("/robots.txt", methods=["GET"])
def robots_route():
    return _robots_txt()


@app.route("/sitemap.xml", methods=["GET"])
def sitemap_route():
    return _sitemap_response()


@app.route("/regions", methods=["GET"])
def regions_page_route():
    return _dispatch_page("regions")


@app.route("/findings", methods=["GET"])
def findings_page_route():
    return _dispatch_page("findings")


@app.route("/diff", methods=["GET"])
def diff_page_route():
    return _dispatch_page("diff")


@app.route("/brand/<path:ref>", methods=["GET"])
def brand_page_route(ref):
    return _dispatch_page("brand", ref)


@app.route("/category/<path:key>", methods=["GET"])
def category_page_route(key):
    return _dispatch_page("category", key)


@app.route("/question/<path:slug>", methods=["GET"])
def question_page_route(slug):
    return _dispatch_page("question", slug)


@app.route("/", defaults={"path": ""}, methods=["GET"])
@app.route("/<path:path>", methods=["GET"])
def catch_all(path):
    # Vercel rewrite 가 경로를 /api/index.py 로 바꿔 전달하는 경우까지 방어
    if path in ("api/index.py", "api/index"):
        ep = (request.args.get("__ep") or "").strip()
        if ep in API_ROUTES:
            return _dispatch_api(ep)
        pg = _try_page()
        if pg is not None:
            return pg
        return _dispatch_page("home")
    if path.startswith("api/index.py/"):
        rest = path[len("api/index.py/"):].strip("/")
        if rest.startswith("api/"):
            rest = rest[4:]
        head = rest.split("/")[0]
        if head in API_ROUTES:
            return _dispatch_api(head)
        return _serve_public(rest)
    if path.startswith("api/"):
        name = path[4:].strip("/")
        if name in API_ROUTES:
            return _dispatch_api(name)
        return jsonify({"error": "알 수 없는 API 경로입니다.", "code": "NOT_FOUND"}), 404
    if not path:
        return _dispatch_page("home")
    if path.startswith("brand/") and path.count("/") == 1:
        return _dispatch_page("brand")
    if path == "regions":
        return _dispatch_page("regions")
    if path == "findings":
        return _dispatch_page("findings")
    if path == "diff":
        return _dispatch_page("diff")
    if "/" not in path and "." not in path:
        return _dispatch_page("home")
    return _serve_public(path)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    print(f"BrandLens running on http://127.0.0.1:{port} (GenRank API key configured: {bool(_api_key())})")
    app.run(host="127.0.0.1", port=port, debug=False)
