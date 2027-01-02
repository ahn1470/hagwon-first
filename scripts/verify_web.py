#!/usr/bin/env python3
"""「학원비 먼저」 v2 정적 웹앱 검증 — 정적 SSG 산출물 + 로컬 서버 + Playwright(Chromium).

확인
  [A] 정적 SSG: ~490쪽(홈·카테고리·지역6·질문6·학원475) · 페이지별 title/description/og 절대 URL/canonical/JSON-LD
      · sitemap·robots · 404 안내 페이지 · 지역 og 6장 · 대표 학원 페이지 첫 HTML 내용
  [B] 데이터 v2: 지점 토큰·업종 차단·브랜드 대표·금액 문단 단위·답변 분리·0개월 환일 환산·중복 계수
  [C] 데스크톱 1440×900: 2단(우측 영수증 패널 상시) · 대비 영수증 · 목록 행 GenRank 링크 · 필터·정렬·검색
      · 영수증(이름 일치도·공시 반 정렬·금액 문단 단위) · .ics · 링크 복사 · 내가 본 학원 · 비교·인쇄
  [D] 상태 화면 · 딥링크(q/filter/sort/hakwon) · 모바일 390×844 첫 뷰포트(지역·검색 보임) · 320px · 터치 44px
  [D-1b] v3 런타임 안내: 로딩 스켈레톤 · 2초 지연 · 실패/다시 시도 · 첫 로드 실패 · 오프라인
  [E] 콘솔 에러 0 · 실패 요청 0
  스크린샷 9장: desktop-01-home · 02-receipt · 03-compare · 04-quote · 05-atlas · mobile-01-home · 02-quote · 03-receipt · 04-saved

실행
  python3 scripts/verify_web.py
"""
from __future__ import annotations

import functools
import http.server
import json
import os
import re
import sys
import threading

for extra in ("/workspace/.libs/usr/lib/x86_64-linux-gnu", "/workspace/tools/chromedeps2/usr/lib/x86_64-linux-gnu"):
    if os.path.isdir(extra) and extra not in os.environ.get("LD_LIBRARY_PATH", ""):
        os.environ["LD_LIBRARY_PATH"] = extra + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else "")
if os.path.isdir("/workspace/tools/pw-browsers") and "PLAYWRIGHT_BROWSERS_PATH" not in os.environ:
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = "/workspace/tools/pw-browsers"

from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")
WEB = os.path.join(ROOT, "web")
SHOTS = os.path.join(ROOT, "screenshots")
# 빌드에 쓴 --base-url 과 같은 값으로 절대 URL(canonical·og:image·sitemap)을 검증한다.
EXPECTED_BASE = os.environ.get("SITE_BASE_URL", "https://hagwon-first.pages.dev").rstrip("/")
os.makedirs(SHOTS, exist_ok=True)

checks = []
errors = []


def ok(name, cond=True, detail=""):
    if not cond:
        raise AssertionError(f"FAIL: {name} {detail}")
    checks.append(name)
    print(f"  [PASS] {name}" + (f" — {detail}" if detail else ""))


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def start_server():
    handler = functools.partial(QuietHandler, directory=DIST)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, port


def attach_error_collectors(page, tag):
    def on_console(msg):
        if msg.type == "error":
            errors.append(f"[{tag}] console.error: {msg.text}")
    page.on("console", on_console)
    page.on("pageerror", lambda e: errors.append(f"[{tag}] pageerror: {e}"))
    page.on("requestfailed", lambda r: errors.append(f"[{tag}] requestfailed: {r.url} {r.failure}"))
    page.on("response", lambda r: errors.append(f"[{tag}] HTTP {r.status}: {r.url}") if r.status >= 400 else None)


def load_json(p):
    return json.load(open(p, encoding="utf-8"))


def all_region_docs():
    out = {}
    for slug in ["seoul-gangnam", "seoul-seocho", "gg-bundang", "gg-suwon", "jeju", "busan"]:
        out[slug] = load_json(os.path.join(WEB, "data", f"region-{slug}.json"))
    return out


def find_ent(docs, slug, name):
    return next(e for e in docs[slug]["entities"] if e["name"] == name)


def static_checks():
    print("[A] 정적 SSG 산출물")
    idx = load_json(os.path.join(WEB, "data", "index.json"))
    docs = all_region_docs()
    t = idx["totals"]
    ok("dist/index.html 존재", os.path.exists(os.path.join(DIST, "index.html")))
    # page counts
    n_hakwon = sum(len(d["entities"]) for d in docs.values())
    ok("학원 페이지 수 = 추천 이름 수", n_hakwon == t["entities"] == 475, f"{n_hakwon}")
    missing = []
    for slug, d in docs.items():
        for e in d["entities"]:
            p = os.path.join(DIST, "hakwon", slug, e["id"], "index.html")
            if not os.path.exists(p):
                missing.append(p)
    ok("학원 페이지 475쪽 실제 생성", not missing, f"missing {len(missing)}")
    for slug in docs:
        ok(f"지역 페이지 /r/{slug}/", os.path.exists(os.path.join(DIST, "r", slug, "index.html")))
    for meta in idx["regions"]:
        ok(f"질문 페이지 /q/{meta['question_slug']}/", os.path.exists(os.path.join(DIST, "q", meta["question_slug"], "index.html")))
    ok("카테고리 페이지 /c/services-education-math/", os.path.exists(os.path.join(DIST, "c", "services-education-math", "index.html")))

    # sitemap / robots
    sm = open(os.path.join(DIST, "sitemap.xml"), encoding="utf-8").read()
    locs = re.findall(r"<loc>([^<]+)</loc>", sm)
    ok("sitemap.xml URL 수 = 489", len(locs) == 1 + 1 + 6 + 6 + n_hakwon, f"{len(locs)}")
    ok("sitemap URL 절대주소 https", all(l.startswith("https://") for l in locs))
    ok("sitemap 에 /r/ /q/ /hakwon/ /c/ 포함", any("/r/jeju/" in l for l in locs) and any("/q/services-education-math--busan/" in l for l in locs)
       and any("/hakwon/seoul-gangnam/" in l for l in locs) and any("/c/services-education-math/" in l for l in locs))
    robots = open(os.path.join(DIST, "robots.txt"), encoding="utf-8").read()
    ok("robots.txt Sitemap 절대 URL", f"Sitemap: {EXPECTED_BASE}/sitemap.xml" in robots and "Allow: /" in robots)
    ok("지역 og 이미지 6장 + og.png", all(os.path.exists(os.path.join(WEB, "og", f"og-{s}.png")) for s in docs)
       and all(os.path.exists(os.path.join(DIST, "og", f"og-{s}.png")) for s in docs) and os.path.exists(os.path.join(DIST, "og.png")))

    # 404
    p404 = open(os.path.join(DIST, "404.html"), encoding="utf-8").read()
    pidx = open(os.path.join(DIST, "index.html"), encoding="utf-8").read()
    ok("404.html 은 별도 안내 페이지(SPA 복사본 아님)", p404 != pidx and "404" in p404 and "페이지를 찾을 수 없습니다" in p404 and "noindex" in p404)

    # home first HTML
    ok("홈 첫 HTML 에 실측 수치", "475개" in pidx and "8곳" in pidx and "359곳" in pidx and "이름 일치도" not in pidx)
    ok("홈 canonical·og:image 절대 URL", f'rel="canonical" href="{EXPECTED_BASE}/"' in pidx and f'property="og:image" content="{EXPECTED_BASE}/og.png"' in pidx)
    ok("홈 JSON-LD WebSite", '"@type":"WebSite"' in pidx)

    # sample hakwon pages: first HTML content + meta + JSON-LD
    sample = [
        ("seoul-gangnam", "해법수학해법영어학원"),
        ("jeju", "소마사고력수학 (신제주학원)"),
        ("gg-bundang", "매쓰몽 (분당수내분원)"),
        ("gg-bundang", "대치명인학원 분당캠퍼스"),
    ]
    for slug, qname in sample:
        e = find_ent(docs, slug, qname)
        ac = e["academy"]
        html = open(os.path.join(DIST, "hakwon", slug, e["id"], "index.html"), encoding="utf-8").read()
        ok(f"학원 페이지 첫 HTML: {ac['name']}",
           ac["name"] in html and ac["addr"] in html and f"{ac['hourly_median']:,}원" in html
           and "EducationalOrganization" in html and '"@type":"Offer"' in html
           and f'rel="canonical" href="{EXPECTED_BASE}/hakwon/{slug}/{e["id"]}/"' in html
           and f'property="og:image" content="{EXPECTED_BASE}/og/og-{slug}.png"' in html
           and "<table class=\"courses\">" in html and "AI 6개 모델 언급" in html and "출처: GenRank.com" in html
           and "2026-12-27" in html and docs[slug]["disclosure"]["as_of"] in html,
           ac["name"])
    # unique titles
    h_e = find_ent(docs, "jeju", "소마사고력수학 (신제주학원)")
    p1 = open(os.path.join(DIST, "hakwon", "jeju", h_e["id"], "index.html"), encoding="utf-8").read()
    t1 = re.search(r"<title>([^<]+)</title>", p1).group(1)
    p2 = open(os.path.join(DIST, "hakwon", "seoul-gangnam", find_ent(docs, "seoul-gangnam", "해법수학해법영어학원")["id"], "index.html"), encoding="utf-8").read()
    t2 = re.search(r"<title>([^<]+)</title>", p2).group(1)
    ok("페이지별 title 개별", t1 != t2 and "소마사고력수학신제주학원" in t1 and "해법수학해법영어학원" in t2)
    # q page FAQPage
    qhtml = open(os.path.join(DIST, "q", "services-education-math--seoul-gangnam", "index.html"), encoding="utf-8").read()
    ok("질문 페이지 FAQPage JSON-LD", '"@type":"FAQPage"' in qhtml and '"@type":"Question"' in qhtml and "강남 수학학원 추천해 줘" in qhtml)
    rhtml = open(os.path.join(DIST, "r", "gg-bundang", "index.html"), encoding="utf-8").read()
    ok("지역 페이지 첫 HTML 내용·FAQPage", "분당 수학학원 추천해 줘" in rhtml and '"@type":"FAQPage"' in rhtml and "분당명인학원" in rhtml)
    chtml = open(os.path.join(DIST, "c", "services-education-math", "index.html"), encoding="utf-8").read()
    ok("카테고리 페이지 CollectionPage", '"@type":"CollectionPage"' in chtml and "서울 강남구" in chtml)

    # no noindex on real pages
    ok("실제 페이지 noindex 없음", 'name="robots" content="noindex"' not in pidx and 'name="robots" content="noindex"' not in qhtml)

    # ── v3: 첫 HTML 정적 GenRank 원문 링크 (데이터 옆) ─────────────────────
    print("[A-v3] 첫 HTML 정적 아틀라스 · 재방문 바 · 견적 검증기 사전 렌더")
    gr_q = re.findall(r'href="(https://www\.genrank\.com/ko-kr/q/[^"]+)"', pidx)
    gr_e = re.findall(r'href="(https://www\.genrank\.com/ko-kr/e/[^"]+)"', pidx)
    ok("첫 HTML에 GenRank 질문 원문 링크 6개 (지역별 1개씩)", len(set(gr_q)) >= 6, f"{len(set(gr_q))}개")
    ok("첫 HTML에 GenRank 학원 원문 링크 20개+", len(set(gr_e)) >= 20, f"{len(set(gr_e))}개")
    ok("첫 HTML에 GenRank 카테고리 링크", "https://www.genrank.com/ko-kr/c/services-education-math" in pidx)
    atlas_i = pidx.find('id="static-atlas"')
    quote_i = pidx.find('id="quote-check"')
    atlas_html = pidx[atlas_i:quote_i] if atlas_i >= 0 and quote_i > atlas_i else ""
    cards = re.findall(r'<article class="atlas-card"[^>]*>.*?</article>', atlas_html, flags=re.S)
    ok("첫 HTML 정적 6개 지역 카드", len(cards) == 6, f"{len(cards)}장")
    ok("지역 카드 6/6: 각 행에 GenRank 질문·학원 원문 링크 + 공시 영수증 링크가 바로 옆",
       all(('genrank.com/ko-kr/q/' in c and 'genrank.com/ko-kr/e/' in c and 'href="hakwon/' in c and '원/시간' in c) for c in cards),
       f"{sum(1 for c in cards if 'genrank.com/ko-kr/e/' in c)}/6")
    atlas_hakwon = re.findall(r'href="(hakwon/[^"]+/)"', atlas_html)
    ok("첫 HTML에 학원별 개별 영수증 주소 30개+ (실제 48곳)", len(set(atlas_hakwon)) >= 48, f"{len(set(atlas_hakwon))}개")
    ok("첫 HTML에 지역별 학원 디렉터리 6개 지역 모두", all(f'<div class="atlas-dir-col">' in atlas_html for _ in range(1)) and atlas_html.count('atlas-dir-col') >= 6 and all(s in atlas_html for s in ['seoul-gangnam', 'seoul-seocho', 'gg-bundang', 'gg-suwon', 'jeju', 'busan']))
    ok("첫 HTML에 전체 sitemap 안내(475곳·489쪽)", "sitemap.xml" in atlas_html and "489" in atlas_html and "475" in atlas_html)
    ok("첫 HTML 재방문 도구 바: 저장한 학원·새 주 .ics·상담 견적 검증",
       all(x in pidx for x in ('id="revisit-bar"', 'id="saved-open"', 'id="saved-count"', 'id="weekly-ics"', 'href="hagwon-first-weekly.ics"', 'download="학원비-먼저-주간갱신.ics"', 'id="quote-jump"')))
    ok("첫 HTML 지역별 AI 금액 공개율 점수판 (6개 지역·1.7%)",
       pidx.count('class="board-item"') == 6 and "1.7%" in pidx and "1.4%" in pidx and "5.4%" in pidx and "0.0%" in pidx)
    weekly = os.path.join(DIST, "hagwon-first-weekly.ics")
    ok("주간 반복 .ics 파일 존재 · RRULE 매주 월요일 · 06:00 KST · VTIMEZONE",
       os.path.exists(weekly) and all(x in open(weekly, encoding="utf-8").read() for x in ("BEGIN:VCALENDAR", "RRULE:FREQ=WEEKLY;BYDAY=MO", "DTSTART;TZID=Asia/Seoul:", "T060000", "BEGIN:VTIMEZONE", "TZID:Asia/Seoul", "BEGIN:VALARM")))
    ok("첫 HTML에 상담 견적 검증기 사전 렌더(대표 대비 학원 260,000원)",
       'data-quote-widget' in pidx and 'data-quote-amount' in pidx and "해법수학해법영어학원" in pidx
       and "&quot;monthlyMedian&quot;: 260000" in pidx and "260,000원" in pidx and 'data-quote-minutes' in pidx)
    ok("첫 HTML에 도장 판정 기준 문구(공시 범위 안·확인 필요·공시 초과)",
       all(x in pidx for x in ("공시 범위 안", "확인 필요", "공시 초과 · 특강/교재 확인")))
    ok("정적 JS에 상담 견적 검증기 포함(quote.js)", os.path.exists(os.path.join(DIST, "quote.js")) and os.path.exists(os.path.join(WEB, "quote.js"))
       and "HagwonQuote" in open(os.path.join(DIST, "quote.js"), encoding="utf-8").read())
    # 정적 학원 페이지의 견적 검증기
    he0 = find_ent(docs, "seoul-gangnam", "해법수학해법영어학원")
    hh0 = open(os.path.join(DIST, "hakwon", "seoul-gangnam", he0["id"], "index.html"), encoding="utf-8").read()
    ok("정적 학원 페이지에 견적 검증기 + quote.js + 이 학원 공시 수치",
       'id="quote-check"' in hh0 and 'data-quote-widget' in hh0 and 'quote.js' in hh0
       and "&quot;monthlyMedian&quot;: 260000" in hh0 and "&quot;hourlyMax&quot;: 15238" in hh0)
    # API 키 0건 (산출물·소스·문서) — 접두사를 코드에서 조합해 검증 스크립트 자체에는 리터럴을 남기지 않는다
    key_prefix = "gr" + "k_"
    key_like = []
    for dp, _dn, fn in os.walk(DIST):
        for n in fn:
            if n.endswith((".html", ".js", ".json", ".css", ".txt", ".xml", ".ics")):
                t = open(os.path.join(dp, n), encoding="utf-8", errors="ignore").read()
                if key_prefix in t:
                    key_like.append(os.path.join(dp, n))
    for rel in ("README.md", "web/app.js", "web/quote.js", "web/index.html", "scripts/build_web.py", "scripts/verify_web.py"):
        t = open(os.path.join(ROOT, rel), encoding="utf-8", errors="ignore").read()
        if key_prefix in t:
            key_like.append(rel)
    ok("API 키 접두사 0건 — dist·소스·README 전체", not key_like, f"{key_like[:3]}")
    # README 첫 화면: 실행 1줄 + API 경로 요약표 + 스크린샷 갤러리
    rdm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    rd_top = rdm[:9000]
    ok("README 맨 위에 빠른 실행 1줄", "python3 -m http.server" in rd_top and "dist" in rd_top)
    ok("README 맨 위에 GenRank API 경로 요약표(6경로·GET·language=ko·11회)",
       all(x in rd_top for x in ("/categories?language=ko", "/categories/services-education-math/questions", "/regions?language=ko", "/questions/", "/questions/results", "11회", "빌드 타임")))
    ok("README 맨 위에 v5 데스크톱·모바일 스크린샷 임베드(docs/screenshots)",
       rd_top.count("docs/screenshots/") >= 8 and "desktop-01-first-screen-1280x800.png" in rd_top and "mobile-01-first-screen-390x844.png" in rd_top and "desktop-03-consult-sheet.png" in rd_top and "desktop-05-quiz.png" in rd_top and "desktop-06-consult-kit.png" in rd_top)


def v4_static_checks():
    print("[A-v4] v4 첫 HTML: 인라인 반응형 <style> · 1년 청구서 · 블라인드 퀴즈 · 상담 질문지 · 데이터 숫자")
    pidx = open(os.path.join(DIST, "index.html"), encoding="utf-8").read()
    head = pidx[:pidx.find("</head>")]
    ok("첫 HTML <head>에 인라인 반응형 <style id=\"hf-v5-responsive\">", '<style id="hf-v5-responsive">' in head)
    ok("인라인 스타일에 @media (max-width)·(min-width:1024px)·clamp()·44px 터치 타깃",
       all(x in head for x in ("@media (max-width:1023px)", "@media (max-width:480px)", "@media (min-width:1024px)",
                               "@media (min-width:768px)", "clamp(", "min-height:44px", "touch-action:manipulation",
                               "grid-template-columns:repeat(3,minmax(0,1fr))")))
    ok("인라인 스타일이 styles.css 링크 뒤에 위치", head.find('href="styles.css"') < head.find('<style id="hf-v5-responsive">'))
    # 학원 정적 페이지에도 같은 반응형 스타일
    he = find_ent(all_region_docs(), "seoul-gangnam", "해법수학해법영어학원")
    hh = open(os.path.join(DIST, "hakwon", "seoul-gangnam", he["id"], "index.html"), encoding="utf-8").read()
    ok("정적 학원 페이지에도 인라인 반응형 <style> 포함", '<style id="hf-v5-responsive">' in hh and "@media (max-width:1023px)" in hh and "clamp(" in hh)

    # 히어로·페인포인트 문구
    ok("히어로에 학부모 페인포인트 문구(가격은 왜 숨길까 · 상담실 가기 전 10초)",
       "가격은 왜 숨길까" in pidx and "상담실 가기 전 10초" in pidx)
    ok("빈말 ‘한눈에’ 제거", "한눈에" not in pidx)

    # 1년 청구서 시뮬레이터 사전 렌더
    bill_i = pidx.find('id="bill-sim"'); bill_j = pidx.find('id="revisit-bar"')
    bill = pidx[bill_i:bill_j] if bill_i >= 0 and bill_j > bill_i else ""
    ok("v4 1년 청구서 시뮬레이터 사전 렌더(선택·영수증·공유)",
       'id="bill-academy"' in bill and 'id="bill-region"' in bill and 'id="bill-share"' in bill
       and 'data-bill-target' in bill and 'class="bill-doc"' in bill and 'id="bill-receipt"' in bill)
    ok("기본 영수증: 해법수학 월 260,000원 → 분기 780,000원 → 1년 3,120,000원",
       all(x in bill for x in ("해법수학해법영어학원", "260,000원", "780,000원", "3,120,000원")))
    ok("기본 영수증: 시간당 12,381원 · 66곳 중 1위(상위 1.5%) · 강남 보습 대비 -90,000원(-25.7%)",
       all(x in bill for x in ("12,381원/시간", "66곳 중 1위로 낮음", "상위 1.5%", "-90,000원", "-25.7%", "40,602개 반")))
    ok("기본 영수증: AI 40만~60만 원 vs 공시 → +54~131% · 1년 4,800,000~7,200,000원 차이",
       all(x in bill for x in ("40만~60만 원", "+54~131%", "4,800,000원~7,200,000원", "1,680,000원~4,080,000원")))
    ok("청구서 안 학원 영수증 링크 + 한계 문구", 'class="btn btn-secondary bill-receipt-link" href="hakwon/seoul-gangnam/' in bill
       and "교재비·차량비·급식비 등 기타경비는 별도일 수 있습니다" in bill)

    # 블라인드 퀴즈
    qi = pidx.find('id="blind-quiz"'); qj = pidx.find('id="consult-kit"')
    quiz = pidx[qi:qj] if qi >= 0 and qj > qi else ""
    ok("v4 블라인드 퀴즈 5문제 · 보기 20개 · 정답 해설 사전 렌더",
       quiz.count('class="quiz-q"') == 5 and quiz.count('class="quiz-opt"') == 20 and quiz.count('data-quiz-reveal') == 5)
    ok("블라인드 퀴즈 정답 해설 숫자(8곳 1.7% · 5편 · 260,000원 · 359곳 · 83,333원/시간 6.7배)",
       all(x in quiz for x in ("정답 8곳(1.7%)", "정답 5편", "정답 260,000원", "정답 359곳", "83,333원/시간", "6.7배")))

    # 상담 질문지
    ci = pidx.find('id="consult-kit"'); cj = pidx.find('id="data-numbers"')
    cons = pidx[ci:cj] if ci >= 0 and cj > ci else ""
    ok("v4 상담 질문지 체크리스트 8개 · 복사·인쇄 버튼 · 3단계 흐름",
       cons.count('data-hc="') == 8 and 'id="consult-copy"' in cons and 'id="consult-print"' in cons
       and cons.count('class="consult-item"') == 8 and "상담실 가기 전 10초" in cons and "복사·인쇄 후 상담실로" in cons)
    ok("상담 질문지 8개 문항 문구", all(x in cons for x in ("교재비", "환불 규정", "보강", "반 정원", "담임 선생님", "형제·다자녀 할인")))

    # 데이터 숫자
    di = pidx.find('id="data-numbers"'); dj = pidx.find('id="static-atlas"')
    data = pidx[di:dj] if di >= 0 and dj > di else ""
    ok("v4 데이터 숫자 5개 사실(6개 모델×6개 지역·359곳·8곳 중 2곳 어긋남·6.7배·계산 로직)",
       data.count('class="data-fact"') == 5 and all(x in data for x in ("475개", "359곳", "+54~131%", "6.7배", "303개", "97개", "÷ 30.4")))

    # v4 섹션 순서: 히어로 → picker → 1년 청구서 → 퀴즈 → 질문지 → 데이터 → 학원 목록
    order = [pidx.find(x) for x in ('id="bill-sim"', 'id="revisit-bar"', 'id="hero-ledger"', 'id="amount-board"', 'id="region-select"', 'id="list"', 'id="blind-quiz"', 'id="consult-kit"', 'id="data-numbers"', 'id="static-atlas"', 'id="quote-check"', 'id="method"')]
    ok("v5 섹션 순서: 첫 화면=청구서 시뮬레이터 → 재방문 바 → 실측 통계 → 목록 → 퀴즈 → 질문지 → 데이터 → 아틀라스 → 견적 검증기 → 방법론", all(x > 0 for x in order) and order == sorted(order), str(order))

    # 인쇄용 질문지 시트
    ok("인쇄용 질문지 시트 레이어 존재", 'id="checklist-layer"' in pidx and 'id="checklist-sheet"' in pidx)


def v5_static_checks():
    print("[A-v5] v5 첫 화면=1년 청구서 시뮬레이터 · CTA 3개 · GenRank <a href> · 개별 학원 URL · docs/screenshots · 주간 갱신 스크립트")
    import py_compile
    import subprocess
    pidx = open(os.path.join(DIST, "index.html"), encoding="utf-8").read()
    docs = all_region_docs()
    base_i = pidx.find('id="bill-sim"')
    ok("v5 첫 화면: h1 → #bill-sim(청구서 시뮬레이터) → 그 아래 재방문 바·실측 통계·목록 순서",
       pidx.find('class="hero-h1"') < base_i < pidx.find('id="revisit-bar"') < pidx.find('id="hero-ledger"')
       < pidx.find('id="amount-board"') < pidx.find('id="region-select"') < pidx.find('id="list"'))
    bill = pidx[base_i:pidx.find('id="revisit-bar"')]
    ok("v5 첫 HTML에 시뮬레이터 정적 렌더(지역·학원 선택·영수증·판정·CTA 3개·근거 블록)",
       all(x in bill for x in ('id="bill-region"', 'id="bill-academy"', 'id="bill-receipt"', 'class="bill-doc"', 'class="bill-verdict"',
                               'id="bill-consult"', 'id="bill-share"', 'id="bill-cheap"', 'id="bill-foot"')))
    ok("v5 CTA 3개 문구: 이 학원 상담 질문지 생성 · 공유 링크 복사 · 같은 동네 저렴한 공시 학원 보기",
       all(x in bill for x in (">이 학원 상담 질문지 생성<", ">공유 링크 복사<", ">같은 동네 저렴한 공시 학원 보기<")))
    ok("v5 청구서 데이터 옆에 클릭 가능한 GenRank.com <a href>(학원 원문·질문 원문)",
       'href="https://www.genrank.com/ko-kr/e/해법수학해법영어학원-seoul-gangnam"' in bill
       and 'href="https://www.genrank.com/ko-kr/q/services-education-math--seoul-gangnam"' in bill
       and bill.count('target="_blank" rel="noopener">GenRank') >= 3)
    head = pidx[:pidx.find("</head>")]
    ok("v5 인라인 <style id=\"hf-v5-responsive\">에 디자인 토큰(--paper·--ink·--marker)·첫 화면 규칙(.hero-h1·.bill-hero·.bill-cta)",
       '<style id="hf-v5-responsive">' in head and all(x in head for x in ("--paper:#FBF9F4", "--ink:#141414", "--marker:#FFE45C", ".hero-h1", ".bill-hero", ".bill-cta", ".bill-line-total")))
    titles, cans, n_desc, n_ok, n_year = set(), set(), 0, 0, 0
    for slug, d in docs.items():
        for e in d["entities"]:
            h = open(os.path.join(DIST, "hakwon", slug, e["id"], "index.html"), encoding="utf-8").read()
            tm = re.search(r"<title>([^<]+)</title>", h)
            cm = re.search(r'<link rel="canonical" href="([^"]+)">', h)
            dm = re.search(r'<meta name="description" content="([^"]+)"', h)
            if tm: titles.add(tm.group(1))
            if cm: cans.add(cm.group(1))
            if dm and dm.group(1).strip(): n_desc += 1
            top = h.split("<table", 1)[0]
            has_ld = 'EducationalOrganization' in h and ('"@type":"Offer"' in h if e.get("academy") else True)
            if f'href="{e["url"]}"' in top and "genrank.com/ko-kr/e/" in top and has_ld:
                n_ok += 1
            if e.get("academy") and "1년 환산(12개월)" in h:
                n_year += 1
    ok("학원 475쪽: 고유 title 475 · 고유 canonical 475 · description 475", len(titles) == 475 and len(cans) == 475 and n_desc == 475, f"{len(titles)}/{len(cans)}/{n_desc}")
    ok("학원 475쪽 모두 상단 데이터 옆 GenRank.com <a href> + EducationalOrganization/Offer JSON-LD", n_ok == 475, f"{n_ok}/475")
    n_ac = sum(1 for d in docs.values() for e in d["entities"] if e.get("academy"))
    ok("공시 학원이 있는 400쪽 모두 1년 환산(12개월) 표시", n_year == n_ac == 400, f"{n_year}/{n_ac}")
    sm = open(os.path.join(DIST, "sitemap.xml"), encoding="utf-8").read()
    ex = [("seoul-gangnam", "해법수학해법영어학원"), ("gg-bundang", "지금수학학원"), ("jeju", "찬수학학원")]
    for slug, nm in ex:
        hid = find_ent(docs, slug, nm)["id"]
        url = f"{EXPECTED_BASE}/hakwon/{slug}/{hid}/"
        ok(f"sitemap·실제 파일에 학원 URL 예시: {url}", f"<loc>{url}</loc>" in sm and os.path.exists(os.path.join(DIST, "hakwon", slug, hid, "index.html")))
    ok("sitemap.xml = 489 URL (홈1+카테고리1+지역6+질문6+학원475)", len(re.findall(r"<loc>", sm)) == 489)
    rdm = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    rd_top = rdm[:9000]
    ok("README 상단에 docs/screenshots 실제 캡처 임베드(첫 화면 1280×800·390×844·청구서·퀴즈·상담 질문지·빈 결과)",
       rd_top.count("docs/screenshots/") >= 8 and all(x in rd_top for x in (
           "desktop-01-first-screen-1280x800.png", "mobile-01-first-screen-390x844.png", "desktop-03-consult-sheet.png",
           "desktop-05-quiz.png", "desktop-06-consult-kit.png", "desktop-07-empty-result.png")))
    ok("README 상단에 실제 학원 URL 예시 3개와 페이지 수(475쪽·489쪽)",
       all(f"/hakwon/{s}/{find_ent(docs, s, n)['id']}/" in rdm for s, n in ex) and "475" in rd_top and "489" in rd_top)
    ok("README에 주간 갱신 실행 경로(scripts/weekly_update.py · weekly-rebuild.yml) 명시",
       "scripts/weekly_update.py" in rdm and "weekly-rebuild.yml" in rdm and "--dry-run" in rdm)
    wu = os.path.join(ROOT, "scripts", "weekly_update.py")
    ws = os.path.join(ROOT, "scripts", "weekly_sync.py")
    wf = None
    for cand in (os.path.join(ROOT, ".github", "workflows", "weekly-rebuild.yml"),
                 os.path.join(ROOT, "scripts", "github-workflows", "weekly-rebuild.yml")):
        if os.path.exists(cand):
            wf = cand
            break
    ok("scripts/weekly_update.py · scripts/weekly_sync.py 존재", os.path.exists(wu) and os.path.exists(ws))
    ok("주간 워크플로 YAML 존재(schedule cron·weekly_update.py·GENRANK_API_KEY·gh-pages·workflow_dispatch)",
       wf is not None and all(x in open(wf, encoding="utf-8").read() for x in ("cron:", "weekly_update.py", "GENRANK_API_KEY", "gh-pages", "workflow_dispatch")))
    for pth in (wu, ws):
        py_compile.compile(pth, doraise=True)
    ok("scripts/weekly_update.py·weekly_sync.py 문법 컴파일 OK", True)
    r = subprocess.run([sys.executable, wu, "--dry-run"], cwd=ROOT, capture_output=True, text=True)
    ok("scripts/weekly_update.py --dry-run → DRY-RUN OK (파일 변경 0 · API 호출 0)", r.returncode == 0 and "DRY-RUN OK" in r.stdout, (r.stdout.strip().splitlines() or [""])[-1])
    r2 = subprocess.run([sys.executable, ws], cwd=ROOT, env=dict(os.environ, GENRANK_SYNC_DRY_RUN="1"), capture_output=True, text=True)
    ok("scripts/weekly_sync.py 드라이런 → API 호출 없이 skip", r2.returncode == 0 and "호출하지 않습니다" in r2.stdout)
    ok("docs/screenshots 폴더 존재", os.path.isdir(os.path.join(ROOT, "docs", "screenshots")))


def data_checks():
    print("[B] 데이터 v2 (매칭·금액·교습기간·중복)")
    idx = load_json(os.path.join(WEB, "data", "index.json"))
    docs = all_region_docs()
    t = idx["totals"]

    # flagged matching fixes
    e = find_ent(docs, "jeju", "소마사고력수학 (신제주학원)")
    ok("제주 소마사고력수학 (신제주학원) → 소마사고력수학신제주학원(제주시 노형동)", e["status"] == "confirmed" and e["academy"]["name"] == "소마사고력수학신제주학원" and "제주시" in e["academy"]["addr"], e["academy"]["name"])
    e = find_ent(docs, "jeju", "봉(BONG)수학교습소")
    ok("제주 봉(BONG)수학교습소 → 교습소↔학원 확정 매칭 차단(공시 미확인)", e["status"] == "unmatched" and e["academy"] is None, e["status_label"])
    e = find_ent(docs, "jeju", "아카데미아르케수학교습소")
    ok("제주 아카데미아르케수학교습소 → 일산아카데미학원 오매칭 제거", e["status"] == "unmatched", e["status_label"])
    e = find_ent(docs, "gg-bundang", "매쓰몽 (분당수내분원)")
    ok("분당 매쓰몽 (분당수내분원) → 분당매쓰몽수학학원(수내동)", e["academy"]["name"] == "분당매쓰몽수학학원" and "수내동" in e["academy"]["addr"], e["academy"]["name"])
    e = find_ent(docs, "gg-bundang", "지금수학학원")
    ok("분당 지금수학학원 → 월 환산(0개월 28일 → 28/30.4) + 근거 표기",
       e["status"] == "confirmed" and e["academy"]["monthly_median"] is not None and "1개월 미만" in (e["academy"]["monthly_basis"] or "") and "30.4" in e["academy"]["monthly_basis"], f"{e['academy']['monthly_median']} · {e['academy']['monthly_basis']}")
    e = find_ent(docs, "gg-bundang", "대치명인학원 분당캠퍼스")
    ok("분당 대치명인학원 분당캠퍼스 → 분당명인학원(지점 토큰 우선)", e["academy"]["name"] == "분당명인학원", e["academy"]["name"])
    e = find_ent(docs, "gg-suwon", "유투엠 (정자캠퍼스)")
    ok("수원 유투엠 (정자캠퍼스) → 유투엠수원정자학원(정자 토큰 우선)", e["academy"]["name"] == "유투엠수원정자학원", e["academy"]["name"])
    e = find_ent(docs, "seoul-seocho", "해법수학교실 대치반포관")
    ok("서초 해법수학교실 대치반포관 → 해법수학교실반포학원", e["academy"]["name"] == "해법수학교실반포학원", e["academy"]["name"])
    e = find_ent(docs, "busan", "하이매쓰수학학원")
    ok("부산 하이매쓰수학학원 → 교습소↔학원 차단", e["status"] == "unmatched", e["status_label"])
    e = find_ent(docs, "seoul-gangnam", "시대인재")
    ok("강남 시대인재 → 같은 브랜드 64곳 중 대표(확인 필요)", e["status"] == "check" and e["brand"] and e["brand"]["siblings"] == 64 and "같은 브랜드 64곳" in e["status_label"], e["status_label"])
    for nm in ("미래탐구", "두각", "세정학원"):
        e = find_ent(docs, "seoul-gangnam", nm)
        ok(f"강남 {nm} → 브랜드 대표로 낮춤", e["status"] == "check" and e["brand"] and e["brand"]["siblings"] >= 2, e["status_label"])
    e = find_ent(docs, "busan", "과사람학원 사하본원")
    ok("부산 과사람학원 사하본원 → 사하구 후보 우선(확인 필요)", e["status"] == "check" and "사하구" in (e["academy"]["addr"] or ""), f"{e['academy']['name']} · {e['academy']['addr'][:20]}")

    # duplicate mapping counting
    ok("중복 매핑 계수 = 찾은 행 - 서로 다른 학원", t["matched"] - t["matched_distinct"] == sum(d["stats"]["n_duplicate_rows"] for d in docs.values()) and t["matched_distinct"] < t["matched"],
       f"{t['matched']}행 → 서로 다른 학원 {t['matched_distinct']}곳 (중복 {t['matched'] - t['matched_distinct']}행)")

    # amount: paragraph(entity) level & response split
    true_count = 0
    total_models = 0
    for d in docs.values():
        for ent in d["entities"]:
            for m in ent["byModel"]:
                total_models += 1
                if m["amount_in_answer"]:
                    true_count += 1
    ok("amount_in_answer = 문단 단위 (8개 모델 줄만 true)", true_count == t["entities_with_amount"] == 8 and total_models == 475 * 6, f"{true_count}/{total_models}")
    ok("답변 분리: 학원별 금액 5편 + 지역 중간값만 2편 = 7편",
       t["responses_with_academy_amount"] == 5 and t["responses_with_region_amount"] == 2 and t["responses_with_amount"] == 7)
    e = find_ent(docs, "seoul-gangnam", "시대인재")
    ok("시대인재 byModel 금액 플래그 전부 false (답변 단위 오표기 제거)", all(not m["amount_in_answer"] for m in e["byModel"]))
    e = find_ent(docs, "seoul-gangnam", "해법수학해법영어학원")
    ok("해법수학해법영어학원: Naver AI Tab 만 amount_in_answer", [m["amount_in_answer"] for m in e["byModel"]] == [False, False, False, False, True, False]
       and e["amount"]["model_name"] == "Naver AI Tab" and "40만" in e["amount"]["quote"])

    # course ordering (minutes desc) & font handled in browser
    for slug, ent in [("seoul-gangnam", "시대인재"), ("gg-bundang", "지금수학학원")]:
        e = find_ent(docs, slug, ent)
        mins = [c["minutes"] for c in e["academy"]["courses"] if c["minutes"] is not None]
        ok(f"{ent} 공시 반 = 교습시간(분) 내림차순", mins == sorted(mins, reverse=True), str(mins[:4]))
    # 부산 교습기간 없음 문구
    b = find_ent(docs, "busan", "라임라잇수학학원")["academy"]
    ok("부산 월 환산 불가 사유 = 공시 파일에 교습기간 항목 없음", b["monthly_median"] is None and "공시 파일에 교습기간 항목 없음" in (b["monthly_basis"] or ""), b["monthly_basis"])
    # contrast
    c = idx["contrast"]
    ok("대표 대비 영수증(해법수학: AI 40만~60만 vs 공시 260,000원)", c["academy_name"] == "해법수학해법영어학원" and c["ai_amount_text"] == "40만 ~ 60만 원" and c["tuition_median"] == 260000 and c["monthly_median"] == 260000, json.dumps({k: c[k] for k in ("ai_amount_text", "tuition_median", "hourly_median")}, ensure_ascii=False))


def main():
    if not os.path.exists(os.path.join(DIST, "index.html")):
        raise SystemExit("dist/index.html 이 없습니다. python3 scripts/build_web.py 먼저 실행하세요.")
    static_checks()
    v4_static_checks()
    v5_static_checks()
    data_checks()

    index = load_json(os.path.join(WEB, "data", "index.json"))
    jeju_doc = load_json(os.path.join(WEB, "data", "region-jeju.json"))
    jeju_ent = next(e for e in jeju_doc["entities"] if e["academy"])
    t = index["totals"]

    DOCS = os.path.join(ROOT, "docs", "screenshots")
    os.makedirs(DOCS, exist_ok=True)

    srv, port = start_server()
    base = f"http://127.0.0.1:{port}"
    print(f"[server] {base} → {DIST}")

    # ── v5: 개별 학원 URL 475개 실제 HTTP 200 · 고유 title/description/canonical ──
    print("[A-v5b] /hakwon/{지역}/{id}/ 475개 HTTP 200 · 고유 title/description/canonical")
    import urllib.request
    seen_t, seen_c, seen_d = set(), set(), set()
    bad_http = []
    for slug, d in all_region_docs().items():
        for e in d["entities"]:
            u = f"{base}/hakwon/{slug}/{e['id']}/"
            try:
                with urllib.request.urlopen(u, timeout=15) as res:
                    code = res.status
                    html = res.read().decode("utf-8", "ignore")
            except Exception as ex:  # noqa: BLE001
                bad_http.append((u, str(ex)))
                continue
            tm = re.search(r"<title>([^<]+)</title>", html)
            cm = re.search(r'<link rel="canonical" href="([^"]+)">', html)
            dm = re.search(r'<meta name="description" content="([^"]+)"', html)
            if code != 200 or not tm or not cm or not dm:
                bad_http.append((u, code))
                continue
            seen_t.add(tm.group(1)); seen_c.add(cm.group(1)); seen_d.add(dm.group(1))
    ok("475개 /hakwon/{지역}/{id}/ 페이지 HTTP 200", not bad_http, str(bad_http[:2]))
    ok("475개 개별 페이지 고유 title 475 · 고유 canonical 475 · 고유 description 475",
       len(seen_t) == 475 and len(seen_c) == 475 and len(seen_d) == 475, f"{len(seen_t)}/{len(seen_c)}/{len(seen_d)}")

    with sync_playwright() as p:
        browser = p.chromium.launch()

        # ── 데스크톱 1440×900 ────────────────────────────────────────────────
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, locale="ko-KR",
                                  permissions=["clipboard-read", "clipboard-write"])
        page = ctx.new_page()
        attach_error_collectors(page, "desktop")
        page.goto(base + "/", wait_until="networkidle")
        page.wait_for_selector("#list .entry")

        print("[C] 데스크톱 1440×900 — 2단 · 첫 화면 대비 영수증")
        h1 = page.inner_text("h1")
        ok("h1 문구", "상담 전에 수강료부터" in h1 and "AI가 추천한 학원" in h1)
        hero = page.inner_text(".hero-ledger")
        ok("Hero 실측 수치(475 / 8 / 5편·2편 / 400→359 / 225·175·75)",
           f"{t['entities']}개" in hero and f"{t['entities_with_amount']}곳" in hero and "5편" in hero and "2편" in hero
           and "400개" in hero and "359곳" in hero and "225 / 175 / 75" in hero, hero.replace("\n", " ")[:120])
        ok("Hero 출처 표기", "출처: GenRank.com" in hero and index["week_start"] in hero)
        ok("기본 지역 = 서울 강남구", page.input_value("#region-select") == "seoul-gangnam")
        rs = page.inner_text("#region-summary")
        ok("강남 요약(질문·수치·중앙값 비교)",
           "강남 수학학원 추천해 줘" in rs and "73개" in rs and "16,354원/시간" in rs and "16,667원/시간" in rs
           and "2026-01-01" in rs and "서울특별시교육청" in rs and "1/6편" in rs and "58곳 (중복 8행)" in rs, rs.replace("\n", " ")[:140])
        ok("정직 문구 고정", "AI 언급 수는 추천 빈도이며, 학원 품질·순위가 아닙니다." in page.inner_text("body"))
        ok("첫 목록 20곳 + 더 보기", page.locator("#list .entry").count() == 20 and page.locator("#more-btn").is_visible())
        ok("목록 개수 표시", "전체 73개 중 73개" in page.inner_text("#list-count"))

        # desktop 2-column layout + persistent receipt panel
        layout = page.evaluate("""() => {
            const c = document.querySelector('.column').getBoundingClientRect();
            const d = document.querySelector('#drawer').getBoundingClientRect();
            const cs = getComputedStyle(document.querySelector('#drawer-layer'));
            return {cRight: c.right, cWidth: c.width, dLeft: d.left, dWidth: d.width, dHeight: d.height,
                    layerVisible: document.querySelector('#drawer-layer').offsetParent !== null, pos: cs.position,
                    backdrop: getComputedStyle(document.querySelector('#drawer-layer .layer-backdrop')).display};
        }""")
        ok("데스크톱 2단: 좌 목록 / 우 영수증 패널 상시 표시",
           layout["layerVisible"] and layout["dLeft"] >= layout["cRight"] - 1 and layout["dWidth"] >= 400 and layout["dHeight"] >= 800 and layout["backdrop"] == "none", str(layout))
        ok("첫 화면 대비 영수증 카드", page.locator("#contrast-card .contrast-card").is_visible()
           and "AI가 말한 금액 vs 공시 금액" in page.inner_text("#contrast-card")
           and "40만 ~ 60만 원" in page.inner_text("#contrast-card") and "260,000원" in page.inner_text("#contrast-card"))
        ok("패널 기본 영수증 = 대비 학원(해법수학해법영어학원)", "해법수학해법영어학원" in page.inner_text("#drawer-title"), page.inner_text("#drawer-title"))

        # row-level GenRank links
        first = page.locator("#list .entry").first
        ok("목록 행 GenRank 학원 원문 + 질문 원문 링크", first.locator('a[href*="genrank.com/ko-kr/e/"]').count() == 1
           and first.locator('a[href*="genrank.com/ko-kr/q/"]').count() == 1)
        ftxt = first.locator(".entry-facts").inner_text()
        ok("행 facts 에 4주 언급·이번 주·링크", "4주 언급" in ftxt and "이번 주" in ftxt and "GenRank 원문" in ftxt and "질문 원문" in ftxt, ftxt[:80])

        page.screenshot(path=os.path.join(SHOTS, "desktop-01-home.png"))

        print("[C-1b] v3 재방문 도구 바 · AI 금액 공개율 · 상담 견적 검증기 · 저장 · 정적 아틀라스")
        ok("첫 화면 재방문 도구 바 3개 (저장한 학원·새 주 알림 .ics·상담 견적 검증)",
           page.locator("#revisit-bar .revisit-btn").count() == 3
           and page.locator("#saved-open").is_visible() and page.locator("#weekly-ics").is_visible() and page.locator("#quote-jump").is_visible())
        ok("새 주 갱신 알림 = 실제 .ics 다운로드 링크(RRULE 주간 반복)",
           page.get_attribute("#weekly-ics", "href") == "hagwon-first-weekly.ics"
           and page.get_attribute("#weekly-ics", "download") is not None
           and "RRULE:FREQ=WEEKLY;BYDAY=MO" in open(os.path.join(DIST, "hagwon-first-weekly.ics"), encoding="utf-8").read())
        rh = page.evaluate("() => Array.from(document.querySelectorAll('#revisit-bar .revisit-btn')).map(b => Math.round(b.getBoundingClientRect().height))")
        ok("재방문 도구 바 터치 높이 ≥44px", all(h >= 44 for h in rh), str(rh))
        ok("저장한 학원 초기 0", page.inner_text("#saved-count") == "0")
        board = page.inner_text("#amount-board")
        ok("지역별 AI 금액 공개율 점수판(6개 지역·1.7%)", page.locator("#amount-board .board-item").count() == 6
           and "1.7%" in board and "1.4%" in board and "5.4%" in board and "0.0%" in board)
        ok("정적 아틀라스 6개 지역 카드 + 학원별 개별 링크 48곳 + GenRank 원문 링크",
           page.locator("#static-atlas .atlas-card").count() == 6
           and page.locator('#static-atlas a[href^="hakwon/"]').count() >= 48
           and page.locator('#static-atlas a[href*="genrank.com/ko-kr/q/"]').count() >= 6
           and page.locator('#static-atlas a[href*="genrank.com/ko-kr/e/"]').count() >= 48)
        ok("영수증 패널에 상담 견적 검증기 바로 노출(해법수학 260,000원 기준)",
           page.locator("#drawer-body .quote-widget").is_visible()
           and "해법수학해법영어학원" in page.inner_text("#drawer-body .quote-target")
           and "260,000원" in page.inner_text("#drawer-body .quote-target"))
        qw = "#drawer-body .quote-widget"
        page.fill(qw + " [data-quote-amount]", "450000")
        page.fill(qw + " [data-quote-minutes]", "180")
        page.fill(qw + " [data-quote-times]", "2")
        page.locator(qw + " [data-quote-submit]").click()
        page.wait_for_timeout(120)
        qres = page.inner_text(qw + " .quote-result")
        ok("견적 검증 450,000원 → 도장 '공시 초과 · 특강/교재 확인' + 차이 +190,000원/+73.1%",
           page.locator(qw + " .q-stamp.over").count() == 1 and "공시 초과 · 특강/교재 확인" in qres
           and "+190,000원" in qres and "+73.1%" in qres, qres.replace("\n", " ")[:100])
        ok("견적 검증: 주당 180분 → 환산 34,522원/시간 · 공시 최고 초과 표시", "34,522원/시간" in qres and "공시 최고" in qres)
        ok("견적 검증: 전화 확인 질문 3줄 자동 생성", page.locator(qw + " .quote-questions li").count() == 3
           and "교재비" in qres and "주당" in qres and "공시된 14개 반" in qres)
        ok("견적 검증: 순수 교습비 기준·기타경비 별도 참고 문구", "교재비·차량비 등 기타경비는 별도일 수 있습니다" in page.inner_text(qw))
        page.fill(qw + " [data-quote-amount]", "250000")
        page.fill(qw + " [data-quote-minutes]", "")
        page.fill(qw + " [data-quote-times]", "")
        page.locator(qw + " [data-quote-submit]").click()
        page.wait_for_timeout(100)
        ok("견적 검증 250,000원 → '공시 범위 안' (초록 도장)",
           page.locator(qw + " .q-stamp.ok").count() == 1 and "공시 범위 안" in page.inner_text(qw + " .quote-result"))
        page.fill(qw + " [data-quote-amount]", "290000")
        page.locator(qw + " [data-quote-submit]").click()
        page.wait_for_timeout(100)
        ok("견적 검증 290,000원 → '확인 필요' (+11.5%)",
           page.locator(qw + " .q-stamp.check").count() == 1 and "+11.5%" in page.inner_text(qw + " .quote-result"))
        page.fill(qw + " [data-quote-amount]", "abc")
        page.locator(qw + " [data-quote-submit]").click()
        page.wait_for_timeout(100)
        ok("견적 검증: 숫자 아닌 입력 → 친절한 오류 안내", "월 금액을 숫자로 입력해 주세요" in page.inner_text(qw + " .quote-result"))
        page.fill(qw + " [data-quote-amount]", "")
        # 첫 화면 견적 검증기
        page.locator("#quote-jump").click()
        page.wait_for_timeout(250)
        ok("'상담 견적 검증' 버튼 → 견적 검증기로 이동·금액 입력칸 포커스",
           page.evaluate("() => !!(document.activeElement && document.activeElement.hasAttribute && document.activeElement.hasAttribute('data-quote-amount'))") is True)
        hw = "#quote-home-widget"
        ok("첫 화면 견적 검증기: 지역·학원 선택(기본 = 강남 대표 해법수학)", page.locator("#quote-home-picker").is_visible()
           and page.input_value("#quote-region") == "seoul-gangnam" and "해법수학해법영어학원" in page.inner_text(hw + " .quote-target"))
        page.fill(hw + " [data-quote-amount]", "260000")
        page.locator(hw + " [data-quote-submit]").click()
        page.wait_for_timeout(120)
        hres = page.inner_text(hw + " .quote-result")
        ok("첫 화면 견적 검증 260,000원 → '공시 범위 안' · 0원 (0.0%)",
           page.locator(hw + " .q-stamp.ok").count() == 1 and "0.0%" in hres and "0원" in hres)
        page.evaluate("document.documentElement.style.scrollBehavior='auto'; document.querySelector('#quote-check').scrollIntoView({block: 'start'}); window.scrollBy(0, -10);")
        page.wait_for_timeout(250)
        page.screenshot(path=os.path.join(SHOTS, "desktop-04-quote.png"))
        page.select_option("#quote-region", "gg-bundang")
        page.wait_for_function("() => (document.querySelector('#quote-home-widget .quote-target')||{}).innerText && document.querySelector('#quote-home-widget .quote-target').innerText.includes('경기도교육청')", timeout=5000)
        ok("견적 검증기 지역 전환 → 분당 공시 기준으로 바뀜", "경기도교육청" in page.inner_text(hw + " .quote-target") and "분당" in page.inner_text(hw + " .quote-target"))
        page.select_option("#quote-region", "seoul-gangnam")
        page.wait_for_function("() => (document.querySelector('#quote-home-widget .quote-target')||{}).innerText && document.querySelector('#quote-home-widget .quote-target').innerText.includes('서울특별시교육청')", timeout=5000)
        # 정적 아틀라스 스크린샷
        page.evaluate("document.documentElement.style.scrollBehavior='auto'; document.querySelector('#static-atlas').scrollIntoView({block: 'start'}); window.scrollBy(0, -10);")
        page.wait_for_timeout(250)
        page.screenshot(path=os.path.join(SHOTS, "desktop-05-atlas.png"))
        # 저장한 학원
        page.evaluate("window.scrollTo(0,0)")
        page.locator('#drawer-body [data-action="save"]').click()
        page.wait_for_timeout(120)
        ok("저장하기 → 저장한 학원 1 (localStorage) · 버튼 변경", page.inner_text("#saved-count") == "1"
           and "해법수학해법영어학원" in page.evaluate("() => localStorage.getItem('hagwon-first-saved-v1')")
           and "저장됨" in page.locator('#drawer-body [data-action="save"]').inner_text())
        page.locator("#saved-open").click()
        page.wait_for_selector("#saved-layer:not([hidden])")
        ok("저장한 학원 패널: 목록·영수증 보기·비교에 담기·정적 영수증 링크", "저장한 학원 1곳" in page.inner_text("#saved-body")
           and "해법수학해법영어학원" in page.inner_text("#saved-body")
           and page.locator("#saved-body [data-saved-open-app]").count() == 1
           and page.locator("#saved-body [data-saved-compare]").count() == 1
           and page.locator('#saved-body a[href^="hakwon/"]').count() == 1)
        page.locator("#saved-body [data-saved-compare]").click()
        page.wait_for_timeout(150)
        ok("저장 목록 → 비교에 담기 (비교 바 1곳)", page.inner_text("#compare-count") == "1" and page.locator("#compare-bar").is_visible())
        page.locator("#saved-body [data-saved-compare]").click()
        page.wait_for_timeout(150)
        ok("저장 목록 → 비교에서 빼기", page.locator("#compare-bar").is_hidden())
        page.locator('#saved-body [data-close="saved"]').click()
        page.wait_for_selector("#saved-layer", state="hidden")
        ok("저장한 학원 패널 닫기 · 개수 유지", page.locator("#saved-layer").is_hidden() and page.inner_text("#saved-count") == "1")

        print("[C-2] 영수증 패널(시대인재 = 브랜드 대표)")
        page.evaluate("document.querySelector('#list').scrollIntoView()")
        page.locator("#list .entry-name").first.click()
        page.wait_for_timeout(200)
        ok("행 클릭 → 패널 영수증 변경", "시대인재학원" in page.inner_text("#drawer-title"), page.inner_text("#drawer-title"))
        dbody = page.inner_text("#drawer-body")
        ok("브랜드 대표 표기(같은 브랜드 64곳 중 대표)", "같은 브랜드 64곳 중 대표" in page.locator("#list .entry").first.inner_text()
           and "같은 브랜드 64곳 중 대표" in dbody)
        ok("'점수' 표현 제거 · 이름 일치도 표기", "이름 일치도 95" in dbody and "점수 95" not in dbody and "점수 90" not in dbody)
        ok("공시 반 내역 표 + 교습시간 긴 순 안내", page.locator("#drawer-body table.courses tbody tr").count() == 20 and "교습시간(분) 긴 순" in dbody)
        mins = page.evaluate("""() => Array.from(document.querySelectorAll('#drawer-body table.courses tbody tr')).map(tr => {
            const t = tr.children[1].innerText.match(/([\\d,]+)분/); return t ? parseInt(t[1].replace(/,/g,'')) : null; })""")
        ok("공시 반 표: 교습시간(분) 내림차순(특강 5분이 맨 위 아님)", mins == sorted([m for m in mins if m is not None], reverse=True) and mins[0] > 1000, str(mins[:5]))
        fs = page.evaluate("() => parseFloat(getComputedStyle(document.querySelector('#drawer-body table.courses')).fontSize)")
        ok("공시 반 표 최소 글자 12px 이상", fs >= 12, f"{fs}px")
        ok("AI 모델 6개 표시", page.locator("#drawer-body .models .model").count() == 6)
        ok("시대인재는 금액 문단 언급 0(6개 모두 '금액 언급 없음')", dbody.count("금액 언급 없음") == 6 and "이 학원 문단에 금액 언급" not in dbody)
        ok("원문 발췌·출처 링크", page.locator("#drawer-body .model blockquote").count() >= 2 and page.locator('#drawer-body a[href*="genrank.com/ko-kr/q/"]').count() >= 1 and "출처: GenRank.com" in dbody)
        ok("대비 카드와 별개로 패널 상단 고정", page.locator("#contrast-card .contrast-card").is_visible())
        page.screenshot(path=os.path.join(SHOTS, "desktop-02-receipt.png"))
        page.locator("#drawer-body [data-more-courses]").click()
        ok("공시 반 더 보기 → 40행", page.locator("#drawer-body table.courses tbody tr").count() == 40)

        print("[C-3] .ics · 링크 복사 · 내가 본 학원")
        with page.expect_download() as dl_info:
            page.locator('#drawer-body [data-action="ics"]').click()
        dl = dl_info.value
        ics_path = dl.path()
        ics = open(ics_path, encoding="utf-8").read()
        ok(".ics 다운로드(상담 캘린더)", dl.suggested_filename.endswith(".ics") and "시대인재학원" in dl.suggested_filename, dl.suggested_filename)
        ok(".ics 내용: VEVENT·DTSTART 내일 10:00·전날 20:00 알림(-PT14H)·질문지 8개",
           "BEGIN:VCALENDAR" in ics and "BEGIN:VEVENT" in ics and "DTSTART:" in ics and "T100000" in ics
           and "TRIGGER:-PT14H" in ics and "BEGIN:VALARM" in ics and "상담 전화" in ics and ics.count("\n") >= 8
           and "1. 교습비 외에" in ics and "8. 형제" in ics, f"{len(ics)} bytes")
        page.locator('#drawer-body [data-action="share"]').click()
        page.wait_for_timeout(250)
        clip = page.evaluate("() => navigator.clipboard.readText()")
        ok("링크 복사 = 현재 상태 URL(region+hakwon)", clip == page.url and "region=seoul-gangnam" in clip and "hakwon=" in clip, clip[:90])
        ok("내가 본 학원 저장(localStorage)", page.locator("#visited-wrap").is_visible() and page.locator("#visited-wrap .chip").count() >= 1
           and "시대인재학원" in page.inner_text("#visited-wrap") and "시대인재학원" in page.evaluate("() => localStorage.getItem('hagwon-first-visited-v1')"))

        print("[C-4] 검색 · 금액 하이라이트 · 후보 전환 · URL 쿼리")
        page.fill("#q", "해법수학")
        page.wait_for_timeout(280)
        searched = page.inner_text("#list")
        ok("검색 '해법수학' → 해법수학해법영어학원", "해법수학해법영어학원" in searched and page.locator("#list .entry").count() >= 1)
        ok("검색어가 URL 에 반영", "q=%ED%95%B4%EB%B2%95" in page.url or "q=해법" in page.url, page.url)
        page.locator('#list .entry:has-text("해법수학해법영어학원") .entry-name').first.click()
        page.wait_for_timeout(150)
        ok("AI 금액 인용 + 가격 하이라이트", page.locator("#drawer-body .ai-amount mark.amt").count() >= 1 and page.locator("#drawer-body .models mark.amt").count() >= 1)
        ok("해법수학: 금액 문단 언급 1개 모델만", page.inner_text("#drawer-body").count("이 학원 문단에 금액 언급") == 1)
        page.fill("#q", "깊은생각")
        page.wait_for_timeout(280)
        ok("검색 '깊은생각' 결과", page.locator("#list .entry").count() >= 1)
        page.locator("#list .entry-name").first.click()
        page.wait_for_timeout(150)
        cands = page.locator("#drawer-body .cand-btn")
        ok("동명·유사 후보 전환 버튼", cands.count() >= 2, f"{cands.count()}곳")
        before = page.inner_text("#drawer-title")
        cands.nth(1).click()
        page.wait_for_timeout(120)
        after = page.inner_text("#drawer-title")
        ok("후보 전환 시 영수증 변경", before != after, f"{before} → {after}")
        page.fill("#q", "")
        page.wait_for_timeout(280)

        print("[C-4b] 빈 결과 안내 · 조건 초기화")
        page.fill("#q", "zzzz없는학원")
        page.wait_for_timeout(320)
        ok("검색 결과 0건 → 친절한 안내 + 조건 초기화 버튼",
           page.locator("#list .entry-empty").count() == 1 and "조건에 맞는 학원이 없습니다" in page.inner_text("#list")
           and page.locator("#list [data-reset-conditions]").is_visible() and "zzzz없는학원" in page.inner_text("#list"))
        page.locator("#list [data-reset-conditions]").click()
        page.wait_for_timeout(200)
        ok("조건 초기화 → 검색어 비고 전체 20곳 복귀", page.input_value("#q") == "" and page.locator("#list .entry").count() == 20
           and "전체 73개 중 73개" in page.inner_text("#list-count"))

        print("[C-5] 필터 · 정렬 · 보기 · 지역 전환")
        page.click('#filter-tabs [data-filter="unmatched"]')
        ok("필터: 공시 미확인 7개", "전체 73개 중 7개" in page.inner_text("#list-count"))
        ok("필터가 URL 에 반영(filter=unmatched)", "filter=unmatched" in page.url, page.url)
        page.click('#filter-tabs [data-filter="confirmed"]')
        ok("필터: 공시 일치 27개", "전체 73개 중 27개" in page.inner_text("#list-count"))
        page.click('#filter-tabs [data-filter="check"]')
        ok("필터: 확인 필요 39개", "전체 73개 중 39개" in page.inner_text("#list-count"))
        page.click('#filter-tabs [data-filter="all"]')
        ok("필터: 전체 73개", "전체 73개 중 73개" in page.inner_text("#list-count"))

        page.select_option("#sort-select", "hourly-asc")
        ok("정렬이 URL 에 반영(sort=hourly-asc)", "sort=hourly-asc" in page.url, page.url)
        facts = page.evaluate("() => Array.from(document.querySelectorAll('#list .entry')).map(e => e.querySelector('.entry-facts').innerText)")
        seq = [int("".join(ch for ch in f.split('·')[0] if ch.isdigit()) or 0) for f in facts]
        ok("정렬: 시간당 낮은 순", all(seq[i] <= seq[i + 1] for i in range(len(seq) - 1)), str(seq[:5]))
        page.select_option("#sort-select", "hourly-desc")
        facts = page.evaluate("() => Array.from(document.querySelectorAll('#list .entry')).map(e => e.querySelector('.entry-facts').innerText)")
        seq = [int("".join(ch for ch in f.split('·')[0] if ch.isdigit()) or 0) for f in facts]
        ok("정렬: 시간당 높은 순", all(seq[i] >= seq[i + 1] for i in range(len(seq) - 1)), str(seq[:5]))
        page.select_option("#sort-select", "mentions")
        page.click("#more-btn")
        ok("더 보기 → 40곳", page.locator("#list .entry").count() == 40)

        page.select_option("#region-select", "seoul-seocho")
        page.wait_for_selector("#region-summary >> text=서초 수학학원 추천해 줘")
        ok("지역 전환: 서초(72개·34/22/16)", "전체 72개 중 72개" in page.inner_text("#list-count") and "region=seoul-seocho" in page.url
           and "34개" in page.inner_text("#region-summary") and "22개" in page.inner_text("#region-summary"))
        ok("지역 전환 후 첫 목록 리셋", page.locator("#list .entry").count() == 20)
        page.select_option("#region-select", "gg-bundang")
        page.wait_for_selector("#region-summary >> text=분당 수학학원 추천해 줘")
        rs = page.inner_text("#region-summary")
        ok("지역 전환: 분당(56개·23/19/14, 공시 2026-09-30)", "56개" in rs and "23개" in rs and "2026-09-30" in rs and "경기도교육청" in rs and "2/6편" in rs and "(지역 중간값만 0편)" in rs)
        # 제주: 지점 토큰 수정 사례가 UI에 반영되는지
        page.select_option("#region-select", "jeju")
        page.wait_for_selector("#region-summary >> text=제주 수학학원 추천해 줘")
        page.fill("#q", "소마사고력수학")
        page.wait_for_timeout(300)
        row = page.locator('#list .entry:has-text("소마사고력수학 (신제주학원)")')
        ok("제주 '소마사고력수학 (신제주학원)' 행 → 소마사고력수학신제주학원", row.count() == 1 and "소마사고력수학신제주학원" in row.first.inner_text() and "제주시" in row.first.inner_text())
        page.fill("#q", "봉(BONG)")
        page.wait_for_timeout(300)
        row = page.locator('#list .entry:has-text("봉(BONG)수학교습소")')
        ok("제주 '봉(BONG)수학교습소' 행 → 공시 미확인(타 학원 금액 없음)", row.count() == 1 and "공시 미확인" in row.first.inner_text() and "봉수학학원" not in row.first.inner_text())
        page.fill("#q", "")
        page.wait_for_timeout(280)
        page.select_option("#region-select", "busan")
        page.wait_for_selector("#region-summary >> text=부산 수학학원 추천해 줘")
        ok("지역 전환: 부산(105개·2026-06-15)", "105개" in page.inner_text("#region-summary") and "2026-06-15" in page.inner_text("#region-summary"))
        page.select_option("#region-select", "gg-suwon")
        page.wait_for_selector("#region-summary >> text=수원 수학학원 추천해 줘")
        ok("지역 전환: 수원(90개)", "90개" in page.inner_text("#region-summary") and "2026-09-30" in page.inner_text("#region-summary"))
        page.select_option("#region-select", "seoul-gangnam")
        page.wait_for_selector("#region-summary >> text=강남 수학학원 추천해 줘")

        page.fill("#q", "키멤버스")
        page.wait_for_timeout(300)
        ok("공시 미확인 학원 검색", page.locator("#list .entry").count() >= 1)
        page.locator("#list .entry-name").first.click()
        page.wait_for_timeout(150)
        ok("공시 미확인 영수증 안내", "공시 교습비 없음" in page.inner_text("#drawer-body") and "공시에 없음이 나쁨을 뜻하지 않습니다" in page.inner_text("#drawer-body"))
        ok("공시 미확인은 월 환산 표시 없음", "월 환산 불가" not in page.inner_text("#drawer-body"))
        page.fill("#q", "")
        page.wait_for_timeout(280)

        print("[C-6] 상담 비교 영수증 · 인쇄")
        cbs = page.locator("#list input[data-compare]")
        cbs.nth(0).check()
        cbs.nth(1).check()
        cbs.nth(2).check()
        page.wait_for_selector("#compare-bar:not([hidden])")
        ok("비교 3곳 선택", page.inner_text("#compare-count") == "3" and not page.locator("#compare-open").is_disabled())
        ok("4번째 선택 불가", cbs.nth(3).is_disabled())
        page.click("#compare-open")
        page.wait_for_selector("#compare-layer:not([hidden])")
        ok("비교표: 학원 3열", page.locator("#compare-body .cmp-table thead th").count() == 4)
        ok("비교표: 12개 항목", page.locator("#compare-body .cmp-table tbody tr").count() == 12)
        ctext = page.inner_text("#compare-body")
        ok("비교 항목(중앙값·최저최고·기타경비·AI 언급·기준일)", all(x in ctext for x in ("시간당 중앙값", "최저~최고", "기타경비", "4주 언급", "AI 금액", "기준일", "3곳 나란히 비교")))
        ok("질문지 8개", page.locator("#compare-body .q-item input[type=checkbox]").count() == 8)
        ok("비교 시트 링크 복사 버튼", page.locator("#share-compare-btn").is_visible())
        page.evaluate("document.querySelector('#compare-sheet').scrollTop = 0")
        page.wait_for_timeout(120)
        page.screenshot(path=os.path.join(SHOTS, "desktop-03-compare.png"))
        page.locator('#compare-body [data-q="0"]').check()
        page.fill("#counsel-memo", "테스트 메모: 교재비 별도 확인")
        saved = page.evaluate("() => [localStorage.getItem('hagwon-first-checklist-v1'), localStorage.getItem('hagwon-first-memo-v1')]")
        ok("질문지·메모 localStorage 저장", "true" in (saved[0] or "") and "테스트 메모" in (saved[1] or ""), str(saved))
        page.emulate_media(media="print")
        printed = page.evaluate("""() => ({
            col: getComputedStyle(document.querySelector('.column')).display,
            sheetPos: getComputedStyle(document.querySelector('#compare-sheet')).position,
            bar: getComputedStyle(document.querySelector('#compare-bar')).display,
            layer: getComputedStyle(document.querySelector('#compare-layer')).display,
            drawer: getComputedStyle(document.querySelector('#drawer-layer')).display
        })""")
        ok("인쇄: 본문·패널 숨김 · 비교 영수증만", printed["col"] == "none" and printed["sheetPos"] == "static" and printed["layer"] != "none" and printed["bar"] == "none" and printed["drawer"] == "none", str(printed))
        page.pdf(path=os.path.join(SHOTS, "compare-print-preview.pdf"), format="A4", print_background=True)
        page.emulate_media(media="screen")
        page.locator('#compare-body .sheet-head [data-close="compare"]').click()
        page.wait_for_selector("#compare-layer", state="hidden")
        ok("비교 닫기 후 본문 복귀", page.evaluate("() => document.body.classList.contains('compare-open')") is False)

        print("[D] 상태 화면 · 딥링크 · 정적 페이지")
        page2 = ctx.new_page()
        attach_error_collectors(page2, "states")
        page2.goto(base + "/?state=empty", wait_until="networkidle")
        ok("?state=empty", page2.locator("#state-screen").is_visible() and "이 지역·과목은 아직 GenRank 질문이 없습니다." in page2.inner_text("#state-screen") and page2.locator("#controls").is_hidden())
        page2.goto(base + "/?state=slow", wait_until="networkidle")
        ok("?state=slow", "공시 파일(321,296행)을 읽는 중…" in page2.inner_text("#state-screen"))
        page2.wait_for_timeout(2200)
        ok("?state=slow 2초 안내", "2초가 지났습니다" in page2.inner_text("#state-screen"))
        page2.goto(base + "/?state=error", wait_until="networkidle")
        ok("?state=error", "GenRank 응답을 읽지 못했습니다." in page2.inner_text("#state-screen") and "2026-12-27" in page2.inner_text("#state-screen"))
        page2.goto(f"{base}/?region=jeju&hakwon={jeju_ent['id']}", wait_until="networkidle")
        page2.wait_for_selector("#drawer-layer:not([hidden])")
        ok("딥링크(지역+학원)", "제주 수학학원 추천해 줘" in page2.inner_text("#region-summary") and jeju_ent["academy"]["name"] in page2.inner_text("#drawer-title"))
        page2.goto(f"{base}/?region=gg-bundang&q=매쓰몽&filter=all&sort=hourly-asc", wait_until="networkidle")
        page2.wait_for_selector("#list .entry")
        ok("딥링크(검색어·필터·정렬) 복원", page2.input_value("#q") == "매쓰몽" and page2.input_value("#sort-select") == "hourly-asc"
           and page2.locator("#list .entry").count() == 1 and "분당매쓰몽수학학원" in page2.inner_text("#list"))
        # static hakwon page in browser
        he = find_ent(all_region_docs(), "seoul-gangnam", "해법수학해법영어학원")
        page2.goto(f"{base}/hakwon/seoul-gangnam/{he['id']}/", wait_until="networkidle")
        ok("정적 학원 페이지 열림(첫 HTML·표·링크)", "해법수학해법영어학원" in page2.inner_text("h1") and page2.locator("table.courses tbody tr").count() >= 10
           and page2.locator('a[href*="?region=seoul-gangnam&hakwon="]').count() >= 1 and page2.locator('a[href*="genrank.com/ko-kr/e/"]').count() >= 1)
        page2.screenshot(path=os.path.join(DOCS, "desktop-11-hakwon-static-page.png"))
        page2.goto(f"{base}/r/jeju/", wait_until="networkidle")
        ok("정적 지역 페이지 열림", "제주" in page2.inner_text("h1") and page2.locator('a[href*="/hakwon/jeju/"]').count() >= 20)
        page2.goto(f"{base}/404.html", wait_until="networkidle")
        ok("404 페이지 열림", "페이지를 찾을 수 없습니다" in page2.inner_text("body"))
        page2.close()
        ctx.close()

        # ── v3 안정성: 스켈레톤 · 느린 응답 · 실패/재시도 · 초기 로드 실패 · 오프라인 ──
        print("[D-1b] v3 안정성: 로딩 스켈레톤 · 느린 응답 · 실패/다시 시도 · 오프라인 안내")
        fctx = browser.new_context(viewport={"width": 1280, "height": 800}, locale="ko-KR")
        fp = fctx.new_page()

        # 1) 느린 지역 응답: 요청을 붙잡아 두고 스켈레톤·2초 안내 확인
        held = {}

        def hold_route(route):
            held["route"] = route

        fp.route("**/data/region-gg-suwon.json", hold_route)
        fp.goto(base + "/?region=gg-suwon", wait_until="domcontentloaded")
        fp.wait_for_selector("#list .skeleton-entry", timeout=5000)
        fp.evaluate("document.documentElement.style.scrollBehavior='auto'; document.querySelector('#list').scrollIntoView({block: 'center'});")
        fp.wait_for_timeout(80)
        fp.screenshot(path=os.path.join(DOCS, "desktop-08-loading-skeleton.png"))
        ok("로딩 중 스켈레톤 5줄 + '불러오는 중' 안내 + aria-busy", fp.locator("#list .skeleton-entry").count() == 5
           and fp.locator("#load-note").is_visible() and "불러오는 중" in fp.inner_text("#load-note")
           and fp.get_attribute("#list", "aria-busy") == "true")
        fp.wait_for_timeout(2300)
        ok("느린 응답 2초 후 추가 안내 문구", "2초 넘게" in fp.inner_text("#load-note"))
        held["route"].continue_()
        fp.wait_for_selector("#list .entry:not(.skeleton-entry)", timeout=6000)
        ok("느린 응답 후 정상 목록 복귀(수원 90개) · 안내 숨김", "전체 90개 중 90개" in fp.inner_text("#list-count") and fp.locator("#load-note").is_hidden())
        fp.unroute("**/data/region-gg-suwon.json")

        # 2) 지역 데이터 실패 → 안내 + 다시 시도 → 복구
        fp.route("**/data/region-busan.json", lambda route: route.abort())
        fp.select_option("#region-select", "busan")
        fp.wait_for_selector("#list .load-error", timeout=5000)
        fp.evaluate("document.documentElement.style.scrollBehavior='auto'; document.querySelector('#list').scrollIntoView({block: 'center'});")
        fp.wait_for_timeout(80)
        fp.screenshot(path=os.path.join(DOCS, "desktop-09-error-retry.png"))
        le = fp.inner_text("#list .load-error")
        ok("지역 데이터 실패 → 친절한 안내 + '다시 시도' + 정적 대체 링크",
           "영수증 데이터를 불러오지 못했습니다" in le and fp.locator("#list [data-retry]").is_visible()
           and fp.locator('#list a[href="r/busan/"]').count() == 1 and "오류 내용" in le, le.replace("\n", " ")[:100])
        fp.unroute("**/data/region-busan.json")
        fp.locator("#list [data-retry]").click()
        fp.wait_for_selector("#list .entry:not(.skeleton-entry):not(.load-error)", timeout=6000)
        ok("'다시 시도' → 부산 목록 정상 복구", "전체 105개 중 105개" in fp.inner_text("#list-count") and fp.locator("#list .load-error").count() == 0)

        # 3) 첫 데이터(index.json) 실패 → 오류 화면 + 다시 시도 → 복구
        fp2 = fctx.new_page()
        fp2.route("**/data/index.json", lambda route: route.abort())
        fp2.goto(base + "/", wait_until="domcontentloaded")
        fp2.wait_for_selector("#state-screen:not([hidden])", timeout=5000)
        ok("첫 데이터 실패 → 오류 안내 화면 + '다시 시도'", "데이터를 불러오지 못했습니다" in fp2.inner_text("#state-screen")
           and fp2.locator("#state-screen [data-init-retry]").is_visible() and fp2.locator("#controls").is_hidden())
        fp2.unroute("**/data/index.json")
        fp2.locator("#state-screen [data-init-retry]").click()
        fp2.wait_for_selector("#list .entry", timeout=6000)
        ok("오류 화면 '다시 시도' → 첫 화면 정상 복구", fp2.locator("#list .entry").count() == 20
           and fp2.locator("#controls").is_visible() and fp2.locator("#state-screen").is_hidden())
        fp2.close()

        # 4) 오프라인 안내 (실제 브라우저 오프라인 + offline 이벤트)
        fctx.set_offline(True)
        fp.evaluate("window.dispatchEvent(new Event('offline'))")
        fp.wait_for_timeout(150)
        ok("오프라인 → 상단 안내 배너 표시", fp.locator("#offline-banner").is_visible() and "오프라인 상태입니다" in fp.inner_text("#offline-banner"))
        fp.screenshot(path=os.path.join(DOCS, "desktop-10-offline-banner.png"))
        fctx.set_offline(False)
        fp.evaluate("window.dispatchEvent(new Event('online'))")
        fp.wait_for_timeout(150)
        ok("온라인 복귀 → 오프라인 안내 숨김", fp.locator("#offline-banner").is_hidden())
        fctx.close()

        # ── 모바일 390×844 ──────────────────────────────────────────────────
        print("[D-2] 모바일 390×844 · 320px")
        mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                   is_mobile=True, has_touch=True, locale="ko-KR")
        mp = mctx.new_page()
        attach_error_collectors(mp, "mobile")
        mp.goto(base + "/", wait_until="networkidle")
        mp.wait_for_selector("#list .entry")
        mp.screenshot(path=os.path.join(SHOTS, "mobile-01-home.png"))
        pos = mp.evaluate("""() => {
            const g = (s) => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return {top: r.top, bottom: r.bottom}; };
            return {billRegion: g('#bill-region'), billAcademy: g('#bill-academy'), total: g('.bill-line-total'), consult: g('#bill-consult'), vh: window.innerHeight,
                    panelHidden: document.querySelector('#drawer-layer').hidden};
        }""")
        ok("v5 모바일 첫 뷰포트(844px) = 1년 청구서 시뮬레이터(지역·학원 선택·1년 총액 3,120,000원·상담 질문지 CTA)",
           pos["billRegion"]["bottom"] <= 844 and pos["billAcademy"]["bottom"] <= 844 and pos["total"]["bottom"] <= 844 and pos["consult"]["bottom"] <= 844,
           str({k: (round(v["bottom"]) if isinstance(v, dict) else v) for k, v in pos.items()}))
        ok("모바일: 영수증 패널은 닫힌 드로어로 시작", pos["panelHidden"] is True)
        ok("모바일 가로 넘침 0", mp.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0)
        sizes = mp.evaluate("""() => {
            const q = (s) => document.querySelector(s).getBoundingClientRect().height;
            return { region: q('#region-select'), tab: q('.tab'), check: q('.entry-check'), open: q('.entry-open'), q: q('#q') };
        }""")
        ok("터치 목표 ≥44px", all(v >= 44 for v in sizes.values()), str(sizes))
        mr = mp.evaluate("() => Array.from(document.querySelectorAll('#revisit-bar .revisit-btn')).map(b => { const r = b.getBoundingClientRect(); return {l: r.left, r: r.right, h: r.height}; })")
        ok("모바일 재방문 도구 바 3개 · 터치 높이 ≥44 · 화면 안", len(mr) == 3 and all(x["h"] >= 44 and x["r"] <= 390 and x["l"] >= 0 for x in mr), str([(round(x['l']), round(x['r']), round(x['h'])) for x in mr]))
        ok("모바일 AI 금액 공개율 점수판 6개 지역", mp.locator("#amount-board .board-item").count() == 6 and "1.7%" in mp.inner_text("#amount-board"))
        mp.locator("#quote-check").scroll_into_view_if_needed()
        mp.wait_for_timeout(150)
        mp.fill("#quote-home-widget [data-quote-amount]", "450000")
        mp.fill("#quote-home-widget [data-quote-minutes]", "180")
        mp.locator("#quote-home-widget [data-quote-submit]").click()
        mp.wait_for_timeout(160)
        ok("모바일 견적 검증기 450,000원 → '공시 초과 · 특강/교재 확인' 도장 + 질문 3줄",
           mp.locator("#quote-home-widget .q-stamp.over").count() == 1
           and "공시 초과 · 특강/교재 확인" in mp.inner_text("#quote-home-widget .quote-result")
           and mp.locator("#quote-home-widget .quote-questions li").count() == 3)
        mp.locator("#quote-home-widget .quote-verdict").scroll_into_view_if_needed()
        mp.wait_for_timeout(150)
        mp.screenshot(path=os.path.join(SHOTS, "mobile-02-quote.png"))
        ok("모바일 견적 검증기 가로 넘침 0", mp.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0)
        mp.locator("#list .entry-name").first.click()
        mp.wait_for_selector("#drawer-layer:not([hidden])")
        ok("모바일 영수증 전체 폭", abs(mp.evaluate("document.querySelector('#drawer').getBoundingClientRect().width") - 390) < 1)
        fs = mp.evaluate("() => parseFloat(getComputedStyle(document.querySelector('#drawer-body table.courses')).fontSize)")
        ok("모바일 공시 반 표 12px 이상", fs >= 12, f"{fs}px")
        mp.wait_for_timeout(120)
        mp.screenshot(path=os.path.join(SHOTS, "mobile-03-receipt.png"))
        ok("모바일 영수증 안 견적 검증기 · 가로 넘침 0", mp.locator("#drawer-body .quote-widget").count() == 1
           and mp.evaluate("document.querySelector('#drawer').scrollWidth - document.querySelector('#drawer').clientWidth") == 0)
        mp.locator("#drawer-body [data-action=save]").click()
        mp.wait_for_timeout(120)
        mp.keyboard.press("Escape")
        mp.locator("#saved-open").click()
        mp.wait_for_selector("#saved-layer:not([hidden])")
        mp.wait_for_timeout(150)
        ok("모바일 저장한 학원 패널: 1곳 · 비교에 담기·정적 영수증", "저장한 학원 1곳" in mp.inner_text("#saved-body")
           and mp.locator("#saved-body [data-saved-compare]").count() == 1 and mp.locator('#saved-body a[href^="hakwon/"]').count() == 1)
        mp.screenshot(path=os.path.join(SHOTS, "mobile-04-saved.png"))
        mp.keyboard.press("Escape")
        mp.wait_for_selector("#saved-layer", state="hidden")
        ok("모바일 저장 패널 닫기 · 저장한 학원 1 유지", mp.locator("#saved-count").inner_text() == "1")

        for w in (320, 375, 430):
            mp.set_viewport_size({"width": w, "height": 800})
            mp.wait_for_timeout(140)
            over = mp.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            ok(f"{w}px 가로 넘침 0", over == 0, f"overflow={over}")
        mp.set_viewport_size({"width": 390, "height": 844})
        mp.locator("#list .entry-name").first.click()
        mp.wait_for_timeout(160)
        over_d = mp.evaluate("document.querySelector('#drawer').scrollWidth - document.querySelector('#drawer').clientWidth")
        ok("390px 영수증 가로 넘침 0", over_d == 0, f"overflow={over_d}")
        mctx.close()

        # ── v4: 1년 청구서 · 블라인드 퀴즈 · 상담 질문지 · 반응형 ──────────
        print("[G] v4 1년 청구서 · 블라인드 퀴즈 · 상담 질문지 · 데이터 숫자 · 반응형")
        v4ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="ko-KR",
                                    permissions=["clipboard-read", "clipboard-write"])
        vp = v4ctx.new_page()
        attach_error_collectors(vp, "v4desk")
        vp.goto(base + "/", wait_until="networkidle")
        vp.wait_for_selector("#list .entry")
        ok("v4 데스크톱: 1년 청구서 기본 영수증 표시", vp.locator("#bill-sim .bill-doc").is_visible()
           and "3,120,000원" in vp.inner_text("#bill-receipt") and "해법수학해법영어학원" in vp.inner_text("#bill-receipt"))
        vp.evaluate("document.documentElement.style.scrollBehavior='auto'; document.querySelector('#bill-sim').scrollIntoView({block:'start'}); window.scrollBy(0, -8);")
        vp.wait_for_timeout(200)
        vp.screenshot(path=os.path.join(SHOTS, "desktop-06-bill.png"))
        # 다른 학원 선택 → 영수증 즉시 갱신
        sj_id = vp.evaluate("() => { const s = document.querySelector('#bill-academy'); const o = Array.from(s.options).find(o => o.textContent.includes('시대인재학원') && o.textContent.includes('확인 필요')); return o ? o.value : ''; }")
        vp.select_option("#bill-academy", sj_id)
        vp.wait_for_timeout(200)
        bt = vp.inner_text("#bill-receipt")
        ok("v4 청구서: 학원 변경(시대인재학원) → 월 111,000원 · 1년 1,332,000원 · AI 금액 언급 없음",
           "시대인재학원" in bt and "111,000원" in bt and "1,332,000원" in bt and "24,546원/시간" in bt and "금액 언급 없음" in bt, bt[:120].replace("\n", " "))
        # 지역 변경 → 지역 기본 대표 학원·공시로 갱신
        vp.select_option("#bill-region", "gg-bundang")
        vp.wait_for_function("() => document.querySelector('#bill-receipt').innerText.includes('경기도교육청')", timeout=5000)
        bt2 = vp.inner_text("#bill-receipt")
        ok("v4 청구서: 지역 변경(분당) → 지금수학학원 월 495,060원 · 1년 5,940,720원 · AI 32만 원부터",
           "지금수학학원" in bt2 and "495,060원" in bt2 and "5,940,720원" in bt2 and "월 32만 원부터" in bt2 and "경기도교육청" in bt2, bt2[:120].replace("\n", " "))
        # 공유: 링크·카드 클립보드 복사
        vp.locator("#bill-share").click()
        vp.wait_for_timeout(200)
        clip = vp.evaluate("navigator.clipboard.readText()")
        ok("v4 청구서 공유: 카드 문구 + ?region=gg-bundang&bill=... 링크 복사",
           "[학원비 먼저] 1년 학원비 청구서" in clip and "?region=gg-bundang&bill=" in clip and "5,940,720원" in clip, clip[:100].replace("\n", " "))
        ok("v4 청구서 공유 버튼 피드백", "복사됨" in vp.inner_text("#bill-share"))
        vp.locator("#bill-copy").click()
        vp.wait_for_timeout(150)
        ok("v4 청구서 문구 복사", "지금수학학원" in vp.evaluate("navigator.clipboard.readText()"))
        # 부산: 교습기간 항목 없음 → 월·1년 계산 불가 안내
        vp.select_option("#bill-region", "busan")
        vp.wait_for_function("() => document.querySelector('#bill-receipt').innerText.includes('부산광역시교육청')", timeout=5000)
        bt3 = vp.inner_text("#bill-receipt")
        ok("v4 청구서: 부산(교습기간 항목 없음) → 월·1년 계산 불가 + 시간당 단가 안내",
           "환산 불가" in bt3 and "계산 불가" in bt3 and "원/시간" in bt3 and "부산광역시교육청" in bt3)

        # 블라인드 퀴즈
        vp.locator("#blind-quiz").scroll_into_view_if_needed()
        vp.wait_for_timeout(150)
        ok("v4 퀴즈: 처음에는 점수 공유 버튼 숨김", vp.locator("#quiz-share").is_hidden())
        vp.locator('#quiz-list .quiz-q[data-quiz-q="0"] .quiz-opt[data-quiz-opt="a"]').click()
        vp.wait_for_timeout(120)
        ok("v4 퀴즈: 오답 클릭 → 오답 표시 + 정답 공개 + 해설",
           vp.locator('#quiz-list .quiz-q[data-quiz-q="0"] .quiz-opt.is-wrong').count() == 1
           and vp.locator('#quiz-list .quiz-q[data-quiz-q="0"] .quiz-opt.is-correct').count() == 1
           and vp.locator('#quiz-list .quiz-q[data-quiz-q="0"] .quiz-reveal').is_visible()
           and "정답 8곳" in vp.inner_text('#quiz-list .quiz-q[data-quiz-q="0"]'))
        ok("v4 퀴즈: 오답 뒤 점수 표시(1문제 · 0개 맞힘) · 공유 버튼 표시",
           "0개 맞힘" in vp.inner_text("#quiz-status") and vp.locator("#quiz-share").is_visible())
        for i in range(1, 5):
            ans = vp.get_attribute(f'#quiz-list .quiz-q[data-quiz-q="{i}"]', "data-answer")
            vp.locator(f'#quiz-list .quiz-q[data-quiz-q="{i}"] .quiz-opt[data-quiz-opt="{ans}"]').click()
        vp.wait_for_timeout(120)
        ok("v4 퀴즈: 5문제 모두 풀면 점수 확정(4개 맞힘)", "5문제 중 4개 맞혔습니다" in vp.inner_text("#quiz-status"), vp.inner_text("#quiz-status"))
        vp.screenshot(path=os.path.join(SHOTS, "desktop-07-quiz.png"))
        vp.locator("#quiz-share").click()
        vp.wait_for_timeout(150)
        qclip = vp.evaluate("navigator.clipboard.readText()")
        ok("v4 퀴즈 점수 공유: 문구 + #blind-quiz 링크", "블라인드 퀴즈" in qclip and "4개 맞혔습니다" in qclip and "#blind-quiz" in qclip)

        # 상담 질문지: 체크 저장 · 복사 · 인쇄 시트
        vp.locator("#consult-kit").scroll_into_view_if_needed()
        vp.wait_for_timeout(150)
        vp.locator('#consult-list [data-hc="0"]').check()
        vp.wait_for_timeout(120)
        ok("v4 질문지: 첫 항목 체크 → localStorage 저장", "true" in (vp.evaluate("localStorage.getItem('hagwon-first-checklist-v1')") or ""))
        vp.locator("#consult-copy").click()
        vp.wait_for_timeout(150)
        cclip = vp.evaluate("navigator.clipboard.readText()")
        ok("v4 질문지 복사: 8문항 + 출처", all(x in cclip for x in ("1. 교습비 외에", "8. 형제·다자녀", "출처: GenRank.com")))
        vp.screenshot(path=os.path.join(SHOTS, "desktop-08-consult.png"))
        vp.locator("#consult-print").click()
        vp.wait_for_selector("#checklist-layer:not([hidden])")
        vp.wait_for_timeout(150)
        ok("v4 질문지 인쇄 시트 열림: 8문항 · 메모 3줄 · 인쇄 버튼",
           vp.locator(".cl-list li").count() == 8 and vp.locator(".cl-memo-line").count() == 3 and vp.locator("#cl-print").is_visible())
        vp.emulate_media(media="print")
        pr = vp.evaluate("() => ({col: getComputedStyle(document.querySelector('.column')).display, layer: getComputedStyle(document.querySelector('#checklist-layer')).display, pos: getComputedStyle(document.querySelector('#checklist-sheet')).position})")
        ok("v4 질문지 인쇄: 본문 숨김 · 질문지 시트만 A4로", pr["col"] == "none" and pr["layer"] == "block" and pr["pos"] == "static", str(pr))
        vp.pdf(path=os.path.join(SHOTS, "checklist-print-preview.pdf"), format="A4", print_background=True)
        vp.emulate_media(media="screen")
        vp.keyboard.press("Escape")
        vp.wait_for_selector("#checklist-layer", state="hidden")
        ok("v4 질문지 시트 닫기(Escape) 후 본문 복귀", vp.evaluate("() => !document.body.classList.contains('checklist-open')") is True
           and vp.locator("#consult-kit").is_visible())

        # 검색 결과 바로가기
        vp.evaluate("window.scrollTo(0, 0)")
        vp.fill("#q", "해법")
        vp.wait_for_timeout(400)
        ok("v4 검색 결과 바로가기 칩: 검색어 입력 시 표시", vp.locator("#search-jump-row").is_visible())
        ok("v4 검색 결과 바로가기 칩: 결과 개수 표시", "‘해법’ 검색 결과" in vp.inner_text("#search-jump") and "곳 보기" in vp.inner_text("#search-jump"), vp.inner_text("#search-jump"))
        vp.locator("#search-jump").click()
        vp.wait_for_timeout(250)
        ok("v4 검색 바로가기 클릭 → 목록이 화면 안으로", vp.evaluate("() => { const r = document.querySelector('#list').getBoundingClientRect(); return r.top < window.innerHeight && r.bottom > 0; }"))

        # 데이터 숫자 · 딥링크
        vp.goto(base + "/?region=jeju&bill=" + find_ent(all_region_docs(), "jeju", "찬수학학원")["id"], wait_until="networkidle")
        vp.wait_for_timeout(600)
        ok("v4 청구서 딥링크(?region=jeju&bill=...) → 찬수학학원 영수증 · 지역 연동",
           "찬수학학원" in vp.inner_text("#bill-receipt") and "3,360,000원" in vp.inner_text("#bill-receipt")
           and vp.input_value("#bill-region") == "jeju")
        ok("v4 데이터 숫자 섹션 표시(6.7배·359곳)", "6.7배" in vp.inner_text("#data-numbers") and "359곳" in vp.inner_text("#data-numbers"))
        v4ctx.close()

        # v4 모바일 390×844: 청구서·퀴즈·질문지 터치 타깃·가로 넘침 0·스크린샷
        v4m = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                  is_mobile=True, has_touch=True, locale="ko-KR")
        vm = v4m.new_page()
        attach_error_collectors(vm, "v4mobile")
        vm.goto(base + "/", wait_until="networkidle")
        vm.wait_for_selector("#list .entry")
        ok("v4 모바일: 1년 청구서 1년 총액 3,120,000원 표시 · 가로 넘침 0",
           "3,120,000원" in vm.inner_text("#bill-receipt")
           and vm.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0)
        vsize = vm.evaluate("""() => {
            const h = (s) => document.querySelector(s).getBoundingClientRect().height;
            const opts = Array.from(document.querySelectorAll('#quiz-list .quiz-q:first-child .quiz-opt')).map(b => b.getBoundingClientRect().height);
            const cons = Array.from(document.querySelectorAll('#consult-list .consult-item')).map(b => b.getBoundingClientRect().height);
            return { sel: h('#bill-region'), sel2: h('#bill-academy'), share: h('#bill-share'), copy: h('#bill-copy'), quizOpt: opts, consult: cons };
        }""")
        ok("v4 모바일 터치 타깃 ≥44px (청구서 선택·공유·퀴즈 보기·질문지 8줄)",
           vsize["sel"] >= 44 and vsize["sel2"] >= 44 and vsize["share"] >= 44 and vsize["copy"] >= 44
           and all(x >= 44 for x in vsize["quizOpt"]) and all(x >= 44 for x in vsize["consult"]), str(vsize)[:160])
        vm.evaluate("document.documentElement.style.scrollBehavior='auto'; document.querySelector('#bill-sim').scrollIntoView({block:'start'}); window.scrollBy(0, -8);")
        vm.wait_for_timeout(200)
        vm.screenshot(path=os.path.join(SHOTS, "mobile-05-bill.png"))
        vm.evaluate("document.querySelector('#blind-quiz').scrollIntoView({block:'start'}); window.scrollBy(0, -8);")
        vm.wait_for_timeout(150)
        vm.locator('#quiz-list .quiz-q[data-quiz-q="0"] .quiz-opt[data-quiz-opt="b"]').click()
        vm.wait_for_timeout(150)
        ok("v4 모바일 퀴즈 정답 클릭 → 초록 정답 표시 + 해설",
           vm.locator('#quiz-list .quiz-q[data-quiz-q="0"] .quiz-opt.is-correct').count() == 1
           and vm.locator('#quiz-list .quiz-q[data-quiz-q="0"] .quiz-reveal').is_visible())
        ok("v4 모바일 퀴즈 점수 공유 버튼 ≥44px 표시", vm.locator("#quiz-share").is_visible()
           and vm.evaluate("document.querySelector('#quiz-share').getBoundingClientRect().height") >= 44)
        vm.screenshot(path=os.path.join(SHOTS, "mobile-06-quiz.png"))
        vm.evaluate("document.querySelector('#consult-kit').scrollIntoView({block:'start'}); window.scrollBy(0, -8);")
        vm.wait_for_timeout(150)
        vm.screenshot(path=os.path.join(SHOTS, "mobile-07-consult.png"))
        ok("v4 모바일: 청구서·퀴즈·질문지 섹션 가로 넘침 0",
           vm.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0)
        vm.locator("#consult-print").click()
        vm.wait_for_selector("#checklist-layer:not([hidden])")
        vm.wait_for_timeout(150)
        ok("v4 모바일 인쇄 시트: 전체 폭 · 8문항",
           abs(vm.evaluate("document.querySelector('#checklist-sheet').getBoundingClientRect().width") - 390) < 1
           and vm.locator(".cl-list li").count() == 8)
        vm.keyboard.press("Escape")
        v4m.close()

        # ── [H] v5: 첫 화면 청구서 시뮬레이터(1280×800) · CTA 3개 · GenRank <a href> · docs/screenshots ──
        print("[H] v5 첫 화면(1280×800·390×844) · CTA 3개 · 청구서→행동 흐름 · docs/screenshots")
        v5ctx = browser.new_context(viewport={"width": 1280, "height": 800}, locale="ko-KR",
                                    permissions=["clipboard-read", "clipboard-write"])
        dp = v5ctx.new_page()
        attach_error_collectors(dp, "v5desk")
        v5_reqs = []
        dp.on("request", lambda r: v5_reqs.append(r.url))
        dp.goto(base + "/", wait_until="networkidle")
        dp.wait_for_selector("#list .entry")
        rects = dp.evaluate("""() => {
            const g = (s) => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return {top: Math.round(r.top), bottom: Math.round(r.bottom)}; };
            return {region: g('#bill-region'), academy: g('#bill-academy'), total: g('.bill-line-total'), verdict: g('.bill-verdict'),
                    consult: g('#bill-consult'), share: g('#bill-share'), cheap: g('#bill-cheap'), vh: innerHeight};
        }""")
        ok("v5 데스크톱 1280×800 첫 화면: 지역·학원 선택 + 1년 총액 + 판정 + CTA 3개가 모두 접힘선(800px) 안",
           all(rects[k] is not None and rects[k]["bottom"] <= 800 for k in ("region", "academy", "total", "verdict", "consult", "share", "cheap")), str(rects))
        ok("v5 데스크톱 첫 화면 청구서: 1년 3,120,000원·시간당 12,381원·백분위(66곳 중 1위·상위 1.5%)·지역 차액(-25.7%)·AI 40만~60만 원 모두 접힘선 안",
           all(x in dp.inner_text("#bill-receipt") for x in ("3,120,000원", "12,381원/시간", "66곳 중 1위로 낮음", "상위 1.5%", "-25.7%", "40만~60만 원"))
           and dp.evaluate("""() => Array.from(document.querySelectorAll('#bill-receipt .bill-line')).filter(l => {
                const t = l.innerText; return l.getBoundingClientRect().bottom <= 800 && (t.includes('66곳 중 1위로 낮음') || t.includes('-25.7%') || t.includes('40만~60만 원')); }).length""") >= 3)
        ok("v5 CTA 3개 문구가 버튼 라벨 그대로",
           dp.inner_text("#bill-consult").strip() == "이 학원 상담 질문지 생성"
           and dp.inner_text("#bill-share").strip() == "공유 링크 복사"
           and dp.inner_text("#bill-cheap").strip() == "같은 동네 저렴한 공시 학원 보기")
        dp.screenshot(path=os.path.join(DOCS, "desktop-01-first-screen-1280x800.png"))
        ok("청구서 데이터 옆 GenRank.com 클릭 링크(영수증 안 학원 원문 <a href> + 근거 블록 질문 원문)",
           dp.locator('#bill-receipt a[href*="genrank.com/ko-kr/e/"]').count() == 1
           and dp.locator('#bill-foot a[href*="genrank.com/ko-kr/e/"]').count() == 1
           and dp.locator('#bill-foot a[href*="genrank.com/ko-kr/q/"]').count() == 1)
        # ① 이 학원 상담 질문지 생성
        dp.locator("#bill-consult").click()
        dp.wait_for_selector("#checklist-layer:not([hidden])")
        ok("v5 CTA ① 상담 질문지 생성 → 이 학원 맥락 질문지 시트(8문항·월 260,000원·1년 3,120,000원·A4 인쇄)",
           dp.locator(".cl-ctx-name").inner_text() == "해법수학해법영어학원"
           and "260,000원" in dp.inner_text(".cl-ctx-line") and "3,120,000원" in dp.inner_text(".cl-ctx-line")
           and dp.locator(".cl-list li").count() == 8 and dp.locator("#cl-print").is_visible())
        dp.wait_for_timeout(150)
        dp.screenshot(path=os.path.join(DOCS, "desktop-03-consult-sheet.png"))
        dp.keyboard.press("Escape")
        dp.wait_for_selector("#checklist-layer", state="hidden")
        # ② 공유 링크 복사
        dp.locator("#bill-share").click()
        dp.wait_for_timeout(200)
        clip = dp.evaluate("navigator.clipboard.readText()")
        ok("v5 CTA ② 공유 링크 복사 → ?region=seoul-gangnam&bill=… 링크 + 청구서 카드 문구",
           "?region=seoul-gangnam&bill=" in clip and "3,120,000원" in clip and "[학원비 먼저] 1년 학원비 청구서" in clip)
        # ③ 같은 동네 저렴한 공시 학원 보기
        dp.locator("#bill-cheap").click()
        dp.wait_for_timeout(400)
        facts = dp.evaluate("() => Array.from(document.querySelectorAll('#list .entry')).map(e => e.querySelector('.entry-facts').innerText)")
        seq = [int("".join(ch for ch in f.split('·')[0] if ch.isdigit()) or 0) for f in facts]
        ok("v5 CTA ③ 같은 동네 저렴한 공시 학원 보기 → 시간당 낮은 순 정렬 + 목록으로 이동 + 안내 문구",
           dp.input_value("#sort-select") == "hourly-asc" and seq == sorted(seq) and seq[0] == 12381
           and dp.evaluate("() => { const r = document.querySelector('#list').getBoundingClientRect(); return r.top < innerHeight && r.bottom > 0; }")
           and "시간당 단가 낮은 순" in dp.inner_text("#load-note"), str(seq[:4]))
        dp.screenshot(path=os.path.join(DOCS, "desktop-04-cheap-list.png"))
        # 학원 변경 즉시 재계산 + GenRank 링크 갱신
        sj = dp.evaluate("() => { const s = document.querySelector('#bill-academy'); const o = Array.from(s.options).find(o => o.textContent.includes('시대인재학원') && o.textContent.includes('확인 필요')); return o ? o.value : ''; }")
        dp.select_option("#bill-academy", sj)
        dp.wait_for_timeout(200)
        ok("v5 청구서: 학원 변경 즉시 재계산(시대인재학원 1년 1,332,000원) + GenRank 링크도 그 학원으로 갱신",
           "1,332,000원" in dp.inner_text("#bill-receipt")
           and dp.locator('#bill-receipt a[href*="genrank.com/ko-kr/e/"]').count() == 1
           and "시대인재" in dp.locator('#bill-receipt a[href*="genrank.com/ko-kr/e/"]').first.get_attribute("href"))
        dp.evaluate("document.documentElement.style.scrollBehavior='auto'; window.scrollTo(0, 0)")
        dp.wait_for_timeout(120)
        dp.screenshot(path=os.path.join(DOCS, "desktop-02-bill-changed.png"))
        # 빈 결과 0건 화면(검색 zzzz없는학원) + 조건 초기화
        dp.fill("#q", "zzzz없는학원")
        dp.wait_for_timeout(320)
        dp.evaluate("document.querySelector('#list').scrollIntoView({block: 'center'})")
        dp.wait_for_timeout(200)
        ok("v5 빈 결과 0건 화면: '조건에 맞는 학원이 없습니다' + 조건 초기화 버튼",
           dp.locator("#list .entry-empty").count() == 1 and dp.locator("#list [data-reset-conditions]").is_visible()
           and "조건에 맞는 학원이 없습니다" in dp.inner_text("#list"))
        dp.screenshot(path=os.path.join(DOCS, "desktop-07-empty-result.png"))
        dp.locator("#list [data-reset-conditions]").click()
        dp.wait_for_timeout(200)
        ok("v5 빈 결과 → 조건 초기화로 복귀", dp.input_value("#q") == "" and dp.locator("#list .entry").count() >= 20)
        # 퀴즈 · 질문지 섹션 스크린샷(docs)
        dp.evaluate("document.documentElement.style.scrollBehavior='auto'; document.querySelector('#blind-quiz').scrollIntoView({block: 'start'}); window.scrollBy(0, -8);")
        dp.wait_for_timeout(150)
        qans = dp.get_attribute('#quiz-list .quiz-q[data-quiz-q="0"]', "data-answer")
        dp.locator(f'#quiz-list .quiz-q[data-quiz-q="0"] .quiz-opt[data-quiz-opt="{qans}"]').click()
        dp.wait_for_timeout(150)
        dp.screenshot(path=os.path.join(DOCS, "desktop-05-quiz.png"))
        dp.evaluate("document.querySelector('#consult-kit').scrollIntoView({block: 'start'}); window.scrollBy(0, -8);")
        dp.wait_for_timeout(150)
        dp.screenshot(path=os.path.join(DOCS, "desktop-06-consult-kit.png"))
        ok("v5 브라우저에서 GenRank API 호출 0건 (링크만 있고 API 요청 없음)", not any("genrank.com/api" in u or "/api/v" in u for u in v5_reqs),
           str([u for u in v5_reqs if "genrank" in u][:2]))
        v5ctx.close()

        # v5 모바일 390×844 첫 화면 + 상담 질문지 시트 + 퀴즈/질문지 스크린샷
        v5m = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale="ko-KR")
        mp5 = v5m.new_page()
        attach_error_collectors(mp5, "v5mobile")
        mp5.goto(base + "/", wait_until="networkidle")
        mp5.wait_for_selector("#list .entry")
        mr = mp5.evaluate("""() => {
            const g = (s) => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return {top: Math.round(r.top), bottom: Math.round(r.bottom)}; };
            return {region: g('#bill-region'), academy: g('#bill-academy'), total: g('.bill-line-total'), verdict: g('.bill-verdict'), consult: g('#bill-consult'), share: g('#bill-share'), vh: innerHeight};
        }""")
        ok("v5 모바일 390×844 첫 화면: 지역·학원 선택 + 월·분기·1년 총액 + 판정 + 상담 질문지 CTA가 접힘선(844px) 안",
           mr["region"]["bottom"] <= 844 and mr["academy"]["bottom"] <= 844 and mr["total"]["bottom"] <= 844
           and mr["verdict"]["bottom"] <= 844 and mr["consult"]["bottom"] <= 844, str(mr))
        ok("v5 모바일 첫 화면 가로 넘침 0 · 터치 타깃 ≥44px(선택·CTA)",
           mp5.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0
           and mp5.evaluate("document.querySelector('#bill-consult').getBoundingClientRect().height") >= 44
           and mp5.evaluate("document.querySelector('#bill-region').getBoundingClientRect().height") >= 44)
        mp5.screenshot(path=os.path.join(DOCS, "mobile-01-first-screen-390x844.png"))
        mp5.locator("#bill-consult").click()
        mp5.wait_for_selector("#checklist-layer:not([hidden])")
        ok("v5 모바일 상담 질문지 시트: 전체 폭 · 학원 맥락 · 8문항 · 인쇄 버튼",
           abs(mp5.evaluate("document.querySelector('#checklist-sheet').getBoundingClientRect().width") - 390) < 1
           and mp5.locator(".cl-ctx-name").inner_text() == "해법수학해법영어학원"
           and mp5.locator(".cl-list li").count() == 8 and mp5.locator("#cl-print").is_visible())
        mp5.wait_for_timeout(150)
        mp5.screenshot(path=os.path.join(DOCS, "mobile-02-consult-sheet.png"))
        mp5.keyboard.press("Escape")
        mp5.wait_for_selector("#checklist-layer", state="hidden")
        mp5.evaluate("document.querySelector('#blind-quiz').scrollIntoView({block: 'start'}); window.scrollBy(0, -8);")
        mp5.wait_for_timeout(150)
        mp5.locator('#quiz-list .quiz-q[data-quiz-q="0"] .quiz-opt[data-quiz-opt="b"]').click()
        mp5.wait_for_timeout(150)
        mp5.screenshot(path=os.path.join(DOCS, "mobile-03-quiz.png"))
        mp5.evaluate("document.querySelector('#consult-kit').scrollIntoView({block: 'start'}); window.scrollBy(0, -8);")
        mp5.wait_for_timeout(150)
        mp5.screenshot(path=os.path.join(DOCS, "mobile-04-consult-kit.png"))
        v5m.close()

        browser.close()

    srv.shutdown()

    print("\n[E] 콘솔 에러 · 실패 요청")
    if errors:
        for e in errors:
            print("  ", e)
        raise SystemExit(f"FAIL: {len(errors)} console/request errors")
    ok("콘솔 에러 0 · 페이지 예외 0 · 실패 요청 0")

    print("[F] v3·v4 스크린샷 파일")
    for shot in ("desktop-01-home.png", "desktop-02-receipt.png", "desktop-03-compare.png", "desktop-04-quote.png", "desktop-05-atlas.png",
                 "desktop-06-bill.png", "desktop-07-quiz.png", "desktop-08-consult.png",
                 "mobile-01-home.png", "mobile-02-quote.png", "mobile-03-receipt.png", "mobile-04-saved.png",
                 "mobile-05-bill.png", "mobile-06-quiz.png", "mobile-07-consult.png", "checklist-print-preview.pdf"):
        p = os.path.join(SHOTS, shot)
        ok(f"스크린샷 파일 존재: {shot}", os.path.exists(p) and os.path.getsize(p) > 20000, f"{os.path.getsize(p) // 1024 if os.path.exists(p) else 0} KB")

    print("[F-v5] docs/screenshots 실제 캡처 파일")
    for shot in ("desktop-01-first-screen-1280x800.png", "desktop-02-bill-changed.png", "desktop-03-consult-sheet.png",
                 "desktop-04-cheap-list.png", "desktop-05-quiz.png", "desktop-06-consult-kit.png", "desktop-07-empty-result.png",
                 "desktop-08-loading-skeleton.png", "desktop-09-error-retry.png", "desktop-10-offline-banner.png", "desktop-11-hakwon-static-page.png",
                 "mobile-01-first-screen-390x844.png", "mobile-02-consult-sheet.png", "mobile-03-quiz.png", "mobile-04-consult-kit.png"):
        p = os.path.join(DOCS, shot)
        ok(f"docs/screenshots/{shot}", os.path.exists(p) and os.path.getsize(p) > 15000, f"{os.path.getsize(p) // 1024 if os.path.exists(p) else 0} KB")

    print(f"\nALL PASS — {len(checks)} checks")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as ex:
        print(str(ex))
        sys.exit(1)
