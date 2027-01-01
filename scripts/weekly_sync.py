#!/usr/bin/env python3
"""주간 갱신 — 새 주차 GenRank 결과를 받아 data/genrank/ 캐시를 새 파일명으로 저장한다.

- 키는 환경변수 GENRANK_API_KEY 로만 읽는다. 로그·파일·캐시 어디에도 키를 쓰지 않는다.
- 키가 없으면 아무 것도 하지 않고 0으로 끝난다(안전 종료).
- GitHub Actions 에서는 성공 시 GITHUB_ENV 에 GENRANK_WEEK=<측정 주> 를 남긴다.

호출: GET /questions/results?slugs=<6개 질문 slug>&language=ko  (1회)
"""
from __future__ import annotations

import datetime
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GR = os.path.join(ROOT, "data", "genrank")
CATEGORY = "services-education-math"
SLUGS = ["seoul-gangnam", "seoul-seocho", "gg-bundang", "gg-suwon", "jeju", "busan"]
QUESTION_SLUGS = [f"{CATEGORY}--{s}" for s in SLUGS]


def _latest_existing(slug: str):
    files = sorted(glob.glob(os.path.join(GR, f"{CATEGORY}--{slug}_*.json")))
    return files[-1] if files else None


def main() -> int:
    if os.environ.get("GENRANK_SYNC_DRY_RUN") == "1":
        print("[skip] GENRANK_SYNC_DRY_RUN=1 → API 를 호출하지 않습니다.")
        return 0
    key = os.environ.get("GENRANK_API_KEY", "")
    if not key:
        print("[skip] GENRANK_API_KEY 없음 → 주간 갱신을 건너뜁니다. (기존 캐시 유지)")
        return 0
    try:
        from genrank_client import fetch
    except Exception as ex:  # requests 미설치 등
        print("[error] genrank_client import 실패:", ex)
        return 1

    data = fetch("questions/results", {"slugs": ",".join(QUESTION_SLUGS), "language": "ko"},
                 cache_name=f"bulk_results_{datetime.date.today().isoformat()}.json")
    results = data.get("results") or []
    week = (data.get("meta") or {}).get("week_start") or (results[0].get("week_start") if results else None)
    if not week:
        # 응답에 주차가 없으면 결과 문서에서 찾는다
        for doc in results:
            if doc.get("week_start"):
                week = doc["week_start"]
                break
    if not week:
        print("[error] 응답에서 week_start 를 찾지 못했습니다. 기존 캐시를 유지합니다.")
        return 1

    by_slug = {}
    for doc in results:
        q = (doc.get("question") or {}).get("slug") or ""
        if "--" in q:
            by_slug[q.split("--")[-1]] = doc

    saved = 0
    for s in SLUGS:
        out = os.path.join(GR, f"{CATEGORY}--{s}_{week}.json")
        doc = by_slug.get(s)
        if doc is not None:
            doc = dict(doc)
            doc.setdefault("meta", {"api_version": "v2", "language": "ko", "methodology_version": doc.get("methodology_version")})
            doc["week_start"] = doc.get("week_start") or week
            with open(out, "w", encoding="utf-8") as f:
                json.dump(doc, f, ensure_ascii=False, indent=1)
            saved += 1
            print(f"[saved] {os.path.basename(out)}")
        else:
            # unchanged(변동 없음)로 결과에 빠진 지역 → 직전 주 캐시를 새 주 이름으로 이어 둔다
            prev = _latest_existing(s)
            if prev:
                doc = json.load(open(prev, encoding="utf-8"))
                doc["week_start"] = week
                with open(out, "w", encoding="utf-8") as f:
                    json.dump(doc, f, ensure_ascii=False, indent=1)
                print(f"[carry] {s}: 변동 없음 → {os.path.basename(prev)} 내용을 {os.path.basename(out)} 로 이어 둠")
            else:
                print(f"[warn] {s}: 결과도 이전 캐시도 없음")

    gh_env = os.environ.get("GITHUB_ENV")
    if gh_env:
        with open(gh_env, "a", encoding="utf-8") as f:
            f.write(f"GENRANK_WEEK={week}\n")
    print(f"[done] week_start={week} · 지역 {saved}/{len(SLUGS)}개 새 결과 저장")
    return 0


if __name__ == "__main__":
    sys.exit(main())
