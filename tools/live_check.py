#!/usr/bin/env python3
"""배포 후 라이브 확인 — HTTP 200, 핵심 문구, 정적 파일, 애드센스/분석 설정.

사용:
    python3 tools/live_check.py [https://mosaic-box.pages.dev]
"""
from __future__ import annotations

import io
import json
import sys
import urllib.request

from PIL import Image

BASE = (sys.argv[1] if len(sys.argv) > 1 else "https://mosaic-box.pages.dev").rstrip("/")
UA = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36"

PAGES = [
    ("/", ["모자이크 공방", "사진은 서버로 전송되지 않습니다", "ca-pub-1889583966867923",
           "appfac.pages.dev", "원본 해상도로 저장", '"@type": "FAQPage"', "adsbygoogle"]),
    ("/privacy/", ["개인정보처리방침", "사진은 서비스로 전송되지 않습니다"]),
    ("/terms/", ["이용약관", "가리기 결과의 안전성"]),
    ("/ads.txt", ["google.com, pub-1889583966867923, DIRECT, f08c47fec0942fa0"]),
    ("/robots.txt", ["Sitemap: " + BASE + "/sitemap.xml", "Mediapartners-Google"]),
    ("/sitemap.xml", [BASE + "/", BASE + "/privacy/", BASE + "/terms/"]),
]

BINARIES = ["/og.png", "/sample.png"]


def get(path: str):
    req = urllib.request.Request(BASE + path, headers={"User-Agent": UA, "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, r.headers.get("content-type", ""), r.read()


def main() -> int:
    failed = 0
    for path, needles in PAGES:
        try:
            status, ctype, body = get(path)
            text = body.decode("utf-8", "replace")
            missing = [n for n in needles if n not in text]
            ok = status == 200 and not missing
            print(("PASS " if ok else "FAIL ") + f"{path} {status} {ctype} len={len(body)}"
                  + (f" 누락={missing}" if missing else ""))
            failed += 0 if ok else 1
        except Exception as e:  # noqa: BLE001
            print(f"FAIL {path} — {e}")
            failed += 1

    for path in BINARIES:
        try:
            status, ctype, body = get(path)
            im = Image.open(io.BytesIO(body))
            ok = status == 200 and "image" in ctype
            print(("PASS " if ok else "FAIL ") + f"{path} {status} {ctype} {im.size} {len(body)}B")
            failed += 0 if ok else 1
        except Exception as e:  # noqa: BLE001
            print(f"FAIL {path} — {e}")
            failed += 1

    # 비콘은 사이트 등록 후에만 있어야 한다(없으면 배포 태스크에서 주입 안내)
    try:
        status, _, body = get("/")
        html = body.decode("utf-8", "replace")
        has_beacon = "static.cloudflareinsights.com" in html
        print(("PASS " if has_beacon else "WARN ") + "Cloudflare Web Analytics 비콘 " + ("있음" if has_beacon else "없음(tools/inject_analytics.py 필요)"))
    except Exception as e:  # noqa: BLE001
        print("WARN 비콘 확인 실패 —", e)

    print(json.dumps({"base": BASE, "failed": failed}, ensure_ascii=False))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
