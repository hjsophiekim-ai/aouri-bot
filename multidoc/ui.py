"""여러 문서 첨부 데모 화면 — 기본 데모 화면(INTERNAL_DEMO_CHAT_HTML)을 고치지 않고, 사본에 다중 첨부·문서별 결과를 덧붙인다."""
from __future__ import annotations

from runtime.admin.internal_demo_chat_ui import INTERNAL_DEMO_CHAT_HTML

_REPLACE: list[tuple[str, str]] = [
    ("<title>아우리봇 데모 | 계약 검토</title>", "<title>아우리봇 데모 | 여러 문서 계약 검토</title>"),
    ('<div class="label">계약서 첨부</div>',
     '<div class="label">계약서 첨부 <span style="font-weight:400;color:#64748b;">(여러 개 가능 — 기본 계약서와 과업내역서·특약·부속합의서 등을 함께 고르세요)</span></div>'),
    ('<input id="file" type="file" accept=".txt,.docx,.xlsx,.pdf,.hwp" onchange="onFileSelected()" />',
     '<input id="file" type="file" multiple accept=".txt,.docx,.xlsx,.pdf,.hwp" onchange="onFileSelected(); mdShowSelected()" />'
     '<div id="mdSelected" style="margin-top:6px;font-size:13px;"></div>'),
    ("fd.append('file', file, file.name);",
     "for (const f of Array.from(document.getElementById('file').files || [])) fd.append('files', f, f.name);"),
    ("res = await fetch('/api/upload', { method: 'POST', body: fd });",
     "res = await fetch('/multi/api/upload', { method: 'POST', body: fd });"),
    ("ctx.filename = data.filename || file.name;",
     "ctx.filename = data.filename || file.name; ctx.documents = data.documents || []; mdAfterUpload(data);"),
]

_SCRIPT = r"""
<script>
  // ── 여러 문서 계약(추가 기능) ─────────────────────────────────────────────
  function _mdRole(name, i) {
    const n = String(name || '');
    const rules = [['과업내역서', /과업\s*(내역|지시|명세|범위)|업무\s*(내역|범위|명세)|용역\s*(내역|범위|명세|과업)|SOW|scope\s*of\s*work/i],
                   ['특수조건', /특수\s*조건|특약/i], ['부속합의서', /부속\s*(합의|약정)|추가\s*(합의|약정)|변경\s*(합의|계약)/i],
                   ['견적서', /견적|산출\s*내역|단가\s*표/i], ['별첨', /별첨|별지|부속\s*서류|appendix|annex|exhibit/i]];
    for (const [r, rx] of rules) if (rx.test(n)) return r;
    return i === 0 ? '기본 계약서' : '별첨(역할은 내용으로 다시 판단)';
  }
  function mdShowSelected() {
    const el = document.getElementById('mdSelected');
    const fs = Array.from(document.getElementById('file').files || []);
    if (!fs.length) { el.innerHTML = ''; return; }
    el.innerHTML = '<div style="color:#334155;margin-bottom:2px;">첨부한 문서 ' + fs.length + '개 — 첫 파일을 기본 계약서로 봅니다(파일 이름에 과업내역서 등이 있으면 그 역할).</div>'
      + fs.map((f, i) => `<div>· 문서 ${i + 1}: <b>${escapeHtml(_mdRole(f.name, i))}</b> — ${escapeHtml(f.name)}</div>`).join('');
  }
  function mdAfterUpload(data) {
    const docs = (data && data.documents) || [];
    const failed = (data && data.failed) || [];
    if (docs.length > 1) {
      setTimeout(() => addMsg('bot', '문서 ' + docs.length + '개를 함께 검토합니다: ' + docs.map(d => d.label + '(' + d.filename + ')').join(', ')
        + '. 문서마다 검토하고, 문서 사이에 범위·금액·일정·검수 기준이 맞는지도 함께 봅니다.'), 50);
    }
    if (failed.length) {
      setTimeout(() => addMsg('bot', '읽지 못한 문서가 있어 빼고 검토합니다: ' + failed.map(f => f.filename + ' (' + f.error + ')').join(', ')), 80);
    }
  }
  async function _mdSave(res, fallback) {
    const blob = await res.blob();
    let name = fallback;
    const cd = res.headers.get('Content-Disposition') || '';
    const m = cd.match(/filename\*=UTF-8''([^;]+)/i) || cd.match(/filename="?([^";]+)"?/i);
    if (m) { try { name = decodeURIComponent(m[1]); } catch (_) { name = m[1]; } }
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a'); a.href = url; a.download = name; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
    return name;
  }
  async function mdDownload(kind, index) {
    const note = document.getElementById('confirmNote');
    const label = {redline: '변경추적본', clean: '클린본', pdf: '변경추적본(PDF)'}[kind] || kind;
    if (!ctx.session_id) { note.innerText = '세션이 없어 파일을 만들 수 없습니다.'; return; }
    note.innerText = label + (index ? '' : ' 묶음') + '을 만드는 중입니다...';
    try {
      const res = await fetch('/multi/api/download', { method: 'POST', headers: {'Content-Type': 'application/json; charset=utf-8'},
        body: JSON.stringify({ session_id: ctx.session_id, kind, index: index || null }) });
      if (!res.ok) {
        let msg = label + ' 생성 실패 (status ' + res.status + ')';
        try { const ej = await res.json(); if (ej && ej.error) msg += ': ' + ej.error; } catch (_) {}
        note.innerText = msg; return;
      }
      const name = await _mdSave(res, 'aouribot_' + kind + (index ? '.docx' : '.zip'));
      note.innerText = name + ' 다운로드를 시작했어요.';
    } catch (e) { note.innerText = label + ' 생성 실패'; }
  }
  // 기본 화면의 변경추적본·클린본·PDF 버튼 — 여러 문서면 문서별 파일을 묶은 zip 으로 받는다
  const _mdBaseDownload = downloadTracked;
  downloadTracked = function (kind) {
    if ((ctx.documents || []).length > 1) return mdDownload(kind === 'clean' ? 'clean' : (kind === 'pdf' ? 'pdf' : 'redline'), null);
    return _mdBaseDownload(kind);
  };
  async function mdRenderDocs() {
    const old = document.getElementById('mdDocBox'); if (old) old.remove();
    if (!ctx.session_id) return;
    let docs = ctx.documents || [];
    try {
      const r = await fetch('/multi/api/documents?session_id=' + encodeURIComponent(ctx.session_id), { cache: 'no-store' });
      if (r.ok) { const j = await r.json(); if (j.documents && j.documents.length) { docs = j.documents; ctx.documents = docs; } }
    } catch (_) {}
    if (docs.length < 2) return;
    // 기본 화면의 "DOCX 변환본" 안내는 묶음 텍스트 기준이다 — 문서별 파일은 각 원본 위에 만들므로 감춘다
    for (const el of document.querySelectorAll('#stageResult div, #stageResult span')) {
      if (el.children.length === 0 && /^이 문서는 원본/.test(el.innerText || '') && /변환본/.test(el.innerText || '')) el.style.display = 'none';
    }
    const items = (revisionResult && revisionResult.clause_results) || [];
    const cnt = {};
    for (const x of items) {
      if (!x || x.dedup_suppressed || x.keep_as_is) continue;
      const k = x.multidoc_index || 1, t = String(x.risk_tier || 'LOW').toUpperCase();
      cnt[k] = cnt[k] || {HIGH: 0, MEDIUM: 0, LOW: 0}; if (t in cnt[k]) cnt[k][t]++;
    }
    const ready = !!analyzeState.deepDone;
    const box = document.createElement('div');
    box.id = 'mdDocBox';
    box.className = 'card';
    box.style.cssText = 'margin:10px 0;padding:12px;border:1px solid #e2e8f0;border-radius:10px;';
    box.innerHTML = '<div style="font-weight:700;margin-bottom:6px;">검토한 문서 ' + docs.length + '개 — 문서별 결과</div>'
      + docs.map(d => {
          const c = cnt[d.index] || d.counts || {HIGH: 0, MEDIUM: 0, LOW: 0};
          const dis = ready ? '' : ' disabled';
          return `<div style="display:flex;flex-wrap:wrap;align-items:center;gap:6px;padding:6px 0;border-top:1px solid #f1f5f9;">
            <span class="badge">문서 ${d.index}</span><b>${escapeHtml(d.label)}</b>
            <span style="color:#64748b;font-size:12px;">${escapeHtml(d.filename)}</span>
            <span class="badge">HIGH ${c.HIGH}</span><span class="badge">MEDIUM ${c.MEDIUM}</span><span class="badge">LOW ${c.LOW}</span>
            <span style="flex:1"></span>
            <button class="btn btnPrimary"${dis} onclick="mdDownload('redline', ${d.index})">변경추적본</button>
            <button class="btn btnSecondary"${dis} onclick="mdDownload('clean', ${d.index})">클린본</button>
            <button class="btn btnSecondary"${dis} onclick="mdDownload('pdf', ${d.index})">PDF</button></div>`;
        }).join('')
      + `<div style="margin-top:8px;display:flex;gap:6px;flex-wrap:wrap;">
           <button class="btn btnPrimary"${ready ? '' : ' disabled'} onclick="mdDownload('redline', null)">전체 변경추적본(zip)</button>
           <button class="btn btnSecondary"${ready ? '' : ' disabled'} onclick="mdDownload('clean', null)">전체 클린본(zip)</button>
           <button class="btn btnSecondary"${ready ? '' : ' disabled'} onclick="mdDownload('pdf', null)">전체 PDF(zip)</button></div>
         <div class="meta" style="margin-top:6px;">사업팀 전달본·법무 검토서는 문서 전체를 하나로 정리하고, 쟁점마다 [문서 이름]을 붙입니다.</div>`;
    const anchor = document.getElementById('resultMeta');
    const host = anchor ? anchor.closest('.progress') : null;
    if (host && host.parentNode) host.parentNode.insertBefore(box, host.nextSibling);
    else document.getElementById('stageResult').prepend(box);
  }
  const _mdBaseBuild = buildResult;
  buildResult = function () { const r = _mdBaseBuild.apply(this, arguments); mdRenderDocs(); return r; };
</script>
"""


def _build() -> str:
    html = INTERNAL_DEMO_CHAT_HTML
    for a, b in _REPLACE:
        if a not in html:
            raise RuntimeError(f"기본 데모 화면에서 바꿀 자리를 찾지 못함: {a[:40]}")
        html = html.replace(a, b, 1)
    i = html.rfind("</body>")
    return html[:i] + _SCRIPT + html[i:]


MULTI_DEMO_HTML = _build()

__all__ = ["MULTI_DEMO_HTML"]
