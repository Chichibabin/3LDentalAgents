#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUNTIME_DIR="${ROOT_DIR}/data/neo4j_runtime"
CONTAINER_NAME="${CONTAINER_NAME:-oral-agent-neo4j}"
NEO4J_HTTP_PORT="${NEO4J_HTTP_PORT:-18474}"
NEO4J_BOLT_PORT="${NEO4J_BOLT_PORT:-18687}"
NEO4J_USER="${NEO4J_USER:-neo4j}"
NEO4J_PASSWORD="${NEO4J_PASSWORD:-oral-neo4j-password}"
SOURCE_ROOT="${SOURCE_ROOT:-/home/sjqi/GraphRAG4OralHealth/OralGraph/ClassifyTree}"

mkdir -p "${RUNTIME_DIR}/data" "${RUNTIME_DIR}/logs" "${RUNTIME_DIR}/plugins"

usage() {
  cat <<EOF
用法:
  bash scripts/deploy_oral_neo4j.sh start
  bash scripts/deploy_oral_neo4j.sh stop
  bash scripts/deploy_oral_neo4j.sh restart
  bash scripts/deploy_oral_neo4j.sh status
  bash scripts/deploy_oral_neo4j.sh logs
  bash scripts/deploy_oral_neo4j.sh import

默认配置:
  容器名: ${CONTAINER_NAME}
  HTTP端口: ${NEO4J_HTTP_PORT}
  BOLT端口: ${NEO4J_BOLT_PORT}
  用户名: ${NEO4J_USER}
  数据目录: ${RUNTIME_DIR}
EOF
}

start_container() {
  docker rm -f "${CONTAINER_NAME}" >/dev/null 2>&1 || true
  docker run -d \
    --name "${CONTAINER_NAME}" \
    -p "${NEO4J_HTTP_PORT}:7474" \
    -p "${NEO4J_BOLT_PORT}:7687" \
    -e "NEO4J_AUTH=${NEO4J_USER}/${NEO4J_PASSWORD}" \
    -v "${RUNTIME_DIR}/data:/data" \
    -v "${RUNTIME_DIR}/logs:/logs" \
    -v "${RUNTIME_DIR}/plugins:/plugins" \
    neo4j:latest
  echo "Neo4j 已启动: http://127.0.0.1:${NEO4J_HTTP_PORT}  bolt://127.0.0.1:${NEO4J_BOLT_PORT}"
}

stop_container() {
  docker rm -f "${CONTAINER_NAME}" >/dev/null 2>&1 || true
  echo "Neo4j 已停止"
}

status_container() {
  docker ps --filter "name=${CONTAINER_NAME}"
}

show_logs() {
  docker logs --tail 100 "${CONTAINER_NAME}"
}

import_graph() {
  conda run -n oral-agent-lg python "${ROOT_DIR}/scripts/import_oral_graph.py" \
    --source-root "${SOURCE_ROOT}" \
    --uri "bolt://127.0.0.1:${NEO4J_BOLT_PORT}" \
    --username "${NEO4J_USER}" \
    --password "${NEO4J_PASSWORD}" \
    --database neo4j
}

case "${1:-}" in
  start) start_container ;;
  stop) stop_container ;;
  restart) stop_container; start_container ;;
  status) status_container ;;
  logs) show_logs ;;
  import) import_graph ;;
  *) usage; exit 1 ;;
esac
