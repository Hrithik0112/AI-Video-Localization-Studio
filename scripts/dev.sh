#!/usr/bin/env bash
set -e

cd "$(dirname "${BASH_SOURCE[0]}")/.."

if [[ ! -x .venv/bin/python ]]; then
  printf '%s\n' 'Python environment missing. Follow the README setup before starting the studio.' >&2
  exit 1
fi

if ! command -v npm >/dev/null && command -v brew >/dev/null; then
  export PATH="$(brew --prefix node@24)/bin:$PATH"
fi

if ! command -v npm >/dev/null || [[ ! -x web/node_modules/.bin/next ]]; then
  printf '%s\n' 'Install Node.js and run npm ci --prefix web before starting the studio.' >&2
  exit 1
fi

export HF_HOME="${HF_HOME:-$PWD/.cache/huggingface}"

# Give each service its own process group so shutdown also stops its children.
set -m
service_pids=()
service_names=()

stop_services() {
  trap '' INT TERM
  for pid in "${service_pids[@]}"; do
    kill -TERM -- "-$pid" 2>/dev/null || true
  done

  for ((attempt = 0; attempt < 25; attempt++)); do
    local running=false
    for pid in "${service_pids[@]}"; do
      if kill -0 -- "-$pid" 2>/dev/null; then running=true; fi
    done
    if ! $running; then break; fi
    sleep 0.2
  done

  for pid in "${service_pids[@]}"; do
    if kill -0 -- "-$pid" 2>/dev/null; then
      kill -KILL -- "-$pid" 2>/dev/null || true
    fi
    wait "$pid" 2>/dev/null || true
  done
}

start_service() {
  local name=$1
  shift
  "$@" &
  service_pids+=("$!")
  service_names+=("$name")
}

trap stop_services EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

printf '%s\n' 'Starting the studio at http://127.0.0.1:3000 (Ctrl+C to stop).'
start_service API .venv/bin/python -m uvicorn studio.api:app --host 127.0.0.1 --port 8000
start_service worker .venv/bin/python -m studio.worker
start_service web npm --prefix web run dev -- --port 3000

while true; do
  for index in "${!service_pids[@]}"; do
    pid=${service_pids[$index]}
    if ! kill -0 "$pid" 2>/dev/null; then
      status=0
      wait "$pid" || status=$?
      printf '%s exited with status %s. Stopping the studio.\n' "${service_names[$index]}" "$status" >&2
      exit "$((status != 0 ? status : 1))"
    fi
  done
  sleep 0.5
done
