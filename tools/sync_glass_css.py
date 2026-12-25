#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""public/glass.css → glass_css.py 동기화 (같은 내용의 파이썬 문자열)

    python3 tools/sync_glass_css.py

Vercel 서버리스 함수 번들에는 public/ 폴더가 포함되지 않아 함수가 요청 시점에
public/glass.css 를 읽을 수 없다. 그래서 glass_render.inline_css() 는 glass_css.CSS 를 쓰고,
이 스크립트가 원본 public/glass.css 를 glass_css.py 로 옮겨 둔다.
(일치 검사: python3 tools/design_audit.py)
"""
from __future__ import annotations

import os

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(HERE)
SRC = os.path.join(APP_DIR, "public", "glass.css")
DST = os.path.join(APP_DIR, "glass_css.py")

HEADER = '''# -*- coding: utf-8 -*-
"""어젯잔 꾸밈 규칙(CSS) — public/glass.css 와 같은 내용의 파이썬 문자열. (자동 생성: tools/sync_glass_css.py)

Vercel 서버리스 함수 번들에는 public/ 폴더가 포함되지 않는다(정적 파일로만 서빙).
그래서 glass_render.inline_css() 는 요청 시점에 파일을 읽지 않고 이 문자열을 첫 HTML <style> 안에 넣는다.
원본을 고칠 때는 public/glass.css 를 고치고 `python3 tools/sync_glass_css.py` 를 실행한다.
"""
CSS = """'''


def main() -> int:
    css = open(SRC, encoding="utf-8").read()
    if '"""' in css or css.endswith("\\"):
        raise SystemExit("glass.css 에 세 따옴표 또는 끝 백슬래시가 있어 그대로 넣을 수 없습니다")
    open(DST, "w", encoding="utf-8").write(HEADER + css + '"""\n')
    print(f"wrote {DST} ({len(css)} chars)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
