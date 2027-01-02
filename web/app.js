'use strict';
/* 「학원비 먼저」 v2 — 정적 웹앱 (외부 라이브러리 없음, API 키 없음)
   데이터: data/index.json, data/region-<slug>.json (빌드 타임 생성)
   v2: 데스크톱 2단(우측 영수증 패널 상시) · 대비 영수증 · 검색·필터·정렬 URL 반영 ·
       GenRank 원문 링크(행마다) · 상담 .ics · 링크 복사 · 내가 본 학원 저장 */
(function () {
  const PAGE_SIZE = 20;
  const COURSE_PAGE = 20;
  const DEFAULT_REGION = 'seoul-gangnam';
  const LS_CHECK = 'hagwon-first-checklist-v1';
  const LS_MEMO = 'hagwon-first-memo-v1';
  const LS_VISITED = 'hagwon-first-visited-v1';
  const LS_WEEK = 'hagwon-first-week-v1';
  const LS_SAVED = 'hagwon-first-saved-v1';
  const DESKTOP_MQ = '(min-width: 1024px)';

  const AMOUNT_SRC = '(?:\\d[\\d,]*(?:\\.\\d+)?\\s*(?:억|만|천)\\s*)+(?:\\d[\\d,]*(?:\\.\\d+)?\\s*)?원|\\d[\\d,]*(?:\\.\\d+)?\\s*원';

  const CHECKLIST = [
    '교습비 외에 따로 내는 비용(교재비·모의고사비·차량비·급식비)이 있나요?',
    '교재비는 별도인가요? 한 달에 실제로 나가는 총액은 얼마인가요?',
    '환불 규정은 어떻게 되나요? 중도에 그만두면 어떻게 정산되나요?',
    '결석하면 보강이 가능한가요? 보강은 어떤 방식으로 하나요?',
    '반 정원은 몇 명인가요? 지금 반에 학생이 몇 명 있나요?',
    '진도와 시험 대비는 어떻게 하나요? 학교 내신·모의고사 대비 자료가 있나요?',
    '담임 선생님은 누구이고, 학기 중에 바뀌는 일이 있나요?',
    '형제·다자녀 할인이나 재등록 할인이 있나요?'
  ];

  const state = {
    index: null,
    regionSlug: null,
    regionDoc: null,
    regionCache: {},
    query: '',
    filter: 'all',
    sort: 'mentions',
    limit: PAGE_SIZE,
    compare: [],
    drawerId: null,
    drawerExplicit: false,
    drawerAlt: 0,
    drawerLimit: COURSE_PAGE,
    compareOpen: false,
    stateMode: null,
    isDesktop: false,
    savedOpen: false,
    _retry: null,
    eventsBound: false
  };

  const $ = (sel, root) => (root || document).querySelector(sel);
  const $$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));

  // v5: 첫 화면 시뮬레이터(#bill-sim)와 목록(#controls)을 함께 보이거나 숨긴다 (오류·상태 화면에서)
  function setInteractiveVisible(on) {
    const controls = $('#controls'); if (controls) controls.hidden = !on;
    const sim = $('#bill-sim'); if (sim) sim.hidden = !on;
  }

  // ── 형식 도우미 ──────────────────────────────────────────────
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    }[c]));
  }
  function fmt(n) {
    return n == null ? '—' : Number(n).toLocaleString('ko-KR');
  }
  function wonFmt(n) { return n == null ? '—' : fmt(n) + '원'; }
  function hrFmt(n) { return n == null ? '—' : fmt(Math.round(n)) + '원/시간'; }
  function signed(n) { return (n > 0 ? '+' : '') + fmt(n); }
  function pct(n) { return (n > 0 ? '+' : '') + n.toFixed(1) + '%'; }

  function hlAmounts(text) {
    const safe = esc(text);
    const re = new RegExp(AMOUNT_SRC, 'g');
    return safe.replace(re, '<mark class="amt">$&</mark>');
  }
  function softName(name) {
    return esc(name).replace(/([가-힣])(\d)/g, '$1<wbr>$2');
  }
  function statusClass(s) {
    return s === 'confirmed' ? 'ok' : s === 'check' ? 'warn' : 'bad';
  }
  function regionMeta(slug) {
    return (state.index && state.index.regions.find((x) => x.slug === slug)) || null;
  }
  function regionShort(slug) {
    const m = regionMeta(slug);
    return m ? m.short : slug;
  }
  function findEntity(id) {
    if (!state.regionDoc) return null;
    return state.regionDoc.entities.find((e) => e.id === id) || null;
  }
  function candidatesOf(ent) {
    if (!ent) return [];
    return [ent.academy].concat(ent.alts || []).filter(Boolean);
  }
  function currentAcademy() {
    const ent = state.drawerId ? findEntity(state.drawerId) : null;
    if (!ent) return null;
    const cands = candidatesOf(ent);
    return cands[state.drawerAlt] || cands[0] || null;
  }

  // ── 데이터 불러오기 ──────────────────────────────────────────
  async function loadIndex() {
    if (state.index) return state.index;
    const res = await fetch('data/index.json', { cache: 'no-cache' });
    if (!res.ok) throw new Error('index ' + res.status);
    return res.json();
  }
  async function loadRegion(slug) {
    if (state.regionCache[slug]) return state.regionCache[slug];
    const res = await fetch('data/region-' + encodeURIComponent(slug) + '.json', { cache: 'no-cache' });
    if (!res.ok) throw new Error('region HTTP ' + res.status);
    let doc;
    try { doc = await res.json(); } catch (e) { throw new Error('region JSON 형식 오류'); }
    if (!doc || !Array.isArray(doc.entities)) throw new Error('region 데이터 비어 있음');
    state.regionCache[slug] = doc;
    return doc;
  }

  // ── 상태 안내: 로딩 스켈레톤 · 실패 · 오프라인 ──────────────────
  function skeletonHtml() {
    let s = '';
    for (let i = 0; i < 5; i++) {
      s += '<li class="entry skeleton-entry" aria-hidden="true">' +
        '<span class="sk sk-title"></span><span class="sk sk-line"></span><span class="sk sk-line sk-short"></span><span class="sk sk-foot"></span>' +
      '</li>';
    }
    return s;
  }
  function renderSkeleton() {
    const listEl = $('#list');
    if (!listEl) return;
    listEl.setAttribute('aria-busy', 'true');
    listEl.innerHTML = skeletonHtml();
    const note = $('#load-note');
    if (note) { note.hidden = false; note.className = 'load-note'; note.textContent = '공시 영수증을 불러오는 중…'; }
    const lc = $('#list-count'); if (lc) lc.textContent = '불러오는 중…';
    const more = $('#more-btn'); if (more) more.hidden = true;
  }
  function hideLoadNote() {
    const note = $('#load-note');
    if (note) { note.hidden = true; note.textContent = ''; }
    const listEl = $('#list'); if (listEl) listEl.removeAttribute('aria-busy');
  }
  function renderLoadError(slug, err) {
    const offline = typeof navigator !== 'undefined' && navigator.onLine === false;
    const listEl = $('#list');
    const note = $('#load-note'); if (note) note.hidden = true;
    const lc = $('#list-count'); if (lc) lc.textContent = '불러오지 못했습니다';
    const more = $('#more-btn'); if (more) more.hidden = true;
    if (!listEl) return;
    listEl.innerHTML =
      '<li class="entry load-error" role="alert">' +
        '<p class="load-error-title">' + (offline ? '오프라인 상태입니다 — 인터넷 연결을 확인해 주세요.' : '영수증 데이터를 불러오지 못했습니다.') + '</p>' +
        '<p class="load-error-body">' + (offline
          ? '인터넷에 연결되면 자동으로 다시 불러옵니다. 지금은 아래 정적 영수증 페이지에서 같은 공시 내용을 볼 수 있습니다.'
          : '잠시 뒤 다시 시도해 주세요. 문제가 계속되면 새로고침하거나, 아래 정적 영수증 페이지에서 같은 공시 내용을 볼 수 있습니다.') + '</p>' +
        '<div class="load-error-actions">' +
          '<button type="button" class="btn btn-primary" data-retry="1">다시 시도</button>' +
          '<a class="btn btn-secondary" href="r/' + esc(slug) + '/">지역 정적 페이지</a>' +
          '<a class="btn btn-secondary" href="c/services-education-math/">전체 정적 목록</a>' +
        '</div>' +
        '<p class="caption">오류 내용: ' + esc(err && err.message ? err.message : '데이터 요청 실패') + ' · 출처: GenRank.com ' + esc(state.index ? state.index.week_start : '2026-12-27') + ' 주</p>' +
      '</li>';
    state._retry = function () { switchRegion(slug); };
  }
  function renderInitError() {
    const offline = typeof navigator !== 'undefined' && navigator.onLine === false;
    state.stateMode = 'runtime-error';
    const box = $('#state-screen');
    setInteractiveVisible(false);
    if (!box) return;
    box.innerHTML =
      '<div class="state-box" role="alert">' +
        '<p class="caption">오류 안내</p>' +
        '<h2>' + (offline ? '오프라인 상태입니다.' : '데이터를 불러오지 못했습니다.') + '</h2>' +
        '<p>' + (offline
          ? '인터넷에 연결되면 자동으로 다시 불러옵니다. 연결 전에도 아래 정적 목록에서는 475개 학원 영수증을 볼 수 있습니다.'
          : '잠시 뒤 다시 시도해 주세요. 계속되면 새로고침하거나 아래 정적 목록을 이용해 주세요.') + '</p>' +
        '<div class="actions">' +
          '<button type="button" class="btn btn-primary" data-init-retry="1">다시 시도</button>' +
          '<a class="btn btn-secondary" href="c/services-education-math/">정적 학원 목록</a>' +
        '</div>' +
      '</div>';
    box.hidden = false;
  }

  // ── 상담 견적 검증기 대상(공시 수치) ───────────────────────────
  function quoteTargetFor(ent, ac) {
    const doc = state.regionDoc;
    const meta = regionMeta(state.regionSlug);
    const b = doc.baseline || {};
    let note = '';
    if (!ac) note = '공시에서 학원을 찾지 못해 지역 보습 중앙값으로 대조합니다.';
    else if (ent && ent.brand) note = '같은 브랜드 ' + ent.brand.siblings + '곳 중 대표 1곳의 공시 금액 기준입니다. 상담할 지점이 맞는지 확인하세요.';
    else if (ent && ent.status === 'check') note = '이름 일부 일치·확인 필요 학원의 공시 금액 기준입니다.';
    return {
      name: ac ? ac.name : (ent ? ent.name : meta.name + ' 지역 보습'),
      regionName: meta.name, authority: doc.disclosure.authority, asOf: doc.disclosure.as_of, week: doc.week_start,
      monthlyMedian: ac ? ac.monthly_median : null,
      monthlyN: ac ? ac.monthly_n : null,
      monthlyBasis: ac && ac.monthly_median == null ? (ac.monthly_basis || '공시 파일에 교습기간 항목 없음') : null,
      hourlyMedian: ac ? ac.hourly_median : null,
      hourlyN: ac ? ac.hourly_n : null,
      hourlyMin: ac ? ac.hourly_min : null,
      hourlyMax: ac ? ac.hourly_max : null,
      rowCount: ac ? ac.row_count : null,
      extraRows: ac ? ac.extra_rows : null,
      extraMax: ac ? ac.extra_max : null,
      baselineMonthly: b.monthly_median != null ? b.monthly_median : null,
      baselineMonthlyN: b.monthly_rows != null ? b.monthly_rows : null,
      baselineHourly: b.hourly_median != null ? b.hourly_median : null,
      baselineLabel: b.label || '지역 보습',
      note: note
    };
  }

  // ── 저장한 학원 (localStorage) ───────────────────────────────
  function readSaved() {
    try {
      const v = JSON.parse(localStorage.getItem(LS_SAVED) || '[]');
      return Array.isArray(v) ? v : [];
    } catch (e) { return []; }
  }
  function writeSaved(list) {
    try { localStorage.setItem(LS_SAVED, JSON.stringify(list.slice(0, 40))); } catch (e) {}
    updateSavedBadge();
  }
  function isSaved(region, id) {
    return readSaved().some((x) => x.region === region && x.id === id);
  }
  function toggleSaved(ent) {
    if (!ent) return false;
    const region = state.regionSlug;
    const list = readSaved();
    const idx = list.findIndex((x) => x.region === region && x.id === ent.id);
    if (idx >= 0) { list.splice(idx, 1); writeSaved(list); if (state.savedOpen) renderSaved(); return false; }
    const ac = ent.academy;
    list.unshift({ region: region, id: ent.id, name: ac ? ac.name : ent.name, ai: ent.name, ts: Date.now() });
    writeSaved(list);
    if (state.savedOpen) renderSaved();
    return true;
  }
  function updateSavedBadge() {
    const n = readSaved().length;
    const el = $('#saved-count'); if (el) el.textContent = String(n);
    const btn = $('#saved-open'); if (btn) btn.classList.toggle('has-items', n > 0);
  }
  function renderSaved() {
    const body = $('#saved-body');
    if (!body) return;
    const list = readSaved();
    let html = '<div class="sheet-head"><div>' +
      '<p class="caption">다시 찾을 때 · 이 브라우저(localStorage)에만 저장 · 서버 없음</p>' +
      '<h2 class="sheet-title" id="saved-title">저장한 학원 ' + list.length + '곳</h2>' +
      '</div><button type="button" class="btn btn-text no-print" data-close="saved">닫기</button></div>';
    if (!list.length) {
      html += '<p class="saved-empty">아직 저장한 학원이 없습니다. 학원 영수증의 <b>저장하기</b> 버튼을 누르면 여기에 모입니다. 저장한 학원은 비교에 담거나, 비교 영수증으로 인쇄하거나, 공시 영수증 주소를 다시 열 수 있습니다.</p>';
    } else {
      html += '<ul class="saved-list">' + list.map((s) => {
        const inRegion = s.region === state.regionSlug;
        const inCompare = inRegion && state.compare.indexOf(s.id) >= 0;
        const full = state.compare.length >= 3 && !inCompare;
        return '<li class="saved-item" data-saved-key="' + esc(s.region + ':' + s.id) + '">' +
          '<div class="saved-main"><b class="saved-name">' + esc(s.name) + '</b>' +
            '<span class="caption">' + esc(regionShort(s.region)) + ' · AI 추천명 ' + esc(s.ai) + '</span></div>' +
          '<div class="saved-actions">' +
            '<button type="button" class="btn btn-secondary" data-saved-open-app="' + esc(s.region + ':' + s.id) + '">영수증 보기</button>' +
            '<button type="button" class="btn btn-secondary" data-saved-compare="' + esc(s.region + ':' + s.id) + '"' + (full ? ' disabled' : '') + '>' + (inCompare ? '비교에서 빼기' : (full ? '비교 3곳 참' : '비교에 담기')) + '</button>' +
            '<a class="btn btn-secondary" href="hakwon/' + esc(s.region) + '/' + esc(s.id) + '/">정적 영수증</a>' +
            '<button type="button" class="btn btn-text" data-saved-remove="' + esc(s.region + ':' + s.id) + '">빼기</button>' +
          '</div>' +
        '</li>';
      }).join('') + '</ul>';
      html += '<p class="caption saved-foot">저장 목록은 이 브라우저에만 있습니다. 다른 기기·다른 브라우저에는 나타나지 않습니다.</p>';
    }
    body.innerHTML = html;
  }
  function openSaved() {
    state.savedOpen = true;
    renderSaved();
    $('#saved-layer').hidden = false;
    document.body.classList.add('locked');
    const sheet = $('#saved-sheet'); if (sheet) sheet.scrollTop = 0;
  }
  function closeSaved() {
    state.savedOpen = false;
    $('#saved-layer').hidden = true;
    if (!state.compareOpen && !(state.drawerId && !state.isDesktop)) document.body.classList.remove('locked');
  }
  function flashLoadNote(msg) {
    const note = $('#load-note');
    if (!note) return;
    note.hidden = false; note.className = 'load-note load-note-ok'; note.textContent = msg;
    setTimeout(function () { if (note.className.indexOf('load-note-ok') >= 0) { note.hidden = true; note.textContent = ''; } }, 2400);
  }

  // ── URL 상태 ────────────────────────────────────────────────
  function buildParams() {
    const p = new URLSearchParams();
    if (state.regionSlug) p.set('region', state.regionSlug);
    if (state.query && state.query.trim()) p.set('q', state.query.trim());
    if (state.filter && state.filter !== 'all') p.set('filter', state.filter);
    if (state.sort && state.sort !== 'mentions') p.set('sort', state.sort);
    if (state.drawerId && state.drawerExplicit) p.set('hakwon', state.drawerId);
    if (state.compare.length) p.set('compare', state.compare.join(','));
    return p;
  }
  function updateUrl() {
    if (state.stateMode) return;
    const qs = buildParams().toString();
    history.replaceState(null, '', location.pathname + (qs ? '?' + qs : ''));
  }
  function shareUrl() {
    const qs = buildParams().toString();
    return location.origin + location.pathname + (qs ? '?' + qs : '');
  }
  function copyToClipboard(text, btn, label) {
    const orig = btn ? btn.textContent : '';
    const done = function () {
      if (!btn) return;
      btn.textContent = (label || '복사됨');
      setTimeout(function () { btn.textContent = orig; }, 1800);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(function () { fallbackCopy(text, done); });
    } else {
      fallbackCopy(text, done);
    }
  }
  function fallbackCopy(text, done) {
    try {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.setAttribute('readonly', '');
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      document.body.removeChild(ta);
      if (done) done();
    } catch (e) {}
  }

  // ── 대표 대비 영수증 (AI가 말한 금액 vs 공시 금액) ─────────────
  function contrastHtml() {
    const c = state.index && state.index.contrast;
    if (!c) return '';
    return '<div class="contrast-card">' +
      '<p class="contrast-kicker">AI가 말한 금액 vs 공시 금액 · 대표 대조</p>' +
      '<p class="contrast-name">' + esc(c.academy_name) + '</p>' +
      '<p class="contrast-sub">' + esc(c.region_name) + ' · ' + esc(c.addr) + '</p>' +
      '<div class="contrast-row ai"><span class="k">AI 답변 <small>' + esc(c.model_name) + '</small></span>' +
        '<span class="v"><mark class="amt">' + esc(c.ai_amount_text || '금액 언급') + '</mark></span></div>' +
      '<div class="contrast-row"><span class="k">공시 교습비 중앙값 <small>' + fmt(c.monthly_n) + '개 반 · 1개월 기준</small></span>' +
        '<span class="v num">' + wonFmt(c.monthly_median != null ? c.monthly_median : c.tuition_median) + '</span></div>' +
      '<div class="contrast-row small"><span class="k">시간당 중앙값</span><span class="v num">' + hrFmt(c.hourly_median) + ' · ' + fmt(c.hourly_n) + '개 반</span></div>' +
      '<p class="quote">' + hlAmounts(c.quote) + '</p>' +
      '<p class="caption contrast-foot">공시 ' + esc(c.authority) + ' ' + esc(c.as_of) + ' 기준 · ' + fmt(c.row_count) + '개 반 · 출처: GenRank.com ' + esc(c.week_start) + ' 주</p>' +
      '<button type="button" class="btn btn-secondary contrast-open" data-contrast-open="' + esc(c.entity_id) + '" data-contrast-region="' + esc(c.region_slug) + '">이 학원 영수증 열기 →</button>' +
    '</div>';
  }
  function renderContrast() {
    const h = contrastHtml();
    ['#contrast-card', '#contrast-mobile'].forEach(function (sel) {
      const el = $(sel);
      if (el) el.innerHTML = h;
    });
  }

  // ── 지역 요약 ────────────────────────────────────────────────
  function renderRegionSummary() {
    const doc = state.regionDoc;
    const meta = regionMeta(state.regionSlug);
    const s = doc.stats;
    const b = doc.baseline;
    const el = $('#region-summary');
    if (!doc || !s) { el.innerHTML = ''; return; }

    let gapHtml = '';
    if (s.ai_hourly_median != null && b.hourly_median != null) {
      const diff = s.ai_hourly_median - b.hourly_median;
      const p = (diff / b.hourly_median) * 100;
      gapHtml =
        '<div class="rs-gap">' +
          '<p class="rs-gap-title">시간당 중앙값 — 학원별 반별 중앙값의 중앙값</p>' +
          '<div class="rs-gap-row"><span>AI 추천 학원 (공시 확인 ' + s.ai_hourly_n + '곳)</span><span class="val num">' + hrFmt(s.ai_hourly_median) + '</span></div>' +
          '<div class="rs-gap-row"><span>' + esc(b.label) + ' (' + fmt(b.rows) + '개 반)</span><span class="val num">' + hrFmt(b.hourly_median) + '</span></div>' +
          '<div class="rs-gap-row diff"><span>차이</span><span class="val num">' + signed(diff) + '원 (' + pct(p) + ')</span></div>' +
        '</div>';
    }

    el.innerHTML =
      '<div class="rs-head">' +
        '<p class="rs-title">“' + esc(doc.question.text) + '”</p>' +
        '<a class="rs-link" href="' + esc(meta.question_url) + '" target="_blank" rel="noopener">GenRank 질문 원문</a>' +
      '</div>' +
      '<div class="rs-list">' +
        '<div class="rs-line strong"><span class="lbl">AI 추천 학원 이름</span><span class="val num">' + fmt(s.n_entities) + '개</span></div>' +
        '<div class="rs-line rs-sub"><span class="lbl">공시 일치</span><span class="val num">' + fmt(s.n_confirmed) + '개</span></div>' +
        '<div class="rs-line rs-sub"><span class="lbl">확인 필요(일부 일치·동명·브랜드 대표)</span><span class="val num">' + fmt(s.n_check) + '개</span></div>' +
        '<div class="rs-line rs-sub"><span class="lbl">공시 미확인</span><span class="val num">' + fmt(s.n_unmatched) + '개</span></div>' +
        '<div class="rs-line"><span class="lbl">공시에서 찾은 서로 다른 학원</span><span class="val num">' + fmt(s.n_distinct_academies) + '곳 (중복 ' + fmt(s.n_duplicate_rows) + '행)</span></div>' +
        '<div class="rs-line"><span class="lbl">학원별 금액을 말한 답</span><span class="val num">' + fmt(s.responses_with_academy_amount) + '/' + s.responses_total + '편 (지역 중간값만 ' + fmt(s.responses_with_region_amount) + '편)</span></div>' +
        '<div class="rs-line"><span class="lbl">금액이 함께 나온 추천 학원</span><span class="val num">' + fmt(s.entities_with_amount) + '곳</span></div>' +
      '</div>' +
      gapHtml +
      '<div class="rs-foot">' +
        '<span class="caption">출처: GenRank.com · ' + esc(doc.week_start) + ' 주 · 공시 ' + esc(doc.disclosure.as_of) + ' · ' + esc(doc.disclosure.authority) + '</span>' +
        '<a class="rs-link" href="' + esc(meta.category_region_url) + '" target="_blank" rel="noopener">GenRank 지역 페이지</a>' +
      '</div>';
  }

  // ── 필터 ────────────────────────────────────────────────────
  function renderFilters() {
    const s = state.regionDoc.stats;
    const defs = [
      ['all', '전체', s.n_entities],
      ['confirmed', '공시 일치', s.n_confirmed],
      ['check', '확인 필요', s.n_check],
      ['unmatched', '공시 미확인', s.n_unmatched]
    ];
    $('#filter-tabs').innerHTML = defs.map((d) =>
      '<button class="tab" type="button" data-filter="' + d[0] + '" aria-pressed="' + (state.filter === d[0]) + '">' +
      d[1] + ' <span class="num">' + d[2] + '</span></button>'
    ).join('');
  }

  function monthCell(ac) {
    if (!ac) return '<span class="none">—</span>';
    if (ac.monthly_median != null) return '<b class="num">' + wonFmt(ac.monthly_median) + '</b>';
    return '<span class="none">환산 불가</span>';
  }

  function visibleEntities() {
    const doc = state.regionDoc;
    if (!doc) return [];
    const q = state.query.trim().toLowerCase().replace(/\s+/g, '');
    let list = doc.entities.filter((e) => {
      if (state.filter !== 'all' && e.status !== state.filter) return false;
      if (!q) return true;
      const parts = [e.name, e.academy && e.academy.name, e.academy && e.academy.addr]
        .concat((e.alts || []).map((a) => a.name + ' ' + a.addr));
      return parts.join(' ').toLowerCase().replace(/\s+/g, '').indexOf(q) >= 0;
    });
    const hourOf = (e) => (e.academy && e.academy.hourly_median != null ? e.academy.hourly_median : null);
    list = list.slice();
    if (state.sort === 'hourly-asc') {
      list.sort((a, b) => {
        const av = hourOf(a), bv = hourOf(b);
        if (av == null && bv == null) return b.mentions4w - a.mentions4w || a.name.localeCompare(b.name, 'ko');
        if (av == null) return 1;
        if (bv == null) return -1;
        return av - bv || b.mentions4w - a.mentions4w;
      });
    } else if (state.sort === 'hourly-desc') {
      list.sort((a, b) => {
        const av = hourOf(a), bv = hourOf(b);
        if (av == null && bv == null) return b.mentions4w - a.mentions4w || a.name.localeCompare(b.name, 'ko');
        if (av == null) return 1;
        if (bv == null) return -1;
        return bv - av || b.mentions4w - a.mentions4w;
      });
    } else {
      list.sort((a, b) =>
        b.mentions4w - a.mentions4w ||
        b.answer_models - a.answer_models ||
        a.name.localeCompare(b.name, 'ko'));
    }
    return list;
  }

  function entryHtml(e) {
    const ac = e.academy;
    const meta = regionMeta(state.regionSlug);
    const checked = state.compare.indexOf(e.id) >= 0;
    const full = state.compare.length >= 3 && !checked;
    const tagCls = statusClass(e.status);
    const qUrl = meta ? meta.question_url : '#';

    let sub = '';
    let facts = '';
    if (ac) {
      sub = '공시명 ' + esc(ac.name) + ' · ' + esc(ac.addr) + ' · ' + fmt(ac.row_count) + '개 반';
      facts = '시간당 <b class="num">' + hrFmt(ac.hourly_median) + '</b> · 월 ' + monthCell(ac);
    } else {
      sub = 'AI 추천명만 있고 공시 파일에서 찾지 못했습니다. 신규 개원·이름 차이일 수 있습니다.';
      facts = '<span class="none">공시 교습비 없음</span>';
    }
    if (e.ambiguous && e.n_candidates > 1) {
      sub += ' · 동명·유사 공시 학원 ' + e.n_candidates + '곳';
    }
    if (e.brand) {
      sub += ' · 같은 브랜드 ' + e.brand.siblings + '곳 중 대표';
    }
    facts += ' <span class="fact-mentions">· 4주 언급 <b class="num">' + e.mentions4w + '회</b> ' +
      '<a class="fact-link" href="' + esc(e.url) + '" target="_blank" rel="noopener">GenRank 원문</a>' +
      ' · 이번 주 <b class="num">' + e.answer_models + '/6</b> ' +
      '<a class="fact-link" href="' + esc(qUrl) + '" target="_blank" rel="noopener">질문 원문</a></span>';

    let amt = '';
    if (e.amount) {
      amt = '<p class="entry-amt">AI 답변 금액 언급 · ' + esc(e.amount.model_name) + ' — <span class="quote">' + hlAmounts(e.amount.quote) + '</span></p>';
    }

    return '<li class="entry" data-id="' + esc(e.id) + '">' +
      '<div class="entry-head">' +
        '<button class="entry-name" type="button" data-open="' + esc(e.id) + '">' + esc(e.name) + '</button>' +
        '<span class="tag ' + tagCls + '">' + esc(e.status_label) + '</span>' +
      '</div>' +
      '<p class="entry-sub">' + sub + '</p>' +
      '<p class="entry-facts">' + facts + '</p>' +
      amt +
      '<div class="entry-foot">' +
        '<label class="entry-check"><input type="checkbox" data-compare="' + esc(e.id) + '"' + (checked ? ' checked' : '') + (full ? ' disabled' : '') + ' aria-label="' + esc(e.name) + ' 비교에 담기"><span>' + (checked ? '비교에 담김' : '비교에 담기') + '</span></label>' +
        '<button class="entry-open" type="button" data-open="' + esc(e.id) + '">영수증 보기</button>' +
      '</div>' +
    '</li>';
  }

  function resetConditions() {
    state.query = '';
    state.filter = 'all';
    state.limit = PAGE_SIZE;
    const q = $('#q');
    if (q) { q.value = ''; try { q.focus(); } catch (e) {} }
    renderFilters();
    renderList();
    updateUrl();
  }

  function renderList() {
    if (!state.regionDoc) return;
    const list = visibleEntities();
    const shown = list.slice(0, state.limit);
    const listEl = $('#list');
    listEl.removeAttribute('aria-busy');

    if (!list.length) {
      const q = state.query.trim();
      const fname = { confirmed: '공시 일치', check: '확인 필요', unmatched: '공시 미확인' }[state.filter];
      listEl.innerHTML = '<li class="entry entry-empty">' +
        '<p class="empty-title">조건에 맞는 학원이 없습니다.</p>' +
        '<p>' + (q ? '검색어 “<b>' + esc(q) + '</b>”' : '') + (q && fname ? ' 와(과) ' : '') + (fname ? '<b>' + fname + '</b> 필터' : '') + '에 맞는 학원이 없습니다. 검색어를 지우거나 다른 필터를 골라 보세요.</p>' +
        '<button type="button" class="btn btn-secondary empty-reset" data-reset-conditions="1">조건 초기화</button>' +
      '</li>';
    } else {
      listEl.innerHTML = shown.map(entryHtml).join('');
    }

    const total = state.regionDoc.entities.length;
    $('#list-count').textContent = '전체 ' + total + '개 중 ' + list.length + '개 · 지금 ' + shown.length + '개 표시';
    updateSearchJump(list.length);
    const foot = $('#list-foot');
    if (foot) {
      foot.textContent = '출처: GenRank.com · ' + state.regionDoc.week_start + ' 주. 정렬은 비용·언급 횟수 기준이며 품질 순위가 아닙니다. 공시에 없음 ≠ 나쁨: 신규 개원·이름 차이·교습소 파일 누락으로 찾지 못할 수 있습니다.';
    }

    const more = $('#more-btn');
    if (list.length > state.limit) {
      more.hidden = false;
      more.textContent = (list.length - state.limit) + '개 더 보기';
    } else {
      more.hidden = true;
    }
  }

  // ── 내가 본 학원 · 주간 배너 ─────────────────────────────────
  function readVisited() {
    try {
      const v = JSON.parse(localStorage.getItem(LS_VISITED) || '[]');
      return Array.isArray(v) ? v : [];
    } catch (e) { return []; }
  }
  function recordVisited(ent) {
    if (!ent) return;
    const name = ent.academy ? ent.academy.name : ent.name;
    const list = readVisited().filter((x) => !(x.region === state.regionSlug && x.id === ent.id));
    list.unshift({ region: state.regionSlug, id: ent.id, name: name, ai: ent.name, ts: Date.now() });
    try { localStorage.setItem(LS_VISITED, JSON.stringify(list.slice(0, 12))); } catch (e) {}
    renderVisited();
  }
  function renderVisited() {
    const wrap = $('#visited-wrap');
    if (!wrap) return;
    const list = readVisited().slice(0, 6);
    if (!list.length) { wrap.hidden = true; wrap.innerHTML = ''; return; }
    wrap.hidden = false;
    wrap.innerHTML = '<p class="visited-title">내가 본 학원 <span class="caption">(이 브라우저에만 저장)</span></p>' +
      '<div class="visited-chips">' + list.map((v) =>
        '<button type="button" class="chip" data-visited-region="' + esc(v.region) + '" data-visited-id="' + esc(v.id) + '">' +
          esc(v.name) + '<span class="chip-region">' + esc(regionShort(v.region)) + '</span>' +
        '</button>'
      ).join('') + '</div>';
  }
  function checkWeekBanner() {
    try {
      const prev = localStorage.getItem(LS_WEEK);
      if (prev && prev !== state.index.week_start) {
        let b = $('#week-banner');
        if (!b) {
          b = document.createElement('p');
          b.id = 'week-banner';
          b.className = 'week-banner';
          const anchor = $('#list-count');
          anchor.parentNode.insertBefore(b, anchor);
        }
        b.textContent = '측정 주가 ' + state.index.week_start + '(으)로 새로 갱신되었습니다. (이전 ' + prev + ')';
        b.hidden = false;
      }
      localStorage.setItem(LS_WEEK, state.index.week_start);
    } catch (e) {}
  }

  // ── .ics 상담 캘린더 ─────────────────────────────────────────
  function pad2(n) { return String(n).padStart(2, '0'); }
  function icsDate(d) { return d.getFullYear() + pad2(d.getMonth() + 1) + pad2(d.getDate()); }
  function icsUtcStamp(d) {
    return d.getUTCFullYear() + pad2(d.getUTCMonth() + 1) + pad2(d.getUTCDate()) + 'T' +
      pad2(d.getUTCHours()) + pad2(d.getUTCMinutes()) + pad2(d.getUTCSeconds()) + 'Z';
  }
  function icsEsc(s) {
    return String(s == null ? '' : s).replace(/\\/g, '\\\\').replace(/\r?\n/g, '\\n').replace(/,/g, '\\,').replace(/;/g, '\\;');
  }
  function buildIcs(ent, ac) {
    const doc = state.regionDoc;
    const name = ac ? ac.name : ent.name;
    const now = new Date();
    const tomorrow = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1);
    const descLines = ['「학원비 먼저」 상담 전화 질문지', ''];
    CHECKLIST.forEach((q, i) => descLines.push((i + 1) + '. ' + q));
    descLines.push('');
    if (ac) {
      descLines.push('공시 시간당 중앙값: ' + hrFmt(ac.hourly_median) + ' (' + ac.hourly_n + '개 반)');
      if (ac.monthly_median != null) descLines.push('공시 월 교습비 중앙값: ' + wonFmt(ac.monthly_median) + ' (' + ac.monthly_n + '개 반 환산)');
    }
    descLines.push('AI 추천명: ' + ent.name);
    descLines.push('');
    descLines.push('AI 언급 수는 추천 빈도이며, 학원 품질·순위가 아닙니다.');
    descLines.push('출처: GenRank.com (' + doc.week_start + ' 주) · ' + doc.disclosure.authority + ' 교습비 공시 (' + doc.disclosure.as_of + ' 기준)');
    const lines = [
      'BEGIN:VCALENDAR',
      'VERSION:2.0',
      'PRODID:-//Hagwon First//KO',
      'CALSCALE:GREGORIAN',
      'METHOD:PUBLISH',
      'BEGIN:VEVENT',
      'UID:hagwon-first-' + ent.id + '@hagwon-first.local',
      'DTSTAMP:' + icsUtcStamp(now),
      'DTSTART:' + icsDate(tomorrow) + 'T100000',
      'DTEND:' + icsDate(tomorrow) + 'T110000',
      'SUMMARY:' + icsEsc(name + ' 상담 전화'),
      'DESCRIPTION:' + icsEsc(descLines.join('\n'))
    ];
    if (ac && ac.addr) lines.push('LOCATION:' + icsEsc(ac.addr));
    lines.push(
      'BEGIN:VALARM',
      'TRIGGER:-PT14H',
      'ACTION:DISPLAY',
      'DESCRIPTION:' + icsEsc('내일 ' + name + ' 상담 — 질문지 8개 확인'),
      'END:VALARM',
      'END:VEVENT',
      'END:VCALENDAR'
    );
    return lines.join('\r\n') + '\r\n';
  }
  function downloadIcs(ent) {
    const ac = currentAcademy();
    const ics = buildIcs(ent, ac);
    const blob = new Blob([ics], { type: 'text/calendar;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    const fname = '상담-' + (ac ? ac.name : ent.name).replace(/[\\/:*?"<>|]/g, '') + '.ics';
    a.href = url;
    a.download = fname;
    a.style.display = 'none';
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 4000);
  }

  // ── 비교 선택 ────────────────────────────────────────────────
  function updateCompareBar() {
    const bar = $('#compare-bar');
    const n = state.compare.length;
    if (!n) { bar.hidden = true; return; }
    bar.hidden = false;
    $('#compare-count').textContent = String(n);
    const openBtn = $('#compare-open');
    openBtn.disabled = n < 2;
    openBtn.textContent = n < 2 ? '1곳 더 선택' : '비교 영수증 보기';
  }

  function toggleCompare(id, on) {
    if (on) {
      if (state.compare.indexOf(id) >= 0) return;
      if (state.compare.length >= 3) return;
      state.compare.push(id);
    } else {
      state.compare = state.compare.filter((x) => x !== id);
    }
    updateCompareBar();
    renderList();
    if (state.drawerId) renderDrawer(true);
    if (state.compareOpen) renderCompare();
    updateUrl();
  }

  // ── 영수증 패널 ─────────────────────────────────────────────
  function ensurePanel() {
    if (!state.isDesktop || !state.regionDoc || state.stateMode) return;
    if (!state.drawerId || !findEntity(state.drawerId)) {
      let target = state.regionDoc.entities[0];
      const c = state.index && state.index.contrast;
      if (c && c.region_slug === state.regionSlug) {
        target = findEntity(c.entity_id) || target;
      }
      state.drawerId = target ? target.id : null;
      state.drawerExplicit = false;
      state.drawerAlt = 0;
      state.drawerLimit = COURSE_PAGE;
    }
    $('#drawer-layer').hidden = false;
    renderDrawer(false);
  }

  function openDrawer(id, opts) {
    const ent = findEntity(id);
    if (!ent) return;
    opts = opts || {};
    state.drawerId = id;
    state.drawerExplicit = opts.explicit !== false;
    state.drawerAlt = 0;
    state.drawerLimit = COURSE_PAGE;
    $('#drawer-layer').hidden = false;
    if (!state.isDesktop) {
      document.body.classList.add('locked');
      $('#drawer').scrollTop = 0;
      try { $('#drawer-close').focus({ preventScroll: true }); } catch (e) {}
    }
    renderDrawer(false);
    recordVisited(ent);
    if (opts.history !== false) updateUrl();
  }

  function closeDrawer(opts) {
    opts = opts || {};
    if (state.isDesktop) return;  // 데스크톱에서는 우측 패널 상시 표시
    $('#drawer-layer').hidden = true;
    state.drawerId = null;
    state.drawerExplicit = false;
    if (!state.compareOpen) document.body.classList.remove('locked');
    if (opts.history !== false) updateUrl();
  }

  function matchNoteHtml(ent) {
    if (!ent.status || ent.status === 'unmatched') return '';
    const head = '매칭: ' + esc(ent.tier_label) + (ent.score != null ? ' · 이름 일치도 ' + ent.score : '');
    let extra = '';
    if (ent.brand) {
      extra = '같은 브랜드 ' + ent.brand.siblings + '곳 중 대표입니다. 대표 1곳의 공시 금액이며, 상담 전에 다니려는 지점(캠퍼스)이 맞는지 확인하세요.';
    } else if (ent.ambiguous) {
      extra = '점수가 같은 공시 후보가 ' + ent.n_candidates + '곳이라 대표 1곳을 먼저 보여 줍니다.';
    } else if (ent.token_mismatch && ent.match_tokens && ent.match_tokens.length) {
      extra = 'AI 추천명의 지점 표기(' + ent.match_tokens.join(', ') + ')와 맞는 공시 후보를 찾지 못해 이름만으로 붙였습니다. 확인이 필요합니다.';
    } else if (ent.status === 'check') {
      extra = '이름이 부분적으로만 같아 다른 학원일 수 있습니다. 상담 전 공시 학원명과 주소를 확인하세요.';
    }
    return '<p class="caption match-note">' + head + (extra ? ' — ' + esc(extra) : '') + '</p>';
  }

  function renderDrawer(keepScroll) {
    if (!state.drawerId) return;
    const ent = findEntity(state.drawerId);
    if (!ent) return;
    const doc = state.regionDoc;
    const cands = candidatesOf(ent);
    if (state.drawerAlt >= cands.length) state.drawerAlt = 0;
    const ac = cands[state.drawerAlt] || null;
    const meta = regionMeta(state.regionSlug);
    const tagCls = statusClass(ent.status);
    const checked = state.compare.indexOf(ent.id) >= 0;
    const full = state.compare.length >= 3 && !checked;

    let html = '';

    // 머리
    html +=
      '<div class="receipt-head">' +
        '<div>' +
          '<p class="receipt-title">학원비 공시 영수증</p>' +
          '<p class="caption">공시 기준일 ' + esc(doc.disclosure.as_of) + ' · ' + esc(doc.disclosure.authority) + '</p>' +
        '</div>' +
        '<span class="stamp ' + tagCls + '">' + esc(ent.status_label) + '</span>' +
      '</div>';

    html += '<h2 class="receipt-name" id="drawer-title">' + esc(ac ? ac.name : ent.name) + '</h2>';

    if (ac && ac.name !== ent.name) {
      html +=
        '<div class="match-line">' +
          '<span class="k">AI 추천명</span><b>' + esc(ent.name) + '</b>' +
          '<span class="arrow">→</span>' +
          '<span class="k">공시명</span><b>' + esc(ac.name) + '</b>' +
        '</div>';
    } else if (ac) {
      html += '<p class="receipt-sub">AI 추천명과 공시 학원명이 같습니다.</p>';
    } else {
      html += '<p class="receipt-sub">AI 추천명 “' + esc(ent.name) + '”</p>';
    }

    html += matchNoteHtml(ent);

    if (ac) {
      html += '<p class="addr">' + esc(ac.addr) + (ac.tel ? '<br><span class="tel">전화 ' + esc(ac.tel) + '</span>' : '') + ' · ' + esc(ac.kind_name || ac.kind) + '</p>';
    }

    // 후보 학원 전환
    if (cands.length > 1) {
      html +=
        '<div class="section-rule">' +
          '<p class="section-title">' + (ent.brand ? '같은 브랜드 공시 학원 ' : '동명·유사 공시 학원 ') + cands.length + '곳</p>' +
          '<p class="section-note">' + (ent.brand
            ? '브랜드 이름만 추천된 경우라 같은 지역 형제 학원을 모두 보여 줍니다. 상담 전에 어느 지점인지 확인하세요.'
            : '이름 일치도가 같아 하나를 고르지 않았습니다. 상담 전 어느 곳인지 확인하세요.') + '</p>' +
          '<div class="cand-list">' +
            cands.map((c, i) =>
              '<button type="button" class="cand-btn" data-alt="' + i + '" aria-pressed="' + (i === state.drawerAlt) + '">' +
                '<span class="cand-num num">' + hrFmt(c.hourly_median) + '</span>' +
                esc(c.name) +
                '<span class="cand-sub">' + esc(c.addr) + ' · ' + fmt(c.row_count) + '개 반</span>' +
              '</button>'
            ).join('') +
          '</div>' +
        '</div>';
    }

    if (ac) {
      const monthlyVal = ac.monthly_median != null
        ? wonFmt(ac.monthly_median) + '<small>' + fmt(ac.monthly_n) + '개 반 환산' + (ac.monthly_basis ? ' · ' + esc(ac.monthly_basis) : '') + '</small>'
        : '월 환산 불가<small>' + esc(ac.monthly_basis || '공시에 교습기간 정보 없음') + '</small>';
      const extraVal = ac.extra_rows > 0
        ? fmt(ac.extra_rows) + '개 반<small>최대 ' + wonFmt(ac.extra_max) + ' · 중앙값 ' + wonFmt(ac.extra_median) + '</small>'
        : '0개 반<small>교습비 외 경비 없음</small>';

      html +=
        '<div class="section-rule summary">' +
          '<div class="sum-line main">' +
            '<span class="k">시간당 단가<small>반별 중앙값</small></span>' +
            '<span class="v num"><mark>' + (ac.hourly_median != null ? fmt(ac.hourly_median) + '원' : '—') + '</mark><small>' + (ac.hourly_median != null ? '시간당 · ' + fmt(ac.hourly_n) + '개 반 기준' : '시간당 산출 가능한 반 없음') + '</small></span>' +
          '</div>' +
          '<div class="sum-line"><span class="k">시간당 최저 ~ 최고</span><span class="v num">' + (ac.hourly_min != null ? fmt(ac.hourly_min) + ' ~ ' + fmt(ac.hourly_max) + '원' : '—') + '</span></div>' +
          '<div class="sum-line"><span class="k">월 교습비 중앙값</span><span class="v num">' + monthlyVal + '</span></div>' +
          '<div class="sum-line"><span class="k">공시 반 수</span><span class="v num">' + fmt(ac.row_count) + '개 반</span></div>' +
          '<div class="sum-line"><span class="k">기타경비 있는 반</span><span class="v num">' + extraVal + '</span></div>' +
          '<div class="sum-line"><span class="k">총교습비 중앙값<small>교습비 + 기타경비</small></span><span class="v num">' + wonFmt(ac.total_median) + '</span></div>' +
        '</div>';

      if (ent.amount) {
        html +=
          '<div class="ai-amount">' +
            '<p class="section-title">AI 답변에 나온 금액 · ' + esc(ent.amount.model_name) + '</p>' +
            '<p class="quote">' + hlAmounts(ent.amount.quote) + '</p>' +
            '<p class="check">공시 영수증과 대조 — 교습비 중앙값 ' + wonFmt(ac.tuition_median) + ' · 시간당 중앙값 ' + hrFmt(ac.hourly_median) + '</p>' +
          '</div>';
      }

      const shownCourses = ac.courses.slice(0, state.drawerLimit);
      html +=
        '<div class="section-rule">' +
          '<p class="section-title">공시 반 내역</p>' +
          '<p class="section-note">' + fmt(ac.row_count) + '개 반 · 교습시간(분) 긴 순 · 총시간은 공시 총교습시간(분)</p>' +
          '<table class="courses">' +
            '<colgroup><col class="cs-subject"><col class="cs-time"><col class="cs-tuition"><col class="cs-extra"><col class="cs-hourly"></colgroup>' +
            '<thead><tr><th scope="col">과목(반)</th><th scope="col" class="r">시간</th><th scope="col" class="r">교습비</th><th scope="col" class="r">기타경비</th><th scope="col" class="r">시간당</th></tr></thead>' +
            '<tbody>' +
              shownCourses.map((c) =>
                '<tr>' +
                  '<td><span class="subj">' + (esc(c.subject) || '—') + '</span>' +
                    (c.process || c.gyeyeol ? '<span class="proc">' + esc([c.process, c.gyeyeol].filter(Boolean).join(' · ')) + '</span>' : '') + '</td>' +
                  '<td class="r num">' + (c.minutes != null ? fmt(c.minutes) + '분' : '—') +
                    '<span class="per">' + (esc(c.period) || '교습기간 없음') +
                    (c.period_suspect ? ' <b class="flag">표기 이상</b>' : (c.short_course ? ' <b class="flag">단기</b>' : (c.submonth ? ' <b class="flag">1개월 미만</b>' : ''))) + '</span></td>' +
                  '<td class="r num">' + wonFmt(c.tuition) + '</td>' +
                  '<td class="r num">' + (c.extra ? fmt(c.extra) + '원' : '—') + '</td>' +
                  '<td class="r num hourly-cell">' + (c.hourly != null ? fmt(Math.round(c.hourly)) + '원' : '—') + '</td>' +
                '</tr>'
              ).join('') +
            '</tbody>' +
          '</table>';
      if (ac.courses.length > state.drawerLimit) {
        const remain = ac.courses.length - state.drawerLimit;
        html += '<button type="button" class="btn btn-secondary course-more" data-more-courses="1">' + Math.min(COURSE_PAGE, remain) + '개 반 더 보기 (남은 ' + remain + '개)</button>';
      }
      html += '</div>';
    } else {
      html +=
        '<div class="section-rule">' +
          '<p class="section-title">공시 교습비 없음</p>' +
          '<p class="section-note">공시 파일에서 이 이름을 찾지 못했습니다. 신규 개원이거나 공시 학원명과 달라 못 찾았을 수 있습니다. <b>공시에 없음이 나쁨을 뜻하지 않습니다.</b> 상담 전에 학원 이름·주소·등록번호를 직접 확인하세요.</p>' +
        '</div>';
    }

    // 상담 견적 즉석 검증기 — 이 학원 공시 기준 (정적 학원 페이지와 같은 위젯)
    const qt = quoteTargetFor(ent, ac);
    html +=
      '<div class="section-rule quote-drawer no-print">' +
        '<p class="section-title">상담 견적 즉석 검증기</p>' +
        '<p class="section-note">전화·전단지에서 들은 월 금액을 넣으면 이 학원 공시와 대조해 <b>도장 판정</b>과 <b>확인 질문 3줄</b>을 만듭니다.</p>' +
        '<div class="quote-widget" data-quote-widget data-target="' + esc(JSON.stringify(qt)) + '">' +
          (window.HagwonQuote ? window.HagwonQuote.markup(qt) : '') +
        '</div>' +
      '</div>';

    // AI 모델별 언급
    html +=
      '<div class="section-rule">' +
        '<p class="section-title">AI 6개 모델 언급</p>' +
        '<p class="section-note">이번 주 = ' + esc(doc.week_start) + ' 에디션 답변 1편 · 4주 = ' + esc(doc.cells_from_week || '') + '~' + esc(doc.cells_to_week || doc.week_start) + ', 모델별 4회 측정 중 언급 횟수</p>' +
        '<ul class="models">' +
          (ent.byModel || []).map((m) => {
            let st, cls;
            if (m.in_answer) {
              st = '이번 주 답변' + (m.rank ? ' ' + m.rank + '순위' : '') + ' 언급';
              cls = 'in';
            } else if (m.mentions4w > 0) {
              st = '이번 주 답변 없음';
              cls = 'out';
            } else {
              st = '언급 없음';
              cls = 'out';
            }
            const metaLine = '4주 ' + m.mentions4w + '/' + m.trials4w + '회' +
              (m.mean_rank != null ? ' · 평균 ' + m.mean_rank + '순위' : '') +
              ' · ' + (m.amount_in_answer ? '<mark class="amt">이 학원 문단에 금액 언급</mark>' : '금액 언급 없음');
            let body = '';
            if (m.excerpt) {
              body = '<blockquote>' + hlAmounts(m.excerpt) + '</blockquote>';
            } else if (m.in_answer) {
              body = '<p class="no-excerpt">답변에 이름이 있으나 본문 발췌를 찾지 못했습니다.</p>';
            } else if (m.mentions4w > 0) {
              body = '<p class="no-excerpt">이번 주 답변에는 없고 4주 집계에만 언급됐습니다.</p>';
            }
            return '<li class="model">' +
              '<div class="model-line"><span class="model-name">' + esc(m.name) + '</span><span class="model-status ' + cls + '">' + st + '</span></div>' +
              '<p class="model-meta">' + metaLine + '</p>' + body +
            '</li>';
          }).join('') +
        '</ul>' +
      '</div>';

    // 동작 버튼
    const savedNow = isSaved(state.regionSlug, ent.id);
    html +=
      '<div class="drawer-actions no-print">' +
        '<button type="button" class="btn ' + (checked ? 'btn-secondary' : 'btn-primary') + '" data-action="toggle-compare"' + (full ? ' disabled' : '') + '>' +
          (checked ? '비교에서 빼기' : (full ? '비교 3곳이 찼습니다' : '비교에 담기')) +
        '</button>' +
        '<button type="button" class="btn btn-secondary' + (savedNow ? ' is-saved' : '') + '" data-action="save">' + (savedNow ? '저장됨 — 빼기' : '저장하기') + '</button>' +
        '<button type="button" class="btn btn-secondary" data-action="ics">상담 캘린더 (.ics)</button>' +
        '<button type="button" class="btn btn-secondary" data-action="share">링크 복사</button>' +
        '<a class="btn btn-secondary" href="' + esc(ent.url) + '" target="_blank" rel="noopener">GenRank 학원 원문</a>' +
      '</div>';

    html += '<p class="honesty-box">AI 언급 수는 추천 빈도이며, 학원 품질·순위가 아닙니다.</p>';

    // 출처
    html +=
      '<div class="src">' +
        '<p>출처: GenRank.com · 질문 “' + esc(doc.question.text) + '” · ' + esc(doc.week_start) + ' 주 · <a href="' + esc(meta.question_url) + '" target="_blank" rel="noopener">질문 원문</a> · <a href="' + esc(ent.url) + '" target="_blank" rel="noopener">학원 원문</a></p>' +
        '<p>공시: ' + esc(doc.disclosure.authority) + ' ' + esc(doc.disclosure.as_of) + ' 기준 · ' + esc(doc.disclosure.source_name) + ' · <a href="' + esc(doc.disclosure.source_url) + '" target="_blank" rel="noopener">원문 데이터</a></p>' +
      '</div>';

    const bodyEl = $('#drawer-body');
    const scrollTop = keepScroll ? $('#drawer').scrollTop : 0;
    bodyEl.innerHTML = html;
    if (window.HagwonQuote) window.HagwonQuote.enhance(bodyEl);
    if (keepScroll) $('#drawer').scrollTop = scrollTop;
  }

  // ── 비교 영수증 ─────────────────────────────────────────────
  function readChecklist() {
    try {
      const v = JSON.parse(localStorage.getItem(LS_CHECK) || '[]');
      return Array.isArray(v) ? v : [];
    } catch (e) { return []; }
  }
  function readMemo() {
    try { return localStorage.getItem(LS_MEMO) || ''; } catch (e) { return ''; }
  }
  function monthShort(ac) {
    const b = ac.monthly_basis || '';
    if (b.indexOf('항목 없음') >= 0) return '교습기간 항목 없음';
    if (b.indexOf('이상') >= 0) return '기간 표기 이상';
    if (b.indexOf('단기') >= 0) return '단기만';
    return '환산 불가';
  }

  function compareRows(ents) {
    const hourCell = (e) => {
      const ac = e.academy;
      if (!ac || ac.hourly_median == null) return '—';
      return '<mark class="hl">' + fmt(ac.hourly_median) + '원</mark><span class="col-sub">/시간 · ' + fmt(ac.hourly_n) + '개 반</span>';
    };
    const rows = [
      { label: '매칭 상태', cells: ents.map((e) => esc(e.status_label)) },
      { label: '이번 주 답변', cells: ents.map((e) => e.answer_models + '/6 모델') },
      { label: '4주 언급', cells: ents.map((e) => e.mentions4w + '/' + e.trials4w + '회') },
      { label: 'AI 금액', cells: ents.map((e) => e.amount ? esc(e.amount.model_name) + '<span class="col-sub">금액 언급</span>' : '—') },
      { label: '공시 반 수', cells: ents.map((e) => e.academy ? fmt(e.academy.row_count) + '개 반' : '—') },
      { label: '시간당 중앙값', main: true, cells: ents.map(hourCell) },
      { label: '최저~최고', cells: ents.map((e) => e.academy && e.academy.hourly_min != null ? fmt(e.academy.hourly_min) + ' ~ ' + fmt(e.academy.hourly_max) + '원' : '—') },
      { label: '월 중앙값', cells: ents.map((e) => e.academy ? (e.academy.monthly_median != null ? fmt(e.academy.monthly_median) + '원<span class="col-sub">' + fmt(e.academy.monthly_n) + '개 반 환산</span>' : '월 환산 불가<span class="col-sub">' + esc(monthShort(e.academy)) + '</span>') : '—') },
      { label: '기타경비', cells: ents.map((e) => e.academy ? (e.academy.extra_rows > 0 ? fmt(e.academy.extra_rows) + '개 반<span class="col-sub">최대 ' + fmt(e.academy.extra_max) + '원</span>' : '0개 반') : '—') },
      { label: '총교습비', cells: ents.map((e) => e.academy && e.academy.total_median != null ? fmt(e.academy.total_median) + '원' : '—') },
      { label: '기준일', cells: ents.map(() => esc(state.regionDoc.disclosure.as_of)) },
      { label: '기관', cells: ents.map(() => esc(state.regionDoc.disclosure.authority)) }
    ];
    return rows;
  }

  function compareTableHtml(ents) {
    const head = '<thead><tr><th scope="col">구분</th>' + ents.map((e) => {
      const ac = e.academy;
      let colsub;
      if (e.brand) colsub = 'AI 추천명 ' + esc(e.name) + ' · 같은 브랜드 ' + e.brand.siblings + '곳 중 대표';
      else if (e.ambiguous) colsub = (ac && ac.name !== e.name ? 'AI 추천명 ' + esc(e.name) : 'AI 추천명과 동일') + ' · 동명 ' + e.n_candidates + '곳 중 대표';
      else colsub = (ac && ac.name !== e.name ? 'AI 추천명 ' + esc(e.name) : (ac ? 'AI 추천명과 동일' : '공시 미확인'));
      return '<th scope="col"><span class="col-name">' + softName(ac ? ac.name : e.name) + '</span>' +
        '<span class="col-sub">' + colsub + '</span></th>';
    }).join('') + '</tr></thead>';
    const rows = compareRows(ents);
    const body = rows.map((r) =>
      '<tr' + (r.main ? ' class="row-main"' : '') + '>' +
        '<th scope="row">' + r.label + '</th>' +
        r.cells.map((c) => '<td' + (r.main ? ' class="hl-cell"' : '') + '>' + c + '</td>').join('') +
      '</tr>'
    ).join('');
    return '<table class="cmp-table">' + head + '<tbody>' + body + '</tbody></table>';
  }

  function copyText(ents) {
    const lines = ['상담 전화 질문지 — 「학원비 먼저」'];
    lines.push('대상: ' + ents.map((e) => (e.academy ? e.academy.name : e.name)).join(' / '));
    lines.push('');
    CHECKLIST.forEach((q, i) => lines.push((i + 1) + '. ' + q));
    lines.push('');
    lines.push('AI 언급 수는 추천 빈도이며, 학원 품질·순위가 아닙니다.');
    lines.push('출처: GenRank.com (' + state.regionDoc.week_start + ' 주) · ' + state.regionDoc.disclosure.authority + ' 교습비 공시 (' + state.regionDoc.disclosure.as_of + ' 기준)');
    return lines.join('\n');
  }

  function renderCompare() {
    const ents = state.compare.map(findEntity).filter(Boolean);
    const n = ents.length;
    const checked = readChecklist();
    const memo = readMemo();
    const printDate = new Date().toLocaleDateString('ko-KR');
    const title = n + '곳 나란히 비교';

    const html =
      '<div class="sheet-head">' +
        '<div>' +
          '<p class="caption">상담 비교 영수증 · 최대 3곳</p>' +
          '<h2 class="sheet-title" id="compare-title">' + title + '</h2>' +
          '<p class="sheet-sub">측정 주 ' + esc(state.regionDoc.week_start) + ' · 출처: GenRank.com · 공시 기준일은 지역·기관마다 다릅니다</p>' +
        '</div>' +
        '<button type="button" class="btn btn-text no-print" data-close="compare">닫기</button>' +
      '</div>' +
      '<p class="print-meta">인쇄일 ' + esc(printDate) + ' · 「학원비 먼저」 · 출처: GenRank.com · 시도교육청 교습비 공시</p>' +
      compareTableHtml(ents) +
      '<p class="status-line">시간당 · 월 중앙값은 공시 반별 값의 중앙값입니다. 월 값은 1개월 미만 과정을 일수 ÷ 30.4로 환산하고 7일 미만 단기는 뺀 값입니다. 최저·최고는 공시 행 전체 기준이라 특강·진학지도 행 같은 극단값을 포함합니다. “공시에 없음”은 나쁨을 뜻하지 않습니다.</p>' +
      '<p class="honesty-box">AI 언급 수는 추천 빈도이며, 학원 품질·순위가 아닙니다.</p>' +
      '<h3 class="q-title">상담 전화 질문지</h3>' +
      '<p class="q-note">' + ents.map((e) => esc(e.academy ? e.academy.name : e.name)).join(' · ') + ' 상담할 때 그대로 물어보세요. 체크와 메모는 이 브라우저에만 저장됩니다.</p>' +
      '<ul class="q-list">' +
        CHECKLIST.map((q, i) =>
          '<li><label class="q-item"><input type="checkbox" data-q="' + i + '"' + (checked[i] ? ' checked' : '') + '><span>' + esc(q) + '</span></label></li>'
        ).join('') +
      '</ul>' +
      '<label class="sr-only" for="counsel-memo">상담 후 메모</label>' +
      '<textarea id="counsel-memo" class="memo-input" rows="3" placeholder="상담 후 메모 (추가비·환불 규정·보강 등)">' + esc(memo) + '</textarea>' +
      '<div class="compare-actions no-print">' +
        '<button type="button" class="btn btn-primary" id="print-btn">인쇄 / PDF 저장</button>' +
        '<button type="button" class="btn btn-secondary" id="copy-q-btn">질문지 복사</button>' +
        '<button type="button" class="btn btn-secondary" id="share-compare-btn">링크 복사</button>' +
      '</div>' +
      '<p class="caption print-only" style="margin-top:10px">출처: GenRank.com · ' + esc(state.regionDoc.disclosure.authority) + ' 교습비 공시(' + esc(state.regionDoc.disclosure.as_of) + ' 기준)</p>';

    $('#compare-body').innerHTML = html;
  }

  function openCompare() {
    if (state.compare.length < 2) return;
    if (state.drawerId && !state.isDesktop) closeDrawer({ history: false });
    state.compareOpen = true;
    renderCompare();
    $('#compare-layer').hidden = false;
    document.body.classList.add('locked');
    document.body.classList.add('compare-open');
    $('#compare-sheet').scrollTop = 0;
    updateUrl();
  }

  function closeCompare() {
    state.compareOpen = false;
    $('#compare-layer').hidden = true;
    document.body.classList.remove('compare-open');
    if (!state.drawerId || state.isDesktop) document.body.classList.remove('locked');
    updateUrl();
  }

  // ── 지역 전환 ────────────────────────────────────────────────
  async function switchRegion(slug, opts) {
    opts = opts || {};
    state._retry = null;
    let doc = state.regionCache[slug];
    let slowTimer = null;
    if (!doc) {
      renderSkeleton();
      slowTimer = setTimeout(function () {
        const n = $('#load-note');
        if (n && !n.hidden && n.className.indexOf('load-note-ok') < 0) {
          n.textContent = '2초 넘게 걸리고 있어요. 공시 파일을 불러오는 중이니 잠시만 기다려 주세요. 계속 느리면 다시 시도해 주세요.';
        }
      }, 2000);
      try {
        doc = await loadRegion(slug);
      } catch (err) {
        clearTimeout(slowTimer);
        renderLoadError(slug, err);
        return;
      }
      clearTimeout(slowTimer);
    }
    hideLoadNote();
    state.regionSlug = slug;
    state.regionDoc = doc;
    state.query = '';
    state.filter = 'all';
    state.limit = PAGE_SIZE;
    state.compare = [];
    state.drawerId = null;
    state.drawerExplicit = false;
    state.drawerAlt = 0;
    state.drawerLimit = COURSE_PAGE;

    const q = $('#q'); if (q) q.value = '';
    const sel = $('#region-select'); if (sel) sel.value = slug;

    renderRegionSummary();
    renderFilters();
    renderList();
    syncBillToRegion(slug);
    updateCompareBar();
    if (state.isDesktop) {
      ensurePanel();
    } else {
      $('#drawer-layer').hidden = true;
      document.body.classList.remove('locked');
    }
    if (!opts.skipHistory) updateUrl();
  }

  // ── 상태 화면 (?state=empty|slow|error) ─────────────────────
  function renderStateScreen(kind) {
    state.stateMode = kind;
    const box = $('#state-screen');
    setInteractiveVisible(false);
    $('#drawer-layer').hidden = true;
    const regionLinks = (state.index ? state.index.regions : []).map((r) =>
      '<button type="button" class="btn btn-secondary" data-goto-region="' + esc(r.slug) + '">' + esc(r.name) + '</button>'
    ).join('');
    let html = '';
    if (kind === 'empty') {
      html = '<div class="state-box">' +
        '<p class="caption">상태 화면 · empty</p>' +
        '<h2>이 지역·과목은 아직 GenRank 질문이 없습니다.</h2>' +
        '<p>질문이 있는 지역으로 이동해 보세요. 지역마다 공시 기준일이 다릅니다(서울 2026-01-01 · 경기 2026-09-30 · 제주 2026-10-20 · 부산 2026-06-15).</p>' +
        '<div class="actions">' + regionLinks + '</div>' +
        '<div class="actions"><a class="btn btn-primary" href="?">정상 화면 보기</a></div>' +
      '</div>';
    } else if (kind === 'slow') {
      html = '<div class="state-box">' +
        '<p class="caption">상태 화면 · slow</p>' +
        '<h2>공시 파일(321,296행)을 읽는 중…</h2>' +
        '<p id="slow-note">처음 불러올 때 데이터 파일이 큽니다. 잠시만 기다려 주세요.</p>' +
        '<div class="actions"><a class="btn btn-primary" href="?">정상 화면 보기</a></div>' +
      '</div>';
      setTimeout(function () {
        const el = $('#slow-note');
        if (el) el.textContent = '2초가 지났습니다. 네트워크가 느리면 새로고침하거나 잠시 뒤 다시 시도해 주세요.';
      }, 2000);
    } else {
      html = '<div class="state-box">' +
        '<p class="caption">상태 화면 · error</p>' +
        '<h2>GenRank 응답을 읽지 못했습니다.</h2>' +
        '<p>캐시된 마지막 측정 주 : 2026-12-27 (강남 수학학원 추천해 줘). 잠시 뒤 다시 시도해 주세요.</p>' +
        '<div class="actions"><button type="button" class="btn btn-primary" onclick="location.reload()">다시 시도</button><a class="btn btn-secondary" href="?">정상 화면 보기</a></div>' +
      '</div>';
    }
    box.innerHTML = html;
    box.hidden = false;
    box.scrollIntoView({ block: 'start' });
  }

  // ── 이벤트 ──────────────────────────────────────────────────
  function bindEvents() {
    $('#region-select').addEventListener('change', function () {
      switchRegion(this.value);
    });

    let qTimer = null;
    $('#q').addEventListener('input', function () {
      const v = this.value;
      clearTimeout(qTimer);
      qTimer = setTimeout(function () {
        state.query = v;
        state.limit = PAGE_SIZE;
        renderList();
        updateUrl();
      }, 120);
    });

    $('#sort-select').addEventListener('change', function () {
      state.sort = this.value;
      state.limit = PAGE_SIZE;
      renderList();
      updateUrl();
    });

    $('#filter-tabs').addEventListener('click', function (ev) {
      const btn = ev.target.closest('[data-filter]');
      if (!btn) return;
      state.filter = btn.getAttribute('data-filter');
      state.limit = PAGE_SIZE;
      renderFilters();
      renderList();
      updateUrl();
    });

    $('#list').addEventListener('click', function (ev) {
      const retry = ev.target.closest('[data-retry]');
      if (retry) { if (state._retry) state._retry(); return; }
      const reset = ev.target.closest('[data-reset-conditions]');
      if (reset) { resetConditions(); return; }
      const open = ev.target.closest('[data-open]');
      if (open) { openDrawer(open.getAttribute('data-open'), { explicit: true }); }
    });
    $('#list').addEventListener('change', function (ev) {
      const cb = ev.target.closest('[data-compare]');
      if (cb) toggleCompare(cb.getAttribute('data-compare'), cb.checked);
    });

    $('#more-btn').addEventListener('click', function () {
      state.limit += PAGE_SIZE;
      renderList();
    });

    $('#compare-open').addEventListener('click', openCompare);
    $('#compare-clear').addEventListener('click', function () {
      state.compare = [];
      updateCompareBar();
      renderList();
      if (state.drawerId) renderDrawer(true);
      updateUrl();
    });

    $('#drawer-close').addEventListener('click', function () { closeDrawer(); });
    $('#drawer-layer').addEventListener('click', function (ev) {
      if (ev.target && ev.target.getAttribute && ev.target.getAttribute('data-close') === 'drawer') closeDrawer();
    });

    document.addEventListener('click', function (ev) {
      const cbtn = ev.target.closest ? ev.target.closest('[data-contrast-open]') : null;
      if (!cbtn) return;
      const region = cbtn.getAttribute('data-contrast-region');
      const id = cbtn.getAttribute('data-contrast-open');
      const go = function () { openDrawer(id, { explicit: true }); };
      if (region && region !== state.regionSlug) {
        switchRegion(region).then(function () { if (findEntity(id)) go(); });
      } else { go(); }
    });

    $('#visited-wrap').addEventListener('click', function (ev) {
      const chip = ev.target.closest('[data-visited-id]');
      if (!chip) return;
      const region = chip.getAttribute('data-visited-region');
      const id = chip.getAttribute('data-visited-id');
      const openIt = function () {
        if (state.regionSlug !== region || !findEntity(id)) return;
        openDrawer(id, { explicit: true });
      };
      if (region !== state.regionSlug) switchRegion(region).then(openIt);
      else openIt();
    });

    $('#drawer-body').addEventListener('click', function (ev) {
      const alt = ev.target.closest('[data-alt]');
      if (alt) {
        state.drawerAlt = Number(alt.getAttribute('data-alt')) || 0;
        state.drawerLimit = COURSE_PAGE;
        renderDrawer(false);
        if (!state.isDesktop) $('#drawer').scrollTop = 0;
        return;
      }
      const more = ev.target.closest('[data-more-courses]');
      if (more) {
        state.drawerLimit += COURSE_PAGE;
        renderDrawer(true);
        return;
      }
      const act = ev.target.closest('[data-action]');
      if (act && state.drawerId) {
        const action = act.getAttribute('data-action');
        const ent = findEntity(state.drawerId);
        if (action === 'toggle-compare') {
          const checkedNow = state.compare.indexOf(state.drawerId) >= 0;
          toggleCompare(state.drawerId, !checkedNow);
        } else if (action === 'ics' && ent) {
          downloadIcs(ent);
          const orig = act.textContent;
          act.textContent = '.ics 내려받음';
          setTimeout(function () { act.textContent = orig; }, 1800);
        } else if (action === 'save' && ent) {
          const nowSaved = toggleSaved(ent);
          act.textContent = nowSaved ? '저장됨 — 빼기' : '저장하기';
          act.classList.toggle('is-saved', nowSaved);
          flashLoadNote(nowSaved ? '저장한 학원에 담았습니다. 첫 화면의 ‘저장한 학원’에서 다시 열 수 있습니다.' : '저장한 학원에서 뺐습니다.');
        } else if (action === 'share') {
          copyToClipboard(shareUrl(), act, '링크 복사됨');
        }
      }
    });

    $('#compare-layer').addEventListener('click', function (ev) {
      if (ev.target && ev.target.getAttribute && ev.target.getAttribute('data-close') === 'compare') closeCompare();
    });

    $('#compare-body').addEventListener('click', function (ev) {
      if (ev.target.closest('#print-btn')) {
        window.print();
        return;
      }
      if (ev.target.closest('#copy-q-btn')) {
        const ents = state.compare.map(findEntity).filter(Boolean);
        copyToClipboard(copyText(ents), ev.target.closest('#copy-q-btn'), '복사됨');
        return;
      }
      if (ev.target.closest('#share-compare-btn')) {
        copyToClipboard(shareUrl(), ev.target.closest('#share-compare-btn'), '링크 복사됨');
      }
    });

    $('#compare-body').addEventListener('change', function (ev) {
      const cb = ev.target.closest('[data-q]');
      if (cb) {
        const arr = readChecklist();
        arr[Number(cb.getAttribute('data-q'))] = cb.checked;
        try { localStorage.setItem(LS_CHECK, JSON.stringify(arr)); } catch (e) {}
      }
    });
    $('#compare-body').addEventListener('input', function (ev) {
      if (ev.target && ev.target.id === 'counsel-memo') {
        try { localStorage.setItem(LS_MEMO, ev.target.value); } catch (e) {}
      }
    });

    $('#state-screen').addEventListener('click', function (ev) {
      const go = ev.target.closest('[data-goto-region]');
      if (go) { location.href = '?region=' + encodeURIComponent(go.getAttribute('data-goto-region')); return; }
      const initRetry = ev.target.closest('[data-init-retry]');
      if (initRetry) {
        const box = $('#state-screen');
        if (box) box.hidden = true;
        state.stateMode = null;
        setInteractiveVisible(true);
        boot();
      }
    });

    // ── 다시 찾을 때 도구 바 ─────────────────────────────────
    const savedOpenBtn = $('#saved-open');
    if (savedOpenBtn) savedOpenBtn.addEventListener('click', openSaved);
    const quoteJump = $('#quote-jump');
    if (quoteJump) quoteJump.addEventListener('click', function () {
      const sec = $('#quote-check');
      if (!sec) return;
      try { sec.scrollIntoView({ block: 'start' }); } catch (e) { sec.scrollIntoView(); }
      const inp = sec.querySelector('[data-quote-amount]');
      if (inp) setTimeout(function () { try { inp.focus({ preventScroll: true }); } catch (e) { inp.focus(); } }, 60);
    });

    $('#saved-layer').addEventListener('click', function (ev) {
      const t = ev.target;
      if (t && t.getAttribute && t.getAttribute('data-close') === 'saved') { closeSaved(); return; }
      const keyOf = function (attr) {
        const b = t.closest ? t.closest('[' + attr + ']') : null;
        if (!b) return null;
        const v = b.getAttribute(attr);
        const i = v.indexOf(':');
        return { region: v.slice(0, i), id: v.slice(i + 1), el: b };
      };
      let k = keyOf('data-saved-remove');
      if (k) {
        writeSaved(readSaved().filter((x) => !(x.region === k.region && x.id === k.id)));
        renderSaved(); if (state.drawerId) renderDrawer(true);
        return;
      }
      k = keyOf('data-saved-open-app');
      if (k) {
        closeSaved();
        if (state.compareOpen) closeCompare();
        const go = function () { if (findEntity(k.id)) openDrawer(k.id, { explicit: true }); };
        if (state.regionSlug !== k.region) switchRegion(k.region).then(go); else go();
        return;
      }
      k = keyOf('data-saved-compare');
      if (k) {
        const inRegion = state.regionSlug === k.region;
        const inCompare = inRegion && state.compare.indexOf(k.id) >= 0;
        const go = function () {
          if (!findEntity(k.id)) return;
          toggleCompare(k.id, !inCompare);
          renderSaved();
          flashLoadNote(inCompare ? '비교에서 뺐습니다.' : '비교에 담았습니다. 아래 비교 영수증 바에서 2~3곳을 비교하세요.');
        };
        if (!inRegion) switchRegion(k.region).then(go); else go();
      }
    });

    // ── v4: 1년 청구서 · 블라인드 퀴즈 · 상담 질문지 · 검색 바로가기 ──
    const billRegion = $('#bill-region');
    const billAcademy = $('#bill-academy');
    if (billRegion) {
      billRegion.addEventListener('change', function () {
        const slug = this.value;
        loadRegion(slug).then(function () {
          const doc = state.regionCache[slug];
          if (billAcademy) {
            billAcademy.innerHTML = billAcademyOptions(doc, null);
            billAcademy.setAttribute('data-bill-for', slug);
          }
          const rep = billDefaultEntity(doc);
          if (rep) renderBill(slug, rep.id);
        }).catch(function () {
          flashLoadNote('지역 데이터를 불러오지 못했습니다. 잠시 뒤 다시 선택해 주세요.');
        });
      });
    }
    if (billAcademy) {
      billAcademy.addEventListener('change', function () {
        renderBill(billRegion ? billRegion.value : state.regionSlug, this.value);
      });
    }
    const billShareBtn = $('#bill-share');
    if (billShareBtn) billShareBtn.addEventListener('click', shareBill);
    const billCopyBtn = $('#bill-copy');
    if (billCopyBtn) billCopyBtn.addEventListener('click', function () {
      copyToClipboard(billCardText(currentBillTarget()), billCopyBtn, '청구서 문구 복사됨');
    });
    const billConsultBtn = $('#bill-consult');
    if (billConsultBtn) billConsultBtn.addEventListener('click', function () {
      openChecklistSheet(currentBillTarget());
    });
    const billCheapBtn = $('#bill-cheap');
    if (billCheapBtn) billCheapBtn.addEventListener('click', function () { goCheapAcademies(); });

    const quizList = $('#quiz-list');
    if (quizList) quizList.addEventListener('click', function (ev) {
      const btn = ev.target.closest ? ev.target.closest('.quiz-opt') : null;
      if (!btn || btn.disabled) return;
      answerQuiz(btn);
    });
    const quizShareBtn = $('#quiz-share');
    if (quizShareBtn) quizShareBtn.addEventListener('click', function () { shareQuiz(quizShareBtn); });

    const consultList = $('#consult-list');
    if (consultList) consultList.addEventListener('change', function (ev) {
      const cb = ev.target.closest ? ev.target.closest('[data-hc]') : null;
      if (!cb) return;
      const arr = readChecklist();
      arr[Number(cb.getAttribute('data-hc'))] = cb.checked;
      try { localStorage.setItem(LS_CHECK, JSON.stringify(arr)); } catch (e) {}
    });
    const consultCopyBtn = $('#consult-copy');
    if (consultCopyBtn) consultCopyBtn.addEventListener('click', function () {
      copyToClipboard(consultText(), consultCopyBtn, '질문지 8개 복사됨');
    });
    const consultPrintBtn = $('#consult-print');
    if (consultPrintBtn) consultPrintBtn.addEventListener('click', openChecklistSheet);
    const clLayer = $('#checklist-layer');
    if (clLayer) {
      clLayer.addEventListener('click', function (ev) {
        const t = ev.target;
        if (!t || !t.closest) return;
        if (t.closest('#cl-print')) { window.print(); return; }
        if (t.closest('#cl-close') || (t.getAttribute && t.getAttribute('data-close') === 'checklist')) closeChecklistSheet();
      });
    }
    window.addEventListener('afterprint', function () {
      if (document.body.classList.contains('checklist-open')) closeChecklistSheet();
    });
    const searchJumpBtn = $('#search-jump');
    if (searchJumpBtn) searchJumpBtn.addEventListener('click', function () {
      const listEl = $('#list');
      if (!listEl) return;
      try { listEl.scrollIntoView({ block: 'start' }); } catch (e) { listEl.scrollIntoView(); }
    });

    // ── 온라인/오프라인 안내 ─────────────────────────────────
    const onNet = function () {
      const off = typeof navigator !== 'undefined' && navigator.onLine === false;
      const b = $('#offline-banner');
      if (b) b.hidden = !off;
      if (!off) {
        if (state.stateMode === 'runtime-error') {
          const box = $('#state-screen'); if (box) box.hidden = true;
          state.stateMode = null;
          setInteractiveVisible(true);
          boot();
        } else if (state._retry && state.stateMode !== 'empty' && state.stateMode !== 'slow' && state.stateMode !== 'error') {
          const r = state._retry; state._retry = null; r();
        }
      }
    };
    window.addEventListener('offline', onNet);
    window.addEventListener('online', onNet);
    onNet();

    document.addEventListener('keydown', function (ev) {
      if (ev.key === 'Escape') {
        if (document.body.classList.contains('checklist-open')) { closeChecklistSheet(); return; }
        if (state.savedOpen) { closeSaved(); return; }
        if (state.compareOpen) { closeCompare(); return; }
        if (state.drawerId && !state.isDesktop) { closeDrawer(); return; }
      }
    });

    if (window.matchMedia) {
      const mq = window.matchMedia(DESKTOP_MQ);
      const onChange = function () {
        state.isDesktop = mq.matches;
        if (state.isDesktop) {
          if (state.stateMode) return;
          ensurePanel();
        } else if (!state.compareOpen) {
          document.body.classList.remove('locked');
          if (!state.drawerId || !state.drawerExplicit) $('#drawer-layer').hidden = true;
        }
      };
      if (mq.addEventListener) mq.addEventListener('change', onChange);
      else if (mq.addListener) mq.addListener(onChange);
    }
  }

  // ── 첫 화면 상담 견적 검증기: 지역·학원 선택 ─────────────────
  function fillQuoteAcademies(slug, preferId) {
    const sel = $('#quote-academy');
    if (!sel) return;
    const doc = state.regionCache[slug];
    if (!doc) return;
    const ents = doc.entities.slice().sort((a, b) => b.mentions4w - a.mentions4w || a.name.localeCompare(b.name, 'ko'));
    const opts = ['<option value="__baseline__">' + esc(doc.baseline.label + ' (지역 보습 중앙값 · 학원 무관)') + '</option>'];
    ents.forEach((e) => {
      const ac = e.academy;
      if (!ac) return;
      const tag = e.brand ? ' · 같은 브랜드 ' + e.brand.siblings + '곳 중 대표' : (e.status === 'check' ? ' · 확인 필요' : '');
      opts.push('<option value="' + esc(e.id) + '">' + esc(ac.name) + tag + '</option>');
    });
    sel.innerHTML = opts.join('');
    if (preferId && Array.from(sel.options).some((o) => o.value === preferId)) sel.value = preferId;
  }
  function applyQuoteHomeTarget() {
    const widget = $('#quote-home-widget');
    if (!widget || !window.HagwonQuote) return;
    const slug = $('#quote-region') ? $('#quote-region').value : state.regionSlug;
    const doc = state.regionCache[slug];
    if (!doc) return;
    const prevRegion = state.regionSlug, prevDoc = state.regionDoc;
    state.regionSlug = slug; state.regionDoc = doc;
    const val = $('#quote-academy') ? $('#quote-academy').value : '__baseline__';
    let target;
    if (val === '__baseline__') {
      const meta = regionMeta(slug);
      const b = doc.baseline;
      target = {
        name: meta.name + ' 지역 보습 중앙값', regionName: meta.name, authority: doc.disclosure.authority,
        asOf: doc.disclosure.as_of, week: doc.week_start, monthlyMedian: null, monthlyN: null, monthlyBasis: null,
        hourlyMedian: null, hourlyN: null, hourlyMin: null, hourlyMax: null, rowCount: null, extraRows: null, extraMax: null,
        baselineMonthly: b.monthly_median, baselineMonthlyN: b.monthly_rows, baselineHourly: b.hourly_median,
        baselineLabel: b.label, note: '학교·학원을 고르지 않고 지역 전체 보습 과정 중앙값으로 대조합니다.'
      };
    } else {
      const ent = doc.entities.find((e) => e.id === val);
      target = quoteTargetFor(ent, ent ? ent.academy : null);
    }
    state.regionSlug = prevRegion; state.regionDoc = prevDoc;
    window.HagwonQuote.setTarget(widget, target);
  }
  async function setupQuoteHome() {
    const regionSel = $('#quote-region');
    const acadSel = $('#quote-academy');
    if (!regionSel || !acadSel || !state.index) return;
    regionSel.innerHTML = state.index.regions.map((r) =>
      '<option value="' + esc(r.slug) + '">' + esc(r.name) + '</option>'
    ).join('');
    const c = state.index.contrast;
    const startSlug = c && regionMeta(c.region_slug) ? c.region_slug : DEFAULT_REGION;
    regionSel.value = startSlug;
    try {
      await loadRegion(startSlug);
      fillQuoteAcademies(startSlug, c && c.region_slug === startSlug ? c.entity_id : null);
      applyQuoteHomeTarget();
    } catch (e) { /* 지역 데이터 실패 시 정적 기본값 유지 */ }
    const picker = $('#quote-home-picker');
    if (picker) picker.hidden = false;
    if (regionSel.getAttribute('data-bound') !== '1') {
      regionSel.addEventListener('change', function () {
        const slug = this.value;
        loadRegion(slug).then(function () {
          fillQuoteAcademies(slug, null);
          applyQuoteHomeTarget();
        }).catch(function () {
          state._retry = null;
          flashLoadNote('지역 데이터를 불러오지 못했습니다. 잠시 뒤 다시 선택해 주세요.');
        });
      });
      acadSel.addEventListener('change', applyQuoteHomeTarget);
      regionSel.setAttribute('data-bound', '1');
      acadSel.setAttribute('data-bound', '1');
    }
  }

  // ══════════════════════════════════════════════════════════════
  // v4 — 숨은 학원비 1년 청구서 시뮬레이터 · 블라인드 퀴즈 ·
  //      상담 질문지 복사/인쇄 · 검색 결과 바로가기
  // ══════════════════════════════════════════════════════════════
  function parseAiAmount(quote) {
    const q = String(quote || '').replace(/,/g, '');
    const nums = [];
    const re = /(\d+(?:\.\d+)?)\s*만/g;
    let m;
    while ((m = re.exec(q))) nums.push(parseFloat(m[1]) * 10000);
    if (!nums.length) return null;
    const lo = Math.min.apply(null, nums), hi = Math.max.apply(null, nums);
    const openLow = q.indexOf('부터') >= 0;
    return { min: lo, max: openLow ? null : hi, openLow: openLow };
  }
  function manTxt(n) {
    const v = n / 10000;
    return Math.abs(v - Math.round(v)) < 1e-9 ? Math.round(v) + '만' : v.toFixed(1) + '만';
  }
  function aiAmountText(p) {
    if (p.openLow) return '월 ' + manTxt(p.min) + ' 원부터';
    if (p.max == null || p.max === p.min) return '월 ' + manTxt(p.min) + ' 원';
    return '월 ' + manTxt(p.min) + '~' + manTxt(p.max) + ' 원';
  }
  function aiAmountStatus(p, monthly) {
    if (monthly == null) return { status: 'no_monthly', gap: '' };
    if (p.openLow) {
      if (monthly < p.min) return { status: 'ai_high', gap: '+' + Math.round((p.min / monthly - 1) * 100) + '%' };
      return { status: 'in', gap: '' };
    }
    if (monthly < p.min) {
      const hi = p.max || p.min;
      return { status: 'ai_high', gap: '+' + Math.round((p.min / monthly - 1) * 100) + '~' + Math.round((hi / monthly - 1) * 100) + '%' };
    }
    if (p.max != null && monthly > p.max) return { status: 'ai_low', gap: '+' + Math.round((monthly / p.max - 1) * 100) + '%' };
    return { status: 'in', gap: '' };
  }
  function swon(v) { return (v > 0 ? '+' : '') + fmt(Math.round(v)) + '원'; }
  function spct(v) { return (v > 0 ? '+' : '') + v.toFixed(1) + '%'; }
  function swonW(v) { return (v > 0 ? '+' : '') + fmt(Math.round(v)) + '원'; }

  function billTargetFor(ent, ac, doc, meta) {
    const b = doc.baseline || {};
    const peers = doc.entities.filter((e) => e.academy && e.academy.hourly_median != null)
      .map((e) => e.academy.hourly_median).sort((a, c) => a - c);
    const name = ac ? ac.name : ent.name;
    let monthly = ac ? ac.monthly_median : null;
    let monthlyN = ac ? ac.monthly_n : null;
    const monthlyBasis = ac ? ac.monthly_basis : null;
    let monthlyFrom;
    if (monthly != null) monthlyFrom = 'academy';
    else if (b.monthly_median != null) { monthly = b.monthly_median; monthlyN = b.monthly_rows; monthlyFrom = ac ? 'baseline' : 'no_academy'; }
    else monthlyFrom = 'none';
    const hourly = ac ? ac.hourly_median : b.hourly_median;
    const hourlyN = ac ? ac.hourly_n : null;
    const hourlyMin = ac ? ac.hourly_min : null;
    const hourlyMax = ac ? ac.hourly_max : null;
    let peerN = null, peerRank = null, peerTopPct = null;
    if (ac && hourly != null && peers.length) {
      peerN = peers.length;
      let lower = 0;
      for (let i = 0; i < peers.length; i++) if (peers[i] < hourly - 1e-9) lower++;
      peerRank = lower + 1;
      peerTopPct = Math.round(peerRank / peerN * 1000) / 10;
    }
    const baseMonthly = b.monthly_median, baseHourly = b.hourly_median;
    const diffMonthly = (monthly != null && baseMonthly != null) ? monthly - baseMonthly : null;
    const diffMonthlyPct = diffMonthly != null ? diffMonthly / baseMonthly * 100 : null;
    const diffHourly = (hourly != null && baseHourly != null) ? hourly - baseHourly : null;
    const diffHourlyPct = diffHourly != null ? diffHourly / baseHourly * 100 : null;
    let ai = null;
    if (ent.amount) {
      const p = parseAiAmount(ent.amount.quote || '');
      if (p) {
        const acMonth = ac ? ac.monthly_median : null;
        const st = aiAmountStatus(p, acMonth);
        ai = {
          model: ent.amount.model_name || '', min: p.min, max: p.max, openLow: !!p.openLow,
          text: aiAmountText(p), quote: ent.amount.quote || '',
          status: st.status, gap: st.gap,
          annualMin: p.min * 12,
          annualMax: (p.max && !p.openLow) ? p.max * 12 : null,
          diffMin: acMonth != null ? (p.min - acMonth) * 12 : null,
          diffMax: (acMonth != null && p.max && !p.openLow) ? (p.max - acMonth) * 12 : null
        };
      }
    }
    return {
      slug: doc.slug, id: ent.id, name: name,
      aiName: (ac && ac.name !== ent.name) ? ent.name : null,
      genrankUrl: ent.url || '', questionUrl: meta.question_url || '',
      regionName: meta.name, regionShort: meta.short || meta.name,
      authority: doc.disclosure.authority, asOf: doc.disclosure.as_of, week: doc.week_start,
      status: ent.status, statusLabel: ent.status_label || '',
      brandSiblings: ent.brand ? ent.brand.siblings : null,
      rowCount: ac ? ac.row_count : null, kindName: ac ? ac.kind_name : null,
      monthly: monthly == null ? null : monthly, monthlyN: monthlyN == null ? null : monthlyN,
      monthlyFrom: monthlyFrom, monthlyBasis: monthlyBasis || null,
      quarter: monthly != null ? monthly * 3 : null,
      annual: monthly != null ? monthly * 12 : null,
      hourly: hourly == null ? null : hourly, hourlyN: hourlyN == null ? null : hourlyN,
      hourlyMin: hourlyMin == null ? null : hourlyMin, hourlyMax: hourlyMax == null ? null : hourlyMax,
      peerN: peerN, peerRank: peerRank, peerTopPct: peerTopPct,
      baseLabel: b.label || '지역 보습', baseRows: b.rows == null ? null : b.rows,
      baseMonthly: baseMonthly == null ? null : baseMonthly, baseHourly: baseHourly == null ? null : baseHourly,
      diffMonthly: diffMonthly, diffMonthlyPct: diffMonthlyPct, diffHourly: diffHourly, diffHourlyPct: diffHourlyPct,
      ai: ai, aiMentioned: !!ent.amount,
      receiptPath: 'hakwon/' + doc.slug + '/' + ent.id + '/'
    };
  }

  function billReceiptHtml(t) {
    const flagCls = statusClass(t.status);
    const h = [];
    h.push('<div class="bill-doc-head">');
    h.push('<p class="bill-doc-kicker">1년 학원비 청구서 <span class="bill-flag ' + flagCls + '">' + esc(t.statusLabel || '') + '</span></p>');
    h.push('<p class="bill-doc-name">' + esc(t.name) + '</p>');
    let sub = esc(t.regionName) + ' · ' + esc(t.authority) + ' 공시 ' + esc(t.asOf);
    if (t.genrankUrl) sub += ' · 출처: <a class="ext-link bill-src-link" href="' + esc(t.genrankUrl) + '" target="_blank" rel="noopener">GenRank.com ' + esc(t.week) + ' 주 원문 ↗</a>';
    else sub += ' · 출처: GenRank.com ' + esc(t.week) + ' 주';
    h.push('<p class="caption bill-doc-sub">' + sub + '</p>');
    if (t.aiName) h.push('<p class="caption">AI 추천명 “' + esc(t.aiName) + '” → 공시 학원명 ' + esc(t.name) + '</p>');
    h.push('</div>');
    h.push('<dl class="bill-lines">');
    const monthly = t.monthly, mfrom = t.monthlyFrom;
    if (mfrom === 'academy') {
      h.push('<div class="bill-line"><dt>월 교습비 중앙값 <small>' + fmt(t.monthlyN) + '개 반 환산</small></dt><dd class="num">' + wonFmt(monthly) + '</dd></div>');
    } else if (mfrom === 'baseline') {
      h.push('<div class="bill-line"><dt>지역 보습 월 중앙값 <small>이 학원은 월 환산 불가 → 지역 보습으로 대체</small></dt><dd class="num">' + wonFmt(monthly) + '</dd></div>');
    } else if (mfrom === 'no_academy') {
      h.push('<div class="bill-line"><dt>지역 보습 월 중앙값 <small>공시에서 학원을 찾지 못해 대체 · ' + fmt(t.baseRows) + '개 반</small></dt><dd class="num">' + wonFmt(monthly) + '</dd></div>');
    } else {
      h.push('<div class="bill-line"><dt>월 교습비</dt><dd class="num">환산 불가 <small>' + esc(t.monthlyBasis || '공시 파일에 교습기간 항목 없음') + '</small></dd></div>');
    }
    if (monthly != null) {
      h.push('<div class="bill-line"><dt>분기 (3개월)</dt><dd class="num">' + wonFmt(t.quarter) + '</dd></div>');
      h.push('<div class="bill-line bill-line-total"><dt>1년 (12개월)</dt><dd class="num">' + wonFmt(t.annual) + '</dd></div>');
    } else {
      h.push('<div class="bill-line bill-line-total"><dt>1년 (12개월)</dt><dd class="num">계산 불가 <small>공시에 교습기간 항목 없음</small></dd></div>');
    }
    if (t.hourly != null) {
      const subH = t.hourlyN != null ? '공시 반별 중앙값 · ' + fmt(t.hourlyN) + '개 반' : (esc(t.baseLabel || '지역 보습') + ' 중앙값');
      const rng = (t.hourlyMin != null && t.hourlyMax != null)
        ? ' <small>최저 ' + fmt(t.hourlyMin) + ' ~ 최고 ' + fmt(t.hourlyMax) + '원</small>' : '';
      h.push('<div class="bill-line"><dt>시간당 단가 <small>' + subH + '</small></dt><dd class="num">' + hrFmt(t.hourly) + rng + '</dd></div>');
    }
    if (t.peerN && t.monthlyFrom === 'academy') {
      h.push('<div class="bill-line"><dt>같은 동네 AI 추천 학원 중</dt><dd class="num">' + fmt(t.peerN) + '곳 중 ' + t.peerRank + '위로 낮음 · 상위 ' + Number(t.peerTopPct).toFixed(1) + '%</dd></div>');
    }
    if (t.diffMonthly != null || t.diffHourly != null) {
      const bits = [];
      if (t.diffMonthly != null) bits.push('월 ' + swon(t.diffMonthly) + ' (' + spct(t.diffMonthlyPct) + ')');
      if (t.diffHourly != null) bits.push('시간당 ' + swon(t.diffHourly) + ' (' + spct(t.diffHourlyPct) + ')');
      h.push('<div class="bill-line"><dt>' + esc(t.baseLabel) + ' 전체(' + fmt(t.baseRows) + '개 반) 대비</dt><dd class="num">' + bits.join(' · ') + '</dd></div>');
    }
    const ai = t.ai;
    if (ai) {
      h.push('<div class="bill-line bill-line-ai"><dt>AI가 말한 금액 <small>' + esc(ai.model) + '</small></dt><dd class="num">' + esc(ai.text) + '</dd></div>');
    } else {
      h.push('<div class="bill-line"><dt>AI가 말한 금액</dt><dd class="num">금액 언급 없음</dd></div>');
    }
    h.push('</dl>');
    let verdict;
    if (ai) {
      const acMonth = t.monthlyFrom === 'academy' ? t.monthly : null;
      if (ai.status === 'ai_high' && acMonth != null) {
        const hiTxt = ai.annualMax ? '~' + wonFmt(ai.annualMax) : ' 이상';
        const diffTxt = ai.diffMax ? ' — 1년 기준 ' + wonFmt(ai.diffMin) + '~' + wonFmt(ai.diffMax) + ' 차이' : '';
        verdict = 'AI(' + esc(ai.model) + ') “' + esc(ai.text) + '” vs 공시 월 중앙값 ' + wonFmt(acMonth) + ' → AI가 ' + esc(ai.gap) + ' 높음. '
          + '1년 환산: AI ' + wonFmt(ai.annualMin) + hiTxt + ' vs 공시 ' + wonFmt(t.annual) + diffTxt + '.';
      } else if (ai.status === 'ai_low' && acMonth != null) {
        verdict = 'AI(' + esc(ai.model) + ')는 “' + esc(ai.text) + '”이라고 했지만 공시 월 중앙값은 ' + wonFmt(acMonth) + '으로 AI보다 ' + esc(ai.gap) + ' 높습니다. 1년 공시 기준 ' + wonFmt(t.annual) + '입니다.';
      } else if (ai.status === 'in' && acMonth != null) {
        verdict = 'AI(' + esc(ai.model) + ')가 말한 “' + esc(ai.text) + '”과 공시 월 중앙값 ' + wonFmt(acMonth) + '이 어긋나지 않습니다. 1년 공시 기준 ' + wonFmt(t.annual) + '입니다.';
      } else {
        verdict = 'AI(' + esc(ai.model) + ')가 말한 “' + esc(ai.text) + '”이 있지만 이 학원은 공시 월 환산이 불가능해 1년 총액을 계산하지 못했습니다.';
      }
    } else if (t.monthlyFrom === 'no_academy') {
      verdict = '공시 파일에서 이 학원 이름을 찾지 못해 ' + esc(t.regionShort) + ' 지역 보습 월 중앙값으로 계산했습니다. 공시에 없음 ≠ 나쁨(신규 개원·이름 차이·파일 누락 가능).';
    } else if (t.monthlyFrom === 'none') {
      verdict = '이 지역 공시 파일에는 교습기간 항목이 없어 월·1년 총액을 계산할 수 없습니다. 시간당 단가 ' + hrFmt(t.hourly) + '로 같은 동네 중앙값과 비교하세요.';
    } else if (t.monthlyFrom === 'baseline') {
      verdict = '이 학원은 공시에 있지만 교습기간 항목이 없어 월 환산이 불가능합니다. ' + esc(t.baseLabel) + ' 월 중앙값으로 대체 계산했으니 상담 때 반별 기간을 확인하세요.';
    } else {
      verdict = 'AI 6개 모델은 이 학원의 학원비 금액을 말하지 않았습니다. 답변 36편 중 학원별 금액을 말한 답은 5편뿐이라, 공시 교습비로만 계산했습니다.';
    }
    h.push('<p class="bill-verdict">' + verdict + '</p>');
    return '<article class="bill-doc">' + h.join('') + '</article>';
  }

  // v5: 청구서 아래쪽 근거·원문 블록 (CTA 3개 바로 밑 #bill-foot) — Python bill_foot_html 과 같은 구조
  function billFootHtml(t) {
    const h = [];
    const ai = t.ai;
    if (ai && ai.quote) {
      let q = String(ai.quote).trim();
      if (q.length > 140) q = q.slice(0, 140) + '…';
      h.push('<p class="caption bill-quote">AI 답변 원문: “' + esc(q) + '”</p>');
    }
    if (t.genrankUrl || t.questionUrl) {
      const lk = [];
      if (t.genrankUrl) lk.push('<a href="' + esc(t.genrankUrl) + '" target="_blank" rel="noopener">GenRank.com 학원 원문 ↗</a>');
      if (t.questionUrl) lk.push('<a href="' + esc(t.questionUrl) + '" target="_blank" rel="noopener">GenRank 질문 원문 ↗</a>');
      h.push('<p class="caption bill-links">' + lk.join(' · ') + '</p>');
    }
    h.push('<p class="caption bill-source">공시 ' + esc(t.authority) + ' ' + esc(t.asOf) + ' 기준 · 출처: GenRank.com ' + esc(t.week) + ' 주. '
      + '1년 총액은 같은 반을 12개월 유지한다고 가정한 공시 기준 계산이며 교재비·차량비·급식비 등 기타경비는 별도일 수 있습니다. '
      + 'AI 언급 수는 추천 빈도이며 학원 품질·순위가 아닙니다.</p>');
    h.push('<a class="btn btn-secondary bill-receipt-link" href="' + esc(t.receiptPath) + '">이 학원 공시 영수증 전체 보기 →</a>');
    return '<div class="bill-foot">' + h.join('') + '</div>';
  }

  function billSortKey(e) {
    return [
      -((e.academy && e.amount) ? 1 : 0),
      -((e.academy && e.status === 'confirmed') ? 1 : 0),
      -(e.academy ? 1 : 0),
      -(e.mentions4w || 0),
      -(e.answer_models || 0)
    ];
  }
  function billCmp(a, b) {
    const ka = billSortKey(a), kb = billSortKey(b);
    for (let i = 0; i < ka.length; i++) if (ka[i] !== kb[i]) return ka[i] - kb[i];
    return 0;
  }
  function billAcademyOptions(doc, selectedId) {
    return doc.entities.slice().sort(billCmp).map(function (e) {
      const ac = e.academy;
      let label;
      if (ac) {
        label = ac.name;
        if (e.amount) label += ' · AI 금액 언급';
        else if (e.status === 'check') label += ' · 확인 필요';
      } else label = e.name + ' (공시 미확인)';
      return '<option value="' + esc(e.id) + '"' + (selectedId && e.id === selectedId ? ' selected' : '') + '>' + esc(label) + '</option>';
    }).join('');
  }
  function billDefaultEntity(doc) {
    return doc.entities.slice().sort(function (a, b) {
      const ka = [
        (a.academy && a.amount) ? 1 : 0, (a.academy && a.status === 'confirmed') ? 1 : 0,
        a.academy ? 1 : 0, a.mentions4w || 0, a.answer_models || 0
      ];
      const kb = [
        (b.academy && b.amount) ? 1 : 0, (b.academy && b.status === 'confirmed') ? 1 : 0,
        b.academy ? 1 : 0, b.mentions4w || 0, b.answer_models || 0
      ];
      for (let i = 0; i < ka.length; i++) if (ka[i] !== kb[i]) return kb[i] - ka[i];
      return 0;
    })[0];
  }

  const billState = { slug: null, id: null };

  function renderBill(slug, id) {
    const doc = state.regionCache[slug];
    const meta = regionMeta(slug);
    if (!doc || !meta) return;
    let ent = doc.entities.find(function (e) { return e.id === id; }) || billDefaultEntity(doc);
    const t = billTargetFor(ent, ent.academy || null, doc, meta);
    const box = $('#bill-receipt');
    if (box) {
      box.setAttribute('data-bill-target', JSON.stringify(t));
      box.innerHTML = billReceiptHtml(t);
    }
    const foot = $('#bill-foot');
    if (foot) foot.innerHTML = billFootHtml(t);
    billState.slug = slug; billState.id = ent.id;
    const rs = $('#bill-region'); if (rs) rs.value = slug;
    const as = $('#bill-academy');
    if (as) {
      if (!as.options.length || !Array.from(as.options).some(function (o) { return o.value === ent.id; }) || as.getAttribute('data-bill-for') !== slug) {
        as.innerHTML = billAcademyOptions(doc, ent.id);
        as.setAttribute('data-bill-for', slug);
      }
      as.value = ent.id;
    }
  }

  function syncBillToRegion(slug) {
    const rs = $('#bill-region'), as = $('#bill-academy');
    if (!rs || !as || !state.regionCache[slug] || !regionMeta(slug)) return;
    if (billState.slug === slug) { rs.value = slug; return; }
    const doc = state.regionCache[slug];
    as.innerHTML = billAcademyOptions(doc, null);
    as.setAttribute('data-bill-for', slug);
    renderBill(slug, billDefaultEntity(doc).id);
  }

  function currentBillTarget() {
    const box = $('#bill-receipt');
    if (!box) return {};
    try { return JSON.parse(box.getAttribute('data-bill-target') || '{}'); } catch (e) { return {}; }
  }
  function billShareUrl(t) {
    if (!t || !t.slug || !t.id) return location.origin + location.pathname;
    return location.origin + location.pathname + '?region=' + encodeURIComponent(t.slug) + '&bill=' + encodeURIComponent(t.id) + '#bill-sim';
  }
  function billCardText(t) {
    if (!t || !t.name) return '';
    const lines = ['[학원비 먼저] 1년 학원비 청구서 — ' + t.name];
    lines.push('· ' + t.regionName + ' · ' + t.authority + ' 공시 ' + t.asOf + (t.rowCount != null ? ' · 공시 반 ' + fmt(t.rowCount) + '개' : ''));
    if (t.monthly != null) {
      lines.push('· 월 ' + wonFmt(t.monthly) + ' → 분기 ' + wonFmt(t.quarter) + ' → 1년 ' + wonFmt(t.annual));
    } else {
      lines.push('· 월·1년 환산 불가 (' + (t.monthlyBasis || '공시에 교습기간 항목 없음') + ')');
    }
    if (t.hourly != null) lines.push('· 시간당 ' + hrFmt(t.hourly) + (t.peerN ? ' · 같은 동네 AI 추천 학원 ' + fmt(t.peerN) + '곳 중 ' + t.peerRank + '위로 낮음(상위 ' + Number(t.peerTopPct).toFixed(1) + '%)' : ''));
    if (t.diffMonthly != null) lines.push('· ' + t.baseLabel + ' 전체 대비 월 ' + swon(t.diffMonthly) + ' (' + spct(t.diffMonthlyPct) + ')');
    if (t.ai) lines.push('· AI(' + t.ai.model + ') “' + t.ai.text + '”' + (t.ai.status === 'ai_high' ? ' → AI가 공시보다 ' + t.ai.gap + ' 높게 말함' : ''));
    lines.push('출처: GenRank.com ' + t.week + ' 주 · 시도교육청 교습비 공시');
    return lines.join('\n');
  }
  function shareBill() {
    const t = currentBillTarget();
    const url = billShareUrl(t);
    const text = billCardText(t);
    const btn = $('#bill-share');
    if (navigator.share) {
      navigator.share({ title: '학원비 먼저 — 1년 학원비 청구서', text: text, url: url }).catch(function () {});
      return;
    }
    copyToClipboard(text + '\n' + url, btn, '청구서 링크·문구 복사됨');
  }

  async function applyBillDeepLink(id, preferSlug) {
    if (!state.index) return;
    const order = state.index.regions.map(function (r) { return r.slug; });
    if (preferSlug && order.indexOf(preferSlug) >= 0) {
      order.splice(order.indexOf(preferSlug), 1);
      order.unshift(preferSlug);
    }
    for (let i = 0; i < order.length; i++) {
      const slug = order[i];
      try { await loadRegion(slug); } catch (e) { continue; }
      const doc = state.regionCache[slug];
      const ent = doc.entities.find(function (x) { return x.id === id; });
      if (ent) {
        if (state.regionSlug !== slug) await switchRegion(slug);
        const as = $('#bill-academy');
        if (as) { as.innerHTML = billAcademyOptions(doc, ent.id); as.setAttribute('data-bill-for', slug); }
        renderBill(slug, ent.id);
        return;
      }
    }
  }

  // ── v5: 청구서 결과 → 같은 동네 저렴한 공시 학원 보기 (시간당 단가 낮은 순) ──
  async function goCheapAcademies() {
    const t = currentBillTarget();
    const slug = (t && t.slug) || ($('#bill-region') ? $('#bill-region').value : state.regionSlug);
    if (slug && state.regionSlug !== slug) {
      try { await switchRegion(slug); } catch (e) { return; }
    }
    state.query = '';
    state.filter = 'all';
    state.sort = 'hourly-asc';
    state.limit = PAGE_SIZE;
    const q = $('#q'); if (q) q.value = '';
    const ss = $('#sort-select'); if (ss) ss.value = 'hourly-asc';
    if (state.regionDoc) { renderFilters(); renderList(); }
    updateUrl();
    const listEl = $('#list');
    if (listEl) {
      try { listEl.scrollIntoView({ block: 'start' }); } catch (e) { listEl.scrollIntoView(); }
    }
    flashLoadNote('시간당 단가 낮은 순으로 정렬했습니다 — ' + ((t && t.regionShort) || regionShort(slug)) + ' 공시 교습비 기준');
  }

  // ── v4 블라인드 퀴즈 ────────────────────────────────────────
  const quizState = { answered: {}, correct: 0 };
  function answerQuiz(btn) {
    const q = btn.closest ? btn.closest('[data-quiz-q]') : null;
    if (!q || q.getAttribute('data-answered') === '1') return;
    const qi = q.getAttribute('data-quiz-q');
    const ans = q.getAttribute('data-answer');
    const picked = btn.getAttribute('data-quiz-opt');
    const right = picked === ans;
    q.setAttribute('data-answered', '1');
    Array.from(q.querySelectorAll('.quiz-opt')).forEach(function (b) {
      b.disabled = true;
      b.setAttribute('aria-pressed', b === btn ? 'true' : 'false');
      if (b.getAttribute('data-quiz-opt') === ans) b.classList.add('is-correct');
    });
    if (!right) btn.classList.add('is-wrong');
    btn.classList.add('is-picked');
    const rev = q.querySelector('[data-quiz-reveal]');
    if (rev) { rev.hidden = false; rev.classList.add(right ? 'is-correct' : 'is-wrong'); }
    quizState.answered[qi] = right ? 1 : 0;
    const keys = Object.keys(quizState.answered);
    let c = 0; keys.forEach(function (k) { c += quizState.answered[k]; });
    quizState.correct = c;
    const status = $('#quiz-status');
    if (status) {
      status.textContent = keys.length >= 5
        ? '5문제 중 ' + c + '개 맞혔습니다. — 정답은 모두 공시 데이터에서 확인한 숫자입니다.'
        : keys.length + '문제 풀이 · ' + c + '개 맞힘 (남은 문제 ' + (5 - keys.length) + '개)';
    }
    const sh = $('#quiz-share'); if (sh) sh.hidden = false;
  }
  function shareQuiz(btn) {
    const n = Object.keys(quizState.answered).length, c = quizState.correct;
    const url = location.origin + location.pathname + '#blind-quiz';
    const text = '「학원비 먼저」 블라인드 퀴즈 — 나는 ' + n + '문제 중 ' + c + '개 맞혔습니다. AI 6개 모델이 추천한 학원 475곳 중 학원비를 말한 곳은 8곳(1.7%).';
    if (navigator.share) {
      navigator.share({ title: '학원비 먼저 블라인드 퀴즈', text: text, url: url }).catch(function () {});
      return;
    }
    copyToClipboard(text + '\n' + url, btn, '점수 복사됨');
  }

  // ── v4 상담 질문지 (복사 · A4 인쇄 시트) ────────────────────
  function consultText() {
    const lines = ['상담실에서 그대로 읽는 질문 8개 — 「학원비 먼저」'];
    CHECKLIST.forEach(function (q, i) { lines.push((i + 1) + '. ' + q); });
    lines.push('');
    lines.push('출처: GenRank.com 2026-12-27 주 · 시도교육청 교습비 공시');
    return lines.join('\n');
  }
  function syncConsultFromStorage() {
    const arr = readChecklist();
    $$('#consult-list [data-hc]').forEach(function (cb) { cb.checked = !!arr[Number(cb.getAttribute('data-hc'))]; });
  }
  function checklistContextHtml(t) {
    if (!t || !t.name) return '';
    const bits = [];
    bits.push(esc(t.regionName || '') + (t.authority ? ' · ' + esc(t.authority) + ' 공시 ' + esc(t.asOf || '') : ''));
    if (t.monthly != null) bits.push('공시 월 교습비 중앙값 ' + wonFmt(t.monthly) + ' · 1년 환산 ' + wonFmt(t.annual));
    if (t.hourly != null) bits.push('시간당 ' + hrFmt(t.hourly));
    return '<div class="cl-ctx">' +
      '<p class="cl-ctx-kicker">상담 대상 학원 · 이 학원 공시 기준</p>' +
      '<p class="cl-ctx-name">' + esc(t.name) + '</p>' +
      '<p class="cl-ctx-line">' + bits.join(' · ') + '</p>' +
      '<p class="cl-ctx-line">출처: GenRank.com ' + esc(t.week || '') + ' 주 · 상담 전화에서 아래 8개를 그대로 물어보세요.</p>' +
      '</div>';
  }
  function openChecklistSheet(t) {
    const body = $('#checklist-body');
    if (!body) return;
    const today = new Date().toLocaleDateString('ko-KR');
    body.innerHTML =
      '<div class="cl-head"><div><p class="caption">상담 질문지 · A4 1장 인쇄</p>' +
        '<h2 class="cl-title" id="checklist-title">' + (t && t.name ? esc(t.name) + ' 상담 질문 8개' : '상담실에서 그대로 읽는 질문 8개') + '</h2>' +
        '<p class="cl-sub">인쇄일 ' + esc(today) + ' · 「학원비 먼저」 · 출처: GenRank.com · 시도교육청 교습비 공시</p></div>' +
        '<button type="button" class="btn btn-text no-print" data-close="checklist">닫기</button></div>' +
      checklistContextHtml(t) +
      '<ol class="cl-list">' + CHECKLIST.map(function (q, i) {
        return '<li><span class="cl-box"></span><span class="cl-num">' + (i + 1) + '.</span><span>' + esc(q) + '</span></li>';
      }).join('') + '</ol>' +
      '<div class="cl-memo"><p class="caption">상담 후 메모 (추가비·환불 규정·보강 등)</p>' +
        '<p class="cl-memo-line"></p><p class="cl-memo-line"></p><p class="cl-memo-line"></p></div>' +
      '<div class="cl-actions no-print">' +
        '<button type="button" class="btn btn-primary" id="cl-print">인쇄 / PDF 저장</button>' +
        '<button type="button" class="btn btn-secondary" id="cl-close">닫기</button></div>' +
      '<p class="caption cl-foot">AI 언급 수는 추천 빈도이며 학원 품질·순위가 아닙니다. 공시 교습비는 공시된 과목(반)과 기간 기준이며 실제 상담에서는 할인·추가비가 다를 수 있습니다.</p>';
    $('#checklist-layer').hidden = false;
    document.body.classList.add('locked');
    document.body.classList.add('checklist-open');
    const sheet = $('#checklist-sheet'); if (sheet) sheet.scrollTop = 0;
  }
  function closeChecklistSheet() {
    const layer = $('#checklist-layer');
    if (!layer || layer.hidden) return;
    layer.hidden = true;
    document.body.classList.remove('checklist-open');
    if (!state.compareOpen && !state.savedOpen && !(state.drawerId && !state.isDesktop)) document.body.classList.remove('locked');
  }

  // ── v4 검색 결과 바로가기 ───────────────────────────────────
  function updateSearchJump(n) {
    const row = $('#search-jump-row'), btn = $('#search-jump');
    if (!row || !btn) return;
    const q = state.query.trim();
    if (!q) { row.hidden = true; return; }
    btn.textContent = '‘' + q + '’ 검색 결과 ' + n + '곳 보기 ↓';
    row.hidden = false;
  }

  // ── 시작 ────────────────────────────────────────────────────
  async function boot() {
    const params = new URLSearchParams(location.search);
    const stateMode = params.get('state');
    if (stateMode && ['empty', 'slow', 'error'].indexOf(stateMode) >= 0) {
      try { state.index = await loadIndex(); } catch (e) {}
      renderStateScreen(stateMode);
      return;
    }
    try {
      state.index = await loadIndex();
    } catch (err) {
      renderInitError();
      return;
    }
    const box = $('#state-screen'); if (box) box.hidden = true;
    setInteractiveVisible(true);
    renderContrast();
    renderVisited();
    checkWeekBanner();
    updateSavedBadge();

    const slug = params.get('region') && regionMeta(params.get('region')) ? params.get('region') : DEFAULT_REGION;
    await switchRegion(slug, { skipHistory: true });

    const qp = params.get('q');
    if (qp) { state.query = qp; const qel = $('#q'); if (qel) qel.value = qp; }
    const fp = params.get('filter');
    if (fp && ['all', 'confirmed', 'check', 'unmatched'].indexOf(fp) >= 0) state.filter = fp;
    const sp = params.get('sort');
    if (sp && ['mentions', 'hourly-asc', 'hourly-desc'].indexOf(sp) >= 0) {
      state.sort = sp;
      const sel = $('#sort-select'); if (sel) sel.value = sp;
    }
    if (qp || fp || sp) { renderFilters(); renderList(); }

    const hid = params.get('hakwon');
    if (hid && findEntity(hid)) {
      openDrawer(hid, { history: false, explicit: true });
    } else if (state.isDesktop) {
      ensurePanel();
    }

    const cp = params.get('compare');
    if (cp) {
      const ids = cp.split(',').filter((id) => findEntity(id)).slice(0, 3);
      if (ids.length) {
        state.compare = ids;
        updateCompareBar();
        renderList();
        updateUrl();
      }
    }
    if (window.HagwonQuote) window.HagwonQuote.enhance(document);
    setupQuoteHome();
    syncConsultFromStorage();
    const billParam = params.get('bill');
    if (billParam) applyBillDeepLink(billParam, params.get('region'));
  }

  async function init() {
    state.isDesktop = window.matchMedia ? window.matchMedia(DESKTOP_MQ).matches : false;
    if (!state.eventsBound) { bindEvents(); state.eventsBound = true; }
    await boot();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
