#!/usr/bin/env python3
"""GenRank 「학원비 먼저」 정적 웹앱 데이터 빌더 v2 (빌드 타임 전용, 네트워크 없음).

입력
  - data/raw/*                 시도교육청 학원·교습소 교습비 공시 원본 (경남 제외)
  - data/genrank/*_2026-12-27.json  GenRank API v2 응답 캐시 (측정 주 2026-12-27, 키 없음)

출력
  - web/data/index.json              지역 목록·전체 실측 수치·출처·대표 대비 영수증
  - web/data/region-<slug>.json      지역별 AI 추천 학원 + 공시 영수증 + 모델별 언급

v2 수정 (자체점검 지적)
  - byModel[].amount_in_answer: 답변(응답) 단위 → 학원(엔티티)·모델 단위.
  - 답변 금액 분리: 학원별 금액을 말한 답 vs 지역 중간값만 말한 답.
  - 0개월 N일 교습기간 → N/30.4개월 환산, '교습기간 없음' vs '1개월 미만 환산' 구분.
  - 매칭 v2(지점 토큰·업종 일치·브랜드 형제) 결과 반영, 중복 매핑(같은 공시 학원) 계수.
  - 공시 반 정렬: 교습시간(분) 내림차순 우선.
  - '점수' → '이름 일치도(match_score)'로 의미 명확화.

원칙
  - API 키를 읽지도 쓰지도 않는다. 산출 JSON 어디에도 키가 들어가지 않는다.
  - 경상남도(제4유형: 상업적 이용금지·변경금지) 공시 데이터는 넣지 않는다.
  - AI 언급 수는 추천 빈도이며 학원 품질·순위가 아니다.
"""
from __future__ import annotations

import datetime
import glob
import json
import os
import re
import statistics
import sys
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
GR = os.path.join(ROOT, "data", "genrank")
OUT = os.path.join(ROOT, "web", "data")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from normalize_name import AcademyIndex, AcademyRef, normalize_name  # noqa: E402
from parse_tuition import load_seoul_xls, load_gyeonggi_xlsx, load_csv_generic  # noqa: E402

WEEK = os.environ.get("GENRANK_WEEK") or "2026-12-27"
CATEGORY = "services-education-math"
GENRANK_WEB = "https://www.genrank.com/ko-kr"

STATUS_LABEL = {
    "confirmed": "공시 일치",
    "check": "이름 일부 일치(확인 필요)",
    "unmatched": "공시 미확인",
}
TIER_LABEL = {
    "exact": "이름 완전 일치",
    "core": "업종어만 다름(핵심 이름 일치)",
    "branch": "지점명 일치",
    "loose": "지역명 제거 후 일치",
    "prefix": "이름 앞부분 일치",
    "partial": "이름 일부 포함",
    "none": "공시에서 찾지 못함",
}
CONFIDENT_TIERS = {"exact", "core", "branch"}

# 지역 설정 — raw 공시 파일과 1:1로 대응하는 GenRank leaf 지역만
REGIONS = [
    dict(
        slug="seoul-gangnam", name="서울 강남구", short="강남", cone="서울",
        match_sgg="강남구", authority="서울특별시교육청", as_of="2026-01-01",
        source_url="https://www.data.go.kr/data/3044370/fileData.do",
        source_name="서울특별시교육청 학원·교습소 교습비 공시 (강남구 학원 2개 파일 + 강남·서초 교습소 파일 중 강남구)",
        baseline_label="강남구 학원 보습 과정",
    ),
    dict(
        slug="seoul-seocho", name="서울 서초구", short="서초", cone="서울",
        match_sgg="서초구", authority="서울특별시교육청", as_of="2026-01-01",
        source_url="https://www.data.go.kr/data/3044370/fileData.do",
        source_name="서울특별시교육청 학원·교습소 교습비 공시 (서초구 학원 + 강남·서초 교습소 파일 중 서초구)",
        baseline_label="서초구 학원 보습 과정",
    ),
    dict(
        slug="gg-bundang", name="경기 성남시 분당구", short="분당", cone="경기",
        match_sgg="분당구", authority="경기도교육청", as_of="2026-09-30",
        source_url="https://www.data.go.kr/data/3044325/fileData.do",
        source_name="경기도교육청 경기도 학원 정보 (성남시 시트 중 주소가 분당구인 학원)",
        baseline_label="분당구 학원 보습 과정",
    ),
    dict(
        slug="gg-suwon", name="경기 수원시", short="수원", cone="경기",
        match_sgg="수원시", authority="경기도교육청", as_of="2026-09-30",
        source_url="https://www.data.go.kr/data/3044325/fileData.do",
        source_name="경기도교육청 경기도 학원 정보 (수원시 시트)",
        baseline_label="수원시 학원 보습 과정",
    ),
    dict(
        slug="jeju", name="제주특별자치도", short="제주", cone="제주",
        match_sgg=None, authority="제주특별자치도교육청", as_of="2026-10-20",
        source_url="https://www.data.go.kr/data/3044494/fileData.do",
        source_name="제주특별자치도교육청 학원현황",
        baseline_label="제주 학원 보습 과정",
    ),
    dict(
        slug="busan", name="부산광역시", short="부산", cone="부산",
        match_sgg=None, authority="부산광역시교육청", as_of="2026-06-15",
        source_url="https://www.data.go.kr/data/15015227/fileData.do",
        source_name="부산광역시교육청 학원 및 교습소 현황",
        baseline_label="부산 학원 보습 과정",
    ),
]

# ── 금액·비용 문맥 ──────────────────────────────────────────────────────────────
AMOUNT_RE = re.compile(
    r"(?:\d[\d,]*(?:\.\d+)?\s*(?:억|만|천)\s*)+(?:\d[\d,]*(?:\.\d+)?\s*)?원"
    r"|\d[\d,]*(?:\.\d+)?\s*원"
)
COST_WORD_RE = re.compile(r"(학원비|학비|수강료|교습비|수업료|월\s*총비용|비용|가격|시세|등록금)")
MONTH_BEFORE_RE = re.compile(r"(월|매월|한\s*달|월\s*기준)\s*[^\d\n]{0,4}$")


def won(v):
    return None if v is None else int(round(v))


def median(vals):
    vals = [v for v in vals if v is not None]
    return float(statistics.median(vals)) if vals else None


def norm_block(text: str) -> str:
    return normalize_name(text)


def find_name_span(text: str, name: str):
    """답변 본문에서 학원 이름 위치를 찾는다(원문 그대로 → 공백·괄호 제거 정규화 순)."""
    if not text or not name:
        return None
    i = text.find(name)
    if i >= 0:
        return i, len(name)
    target = normalize_name(name)
    if len(target) < 2:
        return None
    buf, idx = [], []
    for j, ch in enumerate(text):
        n = normalize_name(ch)
        for c in n:
            buf.append(c)
            idx.append(j)
    hay = "".join(buf)
    k = hay.find(target)
    if k < 0:
        if len(target) >= 4:
            k = hay.find(target[: max(4, len(target) - 1)])
        if k < 0:
            return None
    start = idx[k]
    end = idx[min(len(idx) - 1, k + len(target) - 1)] + 1
    return start, max(1, end - start)


def excerpt(text: str, start: int, end: int, before: int = 70, after: int = 120) -> str:
    s = max(0, start - before)
    e = min(len(text), end + after)
    frag = text[s:e]
    frag = re.sub(r"\s+", " ", frag).strip()
    return ("…" if s > 0 else "") + frag + ("…" if e < len(text) else "")


def is_heading_block(block: str) -> bool:
    s = block.strip()
    if not s:
        return False
    if s.startswith("#"):
        return True
    if s.startswith("**") and s.rstrip("* ").endswith("**"):
        return True
    if s.endswith("**") and ("**" in s):
        return True
    return False


def cost_amounts(block: str):
    out = []
    for m in AMOUNT_RE.finditer(block):
        before = block[max(0, m.start() - 40): m.start()]
        window = block[max(0, m.start() - 45): m.end() + 20]
        if COST_WORD_RE.search(window) or MONTH_BEFORE_RE.search(before):
            out.append(m)
    return out


def analyze_amounts(resp: dict, entity_by_id: dict):
    """답변 1편에서 비용 금액 언급 여부와, 금액이 붙은 추천 학원을 찾는다.

    반환: (has_amount, attached_pairs)
      attached_pairs = [{"entity_id":…, "quote":…}] — 같은 문단에 학원 이름과 금액이 함께 있는 경우만.
    """
    text = resp.get("response_text") or ""
    ents = resp.get("entities") or []
    blocks = [ln.strip() for ln in text.split("\n") if ln.strip()]
    prev_hits_ids = []
    prev_is_heading = False
    attached: list[dict] = []
    has_any = False
    seen_ids = set()

    for block in blocks:
        nb = norm_block(block)
        hits = []
        for e in ents:
            en = normalize_name(e.get("name") or "")
            if len(en) >= 2 and en in nb:
                hits.append(e["id"])
        amounts = cost_amounts(block)
        if amounts:
            has_any = True
            targets = hits or (prev_hits_ids if prev_is_heading else [])
            if targets:
                m = amounts[0]
                q = excerpt(block, m.start(), m.end(), before=70, after=45)
                for tid in targets:
                    if tid not in seen_ids:
                        seen_ids.add(tid)
                        attached.append({"entity_id": tid, "quote": q})
        prev_hits_ids = hits
        prev_is_heading = is_heading_block(block)
    return has_any, attached


def build_academy(recs):
    """같은 학원(이름+주소)의 공시 행들 → 영수증 객체."""
    first = recs[0]
    SHORT_PM = 7.0 / 30.4  # 7일 미만(특강·면접·진학상담 등 단기)은 월 중앙값에서 제외

    def _suspect_period(r) -> bool:
        # 경기 공시에 '28개월 0일'·'101개월 1231일'처럼 개월·일을 뒤집거나 자리 채움한 표기가 있다.
        # 월 환산이 2만원 미만으로 나오는 12개월 초과 표기는 오기로 보고 월 중앙값에서 뺀다.
        return bool(r.period_months and r.period_months > 12 and r.monthly_won and r.monthly_won < 20000)

    hours = [r.hourly_won for r in recs if r.hourly_won]
    months = [r.monthly_won for r in recs if r.monthly_won and not _suspect_period(r)
              and (r.period_months is None or r.period_months >= SHORT_PM)]
    tuitions = [r.tuition for r in recs if r.tuition]
    totals = [r.total for r in recs if r.total]
    extras = []
    for r in recs:
        if r.tuition is not None and r.total is not None:
            e = r.total - r.tuition
            if e > 0:
                extras.append(e)
    courses = []
    for r in recs:
        extra = None
        if r.tuition is not None and r.total is not None:
            extra = max(0.0, r.total - r.tuition)
        pm = r.period_months
        short = bool(pm is not None and pm < SHORT_PM)
        suspect = _suspect_period(r)
        courses.append({
            "subject": r.subject or "",
            "process": r.process or "",
            "gyeyeol": r.gyeyeol or "",
            "period": r.period or "",
            "period_months": round(pm, 3) if pm else None,
            "submonth": bool(pm is not None and pm < 1),
            "short_course": short,
            "period_suspect": suspect,
            "minutes": won(r.minutes),
            "tuition": won(r.tuition),
            "extra": won(extra),
            "total": won(r.total),
            "hourly": round(r.hourly_won, 1) if r.hourly_won else None,
            "monthly": (won(r.monthly_won) if (r.monthly_won and not short and not suspect) else None),
        })
    # 공시 반 정렬 (v2): 교습시간(분) 내림차순 우선 — 특강·5분 행이 맨 위에 오지 않게
    courses.sort(key=lambda c: (c["minutes"] is None, -(c["minutes"] or 0), c["hourly"] or 0, c["subject"]))

    # 월 환산 근거 (v2): '교습기간 항목 없음'과 '1개월 미만 과정 환산'을 구분
    has_period = any((r.period or "").strip() for r in recs)
    submonth_n = sum(1 for r in recs if r.period_months is not None and r.period_months < 1 and r.monthly_won and r.period_months >= SHORT_PM and not _suspect_period(r))
    short_n = sum(1 for r in recs if r.period_months is not None and r.period_months < SHORT_PM and r.monthly_won)
    suspect_n = sum(1 for r in recs if _suspect_period(r))
    if months:
        parts = []
        if submonth_n:
            parts.append(f"1개월 미만 과정 {submonth_n}개 반 포함(일수 ÷ 30.4로 환산)")
        if short_n:
            parts.append(f"7일 미만 단기(특강 등) {short_n}개 반은 월 중앙값에서 제외")
        if suspect_n:
            parts.append(f"공시 교습기간 표기가 이상한 {suspect_n}개 반은 제외")
        monthly_basis = " · ".join(parts) if parts else None
    else:
        if not has_period:
            monthly_basis = "공시 파일에 교습기간 항목 없음"
        elif suspect_n == len(recs):
            monthly_basis = "공시 교습기간 표기(예: 28개월 0일)가 이상해 월 환산 불가"
        elif short_n == len(recs):
            monthly_basis = "7일 미만 단기 과정만 있어 월 환산 불가"
        else:
            monthly_basis = "교습기간 0일이거나 표기가 없어 월 환산 불가"

    return {
        "uid": f"{first.kind}|{first.sgg}|{first.name}|{first.addr}",
        "name": first.name,
        "kind": first.kind or ("교습소" if first.academy_kind == "교습소" else "학원"),
        "kind_name": ("교습소" if normalize_name(first.name).endswith("교습소") else "학원"),
        "sgg": first.sgg,
        "sido": first.sido,
        "addr": first.addr,
        "tel": first.tel,
        "row_count": len(recs),
        "hourly_median": won(median(hours)),
        "hourly_min": won(min(hours)) if hours else None,
        "hourly_max": won(max(hours)) if hours else None,
        "hourly_n": len(hours),
        "tuition_median": won(median(tuitions)),
        "monthly_median": won(median(months)),
        "monthly_n": len(months),
        "monthly_basis": monthly_basis,
        "submonth_n": submonth_n,
        "short_n": short_n,
        "suspect_n": suspect_n,
        "total_median": won(median(totals)),
        "extra_rows": len(extras),
        "extra_median": won(median(extras)),
        "extra_max": won(max(extras)) if extras else None,
        "courses": courses,
    }


MONEY_PHRASE_RE = re.compile(r"(?:\d[\d,]*(?:\.\d+)?\s*(?:억|만|천)\s*)+(?:\d[\d,]*(?:\.\d+)?\s*)?원?|\d[\d,]*(?:\.\d+)?\s*원")


def _amount_phrase(quote: str) -> str:
    """인용문에서 금액 표현만 뽑는다. 예: '월 수강료 시세는 40만 ~ 60만 원' → '40만 ~ 60만 원'."""
    hits = [m.group(0).strip() for m in MONEY_PHRASE_RE.finditer(quote or "")]
    return " ~ ".join(hits[:3]) if hits else ""


def is_hagwon(r) -> bool:
    if r.kind == "교습소":
        return False
    if r.academy_kind == "교습소":
        return False
    return True


def is_boseup(r) -> bool:
    return ("보습" in (r.process or "")) or ("보습" in (r.gyeyeol or ""))


def main():
    os.makedirs(OUT, exist_ok=True)

    # ── 원본 로드(파일당 한 번) ────────────────────────────────────────────────
    print("[load] 공시 원본 파싱…")
    gn1 = list(load_seoul_xls(os.path.join(RAW, "seoul_gangnam1_20260101.xls"), kind="학원"))
    gn2 = list(load_seoul_xls(os.path.join(RAW, "seoul_gangnam2_20260101.xls"), kind="학원"))
    sc = list(load_seoul_xls(os.path.join(RAW, "seoul_seocho_20260101.xls"), kind="학원"))
    gs_all = list(load_seoul_xls(os.path.join(RAW, "seoul_gyoseupso_gangnam_20260101.xls"), kind="교습소"))
    gg_all = list(load_gyeonggi_xlsx(os.path.join(RAW, "gyeonggi_hagwon_20260930.xlsx")))
    jeju = list(load_csv_generic(os.path.join(RAW, "jeju_hagwon_20261020.csv")))
    busan = list(load_csv_generic(os.path.join(RAW, "busan_hagwon_20260615.csv")))
    print(f"[load] 서울 {len(gn1) + len(gn2) + len(sc) + len(gs_all):,} · 경기 {len(gg_all):,} · 제주 {len(jeju):,} · 부산 {len(busan):,}")

    rows_by_region = {
        "seoul-gangnam": gn1 + gn2 + [r for r in gs_all if r.sgg == "강남구"],
        "seoul-seocho": sc + [r for r in gs_all if r.sgg == "서초구"],
        "gg-bundang": [r for r in gg_all if r.sheet == "성남" and "분당구" in (r.addr or "")],
        "gg-suwon": [r for r in gg_all if r.sheet == "수원"],
        "jeju": jeju,
        "busan": busan,
    }

    index_regions = []
    totals = dict(
        entities=0, matched=0, confirmed=0, check=0, unmatched=0,
        matched_distinct=0, confirmed_distinct=0, check_distinct=0,
        responses=0, responses_with_amount=0, responses_with_academy_amount=0,
        responses_with_region_amount=0, entities_with_amount=0,
    )
    model_meta = None
    contrast_pool = []

    for cfg in REGIONS:
        slug = cfg["slug"]
        rows = rows_by_region[slug]
        gr_path = os.path.join(GR, f"{CATEGORY}--{slug}_{WEEK}.json")
        if not os.path.exists(gr_path):
            cands = sorted(glob.glob(os.path.join(GR, f"{CATEGORY}--{slug}_*.json")))
            if not cands:
                raise SystemExit(f"GenRank 캐시가 없습니다: {gr_path}")
            gr_path = cands[-1]
            print(f"[warn] {WEEK} 주 캐시 없음 → {os.path.basename(gr_path)} 사용")
        gr = json.load(open(gr_path, encoding="utf-8"))
        if model_meta is None:
            model_meta = [{"id": m["model_id"], "name": m["name"], "provider": m.get("provider"),
                           "weight": m.get("weight"), "collection": m.get("collection")}
                          for m in gr["models"]]
        model_by_id = {m["model_id"]: m for m in gr["models"]}

        # 학원(이름+주소) 단위로 묶음
        by_uid = defaultdict(list)
        for r in rows:
            by_uid[f"{r.kind}|{r.sgg}|{r.name}|{r.addr}"].append(r)
        match_sgg = cfg["match_sgg"]
        refs = []
        for uid, v in by_uid.items():
            rr = v[0]
            refs.append(AcademyRef(uid=uid, name=rr.name, sgg=(match_sgg or rr.sgg), sido=rr.sido,
                                   addr=rr.addr, kind=rr.kind, extra={"real_sgg": rr.sgg}))
        idx = AcademyIndex(refs)

        entities = gr.get("entities") or []
        responses = gr.get("responses") or []
        entity_by_id = {e["id"]: e for e in entities}

        # 4주 언급 cells 집계
        cells = defaultdict(lambda: {"mentions": 0, "trials": 0, "models": set(), "by_model": {}})
        for c in (gr.get("cells_4w") or {}).get("cells", []):
            a = cells[c["entity_id"]]
            a["mentions"] += c.get("mentions") or 0
            a["trials"] += c.get("trials") or 0
            if (c.get("mentions") or 0) > 0:
                a["models"].add(c["model_id"])
            a["by_model"][c["model_id"]] = {
                "mentions": c.get("mentions") or 0,
                "trials": c.get("trials") or 0,
                "mean_rank": c.get("mean_rank"),
            }

        # 응답별 금액 분석 — 학원(엔티티)·모델 단위로 붙인다 (v2)
        resp_amt = []
        pairs_by_entity_model = {}       # (eid, model_id) → quote
        pairs_by_entity = defaultdict(list)
        for r in responses:
            has_amt, pairs = analyze_amounts(r, entity_by_id)
            resp_amt.append((r, has_amt, pairs))
            for p in pairs:
                key = (p["entity_id"], r["model_id"])
                if key not in pairs_by_entity_model:
                    pairs_by_entity_model[key] = p["quote"]
                    pairs_by_entity[p["entity_id"]].append({"model_id": r["model_id"], "quote": p["quote"]})

        resp_by_model = {r["model_id"]: r for r in responses}
        model_order = [m["model_id"] for m in gr["models"]]

        # 지역 전체 보습 학원 기준선
        base_rows = [r for r in rows if is_hagwon(r) and is_boseup(r) and r.hourly_won]
        base_hours = [r.hourly_won for r in base_rows]
        base_months = [r.monthly_won for r in base_rows if r.monthly_won]
        baseline = {
            "label": cfg["baseline_label"],
            "rows": len(base_rows),
            "hourly_median": won(median(base_hours)),
            "monthly_median": won(median(base_months)),
            "monthly_rows": len(base_months),
        }

        out_entities = []
        for e in entities:
            eid = e["id"]
            name = e["name"]
            m = idx.match(name, sgg=match_sgg)
            tier = m["tier"]
            ambiguous = bool(m["ambiguous"])
            brand = m.get("brand")
            brand_rep = bool(brand and brand.get("siblings", 0) >= 2 and tier != "none")
            token_mismatch = bool(m.get("token_mismatch")) and tier != "none"

            if tier == "none":
                status = "unmatched"
                status_label = STATUS_LABEL["unmatched"]
            elif brand_rep:
                status = "check"
                status_label = f"같은 브랜드 {brand['siblings']}곳 중 대표"
            elif tier in CONFIDENT_TIERS and not ambiguous and not token_mismatch:
                status = "confirmed"
                status_label = STATUS_LABEL["confirmed"]
            else:
                status = "check"
                status_label = ("공시 일치(동명 확인 필요)" if tier in CONFIDENT_TIERS
                                else STATUS_LABEL["check"])

            # 후보 학원
            cands = m["candidates"]
            top_score = cands[0]["score"] if cands else None
            if tier == "none":
                chosen = []
            elif brand_rep:
                chosen = [cands[0]] + [c for c in cands[1:] if c["base_score"] >= 60][:7]
            else:
                top_raw = cands[0]["raw_score"]
                chosen = [c for c in cands if c["raw_score"] == top_raw][:5]

            academy = None
            alts = []
            if chosen:
                acad_objs = []
                for c in chosen:
                    recs = by_uid.get(c["uid"], [])
                    if not recs:
                        continue
                    obj = build_academy(recs)
                    obj["match_score"] = c["score"]
                    obj["match_why"] = c["why"]
                    acad_objs.append(obj)
                if acad_objs:
                    academy = acad_objs[0]
                    alts = acad_objs[1:]

            # 모델별 언급·발췌·금액
            cell = cells.get(eid, {"mentions": 0, "trials": 0, "models": set(), "by_model": {}})
            by_model = []
            answer_models = 0
            for mid in model_order:
                r = resp_by_model.get(mid)
                mm = model_by_id[mid]["name"]
                in_answer = False
                rank = None
                if r:
                    for re_ent in (r.get("entities") or []):
                        if re_ent.get("id") == eid:
                            in_answer = True
                            rank = re_ent.get("rank")
                            break
                if in_answer:
                    answer_models += 1
                text = (r or {}).get("response_text") or ""
                span = find_name_span(text, name) if in_answer else None
                ex = excerpt(text, span[0], span[0] + span[1]) if span else None
                cbm = cell["by_model"].get(mid, {"mentions": 0, "trials": 0, "mean_rank": None})
                amt_here = pairs_by_entity_model.get((eid, mid))
                by_model.append({
                    "id": mid,
                    "name": mm,
                    "in_answer": in_answer,
                    "rank": rank,
                    "text_found": bool(span),
                    "excerpt": ex,
                    "mentions4w": cbm.get("mentions", 0),
                    "trials4w": cbm.get("trials", 0),
                    "mean_rank": round(cbm["mean_rank"], 2) if cbm.get("mean_rank") is not None else None,
                    "amount_in_answer": bool(amt_here),
                    "amount_quote": amt_here,
                })

            ent_pairs = pairs_by_entity.get(eid, [])
            amt = None
            if ent_pairs:
                p0 = ent_pairs[0]
                amt = {"model_id": p0["model_id"], "model_name": model_by_id[p0["model_id"]]["name"],
                       "quote": p0["quote"],
                       "model_ids": [p["model_id"] for p in ent_pairs]}
                contrast_pool.append(dict(slug=slug, eid=eid, name=name, amt=amt, academy=academy))

            ent = {
                "id": eid,
                "name": name,
                "slug": e.get("slug"),
                "url": f"{GENRANK_WEB}/e/{e.get('slug')}",
                "status": status,
                "status_label": status_label,
                "tier": tier,
                "tier_label": TIER_LABEL[tier],
                "score": top_score,
                "score_label": "이름 일치도",
                "why": (chosen[0]["why"] if chosen else None),
                "ambiguous": ambiguous,
                "n_candidates": len(chosen) if tier != "none" else 0,
                "brand": ({"key": brand["key"], "siblings": brand["siblings"]} if brand_rep else None),
                "match_tokens": m.get("tokens") or [],
                "token_mismatch": token_mismatch,
                "mentions4w": cell["mentions"],
                "trials4w": cell["trials"],
                "models4w": len(cell["models"]),
                "answer_models": answer_models,
                "amount": amt,
                "academy": academy,
                "alts": alts,
                "byModel": by_model,
            }
            out_entities.append(ent)

        out_entities.sort(key=lambda x: (-x["mentions4w"], -x["answer_models"], x["name"]))

        # 지역 통계
        cnt = Counter(x["status"] for x in out_entities)
        matched_ents = [x for x in out_entities if x["status"] != "unmatched" and x["academy"]]
        all_uids = [x["academy"]["uid"] for x in matched_ents]
        conf_uids = [x["academy"]["uid"] for x in matched_ents if x["status"] == "confirmed"]
        check_uids = [x["academy"]["uid"] for x in matched_ents if x["status"] == "check"]
        ai_hours = [x["academy"]["hourly_median"] for x in matched_ents
                    if x["academy"]["hourly_median"] is not None]
        ai_month = [x["academy"]["monthly_median"] for x in matched_ents
                    if x["academy"]["monthly_median"] is not None]
        r_with_amt = sum(1 for _r, fa, _p in resp_amt if fa)
        r_academy_amt = sum(1 for _r, fa, ps in resp_amt if fa and ps)
        r_region_amt = sum(1 for _r, fa, ps in resp_amt if fa and not ps)
        e_with_amt = sum(1 for x in out_entities if x["amount"])

        region_meta = {
            "slug": slug,
            "name": cfg["name"],
            "short": cfg["short"],
            "cone": cfg["cone"],
            "question": gr["question"]["text"],
            "question_slug": gr["question"]["slug"],
            "question_url": f"{GENRANK_WEB}/q/{gr['question']['slug']}",
            "category_region_url": f"{GENRANK_WEB}/c/{CATEGORY}/r/{slug}",
            "week_start": gr.get("week_start") or WEEK,
            "cells_from_week": (gr.get("cells_4w") or {}).get("from_week"),
            "cells_to_week": (gr.get("cells_4w") or {}).get("to_week"),
            "as_of": cfg["as_of"],
            "authority": cfg["authority"],
            "source_url": cfg["source_url"],
            "source_name": cfg["source_name"],
            "n_entities": len(out_entities),
            "n_confirmed": cnt.get("confirmed", 0),
            "n_check": cnt.get("check", 0),
            "n_unmatched": cnt.get("unmatched", 0),
            "n_matched": cnt.get("confirmed", 0) + cnt.get("check", 0),
            "n_distinct_academies": len(set(all_uids)),
            "n_confirmed_distinct": len(set(conf_uids)),
            "n_check_distinct": len(set(check_uids)),
            "n_duplicate_rows": len(all_uids) - len(set(all_uids)),
            "responses_total": len(responses),
            "responses_with_amount": r_with_amt,
            "responses_with_academy_amount": r_academy_amt,
            "responses_with_region_amount": r_region_amt,
            "entities_with_amount": e_with_amt,
            "ai_hourly_median": won(median(ai_hours)),
            "ai_hourly_n": len(ai_hours),
            "ai_monthly_median": won(median(ai_month)),
            "ai_monthly_n": len(ai_month),
            "baseline": baseline,
            "rows_total": len(rows),
            "models": [model_by_id[mid]["name"] for mid in model_order],
        }

        region_doc = {
            "slug": slug,
            "week_start": gr.get("week_start") or WEEK,
            "cells_from_week": (gr.get("cells_4w") or {}).get("from_week"),
            "cells_to_week": (gr.get("cells_4w") or {}).get("to_week"),
            "methodology_version": gr.get("methodology_version"),
            "question": gr["question"],
            "models": model_meta,
            "disclosure": {
                "authority": cfg["authority"],
                "as_of": cfg["as_of"],
                "source_url": cfg["source_url"],
                "source_name": cfg["source_name"],
                "rows_total": len(rows),
            },
            "baseline": baseline,
            "stats": {k: region_meta[k] for k in (
                "n_entities", "n_confirmed", "n_check", "n_unmatched", "n_matched",
                "n_distinct_academies", "n_confirmed_distinct", "n_check_distinct", "n_duplicate_rows",
                "responses_total", "responses_with_amount", "responses_with_academy_amount",
                "responses_with_region_amount", "entities_with_amount",
                "ai_hourly_median", "ai_hourly_n", "ai_monthly_median", "ai_monthly_n")},
            "entities": out_entities,
        }
        with open(os.path.join(OUT, f"region-{slug}.json"), "w", encoding="utf-8") as f:
            json.dump(region_doc, f, ensure_ascii=False, separators=(",", ":"))

        index_regions.append(region_meta)
        totals["entities"] += len(out_entities)
        totals["matched"] += region_meta["n_matched"]
        totals["confirmed"] += region_meta["n_confirmed"]
        totals["check"] += region_meta["n_check"]
        totals["unmatched"] += region_meta["n_unmatched"]
        totals["matched_distinct"] += region_meta["n_distinct_academies"]
        totals["confirmed_distinct"] += region_meta["n_confirmed_distinct"]
        totals["check_distinct"] += region_meta["n_check_distinct"]
        totals["responses"] += len(responses)
        totals["responses_with_amount"] += r_with_amt
        totals["responses_with_academy_amount"] += r_academy_amt
        totals["responses_with_region_amount"] += r_region_amt
        totals["entities_with_amount"] += e_with_amt

        print(f"[region] {slug}: 추천 {len(out_entities)}개 · 공시 일치 {region_meta['n_confirmed']} · 확인 필요 {region_meta['n_check']} · 미확인 {region_meta['n_unmatched']}"
              f" | 서로 다른 공시 학원 {region_meta['n_distinct_academies']}곳(중복 {region_meta['n_duplicate_rows']}행)"
              f" | 학원별 금액 답 {r_academy_amt} · 지역 중간값 답 {r_region_amt} · 금액 붙은 학원 {e_with_amt}"
              f" | AI 시간당 중앙값 {region_meta['ai_hourly_median']} vs 전체 {baseline['hourly_median']} ({baseline['rows']:,}개 반)")

    # 대표 대비 영수증: AI가 금액을 말한 학원 중 월 환산·공시 교습비가 있는 곳(강남 우선)
    contrast = None
    for c in contrast_pool:
        ac = c["academy"]
        if c["amt"] and ac and ac.get("monthly_median") and ac.get("tuition_median"):
            if c["slug"] == "seoul-gangnam":
                contrast = c
                break
    if contrast is None:
        for c in contrast_pool:
            ac = c["academy"]
            if c["amt"] and ac and ac.get("tuition_median"):
                contrast = c
                break
    contrast_doc = None
    if contrast:
        ac = contrast["academy"]
        rmeta = next(r for r in index_regions if r["slug"] == contrast["slug"])
        contrast_doc = {
            "region_slug": contrast["slug"],
            "region_name": rmeta["name"],
            "entity_id": contrast["eid"],
            "ai_name": contrast["name"],
            "academy_name": ac["name"],
            "model_name": contrast["amt"]["model_name"],
            "quote": contrast["amt"]["quote"],
            "ai_amount_text": _amount_phrase(contrast["amt"]["quote"]),
            "tuition_median": ac["tuition_median"],
            "monthly_median": ac["monthly_median"],
            "monthly_n": ac["monthly_n"],
            "hourly_median": ac["hourly_median"],
            "hourly_n": ac["hourly_n"],
            "row_count": ac["row_count"],
            "addr": ac["addr"],
            "as_of": rmeta["as_of"],
            "authority": rmeta["authority"],
            "week_start": rmeta["week_start"],
        }

    index = {
        "generated_at": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).isoformat(timespec="seconds"),
        "week_start": WEEK,
        "category": CATEGORY,
        "category_name": "수학학원",
        "category_url": f"{GENRANK_WEB}/c/{CATEGORY}",
        "methodology_version": "7.3",
        "models": model_meta,
        "totals": totals,
        "contrast": contrast_doc,
        "regions": index_regions,
        "honesty": [
            "AI 언급 수는 추천 빈도이며, 학원 품질·순위가 아닙니다.",
            "공시에 없음 ≠ 나쁨: 신규 개원·이름 차이·교습소 파일 누락으로 찾지 못할 수 있습니다.",
            "공시 교습비는 공시된 과목(반)과 기간 기준이며, 실제 상담에서는 할인·추가비가 다를 수 있습니다.",
            "브랜드 이름만 추천된 경우 같은 지역 형제 학원이 여럿이면 '같은 브랜드 N곳 중 대표'로 표시하며, 상담 전 어느 지점인지 확인해야 합니다.",
            "경상남도교육청 공시 데이터는 공공데이터포털 제4유형(상업적 이용 금지·변경 금지)이라 이 앱에 넣지 않았습니다.",
        ],
        "sources": [
            {"label": "GenRank API v2", "text": "수학학원 카테고리 지역 질문별 AI 6개 모델 답변·추천 학원·4주 언급 (측정 주 2026-12-27, 방법론 v7.3)", "url": "https://www.genrank.com/", "attribution": "출처: GenRank.com"},
            {"label": "서울특별시교육청", "text": "학원·교습소 교습비 공시, 2026-01-01 기준", "url": "https://www.data.go.kr/data/3044370/fileData.do"},
            {"label": "경기도교육청", "text": "경기도 학원 정보, 2026-09-30 기준", "url": "https://www.data.go.kr/data/3044325/fileData.do"},
            {"label": "제주특별자치도교육청", "text": "학원현황, 2026-10-20 기준", "url": "https://www.data.go.kr/data/3044494/fileData.do"},
            {"label": "부산광역시교육청", "text": "학원 및 교습소 현황, 2026-06-15 기준", "url": "https://www.data.go.kr/data/15015227/fileData.do"},
        ],
    }
    with open(os.path.join(OUT, "index.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=1)

    total_kb = sum(os.path.getsize(os.path.join(OUT, n)) for n in os.listdir(OUT)) / 1024
    print(f"[totals] {totals}")
    print(f"[contrast] {contrast_doc['academy_name'] if contrast_doc else None}")
    print(f"[saved] web/data/ ({len(os.listdir(OUT))} files, {total_kb:.0f} KB)")


if __name__ == "__main__":
    main()
