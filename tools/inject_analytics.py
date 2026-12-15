#!/usr/bin/env python3
"""Cloudflare Web Analytics 비콘을 index.html 에 넣는다(재실행해도 안전).

사용:
    python3 tools/inject_analytics.py <beacon-token>
사이트 등록: Cloudflare 대시보드 → Analytics & Logs → Web Analytics → 사이트 추가(JS Snippet).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "index.html"
MARKER = "<!-- Cloudflare Web Analytics: 사이트 등록 후 tools/inject_analytics.py 로 비콘을 넣는다 -->"
BEACON_RE = re.compile(r"<!-- Cloudflare Web Analytics -->.*?<!-- End Cloudflare Web Analytics -->\n?", re.S)


def build(token: str) -> str:
    return (
        "<!-- Cloudflare Web Analytics -->"
        "<script type='module' src='https://static.cloudflareinsights.com/beacon.min.js' "
        f"data-cf-beacon='{{\"token\": \"{token}\"}}'></script>"
        "<!-- End Cloudflare Web Analytics -->\n"
    )


def main() -> int:
    if len(sys.argv) != 2 or not re.fullmatch(r"[0-9a-f]{32}", sys.argv[1].strip()):
        print("사용: python3 tools/inject_analytics.py <32자리 hex 토큰>")
        return 2
    token = sys.argv[1].strip()
    html = INDEX.read_text(encoding="utf-8")
    beacon = build(token)

    if BEACON_RE.search(html):
        html = BEACON_RE.sub(beacon, html, count=1)
    elif MARKER in html:
        html = html.replace(MARKER, beacon.rstrip("\n"), 1)
    elif "</body>" in html:
        html = html.replace("</body>", beacon + "</body>", 1)
    else:
        print("index.html 에 </body> 가 없습니다.")
        return 1

    INDEX.write_text(html, encoding="utf-8")
    print("비콘 반영:", token)
    print("확인:", "static.cloudflareinsights.com" in INDEX.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
