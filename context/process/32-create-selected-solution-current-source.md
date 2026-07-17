# 선택 솔루션 대표 원본 신설

날짜: 2026-07-17

## 계기

문제–솔루션 후보 선택 이유는 `problem/03`과 process/24에, 구현 완료 상태는 최상위 구현 Goal과 Loop 01에, 실제 실행 지시는 plugin skill과 상태 계약에 나뉘어 있었다. 각 문서는 자기 역할에서는 유효했지만, 현재 어떤 제품을 만들기로 했고 사용자의 판단이 어떻게 달라지는지를 처음부터 끝까지 읽는 대표 원본은 없었다.

사용자는 과거 AX 작업의 `context/solution/06-selected-solution.md`처럼 제품의 한 문장 정의·사용자 변화·대표 상태·workflow·출력·경계를 묶은 문서가 현재 프로젝트에도 필요하다고 판단했다. 해당 문서는 구조 참고로만 사용하고, 현재 솔루션에 없는 전체 일정 실행 리허설·사용자 허용 수정안·일행 재조합 기능은 가져오지 않았다.

## 결정

- `context/solution/`을 선택된 해결안의 현재판을 소유하는 문서 층으로 둔다.
- `solution/00-selected-solution.md`를 현재 선택 솔루션의 대표 원본으로 만든다.
- 대표 원본은 제품의 한 문장 정의, 두 조건 발견 경로, 사용자 변화, 핵심 workflow, 판단 상태, 출력, 근거·권위 경계, Codex plugin이어야 하는 이유, 비목표와 다시 열 조건을 소유한다.
- 엔지니어링 자료는 선택한 제품을 더 구체적으로 이해하고 누락·모순을 찾는 교정 자료로 사용하되, 현재 구현·검증 사실을 대표 원본의 구성 축으로 가져오지 않는다.
- 질문 승인과 시간차 답변 뒤 범위 있는 재판정처럼 구현 방식을 바꿔도 남는 사용자 동작은 solution에 둔다. host 상태, plugin ID, JSON schema, CLI, revision, idempotency, 원자 저장, replay, fixture와 test는 engineering과 `src/`에 남긴다.
- 문제의 반복성·원인·실제 가치가 검증됐다고 승격하지 않는다. 실제 상품 표적 검증 생략과 실제 여행자·baseline·판매자 답변 부재를 대표 원본에 그대로 남긴다.
- 세션 시작 기준인 지원 증거물 계약과 프로젝트 문서 지도에서 과거의 `문제·기능·host 열림` 상태를 현재 선택·구현 상태와 남은 실제 가치 검증으로 나눠 동기화한다.

## 문서 소유권

- 문제의 실제 근거와 Problem Statement — `context/problem/`
- 선택한 제품의 현재 동작·사용자 변화·출력·경계 — `context/solution/00-selected-solution.md`
- 최상위 구현 완료 상태와 loop 계약·실행 증거 — `context/engineering/`
- 플러그인 형태와 두 증거 채널 — `context/core/support-evidence-artifact.md`
- 이 대표 원본을 신설한 이유 — 이 process 기록

`current.md`, problem README, engineering README와 최상위 구현 Goal은 solution 대표 원본을 참조하도록 연결한다. 프로젝트 문서 층위에도 solution의 역할을 추가한다.

## Goal과 현재 커서에 미치는 영향

이번 변경은 Campaign Goal·최상위 구현 Goal·Loop 01의 완료 의미를 바꾸지 않는다. 새 기능이나 새 검증 통과를 기록하지도 않는다. 이미 선택되고 일부 구현된 솔루션의 현재 설명과 문서 소유권을 분명히 한 것이다.

현재 커서는 계속 `Loop 01 ACHIEVED / 다음 loop 선택 전`이다. 다음 loop는 실제 입력 가치 검증, 설치 없이 읽는 대표 작동 결과, AI 제작·검증 과정의 인과 가운데 최상위 Goal의 중요한 미충족 상태를 비교해 사용자가 정한다.
