# Insane Search 로컬 격리 이식

## 요청과 범위

다른 마이리얼트립 작업 레포의 `.lazycodex-home` 운용 방식처럼 Insane Search를 현재 Cofathon 레포에서도 쓰고 싶다는 요청에서 시작했다. 이는 선택한 지원 증거물의 기능 구현이 아니라, 실제 상품·공개 자료 확인 중 일반 검색과 HTTP fetch가 막힐 때만 쓰는 로컬 조사 도구 추가다. 현재 문제 설정 커서와 엔지니어링 게이트는 이동하지 않는다.

## 확인한 원본 구조

- Insane Search는 독립 Codex 플러그인이 아니라 `lazycodex-ai`가 설치하는 OMO 플러그인의 `ultimate-browsing` skill 내부 Tier 1 엔진이다.
- 원본 레포는 `.lazycodex-home/` 전체를 보존하거나 제출하지 않고, `HOME`과 `CODEX_HOME`을 레포 아래로 바꾸는 얇은 shell wrapper만 커밋한다.
- 확인한 설치본은 OMO `4.17.1`이었다.
- 설치 패키지의 root `LICENSE.md`는 Sustainable Use License다. plugin manifest의 `license: MIT`만 근거로 엔진 소스를 복제·재배포할 수 있다고 판단하지 않았다.

## 결정

엔진 소스를 새 플러그인에 vendoring하지 않고 upstream 고정 버전을 프로젝트 전용 HOME에 설치해 호출한다.

- `lazycodex-ai@4.17.1`을 고정했다.
- `.lazycodex-home/`을 git에서 제외했다.
- wrapper는 `install`, `insane-search-setup`, `insane-search`, `env`만 제공한다.
- 원본 wrapper에 있던 격리 Codex 실행과 plugin 관리 명령은 이 도구의 목적에 필요하지 않아 노출하지 않았다.
- `install`은 `--no-codex-autonomous`를 강제한다. 생성된 격리 `config.toml`에도 `danger-full-access`나 `approval_policy=never`가 기록되지 않았다.
- 시스템 Python fallback을 제거하고 `.lazycodex-home/.venv`가 없으면 실행을 중단한다.
- Python은 `pip 26.1.2`, `PyYAML 6.0.3`, `curl_cffi 0.15.0`, `beautifulsoup4 4.15.0`으로 고정했다.
- upstream plugin cache에는 `package-lock.json`이 배포되지 않아 최초 `npm ci`가 실패했다. 이후 `playwright 1.61.1`, `playwright-extra 4.3.6`, `puppeteer-extra-plugin-stealth 2.11.2`를 정확한 버전으로 직접 설치하도록 바꿨다.
- Playwright fallback은 별도 Chromium 번들을 내려받지 않고 `channel: chrome`으로 로컬 Google Chrome을 사용한다. 현재 환경에서 Google Chrome 설치를 확인했다.

## 변경 파일

- `tools/lazycodex-local.sh`
- `.gitignore`
- `CLAUDE.md`
- 이 기록과 `context/process/README.md` 색인

## 검증 결과

- `bash -n tools/lazycodex-local.sh` 통과
- `git diff --check` 통과
- `lazycodex-ai@4.17.1` 설치: `sisyphuslabs` marketplace에서 OMO plugin 1개 설치 확인
- 엔진 unit test 9개 통과
- `engine/bias_check.py`: 16개 파일 검사, clean
- `https://example.com/`: HTTP 200이었지만 본문이 559바이트라 `tiny_body` 규칙에 의해 challenge로 판정됐다. 설치 실패가 아니라 작은 정상 페이지를 막는 false-block fixture였으므로 성공 검증 URL로 쓰지 않는다.
- `https://httpbin.org/html`: 대상 서버가 503을 반환해 blocked로 종료됐다.
- `https://www.iana.org/help/example-domains`와 selector `h1`: 첫 probe에서 HTTP 200, 4,791바이트, `strong_ok`, exit 0을 확인했다.
- `.lazycodex-home/`은 약 765MB이며 git ignore 상태를 확인했다.

## 사용 경계

- 일반 검색과 평범한 fetch를 대신하지 않는다.
- 백그라운드 접근으로 확보하지 못한 403, WAF, JS 렌더링, 불안정한 본문 추출에서만 escalation으로 쓴다.
- 설치된 도구 수나 이식 자체를 지원 증거로 사용하지 않는다.
- 버전 변경은 자동화하지 않고, 변경 시 동작·의존성·라이선스를 다시 확인한다.
