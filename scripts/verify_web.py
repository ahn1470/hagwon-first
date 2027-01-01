#!/usr/bin/env python3
"""「학원비 먼저」 v2 정적 웹앱 검증 — 정적 SSG 산출물 + 로컬 서버 + Playwright(Chromium).

확인
  [A] 정적 SSG: ~490쪽(홈·카테고리·지역6·질문6·학원475) · 페이지별 title/description/og 절대 URL/canonical/JSON-LD
      · sitemap·robots · 404 안내 페이지 · 지역 og 6장 · 대표 학원 페이지 첫 HTML 내용
  [B] 데이터 v2: 지점 토큰·업종 차단·브랜드 대표·금액 문단 단위·답변 분리·0개월 환일 환산·중복 계수
  [C] 데스크톱 1440×900: 2단(우측 영수증 패널 상시) · 대비 영수증 · 목록 행 GenRank 링크 · 필터·정렬·검색
      · 영수증(이름 일치도·공시 반 정렬·금액 문단 단위) · .ics · 링크 복사 · 내가 본 학원 · 비교·인쇄
  [D] 상태 화면 · 딥링크(q/filter/sort/hakwon) · 모바일 390×844 첫 뷰포트(지역·검색 보임) · 320px · 터치 44px
  [E] 콘솔 에러 0 · 실패 요청 0
  스크린샷 4장: desktop-01-home · desktop-02-receipt · desktop-03-compare · mobile-01-home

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
    data_checks()

    index = load_json(os.path.join(WEB, "data", "index.json"))
    jeju_doc = load_json(os.path.join(WEB, "data", "region-jeju.json"))
    jeju_ent = next(e for e in jeju_doc["entities"] if e["academy"])
    t = index["totals"]

    srv, port = start_server()
    base = f"http://127.0.0.1:{port}"
    print(f"[server] {base} → {DIST}")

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
        page2.goto(f"{base}/r/jeju/", wait_until="networkidle")
        ok("정적 지역 페이지 열림", "제주" in page2.inner_text("h1") and page2.locator('a[href*="/hakwon/jeju/"]').count() >= 20)
        page2.goto(f"{base}/404.html", wait_until="networkidle")
        ok("404 페이지 열림", "페이지를 찾을 수 없습니다" in page2.inner_text("body"))
        page2.close()
        ctx.close()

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
            const r = document.querySelector('#region-select').getBoundingClientRect();
            const q = document.querySelector('#q').getBoundingClientRect();
            return {regionBottom: r.bottom, qBottom: q.bottom, qTop: q.top, vh: window.innerHeight,
                    panelHidden: document.querySelector('#drawer-layer').hidden};
        }""")
        ok("모바일 첫 뷰포트(844px) 안에 지역 선택 + 검색 입력", pos["regionBottom"] <= 844 and pos["qBottom"] <= 844 and pos["qTop"] < 844, str(pos))
        ok("모바일: 영수증 패널은 닫힌 드로어로 시작", pos["panelHidden"] is True)
        ok("모바일 가로 넘침 0", mp.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0)
        sizes = mp.evaluate("""() => {
            const q = (s) => document.querySelector(s).getBoundingClientRect().height;
            return { region: q('#region-select'), tab: q('.tab'), check: q('.entry-check'), open: q('.entry-open'), q: q('#q') };
        }""")
        ok("터치 목표 ≥44px", all(v >= 44 for v in sizes.values()), str(sizes))
        mp.locator("#list .entry-name").first.click()
        mp.wait_for_selector("#drawer-layer:not([hidden])")
        ok("모바일 영수증 전체 폭", abs(mp.evaluate("document.querySelector('#drawer').getBoundingClientRect().width") - 390) < 1)
        fs = mp.evaluate("() => parseFloat(getComputedStyle(document.querySelector('#drawer-body table.courses')).fontSize)")
        ok("모바일 공시 반 표 12px 이상", fs >= 12, f"{fs}px")
        mp.keyboard.press("Escape")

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

        browser.close()

    srv.shutdown()

    print("\n[E] 콘솔 에러 · 실패 요청")
    if errors:
        for e in errors:
            print("  ", e)
        raise SystemExit(f"FAIL: {len(errors)} console/request errors")
    ok("콘솔 에러 0 · 페이지 예외 0 · 실패 요청 0")

    print(f"\nALL PASS — {len(checks)} checks")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as ex:
        print(str(ex))
        sys.exit(1)
