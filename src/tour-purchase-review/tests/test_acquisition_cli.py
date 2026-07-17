from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


PLUGIN_ROOT = Path(__file__).resolve().parents[1]
CLI = PLUGIN_ROOT / "scripts" / "tour_purchase_review.py"
LOOP_FIXTURES = PLUGIN_ROOT / "fixtures" / "loop-03"
RAW_FIXTURE = LOOP_FIXTURES / "live-search-first-acquisition.json"
SELECTION_FIXTURE = LOOP_FIXTURES / "selected-review.json"

sys.path.insert(0, str(PLUGIN_ROOT / "scripts"))

from tour_purchase_review_core.acquisition_card import _statement_lines  # noqa: E402


class AcquisitionCliIntegrationTest(unittest.TestCase):
    maxDiff = None

    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.temp_dir = Path(self.temporary.name)
        self.state = self.temp_dir / "review-state.json"

    def run_json(
        self,
        *arguments: object,
        succeeds: bool = True,
    ) -> tuple[dict, subprocess.CompletedProcess[str]]:
        process = subprocess.run(
            [sys.executable, str(CLI), *(str(argument) for argument in arguments)],
            cwd=PLUGIN_ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        if succeeds:
            self.assertEqual(process.returncode, 0, process.stderr)
            return json.loads(process.stdout), process
        self.assertNotEqual(process.returncode, 0, process.stdout)
        return json.loads(process.stderr), process

    def run_text(self, *arguments: object) -> str:
        process = subprocess.run(
            [sys.executable, str(CLI), *(str(argument) for argument in arguments)],
            cwd=PLUGIN_ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(process.returncode, 0, process.stderr)
        return process.stdout

    def test_validate_acquisition_replays_live_receipt(self) -> None:
        canonical, _ = self.run_json(
            "validate-acquisition",
            "--bundle",
            RAW_FIXTURE,
        )
        self.assertEqual(canonical["acquisition_schema_version"], "1.0")
        self.assertEqual(canonical["canonical_request"]["requested_date"], "2026-08-01")
        self.assertEqual(canonical["canonical_request"]["requested_quantity"], 2)
        self.assertEqual(len(canonical["candidates"]), 1)

    def test_show_shortlist_is_user_facing_and_keeps_price_boundaries(self) -> None:
        shortlist = self.run_text(
            "show-shortlist",
            "--bundle",
            RAW_FIXTURE,
        )
        self.assertIn("# 날짜 기준 후보 판정", shortlist)
        self.assertIn("2026-08-01 · 2명", shortlist)
        self.assertIn("캐녀닝 계곡점프", shortlist)
        self.assertIn("예약 확정 아님", shortlist)
        self.assertIn("검색 화면 시작가", shortlist)
        self.assertIn("옵션 단가", shortlist)
        self.assertIn("2명 단순 계산", shortlist)
        self.assertIn("결제 총액이 아닙니다", shortlist)
        self.assertIn("### 확인됨", shortlist)
        self.assertIn("### 명시적 충돌", shortlist)
        self.assertIn("### 결제 전 확인 필요", shortlist)
        self.assertIn("**더 검토**", shortlist)
        self.assertIn("**보류**", shortlist)
        self.assertIn("**제외**", shortlist)

        # The product URL is the only place its gid appears; audit IDs and paths
        # are not part of the rendered traveler surface.
        self.assertEqual(shortlist.count("3153585"), 1)
        self.assertNotIn("220695", shortlist)
        self.assertNotIn("51826", shortlist)
        self.assertNotIn("adult-1", shortlist)
        self.assertNotIn("adult-2", shortlist)
        self.assertNotIn("source_digest", shortlist)
        self.assertNotIn("canonical_digest", shortlist)
        self.assertNotIn("$.calls", shortlist)

    def test_shortlist_collapses_repeated_user_facing_conflicts(self) -> None:
        lines = _statement_lines(
            [
                {"kind": "minimum_purchase_quantity_not_met", "option_id": "one"},
                {"kind": "minimum_purchase_quantity_not_met", "option_id": "two"},
            ],
            "현재 응답에서 명시된 충돌이 없습니다.",
        )
        self.assertEqual(
            lines,
            ["- 일행 수가 일부 옵션의 최소 구매 수량보다 적습니다."],
        )

    def test_show_shortlist_does_not_present_unavailable_date_as_an_exposed_option(self) -> None:
        bundle = json.loads(RAW_FIXTURE.read_text(encoding="utf-8"))
        options_call = next(call for call in bundle["calls"] if call["tool"] == "getTnaOptions")
        raw_text = options_call["raw_response"]["content"][0]["text"]
        raw_options = json.loads(raw_text)
        raw_options["isRequestedDateAvailable"] = False
        raw_options["hasAvailableOptions"] = False
        raw_options["options"] = []
        raw_options["availabilityMessage"] = "요청 날짜에 예약 가능한 옵션이 없습니다."
        options_call["raw_response"]["content"][0]["text"] = json.dumps(
            raw_options,
            ensure_ascii=False,
        )
        unavailable_bundle = self.temp_dir / "unavailable-date.json"
        unavailable_bundle.write_text(
            json.dumps(bundle, ensure_ascii=False),
            encoding="utf-8",
        )

        shortlist = self.run_text(
            "show-shortlist",
            "--bundle",
            unavailable_bundle,
        )
        self.assertIn("명시적 충돌 있음", shortlist)
        self.assertIn("추가 검토 가능한 옵션을 확인하지 못함", shortlist)
        self.assertIn("추가 검토할 수 있는 옵션이 없습니다", shortlist)
        self.assertIn("추가 검토 가능한 후보가 없습니다", shortlist)
        self.assertNotIn("옵션이 조회됨", shortlist)
        self.assertNotIn("옵션 단가", shortlist)
        self.assertNotIn("더 검토 / 보류 / 제외", shortlist)

    def test_start_review_from_acquisition_creates_schema_1_1_state(self) -> None:
        state, _ = self.run_json(
            "start-review-from-acquisition",
            "--bundle",
            RAW_FIXTURE,
            "--selection",
            SELECTION_FIXTURE,
            "--state",
            self.state,
        )
        self.assertTrue(self.state.is_file())
        self.assertEqual(state["schema_version"], "1.1")
        self.assertEqual(state["scope"]["date"], "2026-08-01")
        self.assertEqual(len(state["scope"]["participant_ids"]), 2)
        self.assertEqual(
            state["review_input"]["acquisition_provenance"]["bundle_reference"],
            str(RAW_FIXTURE.resolve()),
        )
        self.assertEqual(
            state["review_input"]["acquisition_provenance"]["entry"]["user_input_provenance"],
            json.loads(RAW_FIXTURE.read_text(encoding="utf-8"))["entry"]["user_input_provenance"],
        )

    def test_invalid_selection_does_not_create_state_and_existing_state_is_not_overwritten(self) -> None:
        invalid_selection = json.loads(SELECTION_FIXTURE.read_text(encoding="utf-8"))
        invalid_selection["option_id"] = "not-a-real-option"
        invalid_path = self.temp_dir / "invalid-selection.json"
        invalid_path.write_text(
            json.dumps(invalid_selection, ensure_ascii=False),
            encoding="utf-8",
        )
        error, _ = self.run_json(
            "start-review-from-acquisition",
            "--bundle",
            RAW_FIXTURE,
            "--selection",
            invalid_path,
            "--state",
            self.state,
            succeeds=False,
        )
        self.assertEqual(error["error"]["code"], "VALIDATION_ERROR")
        self.assertEqual(error["error"]["path"], "$.option_id")
        self.assertFalse(self.state.exists())

        self.run_json(
            "start-review-from-acquisition",
            "--bundle",
            RAW_FIXTURE,
            "--selection",
            SELECTION_FIXTURE,
            "--state",
            self.state,
        )
        before = self.state.read_bytes()
        overwrite_error, _ = self.run_json(
            "start-review-from-acquisition",
            "--bundle",
            RAW_FIXTURE,
            "--selection",
            SELECTION_FIXTURE,
            "--state",
            self.state,
            succeeds=False,
        )
        self.assertEqual(overwrite_error["error"]["code"], "STATE_ALREADY_EXISTS")
        self.assertEqual(self.state.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
