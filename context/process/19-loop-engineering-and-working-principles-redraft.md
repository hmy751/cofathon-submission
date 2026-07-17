# loop engineering·작업 원칙 재작성안

날짜: 2026-07-17

상태: **별도 worktree 설계 이력**. 당시 main의 current·후보·게이트는 바꾸지 않았으며, 최신 main에 실제 이식한 판단은 [process/27](./27-integrate-goal-loop-and-engineering-structure.md)이 소유한다.

이 문서는 Goal 계층과 loop engineering을 별도 worktree에서 여러 차례 교정한 시간순 기록이다. 당시 일반 운용 단위에 썼던 `Probe`는 main 이식 시 Cofa의 공식 제품명과 충돌해 `판별 실행`으로 바꿔 적는다.

## 재작성 계기

첫 적용안은 사용자가 전달한 loop engineering 논의를 `Cofathon 프로젝트 Goal을 새로 작성하라`는 요청으로 확대 해석했다. 그 결과 `core/goal.md`를 만들고 Q1·플러그인·공개·접수까지 하나의 완료 계약으로 묶었다.

이 판단은 참고 원본의 문서 경계와도 반대였다.

- `전체-작업본/context/core/README.md` — 프로젝트에 종속된 Goal의 내용은 current·engineering에서 키우고 core에는 운용 틀만 둔다.
- `전체-작업본/context/core/loop.md` — 이 문서는 순서와 이유라는 틀만 고정한다.

사용자가 전달한 핵심은 프로젝트 Goal의 대필이 아니라, **하나의 Goal을 유지한 채 최신 상태를 관찰하고 다음 질문·행동을 다시 선택하며 판별·기준 갱신·종료까지 반복하는 방식**이었다.

## 철회한 것

- 프로젝트 Goal을 `core/goal.md`에 두고 core가 소유하게 한 배치
- Goal 높이를 설명하거나 정당화하는 절
- 기존 합의를 넘어 후보·기능·공개 형식까지 Goal이 미리 정하게 한 내용
- `CLAUDE.md`·`current.md`에서 새 Goal을 필수·확정 상태로 연결하는 방식
- 별도 worktree 검토 요청을 main 채택 권한으로 해석하는 방식

## Persistent Goal은 유지한다

사용자는 Goal 자체를 없애자고 하지 않았다. 이전 논의에는 Persistent Goal이 loop가 방향 있는 반복이 되기 위해 필요하다는 분명한 판단 근거가 있다. 다만 지금 제안한 Goal 문구와 완료 조건이 확정됐다는 뜻은 아니다.

- 프로젝트 최우선 목적 `본선 참가자로 선발`은 외부 결과라 작업 완료를 직접 판정하기 어렵다.
- 각 조사·후보·구현을 Goal로 삼으면 다시 작업 묶음 순서로 돌아간다.
- 따라서 지원 작업이 직접 닫을 수 있는 범위를 `context/goal.md`의 짧은 제안으로 둔다.
- Goal 문장은 기존 `current.md`, `core/requirements.md`, `core/support-evidence-artifact.md`에서 이미 합의한 내용만 연결하고, 열린 후보·기능·host·공개 형식을 새로 고정하지 않는다.
- 사용자가 문구를 확정하기 전에는 runtime Goal이나 main의 확정 기준으로 승격하지 않는다.

## 다시 남긴 것

### `core/loop.md`

- 프로젝트가 정한 Goal을 입력으로 받되 그 내용을 소유하지 않는다.
- 최신 상태에서 이번 판별 질문과 판별 실행을 다시 고른다.
- 실행 뒤 결과물 보정과 평가 기준 갱신을 분리한다.
- 같은 Goal로 계속·경로 수정·판별 실행 보류·종료를 판정한다.
- Goal 변경과 경로 수정을 구분한다.

### `context/goal.md`

- 프로젝트에 종속된 Persistent Goal과 완료 경계를 소유한다.
- core 밖에 두어 재사용 가능한 loop 틀과 실제 Goal 내용을 분리한다.
- 현재 상태·후보·판별 실행은 넣지 않고 `current.md`가 소유하게 한다.

### `core/dev-principles.md`

- 자료량이 아니라 사람의 결과와 증명 가능한 가치를 키우는 발산
- 구현 편의로 가치를 조기에 축소하지 않는 범위 감각
- AI의 의미 판단과 반복 가능한 실행의 역할 분리
- Output-first, 실제 입력, 같은 수락 기준의 전후 비교

프로젝트 Goal, 특정 후보, Q1 완료 계약, 단계별 문서 소유권은 넣지 않았다.

### `core/research.md`

사용자가 지정한 반복 브라우저 조사 네 단계만 둔다.

- 판단 틀 고정
- 페이지별 사실 추출
- main의 종합과 원근거 재확인
- 판단을 바꿀 빈칸만 재조사

출처 가중치, 일반 중단 조건, 자료 보관 규칙은 가져오지 않았다.

## 연결 경계

- `current.md`는 수정하지 않는다.
- 실제 Persistent Goal 제안은 `context/goal.md`, 현재 위치와 판별 실행은 `current.md`, 단계별 산출물·수락 기준은 해당 단계 문서가 소유한다.
- core README와 프로젝트 지침은 `context/goal.md`를 core 밖의 프로젝트 Goal로 가리키고, loop·dev-principles·research의 사용 시점만 안내한다.
- 이 worktree는 main의 과거 snapshot이므로 새 후보 조사·문제 판정·구현·제출에 사용하지 않는다.
- main에 반영할 때는 이 worktree 파일을 통째로 merge하거나 복사하지 않는다. 최신 main 위에 새 문서와 필요한 링크만 의미 단위로 이식하고, 기존 `current.md`, core 목록, process 이력을 보존한다.

## 1차 독립 판별 결과

작업 맥락 밖 판별자 두 명에게 사용자 원문, 참고 전체작업본, 최신 main 기준, 이 worktree 재작성본을 직접 제공했다.

첫 independent reviewer는 수정 후 통과, 추가 verifier는 추가 수정 요청 뒤 당시 최신본 통과로 판정했다. 아래 `1~4`는 첫 reviewer, `5~7`은 추가 verifier가 제기한 기준이다.

### 판별에서 통과한 것

- Goal 자체를 없애지 않고 프로젝트 종속 Goal과 core loop 틀을 분리했다.
- loop가 `Goal 유지 → 상태 관찰 → 동적 판별 질문·실행 → 실행 결과 판별 → 기준 갱신 → 계속·수정·종료`로 작동하며 미리 정한 작업 순서가 아니다.
- dev-principles가 자료량이 아니라 더 중요한 결과와 증명 가능한 가치를 찾는 발산을 보존했다.
- research는 반복 브라우저 조사 네 단계만 남기고 출처 가중치·일반 보관 규칙을 침범하지 않았다.

### 판별 기준과 반영한 수정

첫 independent reviewer:

1. **Goal 안정성** — 현재 질문이 바뀌어도 완료 의미는 자동으로 바뀌면 안 된다.
   - `current.md`의 현재 닫힘 조건을 Goal의 필수 완료 조건으로 참조하던 문장을 제거했다.
   - 실제 문제와 해결의 직접 작용이 근거로 성립하고 사용자가 선택했다는 안정적인 상태로 바꿨다.
2. **필요성과 확정의 구분** — Persistent Goal 필요성의 근거와 실제 Goal 문구의 사용자 확정은 다르다.
   - `합의됐다`는 표현을 낮추고, `context/goal.md` 전체를 사용자 미확정 제안으로 유지했다.
3. **판별 실행과 전체 Goal의 종료 구분** — 한 판별 실행이 막혀도 같은 Goal 아래 다음 질문으로 이동할 수 있어야 한다.
   - 반복 계약에 판별 실행의 중단·보류 조건을 넣었다.
   - 전체 Goal의 막힘·무진전은 남은 안전한 경로가 없거나 전체 경계에 도달했을 때만 판정하도록 고쳤다.
4. **최신 main 보존** — 오래된 worktree가 최신 current와 process를 덮으면 안 된다.
   - main 통합은 파일 단위 merge가 아니라 최신 main 위 의미 단위 이식으로 제한했다.

추가 verifier:

5. **반복의 관찰 가능성** — 구현 반복도 질문만 남기지 않고, 끝났을 때 달라질 상태와 통과 증거가 보여야 한다.
   - 반복 계약에 `관찰 가능한 상태 변화 / 평가 기준 / 통과 증거`를 추가했다.
   - 이를 별도 `loop goal`로 부르자는 제안은 채택하지 않았다. 매 반복마다 새 Goal을 만들지 않는다는 원문과 충돌하므로 Persistent Goal 아래의 판별 계약으로 두었다.
6. **조기 수렴 방지** — 기존 순위와 결합 조건이 새 후보의 입장 조건이 되면 발산이 기존 판정을 복제한다.
   - 단독 확장·분화·범위 이동·해결 방식 교환을 펼친 뒤 결합·수렴한다는 기준을 dev-principles에 추가했다.
7. **근거 없는 종료 임계치 금지** — Goal에 없는 반복 횟수·시간 숫자를 loop가 발명하면 안 된다.
   - 별도 임계치가 없을 때는 실제 마감·예산·접근 권한과 새 증거·안전한 경로의 존재로 전체 비달성을 판정하도록 명시했다.

### 아직 사용자 확인이 필요한 것

- 실제 Persistent Goal을 `context/goal.md`에 두는 배치
- Goal의 종점을 지원 제출·접수 확인으로 두는 것
- 지원 증거물의 두 증거 채널 성립을 이번 Goal의 필수 완료 조건으로 두는 것
- Goal 확정 뒤 runtime Goal에 같은 문장을 미러링할지

이 확인 전에는 새 문서를 main의 활성 기준으로 승격하지 않는다.

## 후속 교정 — Campaign Goal과 engineering Goal

사용자가 Goal–loop 논의 원문을 다시 붙여넣고, 엔지니어링 폴더 배치 가능성보다 `루프를 다룰 때 Goal을 다루는 감각`이 포함됐는지를 다시 물었다.

원문의 핵심 문장은 다음이었다.

> “실제 Goal에는 이 1차 작업을 넣고, 각 루프는 Goal을 새로 만드는 게 아니라 그 아래의 조사 질문으로 운용하면 돼.”

> “가능한 한 최상위 Goal”이 아니라 “가능한 한 높은 수준이면서, 달성 여부를 증거로 판정할 수 있는 Goal”을 둔다.

> Campaign Goal은 지속되고, Learning Question은 매번 다시 선택된다.

위 인용의 `Learning Question`은 현재 canonical 문서에서 `판별 질문`으로 풀어 쓴다.

### 다시 확인된 오독

첫 재작성 파일은 Persistent Goal을 유지했지만, 후속 설명에서 `context/goal.md`를 성급한 것으로 보고 엔지니어링 Goal만 나중에 두는 방향을 제안했다. 이는 `엔지니어링 폴더에 둘 수도 있다`는 배치 가능성을 Goal 범위의 대체로 읽은 오류였다.

- 지원 실행 전체의 Campaign / Persistent Goal은 조사·후보·문제 설정·엔지니어링·제출을 함께 지배한다.
- 엔지니어링 최상위 Goal은 여러 구현 반복이 필요할 때 Persistent Goal 아래에서 구현 완료 상태를 구체화한다.
- 판별 질문과 판별 실행은 매 반복 최신 상태에서 선택하며 새 Goal이 아니다.
- core loop는 실제 Goal 문장을 소유하지 않지만, 가장 높은 검증 가능한 Goal로 설정·보정하고, 평가 기준 정밀화와 Goal amendment를 가르고, 증거가 전제를 깨면 다시 여는 감각을 소유한다.

### 반영

- `context/goal.md`에 Mission / Persistent Goal / 이후 엔지니어링 최상위 Goal의 관계를 명시했다.
- `core/loop.md`를 Goal 층위, Goal 보정, 동적 판별 질문·실행, terminal state, 기준 정밀화와 Goal amendment의 왕복이 보이도록 다시 작성했다.
- `core/README.md`와 `CLAUDE.md`가 Campaign Goal과 향후 engineering 최상위 Goal을 대체 관계로 읽지 않게 고쳤다.
- 이 교정도 사용자 확인 전 worktree 제안이며 main에는 반영하지 않는다.

## 후속 독립 판별 결과

수정 뒤 서로 다른 두 판별자에게 다시 맡겼다.

### 원문 개념 정합성 판별 — PASS

다음 관계가 다시 붙여넣은 원문과 일치한다고 확인했다.

- Mission과 유한한 Persistent Goal의 분리
- 가능한 한 높은 검증 가능한 Goal
- 매 반복 동적으로 고르는 판별 질문과 판별 실행
- 산출물 수가 아니라 상태 변화로 닫는 반복
- course correction과 Goal amendment의 분리
- 엔지니어링 최상위 Goal이 Campaign Goal을 대체하지 않는 관계

### Cofathon 문서 배치·운용 판별 — PASS

다음 소유권과 안전 경계에 blocking·material 문제가 없다고 확인했다.

- 지원 실행 전체의 Goal 내용은 `context/goal.md`, Goal–loop 운용 감각은 `core/loop.md`가 소유한다.
- `current.md`는 현재 위치와 다음 판별 질문·실행, 단계 문서는 상세 산출물·판별 계약, process는 선택·변경 이유를 소유한다.
- 엔지니어링 최상위 Goal은 문제–솔루션이 닫히고 여러 구현 반복이 필요할 때만 만든다.
- worktree의 `current.md`는 수정하지 않았으며, main 적용은 최신 main 위 의미 단위 이식으로 제한한다.

두 판정의 PASS는 구조와 감각에 대한 것이다. `context/goal.md`의 실제 문구·종점·필수 증거는 여전히 사용자 미확정이다.

## current 연결 교정

사용자가 별도 Goal 원본을 유지한다면 현재 지도가 계속 참조해야 한다고 지적했다. 맞는 지적이다. `CLAUDE.md`의 필수 읽기만으로는 사람과 AI가 함께 보는 현재 지도에서 Goal과 현재 질문의 관계를 알 수 없다.

별도 worktree의 `current.md`에 다음을 반영했다.

- 지원 방향에서 Mission과 이번 지원 실행의 Persistent Goal 제안을 분리하고 `goal`을 연결했다.
- 현재 커서의 판별 질문·실행이 Persistent Goal의 어느 미충족 조건을 줄이는지 밝혔다.
- 향후 엔지니어링 최상위 Goal이 Campaign Goal의 구현 조건을 구체화하며 대체하지 않는다고 표시했다.

이 변경은 연결 모습을 검토하기 위한 worktree에만 있다. main의 최신 current는 수정하지 않았고, 채택 시점의 최신 지도에 같은 의미만 수동으로 이식해야 한다.

## 최종 교정 — 불필요한 Goal 중간층 제거

사용자가 `Mission도 아니고 engineering/00-top-level-goal도 있다면 context/goal은 왜 필요한가`를 다시 물었다. 앞선 교정은 별도 Goal을 유지한다는 전제에서 연결만 완성했을 뿐, 그 문서가 Cofathon에 실제로 필요한지 판정하지 않았다.

다시 붙인 원문의 Campaign Goal은 해당 프로젝트의 유한한 `1차 추출 작업`을 여러 반복이 함께 닫기 위해 필요했다. 이것은 모든 프로젝트에 `Mission → context/goal → engineering Goal` 파일 계층을 만들라는 규칙이 아니다.

Cofathon의 `context/goal.md`는 독립적인 새 완료 상태를 소유하지 않았다. `current.md`의 전체 목적·단계별 닫힘 조건, `core/requirements.md`, `core/support-evidence-artifact.md`, 이후 `engineering/00-top-level-goal.md`가 소유할 내용을 다시 묶은 중간층이었다.

따라서 다음과 같이 고쳤다.

- `context/goal.md`를 제거했다.
- `CLAUDE.md`와 `core/README.md`의 필수 읽기·링크를 제거했다.
- `current.md`에 직전 추가했던 Campaign Goal 요약·미충족 조건 연결을 제거했다.
- 엔지니어링이 열리면 `engineering/00-top-level-goal.md`가 여러 구현 loop의 가장 높은 검증 가능한 Goal을 소유하고, current는 활성 Goal 요약·링크·현재 미충족 상태를 유지하게 했다.
- `core/loop.md`에는 Mission·Campaign·Engineering 구분을 자동 파일 계층으로 만들지 않고, 현재 반복 범위에서 가장 높은 검증 가능한 Goal을 설정·보정·재개방하는 감각만 남겼다.

이 교정은 Goal 자체를 없앤 것이 아니다. **실제로 여러 반복이 함께 도달할 독립적인 완료 상태가 있을 때만, 그 범위의 소유 폴더에 Goal 문서를 만든다**는 기준으로 바꾼 것이다.

## 사용자 확정 — 최종 Goal 구조

사용자가 Goal 구조를 다음과 같이 직접 확정했다. 이 결정은 바로 앞 `불필요한 Goal 중간층 제거` 판단을 대체한다.

- `context/goal.md`는 Mission과 Campaign Goal을 함께 소유하는 프로젝트 Goal 층이다.
- `current.md`는 Mission·Campaign Goal의 짧은 요약과 `goal` 링크를 계속 유지해 유실을 막는다.
- 엔지니어링이 열리면 필요에 따라 `engineering/00-top-level-goal.md`에 여러 구현 loop가 함께 도달할 최상위 구현 Goal을 둔다.
- 각 구현 loop에 독립적인 상태·평가·증거 계약이 필요하면 engineering 아래에 loop Goal 문서를 둔다.
- `core/loop.md`는 Mission–Campaign–엔지니어링 최상위 Goal–loop Goal의 관계와 반복 운용을 소유한다.

### 유실 방지 반영

- `context/goal.md`를 Mission·Campaign Goal의 원본으로 다시 만들었다.
- `current.md` 상단에 두 Goal의 요약과 링크를 두고, 엔지니어링 가지에 top-level/loop Goal의 생성·활성 링크 규칙을 적었다.
- `CLAUDE.md`의 세션 시작 필수 읽기에 `context/goal.md`를 넣었다.
- `core/README.md`에서 Goal 원본·current 요약·engineering Goal의 문서 소유권을 연결했다.
- Goal 변경은 `이전 Goal → 새 Goal`, 근거, 영향 범위를 process에 남기게 했다.

이 구조는 별도 worktree에서만 적용했다. main 반영은 최신 main의 current·core 목록·process 이력을 보존하면서 의미 단위로 이식해야 한다.

## 엔지니어링 Goal 구조 미리보기 생성

사용자가 최상위 구현 Goal과 loop Goal의 실제 문서 관계를 먼저 보고 판단할 수 있도록 `context/engineering/`을 비활성 구조로 만들었다.

- `engineering/README.md` — 활성화 조건·순서·문서 소유권
- `engineering/00-top-level-goal.md` — 여러 구현 loop가 함께 도달할 최상위 구현 Goal의 비활성 템플릿
- `engineering/01-loop-01-goal.md` — 한 loop의 상태 변화·평가 기준·검증 증거·중단 조건을 담는 비활성 예시

현재 문제·솔루션·실제 입력이 닫히지 않았으므로 구체 기능이나 구현 순서는 넣지 않았다. `current.md`의 엔지니어링 상태도 `아직 열지 않음`으로 유지하고, 세 문서를 구조 미리보기로만 연결했다. 첫 loop는 미리 정하지 않고 최상위 구현 Goal을 활성화한 뒤 최신 미충족 상태에서 선택한다.
