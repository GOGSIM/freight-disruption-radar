#!/bin/sh
set -eu
# Git Bash must not turn a URL path into C:/Program Files/Git/api/v1.
if [ -n "${MSYSTEM:-}" ]; then
  MSYS2_ENV_CONV_EXCL="${MSYS2_ENV_CONV_EXCL:+$MSYS2_ENV_CONV_EXCL;}VITE_API_URL="
  export MSYS2_ENV_CONV_EXCL
fi
cd "$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)"
FDR_PROJECT=${FDR_PROJECT:-freight-radar}
action=${1:-start}
usage() {
  echo 'Usage: sh radar.sh [start|basic|check|check-full|status|logs|stop|help]'
  echo 'Default start: full Demo + EU import. basic: no external source download.'
  echo 'Configuration: .env or environment; FDR_PROJECT selects an isolated project.'
}
if [ "$#" -gt 1 ]; then usage; exit 2; fi
case "$action" in
  help) usage; exit 0 ;;
  start|basic|check|check-full|status|logs|stop) ;;
  *) usage; exit 2 ;;
esac
fail() {
  echo 'Quickstart failed; success is NOT confirmed. Run sh radar.sh logs.' >&2
  echo 'No database or source volumes have been deleted. Fix the cause and retry.' >&2
  exit 1
}
docker compose version >/dev/null 2>&1 || { echo 'Docker Compose v2 is required.' >&2; exit 1; }
docker info >/dev/null 2>&1 || { echo 'Start Docker with Linux containers, then retry.' >&2; exit 1; }
compose() { docker compose -p "$FDR_PROJECT" -f compose.yml -f compose.quickstart.yml "$@"; }
case "$action" in
  status) compose ps --all; exit ;;
  logs) compose logs --tail=100 bootstrap api frontend; exit ;;
  stop) compose down; exit ;;
  check) compose run --rm --no-deps -T check; exit ;;
  check-full) compose run --rm --no-deps -T check python -m scripts.quickstart check --full; exit ;;
esac
echo "Starting project $FDR_PROJECT. Existing database and source caches are preserved."
compose up --build --detach --wait --wait-timeout 600 db bootstrap api frontend || fail
if [ "$action" = start ]; then
  echo 'Loading verified EU sources. First download may require GITHUB_TOKEN or a local archive.'
  compose run --rm --no-deps -T prepare-eu || fail
  compose run --rm --no-deps -T check python -m scripts.quickstart check --full || fail
else
  compose run --rm --no-deps -T check || fail
  echo 'Basic mode does not import EU analytics. Run sh radar.sh for the full import.'
fi
binding=$(compose port frontend 80)
echo "Ready: http://$binding/"
echo 'Stop with: sh radar.sh stop . Database and source caches will be kept.'
