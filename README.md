# Tour Purchase Review

사용자가 투어·액티비티를 고르거나 결제하기 전에 목적지·날짜·일행·숙소·포기할 수 없는 조건을 말하면, MyRealTrip의 검색·상품 상세·날짜별 옵션을 확인해 추가 검토 후보를 좁히고 선택한 상품의 미확정만 판매자 질문으로 이어 가는 Codex plugin이다.

현재 검증된 범위는 **자연어 조건에서 시작하는 search-first 통제 기술 흐름**과 **선택한 한 상품 이후의 결제 전 검토**다. 실제 여행자의 선택 변화나 실제 판매자 답변·구매 결과까지 검증한 것으로 확대하지 않는다.

## 프로젝트 디렉터리

```text
.
├── README.md
├── src/
│   └── tour-purchase-review/        # Plugin 제품 source
│       ├── .codex-plugin/           # Plugin manifest
│       ├── .mcp.json                # MyRealTrip MCP 연결
│       ├── skills/                  # 사용자 흐름과 판단 규칙
│       ├── scripts/                 # 검증·상태 전이 runtime
│       ├── fixtures/                # 통제 입력과 MCP 응답
│       └── tests/                   # 자동 테스트
├── context/
│   ├── current.md                   # 현재 진행 위치
│   ├── goal.md                      # Mission과 Campaign Goal
│   ├── core/                        # 프로젝트 공통 기준
│   ├── research/                    # 조사와 후보 비교
│   ├── problem/                     # 선택한 문제 정의
│   ├── solution/                    # 현재 solution 정의
│   ├── engineering/                 # 구현 Goal과 검증 기록
│   ├── process/                     # 방향 전환과 결정 이력
│   └── sources/                     # 보존 원문과 근거
├── cofathon-main/                   # Cofathon 공식 페이지 원본
├── cofathon-apply/                  # 지원 페이지 원본
└── tools/                           # 프로젝트 로컬 도구
```

## 제품이 하는 일

1. 사용자의 목적지·날짜·일행·픽업 위치·필수 조건·원하는 경험을 자연어로 받는다.
2. MyRealTrip MCP의 검색·상세·날짜별 옵션을 확인해 최대 3개 추가 검토 후보를 만든다.
3. 후보마다 `확인된 적합 / 명시적 충돌 / 결제 전 확인 필요`와 가격의 의미를 구분한다.
4. 사용자가 고른 상품·날짜·일행·옵션을 하나의 검토 범위로 고정한다.
5. 답에 따라 선택이 달라지는 미확정만 판매자 질문으로 좁힌다.
6. 사람이 AI가 해석한 구매 기준과 판매자 질문을 승인·수정·삭제한다.
7. 사용자가 가져온 답변의 적용 범위를 확인한 뒤 `구매 검토 가능 / 보류 / 다른 상품 검토`를 갱신한다.

검토 상태에는 상품 근거, 사용자 조건과 원하는 경험, AI가 도출한 조건, 승인 기록, 판매자 답변 원문과 적용 범위, 현재 판단과 변경 이력이 함께 저장된다. Plugin은 판매자 메시지 전송, 예약, 결제를 자동으로 실행하지 않는다.

## 사용 방법

설치된 Codex에서 상품 ID나 JSON 없이 다음 순서로 사용한다.

1. `2026년 8월 1일 세부에서 성인 2명이 캐녀닝을 하고 싶어요. Quest Hotel Cebu 무료 픽업과 정부 인증 현지인 가이드 동행은 꼭 필요해요.`처럼 여행 조건을 말한다.
2. 제시된 후보를 `더 검토 / 보류 / 제외`하고, 더 볼 후보의 옵션을 고른다.
3. 확인된 근거와 남은 미확정, 판매자 질문 초안을 보고 승인·수정·제외한다.
4. 판매자 답변을 받으면 그대로 붙여 넣어 같은 검토의 판단을 다시 계산한다.

이미 보고 있는 MyRealTrip 상품이 있다면 URL부터 시작해도 된다. 이 경우에도 가능한 MCP 상세·날짜 옵션을 먼저 활용하고, 빠지거나 잘린 내용은 공개 URL이나 사용자가 제공한 본문으로 보완한다.

## 대표 기능 장면

위 세부 캐녀닝 조건을 사용한 통제 기술 실행에서 plugin은 검색 시작가만 비교하지 않고 성인 2명의 날짜 옵션을 확인했다. 첫 후보는 1인 144,414원, 2명 단순 계산 288,828원이었고, 정부 인증 현지인 가이드 동행은 상품 상세에서 확인됐다. 반면 Quest Hotel Cebu의 무료 픽업 범위는 확인되지 않아 결과는 `보류`가 됐다.

Plugin은 다음 질문을 사용자 승인 전 초안으로 보여 줬다.

> 2026-08-01에 성인 2명이 캐녀닝 계곡점프와 투어 전·후 마사지 모두 선택 안 함 옵션을 이용할 때, Quest Hotel Cebu(Archbishop Reyes Avenue)에서 추가요금 없이 픽업되나요?

- 가능함 → 전체 조건을 다시 계산
- 불가능함 → `다른 상품 검토`
- 부분 답변·불명확함 → `보류`

이 장면은 당시 MCP 응답과 통제 입력으로 기술 흐름을 검증한 사례다. 실제 사용자의 선택·판매자 답변·구매 결과나 현재 가격·재고·예약 가능 상태를 뜻하지 않는다.

## AI와 일한 방식

이 프로젝트에서 AI Native 역량은 Python, agent, MCP를 많이 사용한 사실이 아니다.

> **AI가 유효한 판단을 이어 가도록 목표·현재 상태·원자료·판단권·평가 기준을 운영하고, 실패가 드러나면 결과뿐 아니라 기준과 다음 실행을 함께 바꾸며, 그 판단을 작동하는 제품에 고정하는 능력**이다.

[Cofa가 공개한 Probe 일반 제품 자료](context/sources/probe-official.md)의 `의도 관리·기술 관리·인지 관리`는 이 작업을 살펴보는 참고 관점으로 사용했다. Cofathon 사전 선발의 공식 배점표로 간주하지 않는다. 이 저장소에서는 세 관점이 각각 따로 존재하는지가 아니라, **어떤 맥락과 완료 조건을 세웠고 → 무엇이 실패했으며 → 평가 기준과 구현이 어떻게 바뀌었고 → 같은 조건에서 무엇을 다시 확인했는지**를 하나의 인과로 남겼다.

### 의도 관리 — 대화가 아니라 공유 상태를 운영했다

긴 대화 내용을 그대로 기억시키지 않았다. [Mission과 Campaign Goal](context/goal.md), [전체 지도와 단일 커서](context/current.md), 현재 효력이 있는 기준, 방향을 바꾼 이유, 구현·검증 증거를 서로 다른 원본에 두었다. 새 세션의 AI가 전체 과거 대화 대신 이 진입점에서 목적·현재 위치·다음 판단을 복원하도록 구성했다. 과거 기록은 현재 결론에 맞춰 고쳐 쓰지 않는다. SessionStart hook과 9개 테스트는 진입 계약과 파일 snapshot을 검증하지만, 그 기록을 모델이 실제 내용을 이해했다는 증거로 확대하지 않는다. ([current 지도 교정](context/process/02-current-map-first-correction.md), [SessionStart와 문서 소유권 교정](context/process/34-refine-session-reentry-and-instruction-ownership.md))

이 구조는 AI에게 많은 정보를 주기 위한 것이 아니라 **지금 판단에 필요한 정보와 권한만 주기 위한 것**이다. 예를 들어 행사 평가 언어에서 출발한 첫 후보군이 실제 사용자와 workflow를 잃자, 후보를 더 생성하지 않고 입력 구조를 바꿨다. 평가 신호는 마지막 필터로 내리고, 외부의 실제 장면과 사용자 내부 자료를 분리해 발산한 뒤 마지막에만 수렴했다. 근거가 부족한 중간 주장은 `확인됨·불충분·모름`으로 남기되 후보 전체를 조기에 종료하지 않았다. ([후보 입력 교정](context/process/08-scene-first-candidate-restart.md), [판단 순서 교정](context/process/18-candidate-judgment-order-core-promotion.md))

### 생성·판별·결정 권한을 분리했다

main AI는 조사·후보 발산·구현을 맡고, 별도 판별 AI는 파일을 고치지 않은 채 원자료·Goal·코드·실행 결과를 직접 대조했다. 초기 fresh·blind 판별이 main의 과대평가와 후보 혼합을 실제로 교정한 뒤, 후기 계약에서는 다른 agent라는 사실만으로 독립적이라고 부르지 않도록 기준을 강화했다. main의 예상 결론을 주지 않고, 판별자가 필요한 근거 범위와 평가 질문 자체를 다시 정할 수 있게 했다. 판별 결과도 자동 정답으로 채택하지 않고 원자료 및 사용자 목적과 다시 대조했다. ([첫 fresh·blind 판별](context/process/01-candidate-generation-and-runtime.md), [독립 판별 계약](context/process/27-integrate-goal-loop-and-engineering-structure.md))

최종 방향과 감수할 trade-off는 사람이 결정했다. AI가 제시한 후보 분리와 검증 순서를 사용자가 바꾸면 현재 상태를 실제로 갱신하되, 서로 다른 사건의 근거를 하나로 합치거나 미검증 상태를 통과로 바꾸지 않았다. ([후보 선택 기록](context/process/24-select-combined-personal-and-operating-condition-candidate.md), [검증 부채를 남긴 엔지니어링 전환](context/process/28-skip-target-validation-and-open-engineering.md))

### 실패를 다음 AI가 읽는 작업 계약으로 바꿨다

AI의 실패를 개별 답변 수정으로 끝내지 않았다. 실패가 발생한 층에 따라 입력, 판단 순서, 평가 기준, 제품 경계 또는 Goal을 바꾸고 다음 실행이 실제로 읽는 문서·skill·runtime·test에 반영했다.

| 확인된 실패 | 바꾼 운영 기준 | 다음 실행에 남긴 변화 |
|---|---|---|
| 평가 문구에서 만든 후보가 추상적이었다 | 실제 사람·상황·workflow를 먼저 보고 평가는 마지막 필터로 사용 | 후보 생성 입력과 수렴 순서를 다시 설계 |
| 자동 검증 통과 뒤에도 출처·결제 중요도·상태 복원 빈틈이 남았다 | 구현 AI와 원자료 기반 판별 AI를 분리 | provenance·판단 영향·상태 검증을 runtime과 test에 추가 |
| MCP 응답을 사람이 옮기는 과정에서 공개 사실 7개가 빠졌다 | 수동 전사를 신뢰 경계로 취급 | request·response·시각을 보존하는 acquisition bundle로 확장 |
| 기술 내부값을 앞세운 정적 결과물이 실제 여행자의 사용 장면을 잃었다 | 기술 재현성과 사용자 가치 증거를 분리 | 정적 artifact는 폐기하고 승인·scope·상태 전이 기능 core만 보존 |

이 변화의 상세 근거는 [Loop 01 구현·검토](context/engineering/01-purchase-decision-slice/implementation.md), [증거 사이클 폐기](context/process/36-discard-evidence-cycle-and-preserve-feature-core.md), [live acquisition으로 Goal 확장](context/process/37-upgrade-solution-to-live-purchase-entry.md)에 남겼다.

### 기술 관리 — AI 판단을 반복 가능한 실행 경계에 고정했다

AI는 자연어 여행 조건과 원하는 경험을 해석하고, 상품 근거에서 아직 닫히지 않은 조건과 판매자 질문을 제안한다. Python runtime은 같은 입력에서 반복 가능해야 하는 다음 경계를 고정한다.

- MCP 원문에서 상품·URL·날짜·옵션·가격의 의미를 다시 계산한다.
- 승인되지 않은 AI 도출 조건은 판단에 반영하지 않는다.
- 판매자 답변이 해당 상품·날짜·일행·옵션 범위를 벗어나면 적용하지 않는다.
- 부분 답변·충돌·범위 불일치를 서로 다른 상태로 처리한다.
- 결제에 중요하지 않은 조건은 최종 판단을 바꾸지 못하게 한다.
- 같은 승인·답변의 중복 적용과 오래된 상태의 영향을 차단한다.

최초 자동 검증이 통과한 뒤에도 독립 판별에서 발견한 빈틈을 이 계약과 테스트에 추가하고, 같은 통제 입력으로 판단 분기와 상태 복원을 다시 실행했다. 현재 60개 테스트는 이 한 번의 검토만이 아니라 이후 기능 보강의 회귀 범위까지 포함한다.

### 인지 관리 — 사람이 근거·구현·한계를 설명하고 최종 결정한다

작동하는 코드가 있어도 사람이 결과를 실제 파일과 맞게 설명하지 못하면 이 프로젝트의 AI Native 역량이 완성됐다고 보지 않는다. README와 검증 기록은 다음을 구분한다.

- 검색 시작가, 날짜별 옵션 단가, 단순 인원 계산, 최종 결제액
- 실제 공개 상품 데이터, AI가 만든 통제 여행자 시나리오, 실제 사용자 입력
- 구현 acceptance, 실제 사용자 가치 검증, 시장의 반복 문제 검증
- 보존한 MCP 응답의 재생, 최신 live MCP 호출

그래서 search-first 결과는 `구매 가능한 최적 상품`이 아니라 **추가 검토할 shortlist**다. 원문에 명시된 충돌만 제외하고, 누락·말줄임·판매자 권위가 필요한 조건은 `결제 전 확인 필요`로 남긴다. 테스트와 fixture 재생은 제품의 데이터·판단 경계를 증명하지만 실제 사용자의 선택 변화나 구매 전환을 증명하지 않는다. ([MCP 데이터 적합성 판정](context/engineering/03-live-purchase-entry/01-mcp-data-fit-gate.md), [search-first 구현·설치 검증](context/engineering/03-live-purchase-entry/02-search-first-slice-implementation.md))

사람은 어떤 후보를 더 검토할지, AI가 해석한 조건을 실제 구매 기준으로 받아들일지, 판매자 질문을 승인·수정·삭제할지, 최종적으로 구매·보류·다른 상품을 선택할지를 계속 소유한다. AI는 의미를 해석하고, runtime은 영향 경계를 고정하며, 사람은 결과의 근거와 남은 위험을 이해한 상태에서 결정한다.

## 직접 확인하기 — 과정과 실행

이 프로젝트의 AI Native 주장은 두 증거를 함께 봐야 한다.

1. **운영 과정** — Goal·현재 커서·원자료·판단권을 어떻게 나눴고, 실패가 어떤 기준·제품 경계·다음 실행을 바꿨는가.
2. **작동 결과** — 그 판단이 runtime·상태 전이·반복 테스트에서 실제로 지켜지는가.

과정은 위에 연결한 `context/process/`와 `context/engineering/` 기록에서 확인할 수 있다. 작동 결과는 저장소 루트에서 전체 자동 테스트로 확인한다.

저장소 루트에서 전체 자동 테스트를 실행한다.

```bash
PYTHONPATH=src/tour-purchase-review/scripts \
python3 -m unittest discover \
  -s src/tour-purchase-review/tests \
  -p 'test*.py' -q
```

현재 예상 결과는 `Ran 60 tests`와 `OK`다.

보존된 MCP 응답으로 후보 화면과 선택 후보의 decision card까지 확인하려면 이어서 실행한다.

```bash
python3 src/tour-purchase-review/scripts/tour_purchase_review.py \
  show-shortlist \
  --bundle src/tour-purchase-review/fixtures/loop-03/live-search-first-acquisition.json

DEMO_DIR="$(mktemp -d)"
python3 src/tour-purchase-review/scripts/tour_purchase_review.py \
  start-review-from-acquisition \
  --bundle src/tour-purchase-review/fixtures/loop-03/live-search-first-acquisition.json \
  --selection src/tour-purchase-review/fixtures/loop-03/selected-review.json \
  --state "$DEMO_DIR/review.json" > "$DEMO_DIR/start-result.json"

python3 src/tour-purchase-review/scripts/tour_purchase_review.py \
  show-card --state "$DEMO_DIR/review.json"
```

60개 자동 테스트와 위 재생 절차는 다음 기술 계약과 회귀 범위를 확인한다.

- MCP 원문 재생, 날짜별 옵션 후보와 가격 의미 구분
- 세 판단 분기와 결제 비핵심 조건의 비영향
- 질문 승인 전 답변 적용 거부
- 정상·부분·충돌·범위 불일치 답변
- 다른 상품·날짜·일행·옵션 답변의 영향 차단
- 같은 승인·답변의 중복 적용 방지와 오래된 revision 거부
- 사용자 조건·판매자 답변의 출처 보존
- 상태 저장, 복원과 상대 일관성 검사

이 숫자와 fixture 재생은 실제 사용자 가치나 구매 전환을 증명하지 않는다. 현재 plugin이 약속한 데이터 경계와 판단 전이를 같은 입력에서 반복 확인한다는 뜻이다.

## 근거를 따라 읽는 경로

- 프로젝트 목적과 현재 판단점 — [Mission·Campaign Goal](context/goal.md), [현재 지도](context/current.md)
- 후보 생성 입력과 판단 순서의 교정 — [scene-first 재시작](context/process/08-scene-first-candidate-restart.md), [판단 순서 승격](context/process/18-candidate-judgment-order-core-promotion.md)
- Goal·loop와 독립 판별 운영 — [Goal·loop 이식](context/process/27-integrate-goal-loop-and-engineering-structure.md), [평가 보정 원칙](context/process/31-promote-inner-evaluation-cycle.md)
- 실패한 증거의 폐기와 새 제품 경계 — [기능 core 보존](context/process/36-discard-evidence-cycle-and-preserve-feature-core.md), [live acquisition 확장](context/process/37-upgrade-solution-to-live-purchase-entry.md)
- 현재 제품 정의와 구현 Goal — [선택한 solution](context/solution/00-selected-solution.md), [최상위 구현 Goal](context/engineering/00-top-level-goal.md), [Loop 03 Goal](context/engineering/03-live-purchase-entry/goal.md)
- 실행 가능한 제품 source — [Plugin skill](src/tour-purchase-review/skills/review-tour-purchase/), [Python runtime](src/tour-purchase-review/scripts/), [통제 입력](src/tour-purchase-review/fixtures/), [자동 테스트](src/tour-purchase-review/tests/)

## 현재 증명하는 것과 아직 증명하지 않는 것

현재 저장소에서 확인할 수 있는 AI Native 증거는 다음과 같다.

- AI가 새 세션에서 Goal·현재 위치·다음 판단을 복원하도록 설계하고 구성요소를 검증한 공유 상태 구조
- main AI의 생성과 원자료 기반 판별 AI의 검증, 사람의 최종 결정 권한 분리
- 실패가 후보 입력·판단 순서·평가 기준·제품 경계·다음 구현으로 이어진 변경 이력
- AI의 의미 해석을 승인·scope·상태 전이·idempotency로 통제하는 runtime
- 같은 입력에서 반복 확인되는 search-first MCP 원문 보존·후보 판정, 선택 후보의 질문 승인, 판매자 답변 범위 판정, 판단 갱신과 상태 저장

MyRealTrip URL도 정상 진입으로 다루지만, raw MCP 응답을 같은 canonical 후보로 재생하는 현재 compiler는 search-first receipt만 지원한다.

다음 항목은 아직 완료된 결과로 주장하지 않는다.

- 공개 marketplace 배포
- 실제 사용자의 후보 선택이나 구매 판단 변화
- 실제 판매자 답변 뒤의 구매 결과
- 예약·결제·판매자 메시지 자동 전송
- 판매자 이행과 현장 경험 품질 보장

다음 사용자 검증에서는 실제 여행자가 plugin 실행 전후에 어떤 후보를 더 검토하고, 보류하거나 제외하는지가 바뀌는지 확인한다.
