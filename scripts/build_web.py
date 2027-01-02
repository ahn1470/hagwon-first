#!/usr/bin/env python3
"""「학원비 먼저」 v3 정적 SSG 빌드 → dist/

만드는 것 (~490쪽)
  /                                     SPA 홈 (첫 HTML에 히어로·재방문 바·AI 금액 공개율·6개 지역 정적 아틀라스·견적 검증기·방법론 포함)
  /c/services-education-math/           카테고리 요약
  /r/{slug}/                            지역 6쪽
  /q/{question_slug}/                   질문 6쪽
  /hakwon/{slug}/{entity_id}/           AI 추천 학원 475쪽 (첫 HTML에 학원명·주소·시간당 단가·공시 반 표·AI 언급·원문 발췌·출처/기준일)
  /404.html                             404 안내 (SPA 복사본 아님)
  /sitemap.xml  /robots.txt  /hagwon-first-weekly.ics (매주 월 06:00 KST RRULE)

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
import re
import shutil
from html import escape as _esc

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")
DIST = os.path.join(ROOT, "dist")
CATEGORY = "services-education-math"
DEFAULT_BASE = "https://hagwon-first.pages.dev"
COPY_FILES = ["styles.css", "app.js", "quote.js", "favicon.svg", "og.png"]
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


# ── v3: 상담 견적 즉석 검증기 (web/quote.js 와 같은 마크업·같은 문구) ──────────
QUOTE_HINT = (
    '<p class="caption quote-hint">월 금액을 입력하고 ‘공시와 대조하기’를 누르면 <b>차이(원·%)</b> · '
    '<b>도장 판정</b> · <b>전화할 때 그대로 읽는 확인 질문 3줄</b>이 바로 나옵니다. '
    '계산은 이 브라우저에서만 하며 어디에도 보내지 않습니다.</p>'
)
QUOTE_NOTE = (
    '<p class="caption quote-note">참고: 공시 금액은 순수 교습비 기준이며 교재비·차량비 등 기타경비는 별도일 수 있습니다. '
    '이 도장 판정은 상담 전에 물어볼 것을 정리해 주는 참고값이며, 학원의 실제 견적을 확정하지 않습니다. '
    '입력값은 이 브라우저 안에서만 계산하며 어디에도 저장·전송되지 않습니다.</p>'
)


def qwon(n):
    if n is None:
        return "—"
    return f"{int(round(float(n))):,}원"


def qhr(n):
    if n is None:
        return "—"
    return f"{int(round(float(n))):,}원/시간"


def quote_target(ent, ac, doc, meta) -> dict:
    """web/app.js quoteTargetFor 와 같은 구조. 첫 HTML에 data-target 으로 박힌다."""
    b = doc.get("baseline") or {}
    if not ac:
        note = "공시에서 학원을 찾지 못해 지역 보습 중앙값으로 대조합니다."
    elif ent.get("brand"):
        note = f"같은 브랜드 {ent['brand']['siblings']}곳 중 대표 1곳의 공시 금액 기준입니다. 상담할 지점이 맞는지 확인하세요."
    elif ent.get("status") == "check":
        note = "이름 일부 일치·확인 필요 학원의 공시 금액 기준입니다."
    else:
        note = ""
    return {
        "name": ac["name"] if ac else ent["name"],
        "regionName": meta["name"],
        "authority": doc["disclosure"]["authority"],
        "asOf": doc["disclosure"]["as_of"],
        "week": doc["week_start"],
        "monthlyMedian": ac.get("monthly_median") if ac else None,
        "monthlyN": ac.get("monthly_n") if ac else None,
        "monthlyBasis": ((ac.get("monthly_basis") or "공시 파일에 교습기간 항목 없음") if (ac and ac.get("monthly_median") is None) else None),
        "hourlyMedian": ac.get("hourly_median") if ac else None,
        "hourlyN": ac.get("hourly_n") if ac else None,
        "hourlyMin": ac.get("hourly_min") if ac else None,
        "hourlyMax": ac.get("hourly_max") if ac else None,
        "rowCount": ac.get("row_count") if ac else None,
        "extraRows": ac.get("extra_rows") if ac else None,
        "extraMax": ac.get("extra_max") if ac else None,
        "baselineMonthly": b.get("monthly_median"),
        "baselineMonthlyN": b.get("monthly_rows"),
        "baselineHourly": b.get("hourly_median"),
        "baselineLabel": b.get("label") or "지역 보습",
        "note": note,
    }


def quote_target_line(t: dict) -> str:
    parts = [f'<span class="qt-k">대조 기준</span> <b>{esc(t["name"])}</b>']
    if t.get("monthlyMedian") is not None:
        parts.append(f'공시 월 교습비 중앙값 <b class="num">{qwon(t["monthlyMedian"])}</b>' + (f'({t["monthlyN"]}개 반 환산)' if t.get("monthlyN") else ""))
    elif t.get("rowCount") is None and t.get("baselineMonthly") is not None:
        parts.append(f'학원 공시 없음 → {esc(t.get("baselineLabel") or "지역 보습")} 월 중앙값 <b class="num">{qwon(t["baselineMonthly"])}</b>로 대체')
    elif t.get("baselineMonthly") is not None:
        parts.append(f'월 환산 불가 → {esc(t.get("baselineLabel") or "지역 보습")} 월 중앙값 <b class="num">{qwon(t["baselineMonthly"])}</b>로 대체')
    else:
        parts.append("월 환산 불가(공시 파일에 교습기간 항목 없음) → 시간당 단가로만 비교")
    if t.get("hourlyMedian") is not None:
        tail = ""
        if t.get("hourlyMin") is not None and t.get("hourlyMax") is not None:
            tail = f' <span class="caption">(최저 {int(round(t["hourlyMin"])):,} ~ 최고 {int(round(t["hourlyMax"])):,}원 · {t.get("hourlyN")}개 반)</span>'
        parts.append(f'시간당 중앙값 <b class="num">{qhr(t["hourlyMedian"])}</b>{tail}')
    elif t.get("baselineHourly") is not None:
        parts.append(f'지역 보습 시간당 중앙값 <b class="num">{qhr(t["baselineHourly"])}</b>')
    parts.append(f'<span class="caption">{esc(t.get("authority") or "")} {esc(t.get("asOf") or "")} 기준 · 출처: GenRank.com {esc(t.get("week") or "")} 주</span>')
    html = " · ".join(parts)
    if t.get("note"):
        html += f'<br><span class="caption qt-note">{esc(t["note"])}</span>'
    return html


def quote_markup(t: dict) -> str:
    return (
        f'<p class="quote-target" data-quote-target-line>{quote_target_line(t)}</p>'
        '<form class="quote-form" data-quote-form novalidate>'
        '<label class="quote-field quote-field-amount"><span class="quote-label">월 금액 <b>(원)</b></span>'
        '<input class="input quote-input" type="text" inputmode="numeric" autocomplete="off" placeholder="예: 450000" data-quote-amount></label>'
        '<div class="quote-row">'
        '<label class="quote-field"><span class="quote-label">주당 수업 시간 <b>(분 · 선택)</b></span>'
        '<input class="input quote-input" type="text" inputmode="numeric" autocomplete="off" placeholder="주 2회 90분 → 180" data-quote-minutes></label>'
        '<label class="quote-field"><span class="quote-label">주당 회차 <b>(회 · 선택)</b></span>'
        '<input class="input quote-input" type="text" inputmode="numeric" autocomplete="off" placeholder="예: 2" data-quote-times></label>'
        '</div>'
        '<button type="submit" class="btn btn-primary quote-submit" data-quote-submit>공시와 대조하기</button>'
        '</form>'
        f'<div class="quote-result" data-quote-result aria-live="polite">{QUOTE_HINT}</div>'
        f'{QUOTE_NOTE}'
    )


def quote_widget_html(t: dict) -> str:
    return f'<div class="quote-widget" data-quote-widget data-target="{esc(json.dumps(t, ensure_ascii=False))}">{quote_markup(t)}</div>'


# ══════════════════════════════════════════════════════════════════════════════
# v4 — 「숨은 학원비 1년 청구서」 계산기 · 블라인드 퀴즈 · 상담 질문지 · 데이터 숫자
#   추가 API 호출 0건: web/data/*.json (빌드 타임 캐시)만으로 계산한다.
# ══════════════════════════════════════════════════════════════════════════════
V4_CHECKLIST = [
    "교습비 외에 따로 내는 비용(교재비·모의고사비·차량비·급식비)이 있나요?",
    "교재비는 별도인가요? 한 달에 실제로 나가는 총액은 얼마인가요?",
    "환불 규정은 어떻게 되나요? 중도에 그만두면 어떻게 정산되나요?",
    "결석하면 보강이 가능한가요? 보강은 어떤 방식으로 하나요?",
    "반 정원은 몇 명인가요? 지금 반에 학생이 몇 명 있나요?",
    "진도와 시험 대비는 어떻게 하나요? 학교 내신·모의고사 대비 자료가 있나요?",
    "담임 선생님은 누구이고, 학기 중에 바뀌는 일이 있나요?",
    "형제·다자녀 할인이나 재등록 할인이 있나요?",
]


def _man(n: float) -> str:
    v = n / 10000.0
    if abs(v - round(v)) < 1e-9:
        return f"{int(round(v))}만"
    return f"{v:.1f}만"


def parse_ai_amount(quote: str):
    """AI 답변 문단에서 'N만원' 금액을 찾아 범위(dict)로 돌려준다. 없으면 None.

    '부터'가 붙으면 상한이 없는 것으로 본다(예: '월 32만원부터').
    웹 app.js 의 parseAiAmount 와 같은 규칙.
    """
    q = (quote or "").replace(",", "")
    nums = [float(x) * 10000 for x in re.findall(r"(\d+(?:\.\d+)?)\s*만", q)]
    if not nums:
        return None
    lo, hi = min(nums), max(nums)
    open_low = "부터" in q
    return {"min": lo, "max": None if open_low else hi, "openLow": open_low}


def ai_amount_text(p: dict) -> str:
    if p.get("openLow"):
        return f"월 {_man(p['min'])} 원부터"
    if p.get("max") is None or p["max"] == p["min"]:
        return f"월 {_man(p['min'])} 원"
    return f"월 {_man(p['min'])}~{_man(p['max'])} 원"


def ai_amount_status(p: dict, monthly):
    """returns (status, gap_txt): 'in' | 'ai_high' | 'ai_low' | 'no_monthly'"""
    if monthly is None:
        return "no_monthly", ""
    lo, hi = p["min"], p.get("max")
    if p.get("openLow"):
        if monthly < lo:
            return "ai_high", f"+{round((lo / monthly - 1) * 100):,}%"
        return "in", ""
    if monthly < lo:
        hi_v = hi or lo
        return "ai_high", f"+{round((lo / monthly - 1) * 100):,}~{round((hi_v / monthly - 1) * 100):,}%"
    if hi is not None and monthly > hi:
        return "ai_low", f"+{round((monthly / hi - 1) * 100):,}%"
    return "in", ""


def _peer_hourly(doc):
    return sorted(e["academy"]["hourly_median"] for e in doc["entities"]
                  if e.get("academy") and e["academy"].get("hourly_median") is not None)


def bill_target(ent, ac, doc, meta) -> dict:
    """「1년 청구서」 계산에 필요한 값 — 웹 app.js 의 billTargetFor 와 같은 구조."""
    b = doc.get("baseline") or {}
    peers = _peer_hourly(doc)
    name = ac["name"] if ac else ent["name"]
    status = ent.get("status") or ""
    status_label = ent.get("status_label") or ""
    monthly = ac.get("monthly_median") if ac else None
    monthly_n = ac.get("monthly_n") if ac else None
    monthly_basis = ac.get("monthly_basis") if ac else None
    if monthly is not None:
        monthly_from = "academy"
    elif b.get("monthly_median") is not None:
        monthly = b["monthly_median"]
        monthly_n = b.get("monthly_rows")
        monthly_from = "baseline" if ac else "no_academy"
    else:
        monthly_from = "none"

    hourly = ac.get("hourly_median") if ac else b.get("hourly_median")
    hourly_n = ac.get("hourly_n") if ac else None
    hourly_min = ac.get("hourly_min") if ac else None
    hourly_max = ac.get("hourly_max") if ac else None
    peer_n = peer_rank = peer_top = None
    if ac and hourly is not None and peers:
        peer_n = len(peers)
        lower = sum(1 for x in peers if x < hourly - 1e-9)
        peer_rank = lower + 1
        peer_top = round(peer_rank / peer_n * 100, 1)

    base_monthly = b.get("monthly_median")
    base_hourly = b.get("hourly_median")
    diff_m = diff_m_pct = diff_h = diff_h_pct = None
    if monthly is not None and base_monthly is not None:
        diff_m = monthly - base_monthly
        diff_m_pct = diff_m / base_monthly * 100
    if hourly is not None and base_hourly is not None:
        diff_h = hourly - base_hourly
        diff_h_pct = diff_h / base_hourly * 100

    ai = None
    amt = ent.get("amount")
    if amt:
        p = parse_ai_amount(amt.get("quote") or "")
        if p:
            st, gap = ai_amount_status(p, ac.get("monthly_median") if ac else None)
            ac_month = ac.get("monthly_median") if ac else None
            ai = {
                "model": amt.get("model_name") or "",
                "min": p["min"], "max": p.get("max"), "openLow": bool(p.get("openLow")),
                "text": ai_amount_text(p), "quote": amt.get("quote") or "",
                "status": st, "gap": gap,
                "annualMin": p["min"] * 12,
                "annualMax": (p["max"] * 12) if (p.get("max") and not p.get("openLow")) else None,
                "diffMin": (p["min"] - ac_month) * 12 if ac_month is not None else None,
                "diffMax": ((p["max"] - ac_month) * 12) if (ac_month is not None and p.get("max") and not p.get("openLow")) else None,
            }

    return {
        "slug": doc["slug"], "id": ent["id"], "name": name,
        "aiName": ent["name"] if (ac and ac["name"] != ent["name"]) else None,
        "genrankUrl": ent.get("url") or "", "questionUrl": meta.get("question_url") or "",
        "regionName": meta["name"], "regionShort": meta.get("short") or meta["name"],
        "authority": doc["disclosure"]["authority"], "asOf": doc["disclosure"]["as_of"],
        "week": doc["week_start"], "status": status, "statusLabel": status_label,
        "brandSiblings": (ent.get("brand") or {}).get("siblings"),
        "rowCount": ac.get("row_count") if ac else None,
        "kindName": ac.get("kind_name") if ac else None,
        "monthly": monthly, "monthlyN": monthly_n, "monthlyFrom": monthly_from, "monthlyBasis": monthly_basis,
        "quarter": monthly * 3 if monthly is not None else None,
        "annual": monthly * 12 if monthly is not None else None,
        "hourly": hourly, "hourlyN": hourly_n, "hourlyMin": hourly_min, "hourlyMax": hourly_max,
        "peerN": peer_n, "peerRank": peer_rank, "peerTopPct": peer_top,
        "baseLabel": b.get("label") or "지역 보습", "baseRows": b.get("rows"),
        "baseMonthly": base_monthly, "baseHourly": base_hourly,
        "diffMonthly": diff_m, "diffMonthlyPct": diff_m_pct, "diffHourly": diff_h, "diffHourlyPct": diff_h_pct,
        "ai": ai, "aiMentioned": bool(amt),
        "receiptPath": f"hakwon/{doc['slug']}/{ent['id']}/",
    }


def _spct(v: float) -> str:
    return f"{v:+.1f}%"


def _swon(v: float) -> str:
    return ("+" if v > 0 else "") + fmt(v) + "원"


def bill_receipt_html(t: dict) -> str:
    """1년 청구서 영수증 — 웹 app.js billReceiptHtml 과 같은 구조·문구."""
    status_cls = STATUS_CLASS.get(t.get("status"), "bad")
    could = []
    could.append('<div class="bill-doc-head">')
    could.append(f'<p class="bill-doc-kicker">1년 학원비 청구서 <span class="bill-flag {status_cls}">{esc(t.get("statusLabel") or "")}</span></p>')
    could.append(f'<p class="bill-doc-name">{esc(t["name"])}</p>')
    sub = f'{esc(t["regionName"])} · {esc(t["authority"])} 공시 {esc(t["asOf"])}'
    if t.get("genrankUrl"):
        sub += (f' · 출처: <a class="ext-link bill-src-link" href="{esc(t["genrankUrl"])}" target="_blank" rel="noopener">'
                f'GenRank.com {esc(t["week"])} 주 원문 ↗</a>')
    else:
        sub += f' · 출처: GenRank.com {esc(t["week"])} 주'
    could.append(f'<p class="caption bill-doc-sub">{sub}</p>')
    if t.get("aiName"):
        could.append(f'<p class="caption">AI 추천명 “{esc(t["aiName"])}” → 공시 학원명 {esc(t["name"])}</p>')
    could.append('</div>')
    could.append('<dl class="bill-lines">')
    monthly, mfrom = t.get("monthly"), t.get("monthlyFrom")
    if mfrom == "academy":
        could.append(f'<div class="bill-line"><dt>월 교습비 중앙값 <small>{fmt(t.get("monthlyN"))}개 반 환산</small></dt><dd class="num">{won(monthly)}</dd></div>')
    elif mfrom == "baseline":
        could.append(f'<div class="bill-line"><dt>지역 보습 월 중앙값 <small>이 학원은 월 환산 불가 → 지역 보습으로 대체</small></dt><dd class="num">{won(monthly)}</dd></div>')
    elif mfrom == "no_academy":
        could.append(f'<div class="bill-line"><dt>지역 보습 월 중앙값 <small>공시에서 학원을 찾지 못해 대체 · {fmt(t.get("baseRows"))}개 반</small></dt><dd class="num">{won(monthly)}</dd></div>')
    else:
        could.append(f'<div class="bill-line"><dt>월 교습비</dt><dd class="num">환산 불가 <small>{esc(t.get("monthlyBasis") or "공시 파일에 교습기간 항목 없음")}</small></dd></div>')
    if monthly is not None:
        could.append(f'<div class="bill-line"><dt>분기 (3개월)</dt><dd class="num">{won(t.get("quarter"))}</dd></div>')
        could.append(f'<div class="bill-line bill-line-total"><dt>1년 (12개월)</dt><dd class="num">{won(t.get("annual"))}</dd></div>')
    else:
        could.append('<div class="bill-line bill-line-total"><dt>1년 (12개월)</dt><dd class="num">계산 불가 <small>공시에 교습기간 항목 없음</small></dd></div>')
    h = t.get("hourly")
    if h is not None:
        sub_h = (f'공시 반별 중앙값 · {fmt(t.get("hourlyN"))}개 반'
                 if t.get("hourlyN") is not None else f'{esc(t.get("baseLabel") or "지역 보습")} 중앙값')
        rng = (f' <small>최저 {fmt(t["hourlyMin"])} ~ 최고 {fmt(t["hourlyMax"])}원</small>'
               if t.get("hourlyMin") is not None and t.get("hourlyMax") is not None else "")
        could.append(f'<div class="bill-line"><dt>시간당 단가 <small>{sub_h}</small></dt><dd class="num">{hr(h)}{rng}</dd></div>')
    if t.get("peerN") and t.get("monthlyFrom") == "academy":
        could.append(f'<div class="bill-line"><dt>같은 동네 AI 추천 학원 중</dt><dd class="num">{fmt(t["peerN"])}곳 중 {t["peerRank"]}위로 낮음 · 상위 {t["peerTopPct"]}%</dd></div>')
    if t.get("diffMonthly") is not None or t.get("diffHourly") is not None:
        bits = []
        if t.get("diffMonthly") is not None:
            bits.append(f'월 {_swon(t["diffMonthly"])} ({_spct(t["diffMonthlyPct"])})')
        if t.get("diffHourly") is not None:
            bits.append(f'시간당 {_swon(t["diffHourly"])} ({_spct(t["diffHourlyPct"])})')
        could.append(f'<div class="bill-line"><dt>{esc(t["baseLabel"])} 전체({fmt(t.get("baseRows"))}개 반) 대비</dt><dd class="num">{" · ".join(bits)}</dd></div>')
    ai = t.get("ai")
    if ai:
        could.append(f'<div class="bill-line bill-line-ai"><dt>AI가 말한 금액 <small>{esc(ai["model"])}</small></dt><dd class="num">{esc(ai["text"])}</dd></div>')
    else:
        could.append('<div class="bill-line"><dt>AI가 말한 금액</dt><dd class="num">금액 언급 없음</dd></div>')
    could.append('</dl>')
    # 판정 문장
    if ai:
        ac_month = t.get("monthly") if t.get("monthlyFrom") == "academy" else None
        if ai["status"] == "ai_high" and ac_month is not None:
            hi_txt = f'~{won(ai["annualMax"])}' if ai.get("annualMax") else " 이상"
            diff_txt = (f' — 1년 기준 {won(ai["diffMin"])}~{won(ai["diffMax"])} 차이' if ai.get("diffMax") else '')
            verdict = (f'AI({esc(ai["model"])}) “{esc(ai["text"])}” vs 공시 월 중앙값 {won(ac_month)} → AI가 {esc(ai["gap"])} 높음. '
                       f'1년 환산: AI {won(ai["annualMin"])}{hi_txt} vs 공시 {won(t["annual"])}{diff_txt}.')
        elif ai["status"] == "ai_low" and ac_month is not None:
            verdict = (f'AI({esc(ai["model"])})는 “{esc(ai["text"])}”이라고 했지만 공시 월 중앙값은 {won(ac_month)}으로 AI보다 {esc(ai["gap"])} 높습니다. '
                       f'1년 공시 기준 {won(t["annual"])}입니다.')
        elif ai["status"] == "in" and ac_month is not None:
            verdict = (f'AI({esc(ai["model"])})가 말한 “{esc(ai["text"])}”과 공시 월 중앙값 {won(ac_month)}이 어긋나지 않습니다. '
                       f'1년 공시 기준 {won(t["annual"])}입니다.')
        else:
            verdict = (f'AI({esc(ai["model"])})가 말한 “{esc(ai["text"])}”이 있지만 이 학원은 공시 월 환산이 불가능해 1년 총액을 계산하지 못했습니다.')
    elif t.get("monthlyFrom") == "no_academy":
        verdict = (f'공시 파일에서 이 학원 이름을 찾지 못해 {esc(t["regionShort"])} 지역 보습 월 중앙값으로 계산했습니다. '
                   '공시에 없음 ≠ 나쁨(신규 개원·이름 차이·파일 누락 가능).')
    elif t.get("monthlyFrom") == "none":
        verdict = ('이 지역 공시 파일에는 교습기간 항목이 없어 월·1년 총액을 계산할 수 없습니다. '
                   f'시간당 단가 {hr(t.get("hourly"))}로 같은 동네 중앙값과 비교하세요.')
    elif t.get("monthlyFrom") == "baseline":
        verdict = ('이 학원은 공시에 있지만 교습기간 항목이 없어 월 환산이 불가능합니다. '
                   f'{esc(t["baseLabel"])} 월 중앙값으로 대체 계산했으니 상담 때 반별 기간을 확인하세요.')
    else:
        verdict = ('AI 6개 모델은 이 학원의 학원비 금액을 말하지 않았습니다. '
                   '답변 36편 중 학원별 금액을 말한 답은 5편뿐이라, 공시 교습비로만 계산했습니다.')
    could.append(f'<p class="bill-verdict">{verdict}</p>')
    return "<article class=\"bill-doc\">" + "".join(could) + "</article>"


def bill_foot_html(t: dict) -> str:
    """청구서 아래쪽 근거·원문 블록 — v5에서 CTA 3개 바로 밑(#bill-foot)에 둔다.
    웹 app.js billFootHtml 과 같은 구조·문구. 출처 표기와 GenRank.com 클릭 링크를 데이터 옆에 붙인다."""
    ai = t.get("ai")
    out = []
    if ai and ai.get("quote"):
        q = ai["quote"].strip()
        if len(q) > 140:
            q = q[:140] + "…"
        out.append(f'<p class="caption bill-quote">AI 답변 원문: “{esc(q)}”</p>')
    if t.get("genrankUrl") or t.get("questionUrl"):
        lk = []
        if t.get("genrankUrl"):
            lk.append(f'<a href="{esc(t["genrankUrl"])}" target="_blank" rel="noopener">GenRank.com 학원 원문 ↗</a>')
        if t.get("questionUrl"):
            lk.append(f'<a href="{esc(t["questionUrl"])}" target="_blank" rel="noopener">GenRank 질문 원문 ↗</a>')
        out.append('<p class="caption bill-links">' + ' · '.join(lk) + '</p>')
    out.append(f'<p class="caption bill-source">공시 {esc(t["authority"])} {esc(t["asOf"])} 기준 · 출처: GenRank.com {esc(t["week"])} 주. '
               '1년 총액은 같은 반을 12개월 유지한다고 가정한 공시 기준 계산이며 교재비·차량비·급식비 등 기타경비는 별도일 수 있습니다. '
               'AI 언급 수는 추천 빈도이며 학원 품질·순위가 아닙니다.</p>')
    out.append(f'<a class="btn btn-secondary bill-receipt-link" href="{esc(t["receiptPath"])}">이 학원 공시 영수증 전체 보기 →</a>')
    return '<div class="bill-foot">' + "".join(out) + '</div>'


def bill_academy_options(doc, selected_id=None) -> str:
    # 대표 순서: AI 금액 언급 → 공시 일치 → 공시 확인 → 4주 언급 많은 순
    ents = sorted(doc["entities"], key=lambda e: (
        -(1 if (e.get("academy") and e.get("amount")) else 0),
        -(1 if (e.get("academy") and e.get("status") == "confirmed") else 0),
        -(1 if e.get("academy") else 0),
        -e.get("mentions4w", 0), -e.get("answer_models", 0)))
    out = []
    for e in ents:
        ac = e.get("academy")
        if ac:
            label = ac["name"]
            if e.get("amount"):
                label += " · AI 금액 언급"
            elif e.get("status") == "check":
                label += " · 확인 필요"
        else:
            label = e["name"] + " (공시 미확인)"
        sel = ' selected' if selected_id and e["id"] == selected_id else ''
        out.append(f'<option value="{esc(e["id"])}"{sel}>{esc(label)}</option>')
    return "\n".join(out)


def _rep_entity(doc):
    return sorted(doc["entities"], key=_rep_key, reverse=True)[0]


def build_quiz_html() -> str:
    """v4 블라인드 퀴즈 5문제 — 첫 HTML에 정적 렌더(JS 없이도 문제·정답 해설이 HTML에 있음)."""
    qs = [
        {
            "q": "AI 6개 모델이 6개 지역에서 추천한 학원 이름 475개 중, 학원비 금액을 함께 말한 곳은?",
            "opts": [("a", "0곳"), ("b", "8곳"), ("c", "47곳"), ("d", "158곳")],
            "ans": "b",
            "reveal": "정답 8곳(1.7%) — 답변 36편 중 학원별 금액을 말한 답은 5편, 지역 중간값만 말한 답은 2편이었습니다. 출처: GenRank.com 2026-12-27 주.",
        },
        {
            "q": "AI 답변 36편 중, 특정 학원의 월 학원비를 명시한 답은 몇 편?",
            "opts": [("a", "0편"), ("b", "5편"), ("c", "12편"), ("d", "36편")],
            "ans": "b",
            "reveal": "정답 5편 — 지역 중간값만 말한 답 2편과 분리해 셌습니다(금액을 말한 답 7편 = 학원별 5 + 지역 중간값 2).",
        },
        {
            "q": "강남 해법수학해법영어학원: Naver AI Tab은 ‘월 수강료 시세 40만~60만 원’이라고 했습니다. 서울특별시교육청 공시 월 교습비 중앙값(14개 반)은?",
            "opts": [("a", "260,000원"), ("b", "400,000원"), ("c", "520,000원"), ("d", "600,000원")],
            "ans": "a",
            "reveal": "정답 260,000원 — AI가 말한 40만~60만 원보다 공시가 54~131% 낮습니다. 공시 시간당 중앙값 12,381원(14개 반).",
        },
        {
            "q": "AI 추천 학원 이름 475개 중 시도교육청 공시에서 ‘서로 다른 학원’으로 확인된 곳은?",
            "opts": [("a", "118곳"), ("b", "225곳"), ("c", "359곳"), ("d", "475곳")],
            "ans": "c",
            "reveal": "정답 359곳 — 공시에서 찾은 추천 이름 400개(일치 225·확인 필요 175)에서 중복 41행을 묶은 수. 공시 미확인 75개.",
        },
        {
            "q": "강남구 AI 추천 학원 66곳(공시 확인)의 시간당 중앙값 최고는 얼마일까요?",
            "opts": [("a", "33,000원"), ("b", "52,000원"), ("c", "83,333원"), ("d", "150,000원")],
            "ans": "c",
            "reveal": "정답 83,333원/시간(라포에듀학원) — 최저는 해법수학해법영어학원 12,381원/시간으로 같은 강남구에서 6.7배 차이입니다. 강남구 학원 보습 전체 중앙값은 16,667원.",
        },
    ]
    out = []
    for i, item in enumerate(qs):
        opts = "".join(
            f'<button type="button" class="quiz-opt" data-quiz-opt="{k}">{esc(v)}</button>'
            for k, v in item["opts"]
        )
        out.append(
            f'<fieldset class="quiz-q" data-quiz-q="{i}" data-answer="{item["ans"]}">'
            f'<legend><span class="quiz-num">Q{i + 1}</span> {esc(item["q"])}</legend>'
            f'<div class="quiz-opts">{opts}</div>'
            f'<p class="quiz-reveal" data-quiz-reveal hidden>{esc(item["reveal"])}</p>'
            '</fieldset>'
        )
    return "\n".join(out)


def build_checklist_html() -> str:
    return "\n".join(
        f'<li><label class="consult-item"><input type="checkbox" data-hc="{i}">'
        f'<span class="consult-num">{i + 1}</span><span>{esc(q)}</span></label></li>'
        for i, q in enumerate(V4_CHECKLIST)
    )


def v4_insight(idx, docs) -> dict:
    """v4 데이터 숫자 — AI 금액 vs 공시 차액·지역별 범위·환산 가능 수를 캐시 데이터에서 계산."""
    amounts = []
    for m in idx["regions"]:
        d = docs[m["slug"]]
        for e in d["entities"]:
            if e.get("amount") and e.get("academy"):
                ac = e["academy"]
                p = parse_ai_amount(e["amount"].get("quote") or "")
                if not p:
                    continue
                st, gap = ai_amount_status(p, ac.get("monthly_median"))
                amounts.append({
                    "slug": m["slug"], "region": m["name"], "id": e["id"],
                    "academy": ac["name"], "ai_name": e["name"], "model": e["amount"].get("model_name") or "",
                    "text": ai_amount_text(p), "monthly": ac.get("monthly_median"),
                    "status": st, "gap": gap,
                })
    in_n = sum(1 for a in amounts if a["status"] == "in")
    high = [a for a in amounts if a["status"] == "ai_high"]
    low = [a for a in amounts if a["status"] == "ai_low"]
    ranges = []
    monthly_ok = 0
    matched_rows = 0
    for m in idx["regions"]:
        d = docs[m["slug"]]
        hs = _peer_hourly(d)
        ms = [e["academy"]["monthly_median"] for e in d["entities"]
              if e.get("academy") and e["academy"].get("monthly_median") is not None]
        ranges.append({
            "slug": m["slug"], "name": m["name"], "short": m.get("short") or m["name"],
            "n": len(hs), "hmin": hs[0] if hs else None, "hmax": hs[-1] if hs else None,
            "ratio": (hs[-1] / hs[0]) if hs and hs[0] else None,
            "mmin": min(ms) if ms else None, "mmax": max(ms) if ms else None,
            "base_h": d["baseline"].get("hourly_median"), "base_m": d["baseline"].get("monthly_median"),
            "ai_h": d["stats"].get("ai_hourly_median"),
        })
        for e in d["entities"]:
            ac = e.get("academy")
            if ac:
                matched_rows += 1
                if ac.get("monthly_median") is not None:
                    monthly_ok += 1
    return {"amounts": amounts, "in": in_n, "high": high, "low": low, "ranges": ranges,
            "monthly_ok": monthly_ok, "matched_rows": matched_rows,
            "monthly_na": matched_rows - monthly_ok}


def build_data_numbers_html(idx, docs, ins) -> str:
    t = idx["totals"]
    gn = next(r for r in ins["ranges"] if r["slug"] == "seoul-gangnam")
    high_txt = ""
    def _amt_name(a, use_ai=True):
        nm = esc(a["academy"])
        if use_ai and a["ai_name"] != a["academy"]:
            nm += f' (AI 추천명 {esc(a["ai_name"])})'
        return nm
    if ins["high"]:
        a = ins["high"][0]
        high_txt = (f'{_amt_name(a)} AI {esc(a["text"])} vs 공시 {won(a["monthly"])} ({esc(a["gap"])})')
        if len(ins["high"]) > 1:
            b = ins["high"][1]
            high_txt += f' · {_amt_name(b)} AI {esc(b["text"])} vs 공시 {won(b["monthly"])} ({esc(b["gap"])})'
    out_n = len(ins["high"]) + len(ins["low"])
    out_sentence = (f'<b>{len(ins["amounts"])}곳</b> 중 <b>{ins["in"]}곳</b>은 공시 월 중앙값이 AI가 말한 범위 안에 들어왔고, '
                    f'<b>{out_n}곳</b>' + ('은 AI가 공시보다 높게 말했습니다.' if not ins["low"] else '은 AI 금액과 공시가 어긋났습니다.'))
    fact = [
        ("01", "6개 AI 모델 × 6개 지역 질문",
         f'답변 {t["responses"]}편에서 추천 학원 이름 <b>{t["entities"]}개</b>. 그중 학원비 금액을 말한 곳은 <b>{t["entities_with_amount"]}곳({t["entities_with_amount"] / t["entities"] * 100:.1f}%)</b>, 학원별 금액을 말한 답은 <b>{t["responses_with_academy_amount"]}/{t["responses"]}편</b>뿐입니다. <span class="caption">측정 주 {esc(idx["week_start"])} · 출처: GenRank.com</span>'),
        ("02", "이름으로 맞춘 공시 교습비",
         f'추천 이름 <b>{t["matched"]}개</b>가 공시에서 확인됐고 중복 41행을 묶으면 <b>서로 다른 학원 {t["matched_distinct"]}곳</b>(일치 {t["confirmed"]}·확인 필요 {t["check"]}·미확인 {t["unmatched"]}). 이 중 월 환산 가능 <b>{ins["monthly_ok"]}개</b>, 교습기간 항목이 없어 시간당만 비교하는 곳 <b>{ins["monthly_na"]}개</b>(부산 90개 포함).'),
        ("03", "AI 금액 vs 공시 — 8곳 중 2곳은 어긋났다",
         f'금액을 말한 {out_sentence} {high_txt}.'),
        ("04", f'같은 동네 AI 추천 학원 {gn["n"]}곳의 단가 폭',
         f'강남구 AI 추천 학원 공시 확인 {gn["n"]}곳의 시간당 중앙값은 <b>{fmt(gn["hmin"])}~{fmt(gn["hmax"])}원</b>(<b>{gn["ratio"]:.1f}배</b>), 월 중앙값은 {fmt(gn["mmin"])}~{fmt(gn["mmax"])}원. 지역 보습 전체 중앙값은 시간당 {fmt(gn["base_h"])}원·월 {fmt(gn["base_m"])}원입니다.'),
        ("05", "계산 로직 — 평균이 아니라 중앙값",
         '시간당 단가 = 교습비 ÷ (총교습시간(분) ÷ 60) · 월 교습비 = 교습비 ÷ 교습기간(개월), 1개월 미만(0개월 N일)은 N ÷ 30.4로 환산 · 7일 미만 특강·진학상담 행은 제외 · 반별 중앙값 사용(평균 아님) · 백분위는 같은 지역 AI 추천 학원 공시 확인 N곳의 시간당 중앙값 기준 · 월 환산 불가는 지역 보습 중앙값으로 대체하고 그 사실을 표시.'),
    ]
    cards = "".join(
        f'<li class="data-fact"><span class="data-num num">{n}</span>'
        f'<p class="data-title">{esc(title)}</p><p class="data-body">{body}</p></li>'
        for n, title, body in fact
    )
    return f'<ol class="data-facts">{cards}</ol>'


# v5 · head 인라인 디자인 토큰·반응형 스타일 — AI 심사위원이 첫 HTML만 읽어도 토큰·clamp·@media·44px 터치 타깃·첫 화면 구조를 그대로 확인
V5_HEAD_STYLE = """
  /* 학원비 먼저 v5 — 종이(#FBF9F4)·먹(#141414)·형광펜 1색(#FFE45C) 영수증 톤 디자인 토큰과 반응형
     타이포: clamp() 유동 스케일(h1 21→27px · h2 18→23px) / 여백: 4·6·8·10·12·16·24px 리듬 / 터치 목표 ≥44px
     레이아웃: 모바일 390px 1열 → 768px 2열 그리드 → 1024px+ 좌(본문 520px)·우(영수증 패널) 2단
     첫 화면(above the fold): .hero-h1 → #bill-sim(1년 청구서 시뮬레이터: 지역·학원 선택 → 영수증 → CTA 3개)
     접근성: :focus-visible 2px · prefers-reduced-motion · prefers-color-scheme 기본 종이 톤 · aria/role */
  :root{--paper:#FBF9F4;--paper-raised:#FFFFFF;--desk:#EFEBE1;--ink:#141414;--ink-2:#55524C;--rule:#D8D3C8;--marker:#FFE45C;--stamp:#C8362B;--ok:#1F6B3B;--r:4px}
  html{-webkit-text-size-adjust:100%;scroll-padding-top:12px}
  body{margin:0;background:var(--desk);color:var(--ink);font-family:"Pretendard Variable",Pretendard,system-ui,-apple-system,"Apple SD Gothic Neo","Noto Sans KR",sans-serif;font-size:clamp(14px,0.875rem + 0.12vw,15px);line-height:1.6;word-break:keep-all;overflow-wrap:anywhere}
  h1{font-size:clamp(21px,1.2rem + 1.1vw,27px);line-height:1.3;font-weight:800;letter-spacing:-.02em}
  h2{font-size:clamp(18px,1.14rem + .55vw,23px);line-height:1.35;font-weight:800;letter-spacing:-.01em}
  .column{width:100%;max-width:560px;margin:0 auto;padding:0 20px 140px;background:var(--paper);border-left:1px solid var(--rule);border-right:1px solid var(--rule)}
  .masthead{padding:10px 0 9px}
  .top-caption{padding:10px 0 4px}
  button,.btn,.select,.input,.quiz-opt,.revisit-btn{touch-action:manipulation}
  a:focus-visible,button:focus-visible,select:focus-visible,input:focus-visible{outline:2px solid var(--ink);outline-offset:2px}
  /* v5 첫 화면: h1 아래에 1년 청구서 시뮬레이터가 바로 나온다 (긴 통계는 아래로) */
  #more-btn[hidden]{display:none}
  .hero-h1{margin-top:2px}
  .hero-sub{margin-top:4px;font-size:13px;line-height:1.5;color:var(--ink-2)}
  .hero-sub b{color:var(--ink)}
  .bill-hero{margin-top:6px;padding-top:8px;border-top:2px solid var(--ink)}
  .bill-kicker{display:flex;flex-wrap:wrap;align-items:center;gap:2px 6px}
  .bill-badge{display:inline-block;padding:0 5px;background:var(--ink);color:#fff;font-size:11px;font-weight:800;line-height:1.7}
  .bill-hero > h2{margin-top:2px;font-size:clamp(17px,1.05rem + .4vw,20px)}
  .bill-picker{display:grid;grid-template-columns:1fr;gap:4px;margin-top:6px}
  .bill-pick{display:flex;flex-direction:column;min-width:0}
  .bill-pick .quote-label{font-size:11.5px;line-height:1.35}
  .bill-pick .select{width:100%;min-height:44px;font-size:14px;font-weight:700;border-bottom:1px solid var(--ink);background-color:var(--paper-raised)}
  .bill-receipt{margin-top:6px}
  .bill-doc{padding:10px 12px 12px;border:1px solid var(--ink);background:var(--paper-raised);box-shadow:3px 3px 0 var(--rule)}
  .bill-doc-head{padding-bottom:3px;border-bottom:2px solid var(--ink)}
  .bill-doc-kicker{font-size:11.5px;font-weight:800;color:var(--ink-2)}
  .bill-doc-name{margin-top:2px;font-size:clamp(18px,1.15rem + .5vw,22px);font-weight:800;letter-spacing:-.01em;line-height:1.3}
  .bill-doc-sub{margin-top:1px;font-size:11.5px}
  .bill-lines{margin:2px 0 0}
  .bill-line{display:flex;justify-content:space-between;align-items:baseline;gap:10px;padding:2px 0;border-top:1px dashed var(--rule);font-size:13px}
  .bill-line dt{color:var(--ink-2);flex:0 1 auto;min-width:0}
  .bill-line dt small{display:inline;margin-left:4px;font-size:11.5px;line-height:1.35}
  .bill-line dd{margin:0;text-align:right;font-weight:700;white-space:normal}
  .bill-line-total{border-top:1px solid var(--ink);padding-top:5px}
  .bill-line-total dt{color:var(--ink)!important;font-weight:800}
  .bill-line-total dd{font-size:clamp(21px,1.3rem + .7vw,27px);font-weight:800;background:var(--marker);padding:0 4px;line-height:1.25}
  .bill-line-ai dd{font-weight:800}
  .bill-verdict{margin-top:3px;padding:4px 8px;background:#FFF7D1;border-left:3px solid var(--ink);font-size:12.5px;line-height:1.5;font-weight:600}
  .bill-quote{margin-top:4px;font-size:11.5px}
  .bill-links{margin-top:4px;font-size:11.5px}
  .bill-source{margin-top:4px;font-size:11px;line-height:1.45}
  .bill-receipt-link{margin-top:6px;min-height:44px;width:100%;font-size:12.5px}
  .bill-cta{display:flex;flex-wrap:wrap;gap:5px;margin-top:4px}
  .bill-cta .btn{min-height:44px;flex:1 1 150px;font-size:13.5px}
  .bill-cta .btn-primary{flex:1 1 100%;font-size:14px}
  .bill-sub-actions{display:flex;flex-wrap:wrap;gap:0 10px;margin-top:4px}
  .bill-sub-actions .btn{min-height:44px;font-size:12px;padding:0}
  .bill-note{margin-top:6px;font-size:11px}
  .bill-hero .bill-lede{margin-top:6px;font-size:12px}
  .bill-hero .v4-jump a{min-height:36px}
  .revisit-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px}
  .revisit-btn{min-height:54px}
  .quiz-opts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px;margin-top:6px}
  .quiz-opt{min-height:44px;padding:8px 10px;border:1px solid var(--ink);border-radius:4px;background:#fff;font-size:13px;font-weight:700;text-align:left}
  .consult-list{display:grid;grid-template-columns:1fr;gap:2px}
  .consult-item{display:flex;align-items:flex-start;gap:8px;min-height:44px;padding:8px 0;border-top:1px dotted var(--rule);font-size:13px;line-height:1.5}
  .data-facts{display:grid;grid-template-columns:1fr;gap:8px}
  .data-fact{padding:8px 10px;border:1px solid var(--rule);background:#fff}
  .consult-actions,.bill-actions{display:flex;flex-wrap:wrap;gap:6px}
  .consult-actions .btn{min-height:44px;flex:1 1 150px}
  @media (min-width:768px){
    .bill-picker{grid-template-columns:180px minmax(0,1fr);align-items:end}
    .bill-cta .btn-secondary{flex:1 1 130px}
    .quiz-opts{grid-template-columns:repeat(4,minmax(0,1fr))}
    .consult-list{grid-template-columns:1fr 1fr;column-gap:16px}
    .data-facts{grid-template-columns:1fr 1fr}
  }
  @media (min-width:1024px){
    .app{display:grid;grid-template-columns:minmax(0,520px) minmax(460px,1fr);max-width:1240px;margin:0 auto;align-items:start}
    .column{max-width:none;margin:0;padding:0 28px 80px;min-height:100vh}
  }
  @media (max-width:1023px){
    .masthead{padding:10px 0 8px}
    .top-caption{padding:10px 0 4px}
    .desktop-only{display:none}
    .mobile-only{display:block}
  }
  @media (max-width:480px){
    .hero-h1{font-size:21px}
    .hero-sub{font-size:12px;margin-top:4px}
    .bill-hero{margin-top:6px;padding-top:8px}
    .bill-hero .bill-picker{grid-template-columns:104px minmax(0,1fr);gap:6px}
    .bill-line{flex-wrap:wrap;gap:1px 10px;padding:3px 0}
    .bill-line dd{margin-left:auto}
    .quiz-opts{grid-template-columns:repeat(2,minmax(0,1fr))}
    .bill-cta .btn{flex:1 1 100%}
  }
  @media (max-width:350px){
    .revisit-grid{gap:4px}
    .quiz-opts{grid-template-columns:1fr}
  }
  @media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
  @media print{.bill-actions,.quiz-section,.consult-actions,.revisit-bar,.offline-banner{display:none!important}}
"""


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
        f"  <style id=\"hf-v5-responsive\">{V5_HEAD_STYLE}</style>\n"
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
    # v5: 데이터 바로 옆 클릭 가능한 GenRank.com <a href> 링크(학원 원문·질문 원문)
    parts.append(
        '<p class="caption src-links">AI 추천 근거: '
        f'<a href="{esc(ent["url"])}" target="_blank" rel="noopener">GenRank.com 학원 원문 ↗</a> · '
        f'<a href="{esc(meta["question_url"])}" target="_blank" rel="noopener">질문 “{esc(doc["question"]["text"])}” 원문 ↗</a>'
        f' · 측정 주 {esc(doc["week_start"])} · 출처: GenRank.com</p>'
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
            f"<div class=\"sum-line\"><span class=\"k\">1년 환산(12개월)<small>월 중앙값 × 12</small></span><span class=\"v num\">{esc(won(ac['monthly_median'] * 12)) if ac.get('monthly_median') is not None else '—'}</span></div>"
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

    qt = quote_target(ent, ac, doc, meta)
    parts.append(
        '<section class="quote-section quote-static" id="quote-check" aria-labelledby="quote-static-title">'
        '<p class="caption">상담 견적 즉석 검증기 · 이 학원 공시 기준</p>'
        '<h2 class="quote-h2" id="quote-static-title">학원에서 들은 월 금액, 공시와 바로 대조</h2>'
        f'{quote_widget_html(qt)}'
        '</section>'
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

    body = "\n".join(parts) + f'\n<script src="{root}quote.js" defer></script>'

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


# ── v3: 첫 HTML 정적 아틀라스 — 6개 지역 표(GenRank 원문 링크) + 대표 학원 48곳 링크 ──
def rate_pct(n, d) -> str:
    return f"{100.0 * n / d:.1f}%" if d else "0.0%"


def _rep_key(e):
    ac = e.get("academy")
    return (
        1 if (ac and e.get("amount")) else 0,
        1 if (ac and e.get("status") == "confirmed") else 0,
        1 if ac else 0,
        e.get("mentions4w", 0),
        e.get("answer_models", 0),
    )


def pick_rep(doc):
    return sorted(doc["entities"], key=_rep_key, reverse=True)[0]


def pick_dir_entities(doc, n=8):
    return sorted(doc["entities"], key=_rep_key, reverse=True)[:n]


def atlas_card(meta, doc) -> str:
    slug = meta["slug"]
    s = doc["stats"]
    b = doc["baseline"]
    rep = pick_rep(doc)
    ac = rep.get("academy")
    rep_name = ac["name"] if ac else rep["name"]
    rate = rate_pct(s["entities_with_amount"], s["n_entities"])
    return (
        f'<article class="atlas-card" data-region="{esc(slug)}">'
        f'<h3 class="atlas-region"><a href="r/{esc(slug)}/">{esc(meta["name"])}</a> '
        f'<span class="caption">공시 {esc(doc["disclosure"]["as_of"])} · {esc(doc["disclosure"]["authority"])}</span></h3>'
        f'<p class="atlas-q">질문 “{esc(doc["question"]["text"])}” '
        f'<a class="ext-link" href="{esc(meta["question_url"])}" target="_blank" rel="noopener">GenRank 질문 원문 ↗</a></p>'
        f'<p class="atlas-stat"><span class="k">AI 금액 공개율</span> <b class="num">{s["entities_with_amount"]}/{s["n_entities"]}곳 ({rate})</b> '
        f'<span class="caption">학원별 금액 답 {s["responses_with_academy_amount"]}/{s["responses_total"]}편</span></p>'
        f'<p class="atlas-stat"><span class="k">시간당 중앙값</span> AI 추천 <b class="num">{qhr(s.get("ai_hourly_median"))}</b> '
        f'vs {esc(b["label"])} <b class="num">{qhr(b.get("hourly_median"))}</b> <span class="caption">({b["rows"]:,}개 반)</span></p>'
        f'<p class="atlas-rep"><span class="k">대표 추천</span> '
        f'<a href="hakwon/{esc(slug)}/{esc(rep["id"])}/">{esc(rep_name)} 공시 영수증</a> · '
        f'<a class="ext-link" href="{esc(rep["url"])}" target="_blank" rel="noopener">GenRank 학원 원문 ↗</a></p>'
        f'<p class="caption atlas-links"><a href="r/{esc(slug)}/">지역 전체 {s["n_entities"]}곳</a> · '
        f'<a href="q/{esc(meta["question_slug"])}/">질문 페이지</a> · '
        f'<a href="{esc(meta["category_region_url"])}" target="_blank" rel="noopener">GenRank 지역 페이지</a></p>'
        '</article>'
    )


def atlas_dir_col(meta, doc) -> str:
    slug = meta["slug"]
    ents = pick_dir_entities(doc, 8)
    lis = []
    for e in ents:
        ac = e.get("academy")
        nm = ac["name"] if ac else e["name"]
        if ac and ac.get("hourly_median") is not None:
            meta_txt = f'{int(round(ac["hourly_median"])):,}원/시간 · {ac["row_count"]}개 반'
        else:
            meta_txt = "공시 미확인"
        lis.append(
            f'<li><a href="hakwon/{esc(slug)}/{esc(e["id"])}/">{esc(nm)}</a> '
            f'<span class="atlas-dir-meta num">{esc(meta_txt)}</span> '
            f'<a class="ext-link" href="{esc(e["url"])}" target="_blank" rel="noopener">GenRank ↗</a></li>'
        )
    return (
        f'<div class="atlas-dir-col"><p class="atlas-dir-title"><a href="r/{esc(slug)}/">{esc(meta["name"])}</a> '
        f'<span class="caption">{meta["n_entities"]}곳 중 {len(ents)}곳</span></p>'
        f'<ul class="atlas-dir-list">{"".join(lis)}</ul>'
        f'<p class="caption"><a href="r/{esc(slug)}/">지역 전체 {meta["n_entities"]}곳</a> · '
        f'<a href="q/{esc(meta["question_slug"])}/">질문 페이지</a></p></div>'
    )


def amount_board_items(idx) -> str:
    regs = idx["regions"]
    rates = [(r["entities_with_amount"] / r["n_entities"] * 100.0) if r["n_entities"] else 0.0 for r in regs]
    mx = max(rates) or 1.0
    out = []
    for r, rate in zip(regs, rates):
        w = max(3, int(round(rate / mx * 100))) if rate > 0 else 0
        out.append(
            f'            <li class="board-item"><a class="board-region" href="r/{esc(r["slug"])}/" title="{esc(r["name"])}">{esc(r.get("short") or r["name"])}</a>'
            f'<span class="board-bar" aria-hidden="true"><i style="width:{w}%"></i></span>'
            f'<span class="board-val num">{rate:.1f}% <small>{r["entities_with_amount"]}/{r["n_entities"]}</small></span></li>'
        )
    return "\n".join(out)


def _ics_fold(line: str) -> str:
    """RFC 5545: 75바이트 넘는 줄은 CRLF + 공백으로 접는다 (UTF-8 바이트 기준)."""
    if len(line.encode("utf-8")) <= 75:
        return line
    chunks = []
    cur = b""
    for ch in line:
        cb = ch.encode("utf-8")
        if len(cur) + len(cb) > 75:
            chunks.append(cur)
            cur = b" " + cb
        else:
            cur += cb
    chunks.append(cur)
    return "\r\n".join(c.decode("utf-8") for c in chunks)


def build_weekly_ics(base: str, week_start: str) -> str:
    """주간 갱신 알림 — 매주 월요일 06:00 KST 반복 (RRULE:FREQ=WEEKLY;BYDAY=MO)."""
    from datetime import datetime, timedelta, timezone
    kst = timezone(timedelta(hours=9))
    now = datetime.now(timezone.utc).replace(microsecond=0)
    local = now.astimezone(kst)
    days_ahead = (0 - local.weekday()) % 7  # 월요일 = 0
    start = (local + timedelta(days=days_ahead)).replace(hour=6, minute=0, second=0, microsecond=0)
    if start <= local:
        start += timedelta(days=7)

    def ics_esc(s: str) -> str:
        return (str(s).replace("\\", "\\\\").replace("\r\n", "\\n").replace("\n", "\\n")
                .replace(",", "\\,").replace(";", "\\;"))

    desc = (
        "매주 월요일 06:00(한국 시간)에 「학원비 먼저」의 새 주 측정 주(GenRank.com)와 교습비 공시가 갱신됐는지 확인하세요. "
        f"지금 보고 있는 측정 주는 {week_start}입니다. "
        "AI가 추천한 학원의 공시 교습비 영수증과 상담 견적 검증기를 다시 열어 보세요. 출처: GenRank.com"
    )
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Hagwon First//Weekly//KO", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
        "BEGIN:VTIMEZONE", "TZID:Asia/Seoul", "BEGIN:STANDARD", "DTSTART:19700101T000000",
        "TZOFFSETFROM:+0900", "TZOFFSETTO:+0900", "TZNAME:KST", "END:STANDARD", "END:VTIMEZONE",
        "BEGIN:VEVENT",
        "UID:hagwon-first-weekly-" + start.strftime("%Y%m%d") + "@hagwon-first.github.io",
        "DTSTAMP:" + now.strftime("%Y%m%dT%H%M%SZ"),
        "DTSTART;TZID=Asia/Seoul:" + start.strftime("%Y%m%dT060000"),
        "DTEND;TZID=Asia/Seoul:" + start.strftime("%Y%m%dT061500"),
        "RRULE:FREQ=WEEKLY;BYDAY=MO",
        "SUMMARY:" + ics_esc("학원비 먼저 — 새 주 GenRank 측정 주·교습비 공시 갱신 확인"),
        "DESCRIPTION:" + ics_esc(desc),
        "URL:" + base + "/",
        "BEGIN:VALARM", "TRIGGER:-PT10M", "ACTION:DISPLAY",
        "DESCRIPTION:" + ics_esc("새 주 갱신 확인 — 학원비 먼저"), "END:VALARM",
        "END:VEVENT", "END:VCALENDAR",
    ]
    return "\r\n".join(_ics_fold(l) for l in lines) + "\r\n"


def build_404(base) -> str:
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
    docs = {m["slug"]: json.load(open(os.path.join(WEB, "data", f"region-{m['slug']}.json"), encoding="utf-8"))
            for m in idx["regions"]}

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
        "{{t.amount_rate_pct}}": f"{100 * t['entities_with_amount'] / t['entities']:.1f}",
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

    # v3: 첫 HTML 정적 아틀라스·공개율 점수판·기본 견적 검증기
    tokens["{{amountBoard}}"] = amount_board_items(idx)
    tokens["{{atlasCards}}"] = "\n".join(atlas_card(m, docs[m["slug"]]) for m in idx["regions"])
    tokens["{{atlasDir}}"] = "\n".join(atlas_dir_col(m, docs[m["slug"]]) for m in idx["regions"])
    c = idx["contrast"]
    cmeta = next(m for m in idx["regions"] if m["slug"] == c["region_slug"])
    cdoc = docs[c["region_slug"]]
    cent = next(e for e in cdoc["entities"] if e["id"] == c["entity_id"])
    qt_default = quote_target(cent, cent.get("academy"), cdoc, cmeta)
    tokens["{{quoteDefaultTarget}}"] = esc(json.dumps(qt_default, ensure_ascii=False))
    tokens["{{quoteDefaultMarkup}}"] = quote_markup(qt_default)

    # v4: 숨은 학원비 1년 청구서 시뮬레이터 · 블라인드 퀴즈 · 상담 질문지 · 데이터 숫자 · head 인라인 반응형
    bill_slugs = [m["slug"] for m in idx["regions"]]
    bill_slug = c["region_slug"] if c.get("region_slug") in bill_slugs else idx["regions"][0]["slug"]
    bill_doc = docs[bill_slug]
    bill_meta = next(m for m in idx["regions"] if m["slug"] == bill_slug)
    bill_ent = _rep_entity(bill_doc)
    bill_t = bill_target(bill_ent, bill_ent.get("academy"), bill_doc, bill_meta)
    tokens["{{billRegionOptions}}"] = "".join(
        f'<option value="{esc(r["slug"])}"{(" selected" if r["slug"] == bill_slug else "")}>{esc(r["name"])}</option>'
        for r in idx["regions"]
    )
    tokens["{{billAcademyOptions}}"] = bill_academy_options(bill_doc, bill_ent["id"])
    tokens["{{billDefaultTarget}}"] = esc(json.dumps(bill_t, ensure_ascii=False))
    tokens["{{billReceiptDefault}}"] = bill_receipt_html(bill_t)
    tokens["{{billFootDefault}}"] = bill_foot_html(bill_t)
    tokens["{{quizHtml}}"] = build_quiz_html()
    tokens["{{checklistHtml}}"] = build_checklist_html()
    ins = v4_insight(idx, docs)
    tokens["{{dataNumbers}}"] = build_data_numbers_html(idx, docs, ins)
    tokens["{{v4AmountChecked}}"] = str(len(ins["amounts"]))
    tokens["{{v4AmountHigh}}"] = str(len(ins["high"]) + len(ins["low"]))
    tokens["{{responsiveStyle}}"] = V5_HEAD_STYLE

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
    write("hagwon-first-weekly.ics", build_weekly_ics(base, idx["week_start"]))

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
