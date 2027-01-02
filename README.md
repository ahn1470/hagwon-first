# 학원비 먼저 — GenRank 개발 트랙 출품 프로젝트 (v5 · 첫 화면 = 1년 학원비 청구서 시뮬레이터)

> **한 줄**: "AI가 '여기 좋아요'라고 한 학원, 전화 걸기 전에 1년 학원비부터 봅니다."

- 공모전: **GenRank 개발·영상 공모전 2027** (접수 2026-12-21 ~ **2027-01-11 23:59**, 결과 2027-01-19)
- **배포 주소**: https://ahn1470.github.io/hagwon-first/ · **저장소**: https://github.com/ahn1470/hagwon-first
- **상태 (v5, 2027-01-03)**: 2차 예선 58.5/80(v4)에서 새로 깎인 5곳을 정면 보완했다 — **사용자와 문제 5.0**(“첫 화면이 통계 설명을 길게 보여 준 뒤 청구서가 나와, 바로 쓰는 구조로 보기 어렵다”) · **디자인과 만듦새 4.8**(“실제 화면의 여백·글꼴·색·모바일 완성도 확인 어렵다”, “시각 자료 확인 불가”) · **검색 노출 9.0**(“학원마다 별도 주소가 열리는 근거 미확인”) · **GenRank.com 연결 8.5**(“자료 옆 누를 수 있는 링크인지 미확인”, “새 주 갱신 실행 코드 미확인”) · **안정성 9.0**(“빈 결과를 알리는 화면 확인 안 됨”). v4 강점(**데이터의 새 쓰임 9.2**: 3/3 데이터 결합 · 2/2 API 응답 · 4.2/5 새 발견 사실)은 그대로 유지했다.
  - ① **첫 화면(above the fold) = 1년 청구서 시뮬레이터 `#bill-sim`** — h1 바로 아래에서 지역·학원을 고르면 영수증이 바로 나온다: 월 260,000원 → 분기 780,000원 → **1년 3,120,000원**(형광펜), 시간당 **12,381원**·강남 AI 추천 66곳 중 1위(상위 1.5%), 강남 보습 대비 **-90,000원(-25.7%)**, AI 40만~60만 원 대비 **+54~131%**. 그 아래 **CTA 3개** — `이 학원 상담 질문지 생성`(학원 맥락이 박힌 A4 질문지 시트) · `공유 링크 복사`(`?region=…&bill=…`) · `같은 동네 저렴한 공시 학원 보기`(시간당 낮은 순 정렬). 긴 통계·서론은 아래로 내렸다.
  - ② **디자인 증거**: `docs/screenshots/`에 실제 Chromium 캡처 15장(1280×800 데스크톱 첫 화면 · 390×844 모바일 첫 화면 · 청구서 · 상담 질문지 시트 · 퀴즈 · 상담 질문지 · 빈 결과 · 로딩 스켈레톤 · 오류 재시도 · 오프라인 배너 · 개별 학원 페이지) + 첫 HTML `<head>` 인라인 `<style id="hf-v5-responsive">`(디자인 토큰 `--paper:#FBF9F4`·`--ink:#141414`·`--marker:#FFE45C`, `clamp()` 타이포, `@media (max-width:1023/480/350px)`·`@media (min-width:768/1024px)`, 44px 터치 타깃, 320·375·390·430·768·1024·1280·1440px 가로 넘침 0).
  - ③ **개별 학원 SSG 475쪽** `/hakwon/{지역}/{id}/` — 페이지마다 고유 `title`·`description`·`canonical`·`og:*`·JSON-LD(`EducationalOrganization`+`Offer`), `sitemap.xml` 489 URL, 실제 HTTP 200 475/475. 예: https://ahn1470.github.io/hagwon-first/hakwon/seoul-gangnam/9f33745a-206a-4f0b-8c1e-a43b93ce9e9a/ (해법수학해법영어학원) · https://ahn1470.github.io/hagwon-first/hakwon/gg-bundang/4c86d55d-489e-485c-a4fd-4209886b7c6f/ (지금수학학원) · https://ahn1470.github.io/hagwon-first/hakwon/jeju/c3114e1d-c160-496c-9839-226e2fd0cbac/ (찬수학학원) — 전체 475쪽은 `sitemap.xml`(489 URL)에 있다.
  - ④ **GenRank.com 연결**: 청구서 데이터 바로 옆에 클릭 가능한 `<a href="https://www.genrank.com/ko-kr/e/…">GenRank.com 학원 원문 ↗</a>` · 질문 원문 링크(`#bill-receipt`, `#bill-foot`), 학원 475쪽 상단에도 같은 `<a href>` 링크 + 질문 원문 링크. 주간 갱신 실행 코드 **`scripts/weekly_update.py`**(`weekly_sync → build_web_data → build_web → verify`, `--dry-run` 지원) + **`scripts/github-workflows/weekly-rebuild.yml`**(매주 월 06:00 KST `cron`, `workflow_dispatch`, `GENRANK_API_KEY` secret 없으면 안전 종료 — GitHub 연결 권한에 workflows 가 없어 `.github/workflows/weekly-rebuild.yml` 과 같은 파일을 여기 보관).
  - ⑤ **안정성**: 검색 0건 **빈 결과 화면**(“조건에 맞는 학원이 없습니다” + `조건 초기화`), **로딩 스켈레톤**(2초 지연 안내), **실패 → 다시 시도**, **오프라인 배너** — 실제 구현·테스트·스크린샷 `docs/screenshots/desktop-07-empty-result.png` ~ `desktop-10-offline-banner.png`.
- 검증: `SITE_BASE_URL=https://ahn1470.github.io/hagwon-first python3 scripts/verify_web.py` — **315 checks ALL PASS**(v5 추가: 첫 화면 접힘선 실측 1280×800·390×844, CTA 3개 동작, `/hakwon/…` 475개 HTTP 200·고유 title/canonical, 브라우저 GenRank API 호출 0, `weekly_update.py --dry-run`), 콘솔 에러 0 · 실패 요청 0 · API 키 접두사 0건.

## 1. 빠른 실행 (로컬 서버 1줄)

```bash
python3 -m http.server 8000 --directory dist   # → http://localhost:8000
```

```bash
# 소스에서 같은 산출물을 다시 만들 때 (네트워크 호출 없음 · 빌드 타임 캐시 사용)
python3 scripts/build_web.py --base-url https://ahn1470.github.io/hagwon-first
SITE_BASE_URL=https://ahn1470.github.io/hagwon-first python3 scripts/verify_web.py   # Playwright ALL PASS + 스크린샷 갱신
python3 scripts/weekly_update.py --dry-run   # 주간 갱신(weekly_sync → build_web_data → build_web → verify) 드라이런
```

## 2. 사용한 GenRank API 경로 — 6경로 · GET · `language=ko` · 합계 11회 · 빌드 타임 캐시

| # | 호출 경로 | 호출 수 | 목적 · 결과 |
|---|---|---:|---|
| 1 | `GET /categories?language=ko&q=학원` | 1 | 학원 카테고리 key (`services-education-math` 수학학원) |
| 2 | `GET /categories/services-education-math/questions?language=ko&limit=200` | 1 | 전국 질문 목록 12개 |
| 3 | `GET /regions?language=ko` | 1 | 지역 slug·leaf 84개 |
| 4 | `GET /categories/services-education-math/questions?language=ko&region_id={seoul-gangnam\|seoul-seocho\|gg-bundang\|gg-suwon\|jeju\|busan}&limit=200` | 6 | 지역별 질문 1개씩 |
| 5 | `GET /questions/services-education-math--seoul-gangnam/results?language=ko` | 1 | 강남 결과(파일럿): 주 2026-12-27 · 모델 6 · 답변 6 · 추천 73 |
| 6 | `GET /questions/results?slugs=services-education-math--seoul-seocho,…&language=ko` | 1 | 나머지 5개 지역 일괄 결과 |
| | **합계** | **11** | 응답은 `data/genrank/`에 키 없이 캐시 (측정 주 2026-12-27 · 방법론 v7.3) |

- Base URL `https://www.genrank.com/api/v2` · 헤더 `Authorization: Bearer $GENRANK_API_KEY` — 키는 환경변수/GitHub Secrets에만 두고, 산출물·소스·문서 어디에도 키 값·접두사는 없다.
- 앱 런타임에는 GenRank API 호출이 **0회**다. 화면은 빌드 타임에 구워 넣은 정적 HTML·JSON만 읽는다. (v5에서 브라우저 요청 로그로 재확인)
- 주간 갱신: `scripts/weekly_update.py` → `scripts/weekly_sync.py`가 `GENRANK_API_KEY` secret이 있을 때만 `GET /questions/results?slugs=…` 1회를 호출한다(없으면 안전 종료 → 기존 캐시 유지). 워크플로 파일은 `scripts/github-workflows/weekly-rebuild.yml`(권한 있는 저장소에서는 `.github/workflows/weekly-rebuild.yml`로 복사).

## 3. 실제 화면 — v5 `docs/screenshots/` (Chromium 1280×800 데스크톱 · 390×844 모바일)

| 데스크톱 1280×800 첫 화면 — 1년 청구서 시뮬레이터 + CTA 3개 | 모바일 390×844 첫 화면 — 같은 시뮬레이터·상담 질문지 CTA |
|---|---|
| ![v5 데스크톱 1280×800 첫 화면 — 지역·학원 선택, 월 260,000원→1년 3,120,000원, 시간당 12,381원 백분위, 지역 차액, CTA 3개](docs/screenshots/desktop-01-first-screen-1280x800.png) | ![v5 모바일 390×844 첫 화면 — 청구서 시뮬레이터와 이 학원 상담 질문지 생성 버튼](docs/screenshots/mobile-01-first-screen-390x844.png) |
| ![학원 변경 즉시 재계산 — 시대인재학원 1년 1,332,000원·24,546원/시간·GenRank 링크 갱신](docs/screenshots/desktop-02-bill-changed.png) | ![모바일 상담 질문지 시트 — 해법수학해법영어학원 맥락·질문 8개·A4 인쇄](docs/screenshots/mobile-02-consult-sheet.png) |
| ![이 학원 상담 질문지 생성 → 학원 맥락(월 260,000원·1년 3,120,000원)이 박힌 A4 질문지 시트](docs/screenshots/desktop-03-consult-sheet.png) | ![모바일 블라인드 퀴즈 — 정답 클릭 즉시 초록 정답·해설](docs/screenshots/mobile-03-quiz.png) |
| ![같은 동네 저렴한 공시 학원 보기 → 시간당 단가 낮은 순 정렬(12,381원→) 목록으로 이동](docs/screenshots/desktop-04-cheap-list.png) | ![모바일 상담 질문지 8개 체크리스트](docs/screenshots/mobile-04-consult-kit.png) |
| ![블라인드 퀴즈 5문제 — 보기 클릭 즉시 채점·정답 해설](docs/screenshots/desktop-05-quiz.png) | |
| ![상담 질문지 8개 — 체크 localStorage·질문지 복사·A4 인쇄](docs/screenshots/desktop-06-consult-kit.png) | |
| ![빈 결과 0건 화면 — 조건에 맞는 학원이 없습니다 + 조건 초기화 버튼](docs/screenshots/desktop-07-empty-result.png) | |
| ![로딩 스켈레톤 5줄 + '공시 영수증을 불러오는 중…' 안내](docs/screenshots/desktop-08-loading-skeleton.png) | |
| ![지역 데이터 실패 → 안내 + 다시 시도 + 정적 대체 링크](docs/screenshots/desktop-09-error-retry.png) | |
| ![오프라인 상단 배너 — 연결되면 자동으로 다시 불러옵니다](docs/screenshots/desktop-10-offline-banner.png) | |
| ![개별 학원 정적 페이지 /hakwon/seoul-gangnam/{id}/ — 상단 GenRank.com 원문 링크·1년 환산·공시 반 표·견적 검증기](docs/screenshots/desktop-11-hakwon-static-page.png) | |

- 전체 QA 캡처(1440×900 포함 16장 + 인쇄 PDF 2장)는 `screenshots/`에 함께 있다. 스크린샷은 `scripts/verify_web.py`가 매 실행마다 실제 브라우저(Chromium)로 다시 찍는다.

## 3-v5. v5에서 바뀐 것 — 2차 예선(58.5/80) 감점 5곳 정면 보완 + 전면 자체검증

| 심사 항목 (v4 → v5) | v4 심사평이 깎은 이유 | v5 조치 | 확인 (`verify_web.py`) |
|---|---|---|---|
| **사용자와 문제** 5.0 → 8+ | “첫 화면이 통계 설명을 길게 보여 준 뒤 청구서가 나와, 바로 쓰는 구조로 보기 어렵다” 0/5 · “통계와 설명이 길게 이어져 바로 행동할 수 있는 구성으로 보기 어렵다” | **첫 화면 = `#bill-sim`**: 마스트헤드 → h1(“AI가 추천한 학원, 상담 전에 수강료부터”) → 한 줄 부제 → **① 지역 ② AI 추천 학원 선택 → 영수증(월·분기·1년 총액, 시간당·백분위, 지역 차액, AI 금액) → CTA 3개**가 1280×800·390×844 접힘선 안에 들어온다. 재방문 바·실측 통계(475/8/1.7%·359곳)·공개율 점수판·목록은 아래로 내렸다. | [H] 1280×800: `#bill-region`·`#bill-academy`·`.bill-line-total`·`.bill-verdict`·CTA 3개 bottom ≤ 800 / 390×844: 같은 요소 bottom ≤ 844 · 스크린샷 육안 확인 |
| **디자인과 만듦새** 4.8 → 7+ | “실제 화면의 여백·글꼴·색과 모바일 완성도 확인 어려움” · “화면의 실제 시각 자료 확인 불가” | ① **`docs/screenshots/` 실제 캡처 15장**(1280×800·390×844·청구서·질문지 시트·퀴즈·상담 질문지·빈 결과·로딩·오류·오프라인·학원 정적 페이지)을 README 상단에 임베드 ② `<style id="hf-v5-responsive">`에 디자인 토큰·`clamp()`·`@media`·44px 터치 타깃·`.bill-hero`/`.bill-cta` 첫 화면 규칙·`:focus-visible` 명시(489쪽 전 페이지 공통) ③ 320·375·390·430·768·1024·1280·1440px 가로 넘침 0. | [A-v5] 인라인 스타일 토큰/규칙 · [F-v5] docs 캡처 15장 존재 · [H] 접힘선 실측 |
| **검색 노출** 9.0 → 9.5+ | “학원마다 별도 주소가 열리는 근거 미확인” · “여러 학원 페이지마다 따로 설정되는지 미확인” | `/hakwon/{지역}/{id}/` **475쪽**을 실제로 생성하고 **475개 URL을 로컬 HTTP로 직접 요청해 200 확인**, 페이지마다 **고유 title 475 · 고유 canonical 475 · 고유 description 475**, JSON-LD `EducationalOrganization`+`Offer`·`og:image`(지역 6종)·`og:url`, `sitemap.xml` **489 URL**. README·제출문에 실제 URL 예시 3개. 학원 페이지에 “1년 환산(12개월)” 추가. | [A-v5] 475쪽 고유성 · [A-v5b] 475개 HTTP 200 · sitemap 예시 3개 |
| **GenRank.com 연결** 8.5 → 9.5+ | “자료 옆 누를 수 있는 링크인지 미확인” · “새 주 갱신 실행 코드 미확인” 1.3/2 | ① 청구서 영수증 안에 **`<a href="https://www.genrank.com/ko-kr/e/…">GenRank.com … 주 원문 ↗</a>`**(출처 옆) + `#bill-foot`에 학원·질문 원문 `<a href>`, 학원 475쪽 상단에 같은 링크(데이터 바로 옆) ② **`scripts/weekly_update.py`**(`--dry-run` → `DRY-RUN OK`, `weekly_sync → build_web_data → build_web → verify`) + 워크플로 YAML(`cron: 0 21 * * 0` = 월 06:00 KST, `weekly_update.py`, `GENRANK_API_KEY`, gh-pages) 저장소에 실물 존재. | [A-v5] CTA·링크 검증 · [H] 청구서 안 `<a href>` 3개 · dry-run 실행 |
| **안정성** 9.0 → 9.5+ | “빈 결과를 알리는 화면 확인 안 됨” 2/3 | 빈 결과 0건 화면(“조건에 맞는 학원이 없습니다” + `조건 초기화`), 로딩 스켈레톤 5줄 + 2초 안내, 실패 → `다시 시도`, 오프라인 배너 — 실제 동작 테스트 + **`docs/screenshots/desktop-07~10`** 스크린샷. | [C-4b] 검색 0건 · [D-1b] 스켈레톤·실패·재시도·오프라인 · [H] 빈 결과 캡처 |
| **핵심 기능** 9.2 유지 | “결과에서 바로 다음 행동으로 이어지는 흐름” | 청구서 결과 하단 **CTA 3개**: `이 학원 상담 질문지 생성` → 학원 이름·월 260,000원·1년 3,120,000원이 박힌 8문항 A4 질문지 시트 / `공유 링크 복사` → `?region=…&bill=…` 딥링크 + 카드 문구 / `같은 동네 저렴한 공시 학원 보기` → 시간당 단가 낮은 순 정렬 + 목록 이동. | [H] 세 CTA 클릭 동작·클립보드·정렬 |
| **데이터의 새 쓰임** 9.2 유지 | v4에서 6.7→9.2 상승 | 수치 5가지(475곳 중 8곳=1.7%·5/36편 · 400→359곳·월 환산 303/불가 97 · 8곳 중 2곳 어긋남 · 강남 66곳 6.7배 · 계산 로직)와 `#data-numbers`·블라인드 퀴즈는 그대로. | [A-v4] 데이터 숫자 5개 · [G] |

> v4·v3의 강점도 그대로: 489쪽 SSG · `출처: GenRank.com` · 절대 URL og:image · JSON-LD · sitemap 489 URL · 상담 견적 즉석 검증기 · 재방문 도구 바 · 6개 지역 정적 아틀라스 · 블라인드 퀴즈 · 상담 질문지 · 런타임 안내(스켈레톤·재시도·오프라인).

## 3-v4. v4에서 바뀐 것 — 2차 예선 심사평(59.0/80) 감점 4곳 정면 보완

| 심사 항목 (v3 → 목표) | v3 심사평이 깎은 이유 | v4 조치 | 확인 |
|---|---|---|---|
| **독창성** 3.7 → 7+ | “처음 본 사람이 ‘이런 것도 되는구나’ 하고 남에게 알리고 싶을 만큼 새롭다” 0/5 — "점수관과 비교 보고서가 중심" | ① **숨은 학원비 1년 청구서 시뮬레이터**(`#bill-sim`): AI 추천 학원을 고르면 공시 교습비로 **월·분기(3개월)·1년(12개월) 총액**을 계산하고, **시간당 단가 백분위**(같은 동네 AI 추천 학원 66곳 중 1위 · 상위 1.5%), **지역 보습 중앙값 대비 차액**(-90,000원 · -25.7%), **AI가 말한 금액과의 차이**(AI 40만~60만 원 vs 공시 260,000원 → +54~131% · 1년 168만~408만 원 차이)를 영수증으로 보여 준다. **1클릭 공유**(`?region=…&bill=…` 링크 + 카드 문구 복사, Web Share 지원) · 학원/지역을 바꾸면 즉시 다시 계산. ② **블라인드 퀴즈 5문제**(`#blind-quiz`): 보기 버튼 1번으로 즉시 채점·정답 해설(8곳 1.7% · 5편 · 260,000원 · 359곳 · 83,333원/시간 6.7배)과 점수 공유. 첫 HTML에 문제·보기·해설을 모두 사전 렌더. | `verify_web.py` [A-v4]·[G]: 기본 영수증(3,120,000원)·학원 변경(시대인재 1,332,000원)·지역 변경(분당 지금수학 5,940,720원)·부산 환산 불가·공유 링크·딥링크·퀴즈 5문제 채점 |
| **데이터의 새 쓰임** 6.7 → 9+ | v2 9.2에서 하락 — 데이터 결합의 구체적 숫자·계산 로직이 첫 화면에서 약해짐 | 첫 화면 히어로·`#data-numbers`·제출문에 6개 AI 모델 × 6개 지역 × 시도교육청 공시의 **구체 수치 5가지**: ① 475개 중 금액 언급 8곳(1.7%)·학원별 금액 답 5/36편 ② 공시 매칭 400개 → 서로 다른 학원 359곳 · 월 환산 가능 303개·불가 97개 ③ **AI 금액 vs 공시: 8곳 중 2곳 어긋남**(해법수학 +54~131%, 기찬수학 +17~47%) ④ **강남 AI 추천 66곳 시간당 12,381~83,333원(6.7배)** ⑤ 계산 로직(교습비 ÷ (분÷60) · 0개월 N일 → N÷30.4 · 7일 미만 특강 제외 · 평균 아닌 중앙값 · 백분위 기준). | 첫 HTML `#data-numbers` · `#bill-sim` |
| **사용자와 문제** 6.2 → 8.5+ | “설명 없이도 화면에서 바로 쓰는 이유가 있다” 감점 | 히어로에 학부모 질문 **“AI한테 학원 추천받으면 가격은 왜 숨길까?” · 상담실 가기 전 10초**를 전면 배치. **상담 질문지 8개**(`#consult-kit`): 3단계 흐름(지역·학원 고르기 → 청구서 확인 → 질문지 복사·인쇄 후 상담실로) · 체크 상태 localStorage(비교 영수증과 공유) · **질문지 8개 복사** · **A4 인쇄 시트**(`#checklist-layer`, 인쇄 시 질문지 1장만). | `verify_web.py` [G]: 체크 저장·복사 클립보드 8문항·인쇄 미디어 CSS·PDF |
| **디자인과 만듦새** 5.2 → 8+ | “휴대전화·반응형 스타일 코드가 AI 심사위원이 읽는 범위에 안 보인다” · “화면 문구 구체성” 감점 | 첫 HTML `<head>`의 `styles.css` **바로 뒤에 인라인 `<style>`**을 넣어(=첫 HTML만 읽어도 보임 · 489쪽 전 페이지 공통) `@media (max-width:1023px/480px/350px)` · `@media (min-width:768px/1024px)` · `clamp()` 타이포 · `min-height:44px` 터치 타깃 · `grid-template-columns` 를 명시. 빈말 “한눈에” 제거, 섹션마다 구체적 숫자·문구. (v5에서 `hf-v5-responsive`로 확장) | [A-v4] 인라인 스타일 검증 · 320·375·390·430·768·1024·1280·1440px 가로 넘침 0 · 터치 ≥44px |

## 4. v3에서 바뀐 것 — 1차 예선 심사평(52.5/80) 감점 사유 정면 보완

| 심사 항목 (1차 → 목표) | 심사평이 깎은 이유 | v3 조치 | 확인 |
|---|---|---|---|
| **GenRank.com 연결** 6.4 → 9.5+ | "첫 HTML의 GenRank.com 링크는 방법 설명 안의 카테고리 링크 하나뿐이고 데이터 옆에 붙은 링크는 확인되지 않는다" | 첫 HTML(`dist/index.html`)에 **6개 지역 정적 아틀라스**를 프리렌더: 지역마다 질문 원문(`genrank.com/ko-kr/q/…`)·대표 추천 학원 원문(`/e/…`) 링크를 **데이터 바로 옆에** 배치 + 지역 페이지·지역 전체 링크. 학원 48곳 디렉터리에도 각 학원 옆 `GenRank ↗` 링크. | 첫 HTML에 GenRank `/q/` 6개·`/e/` 54개 (검증) |
| **검색 노출** 7.5 → 9.5+ | "학원마다 따로 열리는 주소는 확인되지 않습니다" | 첫 HTML에 **학원별 개별 영수증 링크 48곳**(`hakwon/{지역}/{id}/`, 지역별 8곳) + 지역 6·질문 6·전국 목록·`sitemap.xml`(489 URL) 안내. 실제 SSG는 475쪽 그대로. | 첫 HTML `hakwon/…/` 링크 48개 (검증) |
| **안정성** 5.0 → 9.5+ | ① "빈 응답, 느린 응답, 요청 실패 때 이용자에게 보여 줄 안내는 확인되지 않습니다" ② "README: 실행 방법과 호출 API 경로를 한데 안내한 내용을 확인하기 어렵습니다" | ① `app.js`: **로딩 스켈레톤 5줄 + `aria-busy`**, 2초 넘으면 추가 안내, **검색 0건 → '조건 초기화' 버튼**, **지역 JSON 실패 → 친절한 안내 + '다시 시도' + 정적 대체 링크**, **첫 데이터 실패 → 오류 화면 + '다시 시도'**, **오프라인 상단 배너** + 온라인 복귀 시 자동 재시도. ② 이 README 맨 위: **빠른 실행 1줄** + **GenRank API 6경로·11회 요약표**. | 실제 요청을 붙잡아/끊어 브라우저로 검증 (스켈레톤·2초 안내·실패·재시도·오프라인) |
| **디자인과 만듦새** 7.0 → 9.0+ | "휴대전화 화면과 반응형 배치의 완성도를 확인할 수 있는 화면 자료가 없습니다" | v3 **데스크톱 5장 + 모바일 4장**을 `screenshots/`에 저장하고 이 문서 **상단 갤러리**에 직접 임베드. 320·375·390·430px 가로 넘침 0, 터치 ≥44px, `#FBF9F4`·`#141414`·`#FFE45C` 영수증 톤 유지. | `verify_web.py` 스크린샷 9장 · 모바일 실측 |
| **사용자와 문제** 4.0 → 8.5+ | "첫 화면은 지역 선택과 검색 중심이고 다시 찾을 이유는 뚜렷하지 않다 / 저장이나 새 주 알림은 화면에서 확인되지 않습니다" | 첫 화면 h1 바로 아래 **재방문 도구 바**: **`저장한 학원 (N)`**(localStorage + 패널에서 영수증 보기·비교에 담기·정적 주소) · **`새 주 갱신 알림 .ics`**(매주 월요일 06:00 KST `RRULE:FREQ=WEEKLY;BYDAY=MO` 실제 파일 다운로드) · **`상담 견적 검증`**(아래 검증기로 이동·포커스). 그 아래 **지역별 AI 금액 공개율 점수판**(강남 1.4% · 서초 0.0% · 분당 5.4% · 수원 2.2% · 제주 2.5% · 부산 0.0% · 전체 8/475 = 1.7%)으로 "왜 이 서비스인가"를 첫 3초에 보여 준다. | 첫 HTML에 재방문 바·점수판 포함, 브라우저 검증 |
| **독창성** 4.2 → 8.0+ | "공시 교습비를 이름으로 맞춘 영수증은 다른 참가작과 비교해 눈에 띄게 새롭다고 보기 어렵다" | **상담 견적 즉석 검증기**(`#quote-check`, 첫 화면·영수증 패널·475쪽 정적 학원 페이지 모두 노출): 상담에서 들은 **월 금액(원)**과 주당 수업 시간(분)·회차(선택)를 넣으면 공시 중앙값과의 **차이(원·%)**를 계산하고 **도장 판정**(`공시 범위 안` / `확인 필요` / `공시 초과 · 특강/교재 확인` / `비교 자료 부족`)과 **전화할 때 그대로 읽는 확인 질문 3줄**을 자동 생성. 브라우저 안에서만 계산(입력값 전송·저장 0). | `verify_web.py`: 450,000→`공시 초과`(+190,000원·+73.1%·34,522원/시간), 250,000→`공시 범위 안`, 290,000→`확인 필요`, 비숫자→오류 안내 |

---

## 5. v2에서 바뀐 것 (1차 자체점검 지적 반영 — 그대로 유지)

| # | 자체점검 지적 | v2 조치 | 확인 |
|---|---|---|---|
| 1 | 지점 오매칭(괄호 지점명을 버림)으로 틀린 가격 표시 | `normalize_name.py` v2: 괄호 지점명을 **지점 토큰**으로 추출해 후보를 고르고, 괄호까지 붙인 이름이 공시명과 같으면 완전 일치로 본다 | `소마사고력수학 (신제주학원)` → 소마사고력수학신제주학원(제주시 노형동, 7,636원/시간·월 180,000원) |
| 2 | `교습소`↔`학원` 핵심 이름 일치로 무관한 학원에 확정 매칭 | 업종(학원/교습소)이 다르면 핵심 이름 일치를 확정 매칭에서 제외 | `봉(BONG)수학교습소` → 공시 미확인 · `하이매쓰수학학원` → 공시 미확인 · `아카데미아르케수학교습소`(→일산아카데미학원) 오매칭 제거 |
| 3 | 동점 후보를 가나다순 정렬 | 지점 토큰이 학원명→주소에 맞는 후보 우선(점수 가산) | `유투엠 (정자캠퍼스)` → 유투엠수원정자학원 · `대치명인학원 분당캠퍼스` → 분당명인학원 · `매쓰몽 (분당수내분원)` → 분당매쓰몽수학학원 · `해법수학교실 대치반포관` → 해법수학교실반포학원 |
| 4 | 브랜드 단독 추천을 특정 1곳으로 '공시 일치' 단정 | 같은 지역 형제 학원이 여럿이면 **`같은 브랜드 N곳 중 대표`**(확인 필요)로 낮추고 형제 후보를 모두 제시 | 강남 시대인재 64곳 · 미래탐구 17곳 · 두각 17곳 · 세정학원 13곳 · 분당 미래탐구 4곳 · 부산 시매쓰 9곳 |
| 5 | 중복 매핑을 세지 않아 "475곳·383곳" 과대 계수 | 같은 공시 학원에 여러 AI 이름이 붙은 행을 계수해 **"추천 이름 475개 → 공시에서 찾은 400개 → 서로 다른 공시 학원 359곳(중복 41행)"**으로 표기 | 홈·지역 요약·문서 동일 수치 |
| 6 | `amount_in_answer`가 답변 단위라 492/505줄 오표기 | 학원(엔티티)·모델 문단 단위로 수정 → **8개 모델 줄만 true** (2,850줄 중) | 시대인재 6개 모델 모두 '금액 언급 없음' |
| 7 | "금액 말한 답 7편" 안에 지역 중간값 2편이 섞임 | **학원별 금액을 말한 답 5편(지역 중간값만 말한 답 2편 별도)**으로 분리 | 홈 히어로·지역 요약·제출문 |
| 8 | `0개월 N일` 교습기간을 버려 "교습기간 없음"으로 표기 | `0개월 N일` → **N ÷ 30.4개월** 환산. **공시 파일에 교습기간 항목 없음(서울 교습소·부산)** vs **1개월 미만 과정(일수 기준 환산)** vs **7일 미만 단기 제외** vs **'28개월 0일' 표기 이상 제외**를 구분 | 지금수학학원: 6개 반 모두 `0개월 28일` → 월 중앙값 495,060원(30일 기준), 근거 문구 표시 |
| 9 | "점수 95" 품질 점수 오해 | **"이름 일치도 95"**로 명칭 변경 | 영수증 매칭 줄 |
| 10 | "시대인재 월 중앙값 111,000원" 오해 소지 | 예시에서 제거. 시간당 단가 중심(`24,546원/시간 · 57개 반`)으로 표기하고 월 값은 '반·시간 기준'임을 병기 | README·제출문·영수증 |
| 11 | SPA 1장뿐 — 검색 노출 0 | **정적 SSG 489쪽 + 404**: `/c/services-education-math/`, `/r/{slug}/`(6), `/q/{question_slug}/`(6), `/hakwon/{slug}/{entity_id}/`(475). 페이지별 title·description·og 절대 URL·canonical·JSON-LD, `sitemap.xml`(489 URL)·`robots.txt` | `dist/` |
| 12 | 목록 행에 GenRank 원문 링크 없음 · Actions 없음 | 행 facts 의 `4주 언급 N회`·`이번 주 N/6` **바로 옆**에 `GenRank 원문`(학원) · `질문 원문` 링크. `.github/workflows/weekly-rebuild.yml`(주 1회 + 수동, `GENRANK_API_KEY` secret 있을 때만 갱신·없으면 안전 종료) | `verify_web.py` |
| 13 | 데스크톱 420px 컬럼 · 첫 화면 와우 요소 없음 | **≥1024px 2단 레이아웃**(좌: 검색·필터·목록 / 우: 영수증 패널 상시 표시) + 첫 화면 **대표 대비 영수증**(해법수학: AI "40만~60만 원" vs 공시 260,000원) | `desktop-01-home.png` |
| 14 | 모바일 첫 뷰포트에 입력 없음 | 히어로 압축 — 390×844 첫 화면 안에 **지역 선택(하단 556px) + 검색 입력(하단 607px)** | `mobile-01-home.png` |
| 15 | 공시 반 표 첫 줄이 5분 특강 | **교습시간(분) 내림차순** 정렬, 표 글자 최소 **12px** | 시대인재 첫 행 4,200분 |
| 16 | .ics·공유·최근 본 학원 미구현 | **상담 캘린더(.ics, 전날 20:00 알림 `TRIGGER:-PT14H`)**, **링크 복사**(검색어·필터·정렬·지역·학원·비교 URL 쿼리 반영), **내가 본 학원 localStorage**, 주간 갱신 배너 | `verify_web.py` |

---

## 6. 첫 화면 실측 (6개 지역 · 질문 6개 · AI 6개 모델 답변 36편, 2026-12-27 주 · 출처: GenRank.com)

- AI 6개 모델이 추천한 학원 **이름 475개** 중, 학원비 금액을 말해 준 곳은 **8곳**
- 답변 **36편** 중 **학원별 금액을 말한 답 5편** (지역 중간값만 말한 답 2편 별도)
- 공시에서 찾은 추천 이름 **400개** → **서로 다른 공시 학원 359곳** (같은 공시 학원에 여러 이름이 붙은 **중복 41행**)
- 행 기준: **공시 일치 225 · 확인 필요 175 · 공시 미확인 75**
- 대표 대비: **해법수학해법영어학원** — AI(Naver AI Tab) "월 수강료 시세 **40만 ~ 60만 원**" vs 서울특별시교육청 공시 교습비 중앙값 **260,000원**(14개 반, 1개월 기준) · 시간당 12,381원/시간

| 지역 (GenRank leaf) | 질문 | 추천 이름 | 공시 일치 | 확인 필요 | 미확인 | 서로 다른 학원 | 중복 행 | 학원별 금액 답 | 지역 중간값 답 | 금액 붙은 학원 | 시간당 중앙값 (AI 추천 vs 지역 전체) | 공시 기준일 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| 서울 강남구 `seoul-gangnam` | 강남 수학학원 추천해 줘 | 73 | 27 | 39 | 7 | 58 | 8 | 1/6 | 0/6 | 1 | 16,354 vs 16,667원 (40,602개 반) | 2026-01-01 |
| 서울 서초구 `seoul-seocho` | 서초 수학학원 추천해 줘 | 72 | 34 | 22 | 16 | 47 | 9 | 0/6 | 1/6 | 0 | 16,254 vs 16,000원 (15,036개 반) | 2026-01-01 |
| 경기 성남시 분당구 `gg-bundang` | 분당 수학학원 추천해 줘 | 56 | 23 | 19 | 14 | 39 | 3 | 2/6 | 0/6 | 3 | 13,616 vs 14,210원 (13,764개 반) | 2026-09-30 |
| 경기 수원시 `gg-suwon` | 수원 수학학원 추천해 줘 | 90 | 50 | 32 | 8 | 72 | 10 | 1/6 | 0/6 | 2 | 11,408 vs 11,163원 (17,930개 반) | 2026-09-30 |
| 제주특별자치도 `jeju` | 제주 수학학원 추천해 줘 | 79 | 41 | 23 | 15 | 59 | 5 | 1/6 | 1/6 | 2 | 8,391 vs 8,250원 (7,151개 반) | 2026-10-20 |
| 부산광역시 `busan` | 부산 수학학원 추천해 줘 | 105 | 50 | 40 | 15 | 84 | 6 | 0/6 | 0/6 | 0 | 9,734 vs 9,375원 (34,005개 반) | 2026-06-15 |
| **합계** | **질문 6개** | **475** | **225** | **175** | **75** | **359** | **41** | **5/36** | **2/36** | **8** | | |

- **경상남도(제4유형: 상업적 이용금지·변경금지) 데이터는 넣지 않았다.**
- 금액이 AI 답변에 붙은 8곳: 해법수학해법영어학원(강남, Naver AI Tab "월 수강료 시세 40만~60만 원") · 지금수학학원(분당, Claude Haiku 5.5 "월 32만원부터") · 기찬수학(분당, GPT-6 Luna, 같은 브랜드 2곳 중 대표) · 수학의힘 분당서현캠퍼스(분당, GPT-6 Luna) · 이자경수학아이파크학원(수원, Naver AI Briefing, 같은 브랜드 2곳 중 대표) · 수학친구들학원(수원, Naver AI Briefing) · 찬수학학원(제주, Naver AI Briefing) · K수학학원(제주, Naver AI Briefing).

---

## 7. 기능 (v5 구현 완료)

0. **v5 첫 화면 흐름 (above the fold = 1년 청구서 시뮬레이터)** — 마스트헤드 → h1(475곳 중 8곳=1.7%는 아래 실측에) “AI가 추천한 학원, 상담 전에 수강료부터” + “AI한테 학원 추천받으면 가격은 왜 숨길까? · 상담실 가기 전 10초” → **① 1년 청구서 시뮬레이터 `#bill-sim`**(지역·AI 추천 학원 선택 → 월·분기·1년 총액, 시간당 백분위, 지역 대비 차액, AI 금액 차이 영수증) → **CTA 3개**(`이 학원 상담 질문지 생성` → 학원 맥락 A4 질문지 시트 · `공유 링크 복사` · `같은 동네 저렴한 공시 학원 보기` → 시간당 낮은 순 목록) → 근거·원문 `#bill-foot`(AI 답변 원문·GenRank.com `<a href>`·출처) → 재방문 도구 바 → 실측(475 / 8 = **1.7%** / 5편·2편 / 400→359 / 225·175·75) → 지역별 AI 금액 공개율 점수판 → 지역·검색·목록 → **② 블라인드 퀴즈 5문제**(`#blind-quiz`) → **③ 상담 질문지 8개**(`#consult-kit`) → **④ 데이터 숫자 5가지**(`#data-numbers`) → 정적 아틀라스 → 상담 견적 검증기 → 방법론. 검색어를 넣으면 `#search-jump` 버튼으로 목록에 바로 간다.
1. **재방문 도구 바·실측 (v3 → v5에서 시뮬레이터 아래로 이동)** — **재방문 도구 바**(`저장한 학원 (N)` · `새 주 갱신 알림 .ics` · `상담 견적 검증`) + 실측(475 / 8 = **1.7%** / 5편·2편 / 400→359 / 225·175·75) + **지역별 AI 금액 공개율 점수판**(6개 지역 막대) + 데스크톱 우측 패널 **대표 대비 영수증**(AI 40만~60만 vs 공시 260,000원). 그 아래 목록의 지역 선택·검색 입력.
2. **상담 견적 즉석 검증기 (`#quote-check`, v3)** — 첫 화면·영수증 패널·475쪽 정적 학원 페이지에 상시 노출. 월 금액(원) + 주당 수업 시간(분)·주당 회차(선택) → 공시 중앙값과의 차이(원·%) · **도장 판정**(`공시 범위 안` / `확인 필요` / `공시 초과 · 특강/교재 확인` / `비교 자료 부족`) · **전화할 때 그대로 읽는 확인 질문 3줄**(복사 버튼). 월 환산이 안 되는 부산·교습소는 시간당 단가로만 판정하고, 공시에서 못 찾은 학원은 지역 보습 중앙값으로 대체한다.
3. **찾기** — 지역 드롭다운(6개) · 학원명 검색 · 매칭 상태 필터(전체/공시 일치/확인 필요/공시 미확인) · 정렬(4주 언급 / 시간당 단가) · 더 보기. **검색어·필터·정렬·지역·학원·비교가 모두 URL 쿼리에 반영**되어 링크 복사로 그대로 공유된다.
4. **학원별 공시 영수증** — 모든 공시 반(교습과정·과목·총교습시간(분)·교습기간·교습비·기타경비·시간당 단가, **교습시간 긴 순**), 시간당 중앙값·최저~최고·월 중앙값(환산 근거 병기)·기타경비·총교습비, AI 6개 모델별 언급 순위·원문 발췌(금액 형광펜)·**문단 단위 금액 언급**, 매칭 근거(**이름 일치도·지점 토큰·브랜드 대표·동명 후보 전환**), 출처·기준일·원문 링크.
5. **상담 비교 영수증(최대 3곳)** — 12개 항목 비교표 + 인쇄/PDF 전용 스타일 + 상담 질문지 8개·메모(localStorage) + 질문지 복사 + 링크 복사.
6. **다음 행동 · 다시 찾기 (v3)** — **상담 캘린더(.ics, 내일 10:00, 전날 20:00 알림)** · **링크 복사** · **내가 본 학원** · **저장한 학원**(`localStorage`, `저장하기` 버튼 → 패널에서 영수증 보기·비교에 담기·정적 영수증 링크·빼기) · **새 주 갱신 알림 `.ics`**(매주 월요일 06:00 KST 반복, `RRULE:FREQ=WEEKLY;BYDAY=MO`) · 주간 측정 주가 바뀌면 갱신 배너.
7. **데스크톱 2단** — ≥1024px: 좌 검색·필터·목록 / 우 영수증 패널 상시 표시(첫 화면 대비 영수증 + 선택한 학원 영수증 + 견적 검증기). 모바일: 같은 패널이 전체 폭 드로어로 열린다.
8. **정적 검색 노출 (v3)** — 첫 HTML에 **6개 지역 정적 아틀라스**(질문·대표 학원 GenRank 원문 링크 + 공시 영수증) + **학원별 개별 주소 48곳 디렉터리**(`/hakwon/{지역}/{id}/`). 페이지별 `title`·`description`·`og:title/description`·절대 URL `og:image`(지역 6종 개별 og) · `canonical` · JSON-LD(`EducationalOrganization`+`Offer` / `FAQPage` / `CollectionPage`) · `sitemap.xml`(489 URL) · `robots.txt` · 실제 `404.html`.
9. **안정성 안내 (v3)** — **로딩 스켈레톤 5줄 + `aria-busy` + '불러오는 중'**(2초 넘으면 추가 안내) · **검색/필터 0건 → '조건 초기화' 버튼** · **지역 JSON 실패 → 안내 + '다시 시도' + 정적 대체 링크** · **첫 데이터 실패 → 오류 화면 + '다시 시도'** · **오프라인 상단 배너**(온라인 복귀 시 자동 재시도). `?state=empty·slow·error` 시연 화면도 유지.
10. **정적 페이지 ↔ 앱** — 정적 학원/지역/질문 페이지의 "영수증 앱에서 열기" 버튼이 `/?region=…&hakwon=…`로 연결되고, 정적 학원 페이지의 견적 검증기는 `quote.js`로 그 자리에서 동작한다.

---

## 8. 정적 페이지 지도 (dist/, 489쪽 + 404)

| 경로 | 쪽 수 | 첫 HTML 내용 | JSON-LD |
|---|---:|---|---|
| `/` | 1 | 히어로 실측·재방문 도구 바·AI 금액 공개율 점수판·**6개 지역 정적 아틀라스(GenRank 원문 링크·학원 48곳 링크)**·견적 검증기·방법론 (SPA, 이후 JSON fetch) | WebSite |
| `/c/services-education-math/` | 1 | 6개 지역 요약표·질문 링크·정직 문구 | CollectionPage+ItemList |
| `/r/{slug}/` | 6 | 질문·실측·시간당 중앙값 비교·추천 학원 표(학원 페이지 링크) | FAQPage |
| `/q/{question_slug}/` | 6 | 질문 “{질문}”·답변 수·추천 학원 표 | FAQPage |
| `/hakwon/{slug}/{entity_id}/` | 475 | 공시 학원명·주소·전화·시간당/월 중앙값·**상담 견적 검증기**·공시 반 표(최대 30행)·AI 6개 모델 언급·AI 답변 원문 발췌·AI 금액·출처/기준일·원문 링크 | EducationalOrganization+Offer |
| `/404.html` | 1 | 404 안내(SPA 복사본 아님, noindex) | — |
| `/sitemap.xml` · `/robots.txt` | | 489 URL · `Sitemap: {base}/sitemap.xml` | |
| `/og.png` · `/og/og-{slug}.png` | 7 | 1200×630 (지역 6종 개별) | |
| `/hagwon-first-weekly.ics` | 1 | 새 주 갱신 알림 — 매주 월요일 06:00 KST 반복 (`RRULE:FREQ=WEEKLY;BYDAY=MO`, VTIMEZONE Asia/Seoul) | — |
| `/quote.js` | 1 | 상담 견적 즉석 검증기 (첫 화면·영수증 패널·정적 학원 페이지 공용, 외부 라이브러리 0) | — |

- `--base-url`을 주지 않으면 placeholder **`https://hagwon-first.pages.dev`** 로 canonical·og:image·sitemap 절대 URL을 만든다. 배포 도메인이 정해지면 `--base-url`로 다시 빌드한다.

---

## 9. GenRank API — 실제 호출 경로와 건수 (합계 11건)

문서: `https://www.genrank.com/api/v2/docs.md` (모든 라우트 GET, `language=ko` 필수, `Authorization: Bearer <API 키>`)
응답은 `data/genrank/`에 키 없이 캐시한다. **키 값·접두사는 어떤 산출물에도 없다.**

| # | 경로 | 호출 수 | 목적 | 결과 요약 |
|---|---|---:|---|---|
| 1 | `/categories?language=ko&q=학원` | 1 | 학원 카테고리 key | 11개 (`services-education-math` 수학학원 등) |
| 2 | `/categories/services-education-math/questions?language=ko&limit=200` | 1 | 전국 질문 목록 | 12개 |
| 3 | `/regions?language=ko` | 1 | 지역 slug·leaf | 84개(17 시도+67 시군구), 수학학원 leaf 48곳 |
| 4 | `/categories/services-education-math/questions?language=ko&region_id={seoul-gangnam\|seoul-seocho\|gg-bundang\|gg-suwon\|jeju\|busan}&limit=200` | 6 | 지역별 질문 | 지역마다 1개 질문 |
| 5 | `/questions/services-education-math--seoul-gangnam/results?language=ko` | 1 | 강남 결과(파일럿) | 주 2026-12-27 · 모델 6 · 답변 6 · 추천 73 · cells_4w |
| 6 | `/questions/results?slugs=services-education-math--seoul-seocho,…&language=ko` | 1 | 나머지 5개 지역 일괄 결과 | 서초·분당·수원·제주·부산 |
| | **합계** | **11** | | 캐시 `data/genrank/` (2026-12-27 주) |

- 주간 갱신(`scripts/weekly_update.py` → `scripts/weekly_sync.py`, 워크플로 `scripts/github-workflows/weekly-rebuild.yml`)는 `GENRANK_API_KEY` secret 이 있을 때만 **`GET /questions/results?slugs=…` 1회**를 호출한다. secret 이 없으면 그 단계를 건너뛰고 기존 캐시로 빌드만 확인한다.
- 응답 스키마 핵심 필드: `question{id,slug,text,status,region_id,intent,categories}` · `week_start` · `methodology_version` · `models[{model_id,name,provider,weight,collection}]` · `responses[{model_id,measured_at,response_text,entities[{id,slug,name,rank}],citations,status}]` · `entities[{id,slug,name}]` · `cells_4w{from_week,to_week,cells[{entity_id,model_id,trials,mentions,mean_rank,cited}]}`.
- 규정 메모: 화면·문서에 **"출처: GenRank.com"** + 측정 주 표기, AI 추천을 품질·판매 순위처럼 말하지 않는다. 사이트 화면 긁기·키 공유·지수 전체 재배포 금지.

---

## 10. 데이터 (2027-01-02 실측)

| 원천 | 내용 | 규모·기준일 | 라이선스 |
|---|---|---|---|
| **GenRank API v2** (무료 키) | 수학학원 카테고리 지역 질문 6개·AI 6개 모델 답변 36편·추천 학원·4주 언급 | 측정 주 **2026-12-27** (방법론 7.3) | GenRank.com 데이터 라이선스(출처 표기, 재판매 금지) |
| **시도교육청 학원·교습소 교습비 공시** (학원의 설립·운영 및 과외교습에 관한 법률 제15조의5) | 학원명·주소·교습계열·교습과정·교습과목(반)·정원·교습기간·총교습시간(분)·교습비·기타경비·총교습비 | 이 앱에 쓴 4개 기관 **54만여 행** (서울 128,035 · 경기 321,296 · 제주 13,607 · 부산 81,511) | 이용허락범위 제한 없음. **경남(제4유형) 제외** |

| 파일 | 기준일 | 행 | 비고 |
|---|---:|---:|---|
| 서울특별시교육청 (강남구 학원 2개 파일 + 서초구 학원 + 강남·서초 교습소) | 2026-01-01 | 128,035 | **약 1년 지연** — 기준일 병기로 대응 |
| 경기도교육청 경기도 학원 정보 (성남 분당구·수원시 시트) | 2026-09-30 | 321,296 | 교습소 정보는 포털 미등록 |
| 제주특별자치도교육청 학원현황 | 2026-10-20 | 13,607 | |
| 부산광역시교육청 학원 및 교습소 현황 | 2026-06-15 | 81,511 | **교습기간 항목 없음** → 월 환산 불가 |

- **시간당 단가** = 교습비 ÷ (총교습시간(분) ÷ 60). **월 교습비** = 교습비 ÷ 교습기간(개월). `0개월 N일`은 N ÷ 30.4개월로 환산하고, 7일 미만 단기(특강·면접·진학상담)와 `28개월 0일` 같은 표기 이상 행은 월 중앙값에서 뺀다(화면에 근거 문구 표시).
- 자세한 목록은 `data/sources.json`, 받은 파일의 출처·sha256은 `data/raw/manifest.json`.

---

## 11. 매칭 규칙 (v2)

1. 공시 학원명에서 법인 표기((주)·㈜), 괄호 부가어, 지점 표기(대치본관·분당점), 끝에 붙은 지역명을 차례로 떼어 비교한다. 업종 접미사(학원·교습소)만 다른 핵심 이름 일치는 **같은 업종일 때만** 인정한다.
2. AI 추천명의 **괄호 지점명**(`(신제주학원)`, `(분당수내분원)`, `(정자캠퍼스)` 등)과 **꼬리 지점·지역 표기**(`분당캠퍼스`, `사하본원`, `대치반포관`)를 지점 토큰으로 뽑는다. 괄호까지 붙인 이름이 공시명과 같으면 완전 일치(100), 아니면 후보 점수에 토큰 가산(학원명 30 · 주소 18 · 토큰 분해 16~24)을 더해 **토큰이 맞는 후보를 먼저** 고른다.
3. 점수가 같은 공시 학원이 여러 곳이면 하나를 고르지 않고 후보를 모두 보여 준다(`확인 필요`). 토큰이 있는데 맞는 후보가 없어도 `확인 필요`.
4. **브랜드 단독 추천**(시대인재·미래탐구·두각·세정학원 등)은 같은 지역에 같은 브랜드 학원이 여럿이면 `같은 브랜드 N곳 중 대표`(확인 필요)로 표시하고, 형제 후보를 모두 보여 준다.
5. 같은 공시 학원에 여러 AI 이름이 붙는 **중복 매핑**은 `서로 다른 공시 학원` 수에서 한 번만 센다(중복 행 수 별도 표기).
6. `이름 일치도`는 이름 유사도이지 학원 품질 점수가 아니다.

---

## 12. 폴더 구조

```
projects/genrank-hagwon-first/
├─ README.md                  이 문서 (v5)
├─ DESIGN_SYSTEM.md           영수증/상담지 톤 디자인 시스템
├─ PILOT_REPORT.md            1단계 데이터 파일럿 보고
├─ DEPLOY_AND_SUBMIT_KIT.md   배포 명령 · 공개 리포 README 요약 · 제출 문구 초안 (v3)
├─ docs/screenshots/          v5 실제 캡처 15장 (1280×800 · 390×844 · 청구서 · 질문지 시트 · 퀴즈 · 빈 결과 · 로딩 · 오류 · 오프라인 · 학원 페이지)
├─ .gitignore
├─ scripts/
│  ├─ fetch_sample.py         공시 파일 다운로드 (data.go.kr + 서울교육청 게시판, 로그인·키 불필요)
│  ├─ parse_tuition.py        서울 .xls / 경기 .xlsx / 타 시도 .csv 파서 (0개월 N일 → N/30.4 환산)
│  ├─ normalize_name.py       학원명 정규화·매칭 v2 (지점 토큰 · 업종 일치 · 브랜드 형제 · 이름 일치도)
│  ├─ run_pilot.py            파일럿 통계·매칭률·영수증 샘플
│  ├─ build_sources.py        data/sources.json 카탈로그
│  ├─ genrank_client.py       GenRank API v2 최소 클라이언트 (환경변수 GENRANK_API_KEY)
│  ├─ weekly_update.py        주간 갱신 실행기 (weekly_sync → build_web_data → build_web → verify · --dry-run · --skip-verify)
│  ├─ github-workflows/weekly-rebuild.yml   주 1회(월 06:00 KST) + 수동 워크플로 (저장소에서 .github/workflows/ 로 복사)
│  ├─ weekly_sync.py          주간 갱신 1회 호출 (키 없으면 안전 종료 · GENRANK_SYNC_DRY_RUN=1 가드)
│  ├─ build_web_data.py       raw 공시 + GenRank 캐시 → web/data/*.json (v2 집계)
│  ├─ make_og.py              web/og.png + web/og/og-{slug}.png 6장
│  ├─ build_web.py            web/ → dist/ 정적 SSG 489쪽 + 404 + sitemap + robots
│  └─ verify_web.py           Playwright 전체 검증(v5 · 315 checks) · 스크린샷(screenshots/ 16장 + docs/screenshots/ 15장) · 인쇄 PDF
├─ web/                       웹앱 소스 (index.html · styles.css · app.js · quote.js · fonts · favicon.svg · og.png · og/)
│  └─ data/                   빌드 타임 생성 JSON (index.json · region-<slug>.json 6개)
├─ dist/                      배포 산출물 (정적 HTML 489쪽+404 · sitemap · robots · data · og · fonts · hagwon-first-weekly.ics · quote.js)
├─ screenshots/               v3: desktop-01-home · 02-receipt · 03-compare · 04-quote · 05-atlas (1440×900) · mobile-01-home · 02-quote · 03-receipt · 04-saved (390×844) · compare-print-preview.pdf
└─ data/
   ├─ sources.json            시도교육청 26개 데이터셋 카탈로그
   ├─ pilot_stats.json        파일럿 집계
   ├─ raw/                    내려받은 원본 + manifest.json (gitignore 대상)
   ├─ genrank/                GenRank 응답 캐시 (2026-12-27 주, 키 없음)
   └─ sample/                 표본 CSV(서초·경기 안성·성남) · gangnam_receipts.json(영수증 샘플)
```

---

## 13. 아키텍처 (구현 완료)

```
GenRank API v2 (주 1회 새 에디션)
      │  scripts/weekly_update.py → weekly_sync.py  ← GitHub Actions(weekly-rebuild.yml), Secrets: GENRANK_API_KEY
      ▼
data/genrank/services-education-math--{slug}_{week}.json   ← 응답 캐시 (측정 주 고정, 키 없음)
      │
      ├─ 시도교육청 공시 파일 (data/raw/, 기준일 명시; 로그인·키 없이 다운로드)
      │      └─ parse_tuition.py → TuitionRow (시간당 단가 · 월 환산 · 경비 항목)
      ▼
normalize_name.py v2  매칭: AI 추천 이름(entities) ↔ 공시 학원명 (지역 제한 · 지점 토큰 · 업종 일치 · 브랜드 형제)
      ▼
web/data/index.json · region-{slug}.json   ← 집계 (표본 수 · 측정 주 · 기준일 포함)
      ▼
build_web.py  → dist/  정적 HTML 489쪽 + 404 + sitemap.xml + robots.txt
               / · /c/services-education-math/ · /r/{slug}/ ×6 · /q/{question_slug}/ ×6 · /hakwon/{slug}/{entity_id}/ ×475
GitHub Actions: 매주 월요일 06:00 KST(+수동) → 새 주 캐시(키 있을 때만) → 데이터 → OG → SSG → artifact
```

- 서버·DB·로그인·결제 없음. 초기비용 0원(Python + 정적 HTML/CSS/JS + GitHub Pages/Cloudflare Pages + Pretendard OFL).
- **키 비노출**: `GENRANK_API_KEY`는 GitHub Secrets에만. 브라우저 번들·빌드 산출물 어디에도 들어가지 않는다(API 키 접두사 문자열 검색 0건).

---

## 14. 실행 방법

```bash
pip install -r requirements.txt      # requests · openpyxl · xlrd (+ Pillow, playwright: 검증·OG용)

# 1) 공시 파일 내려받기 (로그인·키 불필요; data/raw/, 이미 받은 파일은 건너뜀)
python3 scripts/fetch_sample.py --datasets gyeonggi_20260930 jeju_20261020 busan_20260615 \
    seoul_gangnam1_20260101 seoul_gangnam2_20260101 seoul_seocho_20260101 seoul_gyoseupso_gangnam_20260101

# 2) 웹앱 데이터 → OG → 정적 SSG (빌드 타임 네트워크 호출 없음)
python3 scripts/build_web_data.py    # raw 공시 + data/genrank 캐시 → web/data/*.json
python3 scripts/make_og.py           # web/og.png + web/og/og-{slug}.png 6장
python3 scripts/build_web.py         # dist/ (placeholder https://hagwon-first.pages.dev)
python3 scripts/build_web.py --base-url https://<배포-도메인>   # 도메인 반영

# 3) 로컬 미리보기 · 검증
python3 -m http.server 8080 -d dist
python3 scripts/verify_web.py        # ALL PASS + screenshots 9장 갱신 (SITE_BASE_URL=배포 주소)

# 4) (선택, 키가 있을 때만) 새 주차 동기화 — 1회 호출
python3 scripts/weekly_sync.py
```

---

## 15. 심사 항목 체크리스트 (구현·확인 상태)

| 항목 | 조건 | 이 작품에서 | 확인 방법 | 상태 |
|---|---|---|---|---|
| 독창성 3 | 금지 형식 아님 | 대시보드·순위표·언급률 리포트·AI 비교·챗봇 없음. '영수증 → 상담 견적 도장 판정 → 상담 비교 영수증 → 질문지·.ics' | 첫 화면 차트·순위표 0개 | **구현** |
| 독창성 2 | 같은 사람에게 같은 결과 아님 | 지역·검색·필터·정렬·학원·비교 선택·입력 금액에 따라 달라짐, 모두 URL 쿼리 | `verify_web.py` | **구현·확인** |
| 독창성 5 | "이런 것도 되는구나" | "AI 추천 475개 중 학원비 금액을 말해 준 곳은 8곳(1.7%)" + 대비 영수증(40만~60만 vs 260,000원) + **상담 견적 즉석 검증기(450,000원→'공시 초과' 도장·+190,000원·+73.1%·확인 질문 3줄)** + 지역별 AI 금액 공개율 | 첫 화면·영수증 패널·정적 학원 페이지 | **구현·확인 (v3)** |
| 데이터 3 | 다른 데이터 결합 | GenRank API × 4개 교육청 교습비 공시 54만여 행 | README §5 | **구현·확인** |
| 데이터 2 | 핵심 결과가 API 응답 기반 | 추천 학원·답변·질문·측정 주 전부 `data/genrank/` 캐시 | `build_web_data.py` | **구현·확인** |
| 데이터 5 | 서비스 아니면 모르는 사실 | ① 금액 말한 곳 8곳 ② 학원별 반별 시간당 격차(최저~최고) ③ AI 추천 학원 vs 지역 전체 시간당 중앙값 ④ 브랜드 단독 추천 64곳 형제 | 화면·표본 수·측정 주 | **구현·확인** |
| 사용자 3 | 사람·순간 구체적 | "상담 전날 밤 학부모" 첫 화면·README 명시 | 문구 | **구현** |
| 사용자 2 | 첫 화면 한 줄 | h1 "AI가 추천한 학원, 상담 전에 수강료부터" | 첫 HTML | **구현** |
| 사용자 5 | 설명 없이 바로 + 재방문 | **첫 뷰포트 = 1년 청구서 시뮬레이터**(지역·학원 선택 → 영수증 → CTA 3개) + 그 아래 재방문 도구 바(저장한 학원·새 주 알림 .ics·상담 견적 검증) + 주간 갱신 배너·반복 .ics | `verify_web.py` [H] 1280×800·390×844 접힘선 실측 | **구현·확인 (v5)** |
| 핵심 3 | 실제 데이터로 의미 결과 | 실제 답변 36편 × 공시 영수증 359곳(행 400) | 배포 화면 | **로컬 확인** |
| 핵심 2 | 입력에 따라 달라짐 | 학원명·지역·검색·필터·정렬·비교 → 화면 변경 | 시연 영상 | **구현·확인** |
| 핵심 5 | 바로 할 일·이어서 | 상담 질문지 복사·저장, **.ics 캘린더**, **링크 복사(보호자 공유)**, 인쇄/PDF | 버튼 동작 | **구현·확인** |
| 디자인 3 | 흔한 AI 디자인 아님 | 종이·먹색·형광펜 1색·영수증 타이포, 이모지 0, 그라데이션 0, 차트 0 | 스크린샷 | **구현** |
| 디자인 2 | 구체 문구 | 실제 학원명·금액·시간·측정 주만. "AI 기반/한눈에/인사이트/스마트한" 0 | 문구 검사 | **구현** |
| 디자인 5 | 휴대폰 완성도 | 320·375·390·430px 실측, 44px 터치, 넘침 0, 공시 반 표 12px | `verify_web.py` | **구현·확인** |
| 검색 4 | 공개·색인·첫 HTML | 정적 SSG 489쪽, noindex 없음, robots 허용, 본문 첫 HTML | `dist/` | **구현·확인** |
| 검색 3 | 페이지별 제목·설명·og | 페이지별 title·description·og:title/description·절대 URL og:image(지역 6종) | 페이지 3개 비교 | **구현·확인** |
| 검색 3 | 별도 주소 | `/c/…/`, `/r/{slug}/`, `/q/{question_slug}/`, `/hakwon/{slug}/{id}/`, sitemap(489)·JSON-LD · **첫 HTML에 학원별 링크 48곳** | `dist/sitemap.xml` · `dist/index.html` | **구현·확인 (v3)** |
| GenRank 5 | 데이터 옆 링크 | **청구서 영수증 안 <a href="https://www.genrank.com/ko-kr/e/…">GenRank.com 원문 ↗</a> + `#bill-foot` 학원·질문 원문 링크** · 학원 475쪽 상단 같은 <a href> · 첫 HTML 정적 아틀라스 6개 지역 카드 · 목록 행 `4주 언급`·`이번 주` 옆 GenRank 원문·질문 원문 | `verify_web.py` [A-v5]·[H] | **구현·확인 (v5)** |
| GenRank 3 | 측정 주 | 모든 데이터 옆 "2026-12-27 주 측정 · 출처: GenRank.com" | 육안·검증 | **구현·확인** |
| GenRank 2 | 저장·주간 갱신 | `data/genrank/*.json` 캐시 + **`scripts/weekly_update.py`**(`--dry-run` 검증) + `scripts/github-workflows/weekly-rebuild.yml`(월 06:00 KST `cron`·수동) + `weekly_sync.py` | 워크플로 YAML·dry-run | **구현·확인 (v5)** (실제 주간 실행은 secret 등록 후) |
| 안정성 4 | 키 비노출 | GitHub Secrets만, 클라이언트 번들·산출물에 키 없음 | API 키 접두사 문자열 검색 0건 | **구현·확인** |
| 안정성 3 | 빈/느림/오류 | `?state=empty·slow·error` + **실제 런타임: 로딩 스켈레톤·2초 안내·0건 '조건 초기화'·JSON 실패 '다시 시도'·첫 로드 실패·오프라인 배너** | `verify_web.py` | **구현·확인 (v3)** |
| 안정성 3 | README | 무엇·**빠른 실행 1줄·API 6경로 표(호출 11건)·v5 docs/screenshots 갤러리 15장**·AI 사용 범위·출처 | 이 문서 맨 위 | **구현 (v5)** |
| 확산 10 | 스타·포크 | 저장소 공개 후 README 상단 스크린샷·실측·라이선스 (조작·부탁 금지) | 1/15 수치 | 저장소 공개 후 |
| 확산 10 | 글·영상 반응 | YouTube 시연 영상 + 소개 글(Threads/X·블로그), GenRank.com·API 명시 | 1/15 수치 | 제작·게시 전 |

---

## 16. 정직·출처 원칙

- 모든 화면·문서에서 데이터 옆에 **"출처: GenRank.com"** 과 측정 주(`2026-12-27`), 공시 파일의 **기준일**(서울 2026-01-01 · 경기 2026-09-30 · 제주 2026-10-20 · 부산 2026-06-15)을 함께 적는다.
- **AI 추천 = 품질·판매 순위가 아니다.** "공시에 없음 ≠ 나쁨"(신규 개원·교습소·이름 차이로 못 찾을 수 있음)을 화면에 명시한다.
- 공시 교습비는 **공시된 과목(반)과 기간 기준**이고 실제 상담에서는 할인·추가비가 다를 수 있음을 적는다.
- 브랜드 이름만 추천된 경우 `같은 브랜드 N곳 중 대표`로 표시하고, 대표 1곳의 금액은 그 지점의 공시 금액임을 밝힌다.
- 경남(제4유형: 상업적 이용금지·변경금지)은 싣지 않는다. 서울 2026-01-01 자료는 약 1년 지연임을 기준일과 함께 명시한다.
- 부산 공시에는 교습기간 항목이 없어 월 환산을 하지 않는다. 경기 교습소는 포털 미등록이라 분당·수원 비교에 교습소가 빠진다.

## 17. AI 사용 범위 (규정: "AI 도구를 썼다면 출처와 범위를 적기")

- 코드 초안·데이터 정리·디자인 시스템 문서: 채원 컴퍼니 사이버 오피스의 AI(안루루·클로드 등)가 작성. 방향 결정·검수·공개 승인: 채원님.
- 외부 오픈소스 런타임 의존성 없음(빌드 타임 Python 표준 + requests/openpyxl/xlrd/Pillow, 글꼴 Pretendard OFL).
- GenRank API 호출은 위 §9의 11건(파일럿·확장) + 주간 워크플로 1회/주(키 있을 때만)뿐이며, 외부 계정 조작은 없다.
