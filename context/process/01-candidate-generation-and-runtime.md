# 2026-07-14 — 절차 문서에서 실제 후보 판별로 전환

## 시작 상태

출처 우선순위와 판별 절차는 정리돼 있었지만 실제 문제 소재·후보·후보별 판정은 없었다. `research/10`은 다음에 무엇을 할지 설명했을 뿐 그 작업을 수행한 결과가 아니었다.

사용자가 `10 문서보니까 안했네? 진행해`라고 지적했다. 이 지적은 다음 두 문제를 드러냈다.

- 절차 산출물과 실제 완료 상태를 혼동했다.
- 당시 `current.md`도 `후보를 아직 만들지 않음`이라는 상태에서 멈춰 있었다.

## 이번에 실제로 한 것

### 문제 소재 발산

dev-hub·ai-note·TripProof·AX·이번 Cofathon 대화와 보존된 공식 사례를 다시 대조해 실제 문제 장면 17개를 만들었다. 로컬 자료는 공식 기준이 아니라 1인칭 문제 증거로만 사용했고, 사용자 자기서술만 있는 항목과 실행·대화·git으로 대조된 항목을 구분했다. (→ `../problem/01-problem-materials.md`)

### 후보 구성

소재를 Cofathon·Cofa 적합성과 KRAFTON FDE 문제 가치에 동시에 답할 수 있는 문제·사용자·판정·다음 행동 형태로 구성해 후보 10개를 만들었다. 구현 시간·기술 스택으로는 줄이지 않았다. (→ `../problem/02-formal-candidates.md`)

### main 1차 판별

main은 처음에 10개 모두 A·B축을 통과한다고 보고 여섯 축을 평가했다. 이 판정은 다음을 과대평가했다.

- `측정할 수 있다`를 실제 성과 증거로 봄
- `현업과 대화할 수 있다`를 실제 FDE 증거로 봄
- Cofathon 작업에 dogfooding할 수 있다는 것을 독립 업무 일반성처럼 봄

### 첫 번째 fresh 독립 검사

기존 대화와 `current.md`를 주지 않은 검사자가 공식 기준과 후보 자료를 다시 읽었다. 결과는 `통과 2 / 조건부 7 / 탈락 1`이었다.

- 통과: 후보 1, 3
- 조건부: 후보 2, 4, 5, 6, 8, 9, 10
- 탈락: 후보 7

main의 우선 논의군 `1·3·8`도 `3·1·2`로 교정했다. 후보 8은 실제 현업 담당자가 없어서 내렸고, 후보 5는 TripProof와의 새 결과물 경계가 닫히지 않아 보류했다.

### 두 번째 blind 자격 검사

후보 정의와 판별 문서만 받은 짧은 blind 검사는 `통과 7 / 조건부 2 / 탈락 1`로 더 관대했다. 후보 정의에 포함된 실행·측정 가능성을 A·B 자격으로 인정했기 때문이다.

두 검사의 공통점은 후보 1·3의 강점, 후보 5·8의 미해결 조건, 후보 7의 탈락이었다. 차이가 난 후보는 2·4·6·9·10이었다. 현재판은 `앞으로 만들 수 있는 증거`와 `이미 확보된 증거`를 구분하기 위해 첫 번째 보수적 판정을 채택했다. 두 번째 결과는 조건부 후보의 승격 가능성을 보여주는 반증으로 보존했다. (→ `../problem/04-independent-review.md`)

## 판별 기준에 새로 추가한 것

- 기존 제품·다른 후보와 사용자·입력·판정·다음 행동이 같으면 통합 또는 탈락
- AI 의미 해석을 빼도 checklist·CI·scanner와 결과가 같으면 A축 실패
- 실제 담당자 답변이 문제·acceptance를 바꾸지 않았다면 FDE 최대 `중`
- baseline·after 또는 알려진 오류 corpus가 없으면 성과 최대 `중`
- false-pass·false-block 비용, 사람 정정 권한, 재판정 경로 필수
- 보고서·질문·test 생성이 아니라 실제 artifact와 승인·수정·차단까지 연결
- Cofathon 제출 자체만 검증한 채 끝나면 자기참조 최적화로 탈락

당시 기준판은 `../core/evidence-policy.md`, 전체 과정은 당시 `research/10-candidate-generation-and-evaluation-process.md`에 반영했다. 그 과정은 현재 철회됐으며 원문은 [01a-withdrawn-candidate-generation-process.md](./01a-withdrawn-candidate-generation-process.md)에 보존한다.

## current 재진입 운영

AX인재전쟁 프로젝트의 실제 운영을 확인한 결과, SessionStart hook이 `current.md` 본문을 통째로 주입하는 방식이 아니었다. 프로젝트 `CLAUDE.md`의 시작 계약을 주입한 뒤 agent가 최신 `current.md`와 `core/README.md`를 직접 읽고 복기·정지하는 구조였다.

Cofathon에도 같은 원리를 적용했다.

- `CLAUDE.md`: 세션 시작 선독·복기·정지 계약과 문서 층 경계
- `AGENTS.md`: `CLAUDE.md` symlink
- `.codex/hooks.json`: SessionStart에서 시작 계약 주입
- `tools/codex-session-start.py`: marker와 재진입 지시 출력
- `context/current.md`: latest-only, 단일 커서, 현재 선택 직전 상태

hook JSON, 출력 marker, `hookEventName`, symlink를 실제 실행으로 검증했다. runtime 구조는 commit `5b3015a`에 보존했다.

## 이번 단계에서 하지 않은 것

- 최종 과제 선택
- solution·engineering 문서 생성
- 구현 범위와 기술 스택 결정
- `4시간 40분`을 이용한 후보 축소
- 독립 사용자 인터뷰와 baseline·after 수집
- 지원 Q1 최종 문구 작성

## 다음 gate

후보 3·1·2에 대해 다음을 사용자와 비교한 뒤 하나를 고르거나, 방향을 가를 최소 검증을 정한다.

1. 가장 자주 실제 비용을 치른 결정
2. false-pass와 false-block 중 더 비싼 오류
3. 최종 정정 권한자
4. 본인 외 사용자·현업 담당자 또는 독립 업무 사례 접근성
