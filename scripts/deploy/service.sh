#!/usr/bin/env bash
set -euo pipefail

ACTION="${1:-}"
LINES="${2:-200}"
BACKEND_SERVICE="project-manager-backend.service"

usage() {
  cat <<'EOF'
Usage:
  ./scripts/deploy/service.sh <action> [lines]

Actions:
  start      Start services
  stop       Stop services
  restart    Restart services
  status     Show service status
  logs       Show logs (default 200 lines)
  follow     Follow logs (Ctrl+C to exit)

Examples:
  ./scripts/deploy/service.sh restart
  ./scripts/deploy/service.sh status
  ./scripts/deploy/service.sh logs 500
EOF
}

run_systemctl() {
  local cmd="$1"
  local svc="$2"
  sudo systemctl "${cmd}" "${svc}"
}

show_logs() {
  local svc="$1"
  sudo journalctl -u "${svc}" -n "${LINES}" --no-pager
}

follow_logs() {
  local svc="$1"
  sudo journalctl -u "${svc}" -f
}

if [[ -z "${ACTION}" ]]; then
  usage
  exit 1
fi

case "${ACTION}" in
  start|stop|restart|status)
    run_systemctl "${ACTION}" "${BACKEND_SERVICE}"
    ;;
  logs)
    echo "===== ${BACKEND_SERVICE} ====="
    show_logs "${BACKEND_SERVICE}"
    ;;
  follow)
    follow_logs "${BACKEND_SERVICE}"
    ;;
  *)
    usage
    exit 1
    ;;
esac
