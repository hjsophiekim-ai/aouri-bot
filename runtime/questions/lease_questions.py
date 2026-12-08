"""부동산 임대차계약의 사전질문 — AI 질문 계획이 없을 때 변호사가 먼저 묻는 것(2026-12-08).

실측: 임대차계약서에 광고매체 질문 11개가 나갔고, 그것을 막은 뒤에도 AI 가 없을 때는 일반 질문("검수·인수 합격 기준",
"대가(단가) 산정 근거")만 남았다. 임대차에는 검수도 단가도 없다. 임대차 검토에서 결론을 바꾸는 사실은 정해져 있다 —
계약서 문언만으로는 알 수 없고, 답에 따라 법률 판단이 달라지는 것만 묻는다. 계약서·담당자 설명에 이미 답이 있으면 묻지 않는다.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from runtime.questions.model import Question

LEASE_PREFIX = "Q-LEASE-"


@dataclass(frozen=True)
class _LQ:
    qid: str
    title: str
    why: str
    #: 담당자 설명에 이 말이 있으면 이미 답한 것으로 본다
    answered_in_user_text: re.Pattern[str] | None = None


LEASE_QUESTIONS: tuple[_LQ, ...] = (
    _LQ("use-permit",
        "임차한 공간에서 실제로 할 영업·행위는 무엇이고, 계약서의 사용 목적(용도)과 건물 용도·필요한 인허가(영업신고 등)가 그것과 맞나요?",
        "용도와 실제 영업이 다르면 용도 위반 해지 사유가 되고, 건축물 용도가 맞지 않으면 영업신고·인허가가 나지 않습니다."),
    _LQ("sublease-third-party",
        "공간 일부라도 다른 회사(운영 위탁사·입점 업체 등)가 운영하거나 그 회사 명의로 영업신고·사업자등록을 할 계획이 있나요? 임대인에게 알리고 동의를 받았나요?",
        # 담당자 설명으로 '답했다' 고 보지 않는다 — "직접 운영하지 않고" 처럼 부정문이 흔하다(2026-12-08 실측)
        "제3자 운영·명의 사용은 전대나 무단 양도로 다퉈질 수 있고, 임대인 동의 없이 하면 계약 해지 사유가 됩니다."),
    _LQ("handover",
        "목적물은 언제, 어떤 상태로 인도받나요? 기존 임차인 퇴거·시설 철거가 남아 있다면 누가 언제까지 끝내고, 늦어지면 누가 책임지나요?",
        "인도 지연·철거 범위 분쟁은 임대료 발생일·공사 일정·개점일을 모두 밀어냅니다. 서면 합의가 없으면 다툴 근거가 약합니다."),
    _LQ("fitout-restoration",
        "인테리어·간판(외벽 광고물 포함)·설비 증설 공사 계획이 있나요? 임대인 승인 범위와 계약 종료 시 원상복구 범위는 어떻게 정했나요?",
        "승인 없는 공사·간판은 해지·철거 사유가 되고, 원상복구 범위가 넓으면 종료 시 큰 비용이 듭니다. 외벽 광고물은 별도 허가가 필요할 수 있습니다."),
    _LQ("deposit-protection",
        "건물의 선순위 담보(근저당 등) 현황을 확인했나요? 보증금을 지킬 장치(확정일자·전세권·보증보험 등)를 둘 계획인가요?",
        "상가건물 임대차보호법 적용 여부는 환산보증금으로 정해지고, 선순위 담보가 크면 보증금을 돌려받지 못할 수 있습니다."),
    _LQ("term-exit",
        "계약기간 동안 계속 사용할 계획인가요? 사업 계획 변경으로 중도에 나갈 가능성이 있다면, 중도해지·갱신에 대해 원하는 조건이 있나요?",
        "중도해지권이 없으면 남은 기간 임대료를 모두 부담할 수 있습니다. 갱신·권리금 보호는 계약 조건과 법 적용 여부에 따라 달라집니다."),
    _LQ("rent-charges",
        "임대료 외에 관리비·공과금·보험료를 누가 부담하고, 임대료 인상 조건은 어떻게 협의되었나요?",
        "부대비용과 인상 조건은 실제 총비용을 좌우합니다. 계약서에 기준이 없으면 임대인의 일방 인상·부과를 다투기 어렵습니다.",
        re.compile(r"관리비[^.\n]{0,20}(?:포함|별도|없)")),
)


def build_lease_questions(*, user_text: str = "", max_questions: int = 7) -> list[Question]:
    """임대차 사전질문. 담당자 설명에 이미 답이 있는 것은 뺀다."""
    out: list[Question] = []
    for lq in LEASE_QUESTIONS:
        if lq.answered_in_user_text is not None and lq.answered_in_user_text.search(str(user_text or "")):
            continue
        out.append(Question(
            question_id=LEASE_PREFIX + lq.qid, title=lq.title, description=lq.why, answer_type="text", required=False,
            options=[], tags=["topic:lease", "reason_code:lease_fact"], related_rule_ids=[],
        ))
        if len(out) >= max_questions:
            break
    return out


__all__ = ["LEASE_PREFIX", "LEASE_QUESTIONS", "build_lease_questions"]
