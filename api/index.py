"""Vercel Python Serverless Function entrypoint.

Vercel 의 `@vercel/python` 런타임은 이 파일의 WSGI `app` 을 그대로 호출한다.
로컬에서는 `python3 app.py` 로 실행한다.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app import app  # noqa: E402,F401
