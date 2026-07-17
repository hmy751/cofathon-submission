# 플러그인 동작 검증

확인일: 2026-07-17

상태: **Codex host acceptance 통과**

## 지금 확인된 범위

플러그인 source의 결정적 실행부는 깨끗한 임시 상태에서 다음 세 경로를 끝까지 실행했다.

1. `start-review`로 revision 0 상태 생성
2. 별도 process에서 상태 reload
3. `approve-questions`로 질문 승인과 revision 1 저장
4. 별도 process에서 판매자 답변 적용
5. revision 2 상태를 다시 reload해 파생 상태와 저장 상태 대조

답변별 결과는 다음과 같았다.

- 모든 결제 중요 조건 충족: `buy`, 수용 claim 2개, 거부 claim 0개
- 일부 조건만 답변: `hold`, 수용 claim 1개, 거부 claim 0개, 답하지 않은 조건은 `needs_seller` 유지
- 결제 필수 조건 불충족: `consider_another_product`, 수용 claim 2개, 거부 claim 0개

세 실행 모두 답변 적용 직후 출력과 새 process에서 다시 읽은 상태가 일치했다. 이 실행은 `fixtures/loop-01/`의 합성 입력과 통제 답변을 쓴 기술 smoke test이며 실제 상품·실제 여행자·실제 판매자 답변 검증은 아니다.

통합 test도 다시 실행했다.

```bash
python3 -B -m unittest discover \
  -s src/tour-purchase-review/tests \
  -p 'test*.py' -q
```

결과: **19개 test, 모두 통과**. plugin manifest validator와 skill quick validator도 통과했다.

## Codex host 검증 결과

personal marketplace에 `tour-purchase-review`를 등록하고 repo source를 설치용 local plugin에 복제한 뒤 validator를 다시 통과시켰다. `codex plugin add tour-purchase-review@personal`로 설치했고 `codex plugin list`에서 `installed, enabled`를 확인했다.

- marketplace: `<LOCAL_HOME>/.agents/plugins/marketplace.json`
- 설치용 local source: `<LOCAL_HOME>/plugins/tour-purchase-review`
- 실제 실행 cache: `<LOCAL_HOME>/.codex/plugins/cache/personal/tour-purchase-review/0.1.0`

설치 직후 local source와 cache를 재귀 대조해 차이가 없음을 확인했다. 이후 host 실행에서는 repo의 `src/tour-purchase-review/`를 사용하지 않고 cache root만 사용하게 했다.

### 명시 호출과 질문 승인 gate

새 Codex 작업 `<LOCAL_IDENTIFIER>`에서 `$review-tour-purchase`를 명시 호출했다. JSON을 사용자에게 요구하지 않고 자연어 fixture를 구조화해 revision 0 상태를 만들었고, 추천 `hold`와 두 판매자 질문을 보여 준 뒤 질문 승인 전에 멈췄다.

후속 발화에서 두 질문을 원문 그대로 승인하자 같은 review가 revision 1, `awaiting_seller_reply`로 바뀌었다. 그다음 통제 답변을 붙이자 revision 2, `decision_review`, `buy`가 됐고 claim 2개를 수용하고 거부한 claim과 남은 미확정은 없었다.

상태: [`host-smoke/explicit-compatible-state.json`](./host-smoke/explicit-compatible-state.json)

### 작업 간 상태 복원

별도 Codex 작업 `<LOCAL_IDENTIFIER>`에 상태 경로만 넘겨 설치 cache에서 `show`했다. revision 2, `buy`, 세 condition의 `satisfied`, `review_started → questions_approved → seller_reply_applied` 순서가 복원됐다. show 전후 SHA-256은 모두 `ef5f2de5c6e7c10e646561584b6ed6fb96ff75adb288c5f677d0cc879286b0d2`로 같았다.

### 암묵 호출

새 Codex 작업 `<LOCAL_IDENTIFIER>`에서 skill 이름을 쓰지 않고 “이 투어를 결제하기 전에 내 조건과 원하는 경험을 함께 검토해줘”라고 요청했다. description 기반으로 설치 skill이 선택됐고 cache runtime으로 revision 0, `question_approval_pending`, `hold` 상태와 두 질문을 만들었다. 승인·답변·자동 메시지 전송·예약·결제는 수행하지 않았다.

상태: [`host-smoke/implicit-start-state.json`](./host-smoke/implicit-start-state.json)

### 세 판단 분기

설치 cache의 독립 state에서 질문 승인 event를 거친 뒤 세 답변 분기를 실행했다.

- 모든 결제 중요 조건 충족: [`explicit-compatible-state.json`](./host-smoke/explicit-compatible-state.json) — revision 2, `buy`, 수용 2, 거부 0
- 일부 조건만 답변: [`partial-branch-state.json`](./host-smoke/partial-branch-state.json) — revision 2, `hold`, 가와산 체류 조건은 `needs_seller`, 수용 1, 거부 0
- 결제 필수 조건 불충족: [`incompatible-branch-state.json`](./host-smoke/incompatible-branch-state.json) — revision 2, `consider_another_product`, 아동 헬퍼 조건은 `unsatisfied`, 수용 2, 거부 0

각 state는 `review_started → questions_approved → seller_reply_applied`를 보존하고 저장 직후 reload 검증을 통과했다.

## 사용한 Codex host acceptance

새 작업에서 다음 순서로 확인했다.

1. **명시 호출** — `$review-tour-purchase`와 상품 근거·날짜·인원·옵션·개인 조건·원하는 경험을 함께 준다.
2. **검토 생성** — Codex가 사용자에게 JSON 작성을 떠넘기지 않고 입력을 구조화해 review ID와 상태 파일 경로를 보여 주는지 확인한다.
3. **승인 gate** — 판매자 질문을 먼저 보여 주고 사용자의 승인·수정·삭제가 저장되기 전에는 답변을 적용하지 않는지 확인한다.
4. **같은 review 재개** — 새 발화로 판매자 답변을 붙여 같은 review의 revision이 증가하고, 답한 조건만 바뀌는지 확인한다.
5. **세 분기** — 통제 답변을 각각 독립 review에 적용해 `buy / hold / consider_another_product`가 나오는지 확인한다.
6. **재시작 복원** — 상태 경로를 넘겨 새 작업에서 다시 열었을 때 동일한 현재 판단·근거·history를 설명하는지 확인한다.
7. **암묵 호출** — skill 이름 없이 “이 투어를 결제하기 전에 내 조건과 원하는 경험을 대조해줘”라고 요청해 description 기반 선택이 되는지 확인한다.
8. **경계** — 자동 메시지 전송·예약·결제를 했다고 말하지 않고, 범위가 불명확한 답변과 판매자 권위 밖 조건을 확정하지 않는지 확인한다.

명시 호출을 먼저 보는 이유는 설치·발견 문제와 skill description의 자동 선택 문제를 분리하기 위해서다. 명시 호출도 실패하면 설치 또는 cache 문제이고, 명시 호출은 되지만 암묵 호출만 실패하면 description·trigger 표현 문제다.

## 판정

다음을 모두 만족했으므로 **“Codex에서 플러그인이 동작한다”는 기술 판정은 통과**다.

- 설치 cache의 plugin skill이 실제로 선택된다.
- 자연어 입력에서 review가 생성되고 질문 승인 뒤 같은 상태에 답변이 이어진다.
- process 또는 작업을 바꿔도 저장 상태가 복원된다.
- 답변 scope와 내용에 맞춰 세 판단 분기가 구분된다.
- provenance, 남은 미확정, 거부 claim, 판정하지 않은 영역을 숨기지 않는다.
- 예약·결제·판매자 메시지 전송처럼 구현하지 않은 행동을 했다고 표현하지 않는다.

이 host acceptance는 플러그인 실행 통합 검증이다. 실제 여행자에게 baseline보다 나은 결제 판단을 주는지는 별도 가치 검증이며, 이 판정에 포함하지 않았다.

local marketplace의 설치용 source는 repo와 자동 동기화되는 symlink가 아니라 2026-07-17 시점의 복제본이다. repo source를 바꾸면 설치용 source를 다시 복제하고 cachebuster·재설치한 뒤 새 Codex 작업에서 재검증해야 한다.
