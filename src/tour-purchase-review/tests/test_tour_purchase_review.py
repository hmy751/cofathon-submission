from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


PLUGIN_ROOT = Path(__file__).resolve().parents[1]
CLI = PLUGIN_ROOT / "scripts" / "tour_purchase_review.py"
FIXTURES = PLUGIN_ROOT / "fixtures" / "loop-01"
START_INPUT = FIXTURES / "start-input.json"
APPROVAL = FIXTURES / "approval.json"
DERIVED_APPROVAL = FIXTURES / "derived-condition-approval.json"
sys.path.insert(0, str(PLUGIN_ROOT / "scripts"))

from tour_purchase_review_core import ContractError, create_state, update_state


def direct_requirement_origin(desired: dict) -> dict:
    return {
        "kind": "desired_experience",
        "source_id": desired["desired_experience_id"],
        "direct_requirement": {
            "statement": desired["statement"],
            "provenance": copy.deepcopy(desired["provenance"]),
        },
    }


class TourPurchaseReviewIntegrationTest(unittest.TestCase):
    maxDiff = None

    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.temp_dir = Path(self.temporary.name)
        self.state = self.temp_dir / "review-state.json"

    def run_cli(self, *arguments: object, succeeds: bool = True) -> tuple[dict, subprocess.CompletedProcess[str]]:
        command = [sys.executable, str(CLI), *(str(argument) for argument in arguments)]
        process = subprocess.run(
            command,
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

    def start_review(self, input_path: Path = START_INPUT) -> dict:
        state, _ = self.run_cli(
            "start-review",
            "--input",
            input_path,
            "--state",
            self.state,
        )
        return state

    def approve_questions(
        self,
        expected_revision: int | None = None,
        approval_path: Path = APPROVAL,
    ) -> dict:
        current = self.show()
        if current["derived_condition_approval"]["status"] == "pending":
            current = self.approve_derived_conditions()
        if expected_revision is None:
            expected_revision = current["state_revision"]
        state, _ = self.run_cli(
            "approve-questions",
            "--state",
            self.state,
            "--approval",
            approval_path,
            "--expected-revision",
            expected_revision,
        )
        return state

    def approve_derived_conditions(
        self,
        expected_revision: int = 0,
        approval_path: Path = DERIVED_APPROVAL,
    ) -> dict:
        state, _ = self.run_cli(
            "approve-derived-conditions",
            "--state",
            self.state,
            "--approval",
            approval_path,
            "--expected-revision",
            expected_revision,
        )
        return state

    def apply_reply(self, fixture_name: str, expected_revision: int = 2) -> dict:
        state, _ = self.run_cli(
            "apply-seller-reply",
            "--state",
            self.state,
            "--reply",
            FIXTURES / fixture_name,
            "--expected-revision",
            expected_revision,
        )
        return state

    def show(self) -> dict:
        state, _ = self.run_cli("show", "--state", self.state)
        return state

    def show_card(self) -> str:
        process = subprocess.run(
            [sys.executable, str(CLI), "show-card", "--state", str(self.state)],
            cwd=PLUGIN_ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(process.returncode, 0, process.stderr)
        return process.stdout

    def test_schema_1_0_inputs_are_rejected_with_explicit_compatibility_error(self) -> None:
        legacy_state_path = self.temp_dir / "legacy-schema-1.0-state.json"
        legacy_state_path.write_text(
            json.dumps(
                {
                    "schema_version": "1.0",
                    "review_id": "legacy-review",
                    "state_revision": 2,
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        before = legacy_state_path.read_bytes()
        state_error, _ = self.run_cli(
            "show",
            "--state",
            legacy_state_path,
            succeeds=False,
        )
        self.assertEqual(
            state_error["error"]["code"],
            "UNSUPPORTED_SCHEMA_VERSION",
        )
        self.assertEqual(state_error["error"]["path"], "$state.schema_version")
        self.assertIn("schema 1.0", state_error["error"]["message"])
        self.assertIn("schema 1.1", state_error["error"]["message"])
        self.assertIn("does not migrate", state_error["error"]["message"])
        self.assertEqual(legacy_state_path.read_bytes(), before)

        legacy_input = json.loads(START_INPUT.read_text(encoding="utf-8"))
        legacy_input["schema_version"] = "1.0"
        legacy_input_path = self.temp_dir / "legacy-schema-1.0-input.json"
        legacy_input_path.write_text(
            json.dumps(legacy_input, ensure_ascii=False),
            encoding="utf-8",
        )
        input_error, _ = self.run_cli(
            "start-review",
            "--input",
            legacy_input_path,
            "--state",
            self.state,
            succeeds=False,
        )
        self.assertEqual(
            input_error["error"]["code"],
            "UNSUPPORTED_SCHEMA_VERSION",
        )
        self.assertEqual(input_error["error"]["path"], "$.schema_version")
        self.assertFalse(self.state.exists())

    def test_existing_schema_1_1_state_still_reloads(self) -> None:
        started = self.start_review()
        state, _ = self.run_cli("show", "--state", self.state)
        self.assertEqual(state["schema_version"], "1.1")
        self.assertEqual(state["state_revision"], 0)
        self.assertEqual(state["review_id"], started["review_id"])
        self.assertEqual(state, started)

    def test_legacy_schema_1_1_pending_projection_reloads_as_neutral(self) -> None:
        started = self.start_review()
        legacy = copy.deepcopy(started)
        raw = legacy["review_input"]["conditions"][1]
        current = legacy["conditions"][1]
        for field in (
            "authority",
            "initial_status",
            "current_status",
            "evidence",
            "missing_evidence",
        ):
            if field in raw:
                current[field] = copy.deepcopy(raw[field])
            else:
                current.pop(field, None)
        self.assertEqual(current["current_status"], "needs_seller")
        self.assertIn("missing_evidence", current)

        legacy_path = self.temp_dir / "legacy-schema-1.1-pending-state.json"
        legacy_path.write_text(
            json.dumps(legacy, ensure_ascii=False),
            encoding="utf-8",
        )
        before = legacy_path.read_bytes()
        reloaded, _ = self.run_cli("show", "--state", legacy_path)
        reloaded_current = reloaded["conditions"][1]
        self.assertEqual(reloaded_current["authority"], "unknown")
        self.assertEqual(reloaded_current["initial_status"], "indeterminate")
        self.assertEqual(reloaded_current["current_status"], "indeterminate")
        self.assertNotIn("evidence", reloaded_current)
        self.assertNotIn("missing_evidence", reloaded_current)
        self.assertEqual(legacy_path.read_bytes(), before)

    def test_source_closed_direct_desired_requirement_appears_in_card(self) -> None:
        payload = json.loads(START_INPUT.read_text(encoding="utf-8"))
        desired = copy.deepcopy(payload["desired_experiences"][0])
        payload["desired_experiences"] = []
        payload["conditions"] = [
            condition
            for condition in payload["conditions"]
            if condition["origin"]["kind"] != "desired_experience"
        ]
        remaining_condition_ids = {
            condition["condition_id"] for condition in payload["conditions"]
        }
        payload["questions"] = [
            question
            for question in payload["questions"]
            if question["condition_id"] in remaining_condition_ids
        ]
        desired["desired_experience_id"] = "desired-kawasan-full-course"
        desired["statement"] = "상품에 적힌 가와산 풀코스를 원한다."
        payload["desired_experiences"] = [desired]
        evidence_statement = "공개 상품은 가와산 풀코스 어드벤처 캐녀닝을 명시한다."
        payload["conditions"].append(
            {
                "condition_id": "condition-kawasan-full-course",
                "statement": desired["statement"],
                "origin": direct_requirement_origin(desired),
                "authority": "product_snapshot",
                "evidence": [
                    {
                        "source_kind": "myrealtrip_mcp_product_detail",
                        "reference": (
                            "product_snapshot excerpt: 가와산 풀코스 어드벤처 "
                            "캐녀닝"
                        ),
                        "statement": evidence_statement,
                    }
                ],
                "scope": copy.deepcopy(payload["scope"]),
                "purchase_critical": True,
                "initial_status": "satisfied",
                "current_status": "satisfied",
            }
        )
        input_path = self.temp_dir / "live-direct-source-closed.json"
        input_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

        started = self.start_review(input_path)
        direct = started["conditions"][-1]
        self.assertEqual(started["phase"], "question_approval_pending")
        self.assertEqual(started["derived_condition_approval"]["status"], "not_required")
        self.assertEqual(direct["confirmation"]["status"], "not_required")
        self.assertEqual(direct["current_status"], "satisfied")
        self.assertEqual(
            direct["origin"]["direct_requirement"]["provenance"],
            desired["provenance"],
        )
        card = self.show_card()
        self.assertIn(desired["statement"], card)
        self.assertIn(evidence_statement, card)
        self.assertIn("## 확인된 근거", card)
        self.assertEqual(self.show(), started)

    def test_lossless_direct_split_keeps_independent_criticality(self) -> None:
        payload = json.loads(START_INPUT.read_text(encoding="utf-8"))
        locked_excerpt = "상품에 적힌 가와산 풀코스와 캐녀닝 구간 영어 인솔을 원한다."
        shared_provenance = {
            "kind": "controlled_fixture",
            "source_ref": "locked-common-natural-language-input",
            "excerpt": locked_excerpt,
        }
        full_course = {
            "desired_experience_id": "desired-kawasan-full-course",
            "statement": "상품에 적힌 가와산 풀코스를 원한다.",
            "non_negotiable_reason": "풀코스를 제공하지 못하면 다른 상품을 검토한다.",
            "provenance": copy.deepcopy(shared_provenance),
        }
        english_guide = {
            "desired_experience_id": "desired-canyoning-english-guide",
            "statement": "상품에 적힌 캐녀닝 구간 영어 인솔을 원한다.",
            "non_negotiable_reason": "단순 선호이며 다른 상품 전환의 필수 조건은 아니다.",
            "provenance": copy.deepcopy(shared_provenance),
        }
        payload["personal_conditions"] = []
        payload["desired_experiences"] = [full_course, english_guide]
        payload["conditions"] = [
            {
                "condition_id": "condition-kawasan-full-course",
                "statement": full_course["statement"],
                "origin": direct_requirement_origin(full_course),
                "authority": "product_snapshot",
                "evidence": [
                    {
                        "source_kind": "controlled_product_snapshot",
                        "reference": "product_snapshot excerpt: 가와산 풀코스",
                        "statement": "상품 snapshot은 가와산 풀코스 제공을 명시한다.",
                    }
                ],
                "scope": copy.deepcopy(payload["scope"]),
                "purchase_critical": True,
                "initial_status": "satisfied",
                "current_status": "satisfied",
            },
            {
                "condition_id": "condition-canyoning-english-guide",
                "statement": english_guide["statement"],
                "origin": direct_requirement_origin(english_guide),
                "authority": "product_snapshot",
                "evidence": [
                    {
                        "source_kind": "controlled_product_snapshot",
                        "reference": "product_snapshot excerpt: 캐녀닝 영어 인솔",
                        "statement": "상품 snapshot은 캐녀닝 구간 영어 인솔을 명시한다.",
                    }
                ],
                "scope": copy.deepcopy(payload["scope"]),
                "purchase_critical": False,
                "initial_status": "satisfied",
                "current_status": "satisfied",
            },
        ]
        payload["questions"] = []
        input_path = self.temp_dir / "lossless-direct-split.json"
        input_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

        started = self.start_review(input_path)
        self.assertEqual(started["decision"]["action"], "buy")
        self.assertTrue(started["conditions"][0]["purchase_critical"])
        self.assertFalse(started["conditions"][1]["purchase_critical"])
        for condition, desired in zip(
            started["conditions"],
            (full_course, english_guide),
            strict=True,
        ):
            self.assertEqual(condition["statement"], desired["statement"])
            self.assertEqual(
                condition["origin"]["direct_requirement"]["provenance"],
                desired["provenance"],
            )
        card = self.show_card()
        self.assertIn("상품 snapshot은 가와산 풀코스 제공을 명시한다.", card)
        self.assertIn("상품 snapshot은 캐녀닝 구간 영어 인솔을 명시한다.", card)

        english_condition = payload["conditions"][1]
        english_condition["initial_status"] = "unsatisfied"
        english_condition["current_status"] = "unsatisfied"
        english_condition["evidence"][0]["statement"] = (
            "상품 snapshot은 캐녀닝 구간 영어 인솔을 제공하지 않는다고 명시한다."
        )
        unsatisfied_input = self.temp_dir / "lossless-direct-split-unsatisfied.json"
        unsatisfied_input.write_text(
            json.dumps(payload, ensure_ascii=False),
            encoding="utf-8",
        )
        self.state = self.temp_dir / "lossless-direct-split-unsatisfied-state.json"
        unsatisfied = self.start_review(unsatisfied_input)
        self.assertEqual(unsatisfied["decision"]["action"], "buy")
        self.assertEqual(unsatisfied["decision"]["unsatisfied_condition_ids"], [])
        self.assertIn(
            "condition-canyoning-english-guide",
            unsatisfied["decision"]["noncritical_condition_ids"],
        )
        unsatisfied_card = self.show_card()
        self.assertIn("캐녀닝 구간 영어 인솔", unsatisfied_card)
        self.assertIn("불충족", unsatisfied_card)
        self.assertNotIn("다른 상품 검토", unsatisfied_card)

    def test_direct_desired_needs_seller_skips_ai_gate_but_keeps_question_gate(self) -> None:
        payload = json.loads(START_INPUT.read_text(encoding="utf-8"))
        desired = payload["desired_experiences"][0]
        condition = payload["conditions"][1]
        condition["statement"] = desired["statement"]
        condition["origin"] = direct_requirement_origin(desired)
        direct_question = (
            "같은 상품·날짜·인원·옵션에서 오슬롭 방문 뒤에도 가와산에서 "
            "서두르지 않고 물놀이를 경험할 수 있는 일정인지 확인해 주세요."
        )
        payload["questions"][1]["text"] = direct_question
        input_path = self.temp_dir / "direct-needs-seller.json"
        input_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

        started = self.start_review(input_path)
        self.assertEqual(started["phase"], "question_approval_pending")
        self.assertEqual(started["derived_condition_approval"]["status"], "not_required")
        self.assertEqual(started["conditions"][1]["confirmation"]["status"], "not_required")
        self.assertEqual(started["questions"][1]["reviewed_text"], direct_question)
        self.assertEqual(started["questions"][1]["approval"]["status"], "pending")
        self.assertIsNone(started["questions"][1]["approval"]["seller_message"])

        approval = {
            "schema_version": "1.1",
            "approval_id": "approval-direct-needs-seller",
            "recorded_at": "2026-07-17T09:05:00+09:00",
            "decisions": [
                {"question_id": question["question_id"], "action": "approve"}
                for question in payload["questions"]
            ],
        }
        approval_path = self.temp_dir / "direct-question-approval.json"
        approval_path.write_text(json.dumps(approval, ensure_ascii=False), encoding="utf-8")
        approved = self.approve_questions(
            expected_revision=0,
            approval_path=approval_path,
        )
        direct_seller_message = approved["questions"][1]["approval"]["seller_message"]
        self.assertIn(direct_question, direct_seller_message)
        self.assertIn("세부 오슬롭·가와산 투어", direct_seller_message)
        self.assertIn("날짜: 2026-08-20", direct_seller_message)
        self.assertIn("인원: 2명", direct_seller_message)
        self.assertNotIn("myrealtrip-offer-42884", direct_seller_message)
        self.assertNotIn("adult-1", direct_seller_message)
        self.assertNotIn("child-1", direct_seller_message)
        self.assertEqual(approved["questions"][1]["approval"]["status"], "active")

    def test_mixed_review_only_requires_condition_approval_for_ai_derived(self) -> None:
        payload = json.loads(START_INPUT.read_text(encoding="utf-8"))
        direct_desired = {
            "desired_experience_id": "desired-english-guide",
            "statement": "상품에 적힌 캐녀닝 구간 영어 인솔을 원한다.",
            "non_negotiable_reason": "영어 인솔을 제공하지 않으면 다른 상품을 검토한다.",
            "provenance": {
                "kind": "controlled_fixture",
                "source_ref": "mixed-review-input",
                "excerpt": "상품에 적힌 캐녀닝 구간 영어 인솔을 원한다.",
            },
        }
        payload["desired_experiences"].append(direct_desired)
        payload["conditions"].append(
            {
                "condition_id": "condition-direct-english-guide",
                "statement": direct_desired["statement"],
                "origin": direct_requirement_origin(direct_desired),
                "authority": "seller",
                "missing_evidence": {
                    "reason": "보존 상품 발췌에 영어 인솔 제공 여부가 없다.",
                    "needed_from": "seller",
                },
                "scope": copy.deepcopy(payload["scope"]),
                "purchase_critical": True,
                "initial_status": "needs_seller",
                "current_status": "needs_seller",
            }
        )
        payload["questions"].append(
            {
                "question_id": "question-direct-english-guide",
                "condition_id": "condition-direct-english-guide",
                "scope": copy.deepcopy(payload["scope"]),
                "text": "같은 상품·날짜·인원·옵션에서 캐녀닝 구간 영어 인솔을 제공하나요?",
                "conditional_branches": copy.deepcopy(
                    payload["questions"][0]["conditional_branches"]
                ),
            }
        )
        input_path = self.temp_dir / "mixed-direct-derived.json"
        input_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

        started = self.start_review(input_path)
        direct = started["conditions"][-1]
        direct_question = started["questions"][-1]
        self.assertEqual(started["phase"], "derived_condition_approval_pending")
        self.assertEqual(direct["confirmation"]["status"], "not_required")
        self.assertEqual(direct_question["approval"]["status"], "pending")
        self.assertIsNone(direct_question["approval"]["seller_message"])

        confirmed = self.approve_derived_conditions()
        decisions = confirmed["derived_condition_approval"]["raw_approval"]["decisions"]
        self.assertEqual(
            [decision["condition_id"] for decision in decisions],
            ["condition-kawasan-minimum-time"],
        )
        self.assertEqual(confirmed["conditions"][-1]["confirmation"]["status"], "not_required")
        self.assertEqual(confirmed["phase"], "question_approval_pending")

    def test_direct_requirement_cannot_bypass_ai_gate_with_mismatched_source(self) -> None:
        original = json.loads(START_INPUT.read_text(encoding="utf-8"))
        desired = original["desired_experiences"][0]

        valid_direct = copy.deepcopy(original)
        valid_direct["conditions"][1]["statement"] = desired["statement"]
        valid_direct["conditions"][1]["origin"] = direct_requirement_origin(desired)
        valid_direct["questions"][1]["text"] = "원하는 경험을 이 범위에서 제공하는지 확인해 주세요."

        wrong_source_statement = copy.deepcopy(valid_direct)
        wrong_source_statement["conditions"][1]["statement"] = "최소 90분이어야 한다."
        wrong_source_statement["conditions"][1]["origin"]["direct_requirement"][
            "statement"
        ] = "최소 90분이어야 한다."

        wrong_source_provenance = copy.deepcopy(valid_direct)
        wrong_source_provenance["conditions"][1]["origin"]["direct_requirement"][
            "provenance"
        ]["excerpt"] = "AI가 새로 만든 출처"

        rewritten_condition = copy.deepcopy(valid_direct)
        rewritten_condition["conditions"][1]["statement"] = "최소 90분이어야 한다."

        both_relationships = copy.deepcopy(valid_direct)
        both_relationships["conditions"][1]["origin"]["derived_operating_condition"] = {
            "statement": "최소 90분이어야 한다.",
            "derivation": "정성적 원문에서 수치를 새로 만들었다.",
        }

        for name, case in (
            ("source-statement", wrong_source_statement),
            ("source-provenance", wrong_source_provenance),
            ("condition-rewrite", rewritten_condition),
            ("both-relationships", both_relationships),
        ):
            with self.subTest(case=name):
                input_path = self.temp_dir / f"invalid-direct-{name}.json"
                state_path = self.temp_dir / f"invalid-direct-{name}-state.json"
                input_path.write_text(json.dumps(case, ensure_ascii=False), encoding="utf-8")
                error, _ = self.run_cli(
                    "start-review",
                    "--input",
                    input_path,
                    "--state",
                    state_path,
                    succeeds=False,
                )
                self.assertEqual(error["error"]["code"], "VALIDATION_ERROR")
                self.assertFalse(state_path.exists())

    def test_direct_requirement_provenance_is_replayed_on_reload(self) -> None:
        payload = json.loads(START_INPUT.read_text(encoding="utf-8"))
        desired = payload["desired_experiences"][0]
        payload["conditions"][1]["statement"] = desired["statement"]
        payload["conditions"][1]["origin"] = direct_requirement_origin(desired)
        payload["questions"][1]["text"] = "원하는 경험을 이 범위에서 제공하는지 확인해 주세요."
        input_path = self.temp_dir / "direct-replay.json"
        input_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        started = self.start_review(input_path)

        tampered_projection = copy.deepcopy(started)
        tampered_projection["conditions"][1]["origin"]["direct_requirement"][
            "provenance"
        ]["excerpt"] = "변조한 current provenance"

        tampered_input = copy.deepcopy(started)
        tampered_input["review_input"]["conditions"][1]["origin"]["direct_requirement"][
            "provenance"
        ]["excerpt"] = "변조한 input provenance"

        for name, state in (
            ("projection", tampered_projection),
            ("input", tampered_input),
        ):
            with self.subTest(case=name):
                state_path = self.temp_dir / f"tampered-direct-{name}.json"
                state_path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
                error, _ = self.run_cli(
                    "show",
                    "--state",
                    state_path,
                    succeeds=False,
                )
                self.assertEqual(error["error"]["code"], "VALIDATION_ERROR")

    def test_ai_proposal_is_audit_only_until_user_decides(self) -> None:
        started = self.start_review()
        desired = started["desired_experiences"][0]["statement"]
        proposed = started["review_input"]["conditions"][1]
        current = started["conditions"][1]
        question = started["questions"][1]

        self.assertIn("최소 90분", proposed["statement"])
        self.assertIn("최소 90분", started["review_input"]["questions"][1]["text"])
        self.assertEqual(current["statement"], desired)
        self.assertFalse(current["purchase_critical"])
        self.assertEqual(current["authority"], "unknown")
        self.assertEqual(current["initial_status"], "indeterminate")
        self.assertEqual(current["current_status"], "indeterminate")
        self.assertNotIn("evidence", current)
        self.assertNotIn("missing_evidence", current)
        self.assertEqual(current["confirmation"]["status"], "pending")
        self.assertEqual(
            started["decision"]["pending_user_definition_condition_ids"],
            ["condition-kawasan-minimum-time"],
        )
        self.assertEqual(
            started["decision"]["unresolved_condition_ids"],
            ["condition-child-helper-arrangement"],
        )
        self.assertNotIn(
            "condition-kawasan-minimum-time",
            started["decision"]["unresolved_condition_ids"],
        )
        self.assertNotIn("text", question)
        self.assertIsNone(question["reviewed_text"])
        self.assertIsNone(question["approval"]["seller_message"])

        current_projection = copy.deepcopy(started)
        current_projection.pop("review_input")
        self.assertNotIn("90분", json.dumps(current_projection, ensure_ascii=False))
        card = self.show_card()
        self.assertNotIn("90분", card)
        self.assertIn(desired, card)
        self.assertIn("사용자가 확인 기준을 정해야", card)

    def test_ai_derived_evidence_is_visible_only_after_approve_or_revise(self) -> None:
        evidence_statement = "PROPOSAL_EVIDENCE_MARKER: 가와산 체류 시간 원문"
        for action in ("approve", "revise", "reject"):
            with self.subTest(action=action):
                self.state = self.temp_dir / f"ai-evidence-{action}-state.json"
                payload = json.loads(START_INPUT.read_text(encoding="utf-8"))
                condition = payload["conditions"][1]
                condition.pop("missing_evidence")
                condition["authority"] = "product_snapshot"
                condition["evidence"] = [
                    {
                        "source_kind": "product_snapshot",
                        "reference": "product_snapshot excerpt: 가와산 체류 시간",
                        "statement": evidence_statement,
                    }
                ]
                condition["initial_status"] = "satisfied"
                condition["current_status"] = "satisfied"
                payload["questions"] = [
                    question
                    for question in payload["questions"]
                    if question["condition_id"] != "condition-kawasan-minimum-time"
                ]
                input_path = self.temp_dir / f"ai-evidence-{action}-input.json"
                input_path.write_text(
                    json.dumps(payload, ensure_ascii=False),
                    encoding="utf-8",
                )

                started = self.start_review(input_path)
                current = started["conditions"][1]
                raw = started["review_input"]["conditions"][1]
                current_projection = copy.deepcopy(started)
                current_projection.pop("review_input")
                serialized_projection = json.dumps(
                    current_projection,
                    ensure_ascii=False,
                )
                self.assertNotIn("90분", serialized_projection)
                self.assertNotIn(evidence_statement, serialized_projection)
                self.assertEqual(current["authority"], "unknown")
                self.assertEqual(current["initial_status"], "indeterminate")
                self.assertEqual(current["current_status"], "indeterminate")
                self.assertNotIn("evidence", current)
                self.assertNotIn("missing_evidence", current)
                self.assertIn("90분", raw["statement"])
                self.assertEqual(raw["current_status"], "satisfied")
                self.assertEqual(raw["evidence"][0]["statement"], evidence_statement)
                pending_card = self.show_card()
                self.assertNotIn("90분", pending_card)
                self.assertNotIn(evidence_statement, pending_card)

                approval = {
                    "schema_version": "1.1",
                    "approval_id": f"ai-evidence-{action}-approval",
                    "recorded_at": "2026-07-17T09:03:00+09:00",
                    "decisions": [
                        {
                            "condition_id": "condition-kawasan-minimum-time",
                            "action": action,
                        }
                    ],
                }
                decision = approval["decisions"][0]
                if action == "revise":
                    decision["revised_statement"] = (
                        "해당 날짜와 옵션에서 가와산 물놀이 가능 시간이 최소 60분이다."
                    )
                elif action == "reject":
                    decision["reason"] = "분 단위 운영 기준을 사용하지 않기로 했다."
                approval_path = self.temp_dir / f"ai-evidence-{action}-approval.json"
                approval_path.write_text(
                    json.dumps(approval, ensure_ascii=False),
                    encoding="utf-8",
                )

                decided = self.approve_derived_conditions(approval_path=approval_path)
                decided_condition = decided["conditions"][1]
                decided_card = self.show_card()
                if action == "approve":
                    self.assertEqual(decided_condition["current_status"], "satisfied")
                    self.assertEqual(
                        decided_condition["evidence"][0]["statement"],
                        evidence_statement,
                    )
                    self.assertIn("90분", decided_card)
                    self.assertIn(evidence_statement, decided_card)
                elif action == "revise":
                    self.assertEqual(decided_condition["current_status"], "satisfied")
                    self.assertEqual(
                        decided_condition["evidence"][0]["statement"],
                        evidence_statement,
                    )
                    self.assertNotIn("90분", decided_card)
                    self.assertIn("60분", decided_card)
                    self.assertIn(evidence_statement, decided_card)
                else:
                    rejected_projection = copy.deepcopy(decided)
                    rejected_projection.pop("review_input")
                    serialized_rejected = json.dumps(
                        rejected_projection,
                        ensure_ascii=False,
                    )
                    self.assertNotIn("90분", serialized_rejected)
                    self.assertNotIn(evidence_statement, serialized_rejected)
                    self.assertEqual(decided_condition["authority"], "unknown")
                    self.assertEqual(
                        decided_condition["initial_status"],
                        "indeterminate",
                    )
                    self.assertEqual(
                        decided_condition["current_status"],
                        "indeterminate",
                    )
                    self.assertNotIn("evidence", decided_condition)
                    self.assertNotIn("missing_evidence", decided_condition)
                    self.assertNotIn("90분", decided_card)
                    self.assertNotIn(evidence_statement, decided_card)

    def test_user_revision_becomes_active_condition_provenance_and_seller_context(self) -> None:
        self.start_review()
        confirmed = self.approve_derived_conditions()
        condition = confirmed["conditions"][1]
        question = confirmed["questions"][1]

        self.assertEqual(
            condition["statement"],
            "해당 날짜와 옵션에서 가와산 물놀이 가능 시간이 최소 60분이다.",
        )
        self.assertTrue(condition["purchase_critical"])
        self.assertEqual(condition["authority"], "seller")
        self.assertEqual(condition["initial_status"], "needs_seller")
        self.assertEqual(condition["current_status"], "needs_seller")
        self.assertIn("missing_evidence", condition)
        self.assertEqual(condition["confirmation"]["status"], "confirmed")
        self.assertEqual(condition["confirmation"]["action"], "revise")
        self.assertEqual(
            condition["origin"]["approval_provenance"]["kind"],
            "user_condition_approval",
        )
        self.assertEqual(
            condition["origin"]["approval_provenance"]["approval_id"],
            "derived-condition-approval-loop-01-v1",
        )
        self.assertEqual(
            condition["origin"]["derived_operating_condition"]["statement"],
            condition["statement"],
        )
        self.assertNotIn("90분", json.dumps(condition, ensure_ascii=False))
        self.assertEqual(
            question["reviewed_text"],
            "가와산 물놀이에 실제로 쓸 수 있는 시간이 최소 60분인가요?",
        )
        self.assertIsNone(question["approval"]["seller_message"])

        approved = self.approve_questions()
        for active_question in approved["questions"]:
            message = active_question["approval"]["seller_message"]
            for expected in (
                "세부 오슬롭·가와산 투어",
                "2026-08-20",
                "인원: 2명",
                "oslob-kawasan-join-tour",
            ):
                self.assertIn(expected, message)
            for internal_identifier in (
                "myrealtrip-offer-42884",
                "adult-1",
                "child-1",
            ):
                self.assertNotIn(internal_identifier, message)
        revised_message = approved["questions"][1]["approval"]["seller_message"]
        self.assertIn("최소 60분", revised_message)
        self.assertNotIn("90분", revised_message)

    def test_question_approval_requires_ai_condition_decision(self) -> None:
        self.start_review()
        before = self.state.read_bytes()
        error, _ = self.run_cli(
            "approve-questions",
            "--state",
            self.state,
            "--approval",
            APPROVAL,
            "--expected-revision",
            0,
            succeeds=False,
        )
        self.assertEqual(
            error["error"]["code"],
            "DERIVED_CONDITION_APPROVAL_REQUIRED",
        )
        self.assertEqual(self.state.read_bytes(), before)

    def test_ai_condition_approval_is_idempotent_and_rejects_id_reuse(self) -> None:
        self.start_review()
        first = self.approve_derived_conditions()
        before = self.state.read_bytes()
        duplicate = self.approve_derived_conditions(expected_revision=0)
        self.assertEqual(duplicate, first)
        self.assertEqual(duplicate["state_revision"], 1)
        self.assertEqual(len(duplicate["history"]), 2)
        self.assertEqual(self.state.read_bytes(), before)

        changed = json.loads(DERIVED_APPROVAL.read_text(encoding="utf-8"))
        changed["decisions"][0]["revised_statement"] = "같은 ID의 다른 조건"
        changed_path = self.temp_dir / "changed-derived-approval.json"
        changed_path.write_text(json.dumps(changed, ensure_ascii=False), encoding="utf-8")
        error, _ = self.run_cli(
            "approve-derived-conditions",
            "--state",
            self.state,
            "--approval",
            changed_path,
            "--expected-revision",
            1,
            succeeds=False,
        )
        self.assertEqual(error["error"]["code"], "IDEMPOTENCY_KEY_REUSE")
        self.assertEqual(self.state.read_bytes(), before)

    def test_rejected_ai_condition_never_activates_a_seller_question(self) -> None:
        self.start_review()
        rejection = {
            "schema_version": "1.1",
            "approval_id": "derived-condition-rejection",
            "recorded_at": "2026-07-17T09:03:00+09:00",
            "decisions": [
                {
                    "condition_id": "condition-kawasan-minimum-time",
                    "action": "reject",
                    "reason": "원하는 경험을 분 단위 조건으로 바꾸지 않기로 했다.",
                }
            ],
        }
        rejection_path = self.temp_dir / "derived-rejection.json"
        rejection_path.write_text(json.dumps(rejection, ensure_ascii=False), encoding="utf-8")
        rejected = self.approve_derived_conditions(approval_path=rejection_path)
        self.assertEqual(rejected["conditions"][1]["confirmation"]["status"], "rejected")
        self.assertFalse(rejected["conditions"][1]["purchase_critical"])
        self.assertEqual(rejected["conditions"][1]["authority"], "unknown")
        self.assertEqual(rejected["conditions"][1]["initial_status"], "indeterminate")
        self.assertEqual(rejected["conditions"][1]["current_status"], "indeterminate")
        self.assertNotIn("evidence", rejected["conditions"][1])
        self.assertNotIn("missing_evidence", rejected["conditions"][1])
        self.assertEqual(rejected["questions"][1]["approval"]["status"], "not_applicable")
        self.assertIsNone(rejected["questions"][1]["approval"]["seller_message"])

        question_approval = {
            "schema_version": "1.1",
            "approval_id": "approval-after-derived-rejection",
            "recorded_at": "2026-07-17T09:05:00+09:00",
            "decisions": [
                {"question_id": "question-child-helper", "action": "approve"}
            ],
        }
        approval_path = self.temp_dir / "approval-after-rejection.json"
        approval_path.write_text(
            json.dumps(question_approval, ensure_ascii=False),
            encoding="utf-8",
        )
        approved = self.approve_questions(
            expected_revision=1,
            approval_path=approval_path,
        )
        active_ids = [
            question["question_id"]
            for question in approved["questions"]
            if question["approval"]["status"] == "active"
        ]
        self.assertEqual(active_ids, ["question-child-helper"])
        self.assertEqual(
            approved["decision"]["rejected_condition_ids"],
            ["condition-kawasan-minimum-time"],
        )

    def test_decision_card_shows_required_sections_and_reply_delta(self) -> None:
        self.start_review()
        self.approve_questions()
        self.apply_reply("reply-complete-compatible.json")
        before = self.state.read_bytes()
        card = self.show_card()
        self.assertEqual(self.state.read_bytes(), before)
        for heading in (
            "## 지금 할 일",
            "## 현재 판단",
            "## 판단 이유",
            "## 확인된 근거",
            "## 남은 미확정",
            "## 판매자에게 보낼 질문",
            "## 답변별 다음 판단",
            "## 판매자 답변 적용 전후",
            "## 현재 한계",
        ):
            self.assertIn(heading, card)
        self.assertIn(
            "날짜·인원·선택 옵션과 결제 화면의 최신 재고·최종 금액을 다시 확인",
            card,
        )
        self.assertIn("보류 → 구매 검토 가능", card)
        self.assertIn("판매자 답변 반영 결과: 수용 2개, 거부 0개", card)
        self.assertIn("현재 답변으로 닫히지 않은 판매자 질문이 없습니다.", card)
        for internal_identifier in (
            "loop-01-cebu-oslob-kawasan-synthetic-traveler",
            "myrealtrip-offer-42884",
            "adult-1",
            "child-1",
            "question-child-helper",
            "question-kawasan-time",
            "reply-complete-compatible",
            "claim-compatible-helper",
            "claim-compatible-kawasan",
            "revision",
        ):
            self.assertNotIn(internal_identifier, card)
        self.assertIn(
            "[세부 오슬롭·가와산 투어](https://www.myrealtrip.com/offers/42884)",
            card,
        )
        self.assertIn(
            "검토 기준: 2026-08-20 · 2명 · 선택 옵션: oslob-kawasan-join-tour",
            card,
        )

    def test_decision_card_keeps_only_questions_for_unresolved_conditions(self) -> None:
        self.start_review()
        self.approve_questions()
        self.apply_reply("reply-partial.json")
        card = self.show_card()
        self.assertNotIn(
            "필수 1:1 헬퍼를 판매자 측에서 배정할 수 있나요?",
            card,
        )
        self.assertIn("가와산 물놀이 가능 시간이 최소 60분인지 확인해 주세요.", card)
        self.assertIn("최소 60분", card)
        self.assertIn(
            "아직 닫히지 않은 판매자 질문에 답을 받아 이 검토에 이어 붙이세요.",
            card,
        )

    def test_decision_card_next_action_tracks_workflow_phase(self) -> None:
        self.start_review()
        self.assertIn(
            "AI가 정리한 확인 기준을 그대로 쓸지, 고칠지, 제외할지 먼저 정하세요.",
            self.show_card(),
        )

        self.approve_derived_conditions()
        question_pending_card = self.show_card()
        self.assertIn(
            "판매자에게 보낼 질문을 확인하고 승인·수정·제외하세요.",
            question_pending_card,
        )
        self.assertIn(
            "아래는 아직 전송되지 않은 질문 초안입니다.",
            question_pending_card,
        )
        self.assertIn(
            "가와산 물놀이에 실제로 쓸 수 있는 시간이 최소 60분인가요?",
            question_pending_card,
        )
        self.assertIn(
            "부분 답변·무응답·불명확 답변 → 보류",
            question_pending_card,
        )

        self.approve_questions()
        self.assertIn(
            "승인한 질문을 판매자에게 보내고, 받은 답변을 이 검토에 붙여넣으세요.",
            self.show_card(),
        )

    def test_decision_card_sends_explicit_failure_to_another_product(self) -> None:
        self.start_review()
        self.approve_questions()
        self.apply_reply("reply-complete-incompatible.json")
        card = self.show_card()
        self.assertIn(
            "결제에 중요한 조건과 맞지 않으므로 후보 목록으로 돌아가 다른 상품을 검토하세요.",
            card,
        )
        self.assertIn("**다른 상품 검토**", card)

    def test_reload_rejects_tampered_user_approval_provenance_and_seller_message(self) -> None:
        self.start_review()
        self.approve_questions()
        approved = self.show()

        changed_provenance = copy.deepcopy(approved)
        changed_provenance["conditions"][1]["origin"]["approval_provenance"][
            "approval_id"
        ] = "tampered-approval"

        changed_message = copy.deepcopy(approved)
        changed_message["questions"][1]["approval"]["seller_message"] = (
            "범위를 제거한 변조 질문"
        )

        for name, payload in (
            ("approval-provenance", changed_provenance),
            ("seller-message", changed_message),
        ):
            with self.subTest(case=name):
                path = self.temp_dir / f"tampered-{name}.json"
                path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
                error, _ = self.run_cli("show", "--state", path, succeeds=False)
                self.assertEqual(error["error"]["code"], "VALIDATION_ERROR")

    def test_start_persist_reload_approve_apply_reload(self) -> None:
        started = self.start_review()
        self.assertEqual(started["state_revision"], 0)
        self.assertEqual(started["phase"], "derived_condition_approval_pending")
        self.assertEqual(started["derived_condition_approval"]["status"], "pending")
        self.assertEqual(started["question_approval"]["status"], "pending")
        self.assertEqual(started["decision"]["action"], "hold")
        self.assertTrue(started["decision"]["requires_human_confirmation"])
        self.assertFalse(
            started["product_snapshot"]["provenance"]["is_current_live_product_evidence"]
        )
        personal = started["conditions"][0]["origin"]
        desired = started["review_input"]["conditions"][1]["origin"]
        self.assertEqual(personal["kind"], "personal_condition")
        self.assertNotIn("derived_operating_condition", personal)
        self.assertEqual(desired["kind"], "desired_experience")
        self.assertIn("derivation", desired["derived_operating_condition"])
        self.assertEqual(started["conditions"][1]["confirmation"]["status"], "pending")
        self.assertEqual(started["questions"][1]["approval"]["status"], "blocked_by_condition_confirmation")
        self.assertIsNone(started["questions"][1]["approval"]["seller_message"])
        self.assertEqual(self.show(), started)

        approved = self.approve_questions()
        self.assertEqual(approved["state_revision"], 2)
        self.assertEqual(approved["question_approval"]["status"], "completed")
        self.assertEqual(
            [question["approval"]["status"] for question in approved["questions"]],
            ["active", "active"],
        )
        self.assertEqual(approved["questions"][1]["approval"]["action"], "revise")
        self.assertIn("최소 60분", approved["questions"][1]["approval"]["seller_message"])
        self.assertNotIn("최소 90분", approved["questions"][1]["approval"]["seller_message"])

        applied = self.apply_reply("reply-complete-compatible.json")
        self.assertEqual(applied["state_revision"], 3)
        self.assertEqual(applied["decision"]["action"], "buy")
        self.assertTrue(applied["decision"]["requires_human_confirmation"])
        self.assertTrue(all(c["current_status"] == "satisfied" for c in applied["conditions"]))
        self.assertEqual(applied["history"][-1]["decision_before"]["action"], "hold")
        self.assertEqual(applied["history"][-1]["decision_after"]["action"], "buy")
        self.assertEqual(len(applied["history"][-1]["condition_changes"]), 2)
        self.assertEqual(self.show(), applied)

    def test_apply_before_approval_fails_without_state_change(self) -> None:
        self.start_review()
        before = self.state.read_bytes()
        error, _ = self.run_cli(
            "apply-seller-reply",
            "--state",
            self.state,
            "--reply",
            FIXTURES / "reply-complete-compatible.json",
            "--expected-revision",
            0,
            succeeds=False,
        )
        self.assertEqual(error["error"]["code"], "QUESTION_APPROVAL_REQUIRED")
        self.assertEqual(self.state.read_bytes(), before)

    def test_complete_incompatible_considers_another_product(self) -> None:
        self.start_review()
        self.approve_questions()
        applied = self.apply_reply("reply-complete-incompatible.json")
        self.assertEqual(applied["decision"]["action"], "consider_another_product")
        self.assertEqual(
            applied["decision"]["unsatisfied_condition_ids"],
            ["condition-child-helper-arrangement"],
        )
        self.assertEqual(applied["decision"]["unresolved_condition_ids"], [])
        statuses = {
            condition["condition_id"]: condition["current_status"]
            for condition in applied["conditions"]
        }
        self.assertEqual(
            statuses,
            {
                "condition-child-helper-arrangement": "unsatisfied",
                "condition-kawasan-minimum-time": "satisfied",
                "condition-not-arrival-day": "satisfied",
            },
        )
        self.assertTrue(
            all(audit["accepted"] for audit in applied["replies"][0]["claim_audit"])
        )
        self.assertEqual(len(applied["history"][-1]["condition_changes"]), 2)
        self.assertTrue(applied["decision"]["requires_human_confirmation"])

    def test_partial_and_no_response_each_hold(self) -> None:
        for fixture_name in ("reply-partial.json", "reply-no-response.json"):
            with self.subTest(fixture=fixture_name):
                with tempfile.TemporaryDirectory() as directory:
                    self.state = Path(directory) / "state.json"
                    self.start_review()
                    self.approve_questions()
                    applied = self.apply_reply(fixture_name)
                    self.assertEqual(applied["decision"]["action"], "hold")
                    statuses = {
                        condition["condition_id"]: condition["current_status"]
                        for condition in applied["conditions"]
                    }
                    if fixture_name == "reply-no-response.json":
                        self.assertEqual(applied["replies"][0]["claim_audit"], [])
                        self.assertEqual(applied["history"][-1]["condition_changes"], [])
                        self.assertEqual(
                            statuses,
                            {
                                "condition-child-helper-arrangement": "needs_seller",
                                "condition-kawasan-minimum-time": "needs_seller",
                                "condition-not-arrival-day": "satisfied",
                            },
                        )
                        self.assertEqual(
                            applied["decision"]["unresolved_condition_ids"],
                            [
                                "condition-child-helper-arrangement",
                                "condition-kawasan-minimum-time",
                            ],
                        )
                    else:
                        self.assertEqual(
                            statuses,
                            {
                                "condition-child-helper-arrangement": "satisfied",
                                "condition-kawasan-minimum-time": "needs_seller",
                                "condition-not-arrival-day": "satisfied",
                            },
                        )
                        self.assertEqual(
                            applied["decision"]["unresolved_condition_ids"],
                            ["condition-kawasan-minimum-time"],
                        )
                        self.assertTrue(applied["replies"][0]["claim_audit"][0]["accepted"])
                        self.assertEqual(
                            applied["history"][-1]["condition_changes"],
                            [
                                {
                                    "condition_id": "condition-child-helper-arrangement",
                                    "before": "needs_seller",
                                    "after": "satisfied",
                                }
                            ],
                        )
                    self.assertEqual(applied["history"][-1]["decision_before"]["action"], "hold")
                    self.assertEqual(applied["history"][-1]["decision_after"]["action"], "hold")

    def test_conflicting_claims_are_preserved_and_hold(self) -> None:
        self.start_review()
        self.approve_questions()
        applied = self.apply_reply("reply-conflict.json")
        condition = next(
            item
            for item in applied["conditions"]
            if item["condition_id"] == "condition-child-helper-arrangement"
        )
        self.assertEqual(condition["current_status"], "conflict")
        self.assertEqual(applied["decision"]["action"], "hold")
        self.assertEqual(
            {
                item["condition_id"]: item["current_status"]
                for item in applied["conditions"]
            },
            {
                "condition-child-helper-arrangement": "conflict",
                "condition-kawasan-minimum-time": "satisfied",
                "condition-not-arrival-day": "satisfied",
            },
        )
        audits = applied["replies"][0]["claim_audit"]
        helper_audits = [
            audit
            for audit in audits
            if audit["condition_id"] == "condition-child-helper-arrangement"
        ]
        self.assertEqual([audit["claim_status"] for audit in helper_audits], ["satisfied", "unsatisfied"])
        self.assertTrue(all(audit["accepted"] for audit in helper_audits))

    def test_conflict_across_replies_does_not_choose_latest(self) -> None:
        self.start_review()
        self.approve_questions()
        first = self.apply_reply("reply-partial.json")
        self.assertEqual(first["state_revision"], 3)
        second = self.apply_reply("reply-complete-incompatible.json", expected_revision=3)
        statuses = {item["condition_id"]: item["current_status"] for item in second["conditions"]}
        self.assertEqual(statuses["condition-child-helper-arrangement"], "conflict")
        self.assertEqual(statuses["condition-kawasan-minimum-time"], "satisfied")
        self.assertEqual(second["decision"]["action"], "hold")

    def test_duplicate_reply_is_noop_even_with_original_expected_revision(self) -> None:
        self.start_review()
        self.approve_questions()
        first = self.apply_reply("reply-complete-compatible.json")
        before = self.state.read_bytes()
        duplicate = self.apply_reply("reply-complete-compatible.json", expected_revision=1)
        self.assertEqual(duplicate, first)
        self.assertEqual(duplicate["state_revision"], 3)
        self.assertEqual(len(duplicate["replies"]), 1)
        self.assertEqual(len(duplicate["history"]), 4)
        self.assertEqual(self.state.read_bytes(), before)

    def test_same_reply_id_with_different_payload_is_rejected(self) -> None:
        self.start_review()
        self.approve_questions()
        self.apply_reply("reply-complete-compatible.json")
        changed = json.loads((FIXTURES / "reply-complete-compatible.json").read_text(encoding="utf-8"))
        changed["claims"][0]["statement"] = "같은 ID에 다른 내용"
        changed_path = self.temp_dir / "changed-reply.json"
        changed_path.write_text(json.dumps(changed, ensure_ascii=False), encoding="utf-8")
        before = self.state.read_bytes()
        error, _ = self.run_cli(
            "apply-seller-reply",
            "--state",
            self.state,
            "--reply",
            changed_path,
            "--expected-revision",
            2,
            succeeds=False,
        )
        self.assertEqual(error["error"]["code"], "IDEMPOTENCY_KEY_REUSE")
        self.assertEqual(self.state.read_bytes(), before)

    def test_stale_revision_fails_without_state_change(self) -> None:
        self.start_review()
        self.approve_questions()
        before = self.state.read_bytes()
        error, _ = self.run_cli(
            "apply-seller-reply",
            "--state",
            self.state,
            "--reply",
            FIXTURES / "reply-complete-compatible.json",
            "--expected-revision",
            0,
            succeeds=False,
        )
        self.assertEqual(error["error"]["code"], "REVISION_CONFLICT")
        self.assertEqual(self.state.read_bytes(), before)

    def test_scope_mismatch_is_audited_without_closing_condition(self) -> None:
        self.start_review()
        self.approve_questions()
        applied = self.apply_reply("reply-scope-mismatch.json")
        audit = applied["replies"][0]["claim_audit"][0]
        self.assertFalse(audit["accepted"])
        self.assertIn("claim_scope_mismatch_or_missing", audit["rejection_reasons"])
        self.assertEqual(applied["conditions"][0]["current_status"], "needs_seller")
        self.assertEqual(applied["decision"]["action"], "hold")
        self.assertEqual(applied["history"][-1]["condition_changes"], [])
        self.assertEqual(
            applied["decision"]["unresolved_condition_ids"],
            [
                "condition-child-helper-arrangement",
                "condition-kawasan-minimum-time",
            ],
        )

    def test_approval_retry_is_idempotent(self) -> None:
        self.start_review()
        first = self.approve_questions()
        before = self.state.read_bytes()
        duplicate = self.approve_questions(expected_revision=0)
        self.assertEqual(duplicate, first)
        self.assertEqual(duplicate["state_revision"], 2)
        self.assertEqual(len(duplicate["history"]), 3)
        self.assertEqual(self.state.read_bytes(), before)

    def test_no_active_question_rejects_reply(self) -> None:
        self.start_review()
        approval = json.loads(APPROVAL.read_text(encoding="utf-8"))
        approval["approval_id"] = "approval-delete-all"
        approval["decisions"] = [
            {
                "question_id": "question-child-helper",
                "action": "delete",
                "reason": "사용자가 질문을 보내지 않기로 결정했다."
            },
            {
                "question_id": "question-kawasan-time",
                "action": "delete",
                "reason": "사용자가 질문을 보내지 않기로 결정했다."
            },
        ]
        approval_path = self.temp_dir / "delete-approval.json"
        approval_path.write_text(json.dumps(approval, ensure_ascii=False), encoding="utf-8")
        self.approve_questions(approval_path=approval_path)
        before = self.state.read_bytes()
        error, _ = self.run_cli(
            "apply-seller-reply",
            "--state",
            self.state,
            "--reply",
            FIXTURES / "reply-complete-compatible.json",
            "--expected-revision",
            2,
            succeeds=False,
        )
        self.assertEqual(error["error"]["code"], "NO_ACTIVE_QUESTION")
        self.assertEqual(self.state.read_bytes(), before)

    def test_origin_and_question_contract_failures_do_not_create_state(self) -> None:
        original = json.loads(START_INPUT.read_text(encoding="utf-8"))
        cases: list[tuple[str, dict]] = []

        personal_borrow = copy.deepcopy(original)
        personal_borrow["conditions"][0]["origin"]["derived_operating_condition"] = {
            "statement": "빌려오면 안 되는 운영 조건",
            "derivation": "개인 조건 경로에 잘못 붙였다."
        }
        cases.append(("personal-borrow", personal_borrow))

        desired_without_derivation = copy.deepcopy(original)
        del desired_without_derivation["conditions"][1]["origin"]["derived_operating_condition"]
        cases.append(("desired-without-derivation", desired_without_derivation))

        missing_question = copy.deepcopy(original)
        missing_question["questions"].pop()
        cases.append(("missing-question", missing_question))

        missing_user_provenance = copy.deepcopy(original)
        del missing_user_provenance["desired_experiences"][0]["provenance"]
        cases.append(("missing-user-provenance", missing_user_provenance))

        for name, payload in cases:
            with self.subTest(case=name):
                input_path = self.temp_dir / f"{name}.json"
                state_path = self.temp_dir / f"{name}-state.json"
                input_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
                error, _ = self.run_cli(
                    "start-review",
                    "--input",
                    input_path,
                    "--state",
                    state_path,
                    succeeds=False,
                )
                self.assertEqual(error["error"]["code"], "VALIDATION_ERROR")
                self.assertFalse(state_path.exists())

    def test_non_seller_unknown_statuses_remain_unresolved(self) -> None:
        original = json.loads(START_INPUT.read_text(encoding="utf-8"))
        for status, authority in (
            ("needs_other_authority", "official_source"),
            ("indeterminate", "unknown"),
        ):
            with self.subTest(status=status):
                payload = copy.deepcopy(original)
                condition = payload["conditions"][2]
                condition["initial_status"] = status
                condition["current_status"] = status
                condition["authority"] = authority
                input_path = self.temp_dir / f"start-{status}.json"
                state_path = self.temp_dir / f"state-{status}.json"
                input_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
                state, _ = self.run_cli(
                    "start-review",
                    "--input",
                    input_path,
                    "--state",
                    state_path,
                )
                self.assertEqual(state["decision"]["action"], "hold")
                self.assertIn(
                    "condition-not-arrival-day",
                    state["decision"]["unresolved_condition_ids"],
                )

    def test_noncritical_condition_does_not_change_purchase_recommendation(self) -> None:
        original = json.loads(START_INPUT.read_text(encoding="utf-8"))
        for condition in original["conditions"]:
            condition["initial_status"] = "satisfied"
            condition["current_status"] = "satisfied"
        original["conditions"][2]["initial_status"] = "unsatisfied"
        original["conditions"][2]["current_status"] = "unsatisfied"
        original["conditions"][2]["purchase_critical"] = False
        original["questions"] = []
        input_path = self.temp_dir / "start-noncritical.json"
        state_path = self.temp_dir / "state-noncritical.json"
        input_path.write_text(json.dumps(original, ensure_ascii=False), encoding="utf-8")
        state, _ = self.run_cli(
            "start-review",
            "--input",
            input_path,
            "--state",
            state_path,
        )
        state, _ = self.run_cli(
            "approve-derived-conditions",
            "--state",
            state_path,
            "--approval",
            DERIVED_APPROVAL,
            "--expected-revision",
            0,
        )
        self.assertEqual(state["decision"]["action"], "buy")
        self.assertEqual(
            state["decision"]["noncritical_condition_ids"],
            ["condition-not-arrival-day"],
        )

    def test_show_rejects_tampered_immutable_state(self) -> None:
        self.start_review()
        tampered = json.loads(self.state.read_text(encoding="utf-8"))
        tampered["conditions"][0]["statement"] = "원본과 다른 조건"
        self.state.write_text(json.dumps(tampered, ensure_ascii=False), encoding="utf-8")
        error, _ = self.run_cli(
            "show",
            "--state",
            self.state,
            succeeds=False,
        )
        self.assertEqual(error["error"]["code"], "VALIDATION_ERROR")
        self.assertEqual(error["error"]["path"], "$state.conditions")

    def test_show_rejects_tampered_derived_state(self) -> None:
        self.start_review()
        approved = self.approve_questions()
        applied = self.apply_reply("reply-complete-compatible.json")

        changed_status_and_decision = copy.deepcopy(applied)
        changed_status_and_decision["conditions"][0]["current_status"] = "needs_seller"
        changed_status_and_decision["conditions"][1]["current_status"] = "needs_seller"
        changed_status_and_decision["decision"] = copy.deepcopy(approved["decision"])

        changed_audit = copy.deepcopy(applied)
        changed_audit["replies"][0]["claim_audit"][0]["accepted"] = False

        changed_history = copy.deepcopy(applied)
        changed_history["history"][-1]["decision_after"] = copy.deepcopy(approved["decision"])

        changed_phase = copy.deepcopy(applied)
        changed_phase["phase"] = "awaiting_seller_reply"

        changed_approval_projection = copy.deepcopy(applied)
        changed_approval_projection["questions"][0]["approval"]["approved_text"] = (
            "저장된 승인 원문과 다른 질문"
        )

        cases = {
            "condition-and-decision": changed_status_and_decision,
            "claim-audit": changed_audit,
            "history": changed_history,
            "phase": changed_phase,
            "approval-projection": changed_approval_projection,
        }
        for name, payload in cases.items():
            with self.subTest(case=name):
                tampered_path = self.temp_dir / f"tampered-{name}.json"
                tampered_path.write_text(
                    json.dumps(payload, ensure_ascii=False),
                    encoding="utf-8",
                )
                error, _ = self.run_cli(
                    "show",
                    "--state",
                    tampered_path,
                    succeeds=False,
                )
                self.assertEqual(error["error"]["code"], "VALIDATION_ERROR")

    def test_store_rejects_invalid_operation_result_before_write(self) -> None:
        started = self.start_review()

        invalid_create = copy.deepcopy(started)
        invalid_create["phase"] = "decision_review"
        invalid_path = self.temp_dir / "invalid-create.json"
        with self.assertRaises(ContractError):
            create_state(invalid_path, invalid_create)
        self.assertFalse(invalid_path.exists())

        before = self.state.read_bytes()

        def invalid_update(state: dict) -> tuple[dict, bool]:
            updated = copy.deepcopy(state)
            updated["phase"] = "decision_review"
            return updated, True

        with self.assertRaises(ContractError):
            update_state(self.state, invalid_update)
        self.assertEqual(self.state.read_bytes(), before)
        self.assertEqual(self.show(), started)

    def test_actual_seller_reply_source_kind_is_supported(self) -> None:
        self.start_review()
        self.approve_questions()
        actual = json.loads((FIXTURES / "reply-complete-compatible.json").read_text(encoding="utf-8"))
        actual["reply_id"] = "actual-seller-reply-1"
        actual["source_kind"] = "seller_reply"
        actual.pop("fixture_notice")
        actual["provenance"] = {
            "source_ref": "controlled-test-only-reference",
            "raw_text": "해당 날짜와 옵션에서 두 조건 모두 가능합니다."
        }
        actual_path = self.temp_dir / "actual-reply.json"
        actual_path.write_text(json.dumps(actual, ensure_ascii=False), encoding="utf-8")
        applied, _ = self.run_cli(
            "apply-seller-reply",
            "--state",
            self.state,
            "--reply",
            actual_path,
            "--expected-revision",
            2,
        )
        self.assertEqual(applied["replies"][0]["source_kind"], "seller_reply")
        self.assertEqual(applied["decision"]["action"], "buy")


if __name__ == "__main__":
    unittest.main()
