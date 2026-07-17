#!/bin/sh
# 훅 적용 전 시작됐거나 자동 저장이 누락된 Codex 대화를 복구·최신화한다.
cd "$(dirname "$0")/.." || exit 1
ROOT="$(pwd -P)"

for interpreter in python3 python py; do
  if command -v "$interpreter" >/dev/null 2>&1; then
    exec "$interpreter" "$ROOT/tools/codex-harvest.py" --root "$ROOT" "$@"
  fi
done

echo "Python 인터프리터를 찾지 못했습니다." >&2
exit 1
