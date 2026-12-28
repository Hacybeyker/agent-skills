# shellcheck shell=bash
# El único punto por el que pasa un cambio en la máquina (run_cmd), y las confirmaciones.

is_dry_run() { [ "${MI_CLI_DRY_RUN:-0}" = 1 ]; }

# El comando como se escribiría en la terminal: entre comillas simples solo lo que las necesita.
quote_cmd() {
  local out="" arg quote="'\\''"
  for arg in "$@"; do
    case "$arg" in
      # Sin comillas alrededor de ${…//…} y con ellas en el reemplazo: así dan lo mismo Bash 3.2 y 5.
      '' | *[!A-Za-z0-9_./:=@%+,-]*) arg=${arg//\'/"$quote"} arg="'$arg'" ;;
    esac
    out="$out $arg"
  done
  printf '%s' "${out# }"
}

# run_cmd <comando> [args...]: lo corre y lo anota en el log, o solo lo muestra en --dry-run.
run_cmd() {
  local status=0
  if is_dry_run; then
    printf '  [dry-run] %s\n' "$(quote_cmd "$@")"
    return 0
  fi
  log_start || return 1
  log_to_file CMD "$(quote_cmd "$@")"
  "$@" || status=$?
  [ "$status" -eq 0 ] || log_to_file ERROR "código $status: $(quote_cmd "$@")"
  return "$status"
}

# Hay una terminal para preguntar, también si el script llegó por un pipe. MI_CLI_NONINTERACTIVE=1 es solo para tests.
can_prompt() {
  [ "${MI_CLI_NONINTERACTIVE:-0}" != 1 ] || return 1
  { : </dev/tty; } 2>/dev/null
}

# confirm <pregunta>: --yes la acepta; sin terminal, se rechaza.
confirm() {
  local answer=""
  [ "${MI_CLI_ASSUME_YES:-0}" != 1 ] || return 0
  can_prompt || return 1
  printf '  ? %s [s/N] ' "$1" >/dev/tty
  read -r answer </dev/tty || answer=""
  case "$answer" in [sSyY]*) return 0 ;; *) return 1 ;; esac
}
