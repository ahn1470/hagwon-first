#!/usr/bin/env python3
"""「학원비 먼저」 v2 정적 SSG 빌드 → dist/

만드는 것 (~490쪽)
  /                                     SPA 홈 (첫 HTML에 히어로·방법론 포함)
  /c/services-education-math/           카테고리 요약
  /r/{slug}/                            지역 6쪽
  /q/{question_slug}/                   질문 6쪽
  /hakwon/{slug}/{entity_id}/           AI 추천 학원 475쪽 (첫 HTML에 학원명·주소·시간당 단가·공시 반 표·AI 언급·원문 발췌·출처/기준일)
  /404.html                             404 안내 (SPA 복사본 아님)
  /sitemap.xml  /robots.txt

페이지마다
  - 개별 <title> · <meta name="description"> · og:title/description · 절대 URL og:image · canonical · og:url
  - JSON-LD: 학원 = EducationalOrganization + Offer / 질문·지역·홈 = FAQPage / 카테고리 = CollectionPage
  - --base-url 로 도메인을 바꾼다. 없으면 placeholder(DEFAULT_BASE).

실행
  python3 scripts/build_web_data.py
  python3 scripts/make_og.py
  python3 scripts/build_web.py
  python3 scripts/build_web.py --base-url https://example.pages.dev
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
from html import escape as _esc

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")
DIST = os.path.join(ROOT, "dist")
CATEGORY = "services-education-math"
DEFAULT_BASE = "https://hagwon-first.pages.dev"
COPY_FILES = ["styles.css", "app.js", "favicon.svg", "og.png"]
COPY_DIRS = ["fonts", "data", "og"]
STATUS_CLASS = {"confirmed": "ok", "check": "warn", "unmatched": "bad"}
TIER_LABEL = {
    "exact": "이름 완전 일치", "core": "업종어만 다름(핵심 이름 일치)", "branch": "지점명 일치",
    "loose": "지역명 제거 후 일치", "prefix": "이름 앞부분 일치", "partial": "이름 일부 포함",
    "none": "공시에서 찾지 못함",
}


def esc(s):
    return _esc("" if s is None else str(s), quote=True)


def fmt(n):
    if n is None:
        return "—"
    return f"{int(round(n)):,}"


def won(n):
    return "—" if n is None else fmt(n) + "원"


def hr(n):
    return "—" if n is None else fmt(n) + "원/시간"


def jsonld_script(obj) -> str:
    s = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return s.replace("</", "<\\/")


def head_html(*, title, desc, canonical, og_image, root, jsonld, noindex=False) -> str:
    robots = '<meta name="robots" content="noindex">' if noindex else ""
    return (
        "<!doctype html>\n<html lang=\"ko\">\n<head>\n"
        "  <meta charset=\"utf-8\">\n"
        "  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        f"  <title>{esc(title)}</title>\n"
        f"  <meta name=\"description\" content=\"{esc(desc)}\">\n"
        "  <meta name=\"theme-color\" content=\"#FBF9F4\">\n"
        f"  <link rel=\"icon\" href=\"{root}favicon.svg\" type=\"image/svg+xml\">\n"
        f"  <link rel=\"canonical\" href=\"{esc(canonical)}\">\n"
        f"  <meta property=\"og:title\" content=\"{esc(title)}\">\n"
        f"  <meta property=\"og:description\" content=\"{esc(desc)}\">\n"
        "  <meta property=\"og:type\" content=\"website\">\n"
        f"  <meta property=\"og:url\" content=\"{esc(canonical)}\">\n"
        f"  <meta property=\"og:image\" content=\"{esc(og_image)}\">\n"
        "  <meta property=\"og:image:width\" content=\"1200\">\n"
        "  <meta property=\"og:image:height\" content=\"630\">\n"
        "  <meta property=\"og:site_name\" content=\"학원비 먼저\">\n"
        "  <meta name=\"twitter:card\" content=\"summary_large_image\">\n"
        f"  <meta name=\"twitter:title\" content=\"{esc(title)}\">\n"
        f"  <meta name=\"twitter:description\" content=\"{esc(desc)}\">\n"
        f"  <meta name=\"twitter:image\" content=\"{esc(og_image)}\">\n"
        f"  {robots}\n"
        f"  <script type=\"application/ld+json\">{jsonld_script(jsonld)}</script>\n"
        f"  <link rel=\"stylesheet\" href=\"{root}styles.css\">\n"
        "</head>\n"
    )


def page_wrap(*, title, desc, canonical, og_image, root, jsonld, body, body_class="sp") -> str:
    head = head_html(title=title, desc=desc, canonical=canonical, og_image=og_image, root=root, jsonld=jsonld)
    return (
        head + f"<body class=\"{body_class}\">\n"
        "<a class=\"skip-link\" href=\"#main\">본문으로</a>\n"
        "<div class=\"column\">\n"
        "  <header class=\"masthead\">\n"
        f"    <a class=\"wordmark\" href=\"{root}\" style=\"text-decoration:none\">학원비 먼저</a>\n"
        "    <span class=\"masthead-meta\">GenRank 개발·영상 공모전 2027</span>\n"
        "  </header>\n"
        f"  <main id=\"main\">\n{body}\n  </main>\n"
        "  <footer class=\"site-footer\">\n"
        "    <p>「학원비 먼저」 — AI가 추천한 학원, 상담 전에 수강료부터</p>\n"
        f"    <p class=\"caption\">출처: GenRank.com · 측정 주 2026-12-27 · <a href=\"{root}\">앱 첫 화면</a></p>\n"
        "    <p class=\"caption\">AI 언급 수는 추천 빈도이며, 학원 품질·순위가 아닙니다. 공시에 없음 ≠ 나쁨.</p>\n"
        "  </footer>\n"
        "</div>\n</body>\n</html>\n"
    )


def model_line(m) -> str:
    if m.get("in_answer"):
        st = "이번 주 답변" + (f" {m['rank']}순위" if m.get("rank") else "") + " 언급"
    elif m.get("mentions4w"):
        st = "이번 주 답변 없음(4주 집계에만)"
    else:
        st = "언급 없음"
    amt = " · 이 학원 문단에 금액 언급" if m.get("amount_in_answer") else ""
    return (f"<li><b>{esc(m['name'])}</b> — {esc(st)} · 4주 {m.get('mentions4w', 0)}/{m.get('trials4w', 0)}회{esc(amt)}</li>")


def build_hakwon_page(ent, doc, meta, base, root) -> str:
    ac = ent.get("academy")
    slug = doc["slug"]
    path = f"/hakwon/{slug}/{ent['id']}/"
    canonical = base + path
    og_image = f"{base}/og/og-{slug}.png"
    ac_name = ac["name"] if ac else ent["name"]
    if ac and ac_name != ent["name"]:
        title = f"{ac_name} 공시 교습비 영수증 (AI 추천 “{ent['name']}”) — {meta['name']} | 학원비 먼저"
    else:
        title = f"{ac_name} 공시 교습비 영수증 — {meta['name']} | 학원비 먼저"
    if ac:
        desc = (f"{ac_name}({meta['name']}) 시간당 중앙값 {hr(ac['hourly_median'])} · 월 교습비 중앙값 "
                f"{won(ac['monthly_median'])} · 공시 {ac['row_count']}개 반. AI 추천명 “{ent['name']}” · "
                f"출처: GenRank.com 2026-12-27 주 · {doc['disclosure']['authority']} {doc['disclosure']['as_of']} 기준.")
    else:
        desc = (f"AI가 추천한 “{ent['name']}”은 {meta['name']} 공시 교습비 파일에서 찾지 못했습니다(공시에 없음 ≠ 나쁨). "
                f"출처: GenRank.com 2026-12-27 주.")

    status_cls = STATUS_CLASS.get(ent["status"], "warn")
    parts = []
    parts.append(f"<p class=\"caption top-caption\">출처: GenRank.com · {esc(doc['week_start'])} 주 · 공시 {esc(doc['disclosure']['authority'])} {esc(doc['disclosure']['as_of'])} 기준</p>")
    parts.append(
        "<nav class=\"caption\" aria-label=\"위치\">"
        f"<a href=\"{root}\">홈</a> / <a href=\"{root}r/{esc(slug)}/\">{esc(meta['name'])}</a> / "
        f"<span>{esc(ac_name)}</span></nav>"
    )
    parts.append(f"<h1>{esc(ac_name)}</h1>")
    if ac and ac_name != ent["name"]:
        parts.append(f"<p class=\"lede\">AI 추천명 <b>{esc(ent['name'])}</b> → 공시 학원명 <b>{esc(ac_name)}</b></p>")
    else:
        parts.append(f"<p class=\"lede\">AI 추천명 “{esc(ent['name'])}”의 시도교육청 공시 교습비 영수증입니다.</p>")
    parts.append(
        f"<p><span class=\"tag {status_cls}\">{esc(ent['status_label'])}</span> "
        f"<span class=\"caption\">이름 일치도 {esc(ent['score'])} · {esc(ent.get('tier_label') or TIER_LABEL.get(ent['tier'], ''))}"
        + (f" · 같은 브랜드 {ent['brand']['siblings']}곳 중 대표" if ent.get("brand") else "")
        + "</span></p>"
    )
    if ac:
        parts.append(f"<p class=\"addr\">{esc(ac['addr'])}" + (f"<br><span class=\"tel\">전화 {esc(ac['tel'])}</span>" if ac.get("tel") else "") + f" · {esc(ac.get('kind_name') or ac.get('kind'))}</p>")
        basis = f" — {esc(ac['monthly_basis'])}" if ac.get("monthly_basis") else ""
        monthly = wontxt = won(ac["monthly_median"]) if ac.get("monthly_median") is not None else "월 환산 불가"
        summary = (
            "<div class=\"section-rule summary\">"
            f"<div class=\"sum-line main\"><span class=\"k\">시간당 단가<small>반별 중앙값</small></span><span class=\"v num\">{esc(hr(ac['hourly_median']))}<small>{ac['hourly_n']}개 반 기준</small></span></div>"
            f"<div class=\"sum-line\"><span class=\"k\">시간당 최저 ~ 최고</span><span class=\"v num\">{esc(fmt(ac['hourly_min']) + ' ~ ' + fmt(ac['hourly_max']) + '원') if ac.get('hourly_min') is not None else '—'}</span></div>"
            f"<div class=\"sum-line\"><span class=\"k\">월 교습비 중앙값<small>{esc(ac['monthly_n'])}개 반 환산{basis}</small></span><span class=\"v num\">{esc(monthly)}</span></div>"
            f"<div class=\"sum-line\"><span class=\"k\">공시 반 수</span><span class=\"v num\">{ac['row_count']}개 반</span></div>"
            f"<div class=\"sum-line\"><span class=\"k\">기타경비 있는 반</span><span class=\"v num\">{ac['extra_rows']}개 반" + (f" · 최대 {esc(won(ac['extra_max']))}" if ac.get('extra_rows') else "") + "</span></div>"
            f"<div class=\"sum-line\"><span class=\"k\">총교습비 중앙값</span><span class=\"v num\">{esc(won(ac['total_median']))}</span></div>"
            "</div>"
        )
        parts.append(summary)
    else:
        parts.append(
            "<div class=\"section-rule\"><p class=\"section-title\">공시 교습비 없음</p>"
            "<p class=\"section-note\">공시 파일에서 이 이름을 찾지 못했습니다. 신규 개원이거나 공시 학원명과 달라 못 찾았을 수 있습니다. "
            "<b>공시에 없음이 나쁨을 뜻하지 않습니다.</b> 상담 전에 학원 이름·주소·등록번호를 직접 확인하세요.</p></div>"
        )

    if ent.get("amount"):
        a = ent["amount"]
        parts.append(
            "<div class=\"ai-amount\"><p class=\"section-title\">AI 답변에 나온 금액 · " + esc(a["model_name"]) + "</p>"
            f"<p class=\"quote\">{esc(a['quote'])}</p>"
            + (f"<p class=\"check\">공시 교습비 중앙값 {esc(won(ac['tuition_median']))} · 시간당 중앙값 {esc(hr(ac['hourly_median']))}</p>" if ac else "")
            + "</div>"
        )

    if ac:
        head_rows = "".join(
            "<tr>"
            f"<td><span class=\"subj\">{esc(c['subject']) or '—'}</span>" + (f"<span class=\"proc\">{esc(' · '.join([x for x in (c.get('process'), c.get('gyeyeol')) if x]))}</span>" if (c.get("process") or c.get("gyeyeol")) else "") + "</td>"
            f"<td class=\"r num\">{fmt(c['minutes']) + '분' if c.get('minutes') is not None else '—'}<span class=\"per\">{esc(c.get('period') or '교습기간 없음')}"
            + (" <b class=\"flag\">표기 이상</b>" if c.get("period_suspect") else (" <b class=\"flag\">단기</b>" if c.get("short_course") else (" <b class=\"flag\">1개월 미만</b>" if c.get("submonth") else "")))
            + "</span></td>"
            f"<td class=\"r num\">{esc(won(c['tuition']))}</td>"
            f"<td class=\"r num\">{esc(fmt(c['extra']) + '원') if c.get('extra') else '—'}</td>"
            f"<td class=\"r num hourly-cell\">{esc(fmt(round(c['hourly'])) + '원') if c.get('hourly') is not None else '—'}</td>"
            "</tr>"
            for c in ac["courses"][:30]
        )
        more = (f"<p class=\"caption\">전체 {ac['row_count']}개 반 중 교습시간(분) 긴 순 30개 반까지 실었습니다. 나머지는 앱에서 볼 수 있습니다.</p>"
                if ac["row_count"] > 30 else f"<p class=\"caption\">공시 반 {ac['row_count']}개 전체 · 교습시간(분) 긴 순.</p>")
        parts.append(
            "<div class=\"section-rule\"><p class=\"section-title\">공시 반 내역</p>"
            "<table class=\"courses\"><thead><tr><th scope=\"col\">과목(반)</th><th scope=\"col\" class=\"r\">시간</th>"
            "<th scope=\"col\" class=\"r\">교습비</th><th scope=\"col\" class=\"r\">기타경비</th><th scope=\"col\" class=\"r\">시간당</th></tr></thead>"
            f"<tbody>{head_rows}</tbody></table>{more}</div>"
        )

    models = "".join(model_line(m) for m in ent.get("byModel", []))
    parts.append(
        "<div class=\"section-rule\"><p class=\"section-title\">AI 6개 모델 언급 (4주 · 이번 주)</p>"
        f"<ul class=\"plain-list\">{models}</ul>"
        f"<p class=\"caption\">측정 주 {esc(doc['week_start'])} · 4주 {esc(doc.get('cells_from_week') or '')}~{esc(doc.get('cells_to_week') or doc['week_start'])} · 출처: GenRank.com</p></div>"
    )

    # 원문 발췌 (이번 주 답변에 이름이 있던 모델)
    quotes = [(m["name"], m.get("excerpt")) for m in ent.get("byModel", []) if m.get("excerpt")]
    if quotes:
        parts.append("<div class=\"section-rule\"><p class=\"section-title\">AI 답변 원문 발췌</p>")
        for nm, ex in quotes[:6]:
            parts.append(f"<p class=\"caption\"><b>{esc(nm)}</b></p><blockquote class=\"quote\">{esc(ex)}</blockquote>")
        parts.append("</div>")

    parts.append(
        "<div class=\"drawer-actions\">"
        f"<a class=\"btn btn-primary\" href=\"{root}?region={esc(slug)}&amp;hakwon={esc(ent['id'])}\">영수증 앱에서 열기</a>"
        f"<a class=\"btn btn-secondary\" href=\"{esc(ent['url'])}\" target=\"_blank\" rel=\"noopener\">GenRank 학원 원문</a>"
        f"<a class=\"btn btn-secondary\" href=\"{esc(meta['question_url'])}\" target=\"_blank\" rel=\"noopener\">질문 원문</a>"
        f"<a class=\"btn btn-secondary\" href=\"{esc(doc['disclosure']['source_url'])}\" target=\"_blank\" rel=\"noopener\">공시 원문</a>"
        "</div>"
    )
    parts.append("<p class=\"honesty-box\">AI 언급 수는 추천 빈도이며, 학원 품질·순위가 아닙니다. 공시 교습비는 공시된 과목(반)과 기간 기준이며 실제 상담에서는 할인·추가비가 다를 수 있습니다.</p>")
    parts.append(
        "<div class=\"src\"><p>출처: GenRank.com · 질문 “" + esc(doc["question"]["text"]) + f"” · {esc(doc['week_start'])} 주 · 방법론 {esc(doc.get('methodology_version') or '')}</p>"
        f"<p>공시: {esc(doc['disclosure']['authority'])} {esc(doc['disclosure']['as_of'])} 기준 · {esc(doc['disclosure']['source_name'])}</p></div>"
    )

    body = "\n".join(parts)

    org = {
        "@context": "https://schema.org",
        "@type": "EducationalOrganization",
        "name": ac_name,
        "url": canonical,
        "description": desc,
    }
    if ac:
        org["address"] = {"@type": "PostalAddress", "streetAddress": ac["addr"], "addressCountry": "KR"}
        if ac.get("tel"):
            org["telephone"] = ac["tel"]
        offers = []
        for c in ac["courses"][:15]:
            if c.get("tuition") is None:
                continue
            offers.append({
                "@type": "Offer",
                "name": c["subject"] or "공시 반",
                "price": c["tuition"],
                "priceCurrency": "KRW",
                "description": f"{fmt(c['minutes'])}분 · {c['period'] or '교습기간 없음'} · 시간당 {fmt(round(c['hourly'])) if c.get('hourly') is not None else '—'}원",
            })
        if offers:
            org["makesOffer"] = offers
        org["additionalProperty"] = [
            {"@type": "PropertyValue", "name": "시간당 중앙값", "value": hr(ac["hourly_median"]), "description": f"공시 반 {ac['hourly_n']}개 기준"},
            {"@type": "PropertyValue", "name": "공시 기준일", "value": doc["disclosure"]["as_of"], "description": doc["disclosure"]["authority"]},
        ]
    return page_wrap(title=title, desc=desc, canonical=canonical, og_image=og_image, root=root, jsonld=org, body=body)


def region_table_rows(doc, root="../../", slug=None) -> str:
    slug = slug or doc["slug"]
    out = []
    for e in doc["entities"]:
        ac = e.get("academy")
        cls = STATUS_CLASS.get(e["status"], "warn")
        name = ac["name"] if ac else e["name"]
        link = f"{root}hakwon/{slug}/{e['id']}/"
        out.append(
            "<tr>"
            f"<td><a href=\"{link}\">{esc(name)}</a>" + (f"<span class=\"proc\">AI 추천명 {esc(e['name'])}</span>" if ac and ac["name"] != e["name"] else "") + "</td>"
            f"<td><span class=\"tag {cls}\">{esc(e['status_label'])}</span></td>"
            f"<td class=\"r num\">{esc(hr(ac['hourly_median'])) if ac else '—'}</td>"
            f"<td class=\"r num\">{esc(won(ac['monthly_median'])) if (ac and ac.get('monthly_median') is not None) else (esc('환산 불가') if ac else '—')}</td>"
            f"<td class=\"r num\">{e['mentions4w']}회</td>"
            "</tr>"
        )
    return "\n".join(out)


def build_region_page(doc, meta, base, mode: str) -> str:
    slug = doc["slug"]
    s = doc["stats"]
    b = doc["baseline"]
    if mode == "q":
        path = f"/q/{meta['question_slug']}/"
        root = "../../"
        title = f"“{doc['question']['text']}” — AI 6개 모델 답변 {s['responses_total']}편과 공시 교습비 | 학원비 먼저"
        desc = (f"{doc['question']['text']} — AI 6개 모델 추천 학원 {s['n_entities']}개 중 공시에서 찾은 서로 다른 학원 {s['n_distinct_academies']}곳. "
                f"학원별 금액을 말한 답 {s['responses_with_academy_amount']}편(지역 중간값만 {s['responses_with_region_amount']}편). "
                f"측정 주 {doc['week_start']} · 공시 {doc['disclosure']['authority']} {doc['disclosure']['as_of']} 기준 · 출처: GenRank.com")
        h1 = f"“{doc['question']['text']}”"
        lede = (f"AI 6개 모델의 답변 {s['responses_total']}편에서 추천 학원 {s['n_entities']}개를 받았고, "
                f"그중 공시 교습비에서 찾은 서로 다른 학원은 {s['n_distinct_academies']}곳입니다.")
    else:
        path = f"/r/{slug}/"
        root = "../../"
        title = f"{meta['name']} 수학학원 — AI 추천 {s['n_entities']}개 · 공시 교습비 영수증 | 학원비 먼저"
        desc = (f"{meta['name']} 수학학원을 GenRank AI 6개 모델에 물었을 때 추천된 학원 {s['n_entities']}개의 "
                f"시도교육청 공시 교습비. 공시 확인 {s['n_matched']}개(일치 {s['n_confirmed']} · 확인 필요 {s['n_check']} · 미확인 {s['n_unmatched']}). "
                f"측정 주 {doc['week_start']} · 공시 {doc['disclosure']['authority']} {doc['disclosure']['as_of']} 기준 · 출처: GenRank.com")
        h1 = f"{meta['name']} 수학학원 추천 — 공시 교습비 영수증"
        lede = (f"GenRank의 “{doc['question']['text']}” 답변 {s['responses_total']}편에서 추천된 학원 {s['n_entities']}개를 "
                f"{doc['disclosure']['authority']} 교습비 공시({doc['disclosure']['as_of']} 기준)와 이름으로 맞췄습니다.")
    canonical = base + path
    og_image = f"{base}/og/og-{slug}.png"

    body = []
    body.append(f"<p class=\"caption top-caption\">출처: GenRank.com · {esc(doc['week_start'])} 주 · 공시 {esc(doc['disclosure']['authority'])} {esc(doc['disclosure']['as_of'])} 기준</p>")
    body.append(f"<nav class=\"caption\" aria-label=\"위치\"><a href=\"{root}\">홈</a> / <a href=\"{root}r/{esc(slug)}/\">{esc(meta['name'])}</a> / <span>{esc('질문' if mode == 'q' else meta['name'])}</span></nav>")
    body.append(f"<h1>{esc(h1)}</h1>")
    body.append(f"<p class=\"lede\">{esc(lede)}</p>")
    body.append(
        "<div class=\"hero-ledger\">"
        f"<div class=\"ledger-line\"><span>AI 추천 학원 이름</span><span class=\"num\">{s['n_entities']}개</span></div>"
        f"<div class=\"ledger-line\"><span>공시 일치 / 확인 필요 / 공시 미확인</span><span class=\"num\">{s['n_confirmed']} / {s['n_check']} / {s['n_unmatched']}</span></div>"
        f"<div class=\"ledger-line\"><span>공시에서 찾은 서로 다른 학원</span><span class=\"num\">{s['n_distinct_academies']}곳 (중복 {s['n_duplicate_rows']}행)</span></div>"
        f"<div class=\"ledger-line\"><span>학원별 금액을 말한 답 / 지역 중간값만 말한 답</span><span class=\"num\">{s['responses_with_academy_amount']}편 / {s['responses_with_region_amount']}편 · 답변 {s['responses_total']}편</span></div>"
        f"<div class=\"ledger-line\"><span>금액이 함께 나온 추천 학원</span><span class=\"num\">{s['entities_with_amount']}곳</span></div>"
        + (f"<div class=\"ledger-line\"><span>시간당 중앙값: AI 추천 학원 vs {esc(b['label'])}</span><span class=\"num\">{esc(hr(s['ai_hourly_median']))} vs {esc(hr(b['hourly_median']))} ({fmt(b['rows'])}개 반)</span></div>" if s.get("ai_hourly_median") is not None and b.get("hourly_median") is not None else "")
        + "<p class=\"caption\">AI 언급 수는 추천 빈도이며 학원 품질·순위가 아닙니다. 공시에 없음이 나쁨을 뜻하지 않습니다.</p>"
        "</div>"
    )
    body.append(
        "<div class=\"section-rule\"><p class=\"section-title\">이 지역 AI 추천 학원과 공시 영수증</p>"
        "<div class=\"table-scroll\"><table class=\"data-table\"><thead><tr>"
        "<th scope=\"col\">학원(공시명)</th><th scope=\"col\">매칭</th><th scope=\"col\">시간당 중앙값</th><th scope=\"col\">월 중앙값</th><th scope=\"col\">4주 언급</th>"
        f"</tr></thead><tbody>{region_table_rows(doc, root, slug)}</tbody></table></div>"
        "<p class=\"caption\">각 학원 이름을 누르면 공시 반 전체·AI 모델별 언급·원문 발췌가 있는 영수증 페이지로 갑니다. "
        "<b>확인 필요</b>는 이름 일부 일치·동명 후보 여러 곳·브랜드 단독 추천(같은 브랜드 N곳 중 대표)입니다. 상담 전 공시 학원명과 주소를 확인하세요.</p></div>"
    )
    body.append(
        "<div class=\"drawer-actions\">"
        f"<a class=\"btn btn-primary\" href=\"{root}?region={esc(slug)}\">지역 전체를 앱에서 보기</a>"
        f"<a class=\"btn btn-secondary\" href=\"{esc(meta['question_url'])}\" target=\"_blank\" rel=\"noopener\">GenRank 질문 원문</a>"
        f"<a class=\"btn btn-secondary\" href=\"{esc(meta['category_region_url'])}\" target=\"_blank\" rel=\"noopener\">GenRank 지역 페이지</a>"
        "</div>"
    )
    body.append(
        "<div class=\"src\"><p>출처: GenRank.com · 질문 “" + esc(doc["question"]["text"]) + f"” · {esc(doc['week_start'])} 주 · 방법론 {esc(doc.get('methodology_version') or '')}</p>"
        f"<p>공시: {esc(doc['disclosure']['authority'])} {esc(doc['disclosure']['as_of'])} 기준 · {esc(doc['disclosure']['source_name'])} · <a href=\"{esc(doc['disclosure']['source_url'])}\" target=\"_blank\" rel=\"noopener\">원문 데이터</a></p></div>"
    )
    body.append("<p class=\"honesty-box\">AI 언급 수는 추천 빈도이며, 학원 품질·순위가 아닙니다.</p>")

    faq = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [{
            "@type": "Question",
            "name": doc["question"]["text"],
            "acceptedAnswer": {
                "@type": "Answer",
                "text": (f"{doc['question']['text']} — GenRank AI 6개 모델 답변 {s['responses_total']}편에서 추천 학원 {s['n_entities']}개가 나왔고, "
                         f"{doc['disclosure']['authority']} 교습비 공시({doc['disclosure']['as_of']} 기준)에서 서로 다른 학원 {s['n_distinct_academies']}곳을 찾았습니다. "
                         f"학원별 금액을 말한 답은 {s['responses_with_academy_amount']}편, 지역 중간값만 말한 답은 {s['responses_with_region_amount']}편입니다. "
                         f"측정 주 {doc['week_start']} · 출처: GenRank.com. AI 언급 수는 추천 빈도이며 학원 품질·순위가 아닙니다."),
            },
        }],
    }
    return page_wrap(title=title, desc=desc, canonical=canonical, og_image=og_image, root=root, jsonld=faq, body="\n".join(body))


def build_category_page(idx, base) -> str:
    root = "../../"
    path = f"/c/{CATEGORY}/"
    canonical = base + path
    t = idx["totals"]
    title = "수학학원 — AI 추천 학원 공시 교습비 영수증 모음 | 학원비 먼저"
    desc = (f"수학학원 카테고리: 6개 지역·질문 6개·AI 6개 모델 답변 {t['responses']}편. 추천 학원 이름 {t['entities']}개 중 "
            f"학원비 금액을 말해 준 곳은 {t['entities_with_amount']}곳, 공시에서 찾은 서로 다른 학원 {t['matched_distinct']}곳. 출처: GenRank.com")
    rows = "".join(
        f"<tr><td><a href=\"{root}r/{esc(r['slug'])}/\">{esc(r['name'])}</a></td><td class=\"r num\">{r['n_entities']}</td>"
        f"<td class=\"r num\">{r['n_confirmed']}</td><td class=\"r num\">{r['n_check']}</td><td class=\"r num\">{r['n_unmatched']}</td>"
        f"<td class=\"r num\">{r['n_distinct_academies']}</td><td class=\"r num\">{r['responses_with_academy_amount']}편</td><td>{esc(r['as_of'])}</td></tr>"
        for r in idx["regions"]
    )
    qlinks = "".join(
        f"<li><a href=\"{root}q/{esc(r['question_slug'])}/\">“{esc(r['question'])}”</a> — {esc(r['name'])} · 답변 {r['responses_total']}편</li>"
        for r in idx["regions"]
    )
    body = (
        f"<p class=\"caption top-caption\">출처: GenRank.com · {esc(idx['week_start'])} 주 · 시도교육청 교습비 공시</p>"
        f"<nav class=\"caption\" aria-label=\"위치\"><a href=\"{root}\">홈</a> / <span>수학학원</span></nav>"
        "<h1>수학학원 — AI 추천 학원 공시 교습비 영수증</h1>"
        f"<p class=\"lede\">AI 6개 모델이 수학학원을 추천한 답변 {t['responses']}편에서 나온 추천 학원 이름 {t['entities']}개를 "
        "시도교육청 교습비 공시와 이름으로 맞췄습니다.</p>"
        "<div class=\"hero-ledger\">"
        f"<div class=\"ledger-line\"><span>학원비 금액을 말해 준 추천 학원</span><span class=\"num\">{t['entities_with_amount']}곳</span></div>"
        f"<div class=\"ledger-line\"><span>답변 중 학원별 금액을 말한 답 / 지역 중간값만 말한 답</span><span class=\"num\">{t['responses_with_academy_amount']}편 / {t['responses_with_region_amount']}편</span></div>"
        f"<div class=\"ledger-line\"><span>공시에서 찾은 서로 다른 학원</span><span class=\"num\">{t['matched_distinct']}곳</span></div>"
        f"<div class=\"ledger-line\"><span>행 기준 공시 일치 / 확인 필요 / 미확인</span><span class=\"num\">{t['confirmed']} / {t['check']} / {t['unmatched']}</span></div>"
        "</div>"
        "<div class=\"table-scroll\"><table class=\"data-table\"><thead><tr><th>지역</th><th>추천</th><th>공시 일치</th><th>확인 필요</th>"
        f"<th>미확인</th><th>서로 다른 학원</th><th>학원별 금액 답</th><th>공시 기준일</th></tr></thead><tbody>{rows}</tbody></table></div>"
        f"<div class=\"section-rule\"><p class=\"section-title\">지역별 질문 페이지</p><ul class=\"plain-list\">{qlinks}</ul></div>"
        "<div class=\"drawer-actions\">"
        f"<a class=\"btn btn-primary\" href=\"{root}\">앱 첫 화면</a>"
        f"<a class=\"btn btn-secondary\" href=\"{esc(idx['category_url'])}\" target=\"_blank\" rel=\"noopener\">GenRank 수학학원 카테고리</a>"
        "</div>"
        "<p class=\"honesty-box\">AI 언급 수는 추천 빈도이며, 학원 품질·순위가 아닙니다. 공시에 없음 ≠ 나쁨.</p>"
    )
    ld = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": "수학학원 — AI 추천 학원 공시 교습비 영수증",
        "url": canonical,
        "description": desc,
        "mainEntity": {
            "@type": "ItemList",
            "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "name": r["name"], "url": f"{base}/r/{r['slug']}/"}
                for i, r in enumerate(idx["regions"])
            ],
        },
    }
    return page_wrap(title=title, desc=desc, canonical=canonical, og_image=f"{base}/og.png", root=root, jsonld=ld, body=body)


def build_404(base) -> str:
    links = "".join(
        f'<li><a href="{base}/r/{r["slug"]}/">{esc(r["name"])}</a></li>' for r in []
    )
    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>404 — 페이지를 찾을 수 없습니다 | 학원비 먼저</title>
<meta name="description" content="찾으시는 페이지가 없습니다. 학원비 먼저 첫 화면에서 지역을 고르고 학원을 검색하세요.">
<meta name="robots" content="noindex">
<meta name="theme-color" content="#FBF9F4">
<link rel="icon" href="{base}/favicon.svg" type="image/svg+xml">
<style>
  body {{ margin:0; background:#FBF9F4; color:#141414; font-family: Pretendard, system-ui, -apple-system, "Apple SD Gothic Neo", "Noto Sans KR", sans-serif; line-height:1.6; }}
  main {{ max-width:560px; margin:0 auto; padding:48px 20px 80px; }}
  h1 {{ font-size:26px; line-height:1.35; letter-spacing:-0.02em; }}
  p {{ font-size:14px; color:#55524C; margin-top:12px; }}
  a.btn {{ display:inline-flex; align-items:center; min-height:44px; padding:0 16px; margin:16px 8px 0 0; border:1px solid #141414; border-radius:4px; color:#141414; text-decoration:none; font-weight:600; font-size:14px; }}
  a.btn.primary {{ background:#141414; color:#fff; }}
  .code {{ font-size:64px; font-weight:900; letter-spacing:-0.04em; margin:0; }}
</style>
</head>
<body>
<main>
  <p class="code">404</p>
  <h1>이 주소의 페이지를 찾을 수 없습니다.</h1>
  <p>주소가 바뀌었거나 잘못 입력되었을 수 있습니다. 첫 화면에서 지역을 고르고 학원을 검색하거나, 지역별 페이지로 이동하세요.</p>
  <p><a class="btn primary" href="{base}/">첫 화면으로</a><a class="btn" href="{base}/c/{CATEGORY}/">수학학원 전체 목록</a></p>
  <p style="margin-top:24px;font-size:12px">출처: GenRank.com · 시도교육청 교습비 공시 · 「학원비 먼저」</p>
</main>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="", help="예: https://hagwon-first.pages.dev (없으면 placeholder 사용)")
    args = ap.parse_args()
    base = (args.base_url or DEFAULT_BASE).rstrip("/")
    if not args.base_url:
        print(f"[notice] --base-url 미지정 → placeholder {base} 사용 (canonical·og:image·sitemap 절대 URL)")

    idx_path = os.path.join(WEB, "data", "index.json")
    if not os.path.exists(idx_path):
        raise SystemExit("web/data/index.json 이 없습니다. 먼저 python3 scripts/build_web_data.py 를 실행하세요.")
    idx = json.load(open(idx_path, encoding="utf-8"))
    t = idx["totals"]

    tokens = {
        "{{t.week}}": esc(idx["week_start"]),
        "{{t.entities}}": fmt(t["entities"]),
        "{{t.matched}}": fmt(t["matched"]),
        "{{t.confirmed}}": fmt(t["confirmed"]),
        "{{t.check}}": fmt(t["check"]),
        "{{t.unmatched}}": fmt(t["unmatched"]),
        "{{t.matched_distinct}}": fmt(t["matched_distinct"]),
        "{{t.responses}}": fmt(t["responses"]),
        "{{t.responses_with_amount}}": fmt(t["responses_with_amount"]),
        "{{t.responses_with_academy_amount}}": fmt(t["responses_with_academy_amount"]),
        "{{t.responses_with_region_amount}}": fmt(t["responses_with_region_amount"]),
        "{{t.entities_with_amount}}": fmt(t["entities_with_amount"]),
        "{{t.regions}}": fmt(len(idx["regions"])),
        "{{t.matched_pct}}": f"{100 * t['matched'] / t['entities']:.1f}",
        "{{canonical}}": base + "/",
        "{{ogImage}}": base + "/og.png",
    }

    options = "".join(
        f'<option value="{esc(r["slug"])}">{esc(r["name"])} — {r["n_entities"]}개</option>'
        for r in idx["regions"]
    )
    rows = []
    for r in idx["regions"]:
        rows.append(
            f'<tr><td>{esc(r["name"])}</td><td>{r["n_entities"]}</td><td>{r["n_confirmed"]}</td>'
            f'<td>{r["n_check"]}</td><td>{r["n_unmatched"]}</td><td>{r["n_distinct_academies"]}</td><td>{esc(r["as_of"])}</td></tr>'
        )
    tokens["{{regionOptions}}"] = options
    tokens["{{regionTable}}"] = "\n              ".join(rows)

    home_ld = {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": "학원비 먼저",
        "url": base + "/",
        "description": "AI가 추천한 학원의 시도교육청 공시 교습비를 학원별 영수증으로 확인하고 비교합니다.",
        "publisher": {"@type": "Organization", "name": "학원비 먼저"},
    }
    tokens["{{jsonLd}}"] = jsonld_script(home_ld)

    html = open(os.path.join(WEB, "index.html"), encoding="utf-8").read()
    for k, v in tokens.items():
        html = html.replace(k, v)
    if "{{" in html:
        i = html.find("{{")
        raise SystemExit("치환되지 않은 자리표시자가 있습니다: " + html[i:i + 60])

    if os.path.isdir(DIST):
        shutil.rmtree(DIST)
    os.makedirs(DIST)

    def write(rel, content):
        path = os.path.join(DIST, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

    write("index.html", html)
    write("404.html", build_404(base))

    for name in COPY_FILES:
        src = os.path.join(WEB, name)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(DIST, name))
    for d in COPY_DIRS:
        src = os.path.join(WEB, d)
        if os.path.isdir(src):
            shutil.copytree(src, os.path.join(DIST, d))
    open(os.path.join(DIST, ".nojekyll"), "w").write("")

    # robots.txt
    write("robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {base}/sitemap.xml\n")

    # sitemap + SSG pages
    urls = [(base + "/", "1.0")]
    pages = 1  # home

    write(f"c/{CATEGORY}/index.html", build_category_page(idx, base))
    urls.append((f"{base}/c/{CATEGORY}/", "0.9"))
    pages += 1

    hakwon_count = 0
    for meta in idx["regions"]:
        slug = meta["slug"]
        doc = json.load(open(os.path.join(WEB, "data", f"region-{slug}.json"), encoding="utf-8"))
        write(f"r/{slug}/index.html", build_region_page(doc, meta, base, "r"))
        urls.append((f"{base}/r/{slug}/", "0.9"))
        pages += 1
        write(f"q/{meta['question_slug']}/index.html", build_region_page(doc, meta, base, "q"))
        urls.append((f"{base}/q/{meta['question_slug']}/", "0.8"))
        pages += 1
        for ent in doc["entities"]:
            write(f"hakwon/{slug}/{ent['id']}/index.html", build_hakwon_page(ent, doc, meta, base, "../../../"))
            urls.append((f"{base}/hakwon/{slug}/{ent['id']}/", "0.6"))
            pages += 1
            hakwon_count += 1

    lastmod = (idx.get("generated_at") or "")[:10]
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, pri in urls:
        sm.append(f"  <url><loc>{esc(loc)}</loc><lastmod>{lastmod}</lastmod><priority>{pri}</priority></url>")
    sm.append("</urlset>\n")
    write("sitemap.xml", "\n".join(sm))

    total = 0
    count = 0
    for dp, _dn, fn in os.walk(DIST):
        for n in fn:
            total += os.path.getsize(os.path.join(dp, n))
            count += 1
    print(f"[build] dist/ 생성 완료 — HTML {pages}쪽(학원 {hakwon_count} · 지역 6 · 질문 6 · 카테고리 1 · 홈 1) + 404, 파일 {count}개, {total / 1024 / 1024:.2f} MB")
    print(f"[build] base-url = {base}")
    for n in sorted(os.listdir(DIST)):
        p = os.path.join(DIST, n)
        if os.path.isfile(p):
            print(f"  - {n} ({os.path.getsize(p) / 1024:.0f} KB)")
        else:
            print(f"  - {n}/")


if __name__ == "__main__":
    main()
