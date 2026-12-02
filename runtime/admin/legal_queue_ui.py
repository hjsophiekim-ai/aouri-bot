"""법무 승인 대기열 화면(2026-12-02) — /admin/legal-queue.

보류된 사업팀 전달본과 보류 사유(출력 품질 게이트·필수 검증)를 모아 보여 준다. 법무는 문장을 고치고 승인하거나 반려한다.
쟁점마다 맞음/틀림 피드백을 남긴다. 승인본만 사업팀 다운로드로 나간다.
"""

LEGAL_QUEUE_HTML = r"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>법무 승인 대기열</title>
<style>
  :root { --line:#d9dce1; --muted:#667085; --bg:#f7f8fa; --ok:#067647; --bad:#b42318; --accent:#1d4ed8; }
  * { box-sizing: border-box; }
  body { font-family: "Malgun Gothic", "Apple SD Gothic Neo", Arial, sans-serif; margin: 0; background: var(--bg); color: #101828; }
  header { padding: 14px 20px; background: #fff; border-bottom: 1px solid var(--line); display: flex; gap: 16px; align-items: center; flex-wrap: wrap; }
  header h1 { font-size: 18px; margin: 0; }
  header a { color: var(--muted); font-size: 13px; }
  main { display: grid; grid-template-columns: minmax(260px, 340px) 1fr; gap: 16px; padding: 16px 20px; }
  @media (max-width: 860px) { main { grid-template-columns: 1fr; } }
  .panel { background: #fff; border: 1px solid var(--line); border-radius: 8px; padding: 12px; min-width: 0; }
  .tabs button { border: 1px solid var(--line); background: #fff; padding: 6px 10px; border-radius: 6px; cursor: pointer; }
  .tabs button.on { background: var(--accent); color: #fff; border-color: var(--accent); }
  .item { padding: 10px; border-bottom: 1px solid var(--line); cursor: pointer; }
  .item:hover, .item.on { background: #eef2ff; }
  .item .t { font-weight: 600; font-size: 14px; word-break: break-all; }
  .item .s { color: var(--muted); font-size: 12px; margin-top: 4px; }
  .badge { display: inline-block; font-size: 12px; padding: 1px 6px; border-radius: 10px; background: #eaecf0; }
  .badge.pending { background: #fef0c7; } .badge.approved { background: #d1fadf; } .badge.rejected { background: #fee4e2; }
  .reasons li { margin: 4px 0; font-size: 13px; }
  .reasons li.gate { color: var(--bad); }
  h2 { font-size: 16px; margin: 4px 0 10px; } h3 { font-size: 14px; margin: 16px 0 6px; }
  .row { margin: 4px 0; display: flex; gap: 6px; align-items: flex-start; }
  .row textarea { flex: 1; font: inherit; font-size: 13px; padding: 6px; border: 1px solid var(--line); border-radius: 6px; min-height: 34px; resize: vertical; }
  .row.h textarea { font-weight: 700; } .row.k textarea { font-weight: 600; } .row.m textarea { color: var(--muted); }
  .style { font-size: 11px; color: var(--muted); width: 14px; padding-top: 8px; }
  .diff { flex: 1; font-size: 13px; padding: 6px; border: 1px dashed var(--line); border-radius: 6px; }
  .diff del { color: var(--bad); } .diff ins { color: var(--bad); text-decoration: underline; }
  .fb { display: flex; gap: 4px; }
  .fb button { font-size: 12px; padding: 4px 6px; border: 1px solid var(--line); background: #fff; border-radius: 6px; cursor: pointer; }
  .fb button.ok.on { background: var(--ok); color: #fff; } .fb button.no.on { background: var(--bad); color: #fff; }
  .actions { position: sticky; bottom: 0; background: #fff; border-top: 1px solid var(--line); padding: 10px 0 0; margin-top: 12px; display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
  .actions input { padding: 6px 8px; border: 1px solid var(--line); border-radius: 6px; }
  .actions button { padding: 8px 14px; border-radius: 6px; border: 0; cursor: pointer; font-weight: 600; }
  .approve { background: var(--ok); color: #fff; } .reject { background: var(--bad); color: #fff; }
  .muted { color: var(--muted); font-size: 13px; }
  #msg { font-size: 13px; }
</style>
</head>
<body>
<header>
  <h1>법무 승인 대기열</h1>
  <span class="muted">보류된 사업팀 전달본 — 고쳐서 승인하면 그 판이 사업팀에 나갑니다</span>
  <a href="/admin/approval">기존 승인 대기함</a> <a href="/demo">검토 화면</a>
</header>
<main>
  <section class="panel">
    <div class="tabs" id="tabs">
      <button data-s="pending" class="on">대기</button><button data-s="approved">승인</button><button data-s="rejected">반려</button><button data-s="">전체</button>
    </div>
    <div id="list" style="margin-top:8px"></div>
  </section>
  <section class="panel" id="detail"><p class="muted">왼쪽에서 전달본을 고르십시오.</p></section>
</main>
<script>
const $ = (s, el=document) => el.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const LABEL = {pending:"대기", approved:"승인", rejected:"반려"};
let status = "pending", cur = null;
function reviewer() { try { return localStorage.getItem("lq_reviewer") || ""; } catch(e) { return ""; } }
function saveReviewer(v) { try { localStorage.setItem("lq_reviewer", v); } catch(e) {} }

async function loadList() {
  const r = await fetch("/api/legal_queue" + (status ? "?status=" + status : ""));
  const d = await r.json();
  $("#list").innerHTML = (d.items || []).map(it => `
    <div class="item ${cur && cur.session_id===it.session_id ? "on":""}" data-id="${esc(it.session_id)}">
      <div class="t">${esc(it.filename || it.title || it.session_id)}</div>
      <div class="s"><span class="badge ${esc(it.status)}">${LABEL[it.status]||esc(it.status)}</span>
        ${esc(it.entity)} · 사유 ${(it.reasons||[]).length}건 · ${esc((it.updated_at||"").replace("T"," ").slice(0,16))}</div>
    </div>`).join("") || '<p class="muted">해당하는 전달본이 없습니다.</p>';
  document.querySelectorAll(".item").forEach(el => el.onclick = () => openItem(el.dataset.id));
}

function diffHtml(json) {
  try { return JSON.parse(json || "[]").map(([op,t]) => op==="="?esc(t):op==="-"?`<del>${esc(t)}</del>`:`<ins>${esc(t)}</ins>`).join(""); }
  catch(e) { return esc(json); }
}

function fbKey(text) { const m = /^(쟁점\s*\d+|□)/.exec(text); return m ? text.slice(0, 80) : null; }

async function openItem(id) {
  const r = await fetch("/api/legal_queue/" + encodeURIComponent(id));
  if (!r.ok) { $("#detail").innerHTML = '<p class="muted">찾을 수 없습니다.</p>'; return; }
  cur = await r.json();
  location.hash = id;
  const secs = cur.approved_sections || cur.sections || [];
  const fbBy = {}; (cur.feedback||[]).forEach(f => fbBy[f.item_no] = f.verdict);
  const gate = (cur.gate && cur.gate.violations) || [];
  let html = `<h2>${esc(cur.title || cur.filename)}</h2>
    <div class="muted"><span class="badge ${esc(cur.status)}">${LABEL[cur.status]||esc(cur.status)}</span>
      판단: ${esc(cur.verdict)} · 판 ${esc(cur.brief_fingerprint)}
      ${cur.reviewer ? " · " + esc(cur.reviewer) + " " + esc((cur.decided_at||"").slice(0,16)) : ""}</div>
    <h3>보류 사유</h3><ul class="reasons">${(cur.reasons||[]).map(x => `<li class="${x.startsWith("[출력 품질 게이트]")?"gate":""}">${esc(x)}</li>`).join("")}</ul>
    ${gate.length ? `<div class="muted">출력 품질 게이트: ${gate.map(v=>esc(v.category)).join(", ")}</div>` : ""}
    <h3>사업팀 전달본 ${cur.status==="approved" && cur.approved_sections ? "(승인본)" : "(수정 가능)"}</h3>
    <div id="secs">`;
  secs.forEach(([head, rows], si) => {
    html += `<h3>${esc(head)}</h3>`;
    rows.forEach(([st, text], ri) => {
      const key = st==="h" ? fbKey(text) : null;
      const fb = key ? `<div class="fb" data-key="${esc(key)}">
          <button class="ok ${fbBy[key]==="correct"?"on":""}" data-v="correct" title="이 쟁점 판단이 맞음">맞음</button>
          <button class="no ${fbBy[key]==="incorrect"?"on":""}" data-v="incorrect" title="이 쟁점 판단이 틀림">틀림</button></div>` : "";
      html += st==="d"
        ? `<div class="row d" data-s="${si}" data-r="${ri}" data-st="d"><span class="style">±</span><div class="diff">${diffHtml(text)}</div><textarea style="display:none">${esc(text)}</textarea></div>`
        : `<div class="row ${st}" data-s="${si}" data-r="${ri}" data-st="${st}"><span class="style">${st}</span><textarea rows="${Math.min(6, Math.ceil(text.length/70)||1)}">${esc(text)}</textarea>${fb}</div>`;
    });
  });
  html += `</div>
    <div class="actions">
      <input id="rv" placeholder="법무 담당자" value="${esc(reviewer())}" />
      <input id="note" placeholder="메모(선택)" style="flex:1;min-width:160px" value="${esc(cur.note||"")}" />
      <button class="approve" id="bApprove">고친 내용으로 승인</button>
      <button class="reject" id="bReject">반려</button>
      <span id="msg"></span>
    </div>`;
  $("#detail").innerHTML = html;
  document.querySelectorAll(".fb button").forEach(b => b.onclick = () => sendFeedback(b));
  $("#bApprove").onclick = () => decide("approved");
  $("#bReject").onclick = () => decide("rejected");
  loadList();
}

function collect() {
  const secs = JSON.parse(JSON.stringify(cur.approved_sections || cur.sections || []));
  document.querySelectorAll("#secs .row").forEach(el => {
    secs[+el.dataset.s][1][+el.dataset.r] = [el.dataset.st, $("textarea", el).value];
  });
  return secs;
}

async function sendFeedback(btn) {
  const box = btn.parentElement, rv = $("#rv").value.trim();
  let comment = "";
  if (btn.dataset.v === "incorrect") comment = prompt("무엇이 틀렸는지 한 줄로 적어 주십시오(선택)") || "";
  const r = await fetch("/api/feedback", {method:"POST", headers:{"Content-Type":"application/json"}, body: JSON.stringify({
    session_id: cur.session_id, item_no: box.dataset.key, item_title: box.dataset.key, verdict: btn.dataset.v,
    comment, reviewer: rv, brief_fingerprint: cur.brief_fingerprint })});
  if (r.ok) { box.querySelectorAll("button").forEach(b => b.classList.toggle("on", b === btn)); }
  else { $("#msg").textContent = "피드백 저장 실패: " + ((await r.json()).error || r.status); }
}

async function decide(st) {
  const rv = $("#rv").value.trim();
  if (!rv) { $("#msg").textContent = "법무 담당자 이름을 적어 주십시오."; return; }
  saveReviewer(rv);
  if (st === "rejected" && !confirm("반려하면 사업팀은 이 전달본을 받을 수 없습니다. 반려할까요?")) return;
  const body = {status: st, reviewer: rv, note: $("#note").value, brief_fingerprint: cur.brief_fingerprint};
  if (st === "approved") body.sections = collect();
  const r = await fetch("/api/legal_queue/" + encodeURIComponent(cur.session_id) + "/decision",
    {method:"POST", headers:{"Content-Type":"application/json"}, body: JSON.stringify(body)});
  const d = await r.json();
  $("#msg").textContent = r.ok ? (st === "approved" ? "승인했습니다 — 사업팀이 이 판을 내려받습니다." : "반려했습니다.") : ("실패: " + (d.error || r.status));
  if (r.ok) openItem(cur.session_id);
}

document.querySelectorAll("#tabs button").forEach(b => b.onclick = () => {
  document.querySelectorAll("#tabs button").forEach(x => x.classList.toggle("on", x === b));
  status = b.dataset.s; loadList();
});
loadList().then(() => { if (location.hash.length > 1) openItem(decodeURIComponent(location.hash.slice(1))); });
</script>
</body>
</html>
"""
