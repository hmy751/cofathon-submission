# 2026-07-14 — 실제 장면 인벤토리와 상황 기반 후보 1차본

## 시작 입력

process/08에서 15개 후보 계열을 제작 후보가 아닌 rubric 대응층으로 강등하고, 실제 사람·업무·workflow에서 후보를 다시 만들기로 했다.

사용자에게 현재 접근 가능한 사람과 업무를 먼저 확인했다.

- 앞으로 1~2일 안에 대화 가능한 비개발자: 없음
- Noline 실제 사용자 접촉·제보 경로: 없음, 현재 확보하기 어려움
- 개발 밖 반복 업무와 과거 요청 사례: 사용자가 직접 목록을 만들기보다 `dev-hub`, TripProof, AX 원문을 보고 추론해 달라고 요청

따라서 `실제 사용자 있음`을 가정하지 않고, 접근성을 세 층으로 분리했다.

1. 현재 실제 사용자 접촉형
2. 사용자 본인의 과거 원문을 다시 실행할 수 있는 재현형
3. 공식 업무 설명과 공개 사례로 만드는 공개 도메인 재현형

현재 1은 없다. 2와 3만 후보 재료로 사용했다.

## 실제로 확인한 로컬 자료

### dev-hub

`resume/`, `interview/`, `track/`의 운영 문서, 외부 멘토 피드백, 실제 면접 녹취·연습 기록, team-project 원문을 확인했다.

확인된 반복 업무:

- 공고 분석→지원 판단→이력서→면접 준비 연결
- 외부 피드백 반영·부분 반영·보류와 여러 version의 수치·역할 정합성
- 공개 이력서 문장을 코드·Git·팀 기록과 대조
- 실제 면접 실패를 같은 질문으로 다시 연습
- 전사·슬라이드·메모·AI 회의록의 사실 범위 교차 확인

확인된 외부 상호작용은 멘토 피드백, 면접관 꼬리질문, 팀원의 작업 공유 요청이다. 현재 연락 가능한 비개발자가 제품 제작을 맡긴 사례는 확인되지 않았다.

### TripProof

실제 여행 자료, 마스킹 fixture, 질문셋, 반복 run에서 `특별 요청값과 보장 조건`, `취소·노쇼·현장 비용`을 구분하는 실패를 확인했다.

이 자료는 외부 실사용자 검증이 아니라 사용자 본인의 실제 자료를 이용한 재현이다. TripProof를 새 후보로 재포장하지 않고 다음 방법만 유지했다.

- 실제 원문과 synthetic fixture 분리
- 같은 원문·질문·runtime으로 재검증
- 단일 성공 실행을 성과로 쓰지 않기
- 원안과 사람 수정의 출처 분리

### AX인재전쟁-해커톤

전체 작업본의 sources, raw logs, process, Git을 우선 확인했다. 공개 상품 조사에서 현재 판매 상태를 오인했다가 활성 상품으로 교체한 과정, 대량 자료의 사실·추론·미확인을 다시 확인한 사용자 발화, 제출 산출물 정합성·upload 실패를 확인했다.

가족 여행 fixture와 판매자 답변은 합성이므로 실제 사용자 장면으로 쓰지 않았다. worker·fresh 검증과 실패 후 동일 재검증은 후보가 아니라 방법 층으로만 유지했다.

## 공개 도메인 조사

사용자 창을 움직이지 않는 background 검색으로 KRAFTON·PUBG 공식 자료를 확인했다.

- PUBG STUDIOS Translation/L10N — email·JIRA 요청, 자동 번역 검토, 문서 목적·이전 자료·game context, Translation과 L10N의 최종 책임 분리
- PUBG Support·patch note — bug report에 필요한 날짜·상세·video, 재현 설명, known issue와 fixed issue
- KRAFTON ESG Report — 글로벌 공지·patch note 자동 번역과 Discord community chat log 분석
- KRAFTON User & Game Analysis — FGT·FGI, 사실을 왜곡 없이 개발팀에 전달하는 workflow
- KRAFTON Publishing Producer — milestone review, context를 담은 피드백, 대화로 방향을 다시 명확히 한 사례
- KIRA/KRIS — 회의·프로젝트·중요 결정의 지속 맥락과 협업 도구 연결

AutoL10N·SyncFlow는 공식 기준이 아니라 제3자 보조 사례로 유지했다. AutoL10N은 현지화 업무 유형을 보강하지만 `3시간→3분`을 새 후보의 예상 성과로 쓰지 않았다. SyncFlow는 현재 공개 내용만 보면 의미 판단보다 tool integration에 가까워 AI-native 장면에서 탈락시켰다.

## 장면 필터 결과

16개 장면을 [research/03-decision-support/05](../research/03-decision-support/05-scene-inventory.md)에 기록했다.

- **통과** — 외부 피드백·version 정합성, 공개 주장 근거 검증, 게임 현지화 승인, 대량 조사 근거 추적
- **조건부 통과** — 공고→지원 판단, 면접 약점 재연습, bug 제보→재현, 현재 결정 맥락 복원
- **보류** — 행사 자료 종합, community signal, FGT·FGI, milestone review. 현재 고통 또는 마감 전 corpus·정답 자료가 부족하다.
- **부분 탈락** — 번역 key sync는 script로 해결 가능하다. 맥락·의도·UI 제약 검토만 현지화 장면으로 넘겼다.
- **탈락** — 제출 packaging·upload, SyncFlow형 단순 tool 전달. 현재 확인된 범위에서는 deterministic 절차로 같은 결과를 낼 수 있다.
- **필터는 통과하지만 후보 씨앗에서 제외** — TripProof의 요청값≠보장 장면. 기존 결과물을 새 결과물처럼 재포장하지 않는 경계를 우선했다.

## 만든 상황 기반 후보 6개

[research/03-decision-support/06](../research/03-decision-support/06-scene-based-candidates.md)에 다음을 구체화했다.

1. 게임 현지화 릴리스 검토 작업대
2. 플레이어 버그 제보 재현 패킷
3. 커뮤니티 신호와 Known Issue 연결 보드
4. 지원서 주장 근거 검증 작업대
5. 면접 약점 재발을 닫는 재연습 루프
6. 여러 원자료에서 현재 결정을 복원하는 인수인계 보드

1~3은 KRAFTON·PUBG 공식 workflow와 공개 자료에 닻을 둔 공개 도메인 재현형이다. 4~6은 사용자의 실제 원문과 전후 자료에 닻을 둔 본인 과거 장면 재현형이다. 어느 쪽도 실제 KRAFTON 내부 사용자나 외부 시장 수요를 확보했다고 쓰지 않았다.

## 이번에 기각한 접근

- 04의 평가 신호 문장에서 다시 제품 형태를 만드는 것
- 기존 TripProof·AX·Noline을 새 결과물처럼 전시하는 것
- 실제 접촉이 없는 사람을 사용자 persona로 꾸미는 것
- `90%`, `3시간→3분` 같은 과거·제3자 수치를 새 후보의 예상 성과로 옮기는 것
- generic 번역기, 회의록 요약기, 이력서 생성기, form formatter처럼 고정 rule·기존 도구로 같은 결과가 나는 형태

## 아직 검증하지 않은 것

- 여섯 후보 중 사용자가 어느 장면에 실제로 끌리는가
- 공개 bug video·community corpus·patch version의 사용 가능성과 독립 판정 기준
- 개인정보가 있는 이력서·면접·team transcript를 공개 demo로 마스킹하는 방법
- 후보별 baseline에서 실제로 어떤 오류를 재현할 수 있는가
- 심사자가 링크를 실제로 얼마나 오래 보는가

## 다음 게이트

사용자가 06의 여섯 후보를 보고 다음을 교정한다.

- 무엇을 만들게 되는지 상상되는가
- 실제로 관심이 가거나 전혀 아닌 장면은 무엇인가
- 사실과 가설 경계가 납득되는가
- 더 조사해야 비교 가능한 후보는 무엇인가

이 검토와 선택 전에는 우선순위·가중치·최종 과제를 정하지 않고 `problem/`을 열지 않는다.
