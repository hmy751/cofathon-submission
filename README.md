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

이 프로젝트에서 AI Native 역량의 중심은 Python이나 agent 수가 아니다. **막힌 지점마다 AI가 봐야 할 맥락과 맡을 역할·판단권·검증 방식을 다시 설계하고, 나온 결과를 다음 판단과 실행의 입력으로 연결하는 능력**이다.

맥락을 운영한다는 것은 대화 기록을 길게 쌓는다는 뜻이 아니다. 최종 목적, 현재 풀지 못한 상태, 원자료, 결정 이유, 실행 증거가 서로를 덮어쓰지 않게 두고 조사·구현·검토 역할이 필요한 근거를 직접 보게 한다. 한 역할의 산출물은 완료 보고로 끝내지 않고 다음 문제 선택, 구현 지시, 제품 계약과 검증 기준에 다시 사용했다.

### 문제 후보가 추상적일 때 — AI에 주는 입력을 바꿨다

처음에는 행사 평가 문구를 문제 후보의 입력으로 사용했다. AI가 만든 후보는 실제 사용자와 막힌 workflow보다 평가 언어를 제품 이름처럼 바꾼 추상안에 가까웠다. 이를 아이디어의 개수 문제가 아니라 입력 맥락의 문제로 판단해, 평가 신호는 나중에 확인할 필터로 내리고 실제 사람·상황·막힌 workflow에서 다시 시작했다.

이후 MyRealTrip의 회사·서비스·사용자 자료와 실제 구매·이용 경험을 별도로 대조해 후보를 다시 발산했다. 각 단계의 산출물을 다음 후보 선택의 입력으로 사용한 결과, `결제를 바꾸는 개인·운영 조건만 판매자 질문으로 좁힌다`는 현재 제품 문제를 선택했다. 근거가 된 경험들은 서로 다른 사건이므로 문제의 반복 빈도나 시장 규모를 증명하는 사례로 합치지 않았다. ([후보 입력 교정](context/process/08-scene-first-candidate-restart.md), [문제 도출 재시작](context/process/15-myrealtrip-direct-problem-solution-restart.md), [선택 기록](context/process/24-select-combined-personal-and-operating-condition-candidate.md))

### 구현이 동작할 때 — 만들기와 판정을 분리했다

구현 AI에는 담당 코드 범위와 완료 조건을 주고, 별도 검토 AI에는 파일을 고치지 않은 채 처음 세운 제품 목표·근거와 코드·실행 결과를 직접 대조하게 했다. 검토 보고도 곧바로 정답으로 채택하지 않고 원자료와 다시 확인했다.

최초 자동 검증이 통과한 뒤에도 이 방식으로 사용자 조건과 판매자 답변의 출처, 결제 중요도, 저장 상태 일관성의 빈틈을 찾았다. 검토 결과를 다음 구현 AI의 작업 계약과 자동 검증 기준으로 바꿔 다음 경계를 추가했다.

- 사용자 조건과 판매자 답변의 출처를 보존한다.
- 결제에 중요한 조건만 최종 판단을 바꾼다.
- 저장된 입력·승인·답변·판단을 처음부터 다시 대조하고, 잘못된 상태는 기존 파일을 손상시키지 않고 거부한다.

수정 뒤에는 같은 통제 입력으로 판단 분기와 상태 복원을 다시 실행했다. 현재 60개 테스트 전체가 이 한 번의 검토에서 생긴 것은 아니며, 이후 기능 보강의 회귀 범위까지 포함한다. ([Loop 01 구현·검토 기록](context/engineering/01-purchase-decision-slice/implementation.md))

### 도구 출력이 그럴듯할 때 — 제품이 약속할 범위를 다시 정했다

MyRealTrip MCP의 검색·상세·날짜별 옵션 원응답을 AI와 직접 대조하자, 검색 시작가는 사용자의 실제 일행 가격이 아니었고 날짜 옵션 노출도 예약 확정을 뜻하지 않았다. 반복되는 수량값과 잘린 정책을 그대로 읽으면 실제 좌석이나 전체 규정처럼 오해할 위험도 있었다.

이 분석 결과를 제품 출력과 검증 계약에 사용했다. 첫 결과를 `구매 가능한 최적 후보`가 아니라 **추가 검토할 shortlist**로 좁히고, 원문에 명시된 충돌만 자동 제외하며 누락·말줄임은 `결제 전 확인 필요`로 남겼다. 검색 시작가, 날짜별 옵션 단가, 단순 인원 계산, 최종 결제액도 서로 다른 의미로 보존했다. 이 판단은 의도적으로 고른 세 상품 표본의 데이터 경계이며 MyRealTrip 전체 상품의 오류율이나 품질 평가가 아니다. ([MCP 데이터 적합성 판정](context/engineering/03-live-purchase-entry/01-mcp-data-fit-gate.md))

### 실행이 성공할 때 — 사용자가 다음 행동을 이해하는지도 다시 봤다

새 설치 환경에서의 첫 실행은 기능적으로 완료됐지만, 최소 구매 수량 충돌이 한 후보 안에서 반복되고 질문 승인 단계가 실제 질문 초안을 보여 주지 않는 문제가 남았다. 명령이 성공했다는 사실만으로 닫지 않고, 사용자가 근거와 다음 행동을 이해할 수 있는지를 같은 완료 조건으로 다시 봤다.

실행 결과를 중복 제거와 승인 전 질문 표시라는 다음 구현 지시로 바꾼 뒤, 별도의 실행 환경에서 보존된 원응답과 상태를 다시 재생했다. 수정된 출력에서는 질문 초안과 답변별 다음 판단이 함께 보였다. 이 최신 검증은 보존 자료의 재생이며 최신 설치본이 live MCP를 새로 호출했다는 증거로 확대하지 않는다. ([search-first 구현·설치 검증](context/engineering/03-live-purchase-entry/02-search-first-slice-implementation.md))

## AI가 해석하고, runtime이 막고, 사람이 결정한다

제작 과정에서 사용한 판단권 분리를 plugin에도 적용했다. 의미 해석이 필요한 일은 AI에 맡기고, 같은 입력에서 반복 가능해야 하는 영향 경계는 runtime으로 고정하며, 구매 기준과 최종 선택은 사람이 계속 소유한다.

### AI가 맡는 일

- 자연어 여행 조건과 원하는 경험 해석
- 원하는 경험에서 확인 가능한 운영 조건 제안
- 상품 근거와 아직 확인되지 않은 조건 연결
- 판매자가 답할 수 있는 질문 초안 작성

### runtime이 고정하는 일

- MCP 원문에서 상품·URL·날짜·옵션·가격 의미 재계산
- 승인되지 않은 AI 도출 조건이 판단을 바꾸지 못하게 차단
- 답변의 상품·날짜·일행·옵션 범위 검사
- 부분 답변·충돌·범위 불일치 처리
- 결제 핵심 조건만 최종 판단에 반영
- 중복 적용과 오래된 상태의 영향 차단, 상태 저장과 복원

### 사람이 계속 결정하는 일

- 어떤 후보를 더 검토할지 결정
- AI가 새로 해석한 조건을 실제 구매 기준으로 사용할지 결정
- 판매자 질문 승인·수정·삭제
- 답변의 의미와 남은 위험 확인
- 최종 구매·보류·다른 상품 선택

## 직접 확인하기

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

## 저장소에서 볼 곳

- Plugin skill — `src/tour-purchase-review/skills/review-tour-purchase/`
- MyRealTrip MCP 선언 — `src/tour-purchase-review/.mcp.json`
- Python runtime — `src/tour-purchase-review/scripts/`
- 통제 입력과 답변 — `src/tour-purchase-review/fixtures/`
- 자동 테스트 — `src/tour-purchase-review/tests/`

## 현재 범위와 다음 단계

현재 확인된 것은 search-first MCP 원문 보존·후보 판정, 선택 후보의 조건·질문 승인, 판매자 답변 범위 판정, 판단 갱신과 상태 저장이다. MyRealTrip URL도 정상 진입으로 다루지만, raw MCP 응답을 같은 canonical 후보로 재생하는 현재 compiler는 search-first receipt만 지원한다.

다음 항목은 아직 완료된 결과로 주장하지 않는다.

- 공개 marketplace 배포
- 실제 사용자의 후보 선택이나 구매 판단 변화
- 실제 판매자 답변 뒤의 구매 결과
- 예약·결제·판매자 메시지 자동 전송
- 판매자 이행과 현장 경험 품질 보장

다음 사용자 검증에서는 실제 여행자가 plugin 실행 전후에 어떤 후보를 더 검토하고, 보류하거나 제외하는지가 바뀌는지 확인한다.
