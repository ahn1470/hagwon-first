#!/usr/bin/env python3
"""시도교육청 학원·교습소 교습비 공시 데이터 카탈로그(data/sources.json) 생성.

입력: data/raw/portal_metadata_20270101.json (2027-01-01 공공데이터포털 파일데이터 메타 실측)
      + 아래 VERIFIED 표(실제 내려받아 파싱한 파일·행 수·인코딩·비고)
실행: python3 scripts/build_sources.py
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
META = os.path.join(ROOT, "data", "raw", "portal_metadata_20270101.json")
OUT = os.path.join(ROOT, "data", "sources.json")

# 시도 → 교육청(포털 제공기관)
OFFICE = {
    "서울": "서울특별시교육청", "경기": "경기도교육청", "부산": "부산광역시교육청",
    "대구": "대구광역시교육청", "인천": "인천광역시교육청", "대전": "대전광역시교육청",
    "울산": "울산광역시교육청", "세종": "세종특별자치시교육청", "강원": "강원특별자치도교육청",
    "충북": "충청북도교육청", "충남": "충청남도교육청", "전북": "전북특별자치도교육청",
    "전남광주": "전남광주통합특별시교육청", "경북": "경상북도교육청", "경남": "경상남도교육청",
    "제주": "제주특별자치도교육청",
}
PK2SIDO = {
    "3044370": "서울", "3044325": "경기", "15015227": "부산", "15016662": "대구",
    "15005177": "대구", "15053529": "대구", "15053961": "인천", "15053960": "인천",
    "3041837": "인천", "15126548": "인천", "15029333": "대전", "15126426": "울산",
    "15126452": "세종", "15106705": "강원", "15029550": "강원", "15126367": "충북",
    "15015298": "충남", "15053372": "전북", "15053373": "전북", "15095323": "전남광주",
    "15126454": "전남광주", "15048352": "경북", "15048353": "경북", "15023653": "경남",
    "3044494": "제주", "15124486": "제주",
}

# 실측으로 직접 내려받아 파싱한 파일 (대조: 포털 표기 행 수와 실제 행 수가 다른 경우가 많다)
VERIFIED = {
    "3044370": {
        "status": "downloaded_parsed",
        "actual_rows_checked": 34595 + 42493 + 20500 + 30447,
        "as_of": "2026-01-01", "posted": "2026-01-30",
        "access_note": "포털 '다운로드(바로가기)' → 서울특별시교육청 사전정보공표 게시판(buseo.sen.go.kr, q_bbsSn=1328). "
                       "게시글 3건(학원 9개 파일 + 교습소 2개 파일), 로그인 없이 .xls 내려받기 가능.",
        "files": [
            {"name": "2026. 1. 1.기준 서울 내 학원 현황(강남구1).xls", "rows": 42493, "sheet": "강남구1"},
            {"name": "2026. 1. 1.기준 서울 내 학원 현황(강남구2).xls", "rows": 20500, "sheet": "강남구2"},
            {"name": "2026. 1. 1.기준 서울 내 학원 현황(서초구).xls", "rows": 34595, "sheet": "서초구"},
            {"name": "2026. 1. 1.기준 서울 내 교습소 현황(강남권).xls", "rows": 30447, "sheet": "5개 시트(강서·양천/영등포·구로·금천/동작·관악/강남·서초/강동·송파)"},
        ],
        "columns": ["학원명", "학원주소", "설립자-성명", "전화번호", "교습계열", "교습과정", "교습과목(반)", "정원",
                    "교습기간", "총교습시간(분)", "교습비", "모의고사비", "재료비", "급식비", "기숙사비", "차량비",
                    "피복비", "기타경비합계", "총교습비", "강사수"],
        "columns_gyoseupso": ["교습소명", "교습자-성명", "전화번호", "교습소주소", "분야구분", "교습계열", "교습과정",
                              "교습과목(반)", "정원", "총교습시간(분)", "교습비", "모의고사비", "재료비", "급식비",
                              "기숙사비", "차량비", "피복비", "기타경비합계", "총교습비"],
        "notes": ["포털 '전체 행 25'는 실제와 무관(표기 오류).",
                  "교습소 파일에는 교습기간 열이 없어 월 환산은 불가(시간당 단가는 가능).",
                  "교습기간에 '0개월 0일'·'0개월 5일' 같은 값이 일부 있어 월 환산에서 제외.",
                  "파일 기준일 2026-01-01로, 2027-01-01 현재 가장 오래된 시도 중 하나(약 1년 지연)."],
    },
    "3044325": {
        "status": "downloaded_parsed",
        "actual_rows_checked": 321296,
        "as_of": "2026-09-30", "posted": "2026-10-14",
        "access_note": "공공데이터포털 파일 다운로드(로그인 없이): selectFileDataDownload.do → fileDownload.do",
        "files": [{"name": "경기도교육청_경기도 학원 정보_20260930.xlsx", "rows": 321296, "size_bytes": 39442162,
                   "sheets": 31}],
        "columns": ["지역", "학원명", "학원종류", "분야구분", "주소", "설립자-성명", "전화번호", "교습계열",
                    "교습과정", "교습과목(반)", "정원", "교습기간", "총교습시간(분)", "교습비", "모의고사비",
                    "재료비", "급식비", "기숙사비", "차량비", "피복비", "총교습비", "강사수"],
        "notes": ["31개 시트 = 시·군 교육지원청(수원…가평). 시트마다 머리글 5행·22열, 3가지 머리글 변형.",
                  "포털 '전체 행 29,358'과 실제 321,296행이 크게 다름(포털 표기 오류).",
                  "학원만 있고 교습소는 별도 파일(경기도교육청 자료실 게시판, data.go.kr 미등록).",
                  "분기 갱신(차기 2027-01-29 예정)."],
    },
    "3044494": {"status": "downloaded_parsed", "actual_rows_checked": 13607, "as_of": "2026-10-20",
                "encoding": "cp949", "notes": ["CSV 27열. 교습기간·총교습시간(분)·교습비 있음. 학원만(교습소 별도 15124486)."]},
    "15048352": {"status": "downloaded_parsed", "actual_rows_checked": 31574, "as_of": "2025-09-17",
                 "encoding": "cp949", "notes": ["CSV 23열. 교습비·총교습시간 열이 없고 '총교습비'·'총교습비(시간당)'만 제공.",
                                               "파일명 기준일 2025-09-17로 1년 이상 지났음(포털 수정일 2026-09-21)."]},
    "15053372": {"status": "downloaded_parsed", "actual_rows_checked": 36257, "as_of": "2026-06-30",
                 "encoding": "cp949", "notes": ["CSV 25열. '총교습시간' 열 이름이 '(분)' 없이 옴. 교습기간·교습비 있음."]},
    "15015227": {"status": "downloaded_parsed", "actual_rows_checked": 81511, "as_of": "2026-06-15",
                 "encoding": "utf-8-sig", "notes": ["CSV 23열, 머리글에 공백이 섞임(' 교습비 '). 학원·교습소 통합.",
                                                  "교습기간 열 없음 → 월 환산 불가(시간당 단가는 가능)."]},
}


def main():
    meta = json.load(open(META, encoding="utf-8"))
    datasets = []
    for pk, m in meta.items():
        sido = PK2SIDO.get(pk, "")
        v = VERIFIED.get(pk, {})
        rec = {
            "pk": pk, "sido": sido, "office": OFFICE.get(sido, ""),
            "name": m["title"], "label": m["label"],
            "url": f"https://www.data.go.kr/data/{pk}/fileData.do",
            "format": m["ext"], "portal_rows": m["rows"],
            "portal_updated": m["mod"], "cycle": m["cycle"], "next_expected": m["next"] or None,
            "cost": m["cost"], "license": m["lic"], "provision": m["priv"],
            "status": v.get("status", "metadata_only"),
        }
        rec.update({k: v[k] for k in ("actual_rows_checked", "as_of", "posted", "access_note",
                                      "files", "columns", "columns_gyoseupso", "notes", "encoding")
                    if k in v})
        datasets.append(rec)
    datasets.sort(key=lambda x: (x["sido"], x["pk"]))

    by_status = {}
    for d in datasets:
        by_status[d["status"]] = by_status.get(d["status"], 0) + 1
    out = {
        "generated_at": "2027-01-01",
        "scope": "시도교육청 학원·교습소 교습비 공시(학원의 설립·운영 및 과외교습에 관한 법률 제15조의5)",
        "summary": {
            "offices": 16,
            "sido_covered": "17개 시도(전남·광주는 통합특별시교육청 1개 기관)",
            "file_datasets_listed": len(datasets),
            "by_status": by_status,
            "license_warning": "경남(15023653)은 공공저작물 제4유형(출처표시·상업적 이용금지·변경금지), "
                               "인천 동부(15053961·15053960)는 제1유형(출처표시). 나머지는 이용허락범위 제한 없음.",
        },
        "datasets": datasets,
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("wrote", OUT, "datasets", len(datasets), by_status)


if __name__ == "__main__":
    main()
