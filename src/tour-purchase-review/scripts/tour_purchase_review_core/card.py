"""Human-readable decision card derived only from validated review state."""

from __future__ import annotations

from typing import Any

from .contract import validate_state


ACTION_LABELS = {
    "buy": "구매 검토 가능",
    "hold": "보류",
    "consider_another_product": "다른 상품 검토",
    "reevaluate": "전체 조건을 다시 계산",
}
STATUS_LABELS = {
    "satisfied": "충족",
    "unsatisfied": "불충족",
    "needs_seller": "판매자 확인 필요",
    "needs_other_authority": "다른 공식 주체 확인 필요",
    "indeterminate": "판단 불가",
    "conflict": "답변 충돌",
}
SOURCE_LABELS = {
    "traveler_input": "여행자 조건",
    "product_snapshot": "상품 정보",
    "traveler_input_and_product_snapshot": "여행자 조건과 상품 정보",
    "official_source": "공식 자료",
    "seller_reply": "판매자 답변",
    "seller_reply_fixture": "판매자 답변 fixture",
    "myrealtrip_mcp_detail": "MyRealTrip 상품 상세",
}


def _display_text(value: str, state: dict[str, Any]) -> str:
    """Keep persisted audit identifiers out of the default user-facing card."""

    participant_ids = state["scope"]["participant_ids"]
    participant_labels = (
        ["여행자"]
        if len(participant_ids) == 1
        else [f"일행 {index}" for index in range(1, len(participant_ids) + 1)]
    )
    replacements = [
        (participant_id, participant_labels[index])
        for index, participant_id in enumerate(participant_ids)
    ]
    replacements.extend(
        (
            (state["review_id"], "이 검토"),
            (state["scope"]["product_id"], "이 상품"),
            *((question["question_id"], "판매자 질문") for question in state["questions"]),
            *((reply["reply_id"], "판매자 답변") for reply in state["replies"]),
            *(
                (claim["claim_id"], "판매자 답변 내용")
                for reply in state["replies"]
                for claim in reply["raw_reply"]["claims"]
            ),
        )
    )
    rendered = value.replace(f" ({state['scope']['product_id']})", "")
    rendered = rendered.replace(f" ({', '.join(participant_ids)})", "")
    for identifier, label in sorted(replacements, key=lambda item: len(item[0]), reverse=True):
        rendered = rendered.replace(identifier, label)
    return rendered


def _markdown_link_label(value: str) -> str:
    return value.replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")


def _condition_map(state: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {condition["condition_id"]: condition for condition in state["conditions"]}


def _decision_reason(state: dict[str, Any]) -> str:
    decision = state["decision"]
    conditions = _condition_map(state)
    if decision["unsatisfied_condition_ids"]:
        names = ", ".join(
            conditions[condition_id]["statement"]
            for condition_id in decision["unsatisfied_condition_ids"]
        )
        return _display_text(f"결제에 중요한 조건이 충족되지 않았습니다: {names}", state)
    if decision["pending_user_definition_condition_ids"]:
        names = ", ".join(
            conditions[condition_id]["statement"]
            for condition_id in decision["pending_user_definition_condition_ids"]
        )
        return _display_text(
            "AI가 해석한 수치나 운영 기준을 아직 사용하지 않습니다. "
            f"다음 정성적 원문에서 사용자가 확인 기준을 정해야 합니다: {names}",
            state,
        )
    if decision["conflict_condition_ids"]:
        names = ", ".join(
            conditions[condition_id]["statement"]
            for condition_id in decision["conflict_condition_ids"]
        )
        return _display_text(f"같은 조건에 충돌하는 답변이 남아 있습니다: {names}", state)
    if decision["unresolved_condition_ids"]:
        names = ", ".join(
            conditions[condition_id]["statement"]
            for condition_id in decision["unresolved_condition_ids"]
        )
        return _display_text(f"결제 전에 닫아야 할 조건이 남아 있습니다: {names}", state)
    return "사용자가 확인한 결제 중요 조건이 현재 근거 범위에서 모두 충족됐습니다."


def _next_action_lines(state: dict[str, Any]) -> list[str]:
    phase = state["phase"]
    decision = state["decision"]
    if phase == "derived_condition_approval_pending":
        return [
            "- AI가 정리한 확인 기준을 그대로 쓸지, 고칠지, 제외할지 먼저 정하세요."
        ]
    if phase == "question_approval_pending":
        return ["- 판매자에게 보낼 질문을 확인하고 승인·수정·제외하세요."]
    if phase == "awaiting_seller_reply":
        return [
            "- 승인한 질문을 판매자에게 보내고, 받은 답변을 이 검토에 붙여넣으세요."
        ]

    action = decision["action"]
    if action == "consider_another_product":
        return [
            "- 이 상품은 결제에 중요한 조건과 맞지 않으므로 후보 목록으로 돌아가 다른 상품을 검토하세요."
        ]
    if action == "buy":
        return [
            "- 날짜·인원·선택 옵션과 결제 화면의 최신 재고·최종 금액을 다시 확인한 뒤 구매 여부를 결정하세요."
        ]

    if _questions_needing_seller(state):
        return [
            "- 아직 닫히지 않은 판매자 질문에 답을 받아 이 검토에 이어 붙이세요."
        ]
    if decision["conflict_condition_ids"]:
        return [
            "- 서로 충돌하는 판매자 답변이 어느 날짜·인원·옵션에 적용되는지 다시 확인하세요."
        ]
    if any(
        condition["current_status"] == "needs_other_authority"
        for condition in state["conditions"]
    ):
        return ["- 판매자가 아닌 공식 주체의 확인이 필요한 조건부터 확인하세요."]
    return ["- 남은 미확정을 확인할 방법을 정한 뒤 이 상품을 계속 검토할지 결정하세요."]


def _evidence_lines(state: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    for condition in state["conditions"]:
        if condition["confirmation"]["status"] not in {"not_required", "confirmed"}:
            continue
        for evidence in condition.get("evidence", []):
            status = STATUS_LABELS.get(condition["current_status"], condition["current_status"])
            source = SOURCE_LABELS.get(evidence["source_kind"], "검토 근거")
            lines.append(
                _display_text(
                    f"- **{condition['statement']}** — {status}. "
                    f"{evidence['statement']} "
                    f"(출처: {source})",
                    state,
                )
            )
    conditions = _condition_map(state)
    for reply in state["replies"]:
        claims = reply["raw_reply"]["claims"]
        for audit in reply["claim_audit"]:
            if not audit["accepted"] or audit["claim_status"] not in {
                "satisfied",
                "unsatisfied",
            }:
                continue
            claim = claims[audit["claim_index"]]
            condition = conditions[audit["condition_id"]]
            status = STATUS_LABELS[audit["claim_status"]]
            lines.append(
                _display_text(
                    f"- **{condition['statement']}** — 판매자 답변상 {status}. "
                    f"{claim['statement']} (답변 받은 시각: {reply['received_at']})",
                    state,
                )
            )
    return lines or ["- 현재 확정 근거로 닫힌 조건이 없습니다."]


def _remaining_lines(state: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    for condition in state["conditions"]:
        confirmation = condition["confirmation"]["status"]
        if confirmation == "pending":
            lines.append(
                _display_text(f"- 사용자 확인 대기: {condition['statement']}", state)
            )
        elif confirmation == "rejected":
            lines.append(
                _display_text(
                    f"- 검토에서 제외한 AI 도출 조건: {condition['statement']} "
                    f"(이유: {condition['confirmation']['reason']})",
                    state,
                )
            )
        elif condition["current_status"] in {
            "needs_seller",
            "needs_other_authority",
            "indeterminate",
            "conflict",
        }:
            status = STATUS_LABELS[condition["current_status"]]
            missing = condition.get("missing_evidence")
            detail = f" — {missing['reason']}" if missing else ""
            lines.append(
                _display_text(f"- {status}: {condition['statement']}{detail}", state)
            )

    for reply in state["replies"]:
        for audit in reply["claim_audit"]:
            if not audit["accepted"]:
                reasons = ", ".join(audit["rejection_reasons"])
                lines.append(
                    f"- 적용하지 않은 판매자 답변 일부: {reasons}"
                )
    return lines or ["- 현재 저장된 조건 범위에서 남은 미확정이 없습니다."]


def _questions_needing_seller(state: dict[str, Any]) -> list[dict[str, Any]]:
    conditions = _condition_map(state)
    return [
        question
        for question in state["questions"]
        if question["approval"]["status"] == "active"
        and conditions[question["condition_id"]]["current_status"]
        in {"needs_seller", "conflict"}
    ]


def _question_drafts_needing_approval(state: dict[str, Any]) -> list[dict[str, Any]]:
    conditions = _condition_map(state)
    return [
        question
        for question in state["questions"]
        if question["approval"]["status"] == "pending"
        and conditions[question["condition_id"]]["current_status"]
        in {"needs_seller", "conflict"}
    ]


def _question_lines(state: dict[str, Any]) -> list[str]:
    pending = _questions_needing_seller(state)
    if pending:
        lines: list[str] = []
        for index, question in enumerate(pending, start=1):
            lines.append(f"{index}.")
            lines.extend(
                f"   > {_display_text(message_line, state)}"
                for message_line in question["approval"]["seller_message"].splitlines()
            )
        return lines

    drafts = _question_drafts_needing_approval(state)
    if drafts and state["question_approval"]["status"] == "pending":
        lines = ["아래는 아직 전송되지 않은 질문 초안입니다.", ""]
        for index, question in enumerate(drafts, start=1):
            lines.extend(
                [
                    f"{index}.",
                    f"   > {_display_text(question['reviewed_text'], state)}",
                ]
            )
        return lines

    if state["derived_condition_approval"]["status"] == "pending":
        return ["AI 도출 조건 확인 전이라 판매자에게 보낼 질문이 아직 없습니다."]
    if state["replies"]:
        return ["현재 답변으로 닫히지 않은 판매자 질문이 없습니다."]
    return ["사용자가 활성화한 판매자 질문이 없습니다."]


def _branch_lines(state: dict[str, Any]) -> list[str]:
    pending = _questions_needing_seller(state)
    preview = False
    if not pending and state["question_approval"]["status"] == "pending":
        pending = _question_drafts_needing_approval(state)
        preview = bool(pending)
    if not pending:
        if state["replies"]:
            return ["- 현재 답변으로 닫히지 않은 질문이 없어 추가 분기가 없습니다."]
        return ["- 활성 질문이 생기면 답변별 다음 판단을 표시합니다."]

    branch_labels = {
        "satisfied": "조건을 충족한다고 답함",
        "unsatisfied": "조건을 충족하지 못한다고 답함",
        "unresolved": "부분 답변·무응답·불명확 답변",
    }
    lines: list[str] = []
    for question in pending:
        question_text = (
            question["reviewed_text"]
            if preview
            else question["approval"]["approved_text"]
        )
        lines.append(
            f"- **{_display_text(question_text, state)}**"
        )
        for branch_name in ("satisfied", "unsatisfied", "unresolved"):
            branch = question["conditional_branches"][branch_name]
            decision = ACTION_LABELS.get(branch["decision"], branch["decision"])
            lines.append(f"  - {branch_labels[branch_name]} → {decision}")
    return lines


def _reply_change_lines(state: dict[str, Any]) -> list[str]:
    event = next(
        (
            item
            for item in reversed(state["history"])
            if item["event_type"] == "seller_reply_applied"
        ),
        None,
    )
    if event is None:
        return ["- 아직 적용된 판매자 답변이 없습니다."]

    conditions = _condition_map(state)
    before = ACTION_LABELS[event["decision_before"]["action"]]
    after = ACTION_LABELS[event["decision_after"]["action"]]
    lines = [f"- 판매자 답변 적용: **{before} → {after}**"]
    if event["condition_changes"]:
        for change in event["condition_changes"]:
            statement = conditions[change["condition_id"]]["statement"]
            before_status = STATUS_LABELS.get(change["before"], change["before"])
            after_status = STATUS_LABELS.get(change["after"], change["after"])
            lines.append(
                f"- {_display_text(statement, state)}: {before_status} → {after_status}"
            )
    else:
        lines.append("- 조건 상태 변화 없음")
    accepted = sum(1 for audit in event["claim_audit"] if audit["accepted"])
    rejected = len(event["claim_audit"]) - accepted
    lines.append(f"- 판매자 답변 반영 결과: 수용 {accepted}개, 거부 {rejected}개")
    return lines


def render_decision_card(value: Any) -> str:
    state = validate_state(value)
    scope = state["scope"]
    action = ACTION_LABELS[state["decision"]["action"]]
    title = _display_text(state["product_snapshot"]["title"], state)
    source_url = state["product_snapshot"]["snapshot"].get("source_url")
    product = f"[{_markdown_link_label(title)}]({source_url})" if source_url else title
    selected_option = _display_text(scope["option"], state)
    lines = [
        "# 이 투어, 결제 전에 여기까지 확인됐어요",
        "",
        f"- 상품: {product}",
        (
            f"- 검토 기준: {scope['date']} · {len(scope['participant_ids'])}명 · "
            f"선택 옵션: {selected_option}"
        ),
        "",
        "## 지금 할 일",
        "",
        *_next_action_lines(state),
        "",
        "## 현재 판단",
        "",
        f"**{action}** — 최종 선택은 사용자가 확인해야 합니다.",
        "",
        "## 판단 이유",
        "",
        _decision_reason(state),
        "",
        "## 확인된 근거",
        "",
        *_evidence_lines(state),
        "",
        "## 남은 미확정",
        "",
        *_remaining_lines(state),
        "",
        "## 판매자에게 보낼 질문",
        "",
        *_question_lines(state),
        "",
        "## 답변별 다음 판단",
        "",
        *_branch_lines(state),
        "",
        "## 판매자 답변 적용 전후",
        "",
        *_reply_change_lines(state),
        "",
        "## 현재 한계",
        "",
        "- 이 판단은 위 상품·날짜·인원·옵션 범위에만 적용됩니다.",
        "- 구매 검토 가능은 재고, 예약 확정, 결제 성공, 판매자 이행과 현장 품질을 보장하지 않습니다.",
        "- 판매자 답변은 명시된 범위와 활성 질문에 맞는 내용만 조건에 반영합니다.",
        "- 내부 기록 검증은 저장 뒤 변경을 탐지하지만 외부 원문의 진위를 인증하지 않습니다.",
    ]
    if "fixture_notice" in state:
        lines.append(f"- fixture 한계: {_display_text(state['fixture_notice'], state)}")
    return "\n".join(lines) + "\n"
