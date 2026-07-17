# Loop 03 구현 기록 02 — search-first slice와 설치 host acceptance

확인일: **2026-07-17 KST**

상태: **통제 기술 slice 통과 / Loop 03 CONTINUE**

## 판별 질문

사용자가 목적지·날짜·일행·포기할 수 없는 조건을 자기 말로 주었을 때, 설치된 plugin이 현재 MyRealTrip 검색·상세·날짜 option을 이용해 추가 검토 후보를 만들고, 한 후보를 고르면 내부 ID 재입력 없이 기존 결제 전 review 카드까지 이어지는가.

이 기록의 host 입력은 실제 구매 사용자가 아니라 구현자가 만든 통제 시나리오다. 따라서 기능 경로와 데이터 경계는 판정하지만 실제 사용자 가치·선택 변화는 판정하지 않는다.

## 구현한 범위

- plugin version: `0.3.0+codex.20260717135144`
- MCP declaration: `.mcp.json`의 `https://mcp-servers.myrealtrip.com/mcp`
- acquisition schema `1.0`
  - actual request args, UTC 시작·완료 시각, status, 원래 `CallToolResult` 보존
  - raw replay에서 product·URL·날짜·option·가격·말줄임 경계 재계산
  - `CallToolResult.isError=true`, payload `success=false`, gid·URL·날짜 불일치 거부
- 사용자 기능
  - `show-shortlist`: 최대 3개 추가 검토 후보, 가격 의미, 적합·충돌·확인 필요, `더 검토 / 보류 / 제외`
  - `start-review-from-acquisition`: 선택 후보와 option을 기존 schema `1.1` review로 compile
  - `show-card`: 내부 ID를 숨기고 현재 판단, 근거, 미확정, 승인 전 질문 초안, 답변별 다음 판단 표시
- 데이터 금지선
  - 날짜 option 노출은 예약 확정이 아니다.
  - `availablePurchaseQuantity=999`는 좌석 999개가 아니다.
  - 검색 시작가, option 단가, `단가 × 인원` 단순 계산, checkout 최종액을 구분한다.
  - 없는 제한은 허용으로 바꾸지 않고, 잘린 정책은 전체 규정으로 쓰지 않는다.

## 로컬 검증

source에서 다음 결과를 확인했다.

- 전체 test: `Ran 60 tests` / `OK`
- skill quick validator: `Skill is valid!`
- plugin validator: `Plugin validation passed`
- source → personal marketplace source `<LOCAL_HOME>/plugins/tour-purchase-review` → 설치 cache diff: `__pycache__` 제외 일치
- 최신 설치 root: `<LOCAL_HOME>/.codex/plugins/cache/personal/tour-purchase-review/0.3.0+codex.20260717135144`

두 validator는 기본 Python과 Codex bundled Python에서 `PyYAML`이 없어 시작 전에 한 번씩 실패했다. 이후 `PyYAML`이 있는 `<VALIDATOR_PYTHON>`로 같은 validator를 다시 실행해 위 성공 결과를 얻었다. 이는 plugin 기능 실패가 아니라 validator 실행 interpreter의 dependency 차이다.

## 설치 host 1 — 실제 MCP 호출과 후보→review

host final이 `0.3.0+codex.20260717134139`로 보고한 설치본을 빈 임시 작업에서 명시적으로 호출했다. 통제 입력은 다음 의미를 보존했다.

> 2026-08-01 세부에서 성인 2명이 캐녀닝을 하려 한다. 실제 세부시티 호텔 픽업과 정부 인증 현지인 가이드 동행은 포기할 수 없다. 실제 사용자 증거가 아닌 설치 acceptance 시나리오다.

실제 MCP 호출은 7회였다.

- `searchTnas` 1회
- `getTnaDetail` 3회
- `getTnaOptions` 3회
- 호출 구간: `2026-07-17T13:44:04.937Z`–`2026-07-17T13:44:32.917Z`

raw bundle과 재생 결과:

- 임시 raw: `<TEMP_ROOT>/tour-plugin-host-explicit.4LSzpl/acceptance-acquisition.json`
- 파일 SHA-256: `c5e4cbfe86057de2ba7160ca8f8c701e645483e03071f8bbe7114be870e0a365`
- canonical source digest: `d86e682d89f62f555464ef5c9cce8594c10352d7d91977f759a7c9103680af04`
- canonical result digest: `0b90612a6189f98dec783cce0c2d79ef4e34aecfc8d6748cbbe487c4aa2f1024`
- validator 전후 raw 파일 SHA-256 동일

사용자 장면의 결과는 다음과 같았다.

1. 트리쉐이드 캐녀닝 후보는 2026-08-01 성인 option 144,414원, 2명 단순 계산 288,828원이었다. 정부 인증 현지인 가이드는 상세 응답에 명시됐고, 실제 호텔 무료 pickup 범위는 닫히지 않았다.
2. 로컬페이지 가와산 캐녀닝은 검색 시작가 123,500원이 최소 10명 option이었다. 성인 2명에게 검토 가능한 조인 144,000원/인과 2인 단독 184,500원/인이 별도로 노출됐다.
3. 오슬롭+캐녀닝+모알보알 후보는 검색 시작가 226,000원이 최소 10명 option이었다. 2명 기준 조인 250,900원/인과 2인 단독 291,400원/인이 별도로 노출됐다.

첫 후보와 `캐녀닝 계곡점프 / 마사지 없음` option을 선택한 후 schema `1.1` state가 생성됐다.

- phase: `question_approval_pending`
- decision: `hold`
- 정부 인증 현지인 가이드: `satisfied`
- Quest Hotel Cebu 무료 pickup: `needs_seller`
- bundle reference와 두 canonical digest: state 재검증 결과 일치

후속 host prompt에서 Quest Hotel의 정확한 이름·주소를 추가했다. 따라서 “처음 한 번 말한 모든 조건이 재입력 없이 끝까지 이어졌다”는 acceptance로 쓰지 않는다. 또한 host가 만든 selection의 provenance kind 일부는 `actual_user_input`이지만 실행 자체는 통제 acceptance이므로 실제 사용자 증거로 사용하지 않는다.

## 설치 host 2 — 최신 renderer 재설치 확인

첫 host에서 두 사용자 경험 결함을 발견했다.

- 후보별 최소 구매 수량 충돌이 같은 문장으로 여러 번 반복됐다.
- 질문 승인 단계가 질문을 승인하라고 하면서 실제 질문 초안을 숨겼다.

두 결함을 고치고 cache-buster를 `0.3.0+codex.20260717135144`로 바꿔 다시 설치했다. 별도의 빈 임시 작업에서 아래처럼 skill 이름을 직접 지정하지 않은 통제 prompt로 설치 skill이 선택됐고, 앞 host의 raw bundle과 review state를 최신 설치본에서 read-only로 재생했다.

> “통제된 최종 설치 acceptance 테스트다. skill 이름은 지정하지 않는다. 현재 설치된 여행 상품 결제 전 검토 플러그인을 사용해라. 라이브 MCP 획득은 직전 설치 테스트에서 이미 했으므로 이번에는 다시 호출하지 말고, 보존된 raw bundle과 review state를 현재 설치본으로 재생해라.”

- host directory: `<TEMP_ROOT>/tour-plugin-host-final.iOcARz`
- host session id: `<LOCAL_IDENTIFIER>`
- final output: `<TEMP_ROOT>/tour-plugin-host-final.iOcARz/final-acceptance.md`
- plugin root: `<LOCAL_HOME>/.codex/plugins/cache/personal/tour-purchase-review/0.3.0+codex.20260717135144`
- `validate-acquisition`, `show-shortlist`, `show`, `show-card`: 모두 exit `0`
- 후보 2·3의 같은 최소 구매 충돌: 후보마다 한 번만 표시
- 질문 승인 카드: Quest Hotel Cebu 무료 pickup 질문 초안, 미전송 상태, 충족·불충족·불명확 답변별 다음 판단 표시
- live MCP 재호출: 없음
- 파일 수정·예약·결제·메시지 전송: 없음

이 두 번째 실행은 최신 설치 renderer와 skill load를 검증한다. 최신 version이 live MCP 7회를 새로 호출했다는 증거는 아니다. live call의 내용·시각·횟수는 첫 host raw가 직접 지지하지만, 이전 cache-buster version 귀속은 host final 보고에 한정한다.

## 설치 통합 잔여 경고

새 host에서 `tripproof@personal`과 이 plugin이 같은 `myrealtrip` MCP server 이름을 선언한다는 경고가 나왔다. Codex가 이번 실행에서는 `tour-purchase-review@personal` attribution으로 server를 등록했고 첫 host의 live tool 호출은 성공했다. 기능을 막지는 않았지만 두 plugin 동시 설치 환경의 catalog 충돌 경고는 남아 있다.

## 판정

- **통과**: search-first raw 보존·재생, 최대 3개 후보, 가격 경계, 선택 후보의 schema `1.1` 연결, 질문 승인 카드, 60개 회귀 test, 최신 설치 replay host
- **미통과**: URL-first canonical acquisition, 전체 실패·본문 보완 fixture, 실제 사용자 전후 후보 판단, 실제 판매자 답변, 예약·결제·구매 결과

현재 Loop 03 판정은 **CONTINUE**다.
