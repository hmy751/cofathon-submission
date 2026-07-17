# engineering — 구현 단계 안내

상태: **Loop 03 search-first 통제 기술 slice 구현·최신 설치 replay host 통과 / 전체 Loop 계속**

사용자는 2026-07-17에 제품의 주 진입점을 `선택한 상품 + 구조화 입력`에서 `실제 여행 상황 → live 상품·option 후보 → 선택 후보 review`로 앞당겼다. 문제·솔루션·최상위 구현 Goal의 변경 이유와 기술 경계는 [process/37](../process/37-upgrade-solution-to-live-purchase-entry.md)이 소유한다. 이어서 URL과 MCP 중 하나를 억지로 낮추지 말고, 상품 선택 전·후의 실제 사용자 장면에 맞는 진입과 필요한 MCP 조회를 결합하도록 [process/38](../process/38-choose-entry-by-user-scene-and-use-mcp-fully.md)에서 교정했다.

실제 사용자·반복성·구매 변화가 이미 검증됐다는 뜻은 아니다. 시간 제약으로 표적 확인을 생략하고 엔지니어링을 먼저 연 부채는 [process/28](../process/28-skip-target-validation-and-open-engineering.md)에 남아 있고, Loop 03의 실제 사용자 acceptance에서 다시 요구한다.

## 현재 활성 문서

- [선택한 문제](../problem/00-selected-problem.md) — 사용자·구매 순간·현재 workflow·확인된 개인 사건·Problem Statement·다시 열 조건의 현재 원본
- [선택한 솔루션](../solution/00-selected-solution.md) — 제품 정의·두 진입점·MCP 역할·사용자 결과·작동 경계의 현재 원본
- [최상위 구현 Goal](./00-top-level-goal.md) — 여러 loop가 함께 도달할 end-to-end 상태와 완료 증거
- [Loop 03 Goal](./03-live-purchase-entry/goal.md) — 자연어 요청에서 live 추가 검토 후보를 만들고 한 후보를 기존 review core로 잇는 현재 leaf Goal
- [Loop 01 Goal](./01-purchase-decision-slice/goal.md) — 선택한 한 상품 이후의 저장·승인·답변 범위 재판정 core를 닫은 완료 기록

## 현재 구현 상태

### 구현한 search-first 통제 기술 slice

- `src/tour-purchase-review/` source와 personal marketplace 최신 설치본은 version `0.3.0+codex.20260717135144`다.
- 기존 schema `1.1`의 `start-review`, 조건 승인, 질문 승인, 답변 적용, `show`, `show-card`, 저장·복원 core를 유지한다.
- package의 `.mcp.json`이 공식 MyRealTrip endpoint를 선언하고, skill은 자연어 search-first 장면에서 `searchTnas → getTnaDetail → getTnaOptions`를 사용한다.
- acquisition schema `1.0`은 실제 request·시각·원래 `CallToolResult`를 보존하고, raw에서 상품·URL·날짜·option·가격·말줄임 경계를 다시 계산한다.
- `validate-acquisition`, `show-shortlist`, `start-review-from-acquisition`이 후보 판정과 선택 후보의 schema `1.1` 연결을 제공한다.
- `show-card`는 질문 승인 단계에서 사용자가 실제로 승인할 초안과 답변별 다음 판단을 보여 주며, 내부 ID를 기본 화면에서 숨긴다.
- 전체 product test 60개와 skill/plugin validator가 통과했다. Loop 01의 37개는 당시 core 완료 시점의 역사값이며 현재 전체 test 수와 섞지 않는다.

### 아직 비어 있는 전체 Loop 범위

- URL-first는 정상 사용자 진입으로 skill에 정의했지만 search-first와 같은 deterministic canonical acquisition compiler는 아직 없다.
- 상품 없음, 날짜 option 없음, 상세 말줄임, URL 불일치, tool 실패와 URL·본문 보완을 요구한 전체 fixture·host 조합은 아직 모두 닫히지 않았다.
- 실제 사용자가 실행 전후에 후보를 더 검토·보류·제외한 원문 증거가 없다.
- 실제 판매자 답변, 결제 변화, 예약·구매 결과는 없다.

### 현재 증거 상한

- 실제 사용자 원문, 실행 전후의 후보 판단, 판매자 답변, 구매 변화가 없다.
- 과거 Loop 02의 수동 전사 실패와 달리 Loop 03은 search-first raw fixture와 설치 host raw를 보존했다. 다만 둘 다 통제 입력이며 실제 사용자 가치 증거가 아니다.
- host final 보고상 이전 설치본 `0.3.0+codex.20260717134139`의 host가 실제 MCP 7회를 호출해 후보 3개와 선택 review를 만들었다. raw 자체에는 plugin version이 없다. 최신 `0.3.0+codex.20260717135144` host는 그 raw와 state를 재생해 최종 renderer를 검증했으며 MCP를 다시 호출하지 않았다.
- 최신 host는 skill 이름을 직접 주지 않은 통제 prompt에서도 설치 skill을 선택했지만, 일반 사용자의 자연스러운 암묵 호출이나 작업 간 복원 전체를 증명한 것으로 확대하지 않는다.
- 정적 reviewer artifact와 통제 비교 산출물은 [process/36](../process/36-discard-evidence-cycle-and-preserve-feature-core.md)에 따라 현재 산출물에서 제거했다.

## Loop 03의 구현 경계

Loop 03은 기존 schema `1.1`을 다상품 schema로 즉시 바꾸지 않는다.

```text
사용자 자연어 또는 상품 URL
  → MyRealTrip MCP live 조회
  → versioned acquisition bundle과 상대 일관성 검증
  → 후보별 적합·충돌·미확정
  → 사용자 후보 선택
  → 선택한 한 후보를 schema 1.1 review로 compile
  → 기존 질문 승인·판매자 답변 재판정 core
```

host skill은 MCP 호출과 자연어 의미 해석을 맡는다. 결정론적 층은 raw receipt, 상품·URL·날짜·option scope, 가격 field와 schema compile의 상대 일관성을 맡는다. 이 분리는 사용자에게 두 제품을 보이기 위한 것이 아니라 다상품 회수 상태와 한 상품의 장기 답변 상태를 섞지 않기 위한 내부 경계다.

검색형 장면에서는 MCP가 후보 탐색의 중심이고, URL형 장면에서는 URL이 사용자 진입이며 MCP 상세·option이 live 근거를 보강한다. 공개 URL·사용자 본문과 MCP는 서로의 누락을 보완하되 출처를 구분한다. MCP 연동 완료에는 별도의 성공 live 실행이 필요하지만 모든 요청에 모든 tool을 강제하지 않는다.

## Goal 중심 반복과 평가 보정

- [core/loop](../core/loop.md)의 바깥 Goal 반복은 최상위 Goal의 최신 미충족 상태에서 다음 판별 질문과 번호 loop를 고른다.
- `NN-short-name/goal.md`가 있는 loop는 독립된 사용자 상태 변화·평가 기준·증거 계약을 가진다.
- loop 안에서는 결과를 본 사람의 이해 실패, 원근거 누락, 독립 검토 차이로 평가 기준과 다음 구현을 함께 보정한다.
- 구현 기록·fixture 설명·실행 결과·baseline·판별 증거는 해당 loop 폴더가 소유한다. 실제 source와 fixture는 `src/`에 둔다.
- 여러 loop가 계속 지킬 기준으로 승격하거나 Goal·바깥 경로를 바꿀 때만 공통 소유 문서와 `context/process/`를 함께 갱신한다.

## loop 폴더와 기록 경계

- 현재 위치와 단일 커서 — [current](../current.md)
- Mission·Campaign Goal — [goal](../goal.md)
- 사용자 문제 — [problem/00](../problem/00-selected-problem.md)
- 제품 동작·사용자 변화·출력·작동 경계 — [solution/00](../solution/00-selected-solution.md)
- 엔지니어링 전체의 완료 의미 — [최상위 구현 Goal](./00-top-level-goal.md)
- 활성 loop의 상태 변화·판정·증거 — 해당 loop의 `goal.md`와 연결 산출물
- 바깥 방향 전환·Goal amendment·공유 기준 승격 — `context/process/`
- loop 안의 구현·검증·baseline·반복 판정 — 해당 loop 폴더

번호는 실제로 연 loop의 시간순 식별자다. 수행 뒤 폐기한 Loop 02의 번호를 재사용하지 않는다. 빈 미래 loop나 완료 증거를 미리 만들지 않는다.
