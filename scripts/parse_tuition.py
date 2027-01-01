"""시도교육청 학원·교습소 교습비 공시 파일 파서 (파일럿).

지원 형식
- 서울특별시교육청: `학원 현황` .xls (한 시트/파일, 머리글 5행) / `교습소 현황` .xls (시트 여러 개, 머리글 5행)
- 경기도교육청: `경기도 학원 정보` .xlsx (31개 시트=시군, 머리글 5행, 시트마다 22열)

두 기관 모두 머리글 이름으로 열을 찾는다(열 순서 변경·빈 열에 견디게).
금액 단위: 원, 시간 단위: 분.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from typing import Iterator

SIDO_SEOUL = "서울특별시"
SIDO_GYEONGGI = "경기도"

# 서울·경기의 학원 시트에서 쓰는 머리글 → 표준 필드명
_HEADER_ALIASES = {
    "학원명": "name",
    "교습소명": "name",
    "학원주소": "addr",
    "교습소주소": "addr",
    "주소": "addr",
    "위치": "addr",
    "지역": "sgg",
    "학원종류": "academy_kind",
    "분야": "field",
    "분야구분": "field",
    "설립자-성명": "founder",
    "설립자(성명)": "founder",
    "교습자-성명": "founder",
    "전화번호": "tel",
    "교습계열": "gyeyeol",
    "교습계열명": "gyeyeol",
    "교습과정": "process",
    "교습과정명": "process",
    "교습과목(반)": "subject",
    "교습과목": "subject",
    "정원": "capacity",
    "정원합계": "capacity",
    "교습기간": "period",
    "총교습시간(분)": "minutes",
    "총교습시간": "minutes",
    "교습비": "tuition",
    "모의고사비": "mock",
    "재료비": "material",
    "교재비": "material",
    "급식비": "meal",
    "기숙사비": "dorm",
    "차량비": "vehicle",
    "피복비": "cloth",
    "기타경비합계": "extra",
    "총교습비": "total",
    "총교습비(시간당)": "hourly_given",
    "강사수": "teachers",
    "등록상태": "status",
}

MONEY_FIELDS = ("tuition", "mock", "material", "meal", "dorm", "vehicle", "cloth", "extra", "total")


@dataclass
class TuitionRow:
    sido: str
    sgg: str
    name: str
    addr: str
    tel: str
    kind: str          # 학원 / 교습소
    academy_kind: str  # 학교교과교습학원 / 평생직업교육학원 (경기) 또는 ""
    field: str
    gyeyeol: str
    process: str
    subject: str
    capacity: float | None
    period: str
    period_months: float | None
    minutes: float | None
    tuition: float | None
    total: float | None
    hourly_won: float | None     # 교습비 ÷ (총교습시간/60)
    monthly_won: float | None    # 교습기간 1개월 기준 환산 교습비(기간이 다르면 비례 환산)
    status: str                  # 등록상태 (개원/휴원/폐원 — 파일에 있을 때만)
    source: str                  # 파일 이름
    sheet: str
    row: int
    # 교습비 외 경비 항목(공시에 있을 때) — 영수증 상세 표시용
    mock: float | None = None
    material: float | None = None
    meal: float | None = None
    dorm: float | None = None
    vehicle: float | None = None
    cloth: float | None = None
    other: float | None = None

    def as_dict(self) -> dict:
        return asdict(self)


def _num(v) -> float | None:
    """'600000', '600,000', 600000.0, '0.0' 등을 숫자로. 빈칸·'-'는 None."""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(",", "").replace("원", "").replace(" ", "")
    if s in ("", "-", "nan", "None"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def parse_period_months(period: str | None) -> float | None:
    """'1개월 0일' → 1.0, '3개월 15일' → 3.49, '0개월 28일' → 28/30.4 = 0.92, '2주기준' → 14/30.4.

    v2: 1개월 미만 과정('0개월 N일')도 N / 30.4 개월로 환산한다(예전에는 버렸다).
    '0개월 0일'처럼 일수도 0이면 환산할 수 없어 None.
    """
    if not period:
        return None
    s = str(period).replace(" ", "")
    m = re.search(r"(\d+(?:\.\d+)?)개월(?:(\d+(?:\.\d+)?)일)?", s)
    if m:
        months = float(m.group(1))
        days = float(m.group(2) or 0)
        total = months + days / 30.4
        if total <= 0:
            return None
        return round(total, 4)
    m = re.search(r"(\d+(?:\.\d+)?)주", s)
    if m:
        w = float(m.group(1)) * 7.0 / 30.4
        return round(w, 4) if w > 0 else None
    return None


def _map_header(header_cells: list) -> dict[str, int]:
    """머리글 행 → {표준필드: 열번호}."""
    out = {}
    for idx, cell in enumerate(header_cells):
        h = re.sub(r"\s+", "", str(cell or "")).replace("\t", "")
        if h in _HEADER_ALIASES and _HEADER_ALIASES[h] not in out:
            out[_HEADER_ALIASES[h]] = idx
    return out


def _is_header_row(cells: list) -> bool:
    txt = [re.sub(r"\s+", "", str(c or "")) for c in cells]
    return "학원명" in txt or "교습소명" in txt


def _end_of_header_row(cells: list) -> int:
    """표준 머리글 다음에 '(단위: 원, 명)' 같은 각주 행을 건너뛰기 위해 머리글 행 번호 반환."""
    return 0


def _sgg_from_addr(addr: str) -> str:
    """'서울특별시 서초구 사임당로…' → '서초구'."""
    m = re.search(r"(?:특별시|광역시|특별자치시|도)\s+([가-힣]+?(?:구|시|군))", addr or "")
    return m.group(1) if m else ""


def _row_to_record(vals: list, colmap: dict[str, int], sido: str, sgg_hint: str,
                   kind: str, source: str, sheet: str, rowidx: int) -> TuitionRow | None:
    def g(field: str):
        i = colmap.get(field)
        if i is None or i >= len(vals):
            return None
        return vals[i]

    name = str(g("name") or "").strip()
    if not name:
        return None
    addr = str(g("addr") or "").strip()
    sgg = str(g("sgg") or "").strip() or _sgg_from_addr(addr) or sgg_hint
    period = str(g("period") or "").strip()
    minutes = _num(g("minutes"))
    tuition = _num(g("tuition"))
    total = _num(g("total"))
    if total is None and tuition is not None:
        # 총교습비 = 교습비 + 기타 경비 합계 (공시 양식)
        extras = sum((_num(g(f)) or 0) for f in ("mock", "material", "meal", "dorm", "vehicle", "cloth", "extra"))
        total = tuition + extras
    pm = parse_period_months(period)
    hourly_given = _num(g("hourly_given"))
    hourly = round(tuition / (minutes / 60.0), 1) if (tuition and minutes and minutes > 0) else (hourly_given if hourly_given else None)
    monthly = None
    if tuition is not None:
        if pm:
            monthly = round(tuition / pm, 1)
        elif kind == "교습소":
            # 서울 교습소 파일에는 교습기간 열이 없다(공시 양식상 교습비는 교습기간 단위 금액).
            monthly = None
    return TuitionRow(
        sido=sido, sgg=sgg, name=name, addr=addr, tel=str(g("tel") or "").strip(), kind=kind,
        academy_kind=str(g("academy_kind") or "").strip(), field=str(g("field") or "").strip(),
        gyeyeol=str(g("gyeyeol") or "").strip(), process=str(g("process") or "").strip(),
        subject=str(g("subject") or "").strip(), capacity=_num(g("capacity")),
        period=period, period_months=pm, minutes=minutes, tuition=tuition, total=total,
        hourly_won=hourly, monthly_won=monthly, status=str(g("status") or "").strip(),
        source=source, sheet=sheet, row=rowidx,
        mock=_num(g("mock")), material=_num(g("material")), meal=_num(g("meal")), dorm=_num(g("dorm")),
        vehicle=_num(g("vehicle")), cloth=_num(g("cloth")), other=_num(g("extra")),
    )


def load_seoul_xls(path: str, kind: str = "학원", source_name: str | None = None) -> Iterator[TuitionRow]:
    """서울특별시교육청 .xls (학원 또는 교습소). 시트마다 머리글 행을 찾는다."""
    import xlrd
    wb = xlrd.open_workbook(path)
    src = source_name or str(path).split("/")[-1]
    for sn in wb.sheet_names():
        ws = wb.sheet_by_name(sn)
        colmap = None
        sgg_hint = ""
        for r in range(ws.nrows):
            cells = [ws.cell_value(r, c) for c in range(ws.ncols)]
            if colmap is None:
                if _is_header_row(cells):
                    colmap = _map_header(cells)
                continue
            rec = _row_to_record(cells, colmap, SIDO_SEOUL, sgg_hint, kind, src, sn, r + 1)
            if rec is not None:
                yield rec


def load_gyeonggi_xlsx(path: str, source_name: str | None = None) -> Iterator[TuitionRow]:
    """경기도교육청 .xlsx (31개 시트=시군)."""
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    src = source_name or str(path).split("/")[-1]
    for sn in wb.sheetnames:
        ws = wb[sn]
        colmap = None
        for r, row in enumerate(ws.iter_rows(values_only=True), 1):
            vals = list(row)
            if colmap is None:
                if _is_header_row(vals):
                    colmap = _map_header(vals)
                continue
            rec = _row_to_record(vals, colmap, SIDO_GYEONGGI, sn, "학원", src, sn, r)
            if rec is not None:
                yield rec


def load_csv_generic(path: str, source_name: str | None = None, encoding: str | None = None) -> Iterator[TuitionRow]:
    """타 시도 CSV 초안 파서(제주·경북 등). 머리글 이름으로 열을 찾는다.

    파일마다 인코딩(CP949/EUC-KR/UTF-8)·머리글 위치가 달라 파일럿에서는 실제 확인한
    파일에만 쓴다. encoding 미지정 시 utf-8-sig → cp949 순으로 시도.
    """
    import csv
    encs = [encoding] if encoding else ["utf-8-sig", "cp949", "euc-kr"]
    last = None
    for enc in encs:
        try:
            with open(path, "r", encoding=enc, newline="") as f:
                rows = list(csv.reader(f))
            break
        except UnicodeDecodeError as e:
            last = e
            continue
    else:
        raise last  # type: ignore
    src = source_name or str(path).split("/")[-1]
    colmap = None
    for i, cells in enumerate(rows, 1):
        if colmap is None:
            if _is_header_row(cells):
                colmap = _map_header(cells)
            continue
        rec = _row_to_record(cells, colmap, "", "", "학원", src, "csv", i)
        if rec is not None:
            yield rec
