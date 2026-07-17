from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path


PLUGIN_ROOT = Path(__file__).resolve().parents[1]
RAW_FIXTURE = PLUGIN_ROOT / "fixtures" / "loop-03" / "live-search-first-acquisition.json"
SELECTION_FIXTURE = PLUGIN_ROOT / "fixtures" / "loop-03" / "selected-review.json"
sys.path.insert(0, str(PLUGIN_ROOT / "scripts"))

from tour_purchase_review_core.acquisition import (  # noqa: E402
    ACQUISITION_SCHEMA_VERSION,
    build_canonical_acquisition,
    compile_selected_review_input,
    validate_acquisition_bundle,
)
from tour_purchase_review_core.card import render_decision_card  # noqa: E402
from tour_purchase_review_core.contract import (  # noqa: E402
    SCHEMA_VERSION,
    ContractError,
    validate_start_input,
)
from tour_purchase_review_core.engine import start_review  # noqa: E402


class AcquisitionCoreTest(unittest.TestCase):
    """Replay the immutable local fixture; this is not continuing live evidence."""

    maxDiff = None

    def setUp(self) -> None:
        self.raw = json.loads(RAW_FIXTURE.read_text(encoding="utf-8"))

    def canonical(self, value: dict | None = None) -> dict:
        return build_canonical_acquisition(self.raw if value is None else value)

    def selection(self, *, option_id: str = "220695") -> dict:
        selection = json.loads(SELECTION_FIXTURE.read_text(encoding="utf-8"))
        selection["option_id"] = option_id
        return selection

    def rewrite_options_json(self, mutate) -> dict:
        changed = copy.deepcopy(self.raw)
        content = changed["calls"][2]["raw_response"]["content"][0]
        parsed = json.loads(content["text"])
        mutate(parsed)
        content["text"] = json.dumps(parsed, ensure_ascii=False)
        return changed

    def test_acquisition_and_review_versions_are_independent(self) -> None:
        self.assertEqual(ACQUISITION_SCHEMA_VERSION, "1.0")
        self.assertEqual(SCHEMA_VERSION, "1.1")
        validated = validate_acquisition_bundle(self.raw)
        self.assertEqual(validated["acquisition_schema_version"], "1.0")

        wrong = copy.deepcopy(self.raw)
        wrong["acquisition_schema_version"] = SCHEMA_VERSION
        with self.assertRaises(ContractError) as raised:
            validate_acquisition_bundle(wrong)
        self.assertEqual(raised.exception.code, "UNSUPPORTED_ACQUISITION_SCHEMA_VERSION")
        self.assertEqual(raised.exception.path, "$.acquisition_schema_version")

    def test_raw_replay_digest_and_inputs_are_immutable(self) -> None:
        before = copy.deepcopy(self.raw)
        first = self.canonical()
        second = self.canonical()
        self.assertEqual(self.raw, before)
        self.assertEqual(first, second)
        self.assertEqual(first["calls"], before["calls"])
        self.assertRegex(first["source_digest"], r"^[0-9a-f]{64}$")
        self.assertRegex(first["canonical_digest"], r"^[0-9a-f]{64}$")

        tampered_projection = copy.deepcopy(first)
        tampered_projection["candidates"][0]["title"] = "tampered derived title"
        replayed = self.canonical(tampered_projection)
        self.assertEqual(replayed, first)

    def test_call_timestamps_are_ordered_iso_datetimes(self) -> None:
        malformed = copy.deepcopy(self.raw)
        malformed["calls"][0]["started_at"] = "not-a-datetime"
        with self.assertRaises(ContractError) as raised:
            validate_acquisition_bundle(malformed)
        self.assertEqual(raised.exception.path, "$.calls[0].started_at")

        reversed_time = copy.deepcopy(self.raw)
        reversed_time["calls"][0]["completed_at"] = "2026-07-17T13:08:03.000Z"
        with self.assertRaises(ContractError) as raised:
            validate_acquisition_bundle(reversed_time)
        self.assertEqual(raised.exception.path, "$.calls[0].completed_at")

    def test_error_markers_inside_raw_receipt_cannot_be_called_success(self) -> None:
        calltool_error = copy.deepcopy(self.raw)
        calltool_error["calls"][2]["raw_response"]["isError"] = True
        with self.assertRaises(ContractError) as raised:
            self.canonical(calltool_error)
        self.assertEqual(raised.exception.path, "$.calls[2].raw_response.isError")

        payload_error = self.rewrite_options_json(
            lambda parsed: parsed.__setitem__("success", False)
        )
        with self.assertRaises(ContractError) as raised:
            self.canonical(payload_error)
        self.assertEqual(raised.exception.path, "$.calls[2].parsed.success")

    def test_url_first_is_explicitly_outside_the_search_first_slice(self) -> None:
        url_first = copy.deepcopy(self.raw)
        url_first["entry"]["kind"] = "url_first"
        url_first["entry"].pop("query")
        url_first["entry"]["url"] = (
            "https://experiences.myrealtrip.com/products/3153585"
        )
        with self.assertRaises(ContractError) as raised:
            self.canonical(url_first)
        self.assertEqual(raised.exception.code, "URL_FIRST_NOT_IMPLEMENTED")
        self.assertEqual(raised.exception.path, "$.entry.kind")

    def test_url_aliases_join_by_gid_and_mismatch_is_rejected(self) -> None:
        candidate = self.canonical()["candidates"][0]
        self.assertEqual(candidate["product_id"], "3153585")
        self.assertEqual(
            candidate["search_url"],
            "https://experiences.myrealtrip.com/products/3153585",
        )
        self.assertEqual(
            candidate["canonical_url"],
            "https://www.myrealtrip.com/traveler-experiences/3153585",
        )

        mismatch = copy.deepcopy(self.raw)
        mismatch["calls"][1]["request"]["url"] = (
            "https://experiences.myrealtrip.com/products/9999999"
        )
        with self.assertRaises(ContractError) as raised:
            self.canonical(mismatch)
        self.assertEqual(raised.exception.path, "$.calls[1].request.url")

    def test_all_option_dates_must_match_entry_date(self) -> None:
        mismatch = self.rewrite_options_json(
            lambda parsed: parsed.__setitem__("selectedDate", "2026-08-02")
        )
        with self.assertRaises(ContractError) as raised:
            self.canonical(mismatch)
        self.assertEqual(raised.exception.path, "$.calls[2].parsed.selectedDate")
        self.assertIn("entry.requested_date", raised.exception.message)

    def test_search_request_query_must_match_user_entry(self) -> None:
        mismatch = copy.deepcopy(self.raw)
        mismatch["calls"][0]["request"]["query"] = "보홀 호핑"

        with self.assertRaises(ContractError) as raised:
            self.canonical(mismatch)

        self.assertEqual(raised.exception.path, "$.calls[0].request.query")

    def test_starting_price_option_price_truncation_and_999_stay_limited(self) -> None:
        candidate = self.canonical()["candidates"][0]
        selected = next(option for option in candidate["options"] if option["id"] == "220695")
        self.assertEqual(candidate["starting_price"]["kind"], "search_starting_price")
        self.assertEqual(selected["unit_price"]["kind"], "date_option_unit_price")
        self.assertEqual(candidate["starting_price"]["amount"], 144414)
        self.assertEqual(selected["unit_price"]["amount"], 144414)
        self.assertEqual(selected["availablePurchaseQuantity"], 999)
        self.assertFalse(selected["reported_availability"]["is_seat_or_booking_guarantee"])
        self.assertEqual(candidate["title_source"], "search_widget")
        self.assertNotEqual(candidate["title"], candidate["detail"]["detail_heading"])

        truncated = [
            excerpt
            for excerpt in candidate["detail"]["excerpts"]
            if excerpt["completeness"] == "truncated"
        ]
        self.assertTrue(truncated)
        self.assertTrue(all(not item["may_support_complete_policy"] for item in truncated))
        needs_check_kinds = {
            item["kind"] for item in candidate["assessment"]["needs_check"]
        }
        self.assertEqual(candidate["assessment"]["status"], "reviewable")
        self.assertEqual(
            {item["kind"] for item in candidate["assessment"]["confirmed"]},
            {"requested_date_options_exposed"},
        )
        self.assertTrue(
            {
                "booking_confirmation_not_established",
                "actual_inventory_not_established",
                "checkout_total_not_established",
                "reported_quantity_999_not_seat_guarantee",
                "truncated_detail_content",
            }.issubset(needs_check_kinds)
        )

    def test_missing_detail_body_stays_an_explicit_limitation(self) -> None:
        changed = copy.deepcopy(self.raw)
        content = changed["calls"][1]["raw_response"]["content"][0]
        parsed = json.loads(content["text"])
        parsed["widget"] = {
            "type": "Button",
            "url": "https://www.myrealtrip.com/traveler-experiences/3153585",
        }
        content["text"] = json.dumps(parsed, ensure_ascii=False)

        candidate = self.canonical(changed)["candidates"][0]
        self.assertEqual(candidate["detail"]["excerpts"], [])
        self.assertIn(
            "detail_content_missing",
            {item["kind"] for item in candidate["assessment"]["needs_check"]},
        )
        compiled = compile_selected_review_input(changed, self.selection())
        fallback = compiled["product_snapshot"]["snapshot"]["excerpts"][0]
        self.assertEqual(fallback["completeness"], "search_title_only")
        self.assertFalse(fallback["may_support_complete_policy"])

    def test_selection_compiles_to_valid_bound_review_input(self) -> None:
        selection = self.selection()
        selection["review_input"]["scope"] = {
            "product_id": "attacker-product",
            "date": "1900-01-01",
            "participant_ids": ["someone-else"],
            "option": "attacker-option",
        }
        selection["review_input"]["product_snapshot"] = {
            "product_id": "attacker-product",
            "title": "untrusted caller snapshot",
            "snapshot": {},
            "provenance": {"source_kind": "untrusted"},
        }
        before_bundle = copy.deepcopy(self.raw)
        before_selection = copy.deepcopy(selection)
        compiled = compile_selected_review_input(self.raw, selection)
        self.assertEqual(self.raw, before_bundle)
        self.assertEqual(selection, before_selection)
        self.assertEqual(validate_start_input(compiled), compiled)
        expected_scope = {
            "product_id": "3153585",
            "date": "2026-08-01",
            "participant_ids": ["adult-1", "adult-2"],
            "option": "성인, 2️⃣캐녀닝 계곡점프(BBQ부들파이트 SET), 선택 안함, 선택 안함",
        }
        self.assertEqual(compiled["scope"], expected_scope)
        self.assertEqual(compiled["product_snapshot"]["title"], self.canonical()["candidates"][0]["title"])
        self.assertNotEqual(compiled["product_snapshot"]["title"], "untrusted caller snapshot")
        self.assertEqual(
            compiled["product_snapshot"]["provenance"]["source_digest"],
            self.canonical()["source_digest"],
        )
        self.assertEqual(
            compiled["acquisition_provenance"]["entry"]["user_input_provenance"],
            self.raw["entry"]["user_input_provenance"],
        )
        self.assertTrue(all(item["scope"] == expected_scope for item in compiled["conditions"]))
        self.assertTrue(all(item["scope"] == expected_scope for item in compiled["questions"]))
        self.assertEqual(compiled["acquisition_provenance"]["option_id"], "220695")
        self.assertEqual(
            compiled["price_estimate"]["kind"],
            "option_unit_price_times_quantity_estimate",
        )
        self.assertEqual(compiled["price_estimate"]["estimated_amount"], 288828)
        self.assertFalse(compiled["price_estimate"]["is_checkout_total"])

    def test_option_not_in_candidate_is_rejected(self) -> None:
        with self.assertRaises(ContractError) as raised:
            compile_selected_review_input(self.raw, self.selection(option_id="not-present"))
        self.assertEqual(raised.exception.path, "$.option_id")

    def test_zero_reported_quantity_is_not_selectable(self) -> None:
        selected_id = self.selection()["option_id"]

        def set_selected_quantity_to_zero(parsed: dict) -> None:
            for option in parsed["options"]:
                if option["id"] == selected_id:
                    option["availablePurchaseQuantity"] = 0

        changed = self.rewrite_options_json(set_selected_quantity_to_zero)
        candidate = self.canonical(changed)["candidates"][0]
        self.assertIn(
            "reported_available_quantity_zero",
            {
                conflict["kind"]
                for conflict in candidate["assessment"]["explicit_conflicts"]
            },
        )

        with self.assertRaises(ContractError) as raised:
            compile_selected_review_input(changed, self.selection())

        self.assertEqual(raised.exception.path, "$.option_id")

    def test_declared_child_is_not_treated_as_matching_an_adult_option(self) -> None:
        changed = copy.deepcopy(self.raw)
        changed["entry"]["participants"][0]["declared_type"] = "5-year-old-child"

        candidate = self.canonical(changed)["candidates"][0]
        self.assertEqual(candidate["assessment"]["status"], "unavailable")
        self.assertIn(
            "participant_category_mismatch",
            {
                conflict["kind"]
                for conflict in candidate["assessment"]["explicit_conflicts"]
            },
        )

        with self.assertRaises(ContractError) as raised:
            compile_selected_review_input(changed, self.selection())

        self.assertEqual(raised.exception.path, "$.product_id")

    def test_compiled_selection_reaches_start_review_and_decision_card(self) -> None:
        compiled = compile_selected_review_input(self.raw, self.selection())
        state = start_review(compiled)
        card = render_decision_card(state)
        self.assertEqual(state["schema_version"], "1.1")
        self.assertEqual(state["scope"], compiled["scope"])
        self.assertIn("# 이 투어, 결제 전에 여기까지 확인됐어요", card)
        self.assertIn(
            "[\\[트리쉐이드\\](BBQ파티 캐모팩) 캐녀닝 계곡점프 + 모알보알 바다거북이]",
            card,
        )
        self.assertNotIn("(`3153585`)", card)
        self.assertNotIn("adult-1", card)
        self.assertNotIn("adult-2", card)


if __name__ == "__main__":
    unittest.main()
