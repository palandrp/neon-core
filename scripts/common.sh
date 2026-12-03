#!/usr/bin/env bash
# Called from a consumer checkout or the standalone Core checkout.
cd "${NEON_ROOT:-$(pwd)}"
export NEON_ROOT="$(pwd -P)"
NEON_CORE_SCRIPTS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
if [[ -f product.env ]]; then source ./product.env; fi
: "${NEON_SLUG:=neon-core}" "${NEON_TITLE:=NEON // Core}" "${NEON_TIMEZONE:=UTC}" "${NEON_RUNTIME_MODULE:=neon_core}"
NEON_RUNTIME_MODULE=${NEON_RUNTIME_OVERRIDE:-$NEON_RUNTIME_MODULE}
export NEON_SLUG NEON_TITLE NEON_TIMEZONE NEON_RUNTIME_MODULE
# LOCAL_URL owns the published host port after bootstrap. Read only this key;
# settings.env is Compose data, not executable shell source.
resolve_host_port() {
  local line value='' found=0 port
  local assignment='^[[:space:]]*(export[[:space:]]+)?LOCAL_URL[[:space:]]*=[[:space:]]*(.*)$'
  local origin='^http://(localhost|127\.0\.0\.1|\[::1\])(:([0-9]{1,5}))?/?$'
  if [[ -f private/settings.env ]]; then
    while IFS= read -r line || [[ -n "$line" ]]; do
      line=${line%$'\r'}
      if [[ "$line" =~ $assignment ]]; then
        found=$((found+1)); value=${BASH_REMATCH[2]}
      fi
    done < private/settings.env
    if (( found != 1 )); then
      echo 'Set exactly one LOCAL_URL in private/settings.env.' >&2; return 1
    fi
    # Accept literal quoted or unquoted URLs and optional trailing comments.
    local double='^"([^"]*)"[[:space:]]*(#.*)?$' single="^'([^']*)'[[:space:]]*(#.*)?$" bare='^([^[:space:]#]+)[[:space:]]*(#.*)?$'
    if [[ "$value" =~ $double || "$value" =~ $single || "$value" =~ $bare ]]; then
      value=${BASH_REMATCH[1]}
    else
      echo 'LOCAL_URL must be a literal loopback HTTP origin.' >&2; return 1
    fi
    if [[ "$value" =~ $origin ]]; then port=${BASH_REMATCH[3]:-80}; else
      echo 'LOCAL_URL must be a literal loopback HTTP origin.' >&2; return 1
    fi
  else
    port=${NEON_PORT:-${NEON_OPERATIONS_PORT:-8080}}
  fi
  if ! [[ "$port" =~ ^[1-9][0-9]{0,4}$ ]] || (( port > 65535 )); then
    echo 'Invalid local port; expected 1–65535 without leading zeros.' >&2; return 1
  fi
  export NEON_PORT="$port" NEON_OPERATIONS_PORT="$port"
}
resolve_host_port || exit 1

# Compose resolves env files and mounts before any container is changed.
validate_compose() {
  docker compose --profile publication config --format json |
    python3 "$NEON_CORE_SCRIPTS/validate-compose.py" "$@"
}
