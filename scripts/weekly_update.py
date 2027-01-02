#!/usr/bin/env python3
"""「학원비 먼저」 주간 갱신 실행 스크립트 (v5).

매주 월요일 06:00 KST(UTC 일요일 21:00)에 도는 한 줄 실행기.
  1) scripts/weekly_sync.py      GenRank GET /questions/results?slugs=… 1회 → data/genrank/*_{새 주}.json
       (GENRANK_API_KEY 가 없으면 아무 것도 하지 않고 안전 종료 — 기존 캐시 유지)
  2) scripts/build_web_data.py   공시 원본 + GenRank 캐시 → web/data/*.json (네트워크 0)
  3) scripts/build_web.py        → dist/ 정적 SSG 489쪽 (홈·지역6·질문6·학원475·카테고리·404·sitemap)
  4) scripts/verify_web.py       Playwright ALL PASS (--skip-verify 로 생략)

사용
  python3 scripts/weekly_update.py --dry-run            # 아무것도 바꾸지 않고 단계·환경만 점검
  python3 scripts/weekly_update.py --base-url https://ahn1470.github.io/hagwon-first
  python3 scripts/weekly_update.py --skip-verify

GitHub Actions 에서는 .github/workflows/weekly-rebuild.yml (또는 이 권한이 없는 연결용 사본
scripts/github-workflows/weekly-rebuild.yml)이 같은 명령을 실행한다. 키는 오직
환경변수 GENRANK_API_KEY 로만 읽고 로그·파일 어디에도 쓰지 않는다.
"""
from __future__ import annotations

import argparse
import glob
import os
import py_compile
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")
STEPS = [
    ("weekly_sync.py", "GenRank 주간 결과 1회 호출 → data/genrank 캐시 (키 없으면 skip)"),
    ("build_web_data.py", "공시 원본 + GenRank 캐시 → web/data/*.json (네트워크 0)"),
    ("build_web.py", "→ dist/ 정적 SSG 489쪽 (홈·지역6·질문6·학원475·카테고리·404·sitemap)"),
    ("verify_web.py", "Playwright 자체검증 ALL PASS (--skip-verify 로 생략)"),
]


def _latest_cache_week() -> str:
    files = sorted(glob.glob(os.path.join(ROOT, "data", "genrank", "services-education-math--*_*.json")))
    weeks = set()
    for f in files:
        base = os.path.basename(f)
        if base.endswith(".json"):
            weeks.add(base.rsplit("_", 1)[-1].replace(".json", ""))
    return ", ".join(sorted(weeks)) or "(없음)"


def dry_run(base_url: str | None) -> int:
    print("[DRY-RUN] 주간 갱신 계획 — 아무 파일도 바꾸지 않습니다.")
    ok = True
    for i, (name, desc) in enumerate(STEPS, 1):
        path = os.path.join(SCRIPTS, name)
        exists = os.path.exists(path)
        try:
            if exists:
                py_compile.compile(path, doraise=True)
                syntax = "문법 OK"
            else:
                syntax = "없음"
        except py_compile.PyCompileError as ex:
            syntax = f"문법 오류: {ex}"
            ok = False
        if not exists:
            ok = False
        print(f"  {i}) scripts/{name:<20} {('존재' if exists else '없음')} · {syntax} — {desc}")
    has_key = bool(os.environ.get("GENRANK_API_KEY"))
    print(f"  · GENRANK_API_KEY: {'설정됨(값은 출력하지 않음)' if has_key else '없음 → 1) 단계가 안전하게 skip되고 기존 캐시로 재빌드'}")
    print(f"  · 캐시 측정 주(data/genrank): {_latest_cache_week()}")
    print(f"  · 공시 원본 data/raw: {len(glob.glob(os.path.join(ROOT, 'data', 'raw', '*'))) }개 파일")
    print(f"  · base-url: {base_url or 'https://ahn1470.github.io/hagwon-first'}")
    print("  · 실제 호출: GET /questions/results?slugs=services-education-math--…&language=ko 1회 (키가 있을 때만)")
    print("  · 런타임(브라우저) GenRank API 호출: 0회 (빌드 타임 캐시만 읽음)")
    print("DRY-RUN OK" if ok else "DRY-RUN FAILED")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="학원비 먼저 주간 갱신 (sync → data → build → verify)")
    ap.add_argument("--dry-run", action="store_true", help="아무것도 바꾸지 않고 단계·환경만 점검")
    ap.add_argument("--base-url", default="https://ahn1470.github.io/hagwon-first")
    ap.add_argument("--skip-verify", action="store_true", help="verify_web.py(Playwright) 생략")
    ap.add_argument("--skip-sync", action="store_true", help="weekly_sync.py 생략 (기존 캐시로만 재빌드)")
    args = ap.parse_args()

    if args.dry_run:
        return dry_run(args.base_url)

    env = dict(os.environ)
    env.setdefault("GENRANK_WEEK", env.get("GENRANK_WEEK", ""))

    # 1) GenRank 주간 결과 동기화 (키가 없으면 weekly_sync 가 스스로 skip)
    week = env.get("GENRANK_WEEK", "")
    if not args.skip_sync:
        r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "weekly_sync.py")], cwd=ROOT, env=env,
                           capture_output=True, text=True)
        sys.stdout.write(r.stdout)
        sys.stderr.write(r.stderr)
        if r.returncode != 0:
            print("[weekly_update] weekly_sync 실패 — 기존 캐시를 유지하고 중단합니다.", file=sys.stderr)
            return r.returncode
        for line in r.stdout.splitlines():
            if "[done] week_start=" in line:
                week = line.split("week_start=", 1)[1].split()[0]
    if week:
        env["GENRANK_WEEK"] = week
        print(f"[weekly_update] GENRANK_WEEK={week}")

    # 2) 데이터 재빌드 (네트워크 없음)
    for step, extra in (("build_web_data.py", []), ("build_web.py", ["--base-url", args.base_url])):
        r = subprocess.run([sys.executable, os.path.join(SCRIPTS, step)] + extra, cwd=ROOT, env=env)
        if r.returncode != 0:
            print(f"[weekly_update] {step} 실패", file=sys.stderr)
            return r.returncode

    # 3) 자체검증
    if not args.skip_verify:
        venv = dict(env, SITE_BASE_URL=args.base_url)
        r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "verify_web.py")], cwd=ROOT, env=venv)
        if r.returncode != 0:
            print("[weekly_update] verify_web.py 실패", file=sys.stderr)
            return r.returncode

    print("[weekly_update] 완료 — dist/ 재생성" + ("" if args.skip_verify else " · verify ALL PASS"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
