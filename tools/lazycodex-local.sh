#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

readonly LAZYCODEX_VERSION="4.17.1"

export HOME="${ROOT_DIR}/.lazycodex-home"
export CODEX_HOME="${HOME}/.codex"
export NPM_CONFIG_CACHE="${HOME}/.npm"
export PIP_CACHE_DIR="${HOME}/.cache/pip"
export LAZYCODEX_VENV="${HOME}/.venv"

mkdir -p "${CODEX_HOME}" "${NPM_CONFIG_CACHE}" "${PIP_CACHE_DIR}"

usage() {
  cat <<'USAGE'
Usage: tools/lazycodex-local.sh <command> [args...]

Commands:
  install
      Install pinned LazyCodex into this repository's isolated CODEX_HOME.
  insane-search-setup
      Install pinned Python and Node runtime dependencies into .lazycodex-home.
  insane-search <URL> [engine args...]
      Run the ultimate-browsing Tier 1 engine.
  env
      Print the isolated paths and pinned LazyCodex version.

Examples:
  ./tools/lazycodex-local.sh install
  ./tools/lazycodex-local.sh insane-search-setup
  ./tools/lazycodex-local.sh insane-search "https://example.com/" --json
USAGE
}

require_command() {
  local command_name="$1"
  if ! command -v "${command_name}" >/dev/null 2>&1; then
    printf 'Required command not found: %s\n' "${command_name}" >&2
    exit 1
  fi
}

ultimate_browsing_dir() {
  printf '%s\n' "${CODEX_HOME}/plugins/cache/sisyphuslabs/omo/${LAZYCODEX_VERSION}/skills/ultimate-browsing"
}

require_ultimate_browsing() {
  local skill_dir
  skill_dir="$(ultimate_browsing_dir)"
  if [[ ! -d "${skill_dir}/engine" ]]; then
    printf 'Pinned ultimate-browsing engine was not found at %s\n' "${skill_dir}" >&2
    printf 'Run ./tools/lazycodex-local.sh install first.\n' >&2
    exit 1
  fi
}

require_venv() {
  if [[ ! -x "${LAZYCODEX_VENV}/bin/python" ]]; then
    printf 'Isolated Python environment was not found at %s\n' "${LAZYCODEX_VENV}" >&2
    printf 'Run ./tools/lazycodex-local.sh insane-search-setup first.\n' >&2
    exit 1
  fi
}

command_name="${1:-}"
if [[ -z "${command_name}" ]]; then
  usage
  exit 2
fi
shift || true

case "${command_name}" in
  install)
    require_command npx
    npx --yes "lazycodex-ai@${LAZYCODEX_VERSION}" install "$@" --no-codex-autonomous
    ;;
  insane-search-setup)
    require_command python3
    require_command npm
    require_ultimate_browsing
    skill_dir="$(ultimate_browsing_dir)"
    python3 -m venv "${LAZYCODEX_VENV}"
    "${LAZYCODEX_VENV}/bin/python" -m pip install --upgrade "pip==26.1.2"
    "${LAZYCODEX_VENV}/bin/python" -m pip install \
      "PyYAML==6.0.3" \
      "curl_cffi==0.15.0" \
      "beautifulsoup4==4.15.0"
    (
      cd "${skill_dir}/engine/templates"
      npm install \
        --no-save \
        --package-lock=false \
        --no-audit \
        --no-fund \
        "playwright@1.61.1" \
        "playwright-extra@4.3.6" \
        "puppeteer-extra-plugin-stealth@2.11.2"
    )
    ;;
  insane-search)
    require_ultimate_browsing
    require_venv
    skill_dir="$(ultimate_browsing_dir)"
    (
      cd "${skill_dir}"
      "${LAZYCODEX_VENV}/bin/python" -m engine "$@"
    )
    ;;
  env)
    printf 'ROOT_DIR=%s\n' "${ROOT_DIR}"
    printf 'HOME=%s\n' "${HOME}"
    printf 'CODEX_HOME=%s\n' "${CODEX_HOME}"
    printf 'NPM_CONFIG_CACHE=%s\n' "${NPM_CONFIG_CACHE}"
    printf 'PIP_CACHE_DIR=%s\n' "${PIP_CACHE_DIR}"
    printf 'LAZYCODEX_VENV=%s\n' "${LAZYCODEX_VENV}"
    printf 'LAZYCODEX_VERSION=%s\n' "${LAZYCODEX_VERSION}"
    ;;
  -h|--help|help)
    usage
    ;;
  *)
    printf 'Unknown command: %s\n\n' "${command_name}" >&2
    usage >&2
    exit 2
    ;;
esac
