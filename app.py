"""
왜 우리만 빠졌지? — AI 답변 역추적기 (Flask 진입점)
================================================================================
GenRank.com API v2 (https://www.genrank.com/api/v2)를 서버에서만 호출한다.
- API 클라이언트:            genrank_api.py  (genrank_get — 키는 GENRANK_API_KEY 환경변수에서만)
- 사건 계산 엔진:            trace_engine.py (질문별 원답 → 포함/누락·대신 추천 경쟁사·원인 출처·도메인 diff)
- 투고 가이드·초안·.md·.ics: trace_brief.py
- SSR 렌더링:                trace_render.py
- 페이지·SEO·API 핸들러:     trace_pages.py
- API 키는 서버 환경변수에서만 읽는다 (코드·저장소·화면에 키 없음).

로컬 실행:  GENRANK_API_KEY=... python3 app.py   (기본 http://127.0.0.1:8000)
Vercel 배포: api/index.py 가 이 파일의 Flask `app` 을 그대로 노출한다.
"""
from __future__ import annotations

import os

from flask import Flask, Response, jsonify, request, send_from_directory

from genrank_api import ApiError
from trace_pages import (
    api_health, api_trace, api_trace_ics, error_page, page_brand_path, page_category, page_home, page_how,
    page_trace_path, robots_txt, sitemap_xml,
)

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
    if request.path.startswith("/api/"):
        payload = {"error": err.message, "code": err.code}
        if err.retry_after is not None:
            payload["retry_after"] = err.retry_after
        resp = jsonify(payload)
        resp.status_code = err.status
        resp.headers["Cache-Control"] = "no-store"
        if err.retry_after is not None:
            resp.headers["Retry-After"] = str(err.retry_after)
        return resp
    return error_page(err)


@app.errorhandler(404)
def _handle_404(_err):
    if request.path.startswith("/api/"):
        return jsonify({"error": "알 수 없는 API 경로입니다.", "code": "NOT_FOUND"}), 404
    return page_home({})


@app.errorhandler(500)
def _handle_500(_err):
    if request.path.startswith("/api/"):
        return jsonify({"error": "서버 내부 오류가 발생했습니다.", "code": "INTERNAL_ERROR"}), 500
    return error_page(ApiError(500, "INTERNAL_ERROR", "서버 내부 오류가 발생했습니다."))


API_ROUTES = {
    "trace": api_trace,
    "trace.ics": api_trace_ics,
    "health": api_health,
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
        if resp.mimetype in ("text/calendar", "text/markdown"):
            pass  # 파일 응답 헤더는 핸들러가 지정
        elif name == "health":
            resp.headers["Cache-Control"] = "no-store"
        elif status == 200:
            # Vercel CDN 캐시로 업스트림 호출(한도)을 아끼고 새 주 반영은 30분 내로
            resp.headers["Cache-Control"] = "public, max-age=0, s-maxage=1800, stale-while-revalidate=86400"
        else:
            resp.headers["Cache-Control"] = "no-store"
    return resp, status


def _dispatch_page(page: str):
    """Vercel rewrite 가 넘겨준 __page 파라미터 처리 (경로형 페이지 포함)."""
    if page == "how":
        return page_how(request.args)
    if page == "robots":
        return robots_txt()
    if page == "sitemap":
        return sitemap_xml()
    if page == "trace":
        return page_trace_path((request.args.get("__q") or "").strip(), (request.args.get("__brand") or "").strip())
    if page == "brand":
        return page_brand_path((request.args.get("__brand") or "").strip())
    if page == "category":
        return page_category((request.args.get("__key") or "").strip())
    return page_home(request.args)


def _serve_public(path: str):
    full = os.path.normpath(os.path.join(PUBLIC_DIR, path))
    if full.startswith(PUBLIC_DIR + os.sep) and os.path.isfile(full):
        return send_from_directory(PUBLIC_DIR, path, max_age=300)
    if "." in os.path.basename(path):
        return jsonify({"error": "파일을 찾을 수 없습니다.", "code": "NOT_FOUND"}), 404
    return page_home(request.args)


@app.route("/api/<name>", methods=["GET"])
def api_route(name):
    # Vercel rewrite 가 요청 경로를 /api/index.py 로 바꿔 전달하므로
    # 원래 엔드포인트 이름은 vercel.json 의 rewrite 가 붙여 주는 __ep 쿼리로 받는다.
    if name in ("index.py", "index"):
        ep = (request.args.get("__ep") or "").strip()
        if ep in API_ROUTES:
            return _dispatch_api(ep)
        return _dispatch_page((request.args.get("__page") or "").strip())
    return _dispatch_api(name)


@app.route("/robots.txt", methods=["GET"])
def robots_route():
    return robots_txt()


@app.route("/sitemap.xml", methods=["GET"])
def sitemap_route():
    return sitemap_xml()


@app.route("/how", methods=["GET"])
def how_route():
    return page_how(request.args)


@app.route("/q/<slug>", methods=["GET"])
def q_page_route(slug):
    return page_trace_path(slug)


@app.route("/q/<slug>/<brand>", methods=["GET"])
def q_brand_page_route(slug, brand):
    return page_trace_path(slug, brand)


@app.route("/brand/<brand>", methods=["GET"])
def brand_page_route(brand):
    return page_brand_path(brand)


@app.route("/category/<key>", methods=["GET"])
def category_page_route(key):
    return page_category(key)


@app.route("/", defaults={"path": ""}, methods=["GET"])
@app.route("/<path:path>", methods=["GET"])
def catch_all(path):
    if path in ("api/index.py", "api/index"):
        ep = (request.args.get("__ep") or "").strip()
        if ep in API_ROUTES:
            return _dispatch_api(ep)
        return _dispatch_page((request.args.get("__page") or "").strip())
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
        return page_home(request.args)
    if path == "how":
        return page_how(request.args)
    segs = path.strip("/").split("/")
    if len(segs) == 2 and segs[0] == "q":
        return page_trace_path(segs[1])
    if len(segs) == 3 and segs[0] == "q":
        return page_trace_path(segs[1], segs[2])
    if len(segs) == 2 and segs[0] == "brand":
        return page_brand_path(segs[1])
    if len(segs) == 2 and segs[0] == "category":
        return page_category(segs[1])
    if "/" not in path and "." not in path:
        return page_home(request.args)
    return _serve_public(path)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    print(f"why-left-out running on http://127.0.0.1:{port} (GenRank API key configured: {bool(os.environ.get('GENRANK_API_KEY'))})")
    app.run(host="127.0.0.1", port=port, debug=False)
