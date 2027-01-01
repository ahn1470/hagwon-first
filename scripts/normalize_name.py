"""학원명 정규화·매칭 (v2) — GenRank AI 추천 이름 ↔ 시도교육청 공시 학원명.

v2에서 고친 것 (자체점검 지적)
  1. 괄호 안 지점명(`(신제주학원)`, `(분당수내분원)`, `(정자캠퍼스)` 등)을 버리지 않고
     지점 토큰으로 추출해 후보 점수에 반영한다. 괄호를 붙인 전체 이름이 공시명과
     같으면 완전 일치로 본다. (예: 소마사고력수학 (신제주학원) → 소마사고력수학신제주학원)
  2. `교습소` ↔ `학원` 처럼 업종만 다른 '핵심 이름 일치'는 확정 매칭하지 않는다.
     (예: 봉(BONG)수학교습소 → 봉수학학원 같은 무관한 타 학원 확정 매칭 차단)
  3. 동점 후보 정렬은 이름 가나다순이 아니라 AI 추천명의 지점 토큰과 일치하는 후보
     (학원명 → 주소 순) 우선으로 한다. (예: 유투엠 (정자캠퍼스) → 유투엠수원정자학원)
  4. 지점·수식어가 없는 '브랜드 단독 추천'(시대인재·미래탐구·두각·세정학원 등)은
     같은 지역(구/시)에 같은 브랜드 학원이 여럿이면 brand.siblings 로 계수해 돌려주고,
     화면에서 '같은 브랜드 N곳 중 대표'로 낮춘다.
  5. 같은 공시 학원에 여러 AI 행이 붙는 중복 매핑을 셀 수 있도록 uid 를 그대로 돌려준다.

점수 대역 (표시용 '이름 일치도')
  100  괄호 지점명까지 붙인 정규화 이름 완전 일치 / 정규화 이름 완전 일치
   97  괄호 지점명을 뺀 이름 완전 일치 (지점 토큰이 후보와 맞으면 가산)
   95  핵심 이름 일치 (업종 접미사만 다름, 같은 업종일 때만)
   90  지점 표기 제거 후 일치
   88  지역명까지 뗀 키 일치
   86/82  핵심 이름 앞부분 일치 (짧은 쪽 3자 이상, 길이비 0.5 이상)
   80/76  핵심·지역명 제거 이름 부분 포함 (3자 이상)
  + 지점 토큰 가산: 학원명 일치 30 · 주소 일치 18 · 토큰 분해 일치 16~24 · 앞뒤 2자 10/6
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Iterable

# 법인 표기 — 이름 앞뒤에 붙는 껍데기
_CORP_RE = re.compile(
    r"\(주\)|㈜|\(사\)|\(재\)|\(학\)|사단법인|재단법인|유한회사|학교법인|협동조합|주식회사|"
    r"\(유\)|유한책임회사"
)
# 괄호 부가어 — 내용을 캡처한다 (지점 토큰 추출용)
_PAREN_RE = re.compile(r"\(([^()]*)\)|\[([^\[\]]*)\]|（([^（）]*)）")
# 업종 접미사 — 핵심 이름을 뽑을 때만 제거한다. 과목명(수학·영어…)은 건드리지 않는다.
KIND_SUFFIXES = ("학교교과교습학원", "평생직업교육학원", "교습소", "학원")
# 지점·관 표기 꼬리 (예: "대치본관", "분당점", "2관", "압구정센터", "노형원")
_BRANCH_TAIL_RE = re.compile(
    r"(본관|본원|본점|지점|분원|분관|센터|캠퍼스|campus|직영점|영재관|고등관|중등관|초등관|입시관|학원관|점|관|(?<!학)원)$"
)
# 지역·동네 이름 (지점명으로 붙는 경우가 많아 branch/loose 키와 지점 토큰에서만 뗀다)
_REGION_TOKENS = sorted(
    [
        "대치동", "대치", "분당", "압구정", "서초", "강남", "송파", "목동", "잠실", "평촌", "일산",
        "수지", "죽전", "영통", "광교", "위례", "판교", "청담", "신사", "역삼", "삼성", "사당",
        "방배", "중계", "노원", "잠원", "반포", "개포", "도곡", "양재",
        # 성남 분당권
        "수내", "정자", "서현", "이매", "야탑", "삼평", "백현", "금곡", "구미", "판교",
        # 수원
        "매탄", "망포", "권선", "장안", "팔달", "천천", "조원", "호매실", "이의", "하동", "영화",
        # 제주
        "신제주", "제주", "노형", "아라", "연동", "이도", "화북", "삼화", "외도", "도련", "삼양",
        "봉개", "용담", "이호", "서귀포", "대정", "중문", "남원", "동홍",
        # 부산
        "사하", "동래", "사직", "해운대", "센텀", "명지", "화명", "온천", "연산", "거제",
        "수영", "남천", "광안", "대연", "우동", "좌동", "구서", "장전", "금정", "부산진",
        "연제", "영도", "기장", "정관",
    ],
    key=len, reverse=True,
)

# 괄호 안에서 지점 토큰이 아닌 것(기관 구분·부가 설명)
_PAREN_STOPWORDS = ("기관", "단체", "및", "고등부", "중등부", "초등부", "대입", "sky")


def _strip_parens(s: str) -> str:
    return _PAREN_RE.sub("", s)


def normalize_name(raw: str) -> str:
    """비교용 정규화 이름: NFKC → 소문자 → 법인표기·괄호 제거 → 공백/문장부호 제거."""
    if raw is None:
        return ""
    s = unicodedata.normalize("NFKC", str(raw)).lower()
    s = s.replace("㈜", "").replace("（", "(").replace("）", ")")
    s = _CORP_RE.sub("", s)
    s = _strip_parens(s)
    s = re.sub(r"\s+", "", s)
    s = _PUNCT_RE.sub("", s)
    return s


_PUNCT_RE = re.compile(r"[^0-9a-z가-힣]")


def full_norm(raw: str) -> str:
    """괄호 내용을 버리지 않은 정규화 이름. 예: '소마사고력수학 (신제주학원)' → '소마사고력수학신제주학원'."""
    if raw is None:
        return ""
    s = unicodedata.normalize("NFKC", str(raw)).lower()
    s = s.replace("㈜", "").replace("（", "(").replace("）", ")")
    s = _CORP_RE.sub("", s)

    def _keep(m):
        inner = m.group(1) if m.group(1) is not None else (m.group(2) if m.group(2) is not None else m.group(3))
        return inner or ""

    s = _PAREN_RE.sub(_keep, s)
    s = re.sub(r"\s+", "", s)
    return _PUNCT_RE.sub("", s)


def kind_of(raw: str) -> str:
    """이름 끝의 업종(학원/교습소). 없으면 빈 문자열."""
    s = normalize_name(raw)
    if s.endswith("교습소"):
        return "교습소"
    if s.endswith("학원"):
        return "학원"
    return ""


def _strip_kind(s: str) -> str:
    for suf in KIND_SUFFIXES:
        if s.endswith(suf) and len(s) > len(suf):
            return s[: -len(suf)]
    return s


def core_name(raw: str) -> str:
    """업종 접미사만 뗀 핵심 이름. 예: '금비수학학원' → '금비수학'."""
    return _strip_kind(normalize_name(raw))


def branch_key(raw: str) -> str:
    """지점·관 표기와 끝에 붙은 지역명을 떼고 업종 접미사까지 뗀 키.
    예: '탑티어학원 대치 본관' → '탑티어', '과사람학원 사하본원' → '과사람'.
    """
    s = normalize_name(raw)
    s = _BRANCH_TAIL_RE.sub("", s)
    for t in _REGION_TOKENS:
        if s.endswith(t) and len(s) > len(t) + 2:
            s2 = s[: -len(t)]
            if any(s2.endswith(k) for k in ("학원", "교습소")):
                s = s2
                break
    s = _strip_kind(s)
    s = _BRANCH_TAIL_RE.sub("", s)
    return s or core_name(raw)


def loose_key(raw: str) -> str:
    """지역명이 앞뒤에 붙은 이름까지 맞추기 위한 키.
    예: '대치세이노학원' → '세이노', '강남대성학원' → '대성'.
    """
    s = normalize_name(raw)
    s = _BRANCH_TAIL_RE.sub("", s)
    for t in _REGION_TOKENS:
        if s.startswith(t) and len(s) > len(t) + 1:
            s = s[len(t):]
            break
    for t in _REGION_TOKENS:
        if s.endswith(t) and len(s) > len(t) + 2 and any(s[: -len(t)].endswith(k) for k in ("학원", "교습소")):
            s = s[: -len(t)]
            break
    s = _strip_kind(s)
    s = _BRANCH_TAIL_RE.sub("", s)
    return s or core_name(raw)


def brand_key(raw: str) -> str:
    """꼬리 지점·지역명과 업종 접미사를 모두 뗀 브랜드 키.
    예: '해법수학교실 대치반포관' → '해법수학교실', '과사람학원 사하본원' → '과사람',
        '매쓰몽 (분당수내분원)' → '매쓰몽'.
    """
    s = normalize_name(raw)
    for _ in range(3):
        m = _BRANCH_TAIL_RE.search(s)
        if m and len(s) - len(m.group(0)) >= 2:
            s = s[: m.start()]
        else:
            break
    s = _strip_kind(s)
    changed = True
    while changed:
        changed = False
        for t in _REGION_TOKENS:
            if s.endswith(t) and len(s) - len(t) >= 2:
                s = s[: -len(t)]
                changed = True
                break
    s = _strip_kind(s)
    return s or core_name(raw)


def _clean_token(s: str) -> str:
    """괄호 지점 토큰 하나를 정리: 소문자화 → 등/및 꼬리 제거 → 업종 접미사 → 지점 접미사."""
    t = re.sub(r"\s+", "", unicodedata.normalize("NFKC", s or "").lower())
    t = _PUNCT_RE.sub("", t)
    t = re.sub(r"(등|및)$", "", t)
    if len(t) < 2:
        return ""
    t = _strip_kind(t)
    for _ in range(3):
        m = _BRANCH_TAIL_RE.search(t)
        if m and len(t) - len(m.group(0)) >= 2:
            t = t[: m.start()]
        else:
            break
    return t if len(t) >= 2 else ""


def paren_tokens(raw: str) -> list[str]:
    """괄호 안 내용에서 지점 토큰을 뽑는다. (영문 약자·기관 구분은 버린다)"""
    out: list[str] = []
    if not raw:
        return out
    s = unicodedata.normalize("NFKC", str(raw))
    for m in _PAREN_RE.finditer(s):
        grp = m.group(1) if m.group(1) is not None else (m.group(2) if m.group(2) is not None else m.group(3))
        for part in re.split(r"[/,·&]", grp or ""):
            p = re.sub(r"\s+", "", part).lower()
            if not p:
                continue
            if re.fullmatch(r"[a-z0-9.\-]+", p):
                continue  # KeyMembers·BONG·SA·sky 같은 영문 약자
            if any(w in p for w in _PAREN_STOPWORDS):
                continue
            t = _clean_token(p)
            if t and t not in out:
                out.append(t)
    return out


def trailing_tokens(raw: str) -> list[str]:
    """이름 꼬리에 붙은 지점 표기·지역명을 지점 토큰으로 뽑는다.
    예: '대치명인학원 분당캠퍼스' → ['분당'], '과사람학원 사하본원' → ['사하'],
        '해법수학교실 대치반포관' → ['반포', '대치'].
    """
    s = normalize_name(raw)
    if not s:
        return []
    toks: list[str] = []
    for _ in range(3):
        m = _BRANCH_TAIL_RE.search(s)
        if m and len(s) - len(m.group(0)) >= 2:
            s = s[: m.start()]
        else:
            break
    s = _strip_kind(s)
    changed = True
    while changed:
        changed = False
        for t in _REGION_TOKENS:
            if s.endswith(t) and len(s) - len(t) >= 2:
                if t not in toks:
                    toks.append(t)
                s = s[: -len(t)]
                changed = True
                break
    return toks


def query_branch_tokens(raw: str) -> list[str]:
    out = paren_tokens(raw)
    for t in trailing_tokens(raw):
        if t not in out:
            out.append(t)
    return out


def _token_hit(qt: str, name: str, addr: str) -> int:
    """지점 토큰 하나와 후보(학원명·주소)의 일치 정도."""
    if not qt:
        return 0
    if qt in name:
        return 30
    if qt in addr:
        return 18
    best = 0
    # 토큰을 두 동으로 나눠 한쪽은 이름·다른 쪽은 주소에 걸리는 경우 (예: '분당수내' → 분당(이름)+수내(주소))
    for i in range(2, len(qt) - 1):
        a, b = qt[:i], qt[i:]
        if len(a) < 2 or len(b) < 2:
            continue
        sa = 14 if a in name else (9 if a in addr else 0)
        sb = 14 if b in name else (9 if b in addr else 0)
        if sa and sb:
            best = max(best, sa + sb)
    if best:
        return best
    for part in ((qt[:2], qt[-2:]) if len(qt) > 2 else (qt,)):
        if len(part) >= 2 and part in name:
            return max(best, 10)
        if len(part) >= 2 and part in addr:
            best = max(best, 6)
    return best


@dataclass
class AcademyRef:
    """매칭 대상 최소 정보. 실제 레코드(과목 행)는 uid 로 원본을 찾는다."""
    uid: str                  # 학원 고유키 (업종|시군구|학원명|주소)
    name: str                 # 공시 학원명
    sgg: str = ""             # 시군구 (예: 강남구)
    sido: str = ""            # 시도 (예: 서울특별시)
    addr: str = ""
    kind: str = ""            # 학원 / 교습소 (공시 파일 구분)
    norm: str = ""
    core: str = ""
    branch: str = ""
    loose: str = ""
    kind_name: str = ""       # 이름 끝의 업종 (학원/교습소)
    tokens: list = field(default_factory=list)
    textn: str = ""           # 이름+주소 정규화 (지점 토큰 대조용)
    extra: dict = field(default_factory=dict)

    def __post_init__(self):
        self.norm = normalize_name(self.name)
        self.core = _strip_kind(self.norm)
        self.branch = branch_key(self.name)
        self.loose = loose_key(self.name)
        self.kind_name = kind_of(self.name) or self.kind
        self.tokens = []
        for t in paren_tokens(self.name) + trailing_tokens(self.name):
            if t not in self.tokens:
                self.tokens.append(t)
        self.textn = self.norm + "|" + re.sub(r"\s+", "", unicodedata.normalize("NFKC", self.addr or "").lower())


def _kind_ok(qkind: str, ckind: str) -> bool:
    """업종이 양쪽 다 확인되면 같아야 한다 (교습소 ↔ 학원 핵심 이름 일치 차단)."""
    if not qkind or not ckind:
        return True
    return qkind == ckind


class AcademyIndex:
    """정규화 키 인덱스 + 질의 매칭 (v2: 지점 토큰·업종·브랜드 형제 반영)."""

    def __init__(self, refs: Iterable[AcademyRef]):
        self.refs: list[AcademyRef] = list(refs)
        self.by_norm: dict[str, list[int]] = {}
        self.by_core: dict[str, list[int]] = {}
        self.by_branch: dict[str, list[int]] = {}
        self.by_loose: dict[str, list[int]] = {}
        for i, r in enumerate(self.refs):
            self.by_norm.setdefault(r.norm, []).append(i)
            if len(r.core) >= 2:
                self.by_core.setdefault(r.core, []).append(i)
            if len(r.branch) >= 2:
                self.by_branch.setdefault(r.branch, []).append(i)
            if len(r.loose) >= 2:
                self.by_loose.setdefault(r.loose, []).append(i)
        self._cores = [(i, r.core) for i, r in enumerate(self.refs) if len(r.core) >= 3]
        self._loose = [(i, r.loose) for i, r in enumerate(self.refs) if len(r.loose) >= 3]

    def match(self, query: str, sgg: str | None = None, limit: int = 12) -> dict:
        """질의 이름 하나를 매칭한다.

        반환: {"query":…, "tier": "exact|core|branch|loose|prefix|partial|none",
               "candidates": [{"uid","name","sgg","addr","score","base_score","token_score","why","kind"}…],
               "ambiguous": bool, "tokens": [...], "brand": {"key","siblings"} | None}
        """
        qn = normalize_name(query)
        qfull = full_norm(query)
        qc = _strip_kind(qn)
        qb = branch_key(query)
        ql = loose_key(query)
        qbrand = brand_key(query)
        qtokens = query_branch_tokens(query)
        qkind = kind_of(query)
        if not qn:
            return {"query": query, "tier": "none", "candidates": [], "ambiguous": False,
                    "tokens": [], "brand": None}

        base: dict[int, tuple[int, str]] = {}

        def put(i: int, sc: int, why: str):
            if i not in base or sc > base[i][0]:
                base[i] = (sc, why)

        if qfull and qfull != qn:
            for i in self.by_norm.get(qfull, []):
                put(i, 100, "괄호 지점명까지 붙인 이름 완전 일치")
        for i in self.by_norm.get(qn, []):
            put(i, 100 if qfull == qn else 97,
                "정규화 이름 일치" if qfull == qn else "괄호 지점명을 뺀 이름 일치")
        if len(qc) >= 2:
            for i in self.by_core.get(qc, []):
                if _kind_ok(qkind, self.refs[i].kind_name):
                    put(i, 95, "핵심 이름 일치(업종어만 다름)")
        if len(qb) >= 2:
            for i in self.by_branch.get(qb, []):
                if _kind_ok(qkind, self.refs[i].kind_name):
                    put(i, 90, "지점 표기 제거 후 일치")
        if len(ql) >= 2:
            for i in self.by_loose.get(ql, []):
                if _kind_ok(qkind, self.refs[i].kind_name):
                    put(i, 88, "지역명·지점 제거 후 일치")
        if len(qc) >= 3:
            for i, c in self._cores:
                if c == qc or not _kind_ok(qkind, self.refs[i].kind_name):
                    continue
                short, long_ = (qc, c) if len(qc) <= len(c) else (c, qc)
                ratio = len(short) / len(long_)
                if c.startswith(qc) and ratio >= 0.5:
                    put(i, 86, "핵심 이름 앞부분 일치")
                elif qc.startswith(c) and ratio >= 0.5:
                    put(i, 82, "핵심 이름 앞부분 일치")
                elif (qc in c or c in qc) and len(short) >= 3:
                    put(i, 80, "핵심 이름 부분 포함")
            for i, c in self._loose:
                if c == ql or not _kind_ok(qkind, self.refs[i].kind_name):
                    continue
                short, long_ = (ql, c) if len(ql) <= len(c) else (c, ql)
                ratio = len(short) / len(long_)
                if (c.startswith(ql) or ql.startswith(c)) and ratio >= 0.5:
                    put(i, 80, "지역명 뗀 이름 앞부분 일치")
                elif (ql in c or c in ql) and len(short) >= 3 and ratio >= 0.5:
                    put(i, 76, "지역명 뗀 이름 부분 포함")
        # 꼬리 지점·지역명을 뗀 브랜드 키가 후보 이름 안에 있으면 후보로 올린다
        # (예: '해법수학교실 대치반포관' → 해법수학교실반포학원, '과사람학원 사하본원' → 이트리즈과사람학원)
        if len(qbrand) >= 3 and qbrand != qc:
            for i, r in enumerate(self.refs):
                if i in base or not _kind_ok(qkind, r.kind_name):
                    continue
                c = r.core
                if len(c) >= 3 and (qbrand in c or (len(c) >= 3 and c in qbrand and len(c) / len(qbrand) >= 0.6)):
                    put(i, 82 if c.startswith(qbrand) else 80, "브랜드 이름 포함")
                elif len(r.loose) >= 3 and qbrand in r.loose:
                    put(i, 78, "브랜드 이름 포함")

        # 브랜드 단독 추천: 지점 토큰이 없고, 같은 지역에 같은 브랜드 형제가 여럿인가
        brand = None
        if not qtokens and len(qc) >= 2:
            sibs = [i for i, r in enumerate(self.refs) if qc in r.norm]
            if len(sibs) >= 2:
                brand = {"key": qc, "siblings": len(sibs)}
                for i in sibs:
                    if i not in base:
                        base[i] = (60, "같은 브랜드 형제 학원")

        scored = []
        for i, (bsc, why) in base.items():
            r = self.refs[i]
            ts = 0
            if qtokens:
                name_n = r.norm
                addr_n = re.sub(r"\s+", "", unicodedata.normalize("NFKC", r.addr or "").lower())
                for qt in qtokens:
                    ts = max(ts, _token_hit(qt, name_n, addr_n))
                # 공시 학원명에 붙은 괄호 지점 토큰도 대조 (예: '(분당점)더원학원')
                for ct in r.tokens:
                    for qt in qtokens:
                        if qt == ct or (len(ct) >= 2 and (ct in qt or qt in ct)):
                            ts = max(ts, 12)
            raw = bsc + ts
            if sgg and r.sgg and r.sgg != sgg:
                raw -= 30
                why += " / 시군구 불일치"
            scored.append({
                "uid": r.uid, "name": r.name, "sgg": r.sgg, "addr": r.addr,
                "kind": r.kind_name, "score": max(0, min(100, raw)), "raw_score": raw,
                "base_score": bsc, "token_score": ts, "why": why,
            })
        scored.sort(key=lambda x: (-x["raw_score"], -x["base_score"], -x["token_score"], x["name"]))
        scored = scored[:limit]

        if not scored or scored[0]["base_score"] < 70 or scored[0]["score"] < 70:
            return {"query": query, "tier": "none", "candidates": scored[:limit], "ambiguous": False,
                    "tokens": qtokens, "brand": brand, "token_mismatch": bool(qtokens)}

        top = scored[0]
        token_mismatch = bool(qtokens) and top["token_score"] == 0
        best = [c for c in scored if c["raw_score"] == top["raw_score"]]
        if top["token_score"] == 0:
            # 지점 토큰이 없으면 같은 점수 후보는 모두 대등(동명·형제)으로 본다
            best = [c for c in scored if c["score"] == top["score"]]
        distinct = {(c["name"], c["sgg"]) for c in best}
        ambiguous = len(distinct) > 1
        bsc = top["base_score"]
        if top["token_score"] >= 16 and bsc < 90:
            tier = "branch"  # 지점 토큰으로 특정
        else:
            tier = ("exact" if bsc >= 97 else
                    "core" if bsc >= 95 else
                    "branch" if bsc >= 90 else
                    "loose" if bsc >= 88 else
                    "prefix" if bsc >= 80 else "partial")
        return {"query": query, "tier": tier, "candidates": scored, "ambiguous": ambiguous,
                "tokens": qtokens, "brand": brand, "token_mismatch": token_mismatch}


# AI 답변 본문에서 "○○학원/교습소/어학원" 꼴만 1차 추출하는 보조 정규식.
# (GenRank 응답의 entities 배열이 있으면 그쪽을 우선한다.)
NAME_IN_TEXT_RE = re.compile(
    r"(?<![가-힣A-Za-z0-9])([가-힣A-Za-z0-9()·&\-]{2,28}?(?:학원|교습소|어학원))(?![가-힣A-Za-z0-9])"
)


def extract_names_from_text(text: str) -> list[str]:
    """답변 본문에서 업종 접미사가 붙은 이름 후보를 뽑는다(중복 제거, 순서 유지)."""
    seen, out = set(), []
    for m in NAME_IN_TEXT_RE.finditer(text or ""):
        t = m.group(1).strip()
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out
