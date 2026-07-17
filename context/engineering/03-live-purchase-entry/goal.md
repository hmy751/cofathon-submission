# Loop 03 Goal — live 추가 검토 후보 진입

상태: **ACTIVE / search-first 통제 기술 slice·최신 설치 host 통과 / URL-first·실제 사용자 남음**

상위 Goal: [최상위 구현 Goal](../00-top-level-goal.md)

개방 근거: [process/37](../../process/37-upgrade-solution-to-live-purchase-entry.md)

## Goal

> 실제 사용자가 상품을 미리 고르거나 JSON을 작성하지 않고 목적지·날짜·일행·숙소 위치·포기할 수 없는 조건·원하는 경험을 자연어로 말한다. Codex plugin은 현재 MyRealTrip MCP에서 관련 상품·상세·날짜별 option을 조회하고 원응답과 확인 시각을 보존한 뒤, **해당 날짜에 option이 노출된 추가 검토 후보**를 기준으로 후보별 `확인된 적합 / 명시적 충돌 / 결제 전 확인 필요`를 보여 준다. option 노출을 사용자의 예약 확정으로 확대하지 않는다. 사용자는 내부 ID나 state 파일을 다루지 않고 한 후보를 선택·보류·제외하며, 선택한 후보는 기존 schema `1.1` review의 조건 승인·판매자 질문·답변 재판정으로 이어진다.

## 현재 구현 반복의 기능 Goal

> 사용자가 **실제 목적지·절대 날짜·일행·포기할 수 없는 조건 또는 원하는 경험**을 자기 말로 한 번 제공하면, plugin이 그 날짜 조회에 노출된 option을 기준으로 최대 3개 후보를 좁혀 `왜 남았는지 / 왜 제외해야 하는지 / 결제 전에 무엇을 확인해야 하는지`를 보여 준다. 사용자는 JSON이나 내부 ID 없이 후보 하나를 `더 검토 / 보류 / 제외`할 수 있고, `더 검토`한 후보는 같은 사용자 조건을 다시 입력하지 않은 채 기존 schema `1.1` 결제 검토 카드로 이어진다.

이 반복의 완료는 acquisition 파일이 생겼다는 사실이 아니라 다음 기능 상태로 판정한다.

- 자연어 search-first 요청 한 건이 현재 MyRealTrip `searchTnas → getTnaDetail → getTnaOptions`를 거쳐 요청 날짜에 option이 노출된 추가 검토 후보 결과를 만든다.
- 첫 결과에서 후보별 상품명·링크, 해당 날짜 option, 시작가와 option 가격의 구분, 확인된 적합·충돌·결제 전 확인 필요, 지금 할 행동을 이해할 수 있다.
- 날짜·상품·URL이 맞지 않거나 option이 없는 결과는 정상 후보처럼 보이지 않고 제외 이유 또는 다음 확인 행동을 낸다.
- 사용자가 고른 후보 하나가 source와 사용자 원문을 잃지 않고 schema `1.1` review가 되어 기존 `show-card`까지 실행된다.
- 같은 raw 입력의 재실행은 같은 후보 근거와 review 입력을 만들고, 기존 Loop 01의 37개 test를 깨뜨리지 않는다.

raw receipt 보존, canonical mapping, validator, MCP 선언은 이 기능을 재현하고 잘못된 후보를 막기 위한 구현·검증 수단이다. 그 자체를 사용자 기능 Goal로 세지 않는다. URL-first 기능과 실제 사용자 acceptance는 이 첫 search-first 반복 뒤에도 Loop 03 완료 조건으로 계속 남는다.

현재 MCP 데이터가 이 기능을 어디까지 지지하는지와 자동 판정 금지선은 [구현 기록 01 — MCP 데이터 적합성 게이트](./01-mcp-data-fit-gate.md)가 소유한다.

## 현재 구현 결과 — 2026-07-17

첫 search-first 세로 slice는 [구현·acceptance 기록 02](./02-search-first-slice-implementation.md)의 범위에서 통과했다.

- source `0.3.0+codex.20260717135144`가 MyRealTrip MCP를 package에 선언하고, raw acquisition schema `1.0`의 검증·후보 카드·선택 후보의 schema `1.1` compile을 제공한다.
- 날짜 option 노출, 검색 시작가와 option 단가, 최소 구매 수량, `999`, 말줄임과 checkout 미확정을 서로 다른 의미로 유지한다.
- 사용자 화면은 최대 3개 후보와 `더 검토 / 보류 / 제외`, 선택 뒤에는 조건 근거·미확정·승인 전 질문 초안·답변별 다음 판단을 보여 준다.
- 전체 product test 60개, skill validator, plugin validator가 통과했다.
- host final 보고상 이전 설치본 `0.3.0+codex.20260717134139`의 새 host에서 실제 MCP `search 1 + detail 3 + options 3` 호출과 raw 보존을 수행했다. raw 자체에는 plugin version이 없으며, 사용자 조건을 고정한 통제 실행이라 실제 사용자 증거도 아니다.
- renderer 결함 두 건을 고친 최신 설치본 `0.3.0+codex.20260717135144`는 별도 새 host에서 보존 raw와 review state를 재생해 중복 충돌 제거, 승인 전 질문 초안, 답변별 분기를 확인했다. 이 최종 host에서는 MCP를 다시 호출하지 않았다.

따라서 현재 결과는 **search-first 통제 기술 slice와 최신 설치 replay acceptance**다. URL-first canonical acquisition, 요구한 실패·본문 보완 fixture 전 범위, 실제 사용자 전후 판단, 실제 판매자 답변·구매 결과는 통과하지 않았다.

## 이번 loop가 바꾸는 사용자 상태

### 전

- 사용자가 상품을 먼저 골라 URL·본문을 준비해야 한다.
- 상품 근거와 여행 조건을 AI가 거대한 `start-review` JSON으로 옮겨야 한다.
- 검색 시작가와 실제 날짜·일행 option 가격, 공개 사실과 미확정이 한 화면에서 이어지지 않는다.
- product ID, option ID, revision, scope, state path 같은 내부 구조가 제품 설명을 대신하기 쉽다.

### 후

- 사용자는 여행 상황과 포기 기준을 자연어로 말한다.
- plugin이 현재 상품과 정확한 날짜의 option을 조회해 추가 검토 후보를 좁힌다.
- 후보마다 조회된 option, API가 보고한 날짜 availability, 응답에 명시된 인원·연령 경계, 가격 field, 확인 근거, 충돌, 누락이 한 흐름에서 보인다.
- 사용자는 한 후보를 더 검토할지, 추가 확인할지, 후보를 제외할지 고른다.
- 선택한 후보의 미확정만 기존 질문·답변 state로 이어진다.

## 구현해야 할 세로 슬라이스

### 1. 두 자연어 진입

- 주 진입: 목적지와 여행 조건으로 현재 상품 후보를 찾는다.
- 보조 진입: 사용자가 이미 가진 MyRealTrip 상품 URL을 같은 live 근거 회수·판정 흐름으로 깊게 검토한다.
- 날짜·일행·option 선택에 필수인 값만 추가 질문한다. 사용자가 JSON, schema, product ID, option ID를 만들게 하지 않는다.

### 2. MyRealTrip MCP 연결과 회수 순서

- plugin package가 공식 MyRealTrip MCP endpoint를 선언하고 설치 host에서 현재 tool schema를 발견한다.
- search-first에서는 category·검색·상세·option 중 필요한 MCP를 연결한다. URL-first에서는 URL을 사용자 진입으로 존중하면서 상세·해당 날짜 option MCP를 사용할 수 있으면 함께 연결한다. 두 경로를 우열로 나누지 않는다.
- 상대 날짜 해석이 필요하면 `getCurrentTime`을 먼저 사용한다.
- 도시 category가 필요하면 `getCategoryList`의 실제 value를 사용하고 추측하지 않는다.
- 후보 탐색은 `searchTnas`, 상세 근거는 `getTnaDetail`, 지정 날짜 option은 `getTnaOptions`로 가져온다.
- 사용자가 URL을 줬어도 product ID와 URL을 임의로 만들지 않고 현재 tool 입력과 결과의 일치를 확인한다.

### 3. versioned acquisition bundle

각 호출에서 다음을 보존한다.

- tool 이름과 실제 request args
- 호출·확인 시각
- 성공·실패와 fallback
- raw response content
- product ID·공개 URL·날짜·option의 canonical mapping
- 말줄임·필드 부재·현재 데이터로 판정할 수 없는 구역

결정론적 validator/compiler는 raw receipt에서 canonical source bundle을 만들고 다음 상대 일관성을 검사한다.

- 검색 결과의 product ID·URL과 상세·option 결과가 같은 상품인가
- option 조회 날짜가 사용자 요청 날짜와 같은가
- option의 연령·최소 구매 수량·선택 축이 사용자 일행과 맞는가
- 시작가, option salePrice, 단순 수량 계산, checkout 최종 합계를 서로 다른 값으로 표시하는가
- 잘린 설명이나 취소 정책을 전체 원문으로 승격하지 않는가

MCP 호출과 자연어 의미 해석은 host skill이 맡고, raw receipt·scope·option·provenance 상대 일관성은 결정론적 층이 맡는다.

### 4. 사용자에게 보이는 후보 판단

결과 첫 화면에는 다음만 우선한다.

- 지금 사용자가 할 일 한 가지
- 실제 날짜에 검토 가능한 2~3개 후보 또는 그보다 적은 이유
- 후보별 상품명·링크와 일행에 맞는 option 설명
- API가 보고한 날짜 availability와 가격 field의 정확한 의미
- 사용자 필수 조건 중 공개 근거로 확인된 것
- 명시적 충돌과 그 후보를 제외해야 하는 이유
- 공개 데이터로 닫히지 않아 결제 전에 확인할 것

product ID·option ID·revision·scope·state path는 audit에는 보존하되 사용자 결과의 중심에 두지 않는다. 사용자가 요청하거나 오류를 진단할 때만 보여 준다.

### 5. 선택한 후보를 기존 review core로 연결

- 사용자가 한 후보를 선택하면 그 후보와 option의 source bundle, 사용자 원문, 확인된 조건과 미확정을 schema `1.1` 단일 상품 review 입력으로 compile한다.
- 직접 말한 필수 조건과 원하는 경험의 직접 요구는 다시 AI 제안처럼 승인시키지 않는다.
- AI가 새 수치·운영 기준을 만든 경우에만 사용자에게 그 기준을 결제 필수로 쓸지 묻는다.
- 상품 근거로 닫히지 않고 판매자 권위에 속하며 답에 따라 선택이 달라지는 조건만 질문으로 만든다.
- 기존 질문 승인, reply scope, conflict, revision, idempotency, 원자 저장 기능은 재사용하고 회귀시킨다.

## 완료 판정

### 기술·host acceptance

- plugin manifest와 MCP 선언이 validator를 통과하고 새 Codex 작업에서 MyRealTrip 도구가 발견된다.
- 검색형 자연어 요청 하나와 직접 URL 요청 하나가 JSON 수작업 없이 끝까지 실행된다.
- live 실행은 `search/detail/options` request·response와 확인 시각을 acquisition bundle에 보존한다.
- MCP 연동 완료에는 성공한 live 호출과 raw bundle이 필요하다. 상품 없음, 날짜 option 없음, 상세 말줄임, URL 불일치, tool 실패와 URL/본문 보완을 서로 다른 fixture와 test로 재현한다. URL 진입은 사용자가 이미 고른 상품을 바로 검토하는 정상 장면이며, MCP 실패 시에는 live로 확인하지 못한 범위를 표시한다.
- 후보 선택 뒤 생성된 schema `1.1` review가 기존 `show-card`, 조건 승인, 질문 승인, 답변 적용 test를 깨뜨리지 않는다.
- 현재 source version을 personal marketplace에 다시 설치해 명시·암묵 호출과 작업 간 복원을 확인한다. 과거 `0.1.0` cache의 host acceptance를 최신 source 증거로 사용하지 않는다.

### 실제 사용자 acceptance

완료에는 AI가 만든 통제 persona가 아니라 실제 구매를 검토하는 사용자 한 명의 원문이 필요하다.

- 사용자가 목적지·날짜·일행과 적어도 하나의 포기할 수 없는 조건 또는 원하는 경험을 자기 말로 제공한다.
- 결과를 보기 전 사용자가 현재 고려 후보, 알고 있는 충돌, 아직 확인할 것을 짧게 남긴다.
- plugin 실행 뒤 사용자가 후보 하나를 더 검토하거나, 추가 확인이 필요하다고 판단하거나, 후보를 제외하는 실제 다음 행동을 고른다.
- plugin이 새로 만든 차이가 상품 수를 늘리거나 문장을 정리한 것뿐인지, 정확한 option·충돌·미확정·권위 구분으로 판단을 바꾼 것인지 원입력과 대조한다.
- 판매자 답변이 없으면 실제 답변·구매 변화는 미검증으로 남기고, 이번 loop의 사용자 결과를 후보 선택·제외·확인 행동보다 크게 쓰지 않는다.

### 사용자-facing acceptance

- 사용자가 JSON이나 내부 ID를 작성·복사하지 않는다.
- 첫 결과만 읽고 각 후보가 남은 이유와 제외된 이유를 설명할 수 있다.
- 검색 시작가와 자신의 option 가격을 혼동하지 않는다.
- AI가 만든 운영 기준이 사용자 원래 요구나 상품 사실처럼 보이지 않는다.
- 내부 audit를 제거해도 사용자 문제·근거·다음 행동이 이어진다.

## 증거

- 실제 사용자 원문과 실행 전 판단
- MCP tool schema 확인 기록과 live request·response bundle
- canonical source bundle과 validator 실행 결과
- 후보별 사용자-facing 결과
- 사용자의 선택·보류·제외와 그 이유
- 선택 후보에서 생성된 schema `1.1` review와 회귀 test
- 최신 설치 cache의 Codex host acceptance
- 구현 중 확인한 실패, 기준 변경, 같은 조건 재실행과 결과 차이

민감한 사용자 정보와 판매자 답변은 마스킹 원칙을 정한 뒤 보존한다. 공개 링크는 이 loop의 기술 완료 조건이 아니다.

## 범위 밖

- 자동 예약·결제·판매자 메시지 전송
- 로그인 사용자의 예약·취소·변경 상태 조회
- 항공·숙소까지 포함한 전체 여행 일정 설계
- 현장 품질·의료·안전 적합성 보장
- 모든 검색 결과의 전수 비교
- 시장 대표성·구매 전환율·반복 문제 규모 일반화
- 기존 schema `1.0` state의 자동 migration

## 판정

- **ACHIEVED** — 기술·host acceptance와 실제 사용자 acceptance가 모두 통과했다.
- **CONTINUE** — Goal은 유효하지만 acquisition, 후보 판정, core 연결, host 또는 실제 사용자 검증이 남았다.
- **COURSE_CORRECTION** — Goal은 유지하되 MCP 회수·정규화, 후보 축소, 사용자 출력 또는 단일 review 연결 방식을 바꾼다.
- **REOPEN SOLUTION** — live 데이터가 사용자 후보 판단을 바꾸지 못하거나 일반 MCP 대화와 질문 문구 외의 차이가 없고, 같은 문제에 더 직접 작용하는 workflow가 필요하다.

현재 판정: **CONTINUE — search-first 통제 기술 slice와 최신 설치 replay host는 통과했다. 다음 판별은 URL-first 정상 진입과 실제 사용자 전후 판단이다.**
