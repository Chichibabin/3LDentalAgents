#!/usr/bin/env bash

set -euo pipefail

PROJECT_ROOT="/home/sjqi/3LDentalAgents"
FRONTEND_ROOT="$PROJECT_ROOT/frontend"
RUNTIME_DIR="$PROJECT_ROOT/data/runtime"
BACKEND_PID_FILE="$RUNTIME_DIR/backend.pid"
FRONTEND_PID_FILE="$RUNTIME_DIR/frontend.pid"
BACKEND_LOG="$RUNTIME_DIR/backend.log"
FRONTEND_LOG="$RUNTIME_DIR/frontend.log"
BACKEND_PORT="7860"
FRONTEND_PORT="4173"
CONDA_SH="/home/sjqi/miniconda3/etc/profile.d/conda.sh"
CONDA_ENV="oral-agent-lg"

mkdir -p "$RUNTIME_DIR"

is_running() {
  local pid_file="$1"
  if [[ ! -f "$pid_file" ]]; then
    return 1
  fi
  local pid
  pid="$(cat "$pid_file")"
  if [[ -z "$pid" ]]; then
    return 1
  fi
  kill -0 "$pid" 2>/dev/null
}

stop_pid() {
  local pid_file="$1"
  if ! is_running "$pid_file"; then
    rm -f "$pid_file"
    return 0
  fi
  local pid
  pid="$(cat "$pid_file")"
  kill "$pid" 2>/dev/null || true
  sleep 1
  if kill -0 "$pid" 2>/dev/null; then
    kill -9 "$pid" 2>/dev/null || true
  fi
  rm -f "$pid_file"
}

start_backend() {
  if is_running "$BACKEND_PID_FILE"; then
    echo "后端已在运行，PID=$(cat "$BACKEND_PID_FILE")"
    return 0
  fi

  nohup bash -lc "
    source '$CONDA_SH'
    conda activate '$CONDA_ENV'
    cd '$PROJECT_ROOT'
    PYTHONPATH=src python -m oral_agent.main
  " >"$BACKEND_LOG" 2>&1 &
  echo "$!" > "$BACKEND_PID_FILE"
  echo "后端已启动，PID=$(cat "$BACKEND_PID_FILE")，端口=$BACKEND_PORT"
}

build_frontend() {
  cd "$FRONTEND_ROOT"
  npm run build
}

start_frontend() {
  if is_running "$FRONTEND_PID_FILE"; then
    echo "前端已在运行，PID=$(cat "$FRONTEND_PID_FILE")"
    return 0
  fi

  build_frontend
  nohup python3 -m http.server "$FRONTEND_PORT" --bind 0.0.0.0 -d "$FRONTEND_ROOT/dist" >"$FRONTEND_LOG" 2>&1 &
  echo "$!" > "$FRONTEND_PID_FILE"
  echo "前端已启动，PID=$(cat "$FRONTEND_PID_FILE")，端口=$FRONTEND_PORT"
}

print_status() {
  if is_running "$BACKEND_PID_FILE"; then
    echo "后端运行中：PID=$(cat "$BACKEND_PID_FILE") 端口=$BACKEND_PORT"
  else
    echo "后端未运行"
  fi

  if is_running "$FRONTEND_PID_FILE"; then
    echo "前端运行中：PID=$(cat "$FRONTEND_PID_FILE") 端口=$FRONTEND_PORT"
  else
    echo "前端未运行"
  fi
}

print_logs() {
  echo "===== 后端日志 ====="
  tail -n 40 "$BACKEND_LOG" 2>/dev/null || true
  echo
  echo "===== 前端日志 ====="
  tail -n 40 "$FRONTEND_LOG" 2>/dev/null || true
}

health_check() {
  echo "后端健康检查："
  curl -s "http://127.0.0.1:$BACKEND_PORT/health" || true
  echo
  echo "前端首页探活："
  curl -sI "http://127.0.0.1:$FRONTEND_PORT" | sed -n '1,5p' || true
}

case "${1:-}" in
  start)
    start_backend
    start_frontend
    ;;
  stop)
    stop_pid "$FRONTEND_PID_FILE"
    stop_pid "$BACKEND_PID_FILE"
    echo "前后端均已停止"
    ;;
  restart)
    stop_pid "$FRONTEND_PID_FILE"
    stop_pid "$BACKEND_PID_FILE"
    start_backend
    start_frontend
    ;;
  status)
    print_status
    ;;
  logs)
    print_logs
    ;;
  build-frontend)
    build_frontend
    ;;
  health)
    health_check
    ;;
  *)
    echo "用法: bash scripts/deploy_oral_agent.sh {start|stop|restart|status|logs|build-frontend|health}"
    exit 1
    ;;
esac
