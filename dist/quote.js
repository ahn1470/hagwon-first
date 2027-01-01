'use strict';
/* 「학원비 먼저」 v3 — 상담 견적 즉석 검증기 (공용, 외부 라이브러리 0 · 네트워크 호출 0 · 이 브라우저에서만 계산)
   쓰는 곳: 첫 화면(#quote-check) · 영수증 패널 · 475쪽 정적 학원 페이지
   공개 API: window.HagwonQuote = { markup(target), enhance(root), setTarget(el, target) }
   정적 HTML 에는 <div data-quote-widget data-target='{...}'>…</div> 가 미리 렌더되어 있고,
   enhance() 가 폼 제출·복사만 연결한다. (JS 없이도 첫 HTML 에 대조 기준·입력칸·안내가 보인다.) */
(function () {
  var WEEKS_PER_MONTH = 4.345;

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function fmt(n) { return n == null ? '—' : Math.round(Number(n)).toLocaleString('ko-KR'); }
  function won(n) { return n == null ? '—' : fmt(n) + '원'; }
  function hr(n) { return n == null ? '—' : fmt(n) + '원/시간'; }
  function pctTxt(p) { return (p > 0 ? '+' : '') + p.toFixed(1) + '%'; }
  function signedWon(d) { return (d > 0 ? '+' : '') + fmt(d) + '원'; }
  function num(v) {
    var s = String(v == null ? '' : v).replace(/[^\d.]/g, '');
    if (!s || s === '.') return null;
    var n = Number(s);
    return isFinite(n) && n > 0 ? n : null;
  }

  function targetLineHtml(t) {
    var parts = [];
    parts.push('<span class="qt-k">대조 기준</span> <b>' + esc(t.name) + '</b>');
    if (t.monthlyMedian != null) {
      parts.push('공시 월 교습비 중앙값 <b class="num">' + won(t.monthlyMedian) + '</b>' +
        (t.monthlyN ? '(' + fmt(t.monthlyN) + '개 반 환산)' : ''));
    } else if (t.rowCount == null && t.baselineMonthly != null) {
      parts.push('학원 공시 없음 → ' + esc(t.baselineLabel || '지역 보습') + ' 월 중앙값 <b class="num">' + won(t.baselineMonthly) + '</b>로 대체');
    } else if (t.baselineMonthly != null) {
      parts.push('월 환산 불가 → ' + esc(t.baselineLabel || '지역 보습') + ' 월 중앙값 <b class="num">' + won(t.baselineMonthly) + '</b>로 대체');
    } else {
      parts.push('월 환산 불가(공시 파일에 교습기간 항목 없음) → 시간당 단가로만 비교');
    }
    if (t.hourlyMedian != null) {
      parts.push('시간당 중앙값 <b class="num">' + hr(t.hourlyMedian) + '</b>' +
        (t.hourlyMin != null && t.hourlyMax != null
          ? ' <span class="caption">(최저 ' + fmt(t.hourlyMin) + ' ~ 최고 ' + fmt(t.hourlyMax) + '원 · ' + fmt(t.hourlyN) + '개 반)</span>'
          : ''));
    } else if (t.baselineHourly != null) {
      parts.push('지역 보습 시간당 중앙값 <b class="num">' + hr(t.baselineHourly) + '</b>');
    }
    parts.push('<span class="caption">' + esc(t.authority || '') + ' ' + esc(t.asOf || '') + ' 기준 · 출처: GenRank.com ' + esc(t.week || '') + ' 주</span>');
    var html = parts.join(' · ');
    if (t.note) html += '<br><span class="caption qt-note">' + esc(t.note) + '</span>';
    return html;
  }

  function hintHtml() {
    return '<p class="caption quote-hint">월 금액을 입력하고 ‘공시와 대조하기’를 누르면 <b>차이(원·%)</b> · <b>도장 판정</b> · <b>전화할 때 그대로 읽는 확인 질문 3줄</b>이 바로 나옵니다. 계산은 이 브라우저에서만 하며 어디에도 보내지 않습니다.</p>';
  }

  var QUOTE_NOTE = '<p class="caption quote-note">참고: 공시 금액은 순수 교습비 기준이며 교재비·차량비 등 기타경비는 별도일 수 있습니다. 이 도장 판정은 상담 전에 물어볼 것을 정리해 주는 참고값이며, 학원의 실제 견적을 확정하지 않습니다. 입력값은 이 브라우저 안에서만 계산하며 어디에도 저장·전송되지 않습니다.</p>';

  function markup(t) {
    return '' +
      '<p class="quote-target" data-quote-target-line>' + targetLineHtml(t) + '</p>' +
      '<form class="quote-form" data-quote-form novalidate>' +
        '<label class="quote-field quote-field-amount">' +
          '<span class="quote-label">월 금액 <b>(원)</b></span>' +
          '<input class="input quote-input" type="text" inputmode="numeric" autocomplete="off" placeholder="예: 450000" data-quote-amount>' +
        '</label>' +
        '<div class="quote-row">' +
          '<label class="quote-field">' +
            '<span class="quote-label">주당 수업 시간 <b>(분 · 선택)</b></span>' +
            '<input class="input quote-input" type="text" inputmode="numeric" autocomplete="off" placeholder="주 2회 90분 → 180" data-quote-minutes>' +
          '</label>' +
          '<label class="quote-field">' +
            '<span class="quote-label">주당 회차 <b>(회 · 선택)</b></span>' +
            '<input class="input quote-input" type="text" inputmode="numeric" autocomplete="off" placeholder="예: 2" data-quote-times>' +
          '</label>' +
        '</div>' +
        '<button type="submit" class="btn btn-primary quote-submit" data-quote-submit>공시와 대조하기</button>' +
      '</form>' +
      '<div class="quote-result" data-quote-result aria-live="polite">' + hintHtml() + '</div>' +
      QUOTE_NOTE;
  }

  function evaluate(t, amount, minutes, times) {
    var refM = t.monthlyMedian != null ? t.monthlyMedian : (t.baselineMonthly != null ? t.baselineMonthly : null);
    var refMIsAcademy = t.monthlyMedian != null;
    var refMLabel = refMIsAcademy ? '공시 월 교습비 중앙값' : ((t.baselineLabel || '지역 보습') + ' 월 중앙값');
    var refMN = refMIsAcademy ? t.monthlyN : t.baselineMonthlyN;
    var refH = t.hourlyMedian != null ? t.hourlyMedian : (t.baselineHourly != null ? t.baselineHourly : null);
    var refHLabel = t.hourlyMedian != null ? '공시 시간당 중앙값' : ((t.baselineLabel || '지역 보습') + ' 시간당 중앙값');

    var mDiff = refM != null ? amount - refM : null;
    var mPct = refM != null ? (amount / refM - 1) * 100 : null;
    var monthlyHours = minutes != null ? minutes * WEEKS_PER_MONTH / 60 : null;
    var hourAmt = monthlyHours != null ? amount / monthlyHours : null;
    var hPct = (hourAmt != null && refH != null) ? (hourAmt / refH - 1) * 100 : null;

    var level = 'ok';
    var flags = [];
    function bump(lv) {
      if (lv === 'over') level = 'over';
      else if (lv === 'check' && level === 'ok') level = 'check';
    }

    if (mPct != null) {
      if (mPct > 25) { level = 'over'; flags.push('월 금액이 ' + refMLabel + '보다 ' + pctTxt(mPct) + ' 높습니다.'); }
      else if (mPct > 5) { bump('check'); flags.push('월 금액이 ' + refMLabel + '보다 ' + pctTxt(mPct) + ' 높습니다.'); }
      else if (mPct < -35) { bump('check'); flags.push('월 금액이 ' + refMLabel + '보다 ' + pctTxt(mPct) + ' 낮습니다 — 더 짧은 반·기간 기준인지 확인이 필요합니다.'); }
    }
    if (hourAmt != null) {
      if (t.hourlyMax != null && hourAmt > t.hourlyMax * 1.05) {
        level = 'over';
        flags.push('환산 시간당 단가가 이 학원 공시 최고(' + hr(t.hourlyMax) + ')를 넘습니다.');
      } else if (t.hourlyMax != null && hourAmt > t.hourlyMax) {
        bump('check');
        flags.push('환산 시간당 단가가 이 학원 공시 최고(' + hr(t.hourlyMax) + ')를 넘습니다.');
      }
      if (hPct != null && hPct > 5) {
        bump('check');
        flags.push('환산 시간당 단가가 ' + refHLabel + '보다 ' + pctTxt(hPct) + ' 높습니다.');
      } else if (hPct != null && hPct < -35) {
        bump('check');
        flags.push('환산 시간당 단가가 ' + refHLabel + '보다 ' + pctTxt(hPct) + ' 낮습니다 — 수업 시간이 더 긴 반인지 확인이 필요합니다.');
      }
    }
    if (refM == null && hourAmt == null) {
      level = 'need';
      flags.push('이 지역 공시는 월 환산이 불가능합니다. 주당 수업 시간(분)을 입력해야 시간당 단가로 비교할 수 있습니다.');
    }

    var stamp;
    if (level === 'ok') stamp = { cls: 'ok', label: '공시 범위 안' };
    else if (level === 'check') stamp = { cls: 'check', label: '확인 필요' };
    else if (level === 'over') stamp = { cls: 'over', label: '공시 초과 · 특강/교재 확인' };
    else stamp = { cls: 'need', label: '비교 자료 부족' };

    // 확인 질문 3줄
    var q1;
    if (refM != null) {
      q1 = '공시 월 교습비 중앙값은 ' + won(refM) + (refMN ? ' (' + fmt(refMN) + '개 반 환산)' : '') + '입니다. 말씀하신 ' + won(amount) + '에는 교재비·모의고사비·차량비·급식비가 포함된 금액인가요, 순수 교습비인가요?';
    } else {
      q1 = '이 지역 공시 파일에는 교습기간 항목이 없어 월 금액을 바로 비교할 수 없습니다. 말씀하신 ' + won(amount) + '은 몇 개월·주 몇 회 기준 총액인가요?';
    }
    var q2;
    var hourFoot = refH != null
      ? (t.hourlyMedian != null
        ? '공시 시간당 중앙값 ' + hr(refH) + (t.hourlyMin != null && t.hourlyMax != null ? ' (최저 ' + fmt(t.hourlyMin) + '~최고 ' + fmt(t.hourlyMax) + '원)' : '') + '과 같은 기준인가요?'
        : refHLabel + ' ' + hr(refH) + '과 같은 기준인가요?')
      : '';
    if (hourAmt != null) {
      q2 = '주당 ' + fmt(minutes) + '분' + (times != null ? ' (주 ' + fmt(times) + '회)' : '') + ' 기준 월 약 ' + monthlyHours.toFixed(1) + '시간, 시간당 ' + hr(hourAmt) + '으로 환산됩니다. ' + hourFoot + ' 주당 실제 수업 시간과 회차를 알려 주세요.';
    } else if (refH != null) {
      q2 = '주당 수업 시간(분)과 주당 회차가 어떻게 되나요? ' + hourFoot + ' 비교하려면 주당 총 수업 시간(분)이 필요합니다.';
    } else {
      q2 = '주당 수업 시간(분)과 주당 회차는 어떻게 되나요?';
    }
    var q3;
    if (t.rowCount != null) {
      q3 = '그 금액이 공시된 ' + fmt(t.rowCount) + '개 반 중 어느 반의 교습비인가요? ' +
        (t.extraRows
          ? '이 학원은 기타경비가 있는 반이 ' + fmt(t.extraRows) + '개(최대 ' + won(t.extraMax) + ') 있습니다. 교습비와 기타경비를 나눠서 알려 주세요.'
          : '공시된 반에는 기타경비가 없습니다. 교재비·모의고사비가 별도인지 확인하세요.') +
        ' 형제·재등록·현금 할인이나 특강이 붙은 금액인가요?';
    } else {
      q3 = '이 학원은 공시 파일에서 이름을 찾지 못했습니다. 학원 이름·주소·등록번호와 반별 교습비·교습기간을 직접 확인할 수 있나요?';
    }

    return {
      cls: stamp.cls, label: stamp.label, level: level, flags: flags,
      refM: refM, refMN: refMN, refMLabel: refMLabel, refH: refH, refHLabel: refHLabel,
      mDiff: mDiff, mPct: mPct, monthlyHours: monthlyHours, hourAmt: hourAmt, hPct: hPct,
      questions: [q1, q2, q3]
    };
  }

  function diffHeadline(v) {
    if (v.mDiff != null) {
      var dir = v.mDiff > 0 ? '높음' : (v.mDiff < 0 ? '낮음' : '같음');
      return '<b class="num">' + signedWon(v.mDiff) + '</b> · <b class="num">' + pctTxt(v.mPct) + '</b> <span>' + dir + '</span> <small>(공시 월 중앙값 ' + won(v.refM) + ' 대비)</small>';
    }
    if (v.hPct != null) {
      return '<b class="num">' + pctTxt(v.hPct) + '</b> <span>' + (v.hPct > 0 ? '높음' : (v.hPct < 0 ? '낮음' : '같음')) + '</span> <small>(공시 시간당 중앙값 ' + hr(v.refH) + ' 대비)</small>';
    }
    return '<span>월 금액만으로는 비교할 참고값이 없습니다. 주당 수업 시간(분)을 함께 입력해 주세요.</span>';
  }

  function row(k, v) {
    return '<div class="qb-row"><dt>' + k + '</dt><dd>' + v + '</dd></div>';
  }

  function resultHtml(t, v, amount, minutes, times) {
    var h = '<div class="quote-verdict">';
    h += '<span class="stamp q-stamp ' + v.cls + '">' + esc(v.label) + '</span>';
    h += '<p class="quote-diff">' + diffHeadline(v) + '</p>';
    h += '<dl class="quote-basis">';
    h += row('입력한 월 금액', '<b class="num">' + won(amount) + '</b>' + (minutes != null ? ' · 주당 ' + fmt(minutes) + '분' + (times != null ? ' · 주 ' + fmt(times) + '회' : '') : ''));
    if (v.mDiff != null) {
      h += row('공시 월 중앙값', '<b class="num">' + won(v.refM) + '</b>' + (v.refMN ? ' <span class="caption">' + fmt(v.refMN) + '개 반 환산</span>' : ''));
      h += row('차이', '<b class="num">' + signedWon(v.mDiff) + ' (' + pctTxt(v.mPct) + ')</b>');
    }
    if (v.hourAmt != null) {
      h += row('환산 시간당 단가', '<b class="num">' + hr(v.hourAmt) + '</b>' + (v.hPct != null ? ' <span class="caption">(' + pctTxt(v.hPct) + ')</span>' : '') + ' <span class="caption">주당 ' + fmt(minutes) + '분 × 4.345주 ÷ 12</span>');
    }
    if (v.refH != null) {
      h += row(v.refHLabel, '<b class="num">' + hr(v.refH) + '</b>' + (t.hourlyMedian != null && t.hourlyMin != null && t.hourlyMax != null ? ' <span class="caption">최저 ' + fmt(t.hourlyMin) + ' ~ 최고 ' + fmt(t.hourlyMax) + '원</span>' : ''));
    }
    h += '</dl>';
    if (v.flags.length) {
      h += '<ul class="quote-flags">' + v.flags.map(function (f) { return '<li>' + esc(f) + '</li>'; }).join('') + '</ul>';
    }
    h += '<p class="q-questions-title">전화할 때 그대로 읽는 확인 질문 3줄</p>';
    h += '<ol class="quote-questions">' + v.questions.map(function (q) { return '<li>' + esc(q) + '</li>'; }).join('') + '</ol>';
    h += '<div class="quote-actions"><button type="button" class="btn btn-secondary quote-copy" data-quote-copy="1">질문 3줄 복사</button></div>';
    h += '</div>';
    return h;
  }

  function readTarget(el) {
    try { return JSON.parse(el.getAttribute('data-target') || '{}'); } catch (e) { return {}; }
  }

  function renderResult(el, rawAmount, rawMinutes, rawTimes) {
    var t = readTarget(el);
    var res = el.querySelector('[data-quote-result]');
    if (!res) return;
    var amount = num(rawAmount);
    var minutes = num(rawMinutes);
    var times = num(rawTimes);
    if (amount == null) {
      res.innerHTML = '<div class="quote-error" role="alert"><p><b>월 금액을 숫자로 입력해 주세요.</b> 예: 450000</p><p class="caption">전화·전단지에서 들은 월 금액(원)을 숫자만 넣으면 됩니다.</p></div>';
      var inp = el.querySelector('[data-quote-amount]');
      if (inp) { try { inp.focus(); } catch (e) {} }
      return;
    }
    var v = evaluate(t, amount, minutes, times);
    res.innerHTML = resultHtml(t, v, amount, minutes, times);
  }

  function copyQuestions(el, btn) {
    var items = el.querySelectorAll('.quote-questions li');
    if (!items.length) return;
    var t = readTarget(el);
    var text = '상담 확인 질문 — 「학원비 먼저」' + (t.name ? ' · ' + t.name : '') + '\n' +
      Array.prototype.map.call(items, function (li, i) { return (i + 1) + '. ' + li.textContent; }).join('\n') + '\n\n' +
      '공시 ' + (t.authority || '') + ' ' + (t.asOf || '') + ' 기준 · 출처: GenRank.com ' + (t.week || '') + ' 주';
    var done = function () {
      var orig = btn.getAttribute('data-orig') || btn.textContent;
      btn.setAttribute('data-orig', orig);
      btn.textContent = '질문 3줄 복사됨';
      setTimeout(function () { btn.textContent = orig; }, 1800);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(function () { fallbackCopy(text, done); });
    } else {
      fallbackCopy(text, done);
    }
  }

  function fallbackCopy(text, done) {
    var ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.position = 'fixed';
    ta.style.left = '-9999px';
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand('copy'); done(); } catch (e) {}
    ta.remove();
  }

  function bind(el) {
    if (el.getAttribute('data-quote-bound') === '1') return;
    el.setAttribute('data-quote-bound', '1');
    var form = el.querySelector('[data-quote-form]');
    if (form) {
      form.addEventListener('submit', function (ev) {
        ev.preventDefault();
        renderResult(el,
          (el.querySelector('[data-quote-amount]') || {}).value,
          (el.querySelector('[data-quote-minutes]') || {}).value,
          (el.querySelector('[data-quote-times]') || {}).value);
      });
    }
    el.addEventListener('click', function (ev) {
      var btn = ev.target.closest ? ev.target.closest('[data-quote-copy]') : null;
      if (btn) copyQuestions(el, btn);
    });
    el.addEventListener('input', function (ev) {
      if (ev.target && ev.target.getAttribute && ev.target.getAttribute('data-quote-amount') !== null) {
        var res = el.querySelector('[data-quote-result] .quote-error');
        if (res) el.querySelector('[data-quote-result]').innerHTML = hintHtml();
      }
    });
  }

  function enhance(root) {
    var nodes = (root || document).querySelectorAll('[data-quote-widget]');
    for (var i = 0; i < nodes.length; i++) bind(nodes[i]);
  }

  function setTarget(el, t) {
    if (!el) return;
    el.setAttribute('data-target', JSON.stringify(t));
    var line = el.querySelector('[data-quote-target-line]');
    if (line) line.innerHTML = targetLineHtml(t);
    var res = el.querySelector('[data-quote-result]');
    if (res) res.innerHTML = hintHtml();
  }

  window.HagwonQuote = { markup: markup, enhance: enhance, setTarget: setTarget, targetLineHtml: targetLineHtml };

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { enhance(document); });
  else enhance(document);
})();
