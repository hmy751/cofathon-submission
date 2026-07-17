# Loop 01 구현 기록 — 저장되는 구매 검토 세로 슬라이스

상태: **Loop 01 ACHIEVED / 구현·Codex host acceptance 통과**

## 구현 경로

source는 [`src/tour-purchase-review/`](../../../src/tour-purchase-review/)에 있다.

- `.codex-plugin/plugin.json` — Codex plugin manifest
- `skills/review-tour-purchase/` — 자연어 의미 해석, 질문 승인, 답변 적용 workflow와 상태 계약
- `scripts/tour_purchase_review.py` — `start-review`, `approve-questions`, `apply-seller-reply`, `show` CLI
- `scripts/tour_purchase_review_core/` — 구조·provenance 계약, 결정적 상태 전이, lock과 sibling temp + `os.replace` 원자 저장
- `fixtures/loop-01/` — 통제 start 입력, 질문 승인, 여섯 답변 상태
- `tests/test_tour_purchase_review.py` — CLI를 실제 process로 실행하는 통합 test

코드는 `src/`가 소유하고, 이 문서는 Loop 01 안에서 왜 이렇게 만들었고 무엇을 검증했는지 연결한다.

## 이 loop에서 실제로 쓴 작업·판별 흐름

1. **main이 계약을 고정했다.** `goal.md`에 이번 loop가 바꿀 상태, 두 기능, 저장 계약, 통제 fixture, 실제 입력 gate를 먼저 적고 같은 문장으로 실제 Codex Goal을 설정했다.
2. **구현 작업자에게 source 책임을 한정해 맡겼다.** 작업자는 `src/tour-purchase-review/`만 소유하고 `review-start → 저장·reload → 질문 승인 → seller-reply apply·reload`와 fixture·통합 test를 함께 구현했다. 다른 사람이 같은 worktree에서 작업 중이므로 다른 경로를 되돌리지 않는 조건을 붙였다.
3. **계약 검토자는 수정 없이 상태 계약을 검토했다.** 구현 작업자 아래의 read-only 검토자가 revision, idempotency, scope, 충돌, fixture 분기에서 빠질 계약을 먼저 보고했고, 작업자가 이를 구현에 반영했다.
4. **main이 결과를 통합 검증했다.** source와 문서를 직접 대조하고 test, plugin validator, skill validator를 실행했다. 작업자의 완료 보고만으로 통과시키지 않았다.
5. **독립 판별자가 Goal과 원자료를 다시 대조했다.** 판별자는 예상 결론 없이 `goal.md`, skill, 상태 계약, source, fixture, test에 직접 접근해 `supported / weak / contradicted / unsupported / residual risk`로 보고했다. 파일 수정 권한과 완료 결정 권한은 주지 않았다.
6. **main이 지적을 원자료로 재판정하고 교정했다.** 실제 결함인 상태 종류 누락, provenance 미강제, `purchase_critical` 미적용, reload 검증 부족, fixture assertion 부족을 고쳤고 test가 14개에서 17개로 늘었다. 이후 저장 상태를 다시 대조해 raw reply와 `claim_audit`·condition·decision을 함께 바꾸면 상대적 정합성 검사가 부족한 경로를 추가로 확인했다. 엔진과 reload가 같은 audit·상태 재계산 함수를 사용하게 바꾸고 approval·reply 원문부터 phase·revision·history까지 전체 projection을 replay하도록 고쳤다. 독립 재검토에서 operation 결과의 저장 직전 검증이 빠진 점도 확인해 `create_state`와 `update_state`의 원자 저장 경계에서 최종 상태를 재검증하고, 실패 시 파일 생성·기존 bytes 변경이 없음을 test로 고정했다. 현재 test는 19개다.
7. **loop 상태를 같은 Goal로 판정했다.** 구현 acceptance는 통과했지만 실제 상품·여행자·baseline 비교가 없으므로 전체 Loop 01은 `ACHIEVED`가 아니라 `CONTINUE`다.
8. **Codex host 검증 뒤 완료 경계를 바로잡았다.** personal marketplace 설치본의 명시·암묵 호출, 질문 승인 gate, 작업 간 복원과 세 판단 분기가 통과했다. 실제 Codex Goal은 기술 세로 슬라이스 완성이므로 `complete`로 닫고, 실제 입력·baseline 비교는 최상위 Goal의 남은 가치 검증으로 돌려 Loop 01을 `ACHIEVED`로 판정했다. 당시 7번 판정이 왜 바뀌었는지는 [종료 판정](./evidence/04-loop-01-closeout.md)에 남겼다.

작업자와 판별자는 서로 다른 역할이다. 작업자는 정해진 계약을 만족하는 source와 test를 만든다. 판별자는 source를 고치지 않고 Goal·원자료·실행 결과 사이의 불일치를 찾는다. main은 둘의 보고를 원자료와 대조해 수정 여부와 loop 상태를 결정하고, Goal의 완료 의미를 바꿔야 하면 사용자와 다시 합의한다.

이후 실제 입력 반복에서는 플러그인 결과를 보기 전에 사용자 직접 판단·고정 체크리스트·일반 LLM baseline을 먼저 고정한다. 그 뒤 같은 입력으로 플러그인을 실행하고, 판별자는 새로 발견된 조건이 원하는 경험에서 추적되는지, 상품 원문으로 이미 닫히지 않았는지, 판매자가 해당 상품·날짜·인원·옵션 범위에서 답할 수 있는지, 답에 따라 선택이 실제로 갈리는지를 검사한다. 실제 상품 snapshot·여행자 입력·baseline·실행 결과·판정은 이 loop 폴더에 남긴다.

## 통제 입력

2026-07-10에 로컬로 보존한 세부 오슬롭·가와산 상품 발췌와 합성 여행자를 사용했다.

- 개인 조건 — 만 10세 아동에게 필요한 1:1 헬퍼를 판매자가 해당 옵션에서 배정할 수 있는가
- 원하는 경험 — 가와산에서 서두르지 않고 물놀이하고 싶다
- 도출한 운영 조건 — 해당 날짜·옵션에서 가와산 물놀이 가능 시간이 최소 90분인가
- 이미 닫힌 조건 — 투어 날짜가 항공 도착 당일이 아님

이 fixture는 현재 라이브 상품을 다시 조회한 결과, 실제 사용자 입력, 실제 판매자 답변이 아니다. 구현 경로를 검증하는 통제 입력으로만 사용한다.

## 작동 상태

- review는 안정적인 ID, 현재 revision, 원본 입력, 개인 조건과 원하는 경험에서 나온 운영 조건의 서로 다른 origin, 상품 근거 또는 근거 없음, 권위, 정확한 scope, 질문, 승인, reply와 event history를 저장한다.
- 질문 승인 전 답변 적용과 활성 질문이 없는 답변 적용을 거부한다.
- 답변은 reply와 claim의 상품·날짜·참가자·옵션 scope를 각각 검사하고 수용·거부를 audit한다.
- 부분·무응답은 미확정을 유지하고, 상반 claim은 최신값을 고르지 않고 conflict로 남긴다.
- 같은 ID·같은 payload의 승인과 답변은 no-op, 같은 ID·다른 payload는 오류다. stale revision과 validation 실패는 기존 상태를 바꾸지 않는다.
- 결제 중요 condition만 구매 추천을 바꾸고, 부수 조건은 보존하되 추천을 바꾸지 않는다.
- 저장 상태를 다시 읽을 때 immutable 입력·condition·question, 승인 원문과 digest, reply 원문과 digest, 현재 decision, revision과 event 순서를 다시 검증한다.

## 첫 구현 뒤 확인한 결함과 교정

최초 14개 test가 통과한 뒤 source·Goal·skill을 독립 대조해 다음 결함을 확인했다.

- `다른 권위에서 확인`과 `현재 판단 불가`를 문서에는 두었지만 engine status에 없었다.
- 개인 조건·원하는 경험의 발화 provenance와 판매자 답변 원문·source reference가 구조상 강제되지 않았다.
- 최종 판단이 `purchase_critical`이 아닌 condition까지 집계했다.
- persisted state reload 검증이 top-level 자료형 확인에 머물렀다.
- fixture별 변경·불변 조건과 claim audit 검사가 일부 결과만 확인했다.

같은 Loop Goal을 유지한 채 상태 enum과 판단 우선순위를 고치고, 사용자·답변 provenance를 필수로 만들고, reload 검증과 fixture별 전후 검사를 확장했다.

## 검증 결과

```bash
python3 -B -m unittest discover -s src/tour-purchase-review/tests -p 'test*.py' -v
```

결과: **19개 test, 모두 통과**.

검사 범위는 다음과 같다.

- start → 저장·reload → 질문 승인 → 답변 적용·reload
- 승인 전 적용 거부와 활성 질문 없음 거부
- 무응답·완전 충족·완전 불충족·부분·충돌·범위 부족
- 한 답변 내부와 여러 답변 사이의 충돌
- reply와 approval idempotency
- 같은 ID의 다른 payload 거부
- stale revision에서 파일 불변
- 개인 조건과 운영 조건 origin 경계
- 다른 권위 확인·현재 판단 불가
- 결제 중요가 아닌 조건의 추천 비영향
- 사용자·답변 provenance 필수
- immutable 입력 변조 거부
- raw approval·reply에서 파생된 질문 승인, claim audit, condition 상태, decision, phase, revision, event history 불일치 거부
- 저장 직전 최종 상태가 유효하지 않을 때 새 state를 만들지 않고 기존 state bytes를 바꾸지 않음

plugin manifest와 skill은 각각 plugin validator와 skill quick validator를 통과했다. 기본 Python에는 validator가 요구한 `yaml` module이 없어 로컬에 이미 설치된 Python 3.11 환경으로 같은 validator를 실행했다. 이 차이는 plugin runtime 의존성이 아니라 검증 도구 실행 환경 차이다.

깨끗한 임시 상태에서 `검토 생성 → 질문 승인 → 답변 적용 → 새 process에서 reload`를 다시 실행해 `buy / hold / consider_another_product` 세 분기를 확인했다. 이어 personal marketplace에 설치한 cache를 새 Codex 작업에서 명시·암묵 호출하고, 질문 승인 전 정지, 같은 review의 답변 적용, 작업 간 복원, 세 판단 분기를 확인했다. source runtime과 Codex host 결과는 [플러그인 동작 검증](./evidence/03-plugin-behavior-verification.md)에 분리했다.

## 최상위 Goal에 남긴 실제 입력·가치 검증

구현·Codex host acceptance로 Loop 01은 닫혔다. 다음 항목은 없앤 것이 아니라 최상위 Goal의 실제 작동·가치 증거로 남겼다.

1. 현재 판매 상태와 원문을 다시 확인한 투어 한 건을 고정한다. 기존 fixture 상품 `42884`는 현재 `휴면중`임을 확인했고, 현행 대체 후보 `3409993`과 상세 근거는 [현재 상품 후보](./evidence/01-current-product-candidate.md)에 보존했다. 실제 여행 날짜·옵션을 받기 전에는 최종 입력으로 고정하지 않는다.
2. 실제 여행자의 날짜·인원·옵션·개인 조건·원하는 경험을 고정한다.
3. 플러그인 결과를 보기 전에 사용자 직접 판단·고정 체크리스트·일반 LLM baseline을 보존한다. 입력 순서·고정 체크리스트·일반 LLM prompt·독립 판정 기준은 [실제 입력·baseline 비교 절차](./evidence/02-actual-input-baseline-protocol.md)에 실제 입력 전에 고정했다.
4. 같은 입력을 플러그인에 실행한다.
5. baseline이 놓친 판매자 권위의 결제 중요 운영 조건과, 답에 따라 실제로 갈리는 다음 선택이 있는지 판정한다.

현행 상품 후보와 비교 절차는 준비됐지만 실제 여행자 원문과 사용자 직접 판단은 대신 만들 수 없다. 이는 다음 loop를 고를 때 비교할 남은 가치 검증이지 Loop 01의 구현·host 실행을 막는 상태가 아니다. 상세 종료 판정은 [Loop 01 종료 판정](./evidence/04-loop-01-closeout.md)에 남겼다.
