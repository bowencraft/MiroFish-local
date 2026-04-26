#!/usr/bin/env bash

if [[ -z "${ROOT_DIR:-}" ]]; then
  printf '[mirofish][error] ROOT_DIR is not set before sourcing runtime.sh\n' >&2
  exit 1
fi

TOOLS_DIR="$ROOT_DIR/.tools"
BIN_DIR="$TOOLS_DIR/bin"
UV_BIN="$BIN_DIR/uv"
UV_CACHE_DIR="$TOOLS_DIR/uv-cache"
NPM_CACHE_DIR="$TOOLS_DIR/npm-cache"
XDG_CACHE_DIR="$TOOLS_DIR/xdg-cache"
PADDLE_CACHE_DIR="$TOOLS_DIR/paddle-cache"
PYTHON_INSTALL_DIR="$TOOLS_DIR/python"
FRONTEND_DIR="$ROOT_DIR/frontend"
BACKEND_DIR="$ROOT_DIR/backend"

bootstrap_uv() {
  if [[ -x "$UV_BIN" ]]; then
    return
  fi

  local installer
  installer="$(ls -t "$ROOT_DIR"/reference/*_uv_install.sh 2>/dev/null | head -n 1 || true)"

  if [[ -z "$installer" ]]; then
    require_command curl
    installer="$TOOLS_DIR/uv-install.sh"
    mkdir -p "$TOOLS_DIR"
    log "Downloading uv installer"
    curl -LsSf https://astral.sh/uv/install.sh -o "$installer"
  fi

  mkdir -p "$BIN_DIR"
  log "Installing repo-local uv"
  UV_INSTALL_DIR="$BIN_DIR" UV_NO_MODIFY_PATH=1 sh "$installer" --no-modify-path
}

find_python_bin() {
  find "$PYTHON_INSTALL_DIR" -path '*/bin/python3.11' -type f 2>/dev/null | sort | tail -n 1
}

bootstrap_python() {
  local python_bin
  python_bin="$(find_python_bin || true)"

  if [[ -n "$python_bin" && -x "$python_bin" ]]; then
    printf '%s\n' "$python_bin"
    return
  fi

  mkdir -p "$PYTHON_INSTALL_DIR" "$UV_CACHE_DIR"
  log "Installing repo-local Python 3.11"
  "$UV_BIN" python install 3.11 --install-dir "$PYTHON_INSTALL_DIR" --no-bin

  python_bin="$(find_python_bin || true)"
  if [[ -z "$python_bin" || ! -x "$python_bin" ]]; then
    die "Failed to provision Python 3.11"
  fi

  printf '%s\n' "$python_bin"
}

install_dependencies() {
  local python_bin="$1"

  mkdir -p "$NPM_CACHE_DIR" "$UV_CACHE_DIR"
  mkdir -p "$XDG_CACHE_DIR" "$PADDLE_CACHE_DIR"

  if [[ ! -d "$ROOT_DIR/node_modules" ]]; then
    log "Installing root npm dependencies"
    (
      cd "$ROOT_DIR"
      npm_config_cache="$NPM_CACHE_DIR" npm install
    )
  fi

  if [[ ! -d "$FRONTEND_DIR/node_modules" ]]; then
    log "Installing frontend npm dependencies"
    (
      cd "$FRONTEND_DIR"
      npm_config_cache="$NPM_CACHE_DIR" npm install
    )
  fi

  log "Syncing backend Python dependencies"
  (
    cd "$BACKEND_DIR"
    UV_CACHE_DIR="$UV_CACHE_DIR" "$UV_BIN" sync --python "$python_bin"
    log "Installing Graphiti runtime compatibility package"
    UV_CACHE_DIR="$UV_CACHE_DIR" "$UV_BIN" pip install --python .venv/bin/python --no-deps graphiti-core==0.28.2
    if is_truthy "${GRAPH_EXPERIMENTAL_UIE_ENABLED:-0}"; then
      log "Installing PaddleNLP UIE experimental dependencies"
      UV_CACHE_DIR="$UV_CACHE_DIR" "$UV_BIN" pip install --python .venv/bin/python \
        'paddlepaddle>=3.0,<3.2' \
        'paddlenlp>=3.0.0b4,<3.1' \
        'aistudio-sdk==0.2.6' \
        setuptools \
        pip
    fi
  )
}

export_runtime_env() {
  export PATH="$BIN_DIR:$PATH"
  export UV_CACHE_DIR="$UV_CACHE_DIR"
  export npm_config_cache="$NPM_CACHE_DIR"
  export XDG_CACHE_HOME="$XDG_CACHE_DIR"
  export PADDLE_HOME="$PADDLE_CACHE_DIR"
}
