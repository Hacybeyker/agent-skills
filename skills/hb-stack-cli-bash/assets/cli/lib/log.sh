# shellcheck shell=bash
# Mensajes en la terminal y en el log de la ejecución. Los avisos y los errores van a stderr.

# Color solo si ese descriptor es una terminal y nadie pidió lo contrario (https://no-color.org).
use_color() { [ -t "$1" ] && [ -z "${NO_COLOR:-}" ] && [ "${TERM:-dumb}" != dumb ]; }

C_BOLD='' C_OK='' C_OUT_RESET='' C_WARN='' C_ERROR='' C_ERR_RESET=''
if use_color 1; then C_BOLD=$'\033[1m' C_OK=$'\033[32m' C_OUT_RESET=$'\033[0m'; fi
if use_color 2; then C_WARN=$'\033[33m' C_ERROR=$'\033[31m' C_ERR_RESET=$'\033[0m'; fi

MI_CLI_LOG_FILE=""

# Escribe en el log si ya existe: lo crea el primer cambio (log_start), así una corrida que no cambia nada no deja nada.
log_to_file() {
  [ -f "$MI_CLI_LOG_FILE" ] || return 0
  printf '%s [%s] %s\n' "$(date +%Y-%m-%dT%H:%M:%S)" "$1" "$2" >>"$MI_CLI_LOG_FILE"
}

section() { printf '\n%s==> %s%s\n' "$C_BOLD" "$1" "$C_OUT_RESET"; log_to_file SECTION "$1"; }
info() { printf '  · %s\n' "$1"; log_to_file INFO "$1"; }
ok() { printf '  %s✔%s %s\n' "$C_OK" "$C_OUT_RESET" "$1"; log_to_file OK "$1"; }
warn() { printf '  %s⚠%s %s\n' "$C_WARN" "$C_ERR_RESET" "$1" >&2; log_to_file WARN "$1"; }
error() { printf '  %s✖%s %s\n' "$C_ERROR" "$C_ERR_RESET" "$1" >&2; log_to_file ERROR "$1"; }
die() { error "$1"; exit 1; }

# log_start: crea el log de esta ejecución en la carpeta de estado de XDG (una ruta relativa no vale: se ignora).
log_start() {
  local dir="$HOME/.local/state/mi-cli"
  [ -z "$MI_CLI_LOG_FILE" ] || return 0
  case "${XDG_STATE_HOME:-}" in /*) dir="$XDG_STATE_HOME/mi-cli" ;; esac
  mkdir -p "$dir" || return 1
  MI_CLI_LOG_FILE="$dir/$(date +%Y%m%d-%H%M%S)-$$.log"
  : >"$MI_CLI_LOG_FILE"
}
