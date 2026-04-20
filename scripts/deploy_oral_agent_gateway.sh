#!/usr/bin/env bash

set -euo pipefail

PROJECT_ROOT="/home/sjqi/3LDentalAgents"
FRONTEND_ROOT="$PROJECT_ROOT/frontend"
NGINX_CONF="$PROJECT_ROOT/deploy/nginx/oral-agent-gateway.conf"
CONTAINER_NAME="oral-agent-gateway"
HOST_PORT="${ORAL_AGENT_GATEWAY_PORT:-18080}"

build_frontend() {
  cd "$FRONTEND_ROOT"
  npm run build
}

run_gateway() {
  build_frontend
  docker rm -f "$CONTAINER_NAME" >/dev/null 2>&1 || true
  docker run -d \
    --name "$CONTAINER_NAME" \
    --restart unless-stopped \
    --add-host host.docker.internal:host-gateway \
    -p "${HOST_PORT}:80" \
    -v "$FRONTEND_ROOT/dist:/usr/share/nginx/html:ro" \
    -v "$NGINX_CONF:/etc/nginx/conf.d/default.conf:ro" \
    nginx:alpine >/dev/null
  echo "网关已启动: http://<服务器IP或域名>:${HOST_PORT}"
}

status_gateway() {
  docker ps --filter "name=${CONTAINER_NAME}" --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
}

logs_gateway() {
  docker logs --tail 100 "$CONTAINER_NAME"
}

stop_gateway() {
  docker rm -f "$CONTAINER_NAME"
}

health_gateway() {
  curl -sI "http://127.0.0.1:${HOST_PORT}" | sed -n '1,10p'
  echo
  curl -s "http://127.0.0.1:${HOST_PORT}/health" || true
  echo
}

case "${1:-}" in
  start)
    run_gateway
    ;;
  stop)
    stop_gateway
    ;;
  restart)
    stop_gateway >/dev/null 2>&1 || true
    run_gateway
    ;;
  status)
    status_gateway
    ;;
  logs)
    logs_gateway
    ;;
  health)
    health_gateway
    ;;
  *)
    echo "用法: bash scripts/deploy_oral_agent_gateway.sh {start|stop|restart|status|logs|health}"
    exit 1
    ;;
esac
