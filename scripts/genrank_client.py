#!/usr/bin/env python3
"""GenRank API v2 최소 클라이언트 (키는 환경변수 GENRANK_API_KEY 로만 읽는다).

- 키는 화면·로그·파일에 절대 쓰지 않는다. 이 모듈은 요청 헤더에만 넣는다.
- 응답은 data/genrank/<캐시이름>.json 으로 저장한다(원문 그대로, 키 없음).
- 문서: https://www.genrank.com/api/v2/docs.md (모든 라우트 GET, language=ko 필수)

예 (키가 환경에 있을 때만):
    python3 scripts/genrank_client.py categories --params '{"q":"학원","language":"ko"}' --cache categories_q_hagwon.json
    python3 scripts/genrank_client.py questions/services-education-math--seoul-gangnam/results --params '{"language":"ko"}' --cache qres_math_gangnam.json

주의: 2027-01-01 파일럿에서 이미 5회 호출해 캐시(data/genrank/)를 채웠다. 주간 동기화 때
      한도(분당 10·하루 100·월 1,000, 공모전 등록 계정은 분당 30·하루 1,000·월 10,000)를 확인하고
      호출 수를 세어 쓴다.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import requests

BASE = "https://www.genrank.com/api/v2"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "data", "genrank")


def fetch(path: str, params: dict | None = None, cache_name: str | None = None,
          timeout: int = 60) -> dict:
    """GET {BASE}/{path}?params → JSON. cache_name 이 있으면 data/genrank/ 에 저장."""
    key = os.environ.get("GENRANK_API_KEY", "")
    if not key:
        raise RuntimeError("GENRANK_API_KEY 가 환경에 없습니다. vault 의 named secret 을 주입해 실행하세요.")
    params = dict(params or {})
    params.setdefault("language", "ko")
    r = requests.get(f"{BASE}/{path.lstrip('/')}", params=params,
                     headers={"Authorization": f"Bearer {key}", "Accept": "application/json"},
                     timeout=timeout)
    if r.status_code != 200:
        raise RuntimeError(f"GenRank API {r.status_code}: {r.text[:300]}")
    data = r.json()
    if cache_name:
        os.makedirs(CACHE, exist_ok=True)
        json.dump(data, open(os.path.join(CACHE, cache_name), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
    return data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path", help="예: categories, categories/services-education-math/questions, questions/<slug>/results")
    ap.add_argument("--params", default="{}", help="JSON 문자열 (language 는 자동)")
    ap.add_argument("--cache", default=None, help="data/genrank/ 아래 저장 파일명")
    a = ap.parse_args()
    data = fetch(a.path, json.loads(a.params), a.cache)
    # 요약만 출력한다(전체는 캐시 파일).
    if isinstance(data, dict):
        print("keys:", list(data.keys())[:12])
        for k in ("total", "week_start", "status", "error", "code"):
            if k in data:
                print(k, "=", data[k])
    if a.cache:
        print("saved →", os.path.join(CACHE, a.cache))


if __name__ == "__main__":
    sys.exit(main())
