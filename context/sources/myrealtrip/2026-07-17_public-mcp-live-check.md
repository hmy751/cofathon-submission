# MyRealTrip 공개 MCP live 확인 기록

확인일: 2026-07-17 (Asia/Seoul)

상태: **방향 판단용 첫 spot check 완료 / 후속 Loop 03 구현 capture에서 raw envelope 보존**

## 목적

제품의 주 진입점을 `선택한 상품 검토`에서 `자연어 여행 상황으로 현재 결제 후보를 찾기`까지 앞당길 수 있는지 확인했다. 이번 단일 spot check만으로 Loop 03 완료나 사용자 가치가 증명되지는 않지만, MyRealTrip MCP는 검색형 장면과 URL형 장면에서 필요한 live 상품·option을 회수하는 핵심 capability로 채택했다.

## host에서 확인한 도구

- `getCurrentTime`
- `getCategoryList(city)`
- `searchTnas(query, category?, page?, perPage?, sort?)`
- `getTnaDetail(gid, url)`
- `getTnaOptions(gid, url, selectedDate)`

항공·숙소 도구도 노출됐지만 현재 선택한 솔루션은 투어·액티비티 결제 전 판단만 범위로 둔다.

## live 호출에서 확인한 범위

### 도시 category

- 요청: `getCategoryList("세부")`
- 관찰: 18개 category와 `totalCount: 460`을 반환했다.
- 의미: category value를 모델이 추측하지 않고 현재 응답에서 선택할 수 있다.

### 상품 검색

- 요청: `searchTnas("세부 오슬롭 가와산", perPage: 10)`
- 관찰: 상품 `3409993`을 포함한 현재 후보들의 상품명·평점·리뷰 수·시작가·상품 URL을 반환했다.
- 의미: 목적지·활동 의도에서 상세·option을 확인할 후보를 찾는 입력으로 쓸 수 있다.
- 한계: 검색 시작가는 사용자의 날짜·일행·선택 option 가격이나 checkout 최종 합계가 아니다.

### 상품 상세

- 요청: `getTnaDetail(3409993, 해당 응답 URL)`과 비교 후보 `3804181` 상세
- 관찰: 포함·불포함, 미팅 정보, 평점·리뷰 수, 설명과 취소 정책 일부를 반환했다. 상품 `3409993`에서는 미팅 시각 `03:30`도 확인했다.
- 한계: 설명·정책 일부가 말줄임으로 끝났고 개별 후기 본문은 확인하지 못했다. 잘린 응답을 전체 상품 원문이나 후기 내용으로 확대할 수 없다.

### 특정 날짜 option

- 요청: `getTnaOptions(3409993, 해당 응답 URL, "2026-08-01")`
- 관찰: API가 보고한 날짜 availability, option 선택 축, 연령 범위, 최소 구매 수량, option ID, `salePrice`, `availablePurchaseQuantity` field를 반환했다.
- 의미: 검색 시작가가 아니라 지정 날짜 조회에 노출된 option을 사용자 일행과 대조할 수 있다.
- 한계: `availablePurchaseQuantity`가 큰 값이어도 실제 좌석·예약 확정을 보장하지 않는다. `salePrice × 수량`도 할인·수수료·최종 선택을 반영한 checkout 총액으로 쓰지 않는다.

## 확인하지 않은 기능

- 판매자 메시지 전송과 답변 수신
- 로그인 사용자의 예약·결제·변경·취소 상태
- 재고 확보와 예약 확정
- write operation 전반
- 개별 후기 본문 전체
- 상세·정책 말줄임 이전의 전체 원문

이번 확인에서 발견한 tool은 제품이 필요한 **현재 상품 근거 회수**에는 쓸 수 있지만, 판매자 답변 loop나 예약·결제를 대신할 tool은 발견하지 못했다. 전체 `tools/list` raw를 보존하지 않았으므로 공개 surface 전체의 기능 부재를 증명한 것으로 쓰지 않는다.

## 보존 한계

첫 확인은 현재 Codex host에서 실제 tool을 호출해 방향과 field 경계를 판단한 spot check다. 이 문서에는 tool 이름·request 요약·관찰한 field와 한계만 남겼고, 당시 tool response의 raw envelope 전문과 digest는 보존하지 못했다.

따라서 다음 주장의 근거로만 쓴다.

- 2026-07-17에 공개 MCP에서 검색·상세·날짜별 option tool이 호출됐다.
- 새 acquisition 계약에서 보존·검증해야 할 field와 데이터 경계가 드러났다.

다음 주장의 근거로는 쓰지 않는다.

- 같은 응답의 재현 가능성
- Loop 03 acquisition bundle 완료
- 모든 상품·날짜의 field completeness
- 실제 사용자의 후보 선택 변화
- 판매자 답변·예약·구매 가능성

Loop 03 첫 search-first 구현 capture에서는 tool 이름·실제 request args·호출 시각·raw response를 아래 versioned bundle로 다시 보존했다. URL-first, tool 실패와 URL·본문 보완까지 포함한 전체 live acceptance는 여전히 남아 있다.

## 후속 Loop 03 구현 capture

같은 날 Loop 03 구현을 시작하면서 다음 read-only 호출을 새 bundle로 다시 수행했다.

- `searchTnas(query="세부 캐녀닝", page=1, perPage=10, sort="recommended")`
- `getTnaDetail(gid="3153585", url="https://experiences.myrealtrip.com/products/3153585")`
- `getTnaOptions(gid="3153585", 같은 URL, selectedDate="2026-08-01")`

각 call의 실제 request, UTC 시작·완료 시각, status와 원래 `CallToolResult.content`를 [Loop 03 live acquisition fixture](../../../src/tour-purchase-review/fixtures/loop-03/live-search-first-acquisition.json)에 보존했다. 여행자 조건은 통제 입력이며 실제 사용자 증거가 아니다. 이 bundle은 캡처 시점 raw response 재생과 validator 개발 근거이지, 이후에도 같은 판매·예약 상태가 유지된다는 증거가 아니다.

추가로 상품 `3442881`, `3804181`을 같은 날짜로 대조해 option data가 후보 좁히기에 어디까지 적합한지 확인했다. 그 판단과 자동 판정 금지선은 [Loop 03 데이터 적합성 게이트](../../engineering/03-live-purchase-entry/01-mcp-data-fit-gate.md)에 남겼다. 이 두 비교 호출의 raw envelope는 현재 source fixture에 포함하지 않았으므로, 재현 가능한 raw 근거는 위 `3153585` bundle 범위로 제한한다.

## 공식 재접근 경로

- [MyRealTrip 개발자 문서 색인](https://docs.myrealtrip.com/llms.txt)
- [MyRealTrip AI-readable 전체 문서](https://docs.myrealtrip.com/llms-full.txt)
- [MyRealTrip 개발자센터 MCP 화면](https://docs.myrealtrip.com/#/api/mcp/overview)
- [OBA 위켄드톤 회고](https://blog.myrealtrip.com/yeoleo-dun-apiga-gyeolgwamulro-dolaogiggaji-mairieolteuribyi-oba-wikendeuton-hoego/)
- [여행 대화형 검색 PoC 회고](https://blog.myrealtrip.com/ai-travel-conversation-search/)

공식 블로그는 MyRealTrip이 공개 API·MCP 데이터를 AI 제품 흐름에 연결한 배경과 검색·상세·option 조합의 자체 경험을 설명하는 회사 자료다. 이번 host의 실제 반환 field는 위 live 호출 관찰을 기준으로 제한한다.
