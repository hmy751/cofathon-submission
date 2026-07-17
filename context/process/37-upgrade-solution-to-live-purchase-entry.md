# live 상품 후보 탐색으로 솔루션·구현 Goal 확장

날짜: 2026-07-17

후속 교정: URL과 MCP를 경쟁시키지 않고 사용자 장면에 맞는 진입과 필요한 live 조회를 결합하는 결정은 [process/38](./38-choose-entry-by-user-scene-and-use-mcp-fully.md)이 소유한다. 아래 기록은 당시 결정과 조사 근거를 보존한다.

## 사용자 교정

사용자는 현재 plugin이 기술 상태와 내부 구조를 먼저 보여 주고, 실제 사용자가 여행 상품을 고르는 장면은 약하다고 지적했다. 선택한 상품과 이미 구조화된 조건이 있어야 시작하는 흐름을 실제 사용자의 구매 전 상황으로 구체화하고, 마이리얼트립 MCP의 현재 상품 데이터를 제품 안에 연결하라고 결정했다.

이번 결정은 기능 하나를 덧붙이는 정도가 아니다. 솔루션의 주 진입점을 `선택한 상품을 검토`에서 `여행 상황으로 실제 결제 후보를 찾고 좁힌 뒤 선택 상품을 깊게 검토`로 앞당긴다. Mission과 Campaign Goal은 바꾸지 않지만, 선택한 솔루션의 workflow와 최상위 구현 Goal은 수정한다.

## 유지하는 문제 통찰과 바꾸는 제품 장면

유지하는 문제 통찰은 다음과 같다.

- 사용자가 이미 아는 개인 조건은 실제 상품·옵션과 대조돼야 한다.
- 원하는 경험은 체류·이동·대기·가이드 동행 같은 확인 가능한 운영 조건으로 풀어야 한다.
- 상품 근거로 닫히지 않으면서 결제를 바꾸는 조건만 답할 권위에 맞게 확인해야 한다.
- 판매자 답변은 대상 상품·날짜·일행·옵션 범위 안에서만 적용해야 한다.

바꾸는 제품 장면은 다음과 같다.

- 이전: 사용자가 상품을 먼저 고르고 URL·본문과 조건을 주면 질문과 답변 뒤 상태를 관리한다.
- 이후: 사용자가 목적지·날짜·일행·숙소 위치·포기할 수 없는 조건·원하는 경험을 자연어로 말하면, plugin이 현재 판매 상품과 날짜별 옵션을 조회해 실제 결제 후보를 좁힌다. 공개 데이터로 닫힌 것, 충돌, 아직 확인할 것을 후보별로 보여 주고, 사용자가 한 후보를 고르면 기존 질문·답변 재판정 흐름으로 이어진다.

선택한 상품 URL로 바로 시작하는 경로도 유지하지만 보조 진입점으로 둔다. 상품을 아직 고르지 않은 사용자가 실제 구매 후보를 찾는 흐름을 주 진입점으로 삼는다.

## 2026-07-17에 다시 확인한 MyRealTrip MCP

현재 Codex host에서 다음 도구와 입력 schema를 직접 확인했다. 상세 관찰과 raw 미보존에 따른 주장 상한은 [2026-07-17 공개 MCP live 확인 기록](../sources/myrealtrip/2026-07-17_public-mcp-live-check.md)에 남겼다.

- `getCurrentTime`
- `getCategoryList(city)`
- `searchTnas(query, category?, page?, perPage?, sort?)`
- `getTnaDetail(gid, url)`
- `getTnaOptions(gid, url, selectedDate)`

실제 호출에서 다음을 확인했다.

- `getCategoryList("세부")`는 도시별 category value와 총 상품 수를 반환했다.
- `searchTnas("세부 오슬롭 가와산")`는 현재 상품명·평점·리뷰 수·시작가·상품 URL을 반환했다.
- 상품 `3409993` 상세는 포함·불포함, 미팅 시각·장소, 평점·리뷰 수, 취소 정책 일부를 반환했다.
- `2026-08-01` option 조회는 날짜 예약 가능 여부, 옵션 축, 연령 범위, 최소 구매 수량, option별 판매가와 구매 가능 수량 field를 반환했다.

동시에 데이터 경계도 확인했다.

- 상세 설명과 취소 정책 일부는 MCP 표시 자체가 말줄임으로 끝났다.
- 검색 시작가는 선택 option의 가격이나 checkout 최종 합계가 아니다.
- `availablePurchaseQuantity` 값은 실제 좌석·예약 확정을 독립적으로 보장하지 않는다.
- 이번 확인에서 판매자 메시지 전송·답변 수신, 로그인 사용자의 예약 상태, 결제·변경·취소 write operation 도구는 발견하지 못했다. 전체 `tools/list` raw를 보존하지 않았으므로 공개 surface 전체에 기능이 없다는 독립 재검증 가능한 주장으로 확대하지 않는다.
- 상세 응답에서 개별 후기 본문은 확인하지 못했고 평점과 리뷰 수만 확인했다.

따라서 MCP는 추천의 명분이 아니라 현재 판매 상품·날짜별 option 근거를 가져오는 입력 계층이다. 누락·말줄임·시점 의존성을 제품이 숨기지 않아야 한다.

## 이전 실행에서 확인한 ingestion 실패

폐기한 Loop 02에서는 main이 MCP 검색·상세·option 결과를 수동으로 Markdown과 `start-review` JSON에 옮겼다. 첫 실행 payload에는 공통 입력에 있던 공개 사실 7개가 빠졌고, MCP tool 이름·request·response envelope 전문도 저장하지 않았다. 보완 재실행으로 결과를 고쳤지만, 이 과정은 자연어 host와 구조화 core 사이를 사람의 수작업으로 연결하면 근거 누락을 반복할 수 있음을 보여 줬다.

현재 tree에서는 폐기됐지만 Git commit `a6ada5a`의 다음 두 기록에서 누락 항목과 raw 경계를 다시 확인할 수 있다.

- `context/engineering/02-live-product-controlled-evidence/evidence/22-first-run-input-omission-and-adopted-diff.md`
- `context/engineering/02-live-product-controlled-evidence/evidence/23-myrealtrip-lookup-minimum-source-and-raw-boundary.md`

이번 업그레이드는 이 실패를 다음 구조로 교정한다.

```text
사용자 자연어
  → MyRealTrip MCP live 조회
  → versioned acquisition bundle에 request·response·시각 보존
  → 상품·날짜·option·일행의 상대 일관성 검증
  → 사용자에게 보이는 후보별 결제 판단
  → 선택한 후보만 기존 review state와 판매자 답변 흐름으로 연결
```

## 선택한 구현 경계

다음 세 대안을 비교했다.

1. 기존 skill에 MCP 호출 지시만 추가한다.
   - 구현은 작지만 MCP 결과를 다시 수동 JSON으로 옮기는 누락과 provenance 약점을 막지 못한다.
2. 기존 review schema를 즉시 다상품 schema로 전면 교체한다.
   - 후보 탐색과 한 상품의 답변 상태가 한 계약에 섞이고, schema `1.0`→`1.1` migration도 제공하지 않는 현재 경계에서 호환 비용이 너무 커진다.
3. live 상품 회수·후보 비교를 별도 acquisition/session 계약으로 만들고, 사용자가 고른 한 후보를 기존 schema `1.1` review core에 넘긴다.
   - 사용자 진입과 근거 회수를 새로 닫으면서 Loop 01의 승인·scope·답변·저장 엔진을 재사용할 수 있다.

3번을 선택한다. 새 계약은 MCP raw receipt와 후보·option normalization을 소유하고, 기존 schema `1.1`은 선택한 단일 상품의 조건·질문·판매자 답변 상태를 계속 소유한다.

## Goal amendment

이전 최상위 구현 Goal의 중심은 `실제 상품 한 건 + 여행자 조건 → 질문 → 답변 뒤 재판정`이었다.

새 최상위 구현 Goal은 다음 상태까지 앞당긴다.

> 사용자가 상품을 미리 고르거나 JSON을 만들지 않아도 여행 상황을 자연어로 말하면, plugin이 현재 판매 상품과 날짜별 option을 조회해 실제 결제 후보를 근거·충돌·미확정으로 좁히고 한 후보의 다음 행동을 고르게 한다. 선택한 후보는 질문 승인과 판매자 답변 범위 재판정까지 같은 검토로 이어진다.

Mission과 Campaign Goal의 완료 의미, 실제 사용자 근거를 요구하는 상한, 두 증거 채널은 약화하지 않는다. MCP 연결과 기술 test만으로 사용자 가치가 성립했다고 쓰지 않는다.

## 다음 loop

과거 Loop 02는 실제로 개방·수행된 뒤 폐기됐으므로 번호를 재사용하지 않는다. 다음 구현 단위는 [Loop 03 — live 결제 후보 진입](../engineering/03-live-purchase-entry/goal.md)으로 연다.

Loop 03은 다음 한 상태 변화를 닫는다.

- 실제 사용자가 자연어 여행 상황을 말한다.
- plugin이 현재 MyRealTrip MCP로 상품·상세·날짜별 option을 가져오고 원응답을 보존한다.
- 사용자는 JSON·product ID·option ID·state path를 다루지 않고 실제 결제 후보, 충돌, 미확정과 다음 행동을 이해한다.
- 사용자가 한 후보를 선택하면 기존 단일 상품 review core로 이어진다.

실제 판매자 답변 확보와 외부 배포는 Loop 03과 최상위 구현 Goal의 필수 완료조건이 아니다. 실제 답변을 얻으면 답변 적용과 구매 변화 범위의 추가 증거가 되며, 얻지 못하면 사용자 가치 주장을 후보 선택·제외·추가 확인 행동보다 크게 쓰지 않는다.

## 다시 열 조건

- live 검색이 사용자 조건에 맞는 후보를 좁히지 못하고 일반 상품 검색 결과를 다시 보여 주는 데 그친다.
- MCP 상세·option 데이터의 누락이 커서 사용자 붙여넣기보다 신뢰 가능한 판단을 만들지 못한다.
- 다상품 후보 탐색과 단일 상품 답변 흐름을 분리한 구조가 사용자에게 오히려 반복 입력을 만든다.
- 실제 사용자가 후보·충돌·미확정의 차이를 이해하지 못하거나 다음 행동을 고르지 못한다.
- 일반 LLM에 같은 MCP 도구와 요청을 준 결과와 질문 문구 외의 차이가 없다.
