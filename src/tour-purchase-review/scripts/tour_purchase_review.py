#!/usr/bin/env python3
"""Command-line entry point for the deterministic Tour Purchase Review state."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from tour_purchase_review_core import (
    ContractError,
    StoreError,
    apply_seller_reply,
    approve_derived_conditions,
    approve_questions,
    build_canonical_acquisition,
    compile_selected_review_input,
    create_state,
    load_json_file,
    load_state,
    render_candidate_shortlist,
    render_decision_card,
    start_review,
    update_state,
)
from tour_purchase_review_core.contract import ReviewError


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tour_purchase_review.py")
    subparsers = parser.add_subparsers(dest="action", required=True)

    validate_acquisition = subparsers.add_parser(
        "validate-acquisition",
        help="replay raw MyRealTrip receipts into canonical candidates",
    )
    validate_acquisition.add_argument("--bundle", required=True)

    show_shortlist = subparsers.add_parser(
        "show-shortlist",
        help="render up to three date-qualified candidates for a traveler",
    )
    show_shortlist.add_argument("--bundle", required=True)

    start_from_acquisition = subparsers.add_parser(
        "start-review-from-acquisition",
        help="bind one canonical candidate and option to a schema 1.1 review",
    )
    start_from_acquisition.add_argument("--bundle", required=True)
    start_from_acquisition.add_argument("--selection", required=True)
    start_from_acquisition.add_argument("--state", required=True)

    start = subparsers.add_parser("start-review", help="validate input and create revision 0")
    start.add_argument("--input", required=True)
    start.add_argument("--state", required=True)

    approve_derived = subparsers.add_parser(
        "approve-derived-conditions",
        help="record user decisions for every AI-derived condition",
    )
    approve_derived.add_argument("--state", required=True)
    approve_derived.add_argument("--approval", required=True)
    approve_derived.add_argument("--expected-revision", required=True, type=int)

    approve = subparsers.add_parser("approve-questions", help="record all question decisions")
    approve.add_argument("--state", required=True)
    approve.add_argument("--approval", required=True)
    approve.add_argument("--expected-revision", required=True, type=int)

    apply_reply = subparsers.add_parser("apply-seller-reply", help="audit and apply one seller reply")
    apply_reply.add_argument("--state", required=True)
    apply_reply.add_argument("--reply", required=True)
    apply_reply.add_argument("--expected-revision", required=True, type=int)

    show = subparsers.add_parser("show", help="show persisted state without mutation")
    show.add_argument("--state", required=True)
    show_card = subparsers.add_parser(
        "show-card",
        help="render a human-readable decision card without mutation",
    )
    show_card.add_argument("--state", required=True)
    return parser


def _emit(value: Any, stream: Any = sys.stdout) -> None:
    json.dump(value, stream, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
    stream.write("\n")


def run(args: argparse.Namespace) -> dict[str, Any]:
    if args.action == "validate-acquisition":
        return build_canonical_acquisition(load_json_file(args.bundle))
    if args.action == "start-review-from-acquisition":
        review_input = compile_selected_review_input(
            load_json_file(args.bundle),
            load_json_file(args.selection),
            bundle_reference=str(Path(args.bundle).expanduser().resolve()),
        )
        state = start_review(review_input)
        return create_state(args.state, state)
    if args.action == "start-review":
        state = start_review(load_json_file(args.input))
        return create_state(args.state, state)
    if args.action == "approve-derived-conditions":
        approval = load_json_file(args.approval)
        return update_state(
            args.state,
            lambda state: approve_derived_conditions(
                state,
                approval,
                args.expected_revision,
            ),
        )
    if args.action == "approve-questions":
        approval = load_json_file(args.approval)
        return update_state(
            args.state,
            lambda state: approve_questions(state, approval, args.expected_revision),
        )
    if args.action == "apply-seller-reply":
        reply = load_json_file(args.reply)
        return update_state(
            args.state,
            lambda state: apply_seller_reply(state, reply, args.expected_revision),
        )
    if args.action == "show":
        return load_state(args.state)
    raise AssertionError(f"unknown action: {args.action}")


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.action == "show-shortlist":
            sys.stdout.write(render_candidate_shortlist(load_json_file(args.bundle)))
            return 0
        if args.action == "show-card":
            sys.stdout.write(render_decision_card(load_state(args.state)))
            return 0
        _emit(run(args))
        return 0
    except (ReviewError, ContractError, StoreError) as error:
        _emit({"error": error.as_dict()}, sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
