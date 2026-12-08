"""담당자가 **직접 쓴 말**만 돌려준다 — 질문 문구는 사용자 설명이 아니다(2026-12-08).

사전질문에 답하면 `storage._merge_review_focus_with_answers` 가 검토 요청문 뒤에
"[사용자 확인 답변]\\n- 질문 문구: 답" 블록을 붙인다(AI 심층 검토가 답의 뜻을 알게 하려는 것). 그런데 키워드로 계약 성격·
쟁점을 정하는 모델(광고 거래모델·건설 지위·비밀유지·요청 쟁점 추출)도 이 합친 글을 "담당자 설명" 으로 읽었다.
실측: 임대차계약에 잘못 나간 광고 질문의 문구("송출 실적", "광고기간", "매체 위치", "위약금이나 할인 반환")가 담당자가
"아니라고" 라고 답한 뒤에도 설명으로 되읽혀, 광고계약 판정을 더 굳히고 개인정보·위약금 쟁점을 지어냈다.

키워드 모델은 이 함수를 거친 글만 읽는다: 원래 요청문 + 답의 값(질문 문구는 뺀다).
"""
from __future__ import annotations

import re

QA_MARKER = "[사용자 확인 답변]"
_RX_QA_LINE = re.compile(r"^\s*-\s+(?P<q>.+?[?？])\s*[:：]\s*(?P<a>.*)$")


def user_own_words(review_focus: str | None) -> str:
    """검토 요청문에서 질문 문구를 걷어 낸 글 — 담당자가 쓴 요청과 답만."""
    s = str(review_focus or "")
    i = s.find(QA_MARKER)
    if i < 0:
        return s
    base, block = s[:i].rstrip(), s[i + len(QA_MARKER):]
    answers: list[str] = []
    for line in block.splitlines():
        if not line.strip():
            continue
        m = _RX_QA_LINE.match(line)
        if m:
            a = m.group("a").strip()
        elif line.lstrip().startswith("- ") and ": " in line:
            a = line.split(": ", 1)[1].strip()   # 물음표 없는 질문 문구 — 첫 ': ' 뒤가 답
        else:
            continue   # 형식을 알 수 없는 줄은 질문 문구일 수 있어 읽지 않는다
        if a:
            answers.append(a)
    return "\n".join(x for x in (base, "\n".join(answers)) if x.strip())


__all__ = ["QA_MARKER", "user_own_words"]
