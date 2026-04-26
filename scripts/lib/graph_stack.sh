#!/usr/bin/env bash

if [[ -z "${ROOT_DIR:-}" ]]; then
  printf '[mirofish][error] ROOT_DIR is not set before sourcing graph_stack.sh\n' >&2
  exit 1
fi

if declare -F load_project_env >/dev/null 2>&1; then
  load_project_env "$ROOT_DIR/.env"
fi

GRAPH_STACK_DIR="${GRAPH_STACK_DIR:-$ROOT_DIR/infra/graph-stack}"
GRAPH_NEO4J_HTTP_PORT="${GRAPH_NEO4J_HTTP_PORT:-17474}"
GRAPH_NEO4J_BOLT_PORT="${GRAPH_NEO4J_BOLT_PORT:-17687}"
GRAPH_QDRANT_PORT="${GRAPH_QDRANT_PORT:-6333}"

graph_stack_enabled() {
  is_truthy "${GRAPH_STACK_ENABLED:-1}"
}

prepare_graph_stack_env() {
  export GRAPH_NEO4J_URI="${GRAPH_NEO4J_URI:-bolt://127.0.0.1:${GRAPH_NEO4J_BOLT_PORT}}"
  export GRAPH_NEO4J_USER="${GRAPH_NEO4J_USER:-neo4j}"
  export GRAPH_NEO4J_PASSWORD="${GRAPH_NEO4J_PASSWORD:-neo4jneo4j}"
  export GRAPH_NEO4J_DATABASE="${GRAPH_NEO4J_DATABASE:-neo4j}"
  export GRAPH_QDRANT_URL="${GRAPH_QDRANT_URL:-http://127.0.0.1:${GRAPH_QDRANT_PORT}}"
}

graph_stack_compose() {
  (
    cd "$GRAPH_STACK_DIR"
    docker compose --project-name mirofish-graph-stack --env-file "$ROOT_DIR/.env" "$@"
  )
}

wait_for_graph_stack() {
  local qdrant_url="http://127.0.0.1:${GRAPH_QDRANT_PORT}/healthz"
  local neo4j_url="http://127.0.0.1:${GRAPH_NEO4J_HTTP_PORT}"
  local attempts=60
  local sleep_seconds=2
  local try=1

  while (( try <= attempts )); do
    if curl -fsS "$qdrant_url" >/dev/null 2>&1 \
      && curl -fsS "$neo4j_url" >/dev/null 2>&1; then
      log "Local graph stack health checks passed"
      return 0
    fi

    sleep "$sleep_seconds"
    try=$((try + 1))
  done

  warn "Local graph stack health checks did not pass in time"
  graph_stack_compose ps || true
  graph_stack_compose logs --tail=60 || true
  return 1
}

print_graph_stack_status() {
  log "Local Neo4j Browser: http://127.0.0.1:${GRAPH_NEO4J_HTTP_PORT}"
  log "Local Neo4j Bolt: bolt://127.0.0.1:${GRAPH_NEO4J_BOLT_PORT}"
  log "Local Qdrant: http://127.0.0.1:${GRAPH_QDRANT_PORT}"
  log "Use 'bash scripts/graph-stack-status.sh' for compose status and 'bash scripts/graph-stack-logs.sh <service>' for logs"
}

start_graph_stack() {
  require_command docker
  require_command curl

  if ! docker info >/dev/null 2>&1; then
    die "Docker daemon unavailable. Start Docker Desktop or another Docker-compatible runtime first."
  fi

  prepare_graph_stack_env
  mkdir -p "$ROOT_DIR/data/graph-stack/neo4j" "$ROOT_DIR/data/graph-stack/qdrant"

  log "Starting local graph stack"
  graph_stack_compose up -d
  wait_for_graph_stack
  graph_stack_compose ps
  print_graph_stack_status
}

stop_graph_stack() {
  require_command docker
  graph_stack_compose down
}

status_graph_stack() {
  require_command docker
  graph_stack_compose ps
  print_graph_stack_status
}

logs_graph_stack() {
  require_command docker
  graph_stack_compose logs "$@"
}
