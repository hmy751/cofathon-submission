#!/bin/sh
# Codex CLI를 Cofathon 저장소 루트에서 시작한다.
cd "$(dirname "$0")/.." || exit 1
exec codex "$@"
