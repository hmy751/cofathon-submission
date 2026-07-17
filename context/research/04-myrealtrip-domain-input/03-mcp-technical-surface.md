# 03 — 마이리얼트립 MCP 기술 자료 지도

상태: 2026-07-10 과거 receipt + 2026-07-17 live spot check + Loop 03 단일 search-first raw bundle 보존

## 역할

MCP 자료는 가능한 솔루션이 어떤 공개 데이터를 읽을 수 있는지 판단하는 기술 입력이다. 사용자 문제의 존재·빈도·중요도를 증명하지 않는다.

## 공식 문서에서 당시 확인했다고 기록한 것

- endpoint: `https://mcp-servers.myrealtrip.com/mcp`
- 항공·숙소·투어/액티비티 상품 검색
- 투어/액티비티 상품 상세 설명·이미지·리뷰
- 날짜별 API availability와 가격 field
- 도시별 카테고리
- 회사 회고상 API key 없이 AI coding tool 연결

재접근 경로:

- [개발자 문서 색인](https://docs.myrealtrip.com/llms.txt)
- [AI-readable 전체 문서](https://docs.myrealtrip.com/llms-full.txt)
- [개발자센터 MCP 화면](https://docs.myrealtrip.com/#/api/mcp/overview)
- [OBA 위켄드톤 회사 회고](https://blog.myrealtrip.com/yeoleo-dun-apiga-gyeolgwamulro-dolaogiggaji-mairieolteuribyi-oba-wikendeuton-hoego/)

현재 저장소에는 위 개발자 문서의 본문 snapshot이 없다. 2026-07-17에는 host에 노출된 tool schema와 일부 live 응답을 다시 확인했지만, 공식 문서 전체의 최신 schema·인증·한도·가용성을 확인한 것으로 쓰지 않는다.

## 과거 실제 실행 receipt

2026-07-10 AX 작업의 `context/process/26-loop-01-first-implementation-and-operations-retro.md:26-33`에는 다음 실행이 기록돼 있다.

- 공식 endpoint의 `initialize`와 `tools/list` 실행
- `searchTnas`가 상품 `3886992`와 당시 URL 반환
- `getTnaDetail`이 기본 시각, 미성년자 티켓·예약비, 예약 후 메시지 절차 반환
- `getTnaOptions`가 2026-08-12의 API availability와 1~4명 가격 구조 반환

이는 해당 날짜에 상품 검색·상세·옵션·가격을 실제로 읽은 receipt다. 이 과거 기록만으로 현재도 같은 tool 이름·schema·데이터가 제공된다고 전제하지 않으며, 2026-07-17 재확인은 아래에서 별도로 다룬다.

## 2026-07-17 live spot check

현재 Codex host에서 `getCurrentTime`, `getCategoryList`, `searchTnas`, `getTnaDetail`, `getTnaOptions`의 입력 schema를 다시 확인하고 실제 호출했다.

- `세부` category 18개와 `totalCount: 460`
- `세부 오슬롭 가와산` 검색 결과의 현재 상품명·평점·리뷰 수·시작가·URL
- 상품 `3409993`과 비교 후보 `3804181`의 상세
- 상품 `3409993`, 날짜 `2026-08-01`의 option 축·연령·최소 수량·option ID·판매가·구매 가능 수량 field

상세 설명·정책은 일부 말줄임이 있었고, 개별 후기 본문은 확인하지 못했다. 검색 시작가와 option 판매가, 단순 수량 계산과 checkout 최종 합계, 구매 가능 수량 field와 실제 좌석 확정을 서로 대체하지 않는다.

상세 관찰과 주장 상한은 [2026-07-17 공개 MCP live 확인 기록](../../sources/myrealtrip/2026-07-17_public-mcp-live-check.md)에 남겼다. 첫 spot check의 raw response envelope 전문은 보존하지 못했으므로 그 실행 자체를 Loop 03의 재현 가능한 제품 증거로 사용하지 않는다.

## 후속 Loop 03 search-first capture

같은 날 구현용 통제 입력 `세부 캐녀닝 / 2026-08-01 / 성인 2명`으로 `searchTnas`, `getTnaDetail(3153585)`, `getTnaOptions(3153585)`를 다시 호출했다. 실제 request·UTC 시작/완료 시각·원래 `CallToolResult`는 [source fixture](../../../src/tour-purchase-review/fixtures/loop-03/live-search-first-acquisition.json)에 보존했다.

이 bundle은 같은 raw에서 상품·URL·날짜·option·가격 의미를 다시 계산하는 search-first compiler의 근거다. 실제 사용자, 지속적 재고, 예약 확정, 모든 상품·실패 경로를 증명하지 않는다. 비교 상품까지 포함한 설치 host 실행과 최신 설치 replay 결과는 [Loop 03 구현 기록 02](../../engineering/03-live-purchase-entry/02-search-first-slice-implementation.md)가 소유한다.

## 확인하지 못한 것

- 판매자 메시지 전송과 답변 수신
- 로그인 사용자의 예약·결제·변경·취소 상태
- CS ticket·상담 thread·처리 이력
- 판매자 이행·재고·예약 확정의 보증
- 사용자의 연령·신체·관계·일정·양보 가능한 조건
- 현재 browser tab·과거 대화의 자동 인식
- 문제를 해결하는 write operation 전반
- 최신 인증·rate limit·전체 field completeness·지속적 service availability

## 이후 문제–솔루션 분석에서의 사용 규칙

- 문제 게이트: 승인 권한 없음
- 솔루션 발산: 어떤 공개 사실을 읽을 수 있을지 제약을 구체화
- 솔루션 게이트: 필요한 입력과 실제 제공 범위가 맞는지 판정
- 엔지니어링 loop의 live acceptance: 공식 문서와 실제 endpoint를 다시 확인하고 raw request·response·시각을 보존
- 외부 설명: MyRealTrip MCP를 live 상품·option 판단의 핵심 capability로 설명하되, URL 입력과 경쟁시키거나 tool 호출만으로 사용자 가치 검증이 끝났다고 쓰지 않음

사용자 문제의 존재는 MCP에서 역산하지 않는다. 선택한 솔루션에서는 상품 선택 전에는 MCP 검색을, 선택 후에는 URL 입력과 MCP 상세·option 확인을 장면에 맞게 결합하고, 최신 공개 데이터가 판단을 어떻게 바꾸는지 확인한다.
