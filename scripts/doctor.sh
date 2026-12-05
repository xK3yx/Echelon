#!/bin/sh
# Echelon doctor: checks that this machine is ready to run the stack.
# Prints "OK  <check>" or "FIX <check>: <instruction>" per check; exits 1 if any FIX.
# No dependencies beyond a POSIX shell. Run from anywhere: sh scripts/doctor.sh

ROOT=$(cd "$(dirname "$0")/.." && pwd)
ENV_FILE="$ROOT/.env"
EXAMPLE="$ROOT/.env.example"
FAILED=0

ok() { printf 'OK  %s\n' "$1"; }
fix() { printf 'FIX %s: %s\n' "$1" "$2"; FAILED=1; }
warn() { printf 'WARN %s\n' "$1"; }

BOM=$(printf '\357\273\277')
CR=$(printf '\r')

# get_env KEY -> value from .env (tolerates BOM, CRLF, quotes, comments)
get_env() {
  [ -f "$ENV_FILE" ] || return 0
  sed "1s/^$BOM//" "$ENV_FILE" | tr -d '\r' |
    grep -E "^[[:space:]]*(export[[:space:]]+)?$1[[:space:]]*=" | tail -n 1 |
    sed -E "s/^[^=]*=[[:space:]]*//" |
    sed -E "s/^\"([^\"]*)\".*/\1/; t; s/^'([^']*)'.*/\1/; t; s/[[:space:]]+#.*//; s/[[:space:]]+$//"
}

# port_in_use PORT -> 0 if something is listening.
# lsof only sees our own processes, so a "free" answer falls through to the next
# probe: ports held by root-owned docker-proxy still show up via nc or /dev/tcp.
port_in_use() {
  probed=0
  if command -v lsof >/dev/null 2>&1; then
    probed=1
    lsof -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1 && return 0
  fi
  if command -v nc >/dev/null 2>&1; then
    probed=1
    nc -z 127.0.0.1 "$1" >/dev/null 2>&1 && return 0
  fi
  if command -v bash >/dev/null 2>&1; then
    probed=1
    bash -c "exec 3<>/dev/tcp/127.0.0.1/$1" >/dev/null 2>&1 && return 0
  fi
  [ "$probed" = 1 ] && return 1
  return 2
}

# 1. Docker
DOCKER_OK=0
if ! command -v docker >/dev/null 2>&1; then
  fix docker "Install Docker Desktop from https://www.docker.com/products/docker-desktop and start it."
elif ! docker info >/dev/null 2>&1; then
  fix docker "Start Docker Desktop and wait until it says Engine running."
else
  DOCKER_OK=1
  ok "docker is installed and the engine is running"
fi

# 2. .env
if [ -f "$ENV_FILE" ]; then
  ok ".env exists"
else
  if [ -t 0 ] && [ -f "$EXAMPLE" ]; then
    printf 'Create .env from .env.example? [Y/n] '
    read -r answer
    case "$answer" in
      n|N|no|NO|No) fix .env "copy .env.example to .env (cp .env.example .env), then run this check again." ;;
      *) cp "$EXAMPLE" "$ENV_FILE" && ok ".env created from .env.example" ;;
    esac
  else
    fix .env "copy .env.example to .env (cp .env.example .env), then run this check again."
  fi
fi

# 3. GROQ_API_KEY
if [ ! -f "$ENV_FILE" ]; then
  fix GROQ_API_KEY "create .env first, then get a key at https://console.groq.com/keys and paste it into .env."
else
  key=$(get_env GROQ_API_KEY)
  if [ -z "$key" ] || [ "$key" = "your_groq_api_key_here" ]; then
    fix GROQ_API_KEY "Get a key at https://console.groq.com/keys and paste it into .env."
  else
    ok "GROQ_API_KEY is set"
  fi
fi

# 4. Ports
STACK_UP=0
if [ "$DOCKER_OK" = 1 ] && [ -f "$ENV_FILE" ]; then
  if [ -n "$(cd "$ROOT" && docker compose ps -q 2>/dev/null)" ]; then STACK_UP=1; fi
fi
check_port() {
  var=$1; default=$2
  port=$(get_env "$var")
  [ -n "$port" ] || port=$default
  case "$port" in *[!0-9]*|'') fix "port $var" "$var=$port in .env is not a number; use something like $var=$default."; return ;; esac
  port_in_use "$port"
  rc=$?
  if [ "$rc" = 0 ]; then
    next=$((port + 1))
    if [ "$STACK_UP" = 1 ]; then
      fix "port $port" "Port $port is in use, possibly by the running Echelon stack (stop it with: docker compose down) or another program (set $var=$next in .env)."
    else
      fix "port $port" "Port $port is in use by another program. Set $var=$next in .env."
    fi
  elif [ "$rc" = 2 ]; then
    warn "could not check port $port (no lsof, nc or bash available)"
  else
    ok "port $port is free ($var)"
  fi
}
check_port ECHELON_WEB_PORT 3000
check_port ECHELON_API_PORT 8000

# 5. BOM / CRLF (warning only)
if [ -f "$ENV_FILE" ]; then
  if [ "$(head -c 3 "$ENV_FILE")" = "$BOM" ] || grep -q "$CR" "$ENV_FILE"; then
    warn ".env was saved with Windows line endings; Echelon handles this, but other tools may not."
  else
    ok ".env has plain line endings"
  fi
fi

if [ "$FAILED" = 0 ]; then
  echo "All good. Next: docker compose up --build -d"
  exit 0
fi
echo "Fix the lines above, then run this check again."
exit 1
