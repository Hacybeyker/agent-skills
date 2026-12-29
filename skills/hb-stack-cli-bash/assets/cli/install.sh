#!/usr/bin/env bash
# Instala mi-cli en macOS o Linux, sin sudo:
#
#   curl -fsSL https://raw.githubusercontent.com/usuario/mi-cli/v0.1.0/install.sh | bash
#
# Clona el repo en ~/.local/share/mi-cli, fijado a la versión de este instalador, y enlaza el comando en ~/.local/bin.
# Se puede correr dos veces: la segunda no cambia nada. Para actualizar, corre el comando de la versión nueva; para
# quitarlo, agrega `-s -- --uninstall`. Nunca pisa ni borra algo que no creó.
#
# Todo va dentro de funciones y la última línea llama a main: si la descarga se corta, no se ejecuta nada.
set -euo pipefail

say() { printf '%s\n' "$1"; }
ok() { printf '  ✔ %s\n' "$1"; }
info() { printf '  · %s\n' "$1"; }
warn() { printf '  ⚠ %s\n' "$1" >&2; }
fail() { printf '  ✖ %s\n' "$1" >&2; exit 1; }
# Uso incorrecto o entorno no soportado.
fail_env() { printf '  ✖ %s\n' "$1" >&2; exit 2; }

usage() {
  cat <<'USAGE'
Uso: install.sh [--dry-run] [--uninstall]
     curl -fsSL <url de install.sh> | bash -s -- [opciones]

  --dry-run      Muestra lo que haría, sin cambiar nada.
  --uninstall    Quita el comando y el clon, si no tienen trabajo tuyo.
  -h, --help     Muestra esta ayuda.

Variables:
  MI_CLI_REF        tag o rama que se instala (por defecto, la versión de este instalador)
  MI_CLI_DIR        carpeta del clon (por defecto, ~/.local/share/mi-cli)
  MI_CLI_BIN_DIR    carpeta del comando (por defecto, ~/.local/bin)
  MI_CLI_REPO_URL   repo que se clona (por defecto, el oficial)
USAGE
}

# run <comando> [args...]: lo corre, o solo lo muestra con --dry-run.
run() {
  if [ "$DRY_RUN" = 1 ]; then printf '  [dry-run] %s\n' "$*"; else "$@"; fi
}

check_environment() {
  case "$(uname -s)" in
    Darwin | Linux) ;;
    *) fail_env "Funciona en macOS y Linux; en $(uname -s) no está probado" ;;
  esac
  # En una Mac nueva, /usr/bin/git existe pero solo abre la ventana de las Command Line Tools.
  if [ "$(command -v git)" = /usr/bin/git ] && [ "$(uname -s)" = Darwin ] && ! xcode-select -p >/dev/null 2>&1; then
    fail_env "Falta git: instálalo con xcode-select --install y vuelve a intentar"
  fi
  command -v git >/dev/null || fail_env "Falta git: instálalo con el gestor de paquetes de tu sistema y vuelve a intentar"
}

# La carpeta es un clon de este proyecto (por HTTPS, por SSH o el de MI_CLI_REPO_URL).
is_our_clone() {
  [ -e "$DIR/.git" ] || return 1
  case "$(git -C "$DIR" remote get-url origin 2>/dev/null)" in
    "$REPO_URL" | *[/:]usuario/mi-cli | *[/:]usuario/mi-cli.git) return 0 ;;
    *) return 1 ;;
  esac
}

# El clon está como lo deja este instalador: en un tag, sin cambios. En otro caso, alguien trabaja en él.
is_untouched() {
  git -C "$DIR" describe --tags --exact-match HEAD >/dev/null 2>&1 &&
    ! git -C "$DIR" symbolic-ref -q HEAD >/dev/null &&
    [ -z "$(git -C "$DIR" status --porcelain)" ]
}

link_is_ours() { [ -L "$LINK" ] && [ "$(readlink "$LINK")" = "$DIR/bin/mi-cli" ]; }
# -e sigue los enlaces: uno roto solo se ve con -L.
exists() { [ -e "$1" ] || [ -L "$1" ]; }

cleanup() { [ -z "$WORK" ] || rm -rf "$WORK"; }

# Clona en una carpeta temporal del mismo disco y la mueve al final: si algo falla, no queda nada a medias. Sin
# `clone --branch`: con un tag anotado, algunas versiones de git avisan "is not a commit!" aunque todo salga bien.
clone_new() {
  local parent
  parent="$(dirname "$DIR")"
  say "Instalando mi-cli ($REF) en $DIR"
  if [ "$DRY_RUN" = 1 ]; then
    run git clone --no-checkout "$REPO_URL" "$DIR"
    run git -C "$DIR" checkout "$REF"
    return 0
  fi
  mkdir -p "$parent"
  WORK="$(mktemp -d "$parent/.mi-cli.XXXXXX")"
  git clone --quiet --no-checkout -- "$REPO_URL" "$WORK/clon" || fail "No se pudo clonar $REPO_URL: revisa tu conexión"
  git -C "$WORK/clon" -c advice.detachedHead=false checkout --quiet "$REF" -- || fail "No existe la versión $REF"
  [ ! -d "$DIR" ] || rmdir "$DIR"
  mv "$WORK/clon" "$DIR"
  ok "mi-cli $REF en $DIR"
}

# Pasa el clon a la versión pedida. Uno con trabajo (una rama, cambios) se usa tal cual.
update_clone() {
  local wanted
  wanted="$(git -C "$DIR" rev-parse -q --verify "refs/tags/$REF^{commit}" || true)"
  if ! is_untouched; then
    warn "$DIR está en una rama o tiene cambios: se usa tal cual, sin pasar a $REF"
  elif [ -n "$wanted" ] && [ "$wanted" = "$(git -C "$DIR" rev-parse HEAD)" ]; then
    ok "mi-cli $REF ya está en $DIR"
  else
    say "Pasando mi-cli a $REF"
    run git -C "$DIR" fetch --quiet --tags origin || fail "No se pudo consultar $REPO_URL: sigue la versión anterior"
    run git -C "$DIR" -c advice.detachedHead=false checkout --quiet "$REF" -- ||
      fail "No existe la versión $REF: sigue la anterior"
    [ "$DRY_RUN" = 1 ] || ok "mi-cli $REF en $DIR"
  fi
}

do_install() {
  local found
  if exists "$LINK" && ! link_is_ours; then
    fail "$LINK ya existe y no es de este instalador: no lo toco. Muévelo, o elige otra carpeta con MI_CLI_BIN_DIR"
  fi
  if is_our_clone; then
    update_clone
  elif exists "$DIR" && { [ -L "$DIR" ] || [ ! -d "$DIR" ] || [ -n "$(ls -A "$DIR")" ]; }; then
    fail "$DIR ya existe y no es un clon de mi-cli: no lo toco. Elige otra carpeta con MI_CLI_DIR"
  else
    clone_new
  fi
  if link_is_ours; then
    ok "$LINK ya apunta a mi-cli"
  else
    run mkdir -p "$BIN_DIR"
    run ln -s "$DIR/bin/mi-cli" "$LINK"
    [ "$DRY_RUN" = 1 ] || ok "$LINK → $DIR/bin/mi-cli"
  fi

  case ":$PATH:" in
    *":$BIN_DIR:"*) ;;
    *) info "$BIN_DIR no está en tu PATH. Agrega esta línea al archivo de arranque de tu shell (~/.zshrc o ~/.bashrc):"
      printf '      export PATH="%s:%s"\n' "$BIN_DIR" "\$PATH" ;;
  esac
  found="$(command -v mi-cli || true)"
  if [ -n "$found" ] && ! [ "$found" -ef "$LINK" ]; then
    warn "Tu terminal usa otra copia, que va antes en el PATH: $found"
  fi
  [ "$DRY_RUN" = 1 ] || say "Siguiente: mi-cli doctor"
}

# Quita solo lo propio. La configuración que creó mi-cli es de quien lo usa: se queda.
do_uninstall() {
  local config="$HOME/.config/mi-cli"
  case "${XDG_CONFIG_HOME:-}" in /*) config="$XDG_CONFIG_HOME/mi-cli" ;; esac
  if link_is_ours; then
    run rm -f "$LINK"
    [ "$DRY_RUN" = 1 ] || ok "Quité $LINK"
  elif exists "$LINK"; then
    warn "$LINK no es de este instalador: no lo toqué"
  fi
  if ! is_our_clone; then
    info "No hay un clon de mi-cli en $DIR"
  elif ! is_untouched; then
    warn "$DIR está en una rama o tiene cambios: no lo borré. Revísalo y bórralo a mano"
  else
    run rm -rf "${DIR:?}"
    [ "$DRY_RUN" = 1 ] || ok "Quité $DIR"
  fi
  if [ -d "$config" ]; then info "Tu configuración se queda en $config"; fi
}

main() {
  local action=install data_home="$HOME/.local/share"
  case "${XDG_DATA_HOME:-}" in /*) data_home="$XDG_DATA_HOME" ;; esac
  REF="${MI_CLI_REF:-v0.1.0}" # la versión publicada: sube junto con el README y el CHANGELOG
  REPO_URL="${MI_CLI_REPO_URL:-https://github.com/usuario/mi-cli.git}"
  DIR="${MI_CLI_DIR:-$data_home/mi-cli}"
  BIN_DIR="${MI_CLI_BIN_DIR:-$HOME/.local/bin}"
  DIR="${DIR%/}" BIN_DIR="${BIN_DIR%/}"
  LINK="$BIN_DIR/mi-cli"
  DRY_RUN=0
  WORK=""
  while [ $# -gt 0 ]; do
    case "$1" in
      --dry-run) DRY_RUN=1 ;;
      --uninstall) action=uninstall ;;
      -h | --help) usage; exit 0 ;;
      *) usage >&2; fail_env "Opción desconocida: $1" ;;
    esac
    shift
  done
  case "$DIR" in /*) ;; *) fail_env "MI_CLI_DIR debe ser una ruta absoluta: $DIR" ;; esac
  case "$BIN_DIR" in /*) ;; *) fail_env "MI_CLI_BIN_DIR debe ser una ruta absoluta: $BIN_DIR" ;; esac
  check_environment
  # git corta por HTTPS si en 60 segundos no llega casi nada, en vez de esperar para siempre.
  export GIT_HTTP_LOW_SPEED_LIMIT="${GIT_HTTP_LOW_SPEED_LIMIT:-1000}" GIT_HTTP_LOW_SPEED_TIME="${GIT_HTTP_LOW_SPEED_TIME:-60}"
  trap cleanup EXIT
  trap 'exit 130' INT TERM
  "do_$action"
}

main "$@"
