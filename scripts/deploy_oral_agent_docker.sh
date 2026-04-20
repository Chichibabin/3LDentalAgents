#!/usr/bin/env bash

set -euo pipefail

PROJECT_ROOT="/home/sjqi/3LDentalAgents"
COMPOSE_FILE="$PROJECT_ROOT/docker-compose.app.yml"
LEGACY_SCRIPT="$PROJECT_ROOT/scripts/deploy_oral_agent.sh"
RUNTIME_DIR="$PROJECT_ROOT/data/runtime"
DOCKER_LOG="$RUNTIME_DIR/docker-app.log"

mkdir -p "$RUNTIME_DIR"

compose() {
  docker compose -f "$COMPOSE_FILE" "$@"
}

stop_legacy() {
  bash "$LEGACY_SCRIPT" stop >/dev/null 2>&1 || true
  docker rm -f oral-agent-backend oral-agent-gateway >/dev/null 2>&1 || true
}

start_app() {
  stop_legacy
  : > "$DOCKER_LOG"
  compose up -d --build >>"$DOCKER_LOG" 2>&1
  echo "Docker 部署已启动："
  echo "- 本地网关：http://127.0.0.1:18080"
  echo "- 后端健康检查：http://127.0.0.1:18080/health"
}

stop_app() {
  compose down
}

status_app() {
  compose ps
}

logs_app() {
  compose logs --tail=100
}

health_app() {
  echo "网关首页："
  curl -sI http://127.0.0.1:18080/ | sed -n '1,8p' || true
  echo
  echo "后端健康："
  curl -s http://127.0.0.1:18080/health || true
  echo
}

case "${1:-}" in
  start)
    start_app
    ;;
  stop)
    stop_app
    ;;
  restart)
    stop_app >/dev/null 2>&1 || true
    start_app
    ;;
  status)
    status_app
    ;;
  logs)
    logs_app
    ;;
  health)
    health_app
    ;;
  *)
    echo "用法: bash scripts/deploy_oral_agent_docker.sh {start|stop|restart|status|logs|health}"
    exit 1
    ;;
esac
