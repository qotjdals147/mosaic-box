#!/usr/bin/env python3
"""모자이크 공방 정적 자산 생성 — sample.png(연습용 가상 자료), og.png(공유 카드).

샘플 이미지에는 실제 개인정보·실명을 넣지 않는다. 전부 0 또는 ○○ 로 채운 가상 값이다.
"""
from __future__ import annotations

import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = Path("/workspace/fonts")
BOLD = FONTS / "NotoSansKR-700.ttf"
MED = FONTS / "NotoSansKR-500.ttf"
REG = FONTS / "NotoSansKR-400.ttf"


def font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size)


def text(draw: ImageDraw.ImageDraw, xy, s, f, fill, anchor="la"):
    draw.text(xy, s, font=f, fill=fill, anchor=anchor)


def make_sample() -> None:
    W, H = 1200, 900
    img = Image.new("RGB", (W, H), (233, 236, 241))
    d = ImageDraw.Draw(img)

    # 은은한 배경 그라데이션 + 책상 느낌의 결
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=(int(238 - 18 * t), int(241 - 16 * t), int(246 - 12 * t)))
    rnd = random.Random(7)
    for _ in range(160):
        x = rnd.randint(0, W)
        y = rnd.randint(0, H)
        d.line([(x, y), (x + rnd.randint(20, 90), y)], fill=(230, 233, 239), width=1)

    # 그림자 + 카드
    card = (110, 120, 1090, 700)
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle((card[0] + 6, card[1] + 16, card[2] + 6, card[3] + 16), 28, fill=(15, 23, 42, 70))
    shadow = shadow.filter(ImageFilter.GaussianBlur(16))
    img.paste(Image.alpha_composite(img.convert("RGBA"), shadow).convert("RGB"), (0, 0))

    d.rounded_rectangle(card, 28, fill=(255, 255, 255), outline=(203, 213, 225), width=2)
    d.rounded_rectangle((110, 120, 1090, 214), 28, fill=(226, 232, 240))
    d.rectangle((110, 170, 1090, 214), fill=(226, 232, 240))

    # 헤더
    d.rounded_rectangle((150, 150, 430, 190), 20, fill=(29, 78, 216))
    text(d, (290, 170), "SAMPLE · 가상 자료", font(BOLD, 25), (255, 255, 255), anchor="mm")
    text(d, (1050, 170), "연습용", font(MED, 26), (71, 85, 105), anchor="rm")

    # 제목
    text(d, (150, 258), "개인정보 확인 카드", font(BOLD, 52), (11, 18, 32))
    text(d, (150, 330), "아래 항목을 문질러 가려 보세요", font(REG, 27), (71, 85, 105))

    # 항목들
    rows = [
        ("성명", "○○○ (가상 인물)"),
        ("휴대폰", "010-0000-0000"),
        ("이메일", "sample@example.com"),
        ("계좌번호", "000-0000-000000"),
        ("주소", "서울특별시 예시구 샘플로 123, 101동 1001호"),
    ]
    y = 400
    for label, value in rows:
        d.rounded_rectangle((150, y, 1050, y + 54), 12, fill=(248, 250, 252), outline=(226, 232, 240))
        text(d, (176, y + 27), label, font(BOLD, 25), (29, 78, 216), anchor="lm")
        text(d, (330, y + 27), value, font(MED, 29), (15, 23, 42), anchor="lm")
        y += 62

    # 하단 mock 번호판
    plate = (150, 740, 640, 836)
    d.rounded_rectangle(plate, 14, fill=(252, 252, 253), outline=(148, 163, 184), width=3)
    d.rounded_rectangle((162, 752, 232, 824), 8, fill=(29, 78, 216))
    text(d, (197, 788), "예시", font(BOLD, 24), (255, 255, 255), anchor="mm")
    text(d, (250, 788), "00가 0000", font(BOLD, 46), (11, 18, 32), anchor="lm")
    text(d, (680, 788), "가상 번호판 · 실제 차량 아님", font(REG, 24), (100, 116, 139), anchor="lm")

    # 대각 워터마크
    wm = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    wd = ImageDraw.Draw(wm)
    wf = font(BOLD, 64)
    for i, y0 in enumerate(range(-200, H + 200, 220)):
        for x0 in range(-300, W + 200, 430):
            wd.text((x0 + (i % 2) * 120, y0), "SAMPLE", font=wf, fill=(29, 78, 216, 22))
    wm = wm.rotate(-22, resample=Image.BICUBIC, expand=False)
    img = Image.alpha_composite(img.convert("RGBA"), wm).convert("RGB")

    out = ROOT / "sample.png"
    img.save(out, "PNG", optimize=True)
    print("sample:", out, out.stat().st_size, "bytes", img.size)


def make_og() -> None:
    W, H = 1200, 630
    img = Image.new("RGB", (W, H), (11, 18, 32))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=(int(11 + 18 * t), int(18 + 26 * t), int(32 + 52 * t)))

    # 오른쪽 픽셀 블록 장식
    rnd = random.Random(3)
    bx, by = 790, 90
    cell = 52
    for r in range(9):
        for c in range(7):
            if rnd.random() < 0.55:
                shade = rnd.choice([(37, 99, 235), (59, 130, 246), (96, 165, 250), (147, 197, 253)])
                alpha = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                ad = ImageDraw.Draw(alpha)
                ad.rectangle((bx + c * cell, by + r * cell, bx + c * cell + cell - 6, by + r * cell + cell - 6),
                             fill=shade + (rnd.randint(150, 235),))
                img = Image.alpha_composite(img.convert("RGBA"), alpha).convert("RGB")
    d = ImageDraw.Draw(img)

    # 왼쪽 텍스트
    d.rounded_rectangle((70, 78, 330, 126), 24, fill=(37, 99, 235))
    text(d, (200, 102), "앱팩 · 무료 웹앱", font(BOLD, 25), (255, 255, 255), anchor="mm")

    text(d, (70, 168), "모자이크 공방", font(BOLD, 88), (255, 255, 255))
    text(d, (72, 288), "얼굴 · 번호판 · 계좌번호", font(BOLD, 42), (191, 219, 254))
    text(d, (72, 346), "문질러 가리고 원본 화질로 저장", font(MED, 34), (226, 232, 240))

    d.rounded_rectangle((70, 420, 640, 486), 14, fill=(6, 78, 59))
    text(d, (98, 453), "사진은 서버로 전송되지 않습니다", font(BOLD, 27), (209, 250, 229), anchor="lm")

    text(d, (72, 528), "mosaic-box.pages.dev", font(MED, 30), (147, 197, 253))
    text(d, (72, 574), "모자이크 · 블러 · 검은 박스 3종 / 되돌리기 / EXIF 제거", font(REG, 22), (148, 163, 184))

    out = ROOT / "og.png"
    img.save(out, "PNG", optimize=True)
    print("og:", out, out.stat().st_size, "bytes", img.size)


if __name__ == "__main__":
    make_sample()
    make_og()
