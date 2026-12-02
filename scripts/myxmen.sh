#!/usr/bin/env bash
# MYXMEN Cross-Device Service Helper (Linux Mint, Android Termux, Debian PRoot)
# Does NOT require systemd or Docker.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
export PYTHONPATH="${REPO_ROOT}/src${PYTHONPATH:+:$PYTHONPATH}"

PID_FILE="${REPO_ROOT}/data/myxmen.pid"
LOG_FILE="${REPO_ROOT}/data/myxmen.log"

mkdir -p "${REPO_ROOT}/data"

cmd="${1:-help}"
shift || true

is_running() {
  if [[ -f "${PID_FILE}" ]]; then
    local pid
    pid="$(cat "${PID_FILE}")"
    if [[ -n "${pid}" ]] && kill -0 "${pid}" 2>/dev/null; then
      return 0
    fi
  fi
  return 1
}

case "${cmd}" in
  init)
    python3 -m myxmen init "$@"
    ;;
  seed-demo)
    python3 -m myxmen seed-demo "$@"
    ;;
  clear-demo)
    python3 -m myxmen clear-demo "$@"
    ;;
  start)
    python3 -m myxmen serve "$@"
    ;;
  start-bg)
    if is_running; then
      echo "MYXMEN is already running (PID $(cat "${PID_FILE}"))."
      exit 0
    fi
    nohup python3 -m myxmen serve "$@" >> "${LOG_FILE}" 2>&1 &
    pid=$!
    echo "${pid}" > "${PID_FILE}"
    sleep 1
    if kill -0 "${pid}" 2>/dev/null; then
      echo "MYXMEN started in background (PID ${pid}). Logs: ${LOG_FILE}"
    else
      rm -f "${PID_FILE}"
      echo "MYXMEN failed to start. Check ${LOG_FILE}:"
      tail -n 30 "${LOG_FILE}" || true
      exit 1
    fi
    ;;
  stop)
    if ! is_running; then
      rm -f "${PID_FILE}"
      echo "MYXMEN is not running."
      exit 0
    fi
    pid="$(cat "${PID_FILE}")"
    kill -TERM "${pid}" 2>/dev/null || true
    for _ in $(seq 1 20); do
      if ! kill -0 "${pid}" 2>/dev/null; then
        rm -f "${PID_FILE}"
        echo "MYXMEN stopped cleanly (PID ${pid})."
        exit 0
      fi
      sleep 0.25
    done
    kill -KILL "${pid}" 2>/dev/null || true
    rm -f "${PID_FILE}"
    echo "MYXMEN force-stopped (PID ${pid})."
    ;;
  status)
    if is_running; then
      echo "MYXMEN is RUNNING (PID $(cat "${PID_FILE}"))."
    else
      echo "MYXMEN is STOPPED."
      exit 1
    fi
    ;;
  restart)
    "${BASH_SOURCE[0]}" stop || true
    "${BASH_SOURCE[0]}" start-bg "$@"
    ;;
  doctor)
    python3 -m myxmen doctor "$@"
    ;;
  backup)
    python3 -m myxmen backup "$@"
    ;;
  restore)
    if is_running; then
      echo "Stopping running MYXMEN server before restore..."
      "${BASH_SOURCE[0]}" stop
    fi
    python3 -m myxmen restore "$@"
    ;;
  export)
    python3 -m myxmen export "$@"
    ;;
  *)
    cat <<EOF
MYXMEN Cross-Device Control Script
Usage: ./scripts/myxmen.sh <command> [args]

Commands:
  init            Initialize SQLite DB, migrations, and canonical 33-role roster
  seed-demo       Seed clearly labeled [DEMO DATA] sample project and feature
  clear-demo      Remove only [DEMO DATA] projects
  start           Run MYXMEN in foreground (Ctrl+C to stop)
  start-bg        Run MYXMEN in background (writes data/myxmen.pid & data/myxmen.log)
  stop            Stop background MYXMEN server cleanly
  restart         Restart background MYXMEN server
  status          Check background server status
  doctor          Run health, DB integrity, and environment diagnostics
  backup          Create verified SQLite hot backup with SHA-256 checksum
  restore <file>  Verify and restore from backup filename
  export <id>     Export project dossier (--format json|markdown)
EOF
    ;;
esac
