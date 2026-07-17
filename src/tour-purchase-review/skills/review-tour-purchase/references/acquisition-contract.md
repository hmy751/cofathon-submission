# MyRealTrip acquisition과 후보 선택 계약

acquisition schema `1.0`은 MyRealTrip MCP request·raw response를 보존하고 같은 raw에서 상품·URL·날짜·option·가격 의미를 다시 만드는 계약이다. 기존 review schema `1.1`과 수명이 다르며 어느 한 version을 다른 version으로 추정하지 않는다.

## 기능 경계

- acquisition은 사용자의 자연어 의미를 대신 판단하지 않는다.
- 결정론적 층은 raw response의 상대 일관성, gid·URL alias, 요청 날짜, option·단가·최소 수량, 말줄임과 데이터 한계를 고정한다.
- skill은 사용자 원문에서 개인 조건·직접 요구·AI 도출 후보를 구분하고 canonical candidate의 실제 근거와 대조한다.
- 날짜에 option이 노출된 후보는 `추가 검토 후보`다. 예약·재고·checkout 총액·판매자 이행이 확정된 후보가 아니다.

## acquisition bundle 입력

필수 top-level 필드는 다음과 같다.

- `acquisition_schema_version`: `1.0`
- `bundle_id`: 고유한 비어 있지 않은 문자열
- `fixture_notice`: fixture면 현재 live·실제 사용자·판매자 증거와의 차이를 설명
- `entry`
  - `kind`: `search_first` 또는 `url_first`
  - `requested_date`: `YYYY-MM-DD`
  - `participants[]`: 고유 `participant_id`와 사용자가 직접 말한 `declared_type`
  - search-first면 `query`
  - `user_input_provenance.kind/source_ref/excerpt`
- `calls[]`: 각 MCP 호출의 immutable receipt

각 call은 다음을 보존한다.

- `call_id`, `tool`
- 실제 `request`
- ISO 8601 `started_at`, `completed_at`
- `status`: `success` 또는 `failure`
- 성공이면 원래 `CallToolResult` 전체를 담은 `raw_response`
- 실패면 원 오류를 축약하지 않은 `error`

search-first의 `entry.query`와 각 성공한 `searchTnas.request.query`는 정확히 같아야 한다. 사용자가 말한 검색어와 다른 request의 결과를 같은 acquisition으로 묶지 않는다.
caller가 `status=success`라고 적었더라도 원 `CallToolResult.isError=true`이거나 payload가 `success=false`이면 성공 receipt로 수용하지 않는다.

현재 source의 deterministic compiler가 지원하는 search-first 세로 슬라이스는 `searchTnas`, 선택한 상품의 `getTnaDetail`, 같은 상품·날짜의 `getTnaOptions` 성공 receipt가 필요하다. category와 현재 시각 call은 필요할 때 bundle에 함께 보존할 수 있지만 후보 canonicalization을 대신하지 않는다.

`entry.kind=url_first`는 정상 사용자 진입을 나타내는 예약 vocabulary지만 현재 compiler는 아직 canonical candidate를 만들지 않고 `URL_FIRST_NOT_IMPLEMENTED`로 명시적으로 거부한다. URL-first 사용자는 검색부터 다시 하게 하지 않는다. host skill이 실제 detail·날짜 option MCP와 공개 URL·사용자 제공 본문을 함께 확인하고 기존 schema `1.1` `start-review`로 이어 간다. 검색 receipt를 합성하거나 이 경로를 search-first validator 통과로 기록하면 안 된다.

`raw_response.content[]`의 text 안 JSON을 다시 파싱할 수 있어야 한다. 보기 좋은 Markdown이나 `copy_text`만 다시 작성한 것은 raw receipt가 아니다.

## canonical acquisition

다음 명령은 bundle을 변경하거나 새 state를 만들지 않고 raw에서 canonical projection을 다시 계산한다.

```bash
python3 <PLUGIN_ROOT>/scripts/tour_purchase_review.py validate-acquisition \
  --bundle <ACQUISITION_JSON>
```

canonical 결과는 최소한 다음을 분리한다.

- 원본 receipt와 그 canonical digest
- 요청 날짜·participant
- 검색에서 확인한 상품명·URL·검색 시작가
- 같은 gid를 가리키는 검색 URL과 공개 상세 URL alias
- 날짜 조회상 availability와 option ID·명칭·unit·최소 구매 수량
- option `salePrice`의 단가 의미와 통화
- API가 보고한 `availablePurchaseQuantity`
- 잘린 detail 구역, 좌석·checkout·전체 규정으로 확대할 수 없는 limitation

`experiences.myrealtrip.com/products/{gid}`와 `www.myrealtrip.com/traveler-experiences/{gid}`는 gid가 같을 때만 alias로 수용한다. 문자열이 다르다는 이유로 다른 상품이라 하거나, gid가 다른 URL을 같은 상품으로 합치지 않는다.

다음 날짜는 모두 같아야 한다.

- `entry.requested_date`
- `getTnaOptions.request.selectedDate`
- raw `searchParams.selectedDate`
- raw `selectedDate`

검색 시작가와 option 단가는 별도 `kind`로 유지한다. `salePrice × quantity`는 단순 계산일 뿐 checkout 최종 합계가 아니다. 반복되는 `availablePurchaseQuantity=999`는 보고된 값 그대로 보존하지만 실제 좌석 수나 확정 재고라고 설명하지 않는다. 보고 구매 가능 수량이 `0`인 option은 명시적 충돌로 남기고 선택할 수 없게 한다. `0`보다 큰 수를 실제 잔여 좌석 보장으로 확대하지 않는다.

detail 최상단 title은 상품명이나 기본 option으로 사용하지 않는다. `...` 또는 `…`로 잘린 설명·취소 정책은 limitation이며 그 구역 전체를 근거로 쓰지 않는다.
detail에 검토할 `Title/Text/Caption` 본문이 전혀 없으면 `detail_content_missing`으로 남긴다. review snapshot에 검색 제목을 재접근 표식으로 둘 수는 있지만 `search_title_only`이며 완전한 정책 근거가 아니다.

participant의 `declared_type`과 option의 성인·아동 unit 표기가 직접 충돌하면 그 option은 선택하지 않는다. 현재 표기에서 구분을 추출할 수 없거나 별도 건강·신체 제한이 보이지 않는 경우에는 허용으로 바꾸지 않고 확인 필요로 남긴다. 양수 `availablePurchaseQuantity`는 일행 수와 같은 좌석 단위라고 확정할 수 없으므로 일행 전체 재고 보장으로 사용하지 않는다.

## 선택 후보를 review schema `1.1`로 연결

selection은 다음 shape를 사용한다.

```json
{
  "selection_schema_version": "1.0",
  "selection_id": "selection-id",
  "selected_at": "2026-07-17T22:08:05+09:00",
  "product_id": "3153585",
  "option_id": "220695",
  "participant_ids": ["adult-1", "adult-2"],
  "quantity": 2,
  "review_input": {
    "schema_version": "1.1",
    "review_id": "review-id",
    "recorded_at": "2026-07-17T22:08:05+09:00",
    "personal_conditions": [],
    "desired_experiences": [],
    "conditions": [],
    "questions": []
  }
}
```

실제 `conditions`는 하나 이상이어야 하며 기존 [state 계약](./state-contract.md)을 따른다. selection의 `review_input`에는 사용자가 `scope`나 `product_snapshot`을 작성하게 하지 않는다.

compiler는 다음을 결정적으로 수행한다.

- product와 option이 canonical candidate에 실제로 있는지 확인
- `quantity == participant_ids` 수, option 최소 구매 수량 충족, 보고 구매 가능 수량이 0이 아님을 확인
- 사용자가 밝힌 성인·아동 구분과 option unit의 직접 충돌이 아님을 확인
- 선택 product·날짜·participant·option명으로 단일 review `scope` 생성
- 검색 상품명과 canonical URL, detail 원문·확인 시각, acquisition digest로 `product_snapshot` 생성
- 모든 condition·question scope를 같은 값으로 bind
- 시작가, option 단가, 단순 수량 계산, checkout 미확정의 provenance 보존
- entry의 사용자 원문 provenance와 CLI가 사용한 raw bundle 재접근 경로를 review의 acquisition provenance에 보존
- 마지막에 기존 `validate_start_input()`으로 schema `1.1` 전체 검증

다음 명령은 compile이 성공한 뒤에만 revision 0 state를 create-only로 저장한다.

```bash
python3 <PLUGIN_ROOT>/scripts/tour_purchase_review.py start-review-from-acquisition \
  --bundle <ACQUISITION_JSON> \
  --selection <SELECTION_JSON> \
  --state <STATE_JSON>
```

bundle에 없는 product·option, 날짜 불일치, gid 불일치, 최소 수량 미달, malformed raw response, schema version 오류가 있으면 state 파일을 만들지 않는다. 원 acquisition과 selection 파일도 바꾸지 않는다.

## 사용자 결과 계약

후보 결과는 다음을 먼저 보여 준다.

1. 지금 할 행동 하나
2. 최대 3개 추가 검토 후보 또는 그보다 적은 이유
3. 후보별 상품명·링크·요청 날짜 option
4. 검색 시작가와 option 단가의 차이
5. 사용자 요구 중 응답이 직접 닫은 것
6. 명시적 충돌
7. 데이터 누락·말줄임·권위 때문에 결제 전에 확인할 것

필드가 없으면 `확인 필요`다. 자동 제외는 명시적 충돌에만 사용한다. 내부 gid·option ID·digest·bundle path는 audit에 보존하되 기본 사용자 결과의 중심에 두지 않는다.
