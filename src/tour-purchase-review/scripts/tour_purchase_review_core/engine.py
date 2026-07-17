"""Pure deterministic transitions for Tour Purchase Review."""

from __future__ import annotations

import copy
from typing import Any

from .contract import (
    ReviewError,
    approval_identity,
    build_claim_audit,
    build_decision,
    conditions_after_confirmation,
    conditions_after_replies,
    derived_condition_ids,
    questions_after_approval,
    questions_after_confirmation,
    reply_identity,
    validate_approval,
    validate_derived_condition_approval,
    validate_expected_revision,
    validate_reply,
    validate_start_input,
    validate_state,
)


def _empty_approval(status: str) -> dict[str, Any]:
    return {
        "status": status,
        "approval_id": None,
        "recorded_at": None,
        "payload_digest": None,
        "raw_approval": None,
    }


def start_review(value: Any) -> dict[str, Any]:
    review_input = validate_start_input(value)
    requires_derived_approval = bool(derived_condition_ids(review_input))
    conditions = conditions_after_confirmation(review_input, None)
    questions = questions_after_confirmation(review_input, None)
    decision = build_decision(conditions)
    state = {
        "schema_version": review_input["schema_version"],
        "review_id": review_input["review_id"],
        "state_revision": 0,
        "phase": (
            "derived_condition_approval_pending"
            if requires_derived_approval
            else "question_approval_pending"
        ),
        "scope": copy.deepcopy(review_input["scope"]),
        "product_snapshot": copy.deepcopy(review_input["product_snapshot"]),
        "review_input": copy.deepcopy(review_input),
        "personal_conditions": copy.deepcopy(review_input["personal_conditions"]),
        "desired_experiences": copy.deepcopy(review_input["desired_experiences"]),
        "conditions": conditions,
        "derived_condition_approval": _empty_approval(
            "pending" if requires_derived_approval else "not_required"
        ),
        "questions": questions,
        "question_approval": _empty_approval("pending"),
        "replies": [],
        "decision": decision,
        "history": [
            {
                "event_type": "review_started",
                "event_id": f"review_started:{review_input['review_id']}",
                "recorded_at": review_input["recorded_at"],
                "revision_before": None,
                "revision_after": 0,
                "decision_before": None,
                "decision_after": copy.deepcopy(decision),
                "condition_changes": [],
            }
        ],
    }
    if "fixture_notice" in review_input:
        state["fixture_notice"] = copy.deepcopy(review_input["fixture_notice"])
    return state


def approve_derived_conditions(
    value: Any,
    approval_value: Any,
    expected_revision: int,
) -> tuple[dict[str, Any], bool]:
    state = validate_state(value)
    approval_id, digest = approval_identity(approval_value)
    existing = state["derived_condition_approval"]
    if existing["status"] == "completed":
        if existing["approval_id"] == approval_id:
            if existing["payload_digest"] == digest:
                return copy.deepcopy(state), False
            raise ReviewError(
                "IDEMPOTENCY_KEY_REUSE",
                "approval_id already exists with a different payload",
            )
        raise ReviewError(
            "DERIVED_CONDITION_APPROVAL_ALREADY_COMPLETED",
            "AI-derived conditions already have a completed approval",
        )
    if existing["status"] == "not_required":
        raise ReviewError(
            "DERIVED_CONDITION_APPROVAL_NOT_REQUIRED",
            "this review has no AI-derived condition",
        )

    validate_expected_revision(expected_revision, state["state_revision"])
    approval = validate_derived_condition_approval(
        approval_value,
        state["review_input"],
    )
    new_state = copy.deepcopy(state)
    new_state["derived_condition_approval"] = {
        "status": "completed",
        "approval_id": approval_id,
        "recorded_at": approval["recorded_at"],
        "payload_digest": digest,
        "raw_approval": copy.deepcopy(approval),
    }
    new_state["conditions"] = conditions_after_confirmation(
        new_state["review_input"],
        approval,
    )
    new_state["questions"] = questions_after_confirmation(
        new_state["review_input"],
        approval,
    )
    decision_before = copy.deepcopy(state["decision"])
    new_state["decision"] = build_decision(new_state["conditions"])
    before_by_id = {
        condition["condition_id"]: condition for condition in state["conditions"]
    }
    confirmation_changes = [
        {
            "condition_id": condition["condition_id"],
            "before": before_by_id[condition["condition_id"]]["confirmation"]["status"],
            "after": condition["confirmation"]["status"],
            "statement_before": before_by_id[condition["condition_id"]]["statement"],
            "statement_after": condition["statement"],
        }
        for condition in new_state["conditions"]
        if before_by_id[condition["condition_id"]]["confirmation"]
        != condition["confirmation"]
    ]
    before_revision = state["state_revision"]
    new_state["state_revision"] = before_revision + 1
    new_state["phase"] = "question_approval_pending"
    new_state["history"].append(
        {
            "event_type": "derived_conditions_approved",
            "event_id": f"derived_conditions_approved:{approval_id}",
            "recorded_at": approval["recorded_at"],
            "revision_before": before_revision,
            "revision_after": before_revision + 1,
            "decision_before": decision_before,
            "decision_after": copy.deepcopy(new_state["decision"]),
            "condition_changes": [],
            "condition_confirmation_changes": confirmation_changes,
            "condition_confirmation_decisions": copy.deepcopy(approval["decisions"]),
        }
    )
    return new_state, True


def approve_questions(
    value: Any,
    approval_value: Any,
    expected_revision: int,
) -> tuple[dict[str, Any], bool]:
    state = validate_state(value)
    approval_id, digest = approval_identity(approval_value)
    existing = state["question_approval"]
    if existing.get("status") == "completed":
        if existing.get("approval_id") == approval_id:
            if existing.get("payload_digest") == digest:
                return copy.deepcopy(state), False
            raise ReviewError(
                "IDEMPOTENCY_KEY_REUSE",
                "approval_id already exists with a different payload",
            )
        raise ReviewError("APPROVAL_ALREADY_COMPLETED", "questions already have a completed approval")
    if state["derived_condition_approval"]["status"] == "pending":
        raise ReviewError(
            "DERIVED_CONDITION_APPROVAL_REQUIRED",
            "AI-derived conditions must be approved, revised, or rejected before questions",
        )

    validate_expected_revision(expected_revision, state["state_revision"])
    eligible_questions = [
        question
        for question in state["questions"]
        if question["approval"]["status"] == "pending"
    ]
    approval = validate_approval(
        approval_value,
        {"questions": eligible_questions},
    )
    new_state = copy.deepcopy(state)
    new_state["questions"] = questions_after_approval(state["questions"], approval)
    new_state["question_approval"] = {
        "status": "completed",
        "approval_id": approval_id,
        "recorded_at": approval["recorded_at"],
        "payload_digest": digest,
        "raw_approval": copy.deepcopy(approval),
    }
    active_count = sum(
        question["approval"]["status"] == "active"
        for question in new_state["questions"]
    )
    new_state["phase"] = (
        "awaiting_seller_reply"
        if active_count
        else "question_approval_completed_no_active_question"
    )
    before_revision = state["state_revision"]
    new_state["state_revision"] = before_revision + 1
    new_state["history"].append(
        {
            "event_type": "questions_approved",
            "event_id": f"questions_approved:{approval_id}",
            "recorded_at": approval["recorded_at"],
            "revision_before": before_revision,
            "revision_after": before_revision + 1,
            "decision_before": copy.deepcopy(state["decision"]),
            "decision_after": copy.deepcopy(new_state["decision"]),
            "condition_changes": [],
            "question_decisions": copy.deepcopy(approval["decisions"]),
        }
    )
    return new_state, True


def apply_seller_reply(
    value: Any,
    reply_value: Any,
    expected_revision: int,
) -> tuple[dict[str, Any], bool]:
    state = validate_state(value)
    reply_id, digest = reply_identity(reply_value)
    for existing in state["replies"]:
        if existing["reply_id"] == reply_id:
            if existing["payload_digest"] == digest:
                return copy.deepcopy(state), False
            raise ReviewError(
                "IDEMPOTENCY_KEY_REUSE",
                "reply_id already exists with a different payload",
            )

    validate_expected_revision(expected_revision, state["state_revision"])
    reply = validate_reply(reply_value)
    if state["question_approval"].get("status") != "completed":
        raise ReviewError(
            "QUESTION_APPROVAL_REQUIRED",
            "questions must be approved before applying a reply",
        )
    active_questions = [
        question
        for question in state["questions"]
        if question["approval"]["status"] == "active"
    ]
    if not active_questions:
        raise ReviewError("NO_ACTIVE_QUESTION", "at least one active question is required")

    new_state = copy.deepcopy(state)
    active_by_condition = {
        question["condition_id"]: question["question_id"]
        for question in active_questions
    }
    audits = build_claim_audit(reply, new_state["scope"], active_by_condition)
    before_statuses = {
        condition["condition_id"]: condition["current_status"]
        for condition in new_state["conditions"]
    }
    reply_record = {
        "reply_id": reply_id,
        "source_kind": reply["source_kind"],
        "received_at": reply["received_at"],
        "payload_digest": digest,
        "raw_reply": copy.deepcopy(reply),
        "provenance": copy.deepcopy(reply["provenance"]),
        "claim_audit": audits,
    }
    new_state["replies"].append(reply_record)
    confirmed_conditions = conditions_after_confirmation(
        new_state["review_input"],
        new_state["derived_condition_approval"]["raw_approval"],
    )
    new_state["conditions"] = conditions_after_replies(
        confirmed_conditions,
        new_state["replies"],
    )
    condition_changes = []
    for condition in new_state["conditions"]:
        before = before_statuses[condition["condition_id"]]
        after = condition["current_status"]
        if before != after:
            condition_changes.append(
                {
                    "condition_id": condition["condition_id"],
                    "before": before,
                    "after": after,
                }
            )
    decision_before = copy.deepcopy(state["decision"])
    new_state["decision"] = build_decision(new_state["conditions"])
    before_revision = state["state_revision"]
    new_state["state_revision"] = before_revision + 1
    new_state["phase"] = "decision_review"
    new_state["history"].append(
        {
            "event_type": "seller_reply_applied",
            "event_id": f"seller_reply_applied:{reply_id}",
            "recorded_at": reply["received_at"],
            "revision_before": before_revision,
            "revision_after": before_revision + 1,
            "decision_before": decision_before,
            "decision_after": copy.deepcopy(new_state["decision"]),
            "condition_changes": condition_changes,
            "claim_audit": copy.deepcopy(audits),
        }
    )
    return new_state, True
