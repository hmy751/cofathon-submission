"""Validation helpers for the persisted review contract.

The module validates structure and provenance boundaries only. It deliberately
does not infer conditions or interpret seller language; those semantic steps
belong to the caller that prepares the JSON inputs.
"""

from __future__ import annotations

import copy
import json
from hashlib import sha256
from typing import Any


SCHEMA_VERSION = "1.1"
INITIAL_CONDITION_STATUSES = {
    "satisfied",
    "unsatisfied",
    "needs_seller",
    "needs_other_authority",
    "indeterminate",
}
CONDITION_STATUSES = INITIAL_CONDITION_STATUSES | {"conflict"}
CLAIM_STATUSES = {"satisfied", "unsatisfied", "unresolved"}
AUTHORITIES = {"seller", "product_snapshot", "official_source", "field_quality", "unknown"}
REPLY_SOURCE_KINDS = {"seller_reply", "seller_reply_fixture"}


def build_decision(conditions: list[dict[str, Any]]) -> dict[str, Any]:
    rejected = [
        condition["condition_id"]
        for condition in conditions
        if condition["confirmation"]["status"] == "rejected"
    ]
    pending_user_definition = [
        condition["condition_id"]
        for condition in conditions
        if condition["confirmation"]["status"] == "pending"
    ]
    active = [
        condition
        for condition in conditions
        if condition["confirmation"]["status"] in {"not_required", "confirmed"}
    ]
    critical = [condition for condition in active if condition["purchase_critical"]]
    noncritical = [
        condition["condition_id"]
        for condition in active
        if not condition["purchase_critical"]
    ]
    unsatisfied = [
        condition["condition_id"]
        for condition in critical
        if condition["current_status"] == "unsatisfied"
    ]
    conflicts = [
        condition["condition_id"]
        for condition in critical
        if condition["current_status"] == "conflict"
    ]
    unresolved_statuses = {"needs_seller", "needs_other_authority", "indeterminate"}
    unresolved = [
        condition["condition_id"]
        for condition in critical
        if condition["current_status"] in unresolved_statuses
    ]
    if unsatisfied:
        action = "consider_another_product"
        reason = "one_or_more_conditions_unsatisfied"
    elif pending_user_definition or conflicts or unresolved:
        action = "hold"
        reason = "confirmation_conflict_or_unresolved_conditions_remain"
    else:
        action = "buy"
        reason = "all_conditions_satisfied"
    return {
        "action": action,
        "requires_human_confirmation": True,
        "reason": reason,
        "pending_user_definition_condition_ids": pending_user_definition,
        "unsatisfied_condition_ids": unsatisfied,
        "conflict_condition_ids": conflicts,
        "unresolved_condition_ids": unresolved,
        "noncritical_condition_ids": noncritical,
        "rejected_condition_ids": rejected,
    }


class ReviewError(Exception):
    """A user-facing deterministic review error."""

    def __init__(self, code: str, message: str, path: str | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.path = path

    def as_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {"code": self.code, "message": self.message}
        if self.path is not None:
            result["path"] = self.path
        return result


class ContractError(ReviewError):
    """Raised when JSON does not satisfy the state contract."""

    def __init__(self, message: str, path: str = "$", code: str = "VALIDATION_ERROR"):
        super().__init__(code, message, path)


def canonical_digest(value: Any) -> str:
    encoded = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return sha256(encoded).hexdigest()


def _dict(value: Any, path: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ContractError("must be an object", path)
    return value


def _list(value: Any, path: str) -> list[Any]:
    if not isinstance(value, list):
        raise ContractError("must be an array", path)
    return value


def _string(value: Any, path: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ContractError("must be a non-empty string", path)
    return value


def _bool(value: Any, path: str) -> bool:
    if not isinstance(value, bool):
        raise ContractError("must be a boolean", path)
    return value


def _require_schema_version(value: Any, path: str) -> None:
    if value == SCHEMA_VERSION:
        return
    raise ContractError(
        f"unsupported schema_version {value!r}; expected {SCHEMA_VERSION!r}. "
        "tour-purchase-review 0.2.x does not migrate schema 1.0 payloads or "
        "persisted states; use a compatible 0.1.x source to read the original "
        "state or create a new schema 1.1 review",
        path,
        code="UNSUPPORTED_SCHEMA_VERSION",
    )


def _unique_ids(items: list[Any], id_key: str, path: str) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for index, raw in enumerate(items):
        item = _dict(raw, f"{path}[{index}]")
        item_id = _string(item.get(id_key), f"{path}[{index}].{id_key}")
        if item_id in result:
            raise ContractError(f"duplicate {id_key}: {item_id}", f"{path}[{index}].{id_key}")
        result[item_id] = item
    return result


def normalized_scope(value: Any, path: str = "$.scope") -> dict[str, Any]:
    scope = _dict(value, path)
    participant_ids = _list(scope.get("participant_ids"), f"{path}.participant_ids")
    normalized_participants: list[str] = []
    for index, participant_id in enumerate(participant_ids):
        normalized_participants.append(
            _string(participant_id, f"{path}.participant_ids[{index}]")
        )
    if not normalized_participants:
        raise ContractError("must contain at least one participant", f"{path}.participant_ids")
    if len(set(normalized_participants)) != len(normalized_participants):
        raise ContractError("participant_ids must be unique", f"{path}.participant_ids")
    return {
        "product_id": _string(scope.get("product_id"), f"{path}.product_id"),
        "date": _string(scope.get("date"), f"{path}.date"),
        "participant_ids": normalized_participants,
        "option": _string(scope.get("option"), f"{path}.option"),
    }


def scopes_equal(left: Any, right: Any) -> bool:
    try:
        return normalized_scope(left) == normalized_scope(right)
    except ContractError:
        return False


def build_claim_audit(
    reply: dict[str, Any],
    review_scope: dict[str, Any],
    active_by_condition: dict[str, str],
) -> list[dict[str, Any]]:
    """Derive the only valid audit for a reply and the current active questions."""

    reply_scope_ok = scopes_equal(reply.get("scope"), review_scope)
    audits: list[dict[str, Any]] = []
    seen_claim_ids: set[str] = set()
    for index, raw_claim in enumerate(reply["claims"]):
        reasons: list[str] = []
        if not isinstance(raw_claim, dict):
            claim: dict[str, Any] = {}
            reasons.append("claim_must_be_object")
        else:
            claim = raw_claim
        claim_id = claim.get("claim_id")
        if not isinstance(claim_id, str) or not claim_id.strip():
            reasons.append("missing_claim_id")
            audit_claim_id = f"claim-index-{index}"
        else:
            audit_claim_id = claim_id
            if claim_id in seen_claim_ids:
                reasons.append("duplicate_claim_id")
            seen_claim_ids.add(claim_id)
        if not reply_scope_ok:
            reasons.append("reply_scope_mismatch_or_missing")
        if not scopes_equal(claim.get("scope"), review_scope):
            reasons.append("claim_scope_mismatch_or_missing")
        condition_id = claim.get("condition_id")
        if not isinstance(condition_id, str) or condition_id not in active_by_condition:
            reasons.append("condition_not_covered_by_active_question")
        claim_status = claim.get("status")
        if claim_status not in CLAIM_STATUSES:
            reasons.append("invalid_claim_status")
        statement = claim.get("statement")
        if not isinstance(statement, str) or not statement.strip():
            reasons.append("missing_claim_statement")
        audits.append(
            {
                "claim_index": index,
                "claim_id": audit_claim_id,
                "condition_id": condition_id if isinstance(condition_id, str) else None,
                "question_id": active_by_condition.get(condition_id),
                "claim_status": claim_status if claim_status in CLAIM_STATUSES else None,
                "accepted": not reasons,
                "rejection_reasons": reasons,
            }
        )
    return audits


def conditions_after_replies(
    confirmed_conditions: list[dict[str, Any]],
    reply_records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Rebuild current condition statuses from confirmed conditions and accepted claims."""

    accepted_by_condition: dict[str, set[str]] = {}
    for reply in reply_records:
        for audit in reply["claim_audit"]:
            if audit["accepted"]:
                accepted_by_condition.setdefault(audit["condition_id"], set()).add(
                    audit["claim_status"]
                )
    conditions = copy.deepcopy(confirmed_conditions)
    for condition in conditions:
        if condition["confirmation"]["status"] not in {"not_required", "confirmed"}:
            continue
        statuses = accepted_by_condition.get(condition["condition_id"], set())
        decisive = statuses & {"satisfied", "unsatisfied"}
        if decisive == {"satisfied", "unsatisfied"}:
            condition["current_status"] = "conflict"
        elif "unsatisfied" in decisive:
            condition["current_status"] = "unsatisfied"
        elif "satisfied" in decisive:
            condition["current_status"] = "satisfied"
        else:
            condition["current_status"] = condition["initial_status"]
    return conditions


def derived_condition_ids(review_input: dict[str, Any]) -> list[str]:
    return [
        condition["condition_id"]
        for condition in review_input["conditions"]
        if condition["origin"]["kind"] == "desired_experience"
        and "derived_operating_condition" in condition["origin"]
    ]


def _neutralize_unconfirmed_derived_condition(condition: dict[str, Any]) -> None:
    """Remove proposal-only evidence and status meaning from the current projection."""

    condition.pop("evidence", None)
    condition.pop("missing_evidence", None)
    condition["authority"] = "unknown"
    condition["initial_status"] = "indeterminate"
    condition["current_status"] = "indeterminate"


def conditions_after_confirmation(
    review_input: dict[str, Any],
    raw_approval: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    """Project explicit user confirmation onto AI-derived conditions."""

    decisions = {
        decision["condition_id"]: decision
        for decision in raw_approval["decisions"]
    } if raw_approval is not None else {}
    desired_by_id = {
        desired["desired_experience_id"]: desired
        for desired in review_input["desired_experiences"]
    }
    projected = copy.deepcopy(review_input["conditions"])
    for condition in projected:
        if (
            condition["origin"]["kind"] == "personal_condition"
            or "direct_requirement" in condition["origin"]
        ):
            condition["confirmation"] = {
                "status": "not_required",
                "action": None,
                "approved_statement": condition["statement"],
                "reason": None,
            }
            continue

        decision = decisions.get(condition["condition_id"])
        source_id = condition["origin"]["source_id"]
        qualitative_statement = desired_by_id[source_id]["statement"]
        original_origin = copy.deepcopy(condition["origin"])
        audit_ref = f"review_input.conditions[{condition['condition_id']}]"
        if decision is None:
            condition["statement"] = qualitative_statement
            condition["purchase_critical"] = False
            _neutralize_unconfirmed_derived_condition(condition)
            condition["origin"] = {
                "kind": "desired_experience",
                "source_id": source_id,
                "user_statement": qualitative_statement,
                "ai_proposal_audit_ref": audit_ref,
            }
            condition["confirmation"] = {
                "status": "pending",
                "action": None,
                "approved_statement": None,
                "reason": "정성적 사용자 원문에서 확인 기준을 사용자가 정해야 한다.",
                "provenance": None,
            }
            continue

        approval_provenance = {
            "kind": "user_condition_approval",
            "approval_id": raw_approval["approval_id"],
            "recorded_at": raw_approval["recorded_at"],
            "action": decision["action"],
            "original_ai_proposal_ref": audit_ref,
        }
        if decision["action"] == "approve":
            approved_statement = condition["statement"]
            original_origin["derived_operating_condition"]["statement"] = approved_statement
            original_origin["approval_provenance"] = copy.deepcopy(approval_provenance)
            condition["origin"] = original_origin
            condition["confirmation"] = {
                "status": "confirmed",
                "action": "approve",
                "approved_statement": approved_statement,
                "reason": None,
                "provenance": copy.deepcopy(approval_provenance),
            }
        elif decision["action"] == "revise":
            condition["statement"] = decision["revised_statement"]
            original_origin["derived_operating_condition"]["statement"] = decision[
                "revised_statement"
            ]
            original_origin["approval_provenance"] = copy.deepcopy(approval_provenance)
            condition["origin"] = original_origin
            condition["confirmation"] = {
                "status": "confirmed",
                "action": "revise",
                "approved_statement": decision["revised_statement"],
                "reason": "사용자가 조건과 대응 질문을 수정해 승인했다.",
                "provenance": copy.deepcopy(approval_provenance),
            }
        else:
            condition["statement"] = qualitative_statement
            condition["purchase_critical"] = False
            _neutralize_unconfirmed_derived_condition(condition)
            condition["origin"] = {
                "kind": "desired_experience",
                "source_id": source_id,
                "user_statement": qualitative_statement,
                "rejected_ai_proposal_audit_ref": audit_ref,
                "approval_provenance": copy.deepcopy(approval_provenance),
            }
            condition["confirmation"] = {
                "status": "rejected",
                "action": "reject",
                "approved_statement": None,
                "reason": decision["reason"],
                "provenance": copy.deepcopy(approval_provenance),
            }
    return projected


def _legacy_unneutralized_conditions_after_confirmation(
    review_input: dict[str, Any],
    raw_approval: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    """Rebuild the exact pre-neutralization schema 1.1 projection for reload only."""

    projected = conditions_after_confirmation(review_input, raw_approval)
    original_by_id = {
        condition["condition_id"]: condition
        for condition in review_input["conditions"]
    }
    for condition in projected:
        if condition["confirmation"]["status"] not in {"pending", "rejected"}:
            continue
        original = original_by_id[condition["condition_id"]]
        for field in (
            "authority",
            "initial_status",
            "current_status",
            "evidence",
            "missing_evidence",
        ):
            if field in original:
                condition[field] = copy.deepcopy(original[field])
            else:
                condition.pop(field, None)
    return projected


def build_question_context(
    scope: dict[str, Any],
    product_snapshot: dict[str, Any],
) -> dict[str, Any]:
    return {
        "product_id": scope["product_id"],
        "product_title": product_snapshot["title"],
        "date": scope["date"],
        "participant_count": len(scope["participant_ids"]),
        "participant_ids": copy.deepcopy(scope["participant_ids"]),
        "option": scope["option"],
    }


def compose_seller_message(context: dict[str, Any], question_text: str) -> str:
    return (
        f"[상품: {context['product_title']} / "
        f"날짜: {context['date']} / "
        f"인원: {context['participant_count']}명 / "
        f"옵션: {context['option']}]\n{question_text}"
    )


def questions_after_confirmation(
    review_input: dict[str, Any],
    raw_approval: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    conditions = conditions_after_confirmation(review_input, raw_approval)
    conditions_by_id = {condition["condition_id"]: condition for condition in conditions}
    decisions = {
        decision["condition_id"]: decision
        for decision in raw_approval["decisions"]
    } if raw_approval is not None else {}
    context = build_question_context(review_input["scope"], review_input["product_snapshot"])
    projected: list[dict[str, Any]] = []
    for original in review_input["questions"]:
        question = {
            key: copy.deepcopy(item)
            for key, item in original.items()
            if key != "text"
        }
        question["draft_audit_ref"] = (
            f"review_input.questions[{original['question_id']}]"
        )
        condition = conditions_by_id[question["condition_id"]]
        confirmation_status = condition["confirmation"]["status"]
        question["context"] = copy.deepcopy(context)
        if confirmation_status == "pending":
            question["reviewed_text"] = None
            question["approval"] = {
                "status": "blocked_by_condition_confirmation",
                "action": None,
                "approved_text": None,
                "seller_message": None,
                "reason": "AI 도출 조건을 사용자가 아직 확인하지 않았다.",
            }
        elif confirmation_status == "rejected":
            question["reviewed_text"] = None
            question["approval"] = {
                "status": "not_applicable",
                "action": None,
                "approved_text": None,
                "seller_message": None,
                "reason": condition["confirmation"]["reason"],
            }
        else:
            decision = decisions.get(question["condition_id"])
            reviewed_text = (
                decision["revised_question_text"]
                if decision is not None and decision["action"] == "revise"
                else original["text"]
            )
            question["reviewed_text"] = reviewed_text
            question["approval"] = {
                "status": "pending",
                "action": None,
                "approved_text": None,
                "seller_message": None,
                "reason": None,
            }
        projected.append(question)
    return projected


def questions_after_approval(
    base_questions: list[dict[str, Any]],
    raw_approval: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    projected = copy.deepcopy(base_questions)
    if raw_approval is None:
        return projected
    decisions = {item["question_id"]: item for item in raw_approval["decisions"]}
    for question in projected:
        if question["approval"]["status"] != "pending":
            continue
        item = decisions[question["question_id"]]
        action = item["action"]
        if action == "approve":
            approved_text = question["reviewed_text"]
            question["approval"] = {
                "status": "active",
                "action": action,
                "approved_text": approved_text,
                "seller_message": compose_seller_message(question["context"], approved_text),
                "reason": None,
            }
        elif action == "revise":
            approved_text = item["revised_text"]
            question["approval"] = {
                "status": "active",
                "action": action,
                "approved_text": approved_text,
                "seller_message": compose_seller_message(question["context"], approved_text),
                "reason": item.get("reason"),
            }
        else:
            question["approval"] = {
                "status": "deleted",
                "action": action,
                "approved_text": None,
                "seller_message": None,
                "reason": item["reason"],
            }
    return projected


def _validate_product_snapshot(value: Any, scope: dict[str, Any]) -> None:
    product = _dict(value, "$.product_snapshot")
    product_id = _string(product.get("product_id"), "$.product_snapshot.product_id")
    if product_id != scope["product_id"]:
        raise ContractError("must match scope.product_id", "$.product_snapshot.product_id")
    _string(product.get("title"), "$.product_snapshot.title")
    snapshot = _dict(product.get("snapshot"), "$.product_snapshot.snapshot")
    _string(snapshot.get("source_url"), "$.product_snapshot.snapshot.source_url")
    _string(snapshot.get("accessed_at"), "$.product_snapshot.snapshot.accessed_at")
    _string(snapshot.get("source_reference"), "$.product_snapshot.snapshot.source_reference")
    excerpts = _list(snapshot.get("excerpts"), "$.product_snapshot.snapshot.excerpts")
    if not excerpts:
        raise ContractError("must preserve at least one excerpt", "$.product_snapshot.snapshot.excerpts")
    for index, excerpt in enumerate(excerpts):
        excerpt_obj = _dict(excerpt, f"$.product_snapshot.snapshot.excerpts[{index}]")
        _string(excerpt_obj.get("text"), f"$.product_snapshot.snapshot.excerpts[{index}].text")
    provenance = _dict(product.get("provenance"), "$.product_snapshot.provenance")
    if not provenance:
        raise ContractError("must not be empty", "$.product_snapshot.provenance")
    _string(provenance.get("source_kind"), "$.product_snapshot.provenance.source_kind")


def _validate_evidence(condition: dict[str, Any], path: str) -> None:
    has_evidence = "evidence" in condition and condition.get("evidence") is not None
    has_missing = "missing_evidence" in condition and condition.get("missing_evidence") is not None
    if has_evidence == has_missing:
        raise ContractError(
            "must contain exactly one of evidence or missing_evidence",
            path,
        )
    if has_evidence:
        evidence = _list(condition["evidence"], f"{path}.evidence")
        if not evidence:
            raise ContractError("must not be empty", f"{path}.evidence")
        for index, raw in enumerate(evidence):
            item = _dict(raw, f"{path}.evidence[{index}]")
            _string(item.get("source_kind"), f"{path}.evidence[{index}].source_kind")
            _string(item.get("reference"), f"{path}.evidence[{index}].reference")
            _string(item.get("statement"), f"{path}.evidence[{index}].statement")
    else:
        missing = _dict(condition["missing_evidence"], f"{path}.missing_evidence")
        _string(missing.get("reason"), f"{path}.missing_evidence.reason")
        _string(missing.get("needed_from"), f"{path}.missing_evidence.needed_from")


def _validate_user_provenance(value: Any, path: str) -> None:
    provenance = _dict(value, path)
    _string(provenance.get("kind"), f"{path}.kind")
    _string(provenance.get("source_ref"), f"{path}.source_ref")
    _string(provenance.get("excerpt"), f"{path}.excerpt")


def validate_start_input(value: Any) -> dict[str, Any]:
    data = copy.deepcopy(_dict(value, "$"))
    _require_schema_version(data.get("schema_version"), "$.schema_version")
    _string(data.get("review_id"), "$.review_id")
    _string(data.get("recorded_at"), "$.recorded_at")
    if "fixture_notice" in data:
        _string(data.get("fixture_notice"), "$.fixture_notice")
    scope = normalized_scope(data.get("scope"))
    _validate_product_snapshot(data.get("product_snapshot"), scope)

    personal = _list(data.get("personal_conditions"), "$.personal_conditions")
    desired = _list(data.get("desired_experiences"), "$.desired_experiences")
    personal_by_id = _unique_ids(personal, "personal_condition_id", "$.personal_conditions")
    desired_by_id = _unique_ids(desired, "desired_experience_id", "$.desired_experiences")
    for item_id, item in personal_by_id.items():
        _string(item.get("statement"), f"$.personal_conditions[{item_id}].statement")
        _validate_user_provenance(
            item.get("provenance"),
            f"$.personal_conditions[{item_id}].provenance",
        )
    for item_id, item in desired_by_id.items():
        _string(item.get("statement"), f"$.desired_experiences[{item_id}].statement")
        _string(item.get("non_negotiable_reason"), f"$.desired_experiences[{item_id}].non_negotiable_reason")
        _validate_user_provenance(
            item.get("provenance"),
            f"$.desired_experiences[{item_id}].provenance",
        )

    conditions = _list(data.get("conditions"), "$.conditions")
    if not conditions:
        raise ContractError("must contain at least one condition", "$.conditions")
    conditions_by_id = _unique_ids(conditions, "condition_id", "$.conditions")
    for condition_id, condition in conditions_by_id.items():
        path = f"$.conditions[{condition_id}]"
        _string(condition.get("statement"), f"{path}.statement")
        _bool(condition.get("purchase_critical"), f"{path}.purchase_critical")
        authority = _string(condition.get("authority"), f"{path}.authority")
        if authority not in AUTHORITIES:
            raise ContractError(f"must be one of {sorted(AUTHORITIES)}", f"{path}.authority")
        initial = _string(condition.get("initial_status"), f"{path}.initial_status")
        current = _string(condition.get("current_status"), f"{path}.current_status")
        if initial not in INITIAL_CONDITION_STATUSES or current not in CONDITION_STATUSES:
            raise ContractError(
                f"initial status must be one of {sorted(INITIAL_CONDITION_STATUSES)}; "
                f"current status must be one of {sorted(CONDITION_STATUSES)}",
                path,
            )
        if current != initial:
            raise ContractError("current_status must initially equal initial_status", f"{path}.current_status")
        if initial == "needs_seller" and authority != "seller":
            raise ContractError(
                "needs_seller requires seller authority",
                f"{path}.authority",
            )
        if initial == "needs_other_authority" and authority == "seller":
            raise ContractError(
                "needs_other_authority cannot use seller authority",
                f"{path}.authority",
            )
        if normalized_scope(condition.get("scope"), f"{path}.scope") != scope:
            raise ContractError("must exactly match review scope", f"{path}.scope")
        _validate_evidence(condition, path)

        origin = _dict(condition.get("origin"), f"{path}.origin")
        kind = _string(origin.get("kind"), f"{path}.origin.kind")
        source_id = _string(origin.get("source_id"), f"{path}.origin.source_id")
        if kind == "personal_condition":
            if source_id not in personal_by_id:
                raise ContractError("must reference a personal condition", f"{path}.origin.source_id")
            forbidden = {
                "derived_operating_condition",
                "direct_requirement",
            } & set(origin)
            if forbidden:
                field = sorted(forbidden)[0]
                raise ContractError(
                    "personal_condition origin must not borrow a desired-experience relationship",
                    f"{path}.origin.{field}",
                )
        elif kind == "desired_experience":
            if source_id not in desired_by_id:
                raise ContractError("must reference a desired experience", f"{path}.origin.source_id")
            has_derived = "derived_operating_condition" in origin
            has_direct = "direct_requirement" in origin
            if has_derived == has_direct:
                raise ContractError(
                    "must contain exactly one of direct_requirement or derived_operating_condition",
                    f"{path}.origin",
                )
            if has_derived:
                derived = _dict(
                    origin.get("derived_operating_condition"),
                    f"{path}.origin.derived_operating_condition",
                )
                _string(
                    derived.get("statement"),
                    f"{path}.origin.derived_operating_condition.statement",
                )
                _string(
                    derived.get("derivation"),
                    f"{path}.origin.derived_operating_condition.derivation",
                )
            else:
                direct_path = f"{path}.origin.direct_requirement"
                direct = _dict(origin.get("direct_requirement"), direct_path)
                if set(direct) != {"statement", "provenance"}:
                    raise ContractError(
                        "must contain exactly statement and provenance",
                        direct_path,
                    )
                direct_statement = _string(
                    direct.get("statement"),
                    f"{direct_path}.statement",
                )
                _validate_user_provenance(
                    direct.get("provenance"),
                    f"{direct_path}.provenance",
                )
                desired_source = desired_by_id[source_id]
                if direct_statement != desired_source["statement"]:
                    raise ContractError(
                        "must exactly match the referenced desired experience statement",
                        f"{direct_path}.statement",
                    )
                if direct["provenance"] != desired_source["provenance"]:
                    raise ContractError(
                        "must exactly match the referenced desired experience provenance",
                        f"{direct_path}.provenance",
                    )
                if condition["statement"] != direct_statement:
                    raise ContractError(
                        "direct desired requirement must keep the original user statement unchanged",
                        f"{path}.statement",
                    )
        else:
            raise ContractError(
                "must be personal_condition or desired_experience",
                f"{path}.origin.kind",
            )

    questions = _list(data.get("questions"), "$.questions")
    questions_by_id = _unique_ids(questions, "question_id", "$.questions")
    covered: list[str] = []
    for question_id, question in questions_by_id.items():
        path = f"$.questions[{question_id}]"
        condition_id = _string(question.get("condition_id"), f"{path}.condition_id")
        condition = conditions_by_id.get(condition_id)
        if condition is None:
            raise ContractError("must reference an existing condition", f"{path}.condition_id")
        if not (
            condition["purchase_critical"]
            and condition["initial_status"] == "needs_seller"
            and condition["authority"] == "seller"
        ):
            raise ContractError(
                "question may cover only a purchase-critical needs_seller seller-authority condition",
                f"{path}.condition_id",
            )
        if normalized_scope(question.get("scope"), f"{path}.scope") != scope:
            raise ContractError("must exactly match review scope", f"{path}.scope")
        _string(question.get("text"), f"{path}.text")
        branches = _dict(question.get("conditional_branches"), f"{path}.conditional_branches")
        expected_branches = {
            "satisfied": ("satisfied", "reevaluate"),
            "unsatisfied": ("unsatisfied", "consider_another_product"),
            "unresolved": ("needs_seller", "hold"),
        }
        if set(branches) != set(expected_branches):
            raise ContractError(
                f"must contain exactly {sorted(expected_branches)}",
                f"{path}.conditional_branches",
            )
        for branch_name, (status, decision) in expected_branches.items():
            branch = _dict(branches[branch_name], f"{path}.conditional_branches.{branch_name}")
            if branch.get("condition_status") != status or branch.get("decision") != decision:
                raise ContractError(
                    f"must map to condition_status={status} and decision={decision}",
                    f"{path}.conditional_branches.{branch_name}",
                )
        covered.append(condition_id)

    required = [
        condition_id
        for condition_id, condition in conditions_by_id.items()
        if condition["purchase_critical"]
        and condition["initial_status"] == "needs_seller"
        and condition["authority"] == "seller"
    ]
    if sorted(covered) != sorted(required) or len(covered) != len(set(covered)):
        raise ContractError(
            "every purchase-critical needs_seller seller condition must be covered exactly once",
            "$.questions",
        )
    return data


def validate_state(value: Any) -> dict[str, Any]:
    state = copy.deepcopy(_dict(value, "$state"))
    _require_schema_version(state.get("schema_version"), "$state.schema_version")
    _string(state.get("review_id"), "$state.review_id")
    revision = state.get("state_revision")
    if isinstance(revision, bool) or not isinstance(revision, int) or revision < 0:
        raise ContractError("must be a non-negative integer", "$state.state_revision")
    phase = _string(state.get("phase"), "$state.phase")

    review_input = validate_start_input(state.get("review_input"))
    if state["review_id"] != review_input["review_id"]:
        raise ContractError("must match review_input.review_id", "$state.review_id")
    scope = normalized_scope(state.get("scope"), "$state.scope")
    if scope != normalized_scope(review_input["scope"]) or state.get("scope") != review_input["scope"]:
        raise ContractError("must match immutable review_input scope", "$state.scope")
    for field in ("product_snapshot", "personal_conditions", "desired_experiences"):
        if state.get(field) != review_input[field]:
            raise ContractError(
                f"must match immutable review_input.{field}",
                f"$state.{field}",
            )
    fixture_in_input = "fixture_notice" in review_input
    if ("fixture_notice" in state) != fixture_in_input or state.get("fixture_notice") != review_input.get(
        "fixture_notice"
    ):
        raise ContractError("must match immutable review_input.fixture_notice", "$state.fixture_notice")

    derived_ids = derived_condition_ids(review_input)
    derived_approval = _dict(
        state.get("derived_condition_approval"),
        "$state.derived_condition_approval",
    )
    derived_status = _string(
        derived_approval.get("status"),
        "$state.derived_condition_approval.status",
    )
    raw_derived_approval: dict[str, Any] | None = None
    if not derived_ids:
        expected_derived_approval = {
            "status": "not_required",
            "approval_id": None,
            "recorded_at": None,
            "payload_digest": None,
            "raw_approval": None,
        }
    elif derived_status == "pending":
        expected_derived_approval = {
            "status": "pending",
            "approval_id": None,
            "recorded_at": None,
            "payload_digest": None,
            "raw_approval": None,
        }
    elif derived_status == "completed":
        raw_derived_approval = validate_derived_condition_approval(
            derived_approval.get("raw_approval"),
            review_input,
        )
        derived_approval_id, derived_digest = approval_identity(raw_derived_approval)
        expected_derived_approval = {
            "status": "completed",
            "approval_id": derived_approval_id,
            "recorded_at": raw_derived_approval["recorded_at"],
            "payload_digest": derived_digest,
            "raw_approval": copy.deepcopy(raw_derived_approval),
        }
    else:
        allowed = "not_required" if not derived_ids else "pending or completed"
        raise ContractError(
            f"must be {allowed}",
            "$state.derived_condition_approval.status",
        )
    if derived_approval != expected_derived_approval:
        raise ContractError(
            "must be derived from AI condition approval",
            "$state.derived_condition_approval",
        )

    confirmed_conditions = conditions_after_confirmation(review_input, raw_derived_approval)
    base_questions = questions_after_confirmation(review_input, raw_derived_approval)
    eligible_questions = [
        question
        for question in base_questions
        if question["approval"]["status"] == "pending"
    ]

    question_approval = _dict(state.get("question_approval"), "$state.question_approval")
    approval_status = _string(
        question_approval.get("status"),
        "$state.question_approval.status",
    )
    raw_question_approval: dict[str, Any] | None = None
    if approval_status == "pending":
        expected_question_approval = {
            "status": "pending",
            "approval_id": None,
            "recorded_at": None,
            "payload_digest": None,
            "raw_approval": None,
        }
    elif approval_status == "completed":
        if derived_status == "pending":
            raise ContractError(
                "AI-derived conditions must be confirmed before questions",
                "$state.question_approval.status",
            )
        raw_question_approval = validate_approval(
            question_approval.get("raw_approval"),
            {"questions": eligible_questions},
        )
        approval_id, digest = approval_identity(raw_question_approval)
        expected_question_approval = {
            "status": "completed",
            "approval_id": approval_id,
            "recorded_at": raw_question_approval["recorded_at"],
            "payload_digest": digest,
            "raw_approval": copy.deepcopy(raw_question_approval),
        }
    else:
        raise ContractError("must be pending or completed", "$state.question_approval.status")
    if question_approval != expected_question_approval:
        raise ContractError("must be derived from raw approval", "$state.question_approval")

    expected_questions = questions_after_approval(base_questions, raw_question_approval)
    questions = _list(state.get("questions"), "$state.questions")
    if questions != expected_questions:
        raise ContractError(
            "must match immutable questions and recorded condition/question approvals",
            "$state.questions",
        )

    active_by_condition = {
        question["condition_id"]: question["question_id"]
        for question in expected_questions
        if question["approval"]["status"] == "active"
    }

    replies = _list(state.get("replies"), "$state.replies")
    if replies and approval_status != "completed":
        raise ContractError("replies require completed question approval", "$state.replies")
    if replies and not active_by_condition:
        raise ContractError("replies require at least one active question", "$state.replies")
    reply_ids: set[str] = set()
    expected_reply_records: list[dict[str, Any]] = []
    for index, raw_record in enumerate(replies):
        path = f"$state.replies[{index}]"
        record = _dict(raw_record, path)
        reply_id = _string(record.get("reply_id"), f"{path}.reply_id")
        if reply_id in reply_ids:
            raise ContractError("reply_id must be unique", f"{path}.reply_id")
        reply_ids.add(reply_id)
        raw_reply = validate_reply(record.get("raw_reply"))
        if raw_reply["reply_id"] != reply_id:
            raise ContractError("must match raw_reply.reply_id", f"{path}.reply_id")
        expected_record = {
            "reply_id": reply_id,
            "source_kind": raw_reply["source_kind"],
            "received_at": raw_reply["received_at"],
            "payload_digest": canonical_digest(raw_reply),
            "raw_reply": copy.deepcopy(raw_reply),
            "provenance": copy.deepcopy(raw_reply["provenance"]),
            "claim_audit": build_claim_audit(raw_reply, scope, active_by_condition),
        }
        if record != expected_record:
            raise ContractError(
                "must be derived from raw_reply and active question scope",
                path,
            )
        expected_reply_records.append(expected_record)

    expected_conditions = conditions_after_replies(confirmed_conditions, expected_reply_records)
    conditions = _list(state.get("conditions"), "$state.conditions")
    if conditions != expected_conditions:
        legacy_confirmed_conditions = (
            _legacy_unneutralized_conditions_after_confirmation(
                review_input,
                raw_derived_approval,
            )
        )
        legacy_conditions = conditions_after_replies(
            legacy_confirmed_conditions,
            expected_reply_records,
        )
        if conditions != legacy_conditions:
            raise ContractError(
                "must be derived from immutable conditions and accepted reply claims",
                "$state.conditions",
            )
        state["conditions"] = copy.deepcopy(expected_conditions)
        conditions = state["conditions"]

    decision = _dict(state.get("decision"), "$state.decision")
    expected_decision = build_decision(expected_conditions)
    if decision != expected_decision:
        raise ContractError("must match conditions", "$state.decision")

    if derived_status == "pending":
        expected_phase = "derived_condition_approval_pending"
    elif approval_status == "pending":
        expected_phase = "question_approval_pending"
    elif expected_reply_records:
        expected_phase = "decision_review"
    elif active_by_condition:
        expected_phase = "awaiting_seller_reply"
    else:
        expected_phase = "question_approval_completed_no_active_question"
    if phase != expected_phase:
        raise ContractError(
            f"must equal {expected_phase} for the persisted workflow state",
            "$state.phase",
        )

    history = _list(state.get("history"), "$state.history")
    initial_conditions = conditions_after_confirmation(review_input, None)
    initial_decision = build_decision(initial_conditions)
    expected_history: list[dict[str, Any]] = [
        {
            "event_type": "review_started",
            "event_id": f"review_started:{review_input['review_id']}",
            "recorded_at": review_input["recorded_at"],
            "revision_before": None,
            "revision_after": 0,
            "decision_before": None,
            "decision_after": copy.deepcopy(initial_decision),
            "condition_changes": [],
        }
    ]
    previous_conditions = initial_conditions
    previous_decision = initial_decision
    if raw_derived_approval is not None:
        next_conditions = conditions_after_confirmation(review_input, raw_derived_approval)
        previous_by_id = {
            condition["condition_id"]: condition
            for condition in previous_conditions
        }
        confirmation_changes = [
            {
                "condition_id": condition["condition_id"],
                "before": previous_by_id[condition["condition_id"]]["confirmation"]["status"],
                "after": condition["confirmation"]["status"],
                "statement_before": previous_by_id[condition["condition_id"]]["statement"],
                "statement_after": condition["statement"],
            }
            for condition in next_conditions
            if previous_by_id[condition["condition_id"]]["confirmation"] != condition["confirmation"]
        ]
        next_decision = build_decision(next_conditions)
        expected_history.append(
            {
                "event_type": "derived_conditions_approved",
                "event_id": f"derived_conditions_approved:{raw_derived_approval['approval_id']}",
                "recorded_at": raw_derived_approval["recorded_at"],
                "revision_before": len(expected_history) - 1,
                "revision_after": len(expected_history),
                "decision_before": copy.deepcopy(previous_decision),
                "decision_after": copy.deepcopy(next_decision),
                "condition_changes": [],
                "condition_confirmation_changes": confirmation_changes,
                "condition_confirmation_decisions": copy.deepcopy(
                    raw_derived_approval["decisions"]
                ),
            }
        )
        previous_conditions = next_conditions
        previous_decision = next_decision

    reply_base_conditions = previous_conditions
    if raw_question_approval is not None:
        revision_before = len(expected_history) - 1
        expected_history.append(
            {
                "event_type": "questions_approved",
                "event_id": f"questions_approved:{raw_question_approval['approval_id']}",
                "recorded_at": raw_question_approval["recorded_at"],
                "revision_before": revision_before,
                "revision_after": revision_before + 1,
                "decision_before": copy.deepcopy(previous_decision),
                "decision_after": copy.deepcopy(previous_decision),
                "condition_changes": [],
                "question_decisions": copy.deepcopy(raw_question_approval["decisions"]),
            }
        )

    replayed_records: list[dict[str, Any]] = []
    for record in expected_reply_records:
        replayed_records.append(record)
        next_conditions = conditions_after_replies(reply_base_conditions, replayed_records)
        previous_by_id = {
            condition["condition_id"]: condition["current_status"]
            for condition in previous_conditions
        }
        condition_changes = [
            {
                "condition_id": condition["condition_id"],
                "before": previous_by_id[condition["condition_id"]],
                "after": condition["current_status"],
            }
            for condition in next_conditions
            if previous_by_id[condition["condition_id"]] != condition["current_status"]
        ]
        next_decision = build_decision(next_conditions)
        revision_before = len(expected_history) - 1
        expected_history.append(
            {
                "event_type": "seller_reply_applied",
                "event_id": f"seller_reply_applied:{record['reply_id']}",
                "recorded_at": record["received_at"],
                "revision_before": revision_before,
                "revision_after": revision_before + 1,
                "decision_before": copy.deepcopy(previous_decision),
                "decision_after": copy.deepcopy(next_decision),
                "condition_changes": condition_changes,
                "claim_audit": copy.deepcopy(record["claim_audit"]),
            }
        )
        previous_conditions = next_conditions
        previous_decision = next_decision

    expected_revision = len(expected_history) - 1
    if revision != expected_revision:
        raise ContractError(
            f"must equal replayed revision {expected_revision}",
            "$state.state_revision",
        )
    if history != expected_history:
        raise ContractError(
            "must exactly match the replayed approval and reply event history",
            "$state.history",
        )
    return state


def validate_expected_revision(expected_revision: Any, actual_revision: int) -> None:
    if isinstance(expected_revision, bool) or not isinstance(expected_revision, int):
        raise ContractError("must be an integer", "$expected_revision")
    if expected_revision != actual_revision:
        raise ReviewError(
            "REVISION_CONFLICT",
            f"expected revision {expected_revision}, current revision is {actual_revision}",
        )


def approval_identity(value: Any) -> tuple[str, str]:
    payload = _dict(value, "$approval")
    approval_id = _string(payload.get("approval_id"), "$approval.approval_id")
    return approval_id, canonical_digest(payload)


def validate_derived_condition_approval(
    value: Any,
    review_input: dict[str, Any],
) -> dict[str, Any]:
    payload = copy.deepcopy(_dict(value, "$derived_condition_approval"))
    _require_schema_version(
        payload.get("schema_version"),
        "$derived_condition_approval.schema_version",
    )
    _string(payload.get("approval_id"), "$derived_condition_approval.approval_id")
    _string(payload.get("recorded_at"), "$derived_condition_approval.recorded_at")
    decisions = _list(
        payload.get("decisions"),
        "$derived_condition_approval.decisions",
    )
    decisions_by_condition = _unique_ids(
        decisions,
        "condition_id",
        "$derived_condition_approval.decisions",
    )
    expected_ids = set(derived_condition_ids(review_input))
    if set(decisions_by_condition) != expected_ids:
        raise ContractError(
            "must decide every AI-derived condition exactly once",
            "$derived_condition_approval.decisions",
        )
    question_condition_ids = {
        question["condition_id"] for question in review_input["questions"]
    }
    for condition_id, decision in decisions_by_condition.items():
        path = f"$derived_condition_approval.decisions[{condition_id}]"
        action = _string(decision.get("action"), f"{path}.action")
        if action not in {"approve", "revise", "reject"}:
            raise ContractError(
                "must be approve, revise, or reject",
                f"{path}.action",
            )
        if action == "revise":
            _string(decision.get("revised_statement"), f"{path}.revised_statement")
            if condition_id in question_condition_ids:
                _string(
                    decision.get("revised_question_text"),
                    f"{path}.revised_question_text",
                )
            if "reason" in decision:
                _string(decision.get("reason"), f"{path}.reason")
        if action == "reject":
            _string(decision.get("reason"), f"{path}.reason")
    return payload


def validate_approval(value: Any, state: dict[str, Any]) -> dict[str, Any]:
    payload = copy.deepcopy(_dict(value, "$approval"))
    _require_schema_version(payload.get("schema_version"), "$approval.schema_version")
    _string(payload.get("approval_id"), "$approval.approval_id")
    _string(payload.get("recorded_at"), "$approval.recorded_at")
    decisions = _list(payload.get("decisions"), "$approval.decisions")
    decisions_by_question = _unique_ids(decisions, "question_id", "$approval.decisions")
    question_ids = [question["question_id"] for question in state["questions"]]
    if set(decisions_by_question) != set(question_ids):
        raise ContractError("must decide every question exactly once", "$approval.decisions")
    for question_id, decision in decisions_by_question.items():
        action = _string(decision.get("action"), f"$approval.decisions[{question_id}].action")
        if action not in {"approve", "revise", "delete"}:
            raise ContractError("must be approve, revise, or delete", f"$approval.decisions[{question_id}].action")
        if action == "revise":
            _string(
                decision.get("revised_text"),
                f"$approval.decisions[{question_id}].revised_text",
            )
        if action == "delete":
            _string(decision.get("reason"), f"$approval.decisions[{question_id}].reason")
    return payload


def reply_identity(value: Any) -> tuple[str, str]:
    payload = _dict(value, "$reply")
    reply_id = _string(payload.get("reply_id"), "$reply.reply_id")
    return reply_id, canonical_digest(payload)


def validate_reply(value: Any) -> dict[str, Any]:
    payload = copy.deepcopy(_dict(value, "$reply"))
    _require_schema_version(payload.get("schema_version"), "$reply.schema_version")
    _string(payload.get("reply_id"), "$reply.reply_id")
    source_kind = _string(payload.get("source_kind"), "$reply.source_kind")
    if source_kind not in REPLY_SOURCE_KINDS:
        raise ContractError(f"must be one of {sorted(REPLY_SOURCE_KINDS)}", "$reply.source_kind")
    _string(payload.get("received_at"), "$reply.received_at")
    provenance = _dict(payload.get("provenance"), "$reply.provenance")
    if not provenance:
        raise ContractError("must not be empty", "$reply.provenance")
    _string(provenance.get("source_ref"), "$reply.provenance.source_ref")
    _string(provenance.get("raw_text"), "$reply.provenance.raw_text")
    if source_kind == "seller_reply_fixture":
        _string(payload.get("fixture_notice"), "$reply.fixture_notice")
    _list(payload.get("claims"), "$reply.claims")
    return payload
