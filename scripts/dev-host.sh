#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$ROOT_DIR/scripts/lib/common.sh"
source "$ROOT_DIR/scripts/lib/runtime.sh"
source "$ROOT_DIR/scripts/lib/graph_stack.sh"

main() {
  require_command npm

  load_project_env "$ROOT_DIR/.env"
  bootstrap_uv
  local python_bin
  python_bin="$(bootstrap_python)"
  install_dependencies "$python_bin"
  export_runtime_env

  if graph_stack_enabled; then
    start_graph_stack
  fi

  log "Starting MiroFish dev server"
  cd "$ROOT_DIR"
  npm run dev
}

main "$@"
