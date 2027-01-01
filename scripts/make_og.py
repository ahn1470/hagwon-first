#!/usr/bin/env python3
"""OG 이미지(1200×630) 생성 — web/og.png(전체) + web/og/og-<slug>.png(지역 6장).

web/data/index.json 의 실측 수치를 그대로 그린다. (가짜 숫자·문구 없음)
"""
from __future__ import annotations

import json
import os

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = os.path.join(ROOT, "web", "fonts", "PretendardVariable.woff2")
OUT = os.path.join(ROOT, "web", "og.png")
OUT_DIR = os.path.join(ROOT, "web", "og")
INDEX = os.path.join(ROOT, "web", "data", "index.json")

PAPER = "#FBF9F4"
INK = "#141414"
INK2 = "#55524C"
RULE = "#D8D3C8"
MARKER = "#FFE45C"


def font(size: int, weight: str = "Regular"):
    f = ImageFont.truetype(FONT, size)
    try:
        f.set_variation_by_name(weight)
    except Exception:
        pass
    return f


def fmt(n):
    return "—" if n is None else f"{int(round(n)):,}"


def main():
    idx = json.load(open(INDEX, encoding="utf-8"))
    t = idx["totals"]
    W, H = 1200, 630

    # ── 전체 og ────────────────────────────────────────────────
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    L, R = 72, W - 72
    d.rectangle([L, 44, R, 48], fill=INK)
    d.line([L, H - 60, R, H - 60], fill=RULE, width=2)
    d.text((L, 66), "학원비 먼저", font=font(34, "ExtraBold"), fill=INK)
    cap = f"{idx['week_start']} 주 측정 · 출처: GenRank.com · 시도교육청 교습비 공시"
    f_cap = font(22, "Regular")
    d.text((R - d.textlength(cap, font=f_cap), 78), cap, font=f_cap, fill=INK2)

    d.text((L, 136), "AI가 추천한 학원,", font=font(76, "Black"), fill=INK)
    d.text((L, 226), "상담 전에 수강료부터", font=font(76, "Black"), fill=INK)

    f_big = font(42, "Bold")
    y = 356
    d.text((L, y), f"AI 6개 모델이 추천한 학원 이름 {t['entities']}개 중,", font=f_big, fill=INK)
    y2 = y + 62
    pre = "학원비 금액을 말해 준 곳은 "
    k = f"{t['entities_with_amount']}곳"
    x = L
    d.text((x, y2), pre, font=f_big, fill=INK)
    x += d.textlength(pre, font=f_big)
    kw = d.textlength(k, font=font(42, "Black"))
    d.rectangle([x - 4, y2 + 8, x + kw + 6, y2 + 58], fill=MARKER)
    d.text((x, y2), k, font=font(42, "Black"), fill=INK)
    x += kw
    d.text((x, y2), f" · 공시에서 찾은 서로 다른 학원 {t['matched_distinct']}곳", font=f_big, fill=INK)

    f_small = font(22, "Medium")
    d.text((L, H - 102), "AI 추천 학원의 공시 교습비를 반별 영수증으로 확인하고, 2~3곳을 나란히 비교해 인쇄합니다.", font=f_small, fill=INK2)
    d.text((L, H - 70), "AI 언급 수는 추천 빈도이며, 학원 품질·순위가 아닙니다. · GenRank 개발·영상 공모전 2027", font=f_small, fill=INK2)
    img.save(OUT, "PNG", optimize=True)
    print("[saved]", OUT, os.path.getsize(OUT), "bytes")

    # ── 지역 og 6장 ─────────────────────────────────────────────
    os.makedirs(OUT_DIR, exist_ok=True)
    for r in idx["regions"]:
        im = Image.new("RGB", (W, H), PAPER)
        dd = ImageDraw.Draw(im)
        dd.rectangle([L, 44, R, 48], fill=INK)
        dd.line([L, H - 60, R, H - 60], fill=RULE, width=2)
        dd.text((L, 66), "학원비 먼저", font=font(34, "ExtraBold"), fill=INK)
        cap = f"출처: GenRank.com · {idx['week_start']} 주 · 공시 {r['authority']} {r['as_of']} 기준"
        f_cap = font(20, "Regular")
        if dd.textlength(cap, font=f_cap) > 600:
            cap = f"{idx['week_start']} 주 · 공시 {r['as_of']} · 출처: GenRank.com"
        dd.text((R - dd.textlength(cap, font=f_cap), 78), cap, font=f_cap, fill=INK2)

        dd.text((L, 126), f"{r['name']} 수학학원", font=font(66, "Black"), fill=INK)
        dd.text((L, 208), f"“{r['question']}”", font=font(34, "Bold"), fill=INK2)

        f_l = font(34, "Bold")
        y = 292
        dd.text((L, y), f"AI 추천 학원 {r['n_entities']}개 → 공시에서 찾은 서로 다른 학원 {r['n_distinct_academies']}곳", font=f_l, fill=INK)
        dd.text((L, y + 50), f"공시 일치 {r['n_confirmed']} · 확인 필요 {r['n_check']} · 공시 미확인 {r['n_unmatched']}", font=f_l, fill=INK)
        dd.text((L, y + 100), f"답변 {r['responses_total']}편 중 학원별 금액을 말한 답 {r['responses_with_academy_amount']}편 (지역 중간값만 {r['responses_with_region_amount']}편)", font=f_l, fill=INK)

        # 형광펜 한 곳: 시간당 중앙값 비교
        f_hl = font(40, "Black")
        line = f"시간당 중앙값 {fmt(r['ai_hourly_median'])}원 vs 지역 전체 {fmt(r['baseline']['hourly_median'])}원"
        y3 = y + 168
        dd.rectangle([L - 4, y3 + 6, L + dd.textlength(line, font=f_hl) + 8, y3 + 56], fill=MARKER)
        dd.text((L, y3), line, font=f_hl, fill=INK)

        f_small = font(21, "Medium")
        dd.text((L, H - 100), f"공시 반별 영수증 · AI 6개 모델 언급 · 상담 질문지 · 비교 영수증 인쇄", font=f_small, fill=INK2)
        dd.text((L, H - 68), "AI 언급 수는 추천 빈도이며, 학원 품질·순위가 아닙니다. 공시에 없음 ≠ 나쁨.", font=f_small, fill=INK2)

        out = os.path.join(OUT_DIR, f"og-{r['slug']}.png")
        im.save(out, "PNG", optimize=True)
        print("[saved]", out, os.path.getsize(out), "bytes")


if __name__ == "__main__":
    main()
