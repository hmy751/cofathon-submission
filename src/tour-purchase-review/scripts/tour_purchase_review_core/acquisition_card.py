"""Human-facing shortlist rendering for a canonical MyRealTrip acquisition."""

from __future__ import annotations

from typing import Any

from .acquisition import build_canonical_acquisition


_MAX_CANDIDATES = 3
_MAX_OPTIONS_PER_CANDIDATE = 3


def _markdown_text(value: Any) -> str:
    """Keep MCP-returned text from changing the Markdown structure."""

    text = str(value).replace("\\", "\\\\").replace("\n", " ").replace("\r", " ")
    for character in ("`", "*", "_", "[", "]", "<", ">", "#", "|"):
        text = text.replace(character, f"\\{character}")
    return " ".join(text.split())


def _amount(value: int | float, currency: str) -> str:
    number = f"{value:,.2f}".rstrip("0").rstrip(".")
    if currency == "KRW":
        return f"{number}원"
    return f"{number} {currency}"


def _display_statement(item: dict[str, Any]) -> str | None:
    kind = item.get("kind")
    replacements = {
        "booking_confirmation_not_established": "날짜 옵션이 보여도 예약이 확정된 것은 아닙니다.",
        "actual_inventory_not_established": "조회된 구매 가능 수량은 결제 시점의 실제 잔여 좌석을 보장하지 않습니다.",
        "checkout_total_not_established": "옵션 단가와 일행 수 단순 계산은 결제 화면의 최종 금액이 아닙니다.",
        "reported_quantity_999_not_seat_guarantee": "조회 결과의 구매 가능 수량 999는 실제 잔여 좌석 수로 해석하지 않습니다.",
        "truncated_detail_content": "일부 상세 설명이 말줄임되어 포함·불포함과 취소 조건 원문을 다시 확인해야 합니다.",
        "requested_date_unavailable": "요청한 날짜를 이용할 수 없다고 표시됩니다.",
        "available_options_false": "요청한 날짜에 선택 가능한 옵션이 없다고 표시됩니다.",
        "option_list_empty": "요청한 날짜의 옵션 목록이 비어 있습니다.",
        "minimum_purchase_quantity_not_met": "일행 수가 일부 옵션의 최소 구매 수량보다 적습니다.",
    }
    if kind in replacements:
        return replacements[kind]
    statement = item.get("statement")
    if not statement:
        return None
    return str(statement).replace("option", "날짜 옵션").replace("checkout", "결제 화면")


def _statement_lines(items: list[dict[str, Any]], empty_message: str) -> list[str]:
    statements: list[str] = []
    seen: set[str] = set()
    for item in items:
        statement = _display_statement(item)
        if not statement or statement in seen:
            continue
        seen.add(statement)
        statements.append(statement)
    if not statements:
        return [f"- {empty_message}"]
    return [f"- {_markdown_text(statement)}" for statement in statements]


def _option_label(option: dict[str, Any]) -> str:
    parts: list[str] = []
    for selected in option["selected_units"]:
        unit_name = selected["unit_name"]
        item_name = selected["unit_item"]["name"]
        if unit_name == "옵션":
            parts.append(str(item_name))
        else:
            parts.append(f"{unit_name}: {item_name}")
    return " · ".join(parts) if parts else str(option["name"])


def _option_lines(candidate: dict[str, Any], requested_quantity: int) -> list[str]:
    if candidate["assessment"]["status"] != "reviewable":
        return ["- 현재 날짜와 일행 기준으로 추가 검토할 수 있는 옵션이 없습니다."]

    eligible = [
        option
        for option in candidate["options"]
        if option["selection_eligibility"]["meets_minimum_purchase_quantity"]
        and option["selection_eligibility"]["reported_quantity_is_nonzero"]
        and option["selection_eligibility"]["participant_category_match"] is not False
    ]
    eligible.sort(
        key=lambda option: (
            option["unit_price"]["currency"],
            option["unit_price"]["amount"],
            option["name"],
        )
    )
    if not eligible:
        return ["- 현재 일행 수로 최소 구매 수량을 충족하는 옵션이 없습니다."]

    lines: list[str] = []
    for option in eligible[:_MAX_OPTIONS_PER_CANDIDATE]:
        unit_price = option["unit_price"]
        estimated_amount = unit_price["amount"] * requested_quantity
        lines.append(
            "- "
            f"{_markdown_text(_option_label(option))}: "
            f"옵션 단가 {_amount(unit_price['amount'], unit_price['currency'])} · "
            f"{requested_quantity}명 단순 계산 "
            f"{_amount(estimated_amount, unit_price['currency'])} · "
            f"최소 구매 {option['minPurchaseQuantity']}개"
        )
    hidden_count = len(eligible) - _MAX_OPTIONS_PER_CANDIDATE
    if hidden_count > 0:
        lines.append(f"- 그 밖의 최소 구매 수량 충족 옵션 {hidden_count}개는 더 검토할 때 펼쳐봅니다.")
    return lines


def _limitation_lines(limitations: list[dict[str, Any]]) -> list[str]:
    lines: list[str] = []
    for limitation in limitations:
        kind = limitation.get("kind")
        if kind == "search_results_not_deeply_acquired":
            omitted_count = len(limitation.get("product_ids", []))
            lines.append(
                f"- 검색 결과 중 {omitted_count}개는 상세와 날짜 옵션을 모두 확인하지 못해 "
                "이 후보 목록에 넣지 않았습니다."
            )
        elif kind == "mcp_call_failure":
            lines.append("- 일부 상품 조회가 실패해 후보 범위가 좁아졌습니다.")
        elif limitation.get("statement"):
            lines.append(f"- {_markdown_text(limitation['statement'])}")
    return lines


def _candidate_lines(candidate: dict[str, Any], requested_quantity: int, index: int) -> list[str]:
    assessment = candidate["assessment"]
    starting_price = candidate["starting_price"]
    status = "추가 검토 가능" if assessment["status"] == "reviewable" else "명시적 충돌 있음"
    date_status = (
        f"{candidate['requested_date']}에 옵션이 조회됨 · **예약 확정 아님**"
        if assessment["status"] == "reviewable"
        else f"{candidate['requested_date']}에 추가 검토 가능한 옵션을 확인하지 못함"
    )
    title = _markdown_text(candidate["title"])
    lines = [
        f"## 후보 {index}. [{title}]({candidate['canonical_url']})",
        "",
        f"- 현재 상태: **{status}**",
        f"- 지정 날짜: {date_status}",
        "- 검색 화면 시작가: "
        f"{_amount(starting_price['amount'], starting_price['currency'])}부터 "
        "(날짜·옵션·일행 조건이 반영된 가격으로 보지 않음)",
        "",
        f"### {candidate['requested_date']} 조회 옵션",
        "",
        *_option_lines(candidate, requested_quantity),
    ]
    if assessment["status"] == "reviewable":
        lines.extend(
            [
                "",
                "> 옵션 단가 × 일행 수는 비교를 위한 단순 계산이며, 할인·수수료·재고를 반영한 결제 총액이 아닙니다.",
            ]
        )
    lines.extend(
        [
            "",
            "### 확인됨",
            "",
            *_statement_lines(assessment["confirmed"], "현재 응답에서 새로 확인된 조건이 없습니다."),
            "",
            "### 명시적 충돌",
            "",
            *_statement_lines(assessment["explicit_conflicts"], "현재 응답에서 명시된 충돌이 없습니다."),
            "",
            "### 결제 전 확인 필요",
            "",
            *_statement_lines(assessment["needs_check"], "추가 확인 항목이 없습니다."),
            "",
            "### 이 후보에서 할 수 있는 선택",
            "",
        ]
    )
    if assessment["status"] == "reviewable":
        lines.extend(
            [
                "- **더 검토**: 조건과 판매자 확인 질문 검토로 이어가기",
                "- **보류**: 지금 결정하지 않고 후보로 남기기",
                "- **제외**: 이 후보를 더 이상 검토하지 않기",
            ]
        )
    else:
        lines.extend(
            [
                "- **제외**: 현재 날짜·일행 기준 후보에서 빼기",
                "- **조건 바꿔 다시 찾기**: 날짜나 일행 조건이 달라질 때 새로 조회하기",
            ]
        )
    return lines


def render_candidate_shortlist(value: Any) -> str:
    """Render at most three replayed candidates without exposing audit identifiers."""

    bundle = build_canonical_acquisition(value)
    request = bundle["canonical_request"]
    candidates = sorted(
        bundle["candidates"],
        key=lambda candidate: 0 if candidate["assessment"]["status"] == "reviewable" else 1,
    )[:_MAX_CANDIDATES]
    reviewable_count = sum(
        candidate["assessment"]["status"] == "reviewable"
        for candidate in candidates
    )

    lines = [
        "# 날짜 기준 후보 판정",
        "",
        f"- 요청 기준: {request['requested_date']} · {request['requested_quantity']}명",
        "- 판정 기준: 상품 상세와 지정 날짜 조회 응답을 함께 확인한 결과를 최대 3개 표시",
        "- 이 목록은 결제 가능 상품 확정이 아니라, 다음 검토 대상을 좁힌 결과입니다.",
    ]

    if not candidates:
        lines.extend(
            [
                "",
                "## 지금 할 일",
                "",
                "- 현재 기준으로 추가 검토할 후보가 없습니다. 날짜나 검색 조건을 바꿔 다시 찾아보세요.",
            ]
        )
    elif reviewable_count:
        lines.extend(
            [
                "",
                "## 지금 할 일",
                "",
                "- **추가 검토 가능** 후보는 더 검토·보류·제외하고, **명시적 충돌 있음** 결과는 제외하거나 조건을 바꿔 다시 찾으세요.",
            ]
        )
        for index, candidate in enumerate(candidates, start=1):
            lines.extend(["", *_candidate_lines(candidate, request["requested_quantity"], index)])
    else:
        lines.extend(
            [
                "",
                "## 지금 할 일",
                "",
                "- 현재 날짜·일행 기준으로 추가 검토 가능한 후보가 없습니다. 아래 충돌을 확인하고 제외하거나 조건을 바꿔 다시 찾으세요.",
            ]
        )
        for index, candidate in enumerate(candidates, start=1):
            lines.extend(["", *_candidate_lines(candidate, request["requested_quantity"], index)])

    scope_limitations = _limitation_lines(bundle["limitations"])
    if scope_limitations:
        lines.extend(["", "## 조회 범위의 한계", "", *scope_limitations])
    if bundle.get("fixture_notice"):
        lines.extend(
            [
                "",
                "> 이 결과는 구현 검증용 통제 입력으로 만든 기록입니다. 실제 여행자의 선택이나 판매자의 답변으로 보지 않습니다.",
            ]
        )
    return "\n".join(lines) + "\n"


__all__ = ["render_candidate_shortlist"]
