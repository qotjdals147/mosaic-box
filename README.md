# 모자이크 공방 (mosaic-box)

앱팩(AppFac) 실용 웹앱. 사진에서 얼굴·번호판·계좌번호·전화번호 같은 개인정보를 모자이크·블러·검은 박스로
가리고 원본 해상도로 저장하는 정적 사이트. **사진은 서버로 전송되지 않고 브라우저 안에서만 처리된다.**

- 라이브(예정): https://mosaic-box.pages.dev/
- 호스팅: Cloudflare Pages (앱팩 공용 계정 `c65ecfe8b05ecf42274bc883750e1a9c`, 프로젝트 `mosaic-box`) — **아직 배포하지 않음**
- 애드센스: 운영자 계정 `ca-pub-1889583966867923` (스크립트 + 슬롯 2개 + `ads.txt`)
- 앱팩 포탈: https://appfac.pages.dev/ (이 작업에서는 포탈을 건드리지 않음)

## 파일

| 파일 | 설명 |
|---|---|
| `index.html` | 화면·SEO·OG·JSON-LD(WebApplication/HowTo/FAQ/Breadcrumb), 하단 포탈 링크 |
| `styles.css` | 모바일 우선(390px), 고대비 카드형, 하단 시트(`.sheet[open]`) 스크롤 |
| `app.js` | 사진 열기·사각형/브러시 영역·3종 효과·되돌리기/초기화·원본 해상도 저장. 저장 키 `ap_mosaicbox_settings_v1` |
| `sample.png` | 연습용 가상 자료(1200×900). 성명 ○○○, 010-0000-0000 등 전부 가상 값 |
| `og.png` | 공유 카드(1200×630) |
| `privacy/`, `terms/` | 개인정보처리방침·이용약관 (운영자 표기: 앱팩 / 사업자등록번호만) |
| `tools/make_assets.py` | `sample.png`·`og.png` 생성 |
| `tools/render_check.py` | 로컬 서버 + Playwright(390×844) 동작·레이아웃·EXIF 검증 |
| `tools/live_check.py` | 배포 후 라이브 URL·정적 파일·문구 확인 |
| `tools/inject_analytics.py` | Cloudflare Web Analytics 비콘 삽입/교체 |

## 구현 메모 (나중에 고칠 때)

- **원본은 항상 한 번만 그린다.** 미리보기·저장 모두 `state.img`에서 시작해 영역 효과를 얹는다.
  그래서 이미 가린 곳과 겹쳐 그려도 효과가 뭉개지지 않고, 스타일·강도를 바꾸면 모든 영역에 다시 적용된다.
- **좌표계는 이미지 픽셀.** 영역은 원본 픽셀 좌표로 저장하고, 그릴 때 배율(`scale`)만 곱한다.
  미리보기는 화면 폭×DPR, 저장은 배율 1(원본 해상도)이다.
- **모자이크**는 영역을 `block` 픽셀 격자로 줄였다가 `imageSmoothingEnabled=false`로 확대한다.
  짧은 변 기준 최소 4블록을 남겨 얇은 영역도 픽셀 결이 보이게 했다(`paintEffect`).
- **블러**는 원본에서 영역 주변(`pad=2r`)까지 떠서 `ctx.filter`로 흐린 뒤 영역에 붙인다. 가장자리 원본 노출 없음.
- **브러시**는 획의 바운딩 박스에 효과를 만들고, 둥근 캡 선을 그린 마스크를 `destination-in`으로 합성한다.
- **저장**은 캔버스 `toBlob` 결과라 EXIF(촬영정보·GPS)가 들어가지 않는다. 파일명은 `mosaic-YYYYMMDD-HHMM.png|jpg`.
- 모바일에서 캔버스 드래그가 스크롤로 먹히지 않게 `#preview`·`#overlay`에 `touch-action:none`, 포인터 캡처 사용.

## 검증

```bash
cd apps/mosaic-box
python3 tools/make_assets.py            # 샘플·OG 재생성
LD_LIBRARY_PATH=/workspace/lib/usr/lib/x86_64-linux-gnu python3 tools/render_check.py
python3 tools/live_check.py             # 배포 후
```

2026-12-15 로컬 검증 37개 항목 전부 통과(390×844, DPR 2): 샘플 1200×900 로드, 사각형·브러시 적용,
모자이크/블러/검은 박스 전환, 강도 조절, 되돌리기·전체 초기화, PNG·JPG 원본 해상도 저장,
EXIF 제거(4032×3024 사진 5태그 → 0태그), 가로 오버플로 0, 사용법 시트 화면 내 표시, 문서 페이지 2종.

## GitHub

- 저장소: `https://github.com/qotjdals147/mosaic-box` (public) — **아직 생성되지 않음**
- 이 작업 환경의 `gh` 통합 토큰에는 저장소 생성 권한이 없다(`POST /user/repos` → 403 `Resource not accessible by integration`).
  저장소를 만든 뒤 이 폴더에서 아래를 실행하면 된다.
  ```bash
  cd apps/mosaic-box
  git push -u origin main      # 로컬 커밋·remote 는 이미 준비됨
  ```

## 배포 zip

`index.html`, `styles.css`, `app.js`, `sample.png`, `og.png`, `ads.txt`, `robots.txt`, `sitemap.xml`,
`privacy/index.html`, `terms/index.html`만 담는다(`tools/`·README·`.gitignore` 제외).

- 최초: 대시보드 → Workers & Pages → `pages/new/upload` → zip 업로드 → Deploy site
- 갱신: 프로젝트 → **Create deployment** → zip 업로드 → Save and deploy
- 배포 후 Cloudflare Web Analytics(JS Snippet) 사이트 등록 → 토큰을 `tools/inject_analytics.py`로 넣고 재배포
- 애드센스 콘솔에 사이트 추가 → 코드 스니펫 확인 → 검토 요청

## 원칙

- 사진을 받는 서버가 없다. 업로드·분석 API를 만들지 않는다. 광고 스크립트도 사진에 접근하지 않는다.
- 실명·전화번호·개인 메일·계정 ID를 화면·소스·메타에 넣지 않는다. 운영자 표기는 앱팩 사업자 정보만.
- 샘플 이미지에도 실제 개인정보를 넣지 않는다(전부 0 또는 ○○).
- 무료, 로그인 없음, 결제 없음.
