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
BACKEND_SESSION="oral-agent-backend"
FRONTEND_SESSION="oral-agent-frontend"

mkdir -p "$RUNTIME_DIR"

has_session() {
  local session_name="$1"
  tmux has-session -t "$session_name" 2>/dev/null
}

kill_session() {
  local session_name="$1"
  if has_session "$session_name"; then
    tmux kill-session -t "$session_name"
  fi
}

start_backend() {
  if has_session "$BACKEND_SESSION"; then
    echo "后端已在运行，会话=$BACKEND_SESSION"
    return 0
  fi

  : > "$BACKEND_LOG"
  tmux new-session -d -s "$BACKEND_SESSION" "bash -lc 'source \"$CONDA_SH\" && conda activate \"$CONDA_ENV\" && cd \"$PROJECT_ROOT\" && exec env PYTHONPATH=src python -m oral_agent.main >>\"$BACKEND_LOG\" 2>&1'"
  echo "后端已启动，会话=$BACKEND_SESSION，端口=$BACKEND_PORT"
}

build_frontend() {
  cd "$FRONTEND_ROOT"
  npm run build
}

start_frontend() {
  if has_session "$FRONTEND_SESSION"; then
    echo "前端已在运行，会话=$FRONTEND_SESSION"
    return 0
  fi

  build_frontend
  : > "$FRONTEND_LOG"
  tmux new-session -d -s "$FRONTEND_SESSION" "bash -lc 'exec python3 -m http.server \"$FRONTEND_PORT\" --bind 0.0.0.0 -d \"$FRONTEND_ROOT/dist\" >>\"$FRONTEND_LOG\" 2>&1'"
  echo "前端已启动，会话=$FRONTEND_SESSION，端口=$FRONTEND_PORT"
}

print_status() {
  if has_session "$BACKEND_SESSION"; then
    echo "后端运行中：会话=$BACKEND_SESSION 端口=$BACKEND_PORT"
  else
    echo "后端未运行"
  fi

  if has_session "$FRONTEND_SESSION"; then
    echo "前端运行中：会话=$FRONTEND_SESSION 端口=$FRONTEND_PORT"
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
    kill_session "$FRONTEND_SESSION"
    kill_session "$BACKEND_SESSION"
    echo "前后端均已停止"
    ;;
  restart)
    kill_session "$FRONTEND_SESSION"
    kill_session "$BACKEND_SESSION"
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
