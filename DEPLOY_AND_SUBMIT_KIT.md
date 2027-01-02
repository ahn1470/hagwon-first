# DEPLOY_AND_SUBMIT_KIT — 「학원비 먼저」 v5 (첫 화면 개편·감점 5곳 보완·전면 자체검증)

> 2027-01-04 00:00 KST 이후 재제출용. 2차 예선 58.5/80(v4)에서 새로 깎인 5곳(**사용자와 문제 5.0** · **디자인과 만듦새 4.8** · **검색 노출 9.0** · **GenRank.com 연결 8.5** · **안정성 9.0**)을 정면 보완하고 v4 강점(**데이터의 새 쓰임 9.2**)을 유지했습니다. 아래 v4·v3·v2 기록은 그대로 두고 맨 앞에 v5를 더했습니다.

---

## 0-v5. v5 상태 — 2027-01-04 00:00 KST 재제출용 (2027-01-03 작성)

| 항목 | 상태 |
|---|---|
| **v5 새 커밋** | `35a1bcf3fdba1ea0add7e5646f57888fd05ec4d1` — https://github.com/ahn1470/hagwon-first/commit/35a1bcf3fdba1ea0add7e5646f57888fd05ec4d1 |
| 라이브 배포 | ✅ https://ahn1470.github.io/hagwon-first/ (GitHub Pages `gh-pages`, v5 dist 514파일 · 22.90 MB) |
| 정적 빌드 | ✅ `dist/` HTML 489쪽 + 404 · 파일 514개 · 22.90 MB · 순수 HTML/CSS/JS · 외부 유료 API 0 |
| 로컬 검증 | ✅ `SITE_BASE_URL=https://ahn1470.github.io/hagwon-first python3 scripts/verify_web.py` — **315 checks ALL PASS**, 콘솔 에러 0 · 실패 요청 0 · API 키 접두사 0건 (전문 로그 `docs/verify_web_v5_output.txt`) |
| v5 변경 ① 첫 화면 | ✅ h1 → **`#bill-sim` 1년 청구서 시뮬레이터**(지역·학원 선택 → 월 260,000원→분기 780,000원→1년 3,120,000원 · 시간당 12,381원/강남 66곳 중 1위·상위 1.5% · 강남 보습 대비 -90,000원·-25.7% · AI 40만~60만 원 대비 +54~131%) → **CTA 3개**. 1280×800: 선택·1년 총액·판정·CTA 3개 모두 접힘선 안(bottom ≤ 800). 390×844: 선택·1년 총액·판정·상담 질문지 CTA bottom ≤ 844. 재방문 바·실측 통계·공개율 점수판·목록은 아래로 이동 |
| v5 변경 ② CTA 3개 | ✅ `이 학원 상담 질문지 생성`(해법수학해법영어학원·월 260,000원·1년 3,120,000원 맥락이 박힌 8문항 A4 질문지 시트) · `공유 링크 복사`(`?region=seoul-gangnam&bill=…` + 카드 문구) · `같은 동네 저렴한 공시 학원 보기`(시간당 낮은 순 정렬 12,381원→ + 목록 이동) |
| v5 변경 ③ 디자인 증거 | ✅ `docs/screenshots/` 실제 Chromium 캡처 15장(1280×800 첫 화면 · 390×844 첫 화면 · 청구서 변경 · 질문지 시트 · 저렴한 목록 · 퀴즈 · 상담 질문지 · 빈 결과 · 로딩 스켈레톤 · 오류 재시도 · 오프라인 배너 · 학원 정적 페이지) + `README.md` 상단 임베드 · `<style id="hf-v5-responsive">`(토큰 `--paper:#FBF9F4`·`--ink:#141414`·`--marker:#FFE45C`, `clamp()`, `@media`, 44px 터치) |
| v5 변경 ④ 개별 학원 URL | ✅ `/hakwon/{지역}/{id}/` 475쪽 · 475개 URL HTTP 200 · 고유 title 475 · 고유 canonical 475 · 고유 description 475 · JSON-LD `EducationalOrganization`+`Offer` · `sitemap.xml` 489 URL · 「1년 환산(12개월)」 추가. 예: https://ahn1470.github.io/hagwon-first/hakwon/seoul-gangnam/9f33745a-206a-4f0b-8c1e-a43b93ce9e9a/ · https://ahn1470.github.io/hagwon-first/hakwon/gg-bundang/4c86d55d-489e-485c-a4fd-4209886b7c6f/ · https://ahn1470.github.io/hagwon-first/hakwon/jeju/c3114e1d-c160-496c-9839-226e2fd0cbac/ |
| v5 변경 ⑤ GenRank 연결 | ✅ 청구서 영수증 안 출처 옆 `<a href="https://www.genrank.com/ko-kr/e/…" target="_blank">GenRank.com … 주 원문 ↗</a>` + `#bill-foot` 학원·질문 원문 `<a href>` · 학원 475쪽 상단 데이터 옆 같은 `<a href>` · `scripts/weekly_update.py --dry-run` → `DRY-RUN OK` · 워크플로 `scripts/github-workflows/weekly-rebuild.yml`(매주 월 06:00 KST `cron: 0 21 * * 0`, `workflow_dispatch`, `GENRANK_API_KEY`, gh-pages) |
| v5 변경 ⑥ 안정성 | ✅ 검색 0건 빈 결과 화면(“조건에 맞는 학원이 없습니다” + `조건 초기화`) · 로딩 스켈레톤 5줄 · 실패 `다시 시도` · 오프라인 배너 — 테스트 + `docs/screenshots/desktop-07~10`. (빈 결과에서도 숨겨지지 않던 `더 보기` 버튼 `#more-btn[hidden]` CSS 버그 수정) |
| 키・API | ✅ GenRank API 추가 호출 **0건** (빌드 타임 캐시 재사용 · 브라우저 요청 로그 `/api/` 0) · API 키 접두사 0건 |
| GenRank 제출 버튼 | ⛔ 누르지 않음 (`2027-01-04 00:00 KST` 이후 재제출 가능) |

### 재제출용 작품 설명 (v5 · 1,600~1,950자 · **1909자**)

```text
AI 6개 모델이 추천한 학원 이름 475개 중 학원비 금액을 말한 곳은 8곳(1.7%)뿐이었습니다. 「학원비 먼저」는 AI가 추천한 학원의 시도교육청 공시 교습비를 이름으로 맞춰 '1년 학원비 청구서'로 계산하는 무료 정적 웹앱입니다.

[첫 화면 = 1년 청구서 시뮬레이터] h1 바로 아래에서 지역·AI 추천 학원을 고르면 영수증이 바로 나옵니다. 월 260,000원→분기 780,000원→1년 3,120,000원, 시간당 12,381원이 강남구 AI 추천 학원 66곳 중 1위(상위 1.5%), 강남 보습 대비 -90,000원(-25.7%), AI가 말한 40만~60만 원과는 +54~131%(1년 4,800,000~7,200,000원 vs 공시 3,120,000원). 결과 아래 CTA 3개 — 이 학원 상담 질문지 생성(학원 이름·금액이 박힌 A4 시트) · 공유 링크 복사(?region=…&bill=…) · 같은 동네 저렴한 공시 학원 보기(시간당 낮은 순 정렬)로 바로 이어집니다.

[데이터 숫자 5가지·블라인드 퀴즈] 475곳 중 금액 언급 8곳(1.7%)·학원별 금액 답 5/36편, 공시 매칭 400개→서로 다른 학원 359곳(월 환산 303·불가 97), 8곳 중 2곳은 AI 금액과 공시가 어긋남, 강남 66곳 시간당 12,381~83,333원(6.7배), 계산 로직(시간당=교습비÷(분÷60), 0개월 N일→N÷30.4개월, 7일 미만 제외, 평균 아닌 중앙값). 블라인드 퀴즈 5문제는 보기 클릭 즉시 채점·해설·점수 공유.

[상담 도구] 상담 질문지 8개 체크(브라우저 저장)·복사·A4 인쇄. 상담에서 들은 월 금액을 공시와 대조하는 견적 검증기(도장 판정: 공시 범위 안/확인 필요/공시 초과·특강/교재 확인 + 확인 질문 3줄). 재방문 도구 바(저장한 학원 localStorage·매주 월 06:00 KST 반복 .ics·상담 견적 검증).

[검색 노출·GenRank 연결] 개별 학원 정적 페이지 475쪽(/hakwon/{지역}/{id}/, 고유 title·description·canonical·JSON-LD Offer) + sitemap.xml 489 URL. 예: https://ahn1470.github.io/hagwon-first/hakwon/seoul-gangnam/9f33745a-206a-4f0b-8c1e-a43b93ce9e9a/ · …/hakwon/gg-bundang/4c86d55d-489e-485c-a4fd-4209886b7c6f/ · …/hakwon/jeju/c3114e1d-c160-496c-9839-226e2fd0cbac/. 청구서 영수증과 학원 페이지 데이터 옆에 클릭 가능한 <a href="https://www.genrank.com/ko-kr/e/…">GenRank.com 원문</a> 링크. 주간 갱신 실행 코드 scripts/weekly_update.py(--dry-run) + scripts/github-workflows/weekly-rebuild.yml(월 06:00 KST). GenRank API는 6경로 11회 빌드 타임 캐시(실행 중 호출 0).

[안정성·디자인] 빈 결과 0건 화면(조건 초기화)·로딩 스켈레톤·실패 다시 시도·오프라인 배너 구현. docs/screenshots/에 실제 캡처 15장(1280×800·390×844·청구서·질문지 시트·퀴즈·빈 결과·오류·오프라인·학원 페이지)을 README 상단에 임베드. head 인라인 <style id="hf-v5-responsive">에 디자인 토큰·clamp()·@media·44px 터치 타깃. 측정 주 2026-12-27·방법론 v7.3, 외부 데이터: 서울·경기·제주·부산교육청 교습비 공시(경남 제외). 출처: GenRank.com. 로그인·결제·광고 없음.

실행: 배포 주소 → 학원 선택 → 1년 청구서 → 상담 질문지 → 퀴즈 → 견적 검증기.
```

- 재제출 양식 값(변경 없음): 작품 이름 `학원비 먼저 — AI가 추천한 학원, 상담 전에 공시 교습비부터` · 커밋 주소 `https://github.com/ahn1470/hagwon-first/commit/35a1bcf3fdba1ea0add7e5646f57888fd05ec4d1` · 배포 `https://ahn1470.github.io/hagwon-first/` · 시연 영상 `https://www.youtube.com/watch?v=za1kOORPhf4` · 소셜 1 `https://www.youtube.com/shorts/rYL3erQ_vQI`
- 제출 경로: `https://www.genrank.com/ko-kr/contest/submit/dev` → 「수정해서 다시 제출」 (참가 번호 1239 안채원). **2027-01-04 00:00 KST 이후에만 재심사**되므로 채원님 확인 후 클릭.
- 측정 주 2026-12-27 · 방법론 v7.3 · 공시 서울 2026-01-01 / 경기 2026-09-30 / 제주 2026-10-20 / 부산 2026-06-15 기준 · 경남(제4유형) 제외 · AI 언급 수는 추천 빈도이며 학원 품질·순위가 아닙니다.

### v5 항목별 자체검증 체크리스트 (전부 PASS · 315 checks)

| # | 점검 | 결과 |
|---|---|---|
| 1 | 로컬 빌드 & SSG | ✅ 489쪽 + 404 · 파일 514 · 22.90 MB · 깨진 링크 0 |
| 2 | 첫 화면 above-the-fold (1280×800) | ✅ `#bill-region`·`#bill-academy`·`.bill-line-total`·`.bill-verdict`·`#bill-consult`·`#bill-share`·`#bill-cheap` bottom ≤ 800 · `docs/screenshots/desktop-01-first-screen-1280x800.png` 육안 확인 |
| 3 | 첫 화면 above-the-fold (390×844) | ✅ 선택(319)·1년 총액(520)·판정(760)·상담 질문지 CTA(821) bottom ≤ 844 · 가로 넘침 0 · `docs/screenshots/mobile-01-first-screen-390x844.png` 육안 확인 |
| 4 | CTA 3개 동작 | ✅ 상담 질문지 시트(학원명·260,000원·3,120,000원·8문항) / 공유 클립보드(`?region=seoul-gangnam&bill=…`) / 시간당 낮은 순 정렬(12,381→12,500→12,646…) |
| 5 | 빈 결과 0건 UI | ✅ `.entry-empty` + `조건 초기화` + `docs/screenshots/desktop-07-empty-result.png` |
| 6 | 개별 학원 URL | ✅ 475/475 HTTP 200 · 고유 title/canonical/description 475/475/475 · sitemap 489 · 예시 3개 |
| 7 | 데이터 옆 GenRank `<a href>` | ✅ 청구서 영수증 1 + `#bill-foot` 2 + 학원 475쪽 상단 1 · 첫 HTML `/e/` 48개+ · `/q/` 6개 |
| 8 | 주간 갱신 스크립트 | ✅ `scripts/weekly_update.py --dry-run` → DRY-RUN OK · `weekly_sync.py` 드라이런 skip · 워크플로 YAML(`cron: 0 21 * * 0`) · 문법 OK |
| 9 | GenRank API 추가 호출 | ✅ 0건 (브라우저 요청 로그 `/api/` 0 · `weekly_sync`는 드라이런만 실행) |
| 10 | 콘솔 에러 · 실패 요청 | ✅ 0 |
| 11 | 라이브 배포 | ✅ main `35a1bcf` push · gh-pages 배포 → https://ahn1470.github.io/hagwon-first/ HTTP 200 · 개별 학원 URL 라이브 200 |
| 12 | 재심사 | ⏳ 2027-01-04 00:00 KST 이후 GenRank 재제출 클릭은 채원님 확인 후 (v5 1차 점수는 아직 없음) |

### v3 → v4 → v5 비교

| 구분 | v3 (59.0) | v4 (58.5) | v5 (재제출용) |
|---|---|---|---|
| 첫 화면 | h1 → 재방문 바 → 실측 통계 → 지역·검색 → 청구서 | (같음) 청구서가 통계·검색 아래 | **h1 → 1년 청구서 시뮬레이터 → CTA 3개**, 통계·재방문 바·목록은 아래 |
| 청구서 | — (v4 신규) | 통계·검색 아래 `#bill-sim` | 첫 화면 above-the-fold + 결과 하단 CTA 3개 + 근거 블록 `#bill-foot` |
| GenRank 링크 | 아틀라스·목록 행·영수증 | (같음) | + **청구서 영수증 안 출처 옆 `<a href>`**, 학원 475쪽 상단 `<a href>` |
| 주간 갱신 코드 | weekly_sync.py | (같음) | + **`scripts/weekly_update.py`(--dry-run)** + 워크플로 YAML |
| 개별 학원 URL | 475쪽 + sitemap | (같음) | **475/475 HTTP 200 · 고유 meta 475 · URL 예시 3개 명시 · 1년 환산** |
| 안정성 화면 | 스켈레톤·재시도·오프라인·빈 결과 | (같음) | + **빈 결과·로딩·오류·오프라인 스크린샷 4장** + `#more-btn[hidden]` 수정 |
| 디자인 증거 | screenshots 9장 | + 청구서·퀴즈·질문지 6장 | + **`docs/screenshots/` 15장 + README 상단 임베드**, `<style id="hf-v5-responsive">` |
| 제출 설명문 | (별도) | 862자 | **1909자** (v4 수치 + v3 복구 문구 + v5 변경·경로·URL) |
| 검증 | 210 checks | 263 checks | **315 checks ALL PASS** |

---

# DEPLOY_AND_SUBMIT_KIT — 「학원비 먼저」 v4 (2차 예선 심사평 보완·재제출 준비)

> 2027-01-03 00:00 KST 이후 재제출용. 2차 예선 심사평(59.0/80)에서 남은 감점 4곳(독창성 3.7 · 데이터의 새 쓰임 6.7 · 사용자와 문제 6.2 · 디자인과 만듦새 5.2)을 정면 보완했습니다. 아래 v3·v2 기록은 그대로 두고, 맨 앞에 v4 재제출 문구를 더했습니다.

---

## 0-v4. v4 상태 — 재제출용 (2027-01-02 밤)

| 항목 | 상태 |
|---|---|
| **v4 새 커밋** | `a816217615b35598f23cd28561e92c9031fa9439` — https://github.com/ahn1470/hagwon-first/commit/a816217615b35598f23cd28561e92c9031fa9439 |
| 라이브 배포 | ✅ https://ahn1470.github.io/hagwon-first/ (GitHub Pages `gh-pages`, v4 dist 514파일·21.08 MB) |
| 정적 빌드 | ✅ `dist/` HTML 489쪽 + 404 · 파일 514개 · 21.08 MB · 순수 HTML/CSS/JS · 외부 유료 API 0 |
| 로컬 검증 | ✅ `SITE_BASE_URL=https://ahn1470.github.io/hagwon-first python3 scripts/verify_web.py` — **263 checks ALL PASS**, 콘솔 에러 0 · 실패 요청 0 · API 키 접두사 0건 |
| v4 스크린샷 | ✅ `desktop-06-bill` · `07-quiz` · `08-consult` (1440×900) · `mobile-05-bill` · `06-quiz` · `07-consult` (390×844) · `checklist-print-preview.pdf` (질문지 A4) + 기존 v3 9장 갱신 |
| v4 킬러 기능 ① 숨은 학원비 1년 청구서 | ✅ `#bill-sim` — 지역·학원 선택 → 공시 교습비로 **월·분기·1년 총액**(해법수학 260,000→780,000→3,120,000원), **시간당 단가 백분위**(강남 66곳 중 1위·상위 1.5%), **지역 보습 중앙값 대비 차액**(-90,000원·-25.7%), **AI 금액과의 차이**(AI 40만~60만 원 vs 공시 260,000원 → +54~131%, 1년 168만~408만 원) → **1클릭 공유**(`?region=…&bill=…` 링크+카드 문구) · 지역/학원 변경 즉시 재계산 · 부산(교습기간 없음)·공시 미확인은 대체 계산과 그 사실을 표시 |
| v4 킬러 기능 ② 블라인드 퀴즈 5문제 | ✅ `#blind-quiz` — 보기 클릭 즉시 채점(초록 정답/빨강 오답)·정답 해설·점수 공유. 정답 수: 8곳(1.7%) · 5편 · 260,000원 · 359곳 · 83,333원/시간(6.7배). 첫 HTML에 문제·보기·해설 사전 렌더 |
| v4 킬러 기능 ③ 상담 질문지 8개 | ✅ `#consult-kit` — 3단계 흐름, 체크 localStorage(비교 영수증과 공유), 질문지 8개 복사, **A4 인쇄 시트**(`#checklist-layer`, 인쇄 시 질문지 1장만) |
| v4 디자인 근거 | ✅ 첫 HTML `<head>`(styles.css 바로 뒤)에 인라인 `<style id="hf-v4-responsive">` — `@media (max-width:1023px/480px/350px)`·`@media (min-width:768px/1024px)`·`clamp()`·`min-height:44px`·`touch-action:manipulation`·grid. 489쪽 전 페이지 공통. 320·375·390·430·768·1024·1280·1440px 가로 넘침 0 |
| v4 데이터 숫자 | ✅ `#data-numbers` — 475/8(1.7%)·5/36편 · 400→359곳(월 환산 303·불가 97) · AI 금액 vs 공시 8곳 중 2곳 어긋남 · 강남 66곳 시간당 12,381~83,333원(6.7배) · 계산 로직(중앙값·0개월 N일 → N÷30.4·7일 미만 제외) |
| 키・API | ✅ GenRank API 추가 호출 **0건** (기존 캐시 재사용) · API 키 접두사 0건 |
| GenRank 제출 버튼 | ⛔ 누르지 않음 (`2027-01-03 00:00 KST` 이후 재제출 가능) |

### 재제출용 작품 설명 (v4 · 1,000자 이내 · 862자)

```text
AI 6개 모델이 추천한 학원 이름 475개 중 학원비 금액을 말한 곳은 8곳(1.7%)뿐이었습니다. 「학원비 먼저」는 AI가 추천한 학원의 시도교육청 공시 교습비를 이름으로 맞춰 '1년 학원비 청구서'로 계산하는 무료 정적 웹앱입니다.

[1년 청구서 시뮬레이터] 학원을 고르면 공시 중앙값으로 월 260,000원→분기 780,000원→1년 3,120,000원을 계산하고, 시간당 12,381원이 강남구 AI 추천 학원 66곳 중 1위(상위 1.5%), 지역 보습 대비 -90,000원(-25.7%), AI가 말한 40만~60만 원과는 +54~131% 차이임을 영수증으로 보여 줍니다. 링크·카드 1클릭 공유, 지역·학원 변경 즉시 재계산.

[블라인드 퀴즈 5문제] 보기 버튼 한 번으로 즉시 채점·정답 해설·점수 공유 — 금액을 말한 8곳/475곳, 공시 매칭 400개→서로 다른 학원 359곳, 강남 AI 추천 66곳 시간당 12,381~83,333원(6.7배), 8곳 중 2곳은 AI 금액과 공시가 어긋남.

[상담 준비] 상담 질문지 8개 체크(브라우저 저장)·복사·A4 인쇄, 상담에서 들은 월 금액을 공시와 대조하는 도장 판정(공시 범위 안/확인 필요/공시 초과), 475쪽 정적 학원 영수증·489쪽 sitemap.

[GenRank 연결] 측정 주 2026-12-27·방법론 v7.3, GET 6경로 11회 빌드 타임 캐시(실행 중 호출 0). 외부 데이터: 서울·경기·제주·부산교육청 교습비 공시(경남 제외). 출처: GenRank.com. 390px 모바일~1280px 데스크톱 반응형, 로그인·결제·광고 없음.

실행: 배포 주소 → 지역 선택 → 1년 청구서 → 블라인드 퀴즈 → 상담 질문지 → 상담 견적 검증기.
```

- 재제출 양식 값(변경 없음): 작품 이름 `학원비 먼저 — AI가 추천한 학원, 상담 전에 수강료부터` · 커밋 주소 `https://github.com/ahn1470/hagwon-first/commit/a816217615b35598f23cd28561e92c9031fa9439` · 배포 `https://ahn1470.github.io/hagwon-first/` · 시연 영상 `https://www.youtube.com/watch?v=za1kOORPhf4` · 소셜 1 `https://www.youtube.com/shorts/rYL3erQ_vQI`
- 심사위원 감점 4곳 대응 요약: ① 독창성 3.7 → 1년 청구서 시뮬레이터·블라인드 퀴즈 ② 데이터의 새 쓰임 6.7 → 데이터 숫자 5가지(2곳 어긋남·6.7배·303/97곳·계산 로직) ③ 사용자와 문제 6.2 → “AI한테 학원 추천받으면 가격은 왜 숨길까?” + 질문지 8개 복사·A4 인쇄 ④ 디자인과 만듦새 5.2 → head 인라인 `<style>`에 @media·clamp()·44px·grid + 구체적 문구.
- 측정 주 2026-12-27 · 방법론 v7.3 · 공시 서울 2026-01-01 / 경기 2026-09-30 / 제주 2026-10-20 / 부산 2026-06-15 기준 · 경남(제4유형) 제외 · AI 언급 수는 추천 빈도이며 학원 품질·순위가 아닙니다.

### v4 제출 결과 (2027-01-03 01:16 KST)

| 항목 | 값 |
|---|---|
| 제출 경로 | `https://www.genrank.com/ko-kr/contest/submit/dev` — 「수정해서 다시 제출」 (참가 번호 1239 안채원, 로그인 유지) |
| 낸 시각 | 2027. 1. 3. 오전 1:16 KST · 접수 직후 상태 「개발 트랙 예선 기다리는 중 — 보통 5분 안에 끝납니다」 → 즉시 재심사 |
| 입력값 | 커밋 주소 `a816217615b35598f23cd28561e92c9031fa9439` · 설명 v4 원문 862 / 2,000자 · 동의 체크. 작품 이름·배포 주소·시연 영상·소셜 1·AI 도구 문구는 기존 값 유지 |
| 참고 | 작품 이름은 폼·기존 제출본 값 `학원비 먼저 — AI가 추천한 학원, 상담 전에 공시 교습비부터`를 그대로 둠 (위 「재제출 양식 값」의 `…수강료부터`는 오기로 판단) |
| 새 1차 점수 | **58.5 / 80** — 상태 「개발 트랙 공개됨」 (v3 59.0 → **−0.5**) |
| 항목별 (v3 → v4) | 독창성 3.7→3.8 · 데이터의 새 쓰임 6.7→**9.2** · 사용자와 문제 6.2→**5.0** · 핵심 기능 9.2→9.2 · 디자인과 만듦새 5.2→4.8 · 검색 노출 9.5→9.0 · GenRank.com 연결 9.0→8.5 · 안정성 9.5→9.0 |
| 심사위원별 (v4) | Claude Haiku 5.5 55.0 · GPT-6 Luna 46.0 · Gemini Decision 2 65.0 · TypeSafe JEV 1.16 57.0 · Nace.AI Drex Max v2 65.0 · Liquid AI d1.3 Ultra 63.0 |
| 새 심평(감점) | 「첫 화면이 통계 설명을 길게 보여 준 뒤 청구서가 나와, 바로 쓰는 구조로는 보기 어렵다」 0/5 · 「실제 화면의 여백·글꼴·색·모바일 완성도 확인 어렵다」 · 「학원마다 별도 주소 근거 미확인」 2.5/3 · 「빈 결과 화면 확인 안 됨」 2/3 · 「새 주 갱신 실행 코드 미확인」 1.3/2 |
| 제출 여유 | 오늘 치 1일 1회 재심사 소진 — 오늘 더 내면 `2027-01-04 00:00 KST`부터 재심사. 마감 `2027-01-11 23:59`, 마감 뒤 마지막 제출본을 AI 6명이 60점으로 재채점 |
| 스크린샷 | `downloads/genrank-dev-submit-2027-01-03/1_form_top_before_submit.png` · `2_form_desc_862_check.png` · `3_resubmitted_v4_confirm.png` · `4_score_v4_58.5.png` · `5_score_v4_breakdown.png` |

---

# DEPLOY_AND_SUBMIT_KIT — 「학원비 먼저」 v3 (예선 심사평 보완·재제출 준비)

> 2027-01-02 v3 기준. 1차 자체점검(v2)과 1차 예선 심사평(52.5/80)의 감점 사유를 모두 반영했습니다. 이 문서 아래 v2 기록은 그대로 두고, 맨 앞에 v3 재제출 문구를 더했습니다.

---

## 0-v3. v3 상태 — 재제출용 (2027-01-02)

| 항목 | 상태 |
|---|---|
| 라이브 배포 | ✅ https://ahn1470.github.io/hagwon-first/ (GitHub Pages `gh-pages`) |
| GitHub | ✅ https://github.com/ahn1470/hagwon-first (`main` 소스 · `gh-pages` 배포) |
| 정적 빌드 | ✅ `dist/` HTML 489쪽 + 404 · 파일 514개 · 19.24 MB · 순수 HTML/CSS/JS · 외부 유료 API 0 |
| 로컬 검증 | ✅ `SITE_BASE_URL=https://ahn1470.github.io/hagwon-first python3 scripts/verify_web.py` — **210 checks ALL PASS**, 콘솔 에러 0 · 실패 요청 0 |
| v3 스크린샷 | ✅ `desktop-01-home` · `02-receipt` · `03-compare` · `04-quote` · `05-atlas` (1440×900) · `mobile-01-home` · `02-quote` · `03-receipt` · `04-saved` (390×844) · `compare-print-preview.pdf` |
| v3 킬러 기능 | ✅ 상담 견적 즉석 검증기(`quote.js` + `#quote-check`) · 재방문 도구 바(저장한 학원 · 새 주 알림 `.ics` 매주 월 06:00 KST · 상담 견적 검증) · 지역별 AI 금액 공개율 점수판 |
| 첫 HTML 정적 연결 | ✅ 6개 지역 아틀라스(GenRank `/q/` 6 · `/e/` 54 · 학원 링크 48곳 · `/c/` 1) + 견적 검증기·재방문 바·점수판 사전 렌더 |
| 런타임 안내 | ✅ 로딩 스켈레톤 · 2초 지연 안내 · 0건 '조건 초기화' · 실패 '다시 시도' · 첫 로드 실패 화면 · 오프라인 배너 |
| 키・API | ✅ GenRank API 추가 호출 **0건** (기존 캐시 재사용) · API 키 접두사 0건 |
| GenRank 제출 버튼 | ⛔ 누르지 않음 (채원님/메인 승인 후) |

### 재제출용 작품 설명 (v3 · 제출란용 · 2,000자 이내)

```text
AI 6개 모델이 추천한 학원 이름 475개 중 학원비 금액을 함께 말한 곳은 8곳(1.7%)뿐이었습니다. 「학원비 먼저」는 AI가 추천한 학원의 시도교육청 공시 교습비를 이름으로 맞춰 학원별 '공시 영수증'으로 보여 주고, 상담 전화에서 들은 월 금액을 공시와 즉시 대조하는 무료 정적 웹앱입니다.

[상담 견적 즉석 검증기] 학원에서 들은 월 금액(원)과 주당 수업 시간(분)·회차를 넣으면 공시 중앙값과의 차이(원·%)를 계산하고, '공시 범위 안 / 확인 필요 / 공시 초과 · 특강/교재 확인' 도장 판정과 전화할 때 그대로 읽는 확인 질문 3줄을 만들어 줍니다. 첫 화면·영수증 패널·475쪽 정적 학원 페이지 모두에서 동작하며, 계산은 브라우저 안에서만 합니다.

[다시 찾을 이유] 첫 화면의 재방문 도구 바에서 저장한 학원(localStorage) 목록 열기·비교에 담기, 매주 월요일 06:00 KST 반복되는 새 주 갱신 알림(.ics) 내려받기, 상담 견적 검증으로 바로 이동할 수 있습니다. 그 아래 지역별 AI 금액 공개율 점수판(강남 1.4% · 서초 0.0% · 분당 5.4% · 수원 2.2% · 제주 2.5% · 부산 0.0% · 전체 8/475 = 1.7%)이 왜 필요한지를 첫 3초에 보여 줍니다.

[GenRank.com 연결·검색 노출] 첫 HTML에 6개 지역 정적 표를 미리 렌더해 지역별 질문 원문과 대표 추천 학원의 GenRank.com 원문 링크를 데이터 바로 옆에 두었고, 학원별 개별 주소(/hakwon/{지역}/{id}/) 48곳과 489쪽 sitemap을 안내합니다.

[안정성] 로딩 스켈레톤, 2초 지연 안내, 검색 0건 '조건 초기화', 데이터 실패 '다시 시도', 오프라인 배너를 실제로 동작합니다. README 맨 위에 로컬 실행 1줄과 GenRank API 6경로(호출 11회, 빌드 타임 캐시)를 정리했습니다. 로그인·결제·광고·서버 없음, API 키 노출 0건.
```

- 측정 주 2026-12-27 · 방법론 v7.3 · 공시 서울 2026-01-01 / 경기 2026-09-30 / 제주 2026-10-20 / 부산 2026-06-15 기준 · 경남(제4유형) 제외 · AI 언급 수는 추천 빈도이며 학원 품질·순위가 아닙니다.

---

> 아래 v2 기록.

---

## 0. 지금 상태 (v2)

| 항목 | 상태 |
|---|---|
| 정적 빌드 | ✅ `dist/` — **HTML 489쪽 + 404** (홈 1 · 카테고리 1 · 지역 6 · 질문 6 · 학원 475), 파일 512개, 약 17.55 MB · 순수 HTML/CSS/JS · 외부 유료 API 0 |
| 정적 SEO | ✅ 페이지별 `title`·`description`·`og:title/description`·**절대 URL `og:image`**(지역 6종 개별 og) · `canonical` · JSON-LD(`EducationalOrganization`+`Offer` / `FAQPage` / `CollectionPage`) · `sitemap.xml` 489 URL · `robots.txt` · 실제 `404.html` |
| 로컬 검증 | ✅ `python3 scripts/verify_web.py` — **141 checks ALL PASS**, 콘솔 에러 0 · 실패 요청 0 |
| 스크린샷 | ✅ `screenshots/desktop-01-home.png` · `desktop-02-receipt.png` · `desktop-03-compare.png` (1440×900) · `mobile-01-home.png` (390×844) |
| 인쇄 미리보기 | ✅ `screenshots/compare-print-preview.pdf` (A4 1장 — 비교표 12항목 + 질문지 8개 + 메모) |
| 데스크톱 2단 | ✅ ≥1024px: 좌 검색·필터·목록 / 우 영수증 패널 상시 표시 + 첫 화면 **대표 대비 영수증**(해법수학: AI 40만~60만 원 vs 공시 260,000원) |
| 모바일 첫 화면 | ✅ 390×844 첫 뷰포트 안에 지역 선택(하단 556px) + 검색 입력(하단 607px), 가로 넘침 0 |
| 주간 갱신 | ✅ `.github/workflows/weekly-rebuild.yml` (매주 월 06:00 KST + 수동 `workflow_dispatch`, `GENRANK_API_KEY` secret 있을 때만 갱신·없으면 안전 종료) + `scripts/weekly_sync.py` |
| 키 비노출 | ✅ 프로젝트 전체·`dist/`·`web/`·`data/genrank/` 에서 API 키 접두사 **0건**. 데이터는 전부 빌드 타임 정적 HTML/JSON |
| 경남 데이터 | ✅ 미포함 (공공데이터포털 제4유형: 상업적 이용 금지·변경 금지 — 앱 방법론에 제외 사유 명시) |
| GitHub push / 배포 / GenRank 제출 | ⛔ 하지 않음 (채원님 결정) |
| 기본 base-url | `--base-url` 미지정 시 placeholder `https://hagwon-first.pages.dev` — 배포 도메인 확정 후 `--base-url`로 재빌드 |

### 이번에 쓴 GenRank API 호출 — 합계 11건 (파일럿 5 + 6개 지역 확장 6)

| # | 경로 | 호출 수 | 캐시 파일 (`data/genrank/`) |
|---|---|---:|---|
| 1 | `GET /categories?language=ko&q=학원` | 1 | `categories_q_hagwon.json` |
| 2 | `GET /categories/services-education-math/questions?language=ko&limit=200` | 1 | `services-education-math_questions_national.json` |
| 3 | `GET /regions?language=ko` | 1 | `regions_ko.json` |
| 4 | `GET /categories/services-education-math/questions?language=ko&region_id={seoul-gangnam\|seoul-seocho\|gg-bundang\|gg-suwon\|jeju\|busan}&limit=200` | 6 | `services-education-math_questions_<slug>.json` |
| 5 | `GET /questions/services-education-math--seoul-gangnam/results?language=ko` | 1 | `services-education-math--seoul-gangnam_2026-12-27.json` |
| 6 | `GET /questions/results?slugs=services-education-math--seoul-seocho,…&language=ko` | 1 | `bulk_results_2026-12-27.json` + 지역별 `services-education-math--<slug>_2026-12-27.json` 5개 |
| | **합계** | **11** | 캐시 주: 2026-12-27 (방법론 v7.3) · 키 없음 |

- 키는 `GENRANK_API_KEY` 환경변수로만 읽었고 어떤 파일·로그·JSON에도 남지 않았다.
- 주간 워크플로는 secret 이 있을 때만 `GET /questions/results?slugs=…` **1회**를 호출한다(없으면 그 단계 skip).
- 문서 내 호출 건수 표기 통일: **합계 11건**(이전 문서의 "5건/6건" 혼재 정리).

### 데이터 확장 결과 v2 (6개 지역 · 질문 6개 · 답변 36편, 측정 주 2026-12-27)

| 지역 | GenRank leaf | 질문 | 추천 이름 | 공시 일치 | 확인 필요 | 공시 미확인 | 서로 다른 학원 | 중복 행 | 학원별 금액 답 | 지역 중간값 답 | 금액 붙은 학원 | 공시 기준일 | 기관 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| 서울 강남구 | `seoul-gangnam` | 강남 수학학원 추천해 줘 | 73 | 27 | 39 | 7 | 58 | 8 | 1/6 | 0/6 | 1 | 2026-01-01 | 서울특별시교육청 |
| 서울 서초구 | `seoul-seocho` | 서초 수학학원 추천해 줘 | 72 | 34 | 22 | 16 | 47 | 9 | 0/6 | 1/6 | 0 | 2026-01-01 | 서울특별시교육청 |
| 경기 성남시 분당구 | `gg-bundang` | 분당 수학학원 추천해 줘 | 56 | 23 | 19 | 14 | 39 | 3 | 2/6 | 0/6 | 3 | 2026-09-30 | 경기도교육청 |
| 경기 수원시 | `gg-suwon` | 수원 수학학원 추천해 줘 | 90 | 50 | 32 | 8 | 72 | 10 | 1/6 | 0/6 | 2 | 2026-09-30 | 경기도교육청 |
| 제주특별자치도 | `jeju` | 제주 수학학원 추천해 줘 | 79 | 41 | 23 | 15 | 59 | 5 | 1/6 | 1/6 | 2 | 2026-10-20 | 제주특별자치도교육청 |
| 부산광역시 | `busan` | 부산 수학학원 추천해 줘 | 105 | 50 | 40 | 15 | 84 | 6 | 0/6 | 0/6 | 0 | 2026-06-15 | 부산광역시교육청 |
| **합계** | | **질문 6개** | **475** | **225** | **175** | **75** | **359** | **41** | **5/36** | **2/36** | **8** | | |

- 공시에서 찾은 추천 이름 **400개**(일치 225 · 확인 필요 175) → 같은 공시 학원에 여러 이름이 붙은 **중복 41행**을 묶으면 **서로 다른 공시 학원 359곳**. 공시 미확인 75개.
- 답변 36편 중 **학원별 금액을 말한 답 5편** · **지역 중간값만 말한 답 2편**(서초 Claude "서초구 월 중간값 330,000원", 제주 Google AI Overviews "신고 교습비 중간값 22만 5천 원") = 금액을 말한 답 7편.
- 금액이 함께 나온 추천 학원 8곳: 해법수학해법영어학원(강남, Naver AI Tab "월 수강료 시세 40만~60만 원") · 지금수학학원(분당, Claude Haiku 5.5 "월 32만원부터") · 기찬수학(분당, GPT-6 Luna) · 수학의힘 분당서현캠퍼스(분당, GPT-6 Luna) · 이자경수학아이파크학원(수원, Naver AI Briefing) · 수학친구들학원(수원, Naver AI Briefing) · 찬수학학원(제주, Naver AI Briefing) · K수학학원(제주, Naver AI Briefing).
- 지역별 시간당 중앙값(AI 추천 학원 vs 같은 지역 학원 보습 과정 전체): 강남 16,354 vs 16,667원(40,602개 반) · 서초 16,254 vs 16,000원(15,036) · 분당 13,616 vs 14,210원(13,764) · 수원 11,408 vs 11,163원(17,930) · 제주 8,391 vs 8,250원(7,151) · 부산 9,734 vs 9,375원(34,005).
- 대표 대비: **해법수학해법영어학원** — AI(Naver AI Tab) "월 수강료 시세 40만~60만 원" vs 서울특별시교육청 공시 교습비 중앙값 **260,000원**(14개 반 · 1개월 기준) · 시간당 12,381원/시간(14개 반).

### 자체점검 지적 → v2 수정 확인 (핵심 사례)

| 사례 | v1 (문제) | v2 (수정 후) |
|---|---|---|
| 제주 `소마사고력수학 (신제주학원)` | 서귀포 소마사고력수학학원 7,500원/시간·월 270,000원 | **소마사고력수학신제주학원**(제주시 노형동) 7,636원/시간·월 180,000원 (공시 일치) |
| 제주 `봉(BONG)수학교습소` | 봉수학학원(서귀포 대정읍) 8,254원/시간·월 735,000원 | **공시 미확인** (교습소↔학원 핵심 이름 일치 확정 매칭 차단) |
| 분당 `매쓰몽 (분당수내분원)` | 매쓰몽분당학원(정자동) 후보 누락 | **분당매쓰몽수학학원**(수내동) 12,335원/시간 (공시 일치) |
| 분당 `지금수학학원` | 월 환산 불가(0개월 28일 버림) | 시간당 13,825원 · 월 중앙값 **495,060원**(6개 반, 28일 기준 환산) |
| 분당 `대치명인학원 분당캠퍼스` | 명인학원(수원) 1순위 | **분당명인학원**(정자동) 14,286원/시간 (공시 일치) |
| 수원 `유투엠 (정자캠퍼스)` | 유투엠광교학원 1순위 | **유투엠수원정자학원** 11,944원/시간·월 360,000원 (공시 일치) |
| 강남 `시대인재`·`미래탐구`·`두각`·`세정학원` | '공시 일치' 단정 | **같은 브랜드 64 / 17 / 17 / 13곳 중 대표** (확인 필요) |
| 감사 지적 "금액 말한 답" | 7편(지역 중간값 2편 섞임) | **학원별 5편 + 지역 중간값만 2편** 분리 |
| `amount_in_answer` | 답변 단위 492/505줄 오표기 | **학원·모델 문단 단위 8/2,850줄** |
| 서초 `해법수학교실 대치반포관` | 방배해법수학교습소 | **해법수학교실반포학원**(반포동) 15,845원/시간 |
| 부산 `하이매쓰수학학원` | 하이매쓰수학교습소 '공시 일치' | **공시 미확인** |

---

## 1. 1분 배포 명령

`dist/` 가 완성품이라 **빌드 없이 그대로 올리면 됩니다.** 도메인이 정해지면 한 번 `--base-url`로 다시 빌드하세요.

```bash
cd projects/genrank-hagwon-first

# (도메인 확정 후) canonical·og:image·sitemap 절대 URL 반영 재빌드
python3 scripts/make_og.py
python3 scripts/build_web.py --base-url https://<배포-도메인>

# 로컬 미리보기
python3 -m http.server 8080 -d dist     # → http://localhost:8080
```

### A. Cloudflare Pages (추천 — 무료·빠름·CLI 한 줄)

```bash
cd projects/genrank-hagwon-first
npx wrangler pages deploy dist --project-name hagwon-first
# 첫 실행은 브라우저 로그인 1회. 완료되면 https://hagwon-first.pages.dev
python3 scripts/make_og.py
python3 scripts/build_web.py --base-url https://hagwon-first.pages.dev
npx wrangler pages deploy dist --project-name hagwon-first   # 도메인 반영 재배포
```

- 대시보드: Workers & Pages → Create → Pages → **Connect to Git** → 저장소 선택 →
  - Root directory: `projects/genrank-hagwon-first` (또는 저장소 루트에 이 폴더를 올린 경우 빈칸)
  - Build command: 비워 두기 (`dist/`가 저장소에 있으므로 그대로 배포) — 또는 `python3 scripts/build_web.py --base-url $SITE_BASE_URL`
  - Build output directory: `dist`

### B. Vercel

```bash
cd projects/genrank-hagwon-first/dist
npx vercel deploy --prod          # 첫 실행은 Vercel 로그인 1회. 정적 폴더 그대로 업로드
```

### C. GitHub Pages

**C-1. `dist/`를 그대로 `gh-pages` 브랜치로 (가장 간단, 커밋 1개)**

```bash
cd projects/genrank-hagwon-first
git subtree push --prefix dist origin gh-pages
# GitHub 저장소 → Settings → Pages → Source: Deploy from a branch → gh-pages / (root)
```

- `dist/.nojekyll` 이 있어 `data/`·`og/` 가 그대로 서빙됩니다. `dist/`의 상대 경로(예: `../../styles.css`, `../../../favicon.svg`)는 하위 경로 배포(`https://<아이디>.github.io/<저장소>/`)에서도 동작합니다.

**C-2. GitHub Actions 자동 배포 (`.github/workflows/pages.yml` 예시)**

```yaml
name: Deploy hagwon-first to GitHub Pages
on:
  push:
    branches: [main]
    paths: ["projects/genrank-hagwon-first/web/**", "projects/genrank-hagwon-first/scripts/build_web*.py"]
  workflow_dispatch:
permissions:
  contents: read
  pages: write
  id-token: write
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - name: Build static site
        working-directory: projects/genrank-hagwon-first
        run: |
          pip install pillow
          python3 scripts/make_og.py
          python3 scripts/build_web.py --base-url "https://${{ github.repository_owner }}.github.io/${{ github.event.repository.name }}"
      - uses: actions/upload-pages-artifact@v3
        with: { path: projects/genrank-hagwon-first/dist }
  deploy:
    needs: build
    runs-on: ubuntu-latest
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    steps:
      - id: deployment
        uses: actions/deploy-pages@v4
```

- 주간 갱신 워크플로는 `.github/workflows/weekly-rebuild.yml` (저장소 Settings → Secrets and variables → Actions 에 `GENRANK_API_KEY` secret, Variables 에 `SITE_BASE_URL`). secret 이 없으면 갱신 단계를 건너뜁니다.

### 배포 후 3분 점검

```bash
curl -s https://<도메인>/ | grep -o "<title>[^<]*"                                  # 첫 HTML 제목
curl -s -o /dev/null -w "%{http_code}\n" https://<도메인>/r/seoul-gangnam/          # 200 (정적 지역 페이지)
curl -s -o /dev/null -w "%{http_code}\n" https://<도메인>/hakwon/seoul-gangnam/<entity_id>/  # 200 (정적 학원 페이지)
curl -s https://<도메인>/sitemap.xml | grep -c "<loc>"                              # 489
curl -s https://<도메인>/robots.txt                                                  # Sitemap 절대 URL
curl -s https://<도메인>/ | grep -c "Bearer"   # 0 (헤더 문자열 없음)                                          # 0 (인증 헤더 문자열 0)
curl -s -o /dev/null -w "%{http_code}\n" https://<도메인>/없는주소                   # 배포 플랫폼의 404.html 사용
# 브라우저: 데스크톱 2단 → 첫 화면 대비 영수증 → 행 클릭 영수증 → 3곳 비교 → 인쇄/PDF → .ics → 링크 복사
```

---

## 2. GitHub 공개 리포용 README 요약 (복사용)

> 아래를 공개 저장소 루트 `README.md`로 쓰거나, 기존 README 맨 위에 붙이세요. 스크린샷 경로는 `screenshots/` 기준입니다. (문구에 "예정" 없음 · API 경로 표와 호출 건수 포함)

```markdown
# 학원비 먼저

> AI가 "여기 좋아요"라고 한 학원, 전화 걸기 전에 학원비부터 봅니다.

GenRank 개발·영상 공모전 2027 출품작. AI 답변의 추천 학원을 **시도교육청 학원·교습소 교습비 공시**와 이름으로 맞춰, 학원별 공시 교습비를 **영수증**으로 보여 주고 2~3곳을 **상담 비교 영수증**으로 인쇄·PDF 저장합니다.

![첫 화면](screenshots/desktop-01-home.png)

## 무슨 문제인가

중·고 자녀를 둔 부모가 AI에게 "○○동 수학 학원 추천해 줘"를 물으면 AI는 이름은 잘 알려 주지만 학원비는 거의 말하지 않습니다. 이 앱은 **상담 전화를 걸기 전날 밤**에 보는 공시 영수증입니다.

## 첫 화면의 실측 (2026-12-27 주 · 출처: GenRank.com)

- AI 6개 모델이 추천한 학원 **이름 475개** 중, 학원비 금액을 말해 준 곳은 **8곳**
- 답변 36편 중 **학원별 금액을 말한 답 5편** (지역 중간값만 말한 답 2편 별도)
- 공시에서 찾은 추천 이름 **400개** → **서로 다른 공시 학원 359곳** (같은 학원 중복 41행) — 공시 일치 225 · 확인 필요 175 · 공시 미확인 75
- 대표 대비: **해법수학해법영어학원** — AI(Naver AI Tab) "월 수강료 시세 40만 ~ 60만 원" vs 서울특별시교육청 공시 교습비 중앙값 **260,000원**(14개 반, 1개월 기준) · 시간당 12,381원/시간
- 지역 6곳: 서울 강남·서초, 경기 성남시 분당구·수원시, 제주, 부산
- 예) 강남: AI 추천 학원의 시간당 중앙값 **16,354원/시간** vs 강남구 학원 보습 과정 전체 **16,667원/시간**(40,602개 반)
- 예) 시대인재학원(같은 브랜드 64곳 중 대표): 공시 반 57개, 시간당 중앙값 24,546원/시간

## 기능

1. 첫 화면 실측 훅 + **대표 대비 영수증**(AI가 말한 금액 vs 공시 금액)
2. 지역 전환(6개) · 학원명 검색 · 매칭 상태 필터 · 정렬 · 더 보기 — **검색어·필터·정렬·지역·학원·비교가 URL 쿼리에 반영**
3. 학원별 **공시 영수증**: 공시 반 전체(교습시간 긴 순, 교습비·기타경비·시간당), AI 6개 모델별 언급 순위·원문 발췌(금액 형광펜)·문단 단위 금액 언급, 매칭 근거(이름 일치도·지점 토큰·브랜드 대표·동명 후보 전환), 출처·기준일
4. **상담 비교 영수증**(최대 3곳) + **인쇄/PDF 전용 스타일** + 상담 질문지 8개·메모
5. **상담 캘린더(.ics, 전날 20:00 알림)** · **링크 복사** · **내가 본 학원** 저장 · 주간 갱신 배너
6. **정적 페이지 489쪽**: `/c/services-education-math/`, `/r/{지역}/` ×6, `/q/{질문}/` ×6, `/hakwon/{지역}/{학원}/` ×475 — 페이지별 메타·절대 URL og 이미지·canonical·JSON-LD·sitemap·404
7. 데스크톱 2단(우측 영수증 패널 상시) · 모바일 첫 화면에 지역·검색 노출
8. 투명성: 데이터 출처, 이름 매칭 규칙(지점 토큰·업종 일치·브랜드 대표)과 한계, 기준일 시차, 경남 데이터 제외 사유

## 데이터

| 원천 | 내용 | 라이선스 |
|---|---|---|
| GenRank API v2 | 수학학원 카테고리 지역 질문 6개 · AI 6개 모델 답변 36편 · 추천 학원 · 4주 언급 (측정 주 2026-12-27, v7.3) | GenRank.com 데이터 라이선스 — **출처: GenRank.com** 표기, 재판매 금지 |
| 시도교육청 교습비 공시 | 서울특별시교육청(2026-01-01) · 경기도교육청(2026-09-30) · 제주특별자치도교육청(2026-10-20) · 부산광역시교육청(2026-06-15) · 54만여 행 | 이용허락범위 제한 없음. **경남(제4유형: 상업적 이용금지·변경금지)은 제외** |

**AI 언급 수는 추천 빈도이며, 학원 품질·순위가 아닙니다.** 공시에 없음 ≠ 나쁨(신규 개원·이름 차이·교습소 파일 누락 가능). 브랜드 이름만 추천된 경우 `같은 브랜드 N곳 중 대표`로 표시합니다.

## 사용한 GenRank API 경로와 호출 수 (합계 11건)

| 경로 | 호출 수 | 비고 |
|---|---:|---|
| `GET /categories?language=ko&q=학원` | 1 | 학원 카테고리 key |
| `GET /categories/services-education-math/questions?language=ko&limit=200` | 1 | 전국 질문 목록 |
| `GET /regions?language=ko` | 1 | 지역 slug·leaf |
| `GET /categories/services-education-math/questions?language=ko&region_id={seoul-gangnam\|seoul-seocho\|gg-bundang\|gg-suwon\|jeju\|busan}&limit=200` | 6 | 지역별 질문 |
| `GET /questions/services-education-math--seoul-gangnam/results?language=ko` | 1 | 강남 결과 (2026-12-27 주) |
| `GET /questions/results?slugs=services-education-math--seoul-seocho,…&language=ko` | 1 | 나머지 5개 지역 일괄 |

- 주간 재빌드 워크플로(`.github/workflows/weekly-rebuild.yml`)는 `GENRANK_API_KEY` secret 이 있을 때만 `GET /questions/results?slugs=…` 1회를 호출하고, 없으면 갱신을 건너뜁니다.

## 실행

```bash
pip install -r requirements.txt

# 웹앱만 미리보기 (빌드된 dist/)
python3 -m http.server 8080 -d dist

# 데이터 → OG → 정적 빌드 재현 (네트워크 없음)
python3 scripts/build_web_data.py   # raw 공시 + data/genrank 캐시 → web/data/*.json
python3 scripts/make_og.py          # web/og.png + web/og/og-{slug}.png 6장
python3 scripts/build_web.py        # web/ → dist/ 정적 SSG 489쪽 + 404 + sitemap
python3 scripts/verify_web.py       # Playwright 141 checks + screenshots
```

API 키 없이 재현됩니다. 새 주차 데이터를 받을 때만 `GENRANK_API_KEY` 환경변수(vault/Secrets)로 `scripts/weekly_sync.py`를 실행하며, 키는 산출물 어디에도 저장되지 않습니다.

## 구조

```
web/          정적 웹앱 소스 (index.html · styles.css · app.js · fonts/PretendardVariable.woff2 · og/)
web/data/     빌드 타임 생성 JSON (index.json · region-<slug>.json 6개)
dist/         배포용 정적 산출물 (HTML 489쪽 + 404 · sitemap.xml · robots.txt · .nojekyll)
scripts/      파서 · 매칭 v2 · GenRank 클라이언트 · 주간 동기화 · 데이터/SSG 빌드 · Playwright 검증
data/genrank/ GenRank 응답 캐시 (2026-12-27 주, 키 없음)
.github/workflows/weekly-rebuild.yml   주 1회 + 수동 재빌드
screenshots/  desktop 1440×900 3장 · mobile 390×844 1장 · compare-print-preview.pdf
```

## AI 사용 범위

코드 초안·데이터 정리·디자인 시스템 문서: 채원 컴퍼니 사이버 오피스의 AI(안루루·클로드 등). 방향 결정·검수·공개 승인: 채원님. 글꼴 Pretendard(OFL 1.1). 외부 유료 API·광고·결제·로그인 없음.

## 출처 표기

모든 GenRank 수치 옆에 측정 주(`2026-12-27`)와 “출처: GenRank.com”을, 모든 공시 수치 옆에 기관명과 기준일을 붙였습니다. GenRank.com의 보증이나 순위를 뜻하지 않습니다.
```

---

## 3. 공모전 제출 문구 초안 (v2 실측 수치)

### 작품 이름

**학원비 먼저**

### 한 줄 소개

AI가 추천한 학원, 상담 전화 걸기 전에 시도교육청 공시 교습비를 반별 영수증으로 확인하고 2~3곳을 비교해 인쇄합니다.

### 작품 설명 (제출란용 · 3문단)

**1) 무엇을, 누구를 위해**: 중·고 자녀를 둔 맞벌이 학부모가 AI에게 "○○동 수학 학원 추천해 줘"를 물어 학원 이름 3~5곳을 받은 그날 밤, 내일 상담 전화를 걸기 전에 여는 화면입니다. AI는 학원 이름은 잘 알려 주지만 비용은 거의 말하지 않습니다. 6개 지역·질문 6개에 대한 AI 6개 모델 답변 36편을 조사하니, **학원별 금액을 말한 답은 5편**(지역 중간값만 말한 답 2편 별도)뿐이었고 **학원 이름과 금액이 함께 나온 추천 학원은 475개 중 8곳(1.7%)**이었습니다. 대표적으로 AI는 해법수학해법영어학원의 월 수강료를 "40만~60만 원"이라고 했지만 서울특별시교육청 공시 교습비 중앙값은 260,000원(14개 반)이었습니다.

**2) 무엇을 했나**: GenRank API v2의 수학학원 지역 질문·답변·추천 학원·4주 언급 데이터(측정 주 2026-12-27, 방법론 v7.3)를 서울특별시교육청·경기도교육청·제주특별자치도교육청·부산광역시교육청의 학원·교습소 교습비 공시(4개 교육청 · 54만여 행)와 이름·지역으로 맞췄습니다. **추천 이름 475개 중 400개**에서 공시 학원을 찾아 **서로 다른 공시 학원 359곳**(같은 공시 학원에 여러 이름이 붙은 중복 41행을 묶은 수)의 반별 교습비·총교습시간·시간당 단가·기타경비를 영수증으로 보여 줍니다(행 기준 공시 일치 225 · 확인 필요 175 · 공시 미확인 75). 괄호 지점명(`(신제주학원)`, `(분당수내분원)`)을 지점 토큰으로 써서 맞는 지점을 고르고, 업종(학원/교습소)이 다르면 확정 매칭하지 않으며, 브랜드 이름만 추천된 경우에는 ‘같은 브랜드 N곳 중 대표’로 표시합니다(예: 강남 시대인재는 같은 브랜드 64곳 중 대표). 지역마다 시간당 중앙값을 비교하면 강남구는 AI 추천 학원 16,354원/시간 vs 강남구 학원 보습 과정 전체 16,667원/시간(40,602개 반), 분당 13,616원 vs 14,210원, 제주 8,391원 vs 8,250원입니다. 시대인재학원은 공시 반이 57개이고 반별 시간당 단가 중앙값이 24,546원/시간입니다.

**3) 어떻게 쓰나**: 지역을 고르고 학원을 검색한 뒤 영수증을 열면 모든 공시 반(교습시간 긴 순)과 AI 6개 모델별 언급 여부·답변 원문 발췌(금액 하이라이트)를 볼 수 있습니다. 비교에 2~3곳을 담으면 시간당 중앙값·최저/최고·기타경비·월 교습비·AI 언급을 한 장의 **상담 비교 영수증**으로 묶어 인쇄·PDF 저장하고, 상담 전화 질문지 8개와 메모를 함께 들고 갈 수 있습니다. **상담 캘린더(.ics, 전날 20:00 알림)** 로 내려받고, 현재 화면 상태 그대로 **링크를 복사**해 배우자에게 보낼 수 있으며, 내가 본 학원은 브라우저에 저장됩니다. 학원별 정적 페이지 475쪽을 포함해 489쪽이 정적 HTML로 생성되어 검색으로도 들어옵니다. 서버·로그인·결제·광고가 없고, 모든 GenRank 수치 옆에 "출처: GenRank.com"과 측정 주를, 모든 공시 수치 옆에 기관명과 기준일을 표기했습니다. **AI 언급 수는 추천 빈도이며 학원 품질·순위가 아닙니다.** 경상남도 공시는 공공데이터포털 제4유형(상업적 이용 금지·변경 금지)이라 데이터에서 제외했습니다.

### 사용한 GenRank API 경로

- `GET /categories?language=ko&q=학원` (1회)
- `GET /categories/services-education-math/questions?language=ko&limit=200` (1회)
- `GET /regions?language=ko` (1회)
- `GET /categories/services-education-math/questions?language=ko&region_id={seoul-gangnam|seoul-seocho|gg-bundang|gg-suwon|jeju|busan}` (6회)
- `GET /questions/services-education-math--seoul-gangnam/results?language=ko` (1회, 2026-12-27 주)
- `GET /questions/results?slugs=services-education-math--seoul-seocho,…&language=ko` (1회, 5개 지역 일괄)
- 합계 11회 (+ 주간 워크플로에서 secret 있을 때만 1회/주)

### 심사 항목 대응 메모

| 항목 | 이 작품에서 |
|---|---|
| 독창성 | 순위표·대시보드·언급률 리포트·챗봇 없음. "영수증 → 상담 비교 영수증 → 질문지·.ics"라는 상담 전날 밤의 흐름 + AI가 말한 금액 vs 공시 금액 대조 |
| 데이터 결합 | GenRank API(추천·답변) × 시도교육청 교습비 공시(금액) — 54만여 행을 이름·지역·지점 토큰으로 결합 |
| 핵심 결과 | 실제 답변 36편 × 공시 영수증(행 400 · 서로 다른 학원 359곳). 모든 수치에 표본 수·측정 주·기준일·원문 링크 |
| 같은 결과 아님 | 지역·검색·필터·정렬·비교 선택에 따라 달라짐 — 모두 URL 쿼리로 공유 가능 |
| 첫 화면 | h1 + 실측(475 / 8 / 5편·2편 / 400→359 / 225·175·75) + 데스크톱 대표 대비 영수증(40만~60만 vs 260,000원) |
| 디자인 | 종이 #FBF9F4 · 먹 #141414 · 형광펜 #FFE45C 1색 · 이모지 0 · 그라데이션 0 · 차트 0 · 유리상자 0 · 데스크톱 2단 |
| 검색 노출 | 정적 HTML 489쪽+404 · 페이지별 title/description/절대 URL og:image/canonical · JSON-LD(EducationalOrganization+Offer · FAQPage · CollectionPage) · sitemap 489 URL |
| GenRank 연결 | 목록 행 `4주 언급`·`이번 주` 옆 GenRank 학원 원문·질문 원문 링크, 영수증·정적 페이지·지역/질문/카테고리 페이지 링크, 측정 주 일관 표기, 주간 워크플로 |
| 키 비노출 | 정적 HTML/JSON만 서빙. 프로젝트 전체 API 키 접두사 0건 · `dist/` 0건 |
| 안정성 | `?state=empty|slow|error` 상태 화면 · 콘솔 에러 0 (Playwright 141 checks) |

### 제출란에 채워 넣을 것 (아직 없음)

- 공개 배포 주소: `________________` (배포 후)
- GitHub 공개 저장소 커밋 주소: `________________` (push 후)
- 시연 영상(YouTube 공개): `________________` (촬영·업로드 후 — 첫 화면 → 대비 영수증 → 지역 전환 → 검색 → 영수증 → .ics/링크 복사 → 3곳 비교 → 인쇄/PDF)
- (인기상) 소개 글 주소 ≤3: `________________` (Threads/X·블로그 — 글과 영상에 GenRank.com·API 명시)

---

## 4. 제출 전 남은 일 (채원님 결정)

| 순서 | 할 일 | 비고 |
|---|---|---|
| 1 | 공개 GitHub 저장소 만들기 & 첫 push | 이 폴더가 들어갈 위치는 `projects/genrank-hagwon-first/` (README·DEPLOY_AND_SUBMIT_KIT·`.github/` 포함). raw 105MB는 `.gitignore`로 빠짐 · push는 하지 않음 |
| 2 | 배포 방식 하나 선택 | A Cloudflare Pages(추천) / B Vercel / C GitHub Pages — 위 1절 명령 |
| 3 | 배포 도메인으로 재빌드 | `python3 scripts/make_og.py && python3 scripts/build_web.py --base-url https://…` 후 재배포. 배포 후 3분 점검 실행 |
| 4 | Actions secret·variable 등록 | `GENRANK_API_KEY`(secret, 없으면 갱신 단계 skip) · `SITE_BASE_URL`(variable) |
| 5 | 시연 영상 촬영·YouTube 공개 | 1~2분: 강남 첫 화면(대비 영수증) → 분당/제주 전환 → “해법수학” 검색 → 영수증(.ics·링크 복사) → 2~3곳 비교 → 인쇄 미리보기 |
| 6 | 소개 글(Threads/X·블로그) | 실측 문장 그대로 사용 가능, GenRank.com·API 명시 |
| 7 | GenRank 최종 제출 | 마감 **2027-01-11 23:59**, 발표 2027-01-19. 참가 등록 상태·한도 상향 여부 확인 |

### 알아 둘 한계 (정직하게 제출문에도 적음)

- 서울 공시는 2026-01-01 기준으로 약 1년 지연(서울교육청 게시판 신규 글 2027년 1월 게시 예상 → 받으면 `fetch_sample.py`·`build_web_data.py` 재실행).
- 부산 공시 파일에는 교습기간 항목이 없어 월 환산을 하지 않음(`공시 파일에 교습기간 항목 없음`). 서울 교습소 파일도 같음.
- 월 환산은 `0개월 N일`을 N÷30.4개월로 환산하며, 7일 미만 단기(특강·면접·진학상담)와 ‘28개월 0일’ 같은 표기 이상 행은 월 중앙값에서 제외(화면에 근거 문구 표시).
- 경기 교습소는 공공데이터포털 미등록이라 분당·수원 비교에 교습소가 빠짐.
- ‘확인 필요’(행 175개)는 이름 일부 일치·동명 후보 여러 곳·브랜드 단독 추천(같은 브랜드 N곳 중 대표) — 화면이 후보를 모두 보여 주고 상담 전 확인을 안내.
- 시연 영상·소개 글·최종 제출은 채원님 몫으로 남겨 두었다.
