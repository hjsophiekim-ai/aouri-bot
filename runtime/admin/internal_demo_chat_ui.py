from __future__ import annotations


INTERNAL_DEMO_CHAT_HTML = """<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>아우리봇 데모 | 계약 검토</title>
  <link rel="icon" href="/static/aouribot.png" />
  <link rel="apple-touch-icon" href="/static/aouribot.png" />
  <style>
    :root{
      --bg: #f6fbff;
      --card: #ffffff;
      --line: #d8ecff;
      --shadow: 0 10px 30px rgba(0, 87, 170, 0.08);
      --text: #102a43;
      --muted: #5b7086;
      --primary: #1f7ae0;
      --primary2: #2aa8ff;
      --primarySoft: #e7f4ff;
      --danger: #d64545;
      --dangerSoft: #ffe8e8;
      --warn: #b45309;
      --warnSoft: #fff2db;
      --ok: #0f766e;
      --okSoft: #e7fbf8;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif;
      color: var(--text);
      background: radial-gradient(1200px 600px at 15% 0%, #e8f5ff, var(--bg));
    }
    a { color: var(--primary); text-decoration: none; }
    a:hover { text-decoration: underline; }
    .page { max-width: 980px; margin: 0 auto; padding: 18px; }
    .header {
      display:flex; align-items:center; justify-content:space-between;
      padding: 12px 14px;
      border: 1px solid var(--line);
      border-radius: 16px;
      background: linear-gradient(90deg, rgba(31,122,224,0.08), rgba(42,168,255,0.04));
      box-shadow: var(--shadow);
    }
    .brand { display:flex; align-items:center; gap: 10px; }
    .brand img { width: 34px; height: 34px; border-radius: 12px; border: 1px solid var(--line); background: #fff; }
    .brand .title { font-weight: 900; letter-spacing: -0.2px; }
    .brand .sub { color: var(--muted); font-size: 12px; margin-top: 2px; }
    .nav { display:none; }

    .wrap { margin-top: 14px; }
    .card {
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 18px;
      box-shadow: var(--shadow);
    }
    .center {
      min-height: calc(100vh - 120px);
      display:flex;
      align-items:center;
      justify-content:center;
      padding: 10px;
    }
    .start {
      width: 100%;
      max-width: 780px;
      padding: 18px;
      background: linear-gradient(135deg, rgba(31,122,224,0.10), rgba(42,168,255,0.06));
    }
    .hero {
      display:flex;
      align-items:center;
      justify-content:center;
      flex-direction:column;
      text-align:center;
      padding: 12px 10px;
    }
    .hero img {
      width: 130px;
      height: 130px;
      object-fit: contain;
      filter: drop-shadow(0 12px 22px rgba(31,122,224,0.18));
    }
    .h1 { font-size: 28px; margin: 12px 0 0 0; letter-spacing: -0.6px; }
    .sub { margin-top: 8px; color: var(--muted); }

    .form { margin-top: 14px; padding: 14px; background: rgba(255,255,255,0.92); border: 1px solid var(--line); border-radius: 16px; }
    .grid { display:grid; grid-template-columns: 1fr 1fr; gap: 10px; }
    .label { font-size: 12px; color: var(--muted); margin-bottom: 6px; }
    input, textarea {
      width: 100%;
      padding: 10px 10px;
      border-radius: 12px;
      border: 1px solid var(--line);
      background: #fff;
      font-size: 14px;
      outline: none;
    }
    textarea { min-height: 200px; resize: vertical; }
    input:focus, textarea:focus {
      border-color: rgba(31,122,224,0.55);
      box-shadow: 0 0 0 4px rgba(31,122,224,0.12);
    }
    .row { display:flex; gap: 10px; align-items:center; flex-wrap: wrap; }
    .btn {
      padding: 10px 12px;
      border-radius: 12px;
      border: 1px solid var(--line);
      background: #fff;
      cursor:pointer;
      font-weight: 900;
    }
    .btnPrimary { background: linear-gradient(90deg, var(--primary), var(--primary2)); border: 0; color: #fff; }
    .btnSoft { background: var(--primarySoft); border: 1px solid var(--line); color: #0c4a6e; }
    .btnGhost { background: transparent; }
    .btn:disabled { opacity: .55; cursor: not-allowed; }
    .btnSecondary { background: #fff; border: 1px solid rgba(31,122,224,0.25); color: #0c4a6e; }

    .stage { display:none; }
    .stage.active { display:block; }

    .chatShell { padding: 14px; }
    .progress { display:flex; align-items:center; justify-content:space-between; gap: 10px; padding: 12px 14px; border-bottom: 1px solid var(--line); }
    .progress .left { display:flex; align-items:center; gap: 8px; }
    .badge { display:inline-flex; align-items:center; gap: 6px; padding: 6px 10px; border-radius: 999px; border: 1px solid var(--line); background: #fff; font-weight: 900; font-size: 12px; }
    .badgeOk { background: var(--okSoft); color: var(--ok); border-color: rgba(15,118,110,0.25); }
    .badgeWarn { background: var(--warnSoft); color: var(--warn); border-color: rgba(180,83,9,0.25); }
    .badgeDanger { background: var(--dangerSoft); color: var(--danger); border-color: rgba(214,69,69,0.25); }
    .avatar { width: 26px; height: 26px; border-radius: 10px; border: 1px solid var(--line); background: #fff; }
    .analyzePanel { display:none; padding: 12px 14px; border-bottom: 1px solid var(--line); background: rgba(255,255,255,0.92); }
    .stepList { margin-top: 10px; display:flex; flex-direction:column; gap: 6px; }
    .stepItem { display:flex; align-items:center; justify-content:space-between; gap: 10px; padding: 9px 10px; border: 1px solid var(--line); border-radius: 12px; background: #fff; }
    .stepName { font-weight: 900; }
    .stepState { font-size: 12px; color: var(--muted); }
    .stepItem.active { border-color: rgba(31,122,224,0.55); background: rgba(31,122,224,0.05); }
    .stepItem.done { border-color: rgba(15,118,110,0.25); background: var(--okSoft); }
    .stepItem.delayed { border-color: rgba(180,83,9,0.25); background: var(--warnSoft); }
    .dots { display:inline-flex; gap: 2px; align-items:center; }
    .dots span { display:inline-block; width: 6px; text-align:center; animation: blink 1.1s infinite; }
    .dots span:nth-child(2) { animation-delay: .15s; }
    .dots span:nth-child(3) { animation-delay: .30s; }
    @keyframes blink { 0% { opacity: .2; } 35% { opacity: 1; } 100% { opacity: .2; } }

    .chat { padding: 14px; display:flex; flex-direction:column; gap: 10px; min-height: 420px; }
    .msgRow { display:flex; gap: 10px; align-items:flex-start; }
    .msgRow.me { flex-direction: row-reverse; }
    .bubble {
      max-width: 78%;
      padding: 10px 12px;
      border-radius: 16px;
      border: 1px solid var(--line);
      background: #fff;
      box-shadow: 0 6px 18px rgba(16,42,67,0.06);
      white-space: pre-wrap;
      word-break: break-word;
      line-height: 1.45;
      font-size: 14px;
    }
    .bubble.bot { background: rgba(255,255,255,0.9); }
    .bubble.me { background: var(--primarySoft); border-color: rgba(31,122,224,0.25); }
    .meta { color: var(--muted); font-size: 12px; margin-top: 6px; }
    .clauseCard { border: 1px solid var(--line); border-radius: 14px; padding: 12px; background: rgba(255,255,255,0.9); margin-bottom: 10px; }
    .clauseHead { display:flex; align-items:center; justify-content:space-between; gap: 10px; }
    .clauseTitle { font-weight: 900; }
    .clauseTag { font-size: 12px; padding: 4px 8px; border-radius: 999px; border: 1px solid var(--line); background: #fff; color: var(--muted); }
    .clauseBody { margin-top: 8px; display:grid; grid-template-columns: 1fr 1fr; gap: 10px; }
    .clauseBox { border: 1px solid rgba(216,236,255,0.6); border-radius: 12px; padding: 10px; background: #fff; }
    .clauseBox .label { margin: 0 0 6px 0; }
    .context { color: var(--muted); font-size: 12px; margin: 0 0 6px 0; white-space: pre-wrap; }
    .redline { white-space: pre-wrap; word-break: break-word; line-height: 1.55; }
    .redline .ins { color: var(--danger); font-weight: 900; }
    .redline .del { color: var(--danger); text-decoration: line-through; font-weight: 900; }
    .guidance { border: 1px solid rgba(31,122,224,0.25); background: rgba(31,122,224,0.07); border-radius: 12px; padding: 10px; color: #0c4a6e; white-space: pre-wrap; }
    .guidance .hintTitle { font-weight: 900; margin: 0 0 6px 0; }
    /* 위험도 배지(2026-09-03 지시) — HIGH/필수수정=빨강, MEDIUM/권장수정=주황,
       LOW/참고=파랑. 단순 글자색이 아니라 배경/테두리/굵기까지 준 pill로 눈에
       띄게 하고, 승인 필요는 별도의 독립된 배지로 나란히 붙인다. */
    .clauseTag { font-weight: 800; }
    .tagHigh { background: var(--dangerSoft); color: var(--danger); border-color: rgba(214,69,69,0.35); border-width: 1.5px; }
    .tagMedium { background: var(--warnSoft); color: var(--warn); border-color: rgba(180,83,9,0.35); border-width: 1.5px; }
    .tagLow { background: var(--primarySoft); color: var(--primary); border-color: rgba(31,122,224,0.3); }
    .tagGuide { background: rgba(31,122,224,0.10); color: #0c4a6e; border-color: rgba(31,122,224,0.25); }
    .approvalBadge {
      font-size: 12px; font-weight: 900; padding: 4px 9px; border-radius: 999px;
      background: var(--danger); color: #fff; border: 1.5px solid rgba(214,69,69,0.5);
      display: inline-flex; align-items: center; gap: 4px;
    }
    .approvalBadge::before { content: "⚠"; }
    .clauseTagRow { display:flex; align-items:center; gap: 6px; flex-wrap: wrap; }
    .lawList { margin-top: 8px; color: var(--muted); font-size: 12px; }

    /* [계약 조항 좌우 비교, 2026-11-02] meta.change_set(변경추적본에서 읽은 같은 데이터)을 그린다. */
    .csTop { border: 1px solid var(--line); border-radius: 14px; padding: 12px; background: #fff; }
    .csVerdict { font-weight: 900; font-size: 15px; }
    .csCounts { display:flex; gap:6px; flex-wrap:wrap; margin: 8px 0; }
    .csCnt { font-size: 12px; font-weight: 800; padding: 4px 10px; border-radius: 999px; border: 1.5px solid var(--line); }
    .csWarn { margin-top: 8px; padding: 8px 10px; border-radius: 10px; background: #fff7ed; border: 1px solid #fdba74; color: #9a3412; font-size: 12px; white-space: pre-wrap; }
    .csWarn.draft { background: #fef2f2; border-color: #fca5a5; color: #991b1b; font-weight: 800; }
    .csSecTitle { font-weight: 900; margin: 16px 0 6px 0; font-size: 14px; }
    .csCard { border: 1px solid var(--line); border-radius: 14px; padding: 12px; background: #fff; margin-bottom: 12px; }
    .csCard.high { border-left: 5px solid #c00000; }
    .csHead { display:flex; gap:6px; align-items:center; flex-wrap: wrap; }
    .csHead .csClause { font-weight: 900; }
    .csIssue { color: #374151; font-size: 13px; margin-top: 4px; }
    .csGrid { display:grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 10px; }
    .csCol { border: 1px solid #e5e7eb; border-radius: 10px; padding: 10px; background: #fafafa; min-width: 0; }
    .csLbl { font-size: 12px; font-weight: 800; color: #374151; margin-bottom: 6px; display:flex; justify-content: space-between; align-items:center; gap: 6px; flex-wrap: wrap; }
    .csText { white-space: pre-wrap; word-break: break-word; line-height: 1.6; font-size: 13px; color: #111827; }
    .csText del { color: #c00000; text-decoration: line-through; text-decoration-thickness: 2px; }
    .csText ins { color: #c00000; text-decoration: underline; text-decoration-thickness: 2px; }
    .csText .chg { background: #fef9c3; }
    .csMk { font-size: 10px; font-weight: 900; border-radius: 4px; padding: 0 3px; margin: 0 2px; vertical-align: 1px; text-decoration: none; display: inline-block; }
    .csMk.d { background: #fee2e2; color: #991b1b; }
    .csMk.a { background: #c00000; color: #fff; }
    .csCtxBtn { border: 1px dashed #9ca3af; background: #fff; color: #4b5563; border-radius: 6px; font-size: 11px; padding: 0 6px; cursor: pointer; margin: 0 2px; }
    .csSeg { display:inline-flex; border: 1px solid var(--line); border-radius: 8px; overflow: hidden; }
    .csSeg button { border: 0; background: #fff; font-size: 11px; padding: 3px 8px; cursor: pointer; }
    .csSeg button.on { background: #111827; color: #fff; }
    .csWhy { margin-top: 10px; display:grid; grid-template-columns: 1fr 1fr; gap: 10px; font-size: 13px; }
    .csWhy > div { background: #f8fafc; border-radius: 10px; padding: 8px 10px; }
    .csWhy b { display:block; font-size: 12px; margin-bottom: 4px; }
    .csWhy ul { margin: 0; padding-left: 18px; }
    .csUnd { margin-top: 8px; font-size: 12px; color: #991b1b; font-weight: 700; }
    .csReq { font-size: 13px; border-collapse: collapse; width: 100%; }
    .csReq td { border-top: 1px solid #e5e7eb; padding: 6px 4px; vertical-align: top; }
    .csSt { font-size: 11px; font-weight: 900; padding: 2px 8px; border-radius: 999px; white-space: nowrap; display:inline-block; }
    .csSt.s0 { background:#dcfce7; color:#166534; } .csSt.s1 { background:#fef9c3; color:#854d0e; }
    .csSt.s2 { background:#fee2e2; color:#991b1b; } .csSt.s3 { background:#e0e7ff; color:#3730a3; }
    .csConf li { margin-bottom: 6px; font-size: 13px; }
    @media (max-width: 760px) {
      .csGrid, .csWhy { grid-template-columns: 1fr; }
    }

    .composer {
      padding: 12px 14px;
      border-top: 1px solid var(--line);
      display:flex;
      gap: 10px;
      align-items:flex-end;
      background: rgba(255,255,255,0.9);
      border-radius: 0 0 18px 18px;
    }
    .composer textarea { min-height: 44px; max-height: 140px; }

    details { margin-top: 10px; }
    summary { color: var(--muted); cursor: pointer; font-weight: 900; }
    pre { white-space: pre-wrap; word-break: break-word; background: #0b1a2a; color: #e8f5ff; padding: 12px; border-radius: 12px; border: 1px solid rgba(216,236,255,0.25); }

    @media (max-width: 820px) {
      .grid { grid-template-columns: 1fr; }
      .bubble { max-width: 100%; }
      .clauseBody { grid-template-columns: 1fr; }
      .clauseHead { flex-direction: column; align-items: flex-start; }
      .clauseTagRow { width: 100%; }
      .clauseTag, .approvalBadge { font-size: 13px; padding: 5px 10px; }
    }
  </style>
</head>
<body>
  <div class="page">
    <div class="header">
      <div class="brand">
        <img src="/static/aouribot.png" alt="아우리봇" />
        <div>
          <div class="title">아우리봇</div>
          <div class="sub">EP 탑재 전 시연용 · 대화형 계약 검토 (MVP)</div>
        </div>
      </div>
    </div>

    <div class="wrap">
      <div class="stage active" id="stageStart">
        <div class="center">
          <div class="card start">
            <div class="hero">
              <img src="/static/aouribot.png" alt="아우리봇" />
              <div class="h1">무슨 계약을 검토하고 싶으세요?</div>
              <div class="sub">계약서를 첨부하거나 내용을 입력하면 아우리봇이 먼저 검토 방향을 잡아드릴게요.</div>
              <div id="restoreBox" style="display:none; margin-top:12px;">
                <span class="meta" id="restoreText"></span>
                <button class="btn btnSecondary" id="btnRestoreLast" onclick="restoreLastReview()">이전 검토 결과 다시 열기</button>
              </div>
            </div>

            <div class="form">
              <div class="grid">
                <div>
                  <div class="label">법인</div>
                  <input id="entity" placeholder="예: 퍼시스 / 시디즈 / 일룸 / 바로스" />
                </div>
                <div>
                  <div class="label">계약유형</div>
                  <input id="contractType" placeholder="예: 물품공급/구매/매매, NDA/비밀유지" />
                </div>
              </div>

              <div style="margin-top:10px;">
                <div class="label">중점 검토 내용</div>
                <textarea id="reviewFocus" placeholder="예: 대리점법상 불이익 제공, 경영간섭, 비용전가, 계약해지 남용 등 (자유입력)"></textarea>
              </div>

              <div style="margin-top:10px;">
                <div class="label">계약서 첨부</div>
                <input id="file" type="file" accept=".txt,.docx,.xlsx,.pdf,.hwp" onchange="onFileSelected()" />
                <div style="font-size:12px;color:#888;margin-top:4px;">지원: .txt, .docx, .xlsx, .pdf, .hwp (이미지 PDF는 OCR 자동 처리)</div>
              </div>

              <div style="margin-top:10px;">
                <div class="label">계약 내용 입력</div>
                <textarea id="text" placeholder="계약서 내용을 여기에 붙여넣어 주세요." onchange="onTextReplaced()"></textarea>
              </div>

              <div class="row" style="margin-top:12px; justify-content:flex-end;">
                <button class="btn btnPrimary" id="btnStart" onclick="startReview()">검토 시작</button>
              </div>
              <div class="meta" id="startError"></div>
            </div>
          </div>
        </div>
      </div>

      <div class="stage" id="stageChat">
        <div class="card">
          <div class="progress">
            <div class="left">
              <img class="avatar" src="/static/aouribot.png" alt="aouribot" />
              <span class="badge" id="progressBadge">질문 0/0</span>
              <span class="badge" id="contextBadge">-</span>
            </div>
            <div class="row">
              <button class="btn btnGhost" onclick="goStart()">처음으로</button>
            </div>
          </div>

          <div class="analyzePanel" id="analyzePanel">
            <div class="row" style="justify-content:space-between; align-items:center;">
              <div class="row" style="gap:8px;">
                <span class="badge" id="analyzeStepBadge">진행 0/5</span>
                <span class="badge" id="analyzeStageBadge">대기</span>
                <span class="badge" id="analyzeEtaBadge">남은 시간: -</span>
                <span class="badge" id="analyzeElapsedBadge">경과: 0s</span>
              </div>
              <div class="row">
                <button class="btn btnGhost" id="btnCancelAnalyze" onclick="cancelAnalyze()" style="display:none;">취소</button>
                <button class="btn btnSecondary" id="btnRetryAnalyze" onclick="retryAnalyze()" style="display:none;">재시도</button>
              </div>
            </div>
            <div class="stepList" id="analyzeSteps"></div>
            <div class="meta" id="analyzeHint"></div>
          </div>

          <div class="chat" id="chat"></div>

          <div class="composer">
            <textarea id="answerInput" placeholder="답변을 입력해 주세요"></textarea>
            <button class="btn btnPrimary" id="btnNext" onclick="submitAnswer()">다음</button>
          </div>
        </div>
      </div>

      <div class="stage" id="stageResult">
        <div class="card chatShell">
          <div class="progress" style="border-bottom:0;">
            <div class="left">
              <img class="avatar" src="/static/aouribot.png" alt="aouribot" />
              <span class="badge badgeOk" id="resultTitle">검토가 완료되었어요</span>
              <span class="badge" id="resultMeta">-</span>
            </div>
            <div class="row">
              <button class="btn btnGhost" onclick="goChat()">다시 질문 보기</button>
              <button class="btn btnGhost" onclick="goStart()">처음으로 돌아가기</button>
            </div>
          </div>

          <div style="padding: 0 14px 14px 14px;">
            <div class="meta" id="analyzeErrorNote" hidden></div>
            <div class="meta" id="docxStatus">수정본: 미생성</div>
            <div class="analyzePanel" id="resultAnalyzePanel" style="margin-top:10px;">
              <div class="row" style="justify-content:space-between; align-items:center;">
                <div class="row" style="gap:8px;">
                  <span class="badge" id="resultAnalyzeStepBadge">진행 0/5</span>
                  <span class="badge" id="resultAnalyzeStageBadge">대기</span>
                  <span class="badge" id="resultAnalyzeEtaBadge">남은 시간: -</span>
                  <span class="badge" id="resultAnalyzeElapsedBadge">경과: 0s</span>
                </div>
                <div class="row">
                  <button class="btn btnGhost" id="btnCancelAnalyze2" onclick="cancelAnalyze()" style="display:none;">취소</button>
                  <button class="btn btnSecondary" id="btnRetryAnalyze2" onclick="retryAnalyze()" style="display:none;">재시도</button>
                </div>
              </div>
              <div class="stepList" id="resultAnalyzeSteps"></div>
              <div class="meta" id="resultAnalyzeHint"></div>
            </div>

            <div style="margin-top:12px;" id="csPanel" hidden>
              <div class="csTop">
                <div class="csVerdict" id="csVerdict">-</div>
                <div class="csCounts" id="csCounts"></div>
                <div class="row" style="gap:8px;">
                  <button class="btn btnPrimary" id="btnCsRedline" onclick="downloadTracked('redline')">변경추적본 다운로드</button>
                  <button class="btn btnPrimary" id="btnCsClean" onclick="downloadTracked('clean')">클린본 다운로드</button>
                  <button class="btn btnPrimary" id="btnCsPdf" onclick="downloadTracked('pdf')">변경추적본(.pdf)</button>
                </div>
                <div id="csWarns"></div>
              </div>
              <div id="csRequests"></div>
              <div class="csSecTitle" id="csHighTitle">HIGH · 필수 수정</div>
              <div id="csHigh"></div>
              <details id="csOtherWrap" style="margin-top:8px;">
                <summary class="csSecTitle" style="cursor:pointer;" id="csOtherTitle">MEDIUM · LOW 수정 제안</summary>
                <div id="csOther" style="margin-top:8px;"></div>
              </details>
              <details id="csHeldWrap" style="margin-top:8px;" hidden>
                <summary class="csSecTitle" style="cursor:pointer;color:#9a3412;" id="csHeldTitle">자동 적용 보류(원문 위치 미확정)</summary>
                <div id="csHeld" style="margin-top:8px;"></div>
              </details>
              <div class="csSecTitle">수정하지 않는 확인사항</div>
              <ul class="csConf" id="csConfirm"></ul>
            </div>

            <details style="margin-top:12px;" id="briefPanelWrap" hidden>
              <summary style="cursor:pointer;user-select:none;font-weight:600;">상세 검토의견서 (사업팀 전달본 — 요청 답변·쟁점·확인사항 전체)</summary>
              <div id="briefPanel" style="font-size:13px;line-height:1.6;margin-top:8px;"></div>
            </details>

            <details id="internalDetail" style="margin-top:12px;">
              <summary style="cursor:pointer;user-select:none;font-weight:600;">법무 상세 분석 (내부용 — 근거·법률 검토·자동 검증 기록)</summary>
            <div style="margin-top:12px;">
              <div class="badge" style="margin-bottom:8px;">사용자 요청 핵심 이슈 반영 결과</div>
              <div class="meta" id="focusSummary">-</div>
            </div>

            <div style="margin-top:12px;">
              <div class="badge" style="margin-bottom:8px;">질문 답변 반영 요약</div>
              <div class="meta" id="answerSummary">-</div>
            </div>

            <div style="margin-top:12px;" id="dealPanelWrap" hidden>
              <div class="badge" style="margin-bottom:8px;">거래 전체 판단 · 요청 답변</div>
              <div class="meta" id="dealPanel" style="white-space:pre-wrap;"></div>
            </div>

            <div id="debugPanelWrap" style="margin-top:10px;display:none;">
              <details>
                <summary style="font-size:11px;color:#5b7086;cursor:pointer;user-select:none;">▶ 디버그 패널 (render gate 검증)</summary>
                <pre id="debugPanelContent" style="font-size:10px;line-height:1.6;background:#f8fafc;border:1px solid #dde;padding:8px 10px;border-radius:4px;white-space:pre-wrap;word-break:break-all;max-height:180px;overflow-y:auto;margin-top:4px;"></pre>
              </details>
            </div>

            <div style="margin-top:12px;">
              <div class="badge" style="margin-bottom:8px;">조항별 수정 제안</div>
              <div id="clauseList"></div>
            </div>
            <div class="row" style="margin-top:8px; justify-content:flex-end;">
              <button class="btn btnSecondary" id="btnInternalDocx" onclick="confirmRevision('docx', 'internal')">내부 상세 분석본(.docx)</button>
              <button class="btn btnSecondary" id="btnInternalPdf" onclick="confirmRevision('pdf', 'internal')">내부 상세 분석본(.pdf)</button>
            </div>
            </details>

            <div class="row" style="margin-top:12px; justify-content:flex-end;">
              <button class="btn btnPrimary" id="btnConfirmRevision" onclick="confirmRevision('docx', 'brief')">검토의견서(.docx)</button>
              <button class="btn btnPrimary" id="btnConfirmRevisionPdf" onclick="confirmRevision('pdf', 'brief')">검토의견서(.pdf)</button>
              <button class="btn btnPrimary" id="btnTrackedDocx" onclick="downloadTracked('redline')">계약서 변경추적본(.docx)</button>
              <button class="btn btnPrimary" id="btnTrackedPdf" onclick="downloadTracked('pdf')" title="삭제는 빨간 취소선, 추가는 빨간 밑줄, 메모는 노란 상자로 표시한 PDF(PDF 로 받은 계약서는 원본 양식 위에 표시)">계약서 변경추적본(.pdf)</button>
              <button class="btn btnSecondary" id="btnCleanDocx" onclick="downloadTracked('clean')">계약서 클린본(.docx)</button>
              <button class="btn btnSecondary" id="btnConfirmDraft" onclick="confirmDraft()">초안 작성 확정</button>
            </div>
            <div class="meta" id="confirmNote"></div>

            <details>
              <summary>상세 보기</summary>
              <div style="margin-top:10px;">
                <div class="badge" style="margin-bottom:8px;">검출 issue</div>
                <pre id="detailIssues"></pre>
                <div class="badge" style="margin:12px 0 8px 0;">적용 rule</div>
                <pre id="detailRules"></pre>
                <div class="badge" style="margin:12px 0 8px 0;">관련 법령/판례/해석례</div>
                <pre id="detailLaw"></pre>
                <div class="badge" style="margin:12px 0 8px 0;">수정 제안 조항</div>
                <pre id="detailRevision"></pre>
                <div class="badge" style="margin:12px 0 8px 0;">추천 초안 템플릿</div>
                <pre id="detailDraft"></pre>
              </div>
            </details>
          </div>
        </div>
      </div>
    </div>
  </div>

  <script>
    function escapeHtml(s) {
      return (s || '').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('\"','&quot;');
    }
    function showStage(name) {
      for (const id of ['stageStart','stageChat','stageResult']) {
        const el = document.getElementById(id);
        el.className = 'stage' + (id === name ? ' active' : '');
      }
    }
    function addMsg(role, text) {
      const chat = document.getElementById('chat');
      const row = document.createElement('div');
      row.className = 'msgRow' + (role === 'me' ? ' me' : '');
      const avatar = document.createElement('img');
      avatar.className = 'avatar';
      avatar.src = '/static/aouribot.png';
      avatar.alt = 'aouribot';
      const bubble = document.createElement('div');
      bubble.className = 'bubble ' + (role === 'me' ? 'me' : 'bot');
      bubble.innerText = text;
      if (role === 'me') {
        row.appendChild(bubble);
        row.appendChild(document.createElement('div'));
      } else {
        row.appendChild(avatar);
        row.appendChild(bubble);
      }
      chat.appendChild(row);
      chat.scrollTop = chat.scrollHeight;
    }

    let ctx = { entity:'', contract_type:'', text:'', filename:null, session_id:null, extraction_preview:null };
    let questions = [];
    let qIndex = 0;
    let answers = {};
    let reviewResult = null;
    let revisionResult = null;
    let draftSuggest = null;
    let _filteredClauseResults = [];
    let _hiddenFindingIds = [];
    let analyzeState = {
      active: false,
      startedAt: 0,
      expectedTotalSec: 40,
      stageIndex: 0,
      fastDone: false,
      deepDone: false,
      timer: null,
      t15: null,
      t30: null,
      t90: null,
      deepAbort: null,
      lastError: null,
      retryFn: null
    };

    const ANALYZE_STAGES = [
      { key: 'prepare', name: '업로드/텍스트 정리' },
      { key: 'rules', name: '규칙 분석' },
      { key: 'law', name: '법령/판례 확인' },
      { key: 'ai', name: 'AI 정밀 검토' },
      { key: 'summarize', name: '수정 제안 정리' },
    ];

    function showAnalyzePanel(show) {
      for (const id of ['analyzePanel', 'resultAnalyzePanel']) {
        const el = document.getElementById(id);
        if (el) el.style.display = show ? 'block' : 'none';
      }
    }

    function renderAnalyzeSteps() {
      function build(rootId, stepPrefix, statePrefix) {
        const root = document.getElementById(rootId);
        if (!root) return;
        root.innerHTML = '';
        for (let i = 0; i < ANALYZE_STAGES.length; i++) {
          const st = ANALYZE_STAGES[i];
          const row = document.createElement('div');
          row.className = 'stepItem';
          row.id = `${stepPrefix}_${i}`;
          const left = document.createElement('div');
          left.className = 'stepName';
          left.innerText = st.name;
          const right = document.createElement('div');
          right.className = 'stepState';
          right.id = `${statePrefix}_${i}`;
          right.innerText = '대기';
          row.appendChild(left);
          row.appendChild(right);
          root.appendChild(row);
        }
      }
      build('analyzeSteps', 'anStep', 'anState');
      build('resultAnalyzeSteps', 'rAnStep', 'rAnState');
    }

    function _sec(n) {
      const x = Math.max(0, Math.round(Number(n || 0)));
      return `${x}s`;
    }

    function _computeEtaSec() {
      const elapsed = (Date.now() - analyzeState.startedAt) / 1000.0;
      // expectedTotalSec이 실제 경과보다 작아지면 동적으로 연장
      if (elapsed > analyzeState.expectedTotalSec * 0.9 && !analyzeState.deepDone) {
        analyzeState.expectedTotalSec = Math.ceil(elapsed * 1.3 + 10);
      }
      const remain = Math.max(0, analyzeState.expectedTotalSec - elapsed);
      return Math.round(remain);
    }

    function updateAnalyzeHeader() {
      const elapsed = (Date.now() - analyzeState.startedAt) / 1000.0;
      const stepText = `진행 ${Math.min(analyzeState.stageIndex + 1, 5)}/5`;
      const etaSec = _computeEtaSec();
      // 남은 시간이 0이 되어도 완료 전이면 "처리 중..." 표시
      const etaText = (!analyzeState.deepDone && etaSec <= 0)
        ? '남은 시간: 처리 중...'
        : `남은 시간: 약 ${_sec(etaSec)}`;
      const elapsedText = `경과: ${_sec(elapsed)}`;
      for (const id of ['analyzeElapsedBadge', 'resultAnalyzeElapsedBadge']) {
        const el = document.getElementById(id);
        if (el) el.innerText = elapsedText;
      }
      for (const id of ['analyzeEtaBadge', 'resultAnalyzeEtaBadge']) {
        const el = document.getElementById(id);
        if (el) el.innerText = etaText;
      }
      for (const id of ['analyzeStepBadge', 'resultAnalyzeStepBadge']) {
        const el = document.getElementById(id);
        if (el) el.innerText = stepText;
      }
    }

    function setAnalyzeStage(index, state, label) {
      analyzeState.stageIndex = Math.max(0, Math.min(index, ANALYZE_STAGES.length - 1));
      for (let i = 0; i < ANALYZE_STAGES.length; i++) {
        for (const [stepPrefix, statePrefix] of [['anStep', 'anState'], ['rAnStep', 'rAnState']]) {
          const row = document.getElementById(`${stepPrefix}_${i}`);
          const st = document.getElementById(`${statePrefix}_${i}`);
          if (!row || !st) continue;
          row.className = 'stepItem';
          st.innerText = '대기';
          if (i < analyzeState.stageIndex) {
            row.className = 'stepItem done';
            st.innerText = '완료';
          } else if (i === analyzeState.stageIndex) {
            row.className = 'stepItem active';
            st.innerText = label || '진행 중';
          }
        }
      }
      const stageHtml = (state || '진행 중') + ' <span class="dots"><span>•</span><span>•</span><span>•</span></span>';
      for (const id of ['analyzeStageBadge', 'resultAnalyzeStageBadge']) {
        const el = document.getElementById(id);
        if (el) el.innerHTML = stageHtml;
      }
      updateAnalyzeHeader();
    }

    function startAnalyzeProgress(expectedTotalSec) {
      analyzeState.active = true;
      analyzeState.fastDone = false;
      analyzeState.deepDone = false;
      analyzeState.previewReady = false;
      analyzeState.lastError = null;
      analyzeState.retryFn = null;
      clearAnalyzeError();
      analyzeState.startedAt = Date.now();
      analyzeState.expectedTotalSec = Math.max(20, Math.min(180, Number(expectedTotalSec || 60)));
      renderAnalyzeSteps();
      showAnalyzePanel(true);
      for (const id of ['btnCancelAnalyze', 'btnCancelAnalyze2']) {
        const el = document.getElementById(id);
        if (el) el.style.display = 'inline-block';
      }
      for (const id of ['btnRetryAnalyze', 'btnRetryAnalyze2']) {
        const el = document.getElementById(id);
        if (el) el.style.display = 'none';
      }
      for (const id of ['analyzeHint', 'resultAnalyzeHint']) {
        const el = document.getElementById(id);
        if (el) el.innerText = '먼저 핵심 결과를 보여드리고, 조항별 수정안은 이어서 정리할게요.';
      }
      setAnalyzeStage(0, '계약서 읽는 중', '진행 중');

      if (analyzeState.timer) clearInterval(analyzeState.timer);
      analyzeState.timer = setInterval(() => {
        if (!analyzeState.active) return;
        updateAnalyzeHeader();
        const elapsed = (Date.now() - analyzeState.startedAt) / 1000.0;
        if (!analyzeState.deepDone && elapsed >= (analyzeState.counselEngine ? 1200 : 90)) {
          for (const prefix of ['anStep', 'rAnStep']) {
            const row = document.getElementById(`${prefix}_${analyzeState.stageIndex}`);
            if (row) row.className = 'stepItem delayed';
          }
        }
      }, 250);

      if (analyzeState.t15) clearTimeout(analyzeState.t15);
      if (analyzeState.t30) clearTimeout(analyzeState.t30);
      if (analyzeState.t90) clearTimeout(analyzeState.t90);
      analyzeState.t15 = setTimeout(() => {
        if (analyzeState.active && !analyzeState.deepDone) {
          addMsg('bot', '법령/판례와 AI 검토를 함께 진행 중이라 조금 더 걸리고 있어요.');
        }
      }, 15000);
      analyzeState.t30 = setTimeout(() => {
        if (analyzeState.active && !analyzeState.deepDone) {
          addMsg('bot', '조항별 검토를 계속 진행 중이에요. 창을 닫지 말고 조금만 기다려 주세요.');
        }
      }, 30000);
      analyzeState.t90 = setTimeout(() => {
        if (analyzeState.active && !analyzeState.deepDone) {
          addMsg('bot', '예상보다 지연되고 있어요. 네트워크 상태를 확인한 뒤, 필요하면 재시도해 주세요.');
          for (const prefix of ['anStep', 'rAnStep']) {
            const row = document.getElementById(`${prefix}_${analyzeState.stageIndex}`);
            if (row) row.className = 'stepItem delayed';
          }
        }
      }, 90000);
    }

    function finishAnalyzeProgress(ok) {
      analyzeState.active = false;
      if (analyzeState.timer) clearInterval(analyzeState.timer);
      analyzeState.timer = null;
      for (const id of ['btnCancelAnalyze', 'btnCancelAnalyze2']) {
        const el = document.getElementById(id);
        if (el) el.style.display = 'none';
      }
      for (const id of ['analyzeStageBadge', 'resultAnalyzeStageBadge']) {
        const el = document.getElementById(id);
        if (el) el.innerText = ok ? '완료' : '오류';
      }
      updateAnalyzeHeader();
    }

    function cancelAnalyze() {
      try {
        if (analyzeState.deepAbort) analyzeState.deepAbort.abort();
      } catch (_) {}
      analyzeState.active = false;
      finishAnalyzeProgress(false);
      addMsg('bot', '검토를 중단했어요. 필요하면 다시 시도해 주세요.');
      for (const id of ['btnRetryAnalyze', 'btnRetryAnalyze2']) {
        const el = document.getElementById(id);
        if (el) el.style.display = 'inline-block';
      }
    }

    function retryAnalyze() {
      if (typeof analyzeState.retryFn === 'function') {
        analyzeState.retryFn();
        return;
      }
      addMsg('bot', '재시도를 위해 “처음으로”에서 다시 검토를 시작해 주세요.');
    }

    // 수정본을 만들 수 없는 이유. 서버(clause_level)의 docx_allowed 판정 근거를
    // 사람이 읽을 수 있게 옮긴다 — 수정본은 계약서 **원문 조항**을 고치는
    // 문서라, 원문이 없으면 만들 수 없다.
    function _docxBlockedReason(meta) {
      const len = Number((meta && meta.text_length) || 0);
      const cnt = Number((meta && meta.clause_count) || 0);
      const w = (meta && Array.isArray(meta.warnings)) ? meta.warnings : [];
      if (w.indexOf('word_xml_markers_detected_block') >= 0) {
        return '수정본: 생성 불가 — 추출된 본문에 워드 내부 코드가 섞여 있습니다. 파일을 다시 저장해 첨부해 주세요.';
      }
      return '수정본: 생성 불가 — 계약서 원문이 없습니다 (본문 ' + len + '자, 조항 ' + cnt + '개 인식). '
        + '최종 수정본은 계약서 원문 조항을 고친 문서라, 계약서 파일을 첨부하거나 계약서 전문을 붙여넣어 다시 검토해 주세요. '
        + '요약·설명만 입력한 경우 검토 의견은 볼 수 있지만 수정본은 만들 수 없습니다.';
    }

    // 계약서 전문이 아니라 요약·설명으로 보이는가. 서버의 docx_allowed
    // 기준(120자 미만, 또는 조문 제목 없이 600자 미만)과 같은 선을 쓴다.
    function _looksLikeSummaryNotContract(text) {
      const t = String(text || '');
      if (t.length < 120) return true;
      const hasHeading = /제\\s*[0-9]+\\s*조|Article\\s*[0-9]+|^\\s*[0-9]+\\s*[.)]/m.test(t);
      return !hasHeading && t.length < 600;
    }
    let _summaryWarnedText = null;

    function _setStartMsg(msg, isError) {
      const el = document.getElementById('startError');
      el.style.color = isError ? 'var(--danger)' : 'var(--primary)';
      // 안내 메시지가 여러 줄일 수 있다(서버 미기동 안내 등). innerText 는
      // 줄바꿈을 보존하지만 CSS 가 접어버리므로 여기서 함께 풀어준다.
      el.style.whiteSpace = 'pre-wrap';
      el.innerText = msg;
      el.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }

    // fetch 가 던지는 'Failed to fetch' 는 브라우저가 아는 전부다 — 서버가 꺼졌는지,
    // 네트워크가 끊겼는지, 요청이 중단됐는지를 구분해주지 않는다. 실제로 이 메시지가
    // 떴던 경우는 거의 전부 **서버 프로세스가 떠 있지 않은** 상황이었다(2026-09-14).
    // 그래서 여기서 /health 를 한 번 더 찔러보고, 그것도 안 되면 무엇을 해야 하는지
    // 그대로 적어준다. 원문 오류 메시지는 뒤에 붙여 진단 정보를 잃지 않는다.
    async function _connectionErrorMessage(label, err) {
      const raw = (err && err.message) ? err.message : String(err);
      let alive = false;
      try {
        const ping = await fetch('/health', { method: 'GET', cache: 'no-store' });
        alive = ping.ok;
      } catch (e) {
        alive = false;
      }
      // 여러 줄 메시지는 백틱 템플릿 리터럴로 쓴다. 작은따옴표 문자열에
      // 줄바꿈을 넣으면, 이 HTML 을 담은 Python 삼중따옴표 문자열이 그것을 진짜
      // 내보내고, 그 순간 스크립트 전체가 SyntaxError 로 죽는다(실측 2026-09-14).
      if (!alive) {
        return [
          '아우리봇 서버에 연결할 수 없습니다 — 서버가 실행 중이 아닙니다.',
          '서버를 켠 뒤 다시 시도하세요:  aouri-bot 폴더에서  python scripts/serve.py --install-task',
          '(원인: ' + label + ' / ' + raw + ')'
        ].join(String.fromCharCode(10));
      }
      return [
        '서버는 응답하지만 이 요청이 중단되었습니다 (' + label + '): ' + raw,
        '문서가 크면 시간이 오래 걸릴 수 있습니다. 잠시 후 다시 시도하세요.'
      ].join(String.fromCharCode(10));
    }

    function onFileSelected() {
      // 새 파일을 고르면 이전 문서에서 입력했던 계약유형/중점검토 힌트를
      // 지운다 — 그대로 두면 이전 문서용으로 타이핑한 값(예: "NDA/비밀유지")
      // 이 새 문서에 그대로 제출되어 canonical classifier조차 이 값을
      // title 신호로 신뢰해 오분류로 이어질 수 있다(2026-09-02 실사례:
      // 전략적 파트너십 계약이 이전 NDA 리뷰의 "NDA 비밀유지계약서" 값을
      // 그대로 물려받아 0건으로 종료됨). entity(법인)는 같은 세션에서
      // 여러 계약을 검토할 때 보통 그대로 유지되는 값이라 지우지 않는다.
      // 단, 직전 검토에 제출한 값이 그대로 남아 있을 때만 지운다. 새 계약서를 위해 방금 입력한 값은 지우지 않는다
      // (2026-12-17: 법인·계약유형·중점 검토를 먼저 쓰고 파일을 첨부하면 입력이 모두 사라져 사용자가 헷갈렸다).
      if (_clearLeftoverHints()) {
        _setStartMsg('이전 검토에 쓴 계약유형/중점검토 입력값을 지웠습니다. 이 문서에 맞게 다시 입력해 주세요.', false);
      }
    }

    // 직전 검토에 제출한 계약유형/중점검토 값 — 이 값이 그대로 남아 있으면 이전 문서용 입력이다
    let _lastSubmittedHints = null;
    function _clearLeftoverHints() {
      if (!_lastSubmittedHints) return false;
      const ctEl = document.getElementById('contractType');
      const rfEl = document.getElementById('reviewFocus');
      let cleared = false;
      if (ctEl && ctEl.value && ctEl.value.trim() === _lastSubmittedHints.ct) { ctEl.value = ''; cleared = true; }
      if (rfEl && rfEl.value && rfEl.value.trim() === _lastSubmittedHints.rf) { rfEl.value = ''; cleared = true; }
      _lastSubmittedHints = null;
      return cleared;
    }

    // 직전 검토에 쓴 문서 머리 — 다른 계약서를 붙여넣으면 이전 계약유형/중점검토 입력을 지운다
    // (파일 선택과 같은 규칙. 2026-10-07: 이전 계약의 유형·쟁점이 다음 계약에 남지 않게).
    let _lastStartedHead = null;
    function onTextReplaced() {
      const head = ((document.getElementById('text').value || '').trim()).slice(0, 200);
      if (_lastStartedHead === null || !head || head === _lastStartedHead) return;
      _lastStartedHead = null;
      if (_clearLeftoverHints()) {
        _setStartMsg('새 계약서가 입력되어 이전 계약의 계약유형/중점검토 입력값을 지웠습니다. 필요하면 이 문서에 맞게 다시 입력해 주세요.', false);
      }
    }

    async function startReview() {
      _setStartMsg('', false);
      const btn = document.getElementById('btnStart');
      btn.disabled = true;
      btn.innerText = '분석 중...';

      try {
        // 1. 입력값 수집
        const entity = (document.getElementById('entity').value || '').trim();
        const contractType = (document.getElementById('contractType').value || '').trim();
        const text = (document.getElementById('text').value || '').trim();
        const reviewFocus = (document.getElementById('reviewFocus').value || '').trim();
        const file = document.getElementById('file') ? document.getElementById('file').files[0] : null;

        if (!file && text.length < 5) {
          _setStartMsg('계약서 파일을 첨부하거나, 계약 내용을 입력해 주세요. (최소 5자 이상)', true);
          return;
        }
        // 설명문만으로 1분 넘게 검토한 뒤에야 "수정본 불가"를 알리지 않는다.
        // 먼저 알리고, 그래도 진행하려면 한 번 더 누르게 한다.
        if (!file && _looksLikeSummaryNotContract(text) && _summaryWarnedText !== text) {
          _summaryWarnedText = text;
          _setStartMsg(
            '입력한 내용이 계약서 전문이 아니라 요약·설명으로 보입니다 (' + text.length + '자, 조항 번호 없음). '
            + '이대로 검토하면 검토 의견만 나오고 최종 수정본(.docx/.pdf)은 만들 수 없습니다. '
            + '계약서 파일을 첨부하거나 계약서 전문을 붙여넣어 주세요. '
            + '설명만으로 검토하려면 [검토 시작]을 한 번 더 누르세요.', true);
          return;
        }

        // 2. 상태 초기화 — 이전 계약의 상태는 하나도 넘기지 않는다(RESET_PREVIOUS_CONTRACT_STATE).
        _lastStartedHead = file ? null : text.slice(0, 200);
        _lastSubmittedHints = {ct: contractType, rf: reviewFocus};
        ctx = { entity, contract_type: contractType, text, filename: null, session_id: null, review_focus: reviewFocus || null };
        questions = [];
        qIndex = 0;
        answers = {};
        reviewResult = null;
        revisionResult = null;
        draftSuggest = null;

        // 3. 서버 요청
        if (file) {
          _setStartMsg('파일 업로드 중...', false);
          const fd = new FormData();
          fd.append('file', file, file.name);
          if (entity) fd.append('entity', entity);
          if (contractType) fd.append('contract_type', contractType);
          if (reviewFocus) fd.append('review_focus', reviewFocus);
          let res, data;
          try {
            res = await fetch('/api/upload', { method: 'POST', body: fd });
            data = await res.json();
          } catch (fetchErr) {
            _setStartMsg(await _connectionErrorMessage('업로드', fetchErr), true);
            return;
          }
          if (!res.ok) {
            _setStartMsg('업로드 오류 ' + res.status + ': ' + (data && data.error ? data.error : '알 수 없는 오류'), true);
            return;
          }
          if (data && data.extraction && data.extraction.success === false) {
            _setStartMsg('텍스트 추출 실패: ' + (data.extraction.error || '알 수 없는 오류'), true);
            return;
          }
          ctx.entity = (data.classification && data.classification.entity) ? data.classification.entity : (entity || 'all');
          ctx.contract_type = (data.classification && data.classification.contract_type) ? data.classification.contract_type : (contractType || 'all');
          ctx.session_id = data.question_session_id || null;
          ctx.filename = data.filename || file.name;
          questions = data.questions || [];
          ctx.extraction_preview = (data.extraction && data.extraction.preview) ? data.extraction.preview : null;
          if (!text) ctx.text = '(업로드 기반)';
        } else {
          _setStartMsg('계약서 분석 중... (10~30초 소요)', false);
          const payload = {
            entity: entity || 'all',
            contract_type: contractType || 'all',
            filename: 'demo.txt',
            text: text,
            review_focus: reviewFocus || null
          };
          let res, data;
          try {
            res = await fetch('/api/questions/generate', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json; charset=utf-8' },
              body: JSON.stringify(payload)
            });
            data = await res.json();
          } catch (fetchErr) {
            _setStartMsg(await _connectionErrorMessage('질문 생성', fetchErr), true);
            return;
          }
          if (!res.ok) {
            _setStartMsg('서버 오류 ' + res.status + ': ' + (data && data.error ? data.error : '알 수 없는 오류'), true);
            return;
          }
          if (data && data.error) {
            _setStartMsg('오류: ' + data.error, true);
            return;
          }
          questions = (data && data.questions) || [];
          ctx.session_id = (data && data.question_session_id) || null;
          ctx.entity = entity || 'all';
          ctx.contract_type = contractType || 'all';
          ctx.filename = payload.filename;
          ctx.text = text;
        }

        // 4. 화면 전환
        _setStartMsg('', false);
        document.getElementById('contextBadge').innerText = (ctx.entity || '-') + ' / ' + (ctx.contract_type || '-');
        showStage('stageChat');
        document.getElementById('chat').innerHTML = '';
        addMsg('bot', '좋아요. 먼저 몇 가지 확인 질문을 드릴게요.');
        if (!questions || questions.length === 0) {
          addMsg('bot', '추가 질문이 많지 않은 계약으로 보이네요. 바로 검토를 진행할게요.');
          await finishAndAnalyze();
          return;
        }
        askCurrentQuestion();

      } catch (err) {
        _setStartMsg('예상치 못한 오류: ' + (err && err.message ? err.message : String(err)), true);
      } finally {
        btn.disabled = false;
        btn.innerText = '검토 시작';
      }
    }

    function askCurrentQuestion() {
      const q = questions[qIndex];
      const badge = document.getElementById('progressBadge');
      badge.innerText = `${Math.min(qIndex + 1, questions.length)}/${questions.length}`;
      if (!q) {
        finishAndAnalyze();
        return;
      }
      const title = q.title || q.question_id || '질문';
      const required = q.required ? ' (필수)' : '';
      const desc = q.description ? ('\\n' + q.description) : '';
      addMsg('bot', `${title}${required}${desc}`);
      document.getElementById('answerInput').value = '';
      document.getElementById('answerInput').focus();
    }

    async function submitAnswer() {
      const q = questions[qIndex];
      if (!q) {
        await finishAndAnalyze();
        return;
      }
      const raw = (document.getElementById('answerInput').value || '').trim();
      if (!raw) return;
      addMsg('me', raw);
      answers[q.question_id] = raw;
      qIndex += 1;
      if (qIndex >= questions.length) {
        await finishAndAnalyze();
        return;
      }
      askCurrentQuestion();
    }

    async function finishAndAnalyze() {
      document.getElementById('btnNext').disabled = true;
      try {
        if (analyzeState && analyzeState.active) return;
        analyzeState.active = true;
        addMsg('bot', '좋아요. 이제 검토 결과를 정리해볼게요.');
        addMsg('bot', '계약 길이와 조항 수에 따라 20~60초 정도 걸릴 수 있어요.');

        startAnalyzeProgress(40);
        setAnalyzeStage(0, '질문 답변 반영 중', '진행 중');

        const analyzePayload = {
          entity: ctx.entity || 'all',
          contract_type: ctx.contract_type || 'all',
          filename: ctx.filename || 'demo.txt',
          text: (ctx.text || ''),
          answers: answers,
          review_focus: (ctx.review_focus || null)
        };

        const draftPromise = fetch(`/api/draft/suggest?contract_type=${encodeURIComponent(ctx.contract_type || '')}`)
          .then(r => r.json())
          .then(d => {
            draftSuggest = d;
            buildResult();
            return d;
          })
          .catch(() => null);

        if (ctx.session_id) {
          await fetch(`/api/question_sessions/${encodeURIComponent(ctx.session_id)}/answers`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json; charset=utf-8' },
            body: JSON.stringify({ answers })
          });
        }

        setAnalyzeStage(1, '규칙 검토 중', '진행 중');

        let fastResult = null;
        try {
          if (ctx.session_id) {
            const res = await fetch(`/api/question_sessions/${encodeURIComponent(ctx.session_id)}/review_fast`, { method: 'POST' });
            const wrap = await res.json();
            fastResult = (wrap && wrap.review) ? wrap.review : wrap;
          } else {
            const res = await fetch('/api/review/analyze_fast', {
              method: 'POST',
              headers: {'Content-Type':'application/json; charset=utf-8'},
              body: JSON.stringify(analyzePayload)
            });
            fastResult = await res.json();
          }
        } catch (e) {
          fastResult = { error: String(e || 'fast review failed') };
        }

        if (fastResult && fastResult.error) {
          analyzeState.lastError = fastResult.error;
          finishAnalyzeProgress(false);
          showAnalyzeError('1차 결과 생성 중 오류가 발생했어요. 잠시 후 재시도해 주세요.');
          for (const id of ['btnRetryAnalyze','btnRetryAnalyze2']) {
            const el = document.getElementById(id);
            if (el) el.style.display = 'inline-block';
          }
          showStage('stageResult');
          buildResult();
          return;
        }

        reviewResult = fastResult;
        analyzeState.fastDone = true;

        const meta = (reviewResult && reviewResult.clause_meta) ? reviewResult.clause_meta : {};
        const clauseCount = Number(meta.clause_count || 0) || (Array.isArray(reviewResult && reviewResult.clause_results) ? reviewResult.clause_results.length : 0);
        const textLen = Number(meta.text_length || 0) || (String(analyzePayload.text || '').length);
        const expected = Math.max(20, Math.min(180, 18 + Math.round(clauseCount * 2.1) + (textLen > 9000 ? 15 : 0)));
        analyzeState.expectedTotalSec = expected;

        showStage('stageResult');
        document.getElementById('resultTitle').innerText = '핵심 결과(1차)';
        document.getElementById('docxStatus').innerText = '수정본: 정밀 검토 후 준비됩니다';
        document.getElementById('btnConfirmRevision').disabled = true;
        document.getElementById('btnConfirmRevisionPdf').disabled = true;

        buildResult();
        renderSkeletonClauseList();

        const deepRun = async () => {
          analyzeState.deepAbort = new AbortController();
          const signal = analyzeState.deepAbort.signal;
          analyzeState.retryFn = deepRun;
          analyzeState.lastError = null;
          analyzeState.active = true;
          clearAnalyzeError();

          setAnalyzeStage(2, '법령/판례 확인 중', '진행 중');
          // 사내변호사 엔진(전 조항 판정 + 시니어 재검토)은 계약 한 건에 5~15분 걸린다.
          // 기존 엔진 기준(최대 3분)으로 두면 90초 뒤 '지연·재시도' 안내가 떠서 멈춘 것처럼 보인다.
          try {
            const er = await fetch('/api/review/engine', { signal });
            const eng = await er.json();
            analyzeState.counselEngine = !!(eng && eng.engine === 'counsel');
          } catch (_) { analyzeState.counselEngine = false; }
          if (analyzeState.counselEngine) {
            const el0 = (Date.now() - analyzeState.startedAt) / 1000.0;
            analyzeState.expectedTotalSec = Math.max(analyzeState.expectedTotalSec, Math.ceil(el0 + 600));
            if (analyzeState.t15) clearTimeout(analyzeState.t15);
            if (analyzeState.t30) clearTimeout(analyzeState.t30);
            if (analyzeState.t90) clearTimeout(analyzeState.t90);
            addMsg('bot', 'AI 사내변호사 검토를 시작했어요. 전 조항을 판정하고 시니어 관점으로 한 번 더 보느라 보통 5~15분 걸립니다. 창을 닫지 말고 기다려 주세요 — 화면 위 경과 시간이 계속 올라가면 정상 진행 중입니다.');
            analyzeState.t90 = setTimeout(() => {
              if (analyzeState.active && !analyzeState.deepDone) {
                addMsg('bot', '아직 검토 중이에요. 긴 계약은 15분 넘게 걸리기도 합니다.');
              }
            }, 15 * 60 * 1000);
          }
          const tAi = setTimeout(() => {
            if (analyzeState.active && !analyzeState.deepDone) setAnalyzeStage(3, 'AI 정밀 검토 중', '진행 중');
          }, 7000);
          const tSum = setTimeout(() => {
            if (analyzeState.active && !analyzeState.deepDone && !analyzeState.counselEngine) setAnalyzeStage(4, '수정 제안 정리 중', '진행 중');
          }, 14000);

          try {
            let deepResult = null;
            if (ctx.session_id && analyzeState.counselEngine) {
              // 1차 검토 결과를 먼저 보여 준다(시니어 재검토는 이어서 돌고, 끝나면 결과를 바꿔 끼운다).
              // 정본(full) 호출의 1차 검토는 이 호출이 남긴 응답 저장본을 다시 쓰므로 비용이 두 번 들지 않는다.
              try {
                const r1 = await fetch(`/api/question_sessions/${encodeURIComponent(ctx.session_id)}/review?stage=first`, { method: 'POST', signal });
                const w1 = await r1.json();
                const first = (w1 && w1.review) ? w1.review : w1;
                if (first && !first.error && Array.isArray(first.clause_results)) {
                  reviewResult = first;
                  revisionResult = {
                    revision: { summary: { issue_clause_count: Number((first.clause_meta || {}).issue_clause_count || 0) } },
                    clause_results: first.clause_results,
                    meta: first.clause_meta || null
                  };
                  analyzeState.previewReady = true;
                  document.getElementById('resultTitle').innerText = '검토 결과(1차) — 시니어 재검토 중';
                  setAnalyzeStage(4, '시니어 재검토 중', '진행 중');
                  addMsg('bot', '1차 검토 결과를 먼저 보여드려요. 시니어 관점 재검토가 끝나면 놓친 쟁점을 더해 결과를 갱신하고, 그때 수정본 다운로드가 열립니다.');
                  buildResult();
                }
              } catch (e1) {
                if (e1 && e1.name === 'AbortError') throw e1;
              }
            }
            if (ctx.session_id) {
              const res = await fetch(`/api/question_sessions/${encodeURIComponent(ctx.session_id)}/review`, { method: 'POST', signal });
              const wrap = await res.json();
              deepResult = (wrap && wrap.review) ? wrap.review : wrap;
            } else {
              const res = await fetch('/api/review/analyze_deep', {
                method: 'POST',
                headers: {'Content-Type':'application/json; charset=utf-8'},
                body: JSON.stringify(analyzePayload),
                signal
              });
              deepResult = await res.json();
            }
            if (deepResult && deepResult.error) throw new Error(deepResult.error);

            reviewResult = deepResult;
            analyzeState.deepDone = true;
            if (analyzeState.previewReady) {
              document.getElementById('resultTitle').innerText = '검토 결과(시니어 재검토 반영)';
              addMsg('bot', '시니어 재검토까지 끝났어요. 결과를 갱신했고 수정본을 내려받을 수 있습니다.');
            }
            // 실제 서버 소요 시간으로 expectedTotalSec 보정 (타이머 정확도 향상)
            if (deepResult && typeof deepResult.review_elapsed_sec === 'number') {
              const actualSec = deepResult.review_elapsed_sec;
              const elapsed = (Date.now() - analyzeState.startedAt) / 1000.0;
              analyzeState.expectedTotalSec = Math.ceil(Math.max(elapsed, actualSec) + 1);
            }
            revisionResult = {
              revision: { summary: { issue_clause_count: Number((deepResult.clause_meta || {}).issue_clause_count || 0) } },
              clause_results: Array.isArray(deepResult.clause_results) ? deepResult.clause_results : [],
              meta: deepResult.clause_meta || null
            };
            setAnalyzeStage(4, '정리 완료', '완료');
            finishAnalyzeProgress(true);
            rememberLastReview();
            for (const id of ['btnRetryAnalyze','btnRetryAnalyze2']) {
              const el = document.getElementById(id);
              if (el) el.style.display = 'none';
            }
            buildResult();
          } catch (e) {
            analyzeState.lastError = String(e || 'deep review failed');
            finishAnalyzeProgress(false);
            showAnalyzeError('정밀 결과 로딩 중 오류가 발생했어요. 네트워크 확인 후 재시도해 주세요.');
            for (const id of ['btnRetryAnalyze','btnRetryAnalyze2']) {
              const el = document.getElementById(id);
              if (el) el.style.display = 'inline-block';
            }
          } finally {
            clearTimeout(tAi);
            clearTimeout(tSum);
          }
        };

        deepRun();
        await draftPromise;
      } finally {
        document.getElementById('btnNext').disabled = false;
      }
    }

    function renderSkeletonClauseList() {
      const root = document.getElementById('clauseList');
      if (!root) return;
      root.innerHTML = '';
      for (let i = 0; i < 4; i++) {
        const card = document.createElement('div');
        card.className = 'clauseCard';
        card.innerHTML = `<div class="meta">조항별 수정안을 정리 중입니다<span class="dots"><span>•</span><span>•</span><span>•</span></span></div>`;
        root.appendChild(card);
      }
    }

    function firstLines(arr, n) {
      const out = [];
      for (const x of (arr || []).slice(0, n)) out.push('- ' + x);
      return out.join('\\n');
    }

    function pickLawTitles(relatedLaws) {
      const out = [];
      const results = relatedLaws && relatedLaws.results ? relatedLaws.results : null;
      if (!results) return out;
      for (const k of ['laws','precedents','interpretations']) {
        const arr = results[k];
        if (!Array.isArray(arr)) continue;
        for (const it of arr.slice(0, 3)) {
          if (it && it.title) out.push(it.title);
        }
      }
      return out.slice(0, 6);
    }

    function tokenizeForDiff(s) {
      const text = (s || '');
      const re = /(\\s+|[0-9A-Za-z가-힣]+|[^0-9A-Za-z가-힣\\s])/g;
      const out = [];
      let m;
      while ((m = re.exec(text)) !== null) {
        out.push(m[0]);
        if (out.length > 900) break;
      }
      return out;
    }

    function diffOps(aTokens, bTokens) {
      const a = aTokens || [];
      const b = bTokens || [];
      const n = a.length;
      const m = b.length;
      const dp = Array.from({ length: n + 1 }, () => Array(m + 1).fill(0));
      for (let i = n - 1; i >= 0; i--) {
        for (let j = m - 1; j >= 0; j--) {
          dp[i][j] = (a[i] === b[j]) ? (dp[i + 1][j + 1] + 1) : Math.max(dp[i + 1][j], dp[i][j + 1]);
        }
      }
      const ops = [];
      let i = 0, j = 0;
      while (i < n && j < m) {
        if (a[i] === b[j]) { ops.push({ op: 'eq', t: a[i] }); i++; j++; continue; }
        if (dp[i + 1][j] >= dp[i][j + 1]) { ops.push({ op: 'del', t: a[i] }); i++; continue; }
        ops.push({ op: 'ins', t: b[j] }); j++;
      }
      while (i < n) { ops.push({ op: 'del', t: a[i++] }); }
      while (j < m) { ops.push({ op: 'ins', t: b[j++] }); }
      const merged = [];
      for (const x of ops) {
        const last = merged.length ? merged[merged.length - 1] : null;
        if (last && last.op === x.op) last.t += x.t;
        else merged.push({ op: x.op, t: x.t });
      }
      return merged;
    }

    function renderRedlineHtml(originalText, revisedText) {
      const a = tokenizeForDiff(originalText);
      const b = tokenizeForDiff(revisedText);
      const ops = diffOps(a, b);
      const parts = [];
      for (const x of ops) {
        if (!x.t) continue;
        if (x.op === 'eq') parts.push(escapeHtml(x.t));
        else if (x.op === 'ins') parts.push('<span class="ins">' + escapeHtml(x.t) + '</span>');
        else if (x.op === 'del') parts.push('<span class="del">' + escapeHtml(x.t) + '</span>');
      }
      return parts.join('');
    }

    function cleanClauseTitle(it) {
      const dp0 = String((it && (it.display_path || it.clause_id)) || '').trim();
      let t0 = String((it && it.clause_title) || '').trim();
      if (dp0 && t0 && t0.startsWith(dp0 + ' ')) t0 = t0.slice(dp0.length).trim();
      if (dp0 && t0 && t0.startsWith(dp0)) t0 = t0.slice(dp0.length).trim();
      if (dp0 && t0) {
        const first = t0.split(' ')[0] || '';
        const isKrTok = (/^제\\s*\\d{1,4}\\s*조$/.test(first) || /^제\\s*\\d{1,4}\\s*항$/.test(first) || /^\\d{1,4}\\s*호$/.test(first) || /^[가-하]\\s*목$/.test(first));
        if (isKrTok && dp0.includes(first)) t0 = t0.slice(first.length).trim();
      }
      if (t0.startsWith('[') && t0.endsWith(']')) t0 = t0.slice(1, -1).trim();
      return t0;
    }

    function clauseHierarchyLines(it) {
      const title = cleanClauseTitle(it);
      const a = String((it && it.article_number) || '').trim();
      const p = String((it && it.paragraph_number) || '').trim();
      const i = String((it && it.item_number) || '').trim();
      const s = String((it && it.subitem_number) || '').trim();
      const lines = [];
      if (a) lines.push(`제${a}조${title ? ` [${title}]` : ''}`);
      else {
        const dp0 = String((it && (it.display_path || it.clause_id)) || '').trim();
        lines.push((dp0 ? (dp0 + (title ? ` [${title}]` : '')) : (title || '조항')).trim());
      }
      if (p) lines.push(`제${p}항`);
      if (i) lines.push(`제${i}호`);
      if (s) lines.push(`${s}목`);
      return lines;
    }

    function _clauseDisplayScore(it) {
      if (!it) return 0;
      const tier = String(it.risk_tier || '').toUpperCase();
      const isRedline = !!it.has_rewrite_change && (tier === 'HIGH' || !!it.approval_required || !!it.high_risk);
      let s = 0;
      if (isRedline)                              s += 3000;
      else if (tier === 'HIGH')                   s += 2000;
      if (!!it.approval_required)                 s += 500;
      if (!!it.high_risk)                         s += 400;
      if (!!it.must_fix)                          s += 300;
      if (tier === 'MEDIUM')                      s += 200;
      if (!!it.user_focus_hit)                    s += 100;
      if (!!it.factual_hit)                       s += 50;
      return s;
    }

    function renderClauseList(items) {
      const root = document.getElementById('clauseList');
      root.innerHTML = '';
      if (!Array.isArray(items) || items.length === 0) {
        root.innerHTML = '<div class="meta">조항별 수정 제안이 없습니다.</div>';
        return;
      }
      const visible = items
        .filter(it => {
          if (!it) return false;
          if (it.dedup_suppressed || it.keep_as_is) return false;
          // 체크리스트(누락 구조 탐지) 항목도 서버가 이미 계산한 risk_tier를
          // 존중한다 — 서버(_apply_checklist_item_priority_demotion)가 관련
          // 없다고 판단해 LOW로 강등한 항목을 여기서 무조건 다시 노출하면
          // Word/DOCX(같은 risk_tier 기준으로 필터링)와 화면이 어긋난다.
          if (it.is_checklist_item) {
            const ctier = String(it.risk_tier || '').toUpperCase();
            return ctier === 'HIGH' || ctier === 'MEDIUM' || !!it.user_focus_hit || !!it.factual_hit;
          }
          const tier = String(it.risk_tier || '').toUpperCase();
          const isHighRisk = tier === 'HIGH' || !!it.approval_required || !!it.high_risk;
          const isMedium   = tier === 'MEDIUM';
          const hasSuggestedRewrite = !!(it.suggested_rewrite && String(it.suggested_rewrite).trim());
          if (!isHighRisk && !isMedium && !hasSuggestedRewrite) return false;
          return isHighRisk || isMedium || (!!it.user_focus_hit && hasSuggestedRewrite);
        })
        .sort((a, b) => _clauseDisplayScore(b) - _clauseDisplayScore(a));
      const list = (visible.length > 0 ? visible : items);
      for (const it of list.slice(0, 14)) {
        const card = document.createElement('div');
        card.className = 'clauseCard';
        const head = document.createElement('div');
        head.className = 'clauseHead';
        const title = document.createElement('div');
        title.className = 'clauseTitle';
        const lines = clauseHierarchyLines(it);
        title.innerHTML = lines.map((x, idx) => `<div style="margin-top:${idx===0?0:4}px; padding-left:${idx===0?0:12}px; color:${idx===0?'#102a43':'#5b7086'};">${escapeHtml(x)}</div>`).join('');
        const tagRow = document.createElement('div');
        tagRow.className = 'clauseTagRow';
        const appr = !!it.approval_required;
        const high = !!it.high_risk;
        const focus = !!it.user_focus_hit;
        const fact = !!it.factual_hit;
        const cr0 = (it && it.change_record) ? it.change_record : null;
        const ctype = cr0 && cr0.change_type ? String(cr0.change_type) : '';
        const changeBadge = (ctype === 'keep_as_is') ? '유지' : (it.has_rewrite_change ? '수정' : (ctype === 'suppressed' ? '중복생략' : '검토'));
        const priBadge = focus ? '중점' : (fact ? '답변' : '');
        // 위험도 배지(2026-09-03 지시) — HIGH/필수수정=빨강, MEDIUM/권장수정=주황,
        // LOW/참고=파랑. Word/DOCX와 동일한 3분류를 화면에서도 색으로 구분한다.
        const tier = String(it.risk_tier || '').toUpperCase();
        const isHigh = tier === 'HIGH' || high || appr;
        const isMedium = !isHigh && tier === 'MEDIUM';
        const sevLabel = isHigh ? '필수수정' : (isMedium ? '권장수정' : '참고');
        const sevClass = isHigh ? 'tagHigh' : (isMedium ? 'tagMedium' : 'tagLow');
        const tag = document.createElement('div');
        tag.className = 'clauseTag ' + sevClass;
        tag.innerText = (priBadge ? (priBadge + ' · ') : '') + sevLabel + ' · ' + changeBadge;
        tagRow.appendChild(tag);
        if (appr) {
          const apprTag = document.createElement('div');
          apprTag.className = 'approvalBadge';
          apprTag.innerText = '승인 필요';
          tagRow.appendChild(apprTag);
        }
        head.appendChild(title);
        head.appendChild(tagRow);
        card.appendChild(head);

        const body = document.createElement('div');
        body.className = 'clauseBody';

        // 체크리스트 권고 항목: 원문 없음 → 권고 문안만 전체 폭으로 표시
        if (it.is_checklist_item) {
          const recText = String(it.recommendation_text || it.rewrite_reason || '');
          const rr0 = String(it.rewrite_reason || '');
          body.style.display = 'block';
          body.innerHTML = `<div class="clauseBox" style="width:100%;max-width:100%;">` +
            `<div class="label" style="color:#b45309;">누락 구조 탐지 — 추가 권고</div>` +
            `<div style="font-weight:600;margin-bottom:6px;">${escapeHtml(rr0)}</div>` +
            `<div class="guidance" style="background:#fffbeb;border-left:3px solid #f59e0b;padding:10px 14px;border-radius:4px;white-space:pre-wrap;">[추가 권고]\n${escapeHtml(recText)}</div>` +
            `</div>`;
          card.appendChild(body);
          root.appendChild(card);
          continue;
        }

        const left = document.createElement('div');
        left.className = 'clauseBox';
        const ctxText = (it.context_text || '');
        const ctxBlock = ctxText ? `<div class="context">${escapeHtml(ctxText.slice(0, 180))}${ctxText.length > 180 ? '…' : ''}</div>` : '';
        left.innerHTML = `<div class="label">원문</div>${ctxBlock}<div>${escapeHtml((it.original_text || '').slice(0, 320))}${(it.original_text || '').length > 320 ? '…' : ''}</div>`;
        const right = document.createElement('div');
        right.className = 'clauseBox';
        const rw = (it.suggested_rewrite || '');
        if ((high || appr) && rw) {
          // No Inline Rewrite: [추가 권고] 포함 시 원문+권고 형태로 표시
          const hasAppend = rw.includes('[추가 권고]') || rw.includes('[수정 제안');
          if (hasAppend) {
            right.innerHTML = `<div class="label">추가 권고</div><div class="guidance" style="white-space:pre-wrap;">${escapeHtml(rw)}</div>`;
          } else {
            const html = renderRedlineHtml(it.original_text || '', rw || '');
            right.innerHTML = `<div class="label">필수 수정(redline)</div><div class="redline">${html}</div>`;
          }
        } else {
          const dirs = Array.isArray(it.suggested_direction) ? it.suggested_direction : [];
          const rr0 = (it.rewrite_reason || '');
          const lines = [];
          const mt = Array.isArray(it.user_focus_match_titles) ? it.user_focus_match_titles : [];
          const ft = Array.isArray(it.factual_match_titles) ? it.factual_match_titles : [];
          if (mt.length) lines.push('중점 이슈 연결: ' + mt.slice(0, 3).join(' / '));
          if (ft.length) lines.push('답변 반영 쟁점: ' + ft.slice(0, 3).join(' / '));
          if (dirs.length) lines.push('방향: ' + dirs.slice(0, 3).join(' / '));
          if (it.review_category) lines.push('분류: ' + String(it.review_category));
          if (it.loss_path_text) lines.push('손실 경로: ' + String(it.loss_path_text).slice(0, 360));
          if (it.action_only && Array.isArray(it.required_actions)) {
            for (const a of it.required_actions.slice(0, 5)) lines.push('□ ' + String(a));
          }
          if (rr0 && !it.loss_path_text) lines.push('사유: ' + rr0.slice(0, 240) + (rr0.length > 240 ? '…' : ''));
          if (rw) lines.push(rw.includes('[추가 권고]') ? rw.slice(0, 400) : ('참고 문안: ' + rw.slice(0, 240) + (rw.length > 240 ? '…' : '')));
          right.innerHTML = `<div class="label">권장/참고(guidance)</div><div class="guidance"><div class="hintTitle">보완 권고</div>${escapeHtml(lines.join('\\n'))}</div>`;
        }
        body.appendChild(left);
        body.appendChild(right);
        card.appendChild(body);

        // 연계 수정 문구 — 같은 쟁점으로 함께 고치거나 추가할 다른 항의 완성 문구(조항 번호만 보여주지 않는다).
        const linked = (Array.isArray(it.package_linked_edits) ? it.package_linked_edits : [])
          .filter(e => e && String(e.text || '').trim());
        if (linked.length) {
          const lk = document.createElement('div');
          lk.className = 'clauseBox';
          lk.innerHTML = '<div class="label">함께 수정·추가할 문구</div>' + linked.map(e =>
            `<div style="margin-top:6px;"><b>${(String(e.source || '') === 'PROPOSED_REDLINE' || String(e.display_path || '').includes('(신설)')) ? '[신설 제안] ' : '[기존 조항 수정] '}${escapeHtml(String(e.display_path || ''))}</b>`
            + `<div class="guidance" style="white-space:pre-wrap;">${escapeHtml(String(e.text || ''))}</div></div>`).join('');
          card.appendChild(lk);
        }

        const reason = document.createElement('div');
        reason.className = 'lawList';
        const rr = (it.rewrite_reason || '');
        reason.innerText = rr ? ('검토 사유: ' + rr.slice(0, 220) + (rr.length > 220 ? '…' : '')) : '';
        if (rr) card.appendChild(reason);
        // [REMOVED] 관련 법령/판례 섹션 — requirement.md Section Removal Specs 참조
        root.appendChild(card);
      }
    }

    // === dealer_rental 렌더링 게이트 (JS side) ===
    const _DLR_HARD_BLOCKED_IDS = new Set([
      'isr_accident_reporting','isr_pl_defect_liability','isr_installation_defect',
      'isr_user_safety','isr_safety_certification','isr_pl_insurance','isr_defect_sla',
      'isr_defect_correction',
      'sppc_inspection_standard','sppc_return_limit','sppc_payment_retention',
      'sppc_custom_cancel_limit',
      'pi_safety_responsibility','pi_safety_manager','pi_legal_compliance',
      'pi_subcontractor_safety','pi_work_stop_right','pi_risk_assessment',
      'pi_accident_reporting','pi_ppe_education','pi_access_control',
      'pi_commissioning_accident_liability'
    ]);
    // 프리픽스 차단 (isr_*/sppc_*/pi_* 전체)
    const _DLR_BLOCKED_PREFIXES = ['isr_','sppc_','pi_'];
    // clause_title 키워드 차단
    const _DLR_BLOCKED_TITLE_KW = ['제조물검토','안전권고','산업안전보건법','중대재해처벌법','시운전','착공','하도급 안전','보호구','위험성 평가','안전관리자'];
    const _DLR_BLOCKED_KEYWORDS = ['사고 발생 보고','검수 완료 간주','반품 제한','이행유보권','주문제작 취소 제한'];
    const _DLR_CLAUSE_GATE = [
      { titleKeys:['해지','종료','해제'], forbidden:['소유권','채권추심','신용정보','개인정보'] },
      { titleKeys:['양도','지위 이전','계약자 변경'], forbidden:['판촉비','광고비','반품비','원상회복비','비용분담'] },
      { titleKeys:['비밀','기밀'], forbidden:['인력','채용','배치','평가','징계','경영간섭'] },
    ];
    const _DLR_MISMATCH_MSG = '자동수정 보류: 조항 주제와 수정문안 불일치';

    function applyDealerRentalRenderGate(items, contractType) {
      if (!String(contractType || '').includes('dealer_rental')) return { filtered: items || [], hidden: [] };
      const hidden = [];
      const filtered = [];
      for (let it of (items || [])) {
        if (!it) continue;
        const cid = String(it.clause_id || it.rule_id || '');
        const issueTitle = String(it.issue_title || it.clause_title || '');
        const isBlocked = _DLR_HARD_BLOCKED_IDS.has(cid) ||
          _DLR_BLOCKED_PREFIXES.some(p => cid.startsWith(p)) ||
          _DLR_BLOCKED_TITLE_KW.some(k => issueTitle.includes(k)) ||
          _DLR_BLOCKED_KEYWORDS.some(k => issueTitle.includes(k));
        if (isBlocked) {
          hidden.push(cid || issueTitle);
          console.debug('[DLR gate] hidden:', cid || issueTitle);
          continue;
        }
        const titleLo = String(it.clause_title || '').toLowerCase();
        const rewrite = String(it.suggested_rewrite || '').trim();
        if (rewrite && rewrite !== _DLR_MISMATCH_MSG) {
          for (const gate of _DLR_CLAUSE_GATE) {
            if (gate.titleKeys.some(k => titleLo.includes(k))) {
              if (gate.forbidden.some(f => rewrite.includes(f))) {
                it = Object.assign({}, it, {
                  suggested_rewrite: _DLR_MISMATCH_MSG,
                  has_rewrite_change: false,
                  display_kind: 'guidance'
                });
              }
              break;
            }
          }
        }
        filtered.push(it);
      }
      return { filtered, hidden };
    }

    // #phaseNote 가 사라진 뒤 오류 메시지가 표시될 유일한 자리.
    // 오류가 없으면 hidden 이므로 정상 화면에는 아무것도 나타나지 않는다.
    function showAnalyzeError(msg) {
      const el = document.getElementById('analyzeErrorNote');
      if (!el) return;
      el.innerText = String(msg || '');
      el.hidden = !String(msg || '').trim();
    }

    function clearAnalyzeError() {
      showAnalyzeError('');
    }

    function buildResult() {
      const s = (reviewResult && reviewResult.summary) ? reviewResult.summary : {};
      const matched = Array.isArray(reviewResult && reviewResult.matched_rules) ? reviewResult.matched_rules : [];
      const revSum = (revisionResult && revisionResult.revision && revisionResult.revision.summary) ? revisionResult.revision.summary : {};
      const meta0 = (reviewResult && reviewResult.clause_meta) ? reviewResult.clause_meta : {};
      const _rawItems = Array.isArray(revisionResult && revisionResult.clause_results) ? revisionResult.clause_results
                    : (Array.isArray(reviewResult && reviewResult.clause_results) ? reviewResult.clause_results : []);
      const _gateOut = applyDealerRentalRenderGate(_rawItems, ctx.contract_type);
      const itemsAll = _gateOut.filtered;
      _filteredClauseResults = itemsAll;
      _hiddenFindingIds = _gateOut.hidden;
      const issueClauseCount = Number(revSum.issue_clause_count || meta0.issue_clause_count || 0) || 0;
      // 건수는 카드 목록(renderClauseList)과 같은 기준으로 센다 — 중복생략·현행유지 항목까지 세면
      // 상단은 "필수수정 4"인데 카드와 DOCX 는 1건인 불일치가 생겼다(2026-10-21 실측).
      const itemsCounted = itemsAll.filter(x => x && !x.dedup_suppressed && !x.keep_as_is);
      const mustCount = itemsCounted.filter(x => x.approval_required || x.high_risk || String(x.risk_tier || '').toUpperCase() === 'HIGH').length;
      const medCount = itemsCounted.filter(x => !x.approval_required && !x.high_risk && (String(x.risk_tier || '').toUpperCase() === 'MEDIUM')).length;
      const lowCount = itemsCounted.filter(x => !x.approval_required && !x.high_risk && (String(x.risk_tier || '').toUpperCase() === 'LOW')).length;

      const suggested = (draftSuggest && Array.isArray(draftSuggest.suggested_template_ids)) ? draftSuggest.suggested_template_ids : [];

      document.getElementById('resultMeta').innerText = `${ctx.entity || '-'} / ${ctx.contract_type || '-'} · issues=${s.matched_rule_count || 0} · 필수수정=${mustCount} 권장=${medCount} 참고=${lowCount}`;

      // 디버그 패널 업데이트
      try {
        const _meta0Debug = (reviewResult && reviewResult.clause_meta) ? reviewResult.clause_meta : {};
        const _ff = _meta0Debug.final_findings || {};
        const _docxCount = (_ff.high_count !== undefined) ? (Number(_ff.high_count || 0) + Number(_ff.medium_count || 0)) : 'N/A';
        const _uiTotal = mustCount + medCount + lowCount;
        const _topRiskIds = itemsAll.slice(0, 5).map(x => String(x.clause_id || x.rule_id || '')).filter(Boolean);
        const _srcPath = _meta0Debug.source_json_path || 'N/A';
        const _docxPath = _meta0Debug.docx_report_json_path || 'N/A';
        const _dbgLines = [
          'contract_type: ' + (ctx.contract_type || '-'),
          'final_findings_count(ui): ' + _uiTotal,
          'final_findings_count(docx): ' + String(_docxCount),
          'counts_match: ' + (String(_uiTotal) === String(_docxCount) ? 'OK' : 'MISMATCH ← 확인 필요'),
          'top_risk_ids: ' + (_topRiskIds.join(', ') || '(없음)'),
          'hidden_finding_ids: ' + (_hiddenFindingIds.join(', ') || '(없음)'),
          'source_json_path: ' + _srcPath,
          'docx_report_json_path: ' + _docxPath,
        ];
        const _dbgEl = document.getElementById('debugPanelContent');
        const _dbgWrap = document.getElementById('debugPanelWrap');
        if (_dbgEl) _dbgEl.textContent = _dbgLines.join('\\n');
        if (_dbgWrap) _dbgWrap.style.display = '';
      } catch(_e) {}

      try {
        const frc = meta0 && meta0.final_review_context ? meta0.final_review_context : null;
        const focus = (frc && Array.isArray(frc.user_focus_issues)) ? frc.user_focus_issues : [];
        const hits = itemsAll.filter(x => x && x.user_focus_hit);
        const lines = [];
        if (frc && frc.expert_mode) {
          const party = (frc.party_role && typeof frc.party_role === 'object') ? frc.party_role : {};
          const ourRole = String(party.our_role || '');
          // [REMOVED] 포지션 출력 및 expert_strategy 표시 제거 — requirement.md Section Removal Specs 참조
          const topicWeightSupplier = { dealer_unfair: 40, payment_settlement: 35, termination: 32, cost_burden: 28, personal_data: 18, dispute: 5 };
          const topicWeightContractor = { payment_settlement: 40, other: 34, safety: 28, termination: 22, cost_burden: 18, dispute: 6 };
          const tw = (ourRole === 'supplier') ? topicWeightSupplier : (ourRole === 'contractor') ? topicWeightContractor : {};
          const scored = itemsAll
            .filter(x => x && !x.dedup_suppressed && !x.keep_as_is && (String(x.risk_tier || '').toUpperCase() === 'HIGH' || String(x.risk_tier || '').toUpperCase() === 'MEDIUM' || x.high_risk || x.approval_required || x.user_focus_hit))
            .map(x => {
              const ct = String(x.clause_topic || '');
              let sc = 0;
              const rt = String(x.risk_tier || '').toUpperCase();
              if (rt === 'HIGH') sc += 110;
              else if (rt === 'MEDIUM') sc += 80;
              if (x.approval_required) sc += 50;
              if (x.high_risk) sc += 40;
              if (x.must_fix) sc += 30;
              if (x.user_focus_hit) sc += 25;
              sc += Number(tw[ct] || 0);
              if (String(ctx.contract_type || '').includes('대리점') && String((meta0.jurisdiction || {}).kind || '') === 'domestic_korea' && ct === 'dispute' && !x.user_focus_hit) sc -= 80;
              return { x, sc };
            })
            .sort((a, b) => b.sc - a.sc)
            .slice(0, 3)
            .map(z => z.x);
          if (scored.length > 0) {
            const pick = scored.map(x => String(x.display_path || x.clause_id || '')).filter(Boolean).join(' · ');
            lines.push('치명 리스크 Pick: ' + pick);
          }
        }
        if (focus.length === 0) lines.push('중점 검토 내용이 입력되지 않았습니다.');
        else lines.push('요청 이슈: ' + focus.map(x => x.title || x.code).slice(0, 6).join(' / '));
        if (hits.length === 0) {
          const dbg = (meta0 && Array.isArray(meta0.user_focus_mapping_debug)) ? meta0.user_focus_mapping_debug : [];
          const cands = [];
          for (const d of dbg) {
            if (d && Array.isArray(d.candidate_clause_ids) && d.candidate_clause_ids.length > 0) {
              const top = d.candidate_clause_ids.slice(0, 3).join(', ');
              cands.push(`${d.objective_title || d.objective_code}: 후보 ${top}`);
            }
          }
          if (cands.length > 0) {
            lines.push('관련 조항: (자동 탐지 약함) ' + cands.slice(0, 3).join(' · '));
          } else {
            lines.push('관련 조항: (탐지 없음) - 조항 토픽/키워드 신호가 약할 수 있어요. 조항 제목/조문 번호를 확인해 주세요.');
          }
        }
        else {
          const top = hits.slice(0, 3).map(x => (x.display_path || x.clause_id || '') + (x.clause_title ? ` [${cleanClauseTitle(x)}]` : '')).join(' · ');
          lines.push(`관련 조항: ${hits.length}개 (상위: ${top})`);
        }
        document.getElementById('focusSummary').innerText = lines.join('\\n');
      } catch (e) {
        document.getElementById('focusSummary').innerText = '-';
      }

      try {
        const a = (answers && typeof answers === 'object') ? answers : {};
        const keys = Object.keys(a || {}).filter(k => a[k] !== undefined && a[k] !== null && String(a[k]).trim() !== '');
        if (keys.length === 0) {
          document.getElementById('answerSummary').innerText = '답변: (없음)';
        } else {
          const lines = [];
          for (const k of keys.slice(0, 6)) {
            lines.push(`${k}: ${String(a[k]).slice(0, 80)}${String(a[k]).length > 80 ? '…' : ''}`);
          }
          document.getElementById('answerSummary').innerText = lines.join('\\n');
        }
      } catch (e) {
        document.getElementById('answerSummary').innerText = '-';
      }

      let action = 'revision';
      if (s.high_risk || s.approval_required) action = 'legal';
      else if (suggested.length > 0 && issueClauseCount === 0) action = 'draft';
      else if (suggested.length > 0 && (s.matched_rule_count || 0) <= 1) action = 'draft';

      const _selfCheck = (meta0 && meta0.self_check) ? meta0.self_check : null;
      const _reviewStatus = _selfCheck ? String(_selfCheck.review_status || '') : '';
      const _reviewFailed = _reviewStatus.indexOf('REVIEW_FAILED') === 0;

      // [상단 결론/추천 패널 제거 — 2026-09-08]
      // 결과 카드 상단의 conclusionTitle/conclusionBody/phaseNote/
      // recommendedAction 4개 요소를 UI에서 제거했다. 검토항목별 결론과
      // 사용자 요청사항 검토 결과는 DOCX/PDF의 0-2·0-3절에 그대로 남는다
      // (runtime/review/legal_review_docx.py, legal_review_pdf.py).
      // _reviewFailed 는 아래 resultTitle 배지 색상에 계속 쓰인다.

      const high = !!s.high_risk;
      const appr = !!s.approval_required;
      document.getElementById('resultTitle').className = 'badge ' + (_reviewFailed ? 'badgeDanger' : (high ? 'badgeDanger' : (appr ? 'badgeWarn' : 'badgeOk')));

      const issuesOut = [];
      for (const r of matched.slice(0, 50)) {
        issuesOut.push({ rule_id: r.rule_id, title: r.title, risk_level: r.risk_level, approval_required: r.approval_required });
      }
      document.getElementById('detailIssues').innerText = JSON.stringify(issuesOut, null, 2);
      document.getElementById('detailRules').innerText = JSON.stringify(matched.slice(0, 80), null, 2);
      document.getElementById('detailLaw').innerText = JSON.stringify(itemsAll ? itemsAll.slice(0, 5).map(x => ({ clause_id: x.clause_id, clause_title: x.clause_title, related_laws: x.related_laws })) : null, null, 2);
      document.getElementById('detailRevision').innerText = JSON.stringify(itemsAll ? itemsAll.slice(0, 8).map(x => ({ clause_id: x.clause_id, clause_title: x.clause_title, suggested_rewrite: x.suggested_rewrite, rewrite_reason: x.rewrite_reason })) : null, null, 2);
      document.getElementById('detailDraft').innerText = JSON.stringify(draftSuggest, null, 2);

      document.getElementById('confirmNote').innerText = '';
      const btnRev = document.getElementById('btnConfirmRevision');
      const btnRevPdf = document.getElementById('btnConfirmRevisionPdf');
      const btnIntDocx = document.getElementById('btnInternalDocx');
      const btnIntPdf = document.getElementById('btnInternalPdf');
      const btnDraft = document.getElementById('btnConfirmDraft');
      const docxStatus = document.getElementById('docxStatus');
      const meta = (revisionResult && revisionResult.meta) ? revisionResult.meta : (reviewResult && reviewResult.clause_meta ? reviewResult.clause_meta : null);

      if (!analyzeState.deepDone) {
        btnRev.disabled = true;
        btnRevPdf.disabled = true;
        if (btnIntDocx) btnIntDocx.disabled = true;
        if (btnIntPdf) btnIntPdf.disabled = true;
        if (meta && meta.docx_allowed === false) docxStatus.innerText = _docxBlockedReason(meta);
        else docxStatus.innerText = '수정본: 정밀 검토 진행 중';
      } else {
        if (meta && meta.docx_allowed === false) {
          btnRev.disabled = true;
          btnRevPdf.disabled = true;
          // 버튼만 조용히 꺼지면 사용자는 고장으로 안다(2026-09-29 실사례: 계약서
          // 대신 95자 설명문으로 검토). 이유를 버튼 바로 아래에도 적는다.
          docxStatus.innerText = _docxBlockedReason(meta);
          const _cn = document.getElementById('confirmNote');
          _cn.style.whiteSpace = 'pre-wrap';
          _cn.style.color = 'var(--danger)';
          _cn.innerText = _docxBlockedReason(meta);
        } else {
          btnRev.disabled = false;
          btnRevPdf.disabled = false;
          if (btnIntDocx) btnIntDocx.disabled = false;
          if (btnIntPdf) btnIntPdf.disabled = false;
          docxStatus.innerText = '수정본: 다운로드 가능';
        }
      }
      btnDraft.dataset.templateId = (suggested.length > 0 ? suggested[0] : '');
      btnDraft.disabled = (suggested.length === 0);

      if (action === 'draft') {
        btnDraft.className = 'btn btnPrimary';
        btnRev.className = 'btn btnSecondary';
      } else {
        btnRev.className = 'btn btnPrimary';
        btnDraft.className = 'btn btnSecondary';
      }

      renderClauseList(itemsAll);
      renderDealPanel(meta0);
      renderBriefPanel(meta0);
      renderChangeSet(meta0);
      renderDealerRentalReflectedSection(itemsAll, ctx.contract_type);
    }

    // [계약 조항 좌우 비교, 2026-11-02] clause_meta.change_set — 변경추적본에서 읽은 조항 범위별 조각(= 유지, - 삭제, + 추가)을
    // 그대로 그린다. 왼쪽은 원본 조항, 오른쪽은 같은 범위의 변경 표시(빨간 취소선+[삭제] / 빨간 밑줄+[추가]) 또는 수정 후 완성문.
    var _csSeq = 0;
    function csEsc(s) { return escapeHtml(String(s == null ? '' : s)); }
    function csToggleCtx(id) {
      const s = document.getElementById(id + 's'); const f = document.getElementById(id + 'f');
      if (!s || !f) return;
      const open = f.hidden; f.hidden = !open; s.hidden = open;
    }
    function csCtx(text, pos) {
      const t = String(text || '');
      if (t.length <= 260) return csEsc(t);
      _csSeq += 1;
      const id = 'csctx' + _csSeq;
      const keep = 110;
      const head = (pos === 'first') ? '' : t.slice(0, keep);
      const tail = (pos === 'last') ? '' : t.slice(-keep);
      const hidden = t.length - head.length - tail.length;
      const btn = `<button class="csCtxBtn" onclick="csToggleCtx('${id}')">⋯ 변경 없는 문맥 ${hidden}자 펼치기</button>`;
      const fold = `<button class="csCtxBtn" onclick="csToggleCtx('${id}')">접기</button>`;
      return `<span id="${id}s">${csEsc(head)}${btn}${csEsc(tail)}</span><span id="${id}f" hidden>${csEsc(t)}${fold}</span>`;
    }
    function csPos(i, n) { return (i === 0) ? 'first' : ((i === n - 1) ? 'last' : 'mid'); }
    function csLeftHtml(segs) {
      return segs.map(function (sg, i) {
        const op = String(sg[0]); const t = String(sg[1] || '');
        if (op === '=') return csCtx(t, csPos(i, segs.length));
        if (op === '-') return '<span class="chg">' + csEsc(t) + '</span>';
        return '<span class="csMk a" title="오른쪽에 추가되는 위치">추가 위치</span>';
      }).join('');
    }
    function csMarkedHtml(segs) {
      return segs.map(function (sg, i) {
        const op = String(sg[0]); const t = String(sg[1] || '');
        if (op === '=') return csCtx(t, csPos(i, segs.length));
        if (op === '-') return '<span class="csMk d">삭제</span><del>' + csEsc(t) + '</del>';
        return '<span class="csMk a">추가</span><ins>' + csEsc(t) + '</ins>';
      }).join('');
    }
    function csView(cid, mode) {
      const m = document.getElementById(cid + '_marked'); const c = document.getElementById(cid + '_clean');
      const bm = document.getElementById(cid + '_bm'); const bc = document.getElementById(cid + '_bc');
      if (!m || !c) return;
      m.hidden = (mode !== 'marked'); c.hidden = (mode === 'marked');
      if (bm) bm.className = (mode === 'marked') ? 'on' : '';
      if (bc) bc.className = (mode === 'marked') ? '' : 'on';
    }
    function csTag(risk) {
      const r = String(risk || '').toUpperCase();
      return r === 'HIGH' ? 'tagHigh' : (r === 'MEDIUM' ? 'tagMedium' : 'tagLow');
    }
    function csUniq(arr) { const o = []; for (const x of arr) { if (x && o.indexOf(x) < 0) o.push(x); } return o; }
    function csCard(c) {
      const fs = Array.isArray(c.findings) ? c.findings : [];
      const segs = Array.isArray(c.segments) ? c.segments : [];
      const cid = 'cs_' + c.id;
      const risk = String(c.risk || '').toUpperCase();
      const title = csEsc((c.paths || []).join(', ')) + (c.clause_title ? ' · ' + csEsc(c.clause_title) : '');
      const issues = csUniq(fs.map(f => f.issue_title)).map(csEsc).join(' / ');
      const why = csUniq(fs.map(f => f.why)).map(x => '<div>' + csEsc(x) + '</div>').join('');
      const change = csUniq(fs.map(f => f.change)).map(x => '<div style="color:#4b5563;font-size:12px;margin-top:4px;">수정 내용: ' + csEsc(x) + '</div>').join('');
      const todo = csUniq([].concat.apply([], fs.map(f => f.todo || []))).map(x => '<li>' + csEsc(x) + '</li>').join('')
        + csUniq([].concat.apply([], fs.map(f => f.gaps || []))).map(x => '<li style="color:#9a3412;"><b>⚠ 법무 추가 검토:</b> ' + csEsc(x) + '</li>').join('');
      const und = Array.isArray(c.undecided) && c.undecided.length
        ? '<div class="csUnd">미확정 조건(서명 전 확정 필요): ' + csEsc(c.undecided.map(u => String(u).split(' — ')[0]).join(', ')) + '</div>' : '';
      const after = csEsc(String(c.after || ''));
      return `<div class="csCard ${risk === 'HIGH' ? 'high' : ''}" id="${cid}">
        <div class="csHead"><span class="clauseTag ${csTag(risk)}">${csEsc(risk)}</span><span class="clauseTag">${csEsc(c.action || '')}</span>
          <span class="csClause">${title}</span></div>
        <div class="csIssue">${issues}</div>
        <div class="csGrid">
          <div class="csCol"><div class="csLbl">원본 계약서 조항<span style="font-weight:400;color:#6b7280;">노란 바탕 = 바뀌는 부분</span></div>
            <div class="csText">${csLeftHtml(segs)}</div></div>
          <div class="csCol"><div class="csLbl"><span>같은 조항 · 수정본</span>
            <span class="csSeg"><button id="${cid}_bm" class="on" onclick="csView('${cid}','marked')">변경 표시</button><button id="${cid}_bc" onclick="csView('${cid}','clean')">수정 후 완성문</button></span></div>
            <div class="csText" id="${cid}_marked">${csMarkedHtml(segs)}</div>
            <div class="csText" id="${cid}_clean" hidden>${after}<div style="margin-top:6px;"><button class="btn btnSecondary" style="padding:0 6px;font-size:11px;" data-copy="${after}" onclick="copyBriefText(this)">복사</button></div></div>
          </div>
        </div>
        <div class="csWhy"><div><b>왜 수정하는지</b>${why}${change}</div><div><b>사업팀이 할 일</b><ul>${todo}</ul></div></div>
        ${und}
      </div>`;
    }
    function renderChangeSet(meta0) {
      const panel = document.getElementById('csPanel');
      if (!panel) return;
      const cs = (meta0 && meta0.change_set && typeof meta0.change_set === 'object') ? meta0.change_set : null;
      const deep = (typeof analyzeState === 'undefined') || !analyzeState || analyzeState.deepDone === true || analyzeState.previewReady === true;
      const briefWrap = document.getElementById('briefPanelWrap');
      if (!cs || !deep) {
        panel.hidden = true;
        if (briefWrap && cs === null && deep) briefWrap.open = true;
        return;
      }
      _csSeq = 0;
      const cards = Array.isArray(cs.cards) ? cs.cards : [];
      const counts = cs.counts || {};
      document.getElementById('csVerdict').innerText = String(cs.verdict || '검토 결과');
      document.getElementById('csCounts').innerHTML = ['HIGH', 'MEDIUM', 'LOW'].map(function (k) {
        return '<span class="csCnt clauseTag ' + csTag(k) + '">' + k + ' ' + Number(counts[k] || 0) + '건</span>';
      }).join('') + '<span class="csCnt">변경 조항 ' + cards.length + '개</span>';
      const warns = Array.isArray(cs.warnings) ? cs.warnings : [];
      const src = cs.source || {};
      const wl = warns.map(function (w) {
        return '<div class="csWarn ' + (String(w).indexOf('협상 초안') === 0 ? 'draft' : '') + '">' + csEsc(w) + '</div>';
      });
      if (src.converted && src.notice) wl.push('<div class="csWarn">' + csEsc(src.notice) + '</div>');
      document.getElementById('csWarns').innerHTML = wl.join('');
      const top = cards.filter(c => String(c.risk).toUpperCase() === 'HIGH' || c.action === '필수 수정');
      const rest = cards.filter(c => top.indexOf(c) < 0);
      document.getElementById('csHigh').innerHTML = top.length ? top.map(csCard).join('')
        : '<div class="meta" style="font-size:13px;">HIGH · 필수 수정 사항은 없습니다.' + (rest.length ? ' 협상 권고 ' + rest.length + '건은 아래에서 펼쳐 볼 수 있습니다.' : '') + '</div>';
      document.getElementById('csOtherTitle').innerText = 'MEDIUM · LOW 수정 제안 (' + rest.length + '건) — 펼쳐 보기';
      document.getElementById('csOther').innerHTML = rest.length ? rest.map(csCard).join('') : '<div class="meta">없음</div>';
      const held = Array.isArray(cs.held) ? cs.held : [];
      const hw = document.getElementById('csHeldWrap');
      hw.hidden = held.length === 0;
      document.getElementById('csHeldTitle').innerText = '자동 적용 보류 ' + held.length + '건 — 원문 위치를 확정하지 못해 파일에는 현재 문구 유지';
      document.getElementById('csHeld').innerHTML = held.map(function (h) {
        return '<div class="csCard"><div class="csHead"><span class="clauseTag ' + csTag(h.risk) + '">' + csEsc(h.risk) + '</span><span class="clauseTag">' + csEsc(h.action)
          + '</span><span class="csClause">' + csEsc(h.path) + '</span></div><div class="csIssue">' + csEsc(h.issue_title) + '</div>'
          + '<div class="csWarn">보류 사유: ' + csEsc(h.reason) + '</div>'
          + '<div class="csWhy"><div><b>왜 수정하는지</b>' + csEsc(h.why) + '</div><div><b>사업팀이 할 일</b><ul>' + (h.todo || []).map(x => '<li>' + csEsc(x) + '</li>').join('') + '<li>법무가 수정 위치를 확정한 뒤 반영</li></ul></div></div></div>';
      }).join('');
      const conf = Array.isArray(cs.confirmations) ? cs.confirmations : [];
      document.getElementById('csConfirm').innerHTML = conf.length ? conf.map(function (c) {
        return '<li><span class="clauseTag ' + csTag(c.risk) + '">' + csEsc(c.risk) + '</span> <span class="clauseTag">' + csEsc(c.action) + '</span> <b>'
          + csEsc(c.path) + '</b> ' + csEsc(c.issue_title) + (c.why ? '<div style="color:#4b5563;">' + csEsc(c.why) + '</div>' : '')
          + ((c.todo || []).length ? '<div>할 일: ' + (c.todo || []).map(csEsc).join(' / ') + '</div>' : '') + '<div class="meta">계약 문구 변경 없음</div></li>';
      }).join('') : '<li class="meta">없음</li>';
      const reqs = Array.isArray(cs.requests) ? cs.requests : [];
      const stc = { '반영됨': 's0', '부분 반영': 's1', '미반영': 's2', '사업 판단 필요': 's3' };
      document.getElementById('csRequests').innerHTML = reqs.length ? '<div class="csSecTitle">요청사항 답변</div><table class="csReq">' + reqs.map(function (r) {
        const links = cards.filter(c => (c.findings || []).some(f => (r.finding_ids || []).indexOf(f.finding_id) >= 0))
          .map(c => `<a href="#cs_${c.id}" onclick="csOpen('cs_${c.id}')">${csEsc((c.paths || []).join(', '))}</a>`).join(', ');
        return '<tr><td style="white-space:nowrap;">' + csEsc(r.index) + '</td><td><span class="csSt ' + (stc[r.status] || 's3') + '">' + csEsc(r.status || '-') + '</span></td><td><b>'
          + csEsc(r.request) + '</b><div>' + csEsc(r.answer) + '</div><div class="meta">근거 조항: ' + csEsc((r.paths || []).join(', ') || '확인 필요') + (links ? ' · 수정: ' + links : '') + '</div></td></tr>';
      }).join('') + '</table>' : '';
      panel.hidden = false;
      if (briefWrap) briefWrap.open = false;
    }
    function csOpen(id) {
      const el = document.getElementById(id);
      if (!el) return;
      const det = el.closest('details');
      if (det) det.open = true;
    }

    // [검토의견서, 2026-11-02] 다운로드와 같은 줄(clause_meta.business_brief_sections)을 그대로 그린다.
    // b=수정 전 원문, a=수정 후 완성 문구, d=변경 표시([[op,text]] — 빨간 취소선=삭제, 빨간 밑줄=추가, 검정=유지).
    // 긴 문구는 접어 두되 전체 열람·복사가 가능하다(자르지 않는다).
    function briefLongBlock(label, raw) {
      const tx = escapeHtml(String(raw || ''));
      const head = '<div style="font-weight:600;font-size:12px;color:#374151;margin:6px 0 2px 12px;">' + label
        + ' <button class="btn btnSecondary" style="padding:0 6px;font-size:11px;" data-copy="' + tx + '" onclick="copyBriefText(this)">복사</button></div>';
      const body = '<div style="white-space:pre-wrap;margin-left:24px;">' + tx + '</div>';
      if (String(raw || '').length <= 400) return head + body;
      return head + '<details style="margin-left:24px;"><summary style="cursor:pointer;color:#5b7086;">'
        + escapeHtml(String(raw).slice(0, 200)) + ' (전체 보기)</summary>' + body + '</details>';
    }
    function briefDiffBlock(json) {
      let segs = [];
      try { segs = JSON.parse(String(json || '[]')); } catch (_) { segs = []; }
      const parts = segs.map(function (sg) {
        const op = String(sg[0] || '='); const t = escapeHtml(String(sg[1] || ''));
        if (op === '-') return '<span style="color:#c00000;text-decoration:line-through;">' + t + '</span>';
        if (op === '+') return '<span style="color:#c00000;text-decoration:underline;">' + t + '</span>';
        return '<span style="color:#111827;">' + t + '</span>';
      });
      const total = segs.reduce(function (n, sg) { return n + String(sg[1] || '').length; }, 0);
      const head = '<div style="font-weight:600;font-size:12px;color:#374151;margin:6px 0 2px 12px;">변경 표시 (빨간 취소선 = 삭제, 빨간 밑줄 = 추가)</div>';
      const body = '<div style="white-space:pre-wrap;margin-left:24px;border-left:3px solid #c00000;padding-left:8px;">' + parts.join('') + '</div>';
      if (total <= 600) return head + body;
      return head + '<details open><summary style="cursor:pointer;color:#5b7086;margin-left:24px;">접기/펼치기</summary>' + body + '</details>';
    }
    function copyBriefText(btn) {
      const ta = document.createElement('textarea');
      ta.innerHTML = btn.getAttribute('data-copy') || '';
      const plain = ta.value;
      if (navigator.clipboard) { navigator.clipboard.writeText(plain); }
      btn.innerText = '복사됨';
      setTimeout(function () { btn.innerText = '복사'; }, 1500);
    }
    function renderBriefPanel(meta0) {
      const wrap = document.getElementById('briefPanelWrap');
      const el = document.getElementById('briefPanel');
      const det = document.getElementById('internalDetail');
      if (!wrap || !el) return;
      const secs = (meta0 && Array.isArray(meta0.business_brief_sections)) ? meta0.business_brief_sections : null;
      if (!secs || secs.length === 0) { wrap.hidden = true; el.innerHTML = ''; if (det) det.open = true; return; }
      // 1차(규칙만) 결과로 검토의견서를 그리지 않는다 — 요청 답변·수정안은 정밀 검토(조항 지목 요청 직접 검토)가 정한다.
      // 1차 결과를 보여 주면 "해당 조항 없음"·"현재 문언으로 커버" 같은 미확정 답이 결론처럼 보인다(2026-11-02 실측).
      if (typeof analyzeState !== 'undefined' && analyzeState && analyzeState.deepDone !== true && analyzeState.previewReady !== true) {
        el.innerHTML = '<div style="color:#5b7086;">정밀 검토가 끝나면 검토의견서(요청 답변·쟁점별 수정 전/후)가 여기에 표시됩니다.</div>';
        wrap.hidden = false;
        return;
      }
      const out = [];
      // 사업팀 전달 보류(변경추적본 반영 실패·검증 미해결) — 법무 화면에만 보이는 안내. 전달본 본문·다운로드 파일에는 넣지 않는다.
      const dlv = (meta0 && meta0.business_brief_delivery) || null;
      if (dlv && dlv.blocked) {
        out.push('<div style="border:1px solid var(--danger);border-radius:6px;padding:8px 10px;margin:4px 0 10px 0;color:var(--danger);">'
          + '<b>법무 전용 — ' + escapeHtml(String(dlv.message || '사업팀 전달본 보류')) + '</b>'
          + (Array.isArray(dlv.reasons) && dlv.reasons.length
             ? '<ul style="margin:6px 0 0 16px;">' + dlv.reasons.slice(0, 12).map(function (r) { return '<li>' + escapeHtml(String(r)) + '</li>'; }).join('') + '</ul>'
             : '')
          + '</div>');
      }
      for (const sec of secs) {
        out.push('<div style="font-weight:700;margin:14px 0 4px 0;font-size:15px;">' + escapeHtml(String(sec[0] || '')) + '</div>');
        for (const row of (sec[1] || [])) {
          const st = String(row[0] || 'p');
          const raw = String(row[1] || '');
          const tx = escapeHtml(raw);
          const alert = (tx.indexOf('법무 추가 확인 중') >= 0 || tx.indexOf('미확정') === 0 || tx.indexOf('변경추적본 자동') === 0);
          if (st === 'h') out.push('<div style="font-weight:700;margin-top:12px;padding-top:8px;border-top:1px solid #e5e7eb;">' + tx + '</div>');
          else if (st === 'k') out.push('<div style="font-weight:600;color:' + (alert ? 'var(--danger)' : 'inherit') + ';">' + tx + '</div>');
          else if (st === 'm') out.push('<div style="color:#5b7086;font-size:12px;margin-left:12px;">' + tx + '</div>');
          else if (st === 'b') out.push(briefLongBlock('수정 전', raw));
          else if (st === 'a') out.push(briefLongBlock('수정 후', raw));
          else if (st === 'd') out.push(briefDiffBlock(raw));
          else if (st === 't') out.push('<div style="white-space:pre-wrap;color:#b45309;margin-left:24px;">' + tx + '</div>');
          else out.push('<div style="margin-left:' + (tx.indexOf('□') === 0 ? '12' : '0') + 'px;">' + tx + '</div>');
        }
      }
      el.innerHTML = out.join('');
      wrap.hidden = false;
      if (det) det.open = false;
    }

    // [계약서 변경추적본·클린본, 2026-11-02] 원본 DOCX(또는 PDF 를 검증해 만든 DOCX 변환본)에 같은 수정안을 넣은 파일.
    async function downloadTracked(kind) {
      const clean = (kind === 'clean');
      const isPdf = (kind === 'pdf');
      const label = clean ? '클린본' : (isPdf ? '변경추적본(PDF)' : '변경추적본');
      const note = document.getElementById('confirmNote');
      if (!ctx.session_id) { note.innerText = '세션이 없어 계약서 파일을 만들 수 없습니다.'; return; }
      note.innerText = label + '을 만드는 중입니다...';
      try {
        const res = await fetch(clean ? '/api/revision/download_clean' : (isPdf ? '/api/revision/download_redline_pdf' : '/api/revision/download_redline'), {
          method: 'POST', headers: {'Content-Type': 'application/json; charset=utf-8'},
          body: JSON.stringify({ session_id: ctx.session_id })
        });
        if (!res.ok) {
          let msg = label + ' 생성 실패 (status ' + res.status + ')';
          try { const ej = await res.json(); if (ej && ej.error) msg += ': ' + ej.error; } catch (_) {}
          note.innerText = msg; return;
        }
        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = clean ? 'contract_clean.docx' : (isPdf ? 'contract_tracked_changes.pdf' : 'contract_tracked_changes.docx');
        a.click();
        setTimeout(() => URL.revokeObjectURL(url), 2000);
        note.innerText = label + ' 다운로드를 시작했어요.';
      } catch (e) {
        note.innerText = label + ' 생성 실패';
      }
    }

    // [거래 전체 판단 · 요청 답변, 2026-10-30] DOCX/PDF 의 0-1·0-3절과 같은 데이터(clause_meta)를 그린다.
    function renderDealPanel(meta0) {
      const wrap = document.getElementById('dealPanelWrap');
      const el = document.getElementById('dealPanel');
      if (!wrap || !el) return;
      const deal = (meta0 && meta0.deal_assessment) ? meta0.deal_assessment : null;
      const rows = (meta0 && Array.isArray(meta0.user_review_coverage)) ? meta0.user_review_coverage.filter(r => r && r.source === 'deal_request') : [];
      if (!deal || !deal.active) { wrap.hidden = true; el.innerText = ''; return; }
      const out = [];
      out.push('거래 성격: ' + String(deal.nature_label || '') + ' / 우리 측 지위: ' + String(deal.our_role || ''));
      const order = ['필수수정', '체결 전 확인', '권장수정', '수용 가능한 위험'];
      const risks = Array.isArray(deal.core_risks) ? deal.core_risks : [];
      for (const cat of order) {
        for (const c of risks.filter(x => x && x.category === cat)) {
          out.push('[' + cat + ' · ' + String(c.tier || '') + '] ' + String(c.title || ''));
          out.push('   손실 경로: ' + String(c.loss_path_text || ''));
        }
      }
      if (risks.length === 0) out.push('원문에서 손실 경로가 확인된 핵심 위험 없음(미확인 사실 확인 전제)');
      const comp = (meta0 && meta0.review_completion) ? meta0.review_completion : null;
      if (comp && comp.complete === false) out.push('※ 실질 답이 없는 요청이 있어 검토 미완료: ' + (comp.unanswered || []).join(' / '));
      for (const r of rows) {
        out.push('');
        out.push('요청 ' + String(r.request_index || '') + '. ' + String(r.normalized_issue || ''));
        out.push('   판단: ' + String(r.judgment || ''));
        out.push('   근거: ' + String(r.basis || '').slice(0, 300));
        out.push('   기존 보호: ' + String(r.existing_protection || '').split(String.fromCharCode(10)).join(' / ').slice(0, 500));
        out.push('   남은 위험: ' + String(r.residual_risk || '').split(String.fromCharCode(10)).join(' / ').slice(0, 500));
        out.push('   필요 조치: ' + String(r.required_action || '').split(String.fromCharCode(10)).join(' / ').slice(0, 400));
      }
      out.push('');
      out.push('※ 필수수정(HIGH) 건수는 문구를 고쳐야 할 조항의 수다. 계약이 안전하다는 판단이 아니다.');
      el.innerText = out.join(String.fromCharCode(10));
      wrap.hidden = false;
    }

    function renderDealerRentalReflectedSection(items, contractType) {
      const root = document.getElementById('clauseList');
      if (!String(contractType || '').includes('dealer_rental')) return;
      const reflected = (items || []).filter(it => it && String(it.display_bucket || '') === '이미반영');
      const customerForm = (items || []).filter(it => it && String(it.display_bucket || '') === '별첨참고');
      if (reflected.length === 0 && customerForm.length === 0) return;
      if (reflected.length > 0) {
        const sec = document.createElement('div');
        sec.style.cssText = 'margin-top:24px;padding:16px;background:#f0fdf4;border-radius:8px;border:1px solid #bbf7d0;';
        const hdr = document.createElement('div');
        hdr.style.cssText = 'font-weight:700;color:#166534;margin-bottom:12px;font-size:14px;';
        hdr.innerText = '이미 반영된 핵심 안전장치 (' + reflected.length + '건)';
        sec.appendChild(hdr);
        for (const it of reflected) {
          const card = document.createElement('div');
          card.style.cssText = 'margin-bottom:10px;padding:10px 14px;background:#fff;border-radius:6px;border-left:3px solid #22c55e;';
          const titleEl = document.createElement('div');
          titleEl.style.cssText = 'font-weight:600;color:#166534;margin-bottom:4px;';
          titleEl.innerText = '[반영됨] ' + (it.clause_title || it.rule_id || '');
          const bodyEl = document.createElement('div');
          bodyEl.style.cssText = 'color:#374151;font-size:13px;white-space:pre-wrap;';
          bodyEl.innerText = (it.current_assessment_text || it.rewrite_reason || '');
          card.appendChild(titleEl);
          card.appendChild(bodyEl);
          sec.appendChild(card);
        }
        root.appendChild(sec);
      }
      if (customerForm.length > 0) {
        const sec2 = document.createElement('div');
        sec2.style.cssText = 'margin-top:16px;padding:14px;background:#f8fafc;border-radius:8px;border:1px solid #cbd5e1;';
        const hdr2 = document.createElement('div');
        hdr2.style.cssText = 'font-weight:700;color:#475569;margin-bottom:8px;font-size:13px;';
        hdr2.innerText = '별첨/고객계약 양식 참고';
        sec2.appendChild(hdr2);
        for (const it of customerForm) {
          const noteEl = document.createElement('div');
          noteEl.style.cssText = 'color:#64748b;font-size:13px;';
          noteEl.innerText = it.current_assessment_text || '고객 렌탈계약서 양식 — 별도 법무 검토 권장';
          sec2.appendChild(noteEl);
        }
        root.appendChild(sec2);
      }
    }

    async function confirmRevision(format, view) {
      const fmt = (format === 'pdf') ? 'pdf' : 'docx';
      const vw = (view === 'internal') ? 'internal' : 'brief';
      const endpoint = (fmt === 'pdf') ? '/api/revision/download_pdf' : '/api/revision/download_docx';
      document.getElementById('confirmNote').innerText = '수정본 파일(.' + fmt + ')을 생성하는 중입니다...';
      try {
        let payload = null;
        if (ctx.session_id) {
          payload = { session_id: ctx.session_id, view: vw };
        } else if (revisionResult && revisionResult.clause_results) {
          payload = { input: { entity: ctx.entity || 'all', contract_type: ctx.contract_type || 'all', filename: ctx.filename || 'demo.txt' }, clause_results: (_filteredClauseResults.length > 0 ? _filteredClauseResults : revisionResult.clause_results) };
        } else {
          document.getElementById('confirmNote').innerText = '수정본 생성에 필요한 데이터가 없습니다.';
          return;
        }
        const res = await fetch(endpoint, { method:'POST', headers:{'Content-Type':'application/json; charset=utf-8'}, body: JSON.stringify(payload) });
        if (!res.ok) {
          let errMsg = '수정본 생성 실패 (status ' + res.status + ')';
          try {
            const ej = await res.json();
            if (res.status === 409 && ej && ej.blocked) {
              // 오류가 아니라 의도된 보류 — 법무가 확인할 사유를 보여 준다(2026-11-27)
              errMsg = '사업팀 전달본 보류(법무 확인 필요): ' + (Array.isArray(ej.reasons) ? ej.reasons.slice(0, 5).join(' / ') : '');
            } else if (ej && ej.error) {
              errMsg += ': ' + ej.error;
            }
          } catch(_) {}
          document.getElementById('confirmNote').innerText = errMsg;
          return;
        }
        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = (vw === 'brief' ? 'aouribot_brief.' : 'aouribot_revision.') + fmt;
        a.click();
        setTimeout(() => URL.revokeObjectURL(url), 2000);
        document.getElementById('confirmNote').innerText = '수정본 파일(.' + fmt + ') 다운로드를 시작했어요.';
        document.getElementById('docxStatus').innerText = '수정본: 생성 완료';
      } catch (e) {
        document.getElementById('confirmNote').innerText = '수정본 생성 실패';
      }
    }

    async function confirmDraft() {
      const templateId = document.getElementById('btnConfirmDraft').dataset.templateId || '';
      if (!templateId) {
        document.getElementById('confirmNote').innerText = '추천 템플릿이 없어 초안 확정이 어려워요. (기준 템플릿이 필요)';
        return;
      }
      document.getElementById('confirmNote').innerText = '초안 생성을 시작했어요. (데모: 기본값으로 생성)';
      const payload = {
        template_id: templateId,
        entity: ctx.entity || '미상',
        contract_type: ctx.contract_type || '기타/미분류',
        party_a: (ctx.entity ? (ctx.entity + ' 주식회사') : '당사'),
        party_b: '상대방',
        purpose: ''
      };
      const res = await fetch('/api/draft/generate', { method:'POST', headers:{'Content-Type':'application/json; charset=utf-8'}, body: JSON.stringify(payload) });
      const data = await res.json();
      if (data.error) {
        document.getElementById('confirmNote').innerText = '초안 생성 실패: ' + data.error;
        return;
      }
      document.getElementById('confirmNote').innerText = '초안 생성이 완료되었어요. 상세 보기에서 결과를 확인할 수 있어요.';
      document.getElementById('detailDraft').innerText = JSON.stringify({ suggested: draftSuggest, generated: data }, null, 2);
    }

    // 검토가 끝난 세션을 기억해 둔다 — 화면이 새로 고쳐지거나 서버·앱이 다시 시작돼도(2026-12-21: 검토 직후 앱 자동 업데이트로
    // 데모 서버가 재시작되어 다운로드 전에 결과가 사라짐) 서버에 저장된 결과로 다시 열어 내려받을 수 있다.
    const _LAST_KEY = 'aouribot_last_review';
    function rememberLastReview() {
      try {
        if (!ctx.session_id) return;
        localStorage.setItem(_LAST_KEY, JSON.stringify({ session_id: ctx.session_id, entity: ctx.entity || '', contract_type: ctx.contract_type || '', filename: ctx.filename || '', at: Date.now() }));
      } catch (_) {}
    }
    let _lastDoc = null;
    async function checkLastReview() {
      let saved = null;
      try { saved = JSON.parse(localStorage.getItem(_LAST_KEY) || 'null'); } catch (_) {}
      if (!saved || !saved.session_id) return;
      try {
        const res = await fetch(`/api/question_sessions/${encodeURIComponent(saved.session_id)}`, { cache: 'no-store' });
        if (!res.ok) return;
        const doc = await res.json();
        const rr = doc && doc.review_result;
        if (!rr || !Array.isArray(rr.clause_results)) return;
        _lastDoc = { saved, doc };
        const when = saved.at ? new Date(saved.at).toLocaleString() : '';
        document.getElementById('restoreText').innerText = `마지막 검토: ${saved.entity || doc.entity || '-'} / ${saved.contract_type || doc.contract_type || '-'}${when ? ' (' + when + ')' : ''} `;
        document.getElementById('restoreBox').style.display = 'block';
      } catch (_) {}
    }
    function restoreLastReview() {
      if (!_lastDoc) return;
      const { saved, doc } = _lastDoc;
      const rr = doc.review_result;
      ctx = { entity: saved.entity || doc.entity || '', contract_type: saved.contract_type || doc.contract_type || '', text: '', filename: saved.filename || null, session_id: saved.session_id, review_focus: null };
      reviewResult = rr;
      revisionResult = {
        revision: { summary: { issue_clause_count: Number((rr.clause_meta || {}).issue_clause_count || 0) } },
        clause_results: rr.clause_results,
        meta: rr.clause_meta || null
      };
      analyzeState.fastDone = true;
      analyzeState.deepDone = true;
      analyzeState.active = false;
      showStage('stageResult');
      document.getElementById('resultTitle').innerText = '검토 결과(저장본에서 다시 열기)';
      buildResult();
    }
    checkLastReview();

    function goStart() {
      showStage('stageStart');
    }
    function goChat() {
      showStage('stageChat');
    }

    document.addEventListener('keydown', (e) => {
      if (document.getElementById('stageChat').className.includes('active')) {
        if (e.key === 'Enter' && !e.shiftKey) {
          e.preventDefault();
          submitAnswer();
        }
      }
    });
  </script>
</body>
</html>
"""

