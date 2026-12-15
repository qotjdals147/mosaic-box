#!/usr/bin/env python3
"""모자이크 공방 로컬 검증 — 390×844 모바일 뷰포트에서 실제 사진 로드 → 드래그 가리기 → 저장.

사용:
    python3 tools/render_check.py
스크린샷: /workspace/downloads/mosaic-box-mobile-2026-12-15.png (뷰포트)
          /workspace/downloads/mosaic-box-mobile-full-2026-12-15.png (전체)
"""
from __future__ import annotations

import http.server
import json
import socketserver
import threading
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = Path("/workspace/downloads")
OUT.mkdir(parents=True, exist_ok=True)
SHOT = OUT / "mosaic-box-mobile-2026-12-15.png"
SHOT_FULL = OUT / "mosaic-box-mobile-full-2026-12-15.png"
PNG_OUT = OUT / "mosaic-box-check-2026-12-15.png"
LARGE_IN = Path("/tmp/mosaic-test-large.jpg")
LARGE_OUT = OUT / "mosaic-box-check-large-2026-12-15.png"
JPG_OUT = OUT / "mosaic-box-check-2026-12-15.jpg"

SAMPLE_W, SAMPLE_H = 1200, 900


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROOT), **kw)

    def log_message(self, *a):  # 조용히
        pass


def serve(port: int = 8123):
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", port), Handler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd


SAMPLER = """
(args) => {
  const [x, y, w, h, cols, rows] = args;
  const c = document.getElementById('preview');
  const ctx = c.getContext('2d');
  const s = c.width / 1200;
  const out = [];
  for (let r = 0; r < rows; r++) {
    for (let col = 0; col < cols; col++) {
      const px = Math.round((x + (w * (col + 0.5)) / cols) * s);
      const py = Math.round((y + (h * (rows === 1 ? 0.5 : (r + 0.5) / rows)) * s));
      const d = ctx.getImageData(Math.min(px, c.width - 1), Math.min(py, c.height - 1), 1, 1).data;
      out.push([d[0], d[1], d[2]]);
    }
  }
  return out;
}
"""

STATE = """
() => {
  const s = window.__mosaicBox.state;
  return { iw: s.iw, ih: s.ih, n: s.regions.length, scale: s.scale,
           tool: s.tool, style: s.style, strength: s.strength };
}
"""


def canvas_box(page):
    loc = page.locator("#overlay")
    loc.scroll_into_view_if_needed()
    page.wait_for_timeout(150)
    return loc.bounding_box()


def sample(page, box, x, y, w, h):
    """이미지 좌표계(x,y,w,h)에서 8×4 격자의 색을 읽는다(캔버스 기기 픽셀 기준)."""
    return page.evaluate(
        """([x, y, w, h, iw]) => {
            const c = document.getElementById('preview');
            const ctx = c.getContext('2d', { willReadFrequently: true });
            const s = c.width / iw;
            const out = [];
            for (let r = 0; r < 4; r++) {
              for (let col = 0; col < 8; col++) {
                const px = Math.min(c.width - 1, Math.round((x + (w * (col + 0.5)) / 8) * s));
                const py = Math.min(c.height - 1, Math.round((y + (h * (r + 0.5)) / 4) * s));
                const d = ctx.getImageData(px, py, 1, 1).data;
                out.push([d[0], d[1], d[2]]);
              }
            }
            return out;
        }""",
        [x, y, w, h, SAMPLE_W],
    )


def diff(a, b):
    return sum(abs(p[0] - q[0]) + abs(p[1] - q[1]) + abs(p[2] - q[2]) for p, q in zip(a, b)) / len(a)


def drag(page, x0, y0, x1, y1, steps=12, iw=SAMPLE_W, ih=SAMPLE_H):
    box = canvas_box(page)
    sx = box["width"] / iw
    sy = box["height"] / ih
    page.mouse.move(box["x"] + x0 * sx, box["y"] + y0 * sy)
    page.mouse.down()
    for i in range(1, steps + 1):
        t = i / steps
        page.mouse.move(box["x"] + (x0 + (x1 - x0) * t) * sx, box["y"] + (y0 + (y1 - y0) * t) * sy)
    page.mouse.up()
    page.wait_for_timeout(150)



def make_test_photo(path: Path) -> tuple[int, int]:
    """EXIF가 들어간 4032×3024 사진을 만들어 EXIF 제거까지 검증한다."""
    from PIL import ImageDraw

    w, h = 4032, 3024
    im = Image.new("RGB", (w, h), (226, 232, 240))
    d = ImageDraw.Draw(im)
    for i in range(0, h, 240):
        d.rectangle((0, i, w, i + 120), fill=(203, 213, 225))
    d.rectangle((600, 900, 3400, 1500), fill=(255, 255, 255), outline=(100, 116, 139), width=8)
    d.text((700, 1000), "TEST PHOTO 4032x3024", fill=(15, 23, 42))
    d.text((700, 1300), "010-0000-0000 / 000-0000-000000", fill=(15, 23, 42))
    ex = Image.Exif()
    ex[271] = "TestCam"
    ex[272] = "TestModel 1"
    ex[305] = "test-software"
    ex[306] = "2026:12:15 10:00:00"
    ex[36867] = "2026:12:15 10:00:00"
    im.save(path, "JPEG", quality=88, exif=ex)
    return w, h


def main() -> None:
    httpd = serve()
    errors: list[str] = []
    report: dict = {"checks": [], "console_errors": errors}

    def check(name, ok, detail=""):
        report["checks"].append({"name": name, "ok": bool(ok), "detail": detail})
        print(("PASS " if ok else "FAIL ") + name + ((" — " + str(detail)) if detail else ""))

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--no-sandbox"])
            ctx = browser.new_context(
                viewport={"width": 390, "height": 844},
                device_scale_factor=2,
                is_mobile=True,
                has_touch=True,
                locale="ko-KR",
                user_agent=("Mozilla/5.0 (Linux; Android 14; SM-S911N) AppleWebKit/537.36 "
                            "(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"),
            )
            page = ctx.new_page()
            page.on("console", lambda m: errors.append(m.type + ": " + m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))

            page.goto("http://127.0.0.1:8123/", wait_until="load")
            page.wait_for_timeout(400)

            check("제목", page.title().startswith("모자이크 공방"), page.title())
            check("애드센스 스크립트", page.evaluate("() => !!document.querySelector('script[src*=\"adsbygoogle\"]')"))
            check("애드센스 슬롯 2개", page.evaluate(
                "() => document.querySelectorAll('ins.adsbygoogle:not(.adsbygoogle-noablate)').length") == 2)
            check("포탈 링크", page.evaluate("() => !!document.querySelector('a[href=\"https://appfac.pages.dev/\"]')"))

            # 가로 넘침 없음
            overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
            check("가로 오버플로 0", overflow <= 0, overflow)

            page.screenshot(path=str(OUT / "mosaic-box-01-empty-2026-12-15.png"))

            # 저장 버튼은 사진 전 비활성
            check("사진 전 저장 비활성", page.is_disabled("#saveBtn"))

            # 샘플 이미지 열기
            page.click("#sampleBtn")
            page.wait_for_function("() => window.__mosaicBox.state.iw === 1200", timeout=8000)
            page.wait_for_timeout(500)
            st = page.evaluate(STATE)
            check("샘플 로드 1200×900", st["iw"] == 1200 and st["ih"] == 900, st)

            box = canvas_box(page)
            report["overlay_box"] = box
            check("캔버스 표시 크기", box and box["width"] > 300 and box["height"] > 200,
                  f'{box["width"]:.0f}×{box["height"]:.0f}')

            # 휴대폰 번호 줄(이미지 좌표 320~600, 470~516) 가리기
            region = (320, 468, 280, 50)
            before = sample(page, box, *region)
            drag(page, region[0], region[1], region[0] + region[2], region[1] + region[3])
            after = sample(page, box, *region)
            d = diff(before, after)
            check("사각형 드래그 → 모자이크 적용", d > 25, f"색 차이 {d:.1f}")
            check("가린 곳 1곳", page.inner_text("#regionCount") == "가린 곳 1곳", page.inner_text("#regionCount"))
            check("되돌리기 활성", page.is_enabled("#undoBtn"))
            page.screenshot(path=str(OUT / "mosaic-box-02-rect-2026-12-15.png"))

            # 블러 스타일
            page.click('[data-style="blur"]')
            page.wait_for_timeout(350)
            blur_px = sample(page, box, *region)
            check("블러로 전환", diff(before, blur_px) > 15 and page.evaluate(STATE)["style"] == "blur",
                  f"색 차이 {diff(before, blur_px):.1f}")

            # 검은 박스 + 강도 비활성
            page.click('[data-style="box"]')
            page.wait_for_timeout(350)
            box_px = sample(page, box, *region)
            dark = sum(1 for c in box_px if sum(c) < 60)
            check("검은 박스로 전환", dark >= len(box_px) * 0.75, f"어두운 점 {dark}/{len(box_px)}")
            check("검은 박스에서 강도 비활성", page.is_disabled("#strength"))

            # 모자이크로 되돌리고 강도 조절
            page.click('[data-style="mosaic"]')
            page.fill("#strength", "10")
            page.dispatch_event("#strength", "input")
            page.wait_for_timeout(300)
            strong = sample(page, box, *region)
            check("강도 10 반영", diff(box_px, strong) > 10 and page.evaluate(STATE)["strength"] == 10,
                  f"색 차이 {diff(box_px, strong):.1f}")

            # 브러시로 이름 줄 문지르기
            page.click("#toolBrush")
            page.wait_for_timeout(120)
            check("브러시 도구 선택", page.evaluate(STATE)["tool"] == "brush")
            check("브러시 굵기 슬라이더 노출", page.is_visible("#brushSize"))
            name_region = (330, 400, 300, 55)
            nb = sample(page, box, *name_region)
            drag(page, 350, 425, 610, 425, steps=16)
            page.wait_for_timeout(200)
            na = sample(page, box, *name_region)
            check("브러시 문지르기 적용", diff(nb, na) > 20, f"색 차이 {diff(nb, na):.1f}")
            check("가린 곳 2곳", page.inner_text("#regionCount") == "가린 곳 2곳", page.inner_text("#regionCount"))
            page.screenshot(path=str(OUT / "mosaic-box-03-brush-2026-12-15.png"))

            # 되돌리기
            page.click("#undoBtn")
            page.wait_for_timeout(250)
            check("되돌리기 → 1곳", page.inner_text("#regionCount") == "가린 곳 1곳", page.inner_text("#regionCount"))

            # PNG 저장 — 원본 해상도
            with page.expect_download(timeout=15000) as dl_info:
                page.click("#saveBtn")
            dl = dl_info.value
            dl.save_as(str(PNG_OUT))
            page.wait_for_timeout(300)
            im = Image.open(PNG_OUT)
            check("PNG 원본 해상도 1200×900", im.size == (SAMPLE_W, SAMPLE_H), im.size)
            check("PNG 파일명", dl.suggested_filename.endswith(".png"), dl.suggested_filename)

            # JPG 저장 — EXIF 없음
            page.click('[data-format="jpeg"]')
            with page.expect_download(timeout=15000) as dl2_info:
                page.click("#saveBtn")
            dl2 = dl2_info.value
            dl2.save_as(str(JPG_OUT))
            page.wait_for_timeout(250)
            jm = Image.open(JPG_OUT)
            exif = jm.getexif()
            check("JPG 원본 해상도 1200×900", jm.size == (SAMPLE_W, SAMPLE_H), jm.size)
            check("JPG EXIF 비어 있음", len(exif) == 0, f"EXIF 태그 {len(exif)}개")
            page.click('[data-format="png"]')

            # 전체 초기화
            page.click("#resetBtn")
            page.wait_for_timeout(250)
            check("전체 초기화 → 0곳", page.inner_text("#regionCount") == "가린 곳 0곳", page.inner_text("#regionCount"))
            restored = sample(page, box, *region)
            check("초기화 후 원본 복원", diff(before, restored) < 6, f"색 차이 {diff(before, restored):.1f}")

            # 저장 결과물 확인용으로 한 번 더 가리고 스크린샷
            page.wait_for_timeout(2800)   # 토스트가 사라진 뒤
            page.click("#toolRect")
            page.click('[data-style="mosaic"]')
            page.fill("#strength", "8")
            page.dispatch_event("#strength", "input")
            drag(page, 300, 580, 780, 646)
            drag(page, 160, 742, 640, 838)
            page.wait_for_timeout(400)

            page.evaluate("() => window.scrollTo(0, 0)")
            page.wait_for_timeout(300)
            page.screenshot(path=str(SHOT))
            page.screenshot(path=str(SHOT_FULL), full_page=True)

            # 도움말 시트
            page.click("#helpBtn")
            page.wait_for_timeout(250)
            check("사용법 시트 열림", page.evaluate("() => document.getElementById('helpModal').open"))
            sheet = page.evaluate("""() => {
                const d = document.getElementById('helpModal');
                const r = d.getBoundingClientRect();
                const body = d.querySelector('.sheet-body');
                return {h: r.height, top: r.top, bottom: r.bottom, vh: window.innerHeight,
                        scroll: body.scrollHeight, client: body.clientHeight};
            }""")
            check("사용법 시트가 화면 안에 들어옴", sheet["bottom"] <= sheet["vh"] + 0.5 and sheet["top"] >= 0, sheet)
            check("사용법 본문 스크롤 가능", sheet["scroll"] >= sheet["client"], sheet)
            page.screenshot(path=str(OUT / "mosaic-box-04-help-2026-12-15.png"))
            page.click("#helpClose")
            page.wait_for_timeout(200)
            check("사용법 시트 닫힘", not page.evaluate("() => document.getElementById('helpModal').open"))

            # 큰 사진(4032×3024) + EXIF 제거 검증
            lw, lh = make_test_photo(LARGE_IN)
            src_exif = len(Image.open(LARGE_IN).getexif())
            check("테스트 사진에 EXIF 있음", src_exif >= 4, f"EXIF 태그 {src_exif}개")
            page.set_input_files("#fileInput", str(LARGE_IN))
            page.wait_for_function(f"() => window.__mosaicBox.state.iw === {lw}", timeout=15000)
            page.wait_for_timeout(500)
            check("큰 사진 로드", page.evaluate(STATE)["iw"] == lw and page.evaluate(STATE)["ih"] == lh)
            big_box = canvas_box(page)
            drag(page, 600, 980, 3400, 1420, iw=lw, ih=lh)
            page.wait_for_timeout(300)
            check("큰 사진에 가리기 적용", page.inner_text("#regionCount") == "가린 곳 1곳")
            with page.expect_download(timeout=30000) as big_dl_info:
                page.click("#saveBtn")
            big_dl_info.value.save_as(str(LARGE_OUT))
            page.wait_for_timeout(300)
            big = Image.open(LARGE_OUT)
            check("큰 사진 원본 해상도 유지", big.size == (lw, lh), big.size)
            check("저장 파일 EXIF 제거", len(big.getexif()) == 0, f"EXIF 태그 {len(big.getexif())}개")

            report["state"] = page.evaluate(STATE)
            report["scroll"] = page.evaluate(
                "() => ({w: document.documentElement.scrollWidth, h: document.documentElement.scrollHeight, vw: window.innerWidth})"
            )
            # 요소 겹침 검사(상단 바, 도구 버튼, 저장 버튼)
            report["boxes"] = page.evaluate(
                """() => {
                    const pick = (sel) => { const el = document.querySelector(sel); if (!el) return null;
                        const r = el.getBoundingClientRect(); return {sel, x: r.x, y: r.y, w: r.width, h: r.height, bottom: r.bottom, right: r.right}; };
                    return ['.topbar', '.privacy', '.pick-row', '#stage', '.seg.three', '.action-row', '#saveBtn', '.foot'].map(pick);
                }"""
            )
            # localStorage 키 이름
            keys = page.evaluate("() => Object.keys(localStorage)")
            check("설정 저장 키 ap_mosaicbox_*", any(k.startswith("ap_mosaicbox_") for k in keys), keys)

            # 320px 좁은 화면에서도 넘침 없음
            page.goto("http://127.0.0.1:8123/", wait_until="load")
            page.set_viewport_size({"width": 320, "height": 700})
            page.wait_for_timeout(300)
            narrow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
            check("320px 가로 오버플로 0", narrow <= 0, narrow)
            page.screenshot(path=str(OUT / "mosaic-box-05-320-2026-12-15.png"))
            page.set_viewport_size({"width": 390, "height": 844})

            # 개인정보처리방침·이용약관
            for path, must in (("/privacy/", "사진은 서비스로 전송되지 않습니다"), ("/terms/", "이용약관")):
                page.goto("http://127.0.0.1:8123" + path, wait_until="load")
                page.wait_for_timeout(250)
                body = page.inner_text("main")
                ok = must in body and page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth") <= 0
                check("문서 페이지 " + path, ok, page.title())
                page.screenshot(path=str(OUT / ("mosaic-box-doc-" + path.strip("/") + "-2026-12-15.png")), full_page=True)

            ctx.close()
            browser.close()
    finally:
        httpd.shutdown()

    report["errors"] = errors
    print(json.dumps(report, ensure_ascii=False, indent=1))
    failed = [c for c in report["checks"] if not c["ok"]]
    print(f"\n검증 {len(report['checks'])}개 중 실패 {len(failed)}개")
    if errors:
        print("콘솔 오류:", errors)


if __name__ == "__main__":
    main()
