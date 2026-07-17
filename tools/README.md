# 로컬 도구 운영

프로젝트 전용 조사 도구와 개인 대화 로그의 실행 경계를 둔다. 이 파일은 제품·지원 증거가 아니라 로컬 작업 runbook이다.

## LazyCodex / Insane Search

- 전역 `~/.codex`에 설치하지 않는다. `lazycodex-local.sh`가 이 저장소의 `.lazycodex-home/`에 `lazycodex-ai@4.17.1`과 실행 의존성을 격리한다.
- 최초 준비는 `./tools/lazycodex-local.sh install`과 `./tools/lazycodex-local.sh insane-search-setup` 순서로 실행한다.
- URL 접근은 `./tools/lazycodex-local.sh insane-search "<URL>" --json`을 사용한다.
- 일반 검색이나 평범한 HTTP fetch에는 쓰지 않는다. 백그라운드 검색·fetch로 확보하지 못한 403, WAF, JS 렌더링, 불안정한 본문 추출만 escalation 대상으로 삼는다.
- `.lazycodex-home/`은 로컬 실행 캐시다. 커밋·공유·지원 증거물에 포함하지 않고, 설치 자체를 AI Native 역량이나 플러그인 작동 결과의 증거로 쓰지 않는다.
- upstream 버전을 자동으로 따라가지 않는다. 버전을 바꾸면 엔진 동작·의존성·라이선스를 다시 확인하고 `context/process/`에 이유와 검증 결과를 남긴다.

## 개인 대화 로그

- `.codex/hooks.json`의 `Stop`과 `.claude/settings.json`의 `Stop`·`SessionEnd` hook은 대화를 `logs/<tool>/<session_id>.jsonl`에 저장한다.
- 저장본은 사용자·AI 발화만 남기며 tool call·tool result·reasoning·session metadata는 제외한다. 원본 대화 행은 고쳐 쓰지 않는다.
- transcript schema를 인식하지 못하면 raw 전체를 대신 저장하지 않고 기존 로그를 유지한다. 원본 rollout은 각 도구의 자체 세션 저장소에 남는다.
- hook 적용 전 시작했거나 누락된 Codex 작업은 `./tools/codex-harvest.sh`로 복구·최신화한다. 정상 동작 중에는 수동 실행하지 않는다.
- `logs/`는 개인 작업 이력이고 제출물이나 공식 요구사항이 아니다. 비밀정보가 함께 저장될 수 있으므로 API key·비밀번호·token을 대화에 넣지 않고, 로그를 커밋·공유하지 않는다.

## SessionStart audit

- `codex-session-start.py`는 호출 source와 세 입구 문서의 snapshot을 `logs/codex/session-start-hooks.jsonl`에 남긴다.
- audit은 hook 실행과 당시 대상 파일 상태를 확인하기 위한 것이다. 모델의 실제 선독·복기 수행을 증명하지 않는다.
- 새로 추가하거나 바꾼 프로젝트 hook 정의는 다음 실행에서 내용을 확인하고 신뢰 승인한다.
