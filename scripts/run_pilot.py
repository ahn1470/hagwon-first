#!/usr/bin/env python3
"""GenRank 「학원비 먼저」 1단계 데이터 파일럿 실행 스크립트.

하는 일
1. 시도교육청 공시 파일(서울 강남·서초 학원/교습소, 경기 학원, 제주·경북·전북·부산 CSV)을 파싱해
   레코드 수·결측·시간당 단가 산출 가능률을 집계한다.
2. 캐시한 GenRank 응답(강남 수학학원 추천 질문, 2026-12-27 주)의 추천 학원(entities)을
   서울 강남구 공시 데이터와 매칭해 매칭률(단계별)·모호성을 잰다.
3. "AI가 말하지 않은 것" 발견 후보(학원비 금액을 말한 답/학원 수)를 센다.
4. 영수증 샘플·표본 CSV·통계 JSON 을 data/ 에 쓴다.

실행:  python3 scripts/run_pilot.py
"""
from __future__ import annotations

import csv
import json
import os
import re
import statistics
import sys
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
OUT = os.path.join(ROOT, "data")
SAMPLE = os.path.join(OUT, "sample")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from normalize_name import AcademyIndex, AcademyRef, normalize_name, core_name  # noqa: E402
from parse_tuition import (load_seoul_xls, load_gyeonggi_xlsx, load_csv_generic,  # noqa: E402
                           TuitionRow)

# ── 데이터셋 목록 (data/sources.json 과 같은 기준) ────────────────────────────────
FILES = {
    "seoul_gangnam1": ("seoul_gangnam1_20260101.xls", "seoul_xls", "학원", "서울 강남구1", "2026-01-01"),
    "seoul_gangnam2": ("seoul_gangnam2_20260101.xls", "seoul_xls", "학원", "서울 강남구2", "2026-01-01"),
    "seoul_seocho": ("seoul_seocho_20260101.xls", "seoul_xls", "학원", "서울 서초구", "2026-01-01"),
    "seoul_gyoseupso_gangnam": ("seoul_gyoseupso_gangnam_20260101.xls", "seoul_xls", "교습소", "서울 교습소(강남권)", "2026-01-01"),
    "gyeonggi": ("gyeonggi_hagwon_20260930.xlsx", "gyeonggi_xlsx", "학원", "경기 학원", "2026-09-30"),
    "jeju": ("jeju_hagwon_20261020.csv", "csv", "학원", "제주 학원", "2026-10-20"),
    "gyeongbuk": ("gyeongbuk_hagwon_20250917.csv", "csv", "학원", "경북 학원", "2025-09-17"),
    "jeonbuk": ("jeonbuk_hagwon_20260630.csv", "csv", "학원", "전북 학원", "2026-06-30"),
    "busan": ("busan_hagwon_20260615.csv", "csv", "학원", "부산 학원·교습소", "2026-06-15"),
}


def load_rows(key: str):
    fname, kind, typ, _label, _asof = FILES[key]
    path = os.path.join(RAW, fname)
    if not os.path.exists(path):
        return None
    if kind == "seoul_xls":
        return list(load_seoul_xls(path, kind=typ, source_name=fname))
    if kind == "gyeonggi_xlsx":
        return list(load_gyeonggi_xlsx(path, source_name=fname))
    return list(load_csv_generic(path, source_name=fname))


def summarize(rows: list[TuitionRow]) -> dict:
    n = len(rows)
    names = {r.name for r in rows}
    name_addr = {(r.name, r.addr) for r in rows}
    blank = Counter()
    hourly = []
    monthly = []
    for r in rows:
        if not r.tuition:
            blank["tuition"] += 1
        if not r.minutes:
            blank["minutes"] += 1
        if not r.period and r.kind == "학원":
            blank["period"] += 1
        if r.hourly_won:
            hourly.append(r.hourly_won)
        if r.monthly_won:
            monthly.append(r.monthly_won)
    return {
        "rows": n,
        "distinct_names": len(names),
        "distinct_name_addr": len(name_addr),
        "blank": dict(blank),
        "hourly_computable_rows": len(hourly),
        "hourly_computable_pct": round(100 * len(hourly) / n, 1) if n else None,
        "hourly_won_median": round(statistics.median(hourly)) if hourly else None,
        "hourly_won_p10": round(hourly[int(len(hourly) * .1)]) if hourly else None,
        "hourly_won_p90": round(hourly[int(len(hourly) * .9)]) if hourly else None,
        "monthly_won_median": round(statistics.median(monthly)) if monthly else None,
        "by_sheet": dict(Counter(r.sheet for r in rows)) if n else {},
    }


def name_shape_stats(names: set[str]) -> dict:
    n = len(names)
    pat_paren = re.compile(r"[()（）\[\]]")
    pat_corp = re.compile(r"\(주\)|㈜|\(사\)|사단법인|재단법인|유한회사|주식회사")
    pat_tail_branch = re.compile(r"(본관|본원|본점|지점|분원|센터|캠퍼스|점)$")
    return {
        "names": n,
        "with_parentheses_pct": round(100 * sum(bool(pat_paren.search(x)) for x in names) / n, 1),
        "with_corp_marker_pct": round(100 * sum(bool(pat_corp.search(x)) for x in names) / n, 1),
        "with_branch_tail_pct": round(100 * sum(bool(pat_tail_branch.search(normalize_name(x))) for x in names) / n, 1),
        "core_collisions": sum(1 for k, v in Counter(core_name(x) for x in names).items() if v > 1),
    }


# ── GenRank 캐시 분석 ────────────────────────────────────────────────────────────
AMOUNT_RE = re.compile(r"(?:\d[\d,]*\s*(?:만\s*)?원|\d+\s*만\s*원)")
COST_WORD_RE = re.compile(r"(학원비|수강료|교습비|수업료|월\s*총비용|비용)")


def analyze_genrank() -> dict:
    path = os.path.join(OUT, "genrank", "services-education-math--seoul-gangnam_2026-12-27.json")
    d = json.load(open(path, encoding="utf-8"))
    responses = d.get("responses") or []
    entities = d.get("entities") or []

    # 4주 언급 집계 (cells_4w)
    agg = defaultdict(lambda: {"mentions": 0, "trials": 0, "models": set()})
    for c in (d.get("cells_4w") or {}).get("cells", []):
        a = agg[c["entity_id"]]
        a["mentions"] += c.get("mentions") or 0
        a["trials"] += c.get("trials") or 0
        a["models"].add(c["model_id"])

    mention_rows = []
    for e in entities:
        a = agg.get(e["id"], {"mentions": 0, "trials": 0, "models": set()})
        mention_rows.append({"name": e["name"], "mentions_4w": a["mentions"], "trials_4w": a["trials"],
                             "models_named": len(a["models"])})
    mention_rows.sort(key=lambda x: -x["mentions_4w"])

    resp_cost = []
    for r in responses:
        t = (r.get("response_text") or "")
        amts = AMOUNT_RE.findall(t)
        resp_cost.append({
            "model_id": r.get("model_id"),
            "status": r.get("status"),
            "chars": len(t),
            "response_entities": len(r.get("entities") or []),
            "citations": len(r.get("citations") or []),
            "cost_word": bool(COST_WORD_RE.search(t)),
            "amount_hits": amts[:5],
        })

    names_in_responses = []
    seen = set()
    for r in responses:
        for e in (r.get("entities") or []):
            if e["name"] not in seen:
                seen.add(e["name"])
                names_in_responses.append(e["name"])

    return {
        "question": d.get("question"),
        "week_start": d.get("week_start"),
        "methodology_version": d.get("methodology_version"),
        "models": [m.get("name") for m in d.get("models") or []],
        "n_responses": len(responses),
        "n_entities_all": len(entities),
        "n_entities_in_responses": len(names_in_responses),
        "entity_names_all": [e["name"] for e in entities],
        "entity_names_in_responses": names_in_responses,
        "mentions_4w_top": mention_rows[:15],
        "response_cost_mentions": resp_cost,
        "responses_with_amount": sum(1 for x in resp_cost if x["amount_hits"]),
        "responses_with_cost_word": sum(1 for x in resp_cost if x["cost_word"]),
    }


def build_gangnam_index():
    """서울 강남구 학원(강남1·2) + 교습소(강남·서초 시트 중 강남구 주소) 인덱스."""
    rows = []
    for k in ("seoul_gangnam1", "seoul_gangnam2"):
        rows += load_rows(k) or []
    gs = load_rows("seoul_gyoseupso_gangnam") or []
    rows += [r for r in gs if "강남구" in r.addr]
    by_uid = defaultdict(list)
    for r in rows:
        uid = f"{r.kind}|{r.sgg}|{r.name}|{r.addr}"
        by_uid[uid].append(r)
    refs = [AcademyRef(uid=uid, name=v[0].name, sgg=v[0].sgg, sido=v[0].sido, addr=v[0].addr, kind=v[0].kind)
            for uid, v in by_uid.items()]
    return rows, by_uid, AcademyIndex(refs)


def evaluate_matching(gr: dict, rows, by_uid, index: AcademyIndex) -> dict:
    names = gr["entity_names_all"]
    names_in_resp = set(gr["entity_names_in_responses"])
    results = []
    tier_counter = Counter()
    amb = 0
    for name in names:
        m = index.match(name, sgg="강남구")
        tier_counter[m["tier"]] += 1
        if m["ambiguous"]:
            amb += 1
        cand_uid = m["candidates"][0]["uid"] if m["tier"] != "none" else None
        n_acad = len({c["uid"] for c in m["candidates"] if c["score"] >= 70})
        recs = by_uid.get(cand_uid, []) if cand_uid else []
        hours = [r.hourly_won for r in recs if r.hourly_won]
        results.append({
            "name": name, "in_response": name in names_in_resp, "tier": m["tier"],
            "ambiguous": m["ambiguous"],
            "top": m["candidates"][0] if m["tier"] != "none" else None,
            "n_candidate_academies": n_acad,
            "top_academy_rows": len(recs),
            "top_academy_hourly_median": round(statistics.median(hours)) if hours else None,
            "top_academy_tuition_median": round(statistics.median([r.tuition for r in recs if r.tuition])) if recs else None,
            "candidates": [c["name"] for c in m["candidates"][:4]],
        })
    matched = sum(1 for x in results if x["tier"] != "none")
    matched_resp = sum(1 for x in results if x["in_response"] and x["tier"] != "none")
    n_resp = sum(1 for x in results if x["in_response"])
    return {
        "n_entities": len(names),
        "matched": matched,
        "matched_pct": round(100 * matched / len(names), 1),
        "n_entities_in_responses": n_resp,
        "matched_in_responses": matched_resp,
        "matched_in_responses_pct": round(100 * matched_resp / n_resp, 1) if n_resp else None,
        "tiers": dict(tier_counter),
        "ambiguous": amb,
        "details": results,
    }


def make_receipts(match_eval: dict, by_uid, rows) -> list[dict]:
    """언급 상위 추천 학원 — 공시 교습비 '영수증' 샘플."""
    receipts = []
    matched = [x for x in match_eval["details"] if x["tier"] != "none"]
    for x in matched[:8]:
        uid = x["top"]["uid"]
        recs = by_uid.get(uid, [])
        hours = sorted(r.hourly_won for r in recs if r.hourly_won)
        tuitions = sorted(r.tuition for r in recs if r.tuition)
        receipts.append({
            "query_name": x["name"],
            "tier": x["tier"],
            "academy": x["top"]["name"],
            "sgg": x["top"]["sgg"],
            "addr": recs[0].addr if recs else "",
            "tel": recs[0].tel if recs else "",
            "rows_total": len(recs),
            "hourly_won_median": round(statistics.median(hours)) if hours else None,
            "hourly_won_min": round(hours[0]) if hours else None,
            "hourly_won_max": round(hours[-1]) if hours else None,
            "tuition_won_median": round(statistics.median(tuitions)) if tuitions else None,
            "courses": [
                {"subject": r.subject, "gyeyeol": r.gyeyeol, "process": r.process,
                 "period": r.period, "minutes": r.minutes, "tuition": r.tuition,
                 "total": r.total, "hourly_won": r.hourly_won, "monthly_won": r.monthly_won}
                for r in recs[:12]
            ],
        })
    return receipts


def sample_csv(rows: list[TuitionRow], path: str, limit: int = 1500):
    cols = ["sido", "sgg", "name", "addr", "kind", "gyeyeol", "process", "subject",
            "period", "minutes", "tuition", "total", "hourly_won", "monthly_won"]
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows[:limit]:
            w.writerow([getattr(r, c) for c in cols])


def main():
    os.makedirs(SAMPLE, exist_ok=True)
    stats = {"datasets": {}, "name_shapes": {}, "findings": {}}

    # 1) 데이터셋별 집계
    loaded = {}
    for key in FILES:
        rows = load_rows(key)
        if rows is None:
            stats["datasets"][key] = {"missing_file": FILES[key][0]}
            continue
        loaded[key] = rows
        s = summarize(rows)
        s["as_of"] = FILES[key][4]
        s["source"] = FILES[key][0]
        stats["datasets"][key] = s
        print(f"[data] {key}: rows={s['rows']:,} names={s['distinct_names']:,} "
              f"hourly_ok={s['hourly_computable_pct']}% med_hourly={s['hourly_won_median']:,}" if s['hourly_won_median'] else f"[data] {key}: rows={s['rows']:,}")

    # 이름 형태 통계
    for key in ("seoul_gangnam1", "seoul_seocho", "gyeonggi"):
        if key in loaded:
            stats["name_shapes"][key] = name_shape_stats({r.name for r in loaded[key]})

    # 2) GenRank 분석 + 매칭
    gr = analyze_genrank()
    stats["genrank"] = gr
    rows, by_uid, index = build_gangnam_index()
    me = evaluate_matching(gr, rows, by_uid, index)
    stats["matching"] = me
    print(f"[match] {me['matched']}/{me['n_entities']} ({me['matched_pct']}%) tiers={me['tiers']} ambiguous={me['ambiguous']}")

    # 3) 발견 후보
    gangnam_basic = [r for r in rows if r.kind == "학원" and ("보습" in r.process or "보습" in r.gyeyeol)]
    base_hours = [r.hourly_won for r in gangnam_basic if r.hourly_won]
    base_monthly = [r.monthly_won for r in gangnam_basic if r.monthly_won]
    matched_hours = [x["top_academy_hourly_median"] for x in me["details"]
                     if x["tier"] != "none" and x["top_academy_hourly_median"]]
    gg_basic = [r for r in loaded.get("gyeonggi", []) if r.kind == "학원" and ("보습" in r.process or "보습" in r.gyeyeol)]
    gg_hours = [r.hourly_won for r in gg_basic if r.hourly_won]
    gg_monthly = [r.monthly_won for r in gg_basic if r.monthly_won]
    per_academy = Counter((r.name, r.addr) for r in rows if r.kind == "학원")
    stats["findings"] = {
        "gangnam_보습_rows": len(gangnam_basic),
        "gangnam_보습_hourly_median": round(statistics.median(base_hours)) if base_hours else None,
        "gangnam_보습_monthly_median": round(statistics.median(base_monthly)) if base_monthly else None,
        "gyeonggi_보습_rows": len(gg_basic),
        "gyeonggi_보습_hourly_median": round(statistics.median(gg_hours)) if gg_hours else None,
        "gyeonggi_보습_monthly_median": round(statistics.median(gg_monthly)) if gg_monthly else None,
        "ai_recommended_matched_hourly_median": round(statistics.median(matched_hours)) if matched_hours else None,
        "gangnam_rows_per_academy_median": statistics.median(per_academy.values()) if per_academy else None,
        "gangnam_rows_per_academy_max": max(per_academy.values()) if per_academy else None,
        "responses_with_amount": gr["responses_with_amount"],
        "responses_total": gr["n_responses"],
        "high_confidence_matches(exact+core+branch)": me["tiers"].get("exact", 0) + me["tiers"].get("core", 0) + me["tiers"].get("branch", 0),
    }

    # 4) 영수증 샘플·표본 CSV·통계 저장
    receipts = make_receipts(me, by_uid, rows)
    json.dump(receipts, open(os.path.join(SAMPLE, "gangnam_receipts.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    if "seoul_seocho" in loaded:
        sample_csv(loaded["seoul_seocho"], os.path.join(SAMPLE, "seoul_seocho_20260101_sample.csv"))
    if "gyeonggi" in loaded:
        anseong = [r for r in loaded["gyeonggi"] if r.sgg == "안성"]
        seongnam = [r for r in loaded["gyeonggi"] if r.sgg == "성남"]
        sample_csv(anseong, os.path.join(SAMPLE, "gyeonggi_anseong_20260930_sample.csv"))
        sample_csv(seongnam, os.path.join(SAMPLE, "gyeonggi_seongnam_20260930_sample.csv"))

    json.dump(stats, open(os.path.join(OUT, "pilot_stats.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("[saved] data/pilot_stats.json, data/sample/*")


if __name__ == "__main__":
    main()
