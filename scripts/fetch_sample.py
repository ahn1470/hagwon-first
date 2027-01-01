#!/usr/bin/env python3
"""시도교육청 학원·교습소 교습비 공시 파일 다운로드 (파일럿, 로그인·키 불필요).

실측으로 확인한 두 경로만 쓴다.
1) 공공데이터포털 파일데이터 (경기·제주·경북·전북·부산)
   POST https://www.data.go.kr/tcs/dss/selectFileDataDownload.do
        (publicDataPk, publicDataDetailPk, atchFileId='', fileDetailSn=1, publicDataTyCode=PR0051)
   → 응답 JSON 의 atchFileId 로
   GET  https://www.data.go.kr/cmm/cmm/fileDownload.do?atchFileId=…&fileDetailSn=1&dataNm=…
2) 서울특별시교육청 사전정보공표 게시판 (buseo.sen.go.kr) 첨부 .xls
   게시글 HTML 의 /component/file/ND_fileDownload.do?q_fileSn=…&q_fileId=… 링크

서버 예절: 요청 사이 1초 대기, 파일당 1회 요청. 받은 파일은 data/raw/ 에 두고
  data/raw/manifest.json 에 출처·기준일·크기·sha256 을 남긴다. (raw 파일은 git 에 올리지 않는다)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
import urllib.parse
from datetime import datetime, timezone

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
MANIFEST = os.path.join(RAW, "manifest.json")

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124 Safari/537.36")

# ── 경로 1: 공공데이터포털 파일데이터 ────────────────────────────────────────────
DATAGOKR = {
    "gyeonggi_20260930": {
        "pk": "3044325",
        "detail_pk": "uddi:368d931c-dc39-4acd-8cc1-f89e7d2b07b9",
        "sido": "경기도", "office": "경기도교육청",
        "title": "경기도교육청_경기도 학원 정보",
        "as_of": "2026-09-30", "updated": "2026-10-29",
        "format": "XLSX", "license": "이용허락범위 제한 없음(무료)",
        "page": "https://www.data.go.kr/data/3044325/fileData.do",
        "filename": "gyeonggi_hagwon_20260930.xlsx",
    },
    "jeju_20261020": {
        "pk": "3044494",
        "detail_pk": "uddi:aeaf1e59-62ff-416f-bdc5-c6eca0beb208_202003111541",
        "sido": "제주특별자치도", "office": "제주특별자치도교육청",
        "title": "제주특별자치도교육청_학원현황",
        "as_of": "2026-10-20", "updated": "2026-12-16",
        "format": "CSV", "license": "이용허락범위 제한 없음(무료)",
        "page": "https://www.data.go.kr/data/3044494/fileData.do",
        "filename": "jeju_hagwon_20261020.csv",
    },
    "gyeongbuk_20250917": {
        "pk": "15048352",
        "detail_pk": "uddi:d2ec604c-6ab5-4539-a7ce-867550f16e34",
        "sido": "경상북도", "office": "경상북도교육청",
        "title": "경상북도교육청_학원 현황",
        "as_of": "2025-09-17", "updated": "2026-09-21",
        "format": "CSV", "license": "이용허락범위 제한 없음(무료)",
        "page": "https://www.data.go.kr/data/15048352/fileData.do",
        "filename": "gyeongbuk_hagwon_20250917.csv",
    },
    "jeonbuk_20260630": {
        "pk": "15053372",
        "detail_pk": "uddi:99867abd-833f-455e-87d3-9e4ab65fc256",
        "sido": "전북특별자치도", "office": "전북특별자치도교육청",
        "title": "전북특별자치도교육청_학원현황",
        "as_of": "2026-06-30", "updated": "2026-12-17",
        "format": "CSV", "license": "이용허락범위 제한 없음(무료)",
        "page": "https://www.data.go.kr/data/15053372/fileData.do",
        "filename": "jeonbuk_hagwon_20260630.csv",
    },
    "busan_20260615": {
        "pk": "15015227",
        "detail_pk": "uddi:8091544d-7e7d-45ce-83bc-a8cc258f0423",
        "sido": "부산광역시", "office": "부산광역시교육청",
        "title": "부산광역시교육청 학원 및 교습소 현황",
        "as_of": "2026-06-15", "updated": "2026-06-16",
        "format": "CSV", "license": "이용허락범위 제한 없음(무료)",
        "page": "https://www.data.go.kr/data/15015227/fileData.do",
        "filename": "busan_hagwon_20260615.csv",
    },
}

# ── 경로 2: 서울특별시교육청 사전정보공표(2026.1.1 기준, 2026-01-30 게시) ─────────────
# 게시글: https://buseo.sen.go.kr/buseo/bu14/user/bbs/BD_selectBbs.do?q_bbsDocNo=<doc>&q_bbsSn=1328
SEOUL_BOARD = "https://buseo.sen.go.kr/buseo/bu14/user/bbs/BD_selectBbs.do"
SEOUL = {
    "seoul_gangnam1_20260101": {
        "doc": "20260130171732114", "file_sn": "2233296",
        "file_id": "23d315d6-8c39-4ca4-bae0-85f669390b6e",
        "title": "2026. 1. 1.기준 서울 내 학원 현황(강남구1).xls",
        "sido": "서울특별시", "office": "서울특별시교육청",
        "as_of": "2026-01-01", "updated": "2026-01-30",
        "format": "XLS", "license": "이용허락범위 제한 없음(무료, 공공데이터포털 3044370 안내)",
        "page": "https://buseo.sen.go.kr/buseo/bu14/user/bbs/BD_selectBbsList.do?q_bbsSn=1328",
        "filename": "seoul_gangnam1_20260101.xls",
    },
    "seoul_gangnam2_20260101": {
        "doc": "20260130171732114", "file_sn": "2233296",
        "file_id": "312efd28-9361-44e7-98a6-437f2879114a",
        "title": "2026. 1. 1.기준 서울 내 학원 현황(강남구2).xls",
        "sido": "서울특별시", "office": "서울특별시교육청",
        "as_of": "2026-01-01", "updated": "2026-01-30",
        "format": "XLS", "license": "이용허락범위 제한 없음(무료, 공공데이터포털 3044370 안내)",
        "page": "https://buseo.sen.go.kr/buseo/bu14/user/bbs/BD_selectBbsList.do?q_bbsSn=1328",
        "filename": "seoul_gangnam2_20260101.xls",
    },
    "seoul_seocho_20260101": {
        "doc": "20260130171732114", "file_sn": "2233296",
        "file_id": "f2cd622d-ea3f-4a29-9c4b-92f511c30d80",
        "title": "2026. 1. 1.기준 서울 내 학원 현황(서초구).xls",
        "sido": "서울특별시", "office": "서울특별시교육청",
        "as_of": "2026-01-01", "updated": "2026-01-30",
        "format": "XLS", "license": "이용허락범위 제한 없음(무료, 공공데이터포털 3044370 안내)",
        "page": "https://buseo.sen.go.kr/buseo/bu14/user/bbs/BD_selectBbsList.do?q_bbsSn=1328",
        "filename": "seoul_seocho_20260101.xls",
    },
    "seoul_gyoseupso_gangnam_20260101": {
        "doc": "20260130173553025", "file_sn": "2233298",
        "file_id": "81c5b1f8-1166-455b-8934-9ba587f52dd6",
        "title": "2026. 1. 1.기준 서울 내 교습소 현황(강남권).xls",
        "sido": "서울특별시", "office": "서울특별시교육청",
        "as_of": "2026-01-01", "updated": "2026-01-30",
        "format": "XLS", "license": "이용허락범위 제한 없음(무료, 공공데이터포털 3044370 안내)",
        "page": "https://buseo.sen.go.kr/buseo/bu14/user/bbs/BD_selectBbsList.do?q_bbsSn=1328",
        "filename": "seoul_gyoseupso_gangnam_20260101.xls",
    },
}


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _save_manifest(key: str, meta: dict, path: str, url: str):
    os.makedirs(RAW, exist_ok=True)
    man = {}
    if os.path.exists(MANIFEST):
        man = json.load(open(MANIFEST, encoding="utf-8"))
    man[key] = dict(meta, url=url, path=os.path.relpath(path, ROOT),
                    bytes=os.path.getsize(path), sha256=_sha256(path),
                    downloaded_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    json.dump(man, open(MANIFEST, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def fetch_datagokr(key: str, meta: dict) -> str:
    dest = os.path.join(RAW, meta["filename"])
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        print(f"[skip] {key}: already {dest}")
        return dest
    s = requests.Session()
    s.headers.update({"User-Agent": UA})
    r = s.post("https://www.data.go.kr/tcs/dss/selectFileDataDownload.do",
               data={"publicDataDetailPk": meta["detail_pk"], "publicDataPk": meta["pk"],
                     "atchFileId": "", "fileDetailSn": "1", "publicDataTyCode": "PR0051"},
               headers={"X-Requested-With": "XMLHttpRequest",
                        "Referer": meta["page"]}, timeout=40)
    j = r.json()
    if not j.get("status"):
        raise RuntimeError(f"{key}: {j.get('error') or j.get('errorDc') or 'download api refused'}")
    atch, sn = j["atchFileId"], j.get("fileDetailSn", "1")
    nm = urllib.parse.quote(j["dataSetFileDetailInfo"].get("dataNm") or meta["title"])
    url = (f"https://www.data.go.kr/cmm/cmm/fileDownload.do?atchFileId={atch}"
           f"&fileDetailSn={sn}&dataNm={nm}")
    with s.get(url, headers={"Referer": meta["page"]}, stream=True, timeout=280) as resp:
        resp.raise_for_status()
        tmp = dest + ".part"
        with open(tmp, "wb") as f:
            for chunk in resp.iter_content(1 << 20):
                f.write(chunk)
    os.replace(tmp, dest)
    _save_manifest(key, dict(meta, dataNm=j["dataSetFileDetailInfo"].get("dataNm")), dest, url)
    print(f"[ok] {key}: {os.path.getsize(dest):,} bytes → {dest}")
    return dest


def fetch_seoul(key: str, meta: dict) -> str:
    dest = os.path.join(RAW, meta["filename"])
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        print(f"[skip] {key}: already {dest}")
        return dest
    s = requests.Session()
    s.headers.update({"User-Agent": UA})
    url = ("https://buseo.sen.go.kr/component/file/ND_fileDownload.do"
           f"?q_fileSn={meta['file_sn']}&q_fileId={meta['file_id']}")
    ref = f"{SEOUL_BOARD}?q_bbsDocNo={meta['doc']}&q_bbsSn=1328"
    with s.get(url, headers={"Referer": ref}, stream=True, timeout=280) as resp:
        resp.raise_for_status()
        tmp = dest + ".part"
        with open(tmp, "wb") as f:
            for chunk in resp.iter_content(1 << 20):
                f.write(chunk)
    os.replace(tmp, dest)
    _save_manifest(key, meta, dest, url)
    print(f"[ok] {key}: {os.path.getsize(dest):,} bytes → {dest}")
    return dest


def main():
    ap = argparse.ArgumentParser(description="학원 교습비 공시 파일 다운로드(파일럿)")
    ap.add_argument("--datasets", nargs="*", default=["gyeonggi_20260930", "seoul_gangnam1_20260101",
                                                      "seoul_gangnam2_20260101", "seoul_seocho_20260101",
                                                      "seoul_gyoseupso_gangnam_20260101"])
    ap.add_argument("--all", action="store_true", help="등록된 모든 데이터셋 받기")
    args = ap.parse_args()
    keys = list(DATAGOKR) + list(SEOUL) if args.all else args.datasets
    for k in keys:
        if k in DATAGOKR:
            fetch_datagokr(k, DATAGOKR[k])
        elif k in SEOUL:
            fetch_seoul(k, SEOUL[k])
        else:
            print(f"[warn] unknown dataset {k}")
            continue
        time.sleep(1.0)


if __name__ == "__main__":
    main()
