#!/bin/sh
# Instala mi-cli en macOS o Linux, sin sudo:
#
#   curl -fsSL https://raw.githubusercontent.com/usuario/mi-cli/HEAD/install.sh | sh
#
# Baja el release de GitHub, verifica su SHA-256 y lo deja en ~/.local/share/mi-cli/versions/<versión>, con el enlace
# `current` en la versión activa y el comando en ~/.local/bin. Correrlo otra vez actualiza; la versión anterior se
# conserva para volver a ella. Nunca pisa ni borra algo que no creó, y no edita tus archivos de arranque.
#
# El release vX.Y.Z publica mi-cli-X.Y.Z.tar.gz, con la carpeta mi-cli-X.Y.Z/bin/mi-cli dentro, y su .sha256.
#
# Es POSIX sh: corre igual con dash, con el de Alpine y con el Bash 3.2 de macOS. Todo va en funciones y la última línea
# llama a main: si la descarga de este script se corta, no se ejecuta nada.
set -eu

REPO="usuario/mi-cli"
RELEASES="https://github.com/$REPO/releases"

# POSIX sh no tiene variables locales: las de cada función llevan su prefijo.
work=""

say() { printf '%s\n' "$1"; }
ok() { printf '  ✔ %s\n' "$1"; }
info() { printf '  · %s\n' "$1"; }
warn() { printf '  ⚠ %s\n' "$1" >&2; }
fail() { printf '  ✖ %s\n' "$1" >&2; exit 1; }
# Uso incorrecto o entorno no soportado.
fail_env() { printf '  ✖ %s\n' "$1" >&2; exit 2; }

usage() {
  cat <<EOF_USAGE
Uso: install.sh [--uninstall | --help]
     curl -fsSL <url de install.sh> | sh -s -- [opción]

  --uninstall    Quita el comando y las versiones que instaló este script.
  -h, --help     Muestra esta ayuda.

Variables:
  MI_CLI_VERSION   versión que se instala, por ejemplo 0.2.0 (por defecto, la última publicada)
  MI_CLI_HOME      carpeta de las versiones (por defecto, ~/.local/share/mi-cli)
  MI_CLI_BIN_DIR   carpeta del comando (por defecto, ~/.local/bin)
  MI_CLI_ARCHIVE   instala ese .tar.gz, con su .sha256 al lado, sin usar la red
EOF_USAGE
}

has() { command -v "$1" >/dev/null 2>&1; }
# -e sigue los enlaces: uno roto solo se ve con -L.
exists() { [ -e "$1" ] || [ -L "$1" ]; }
valid_version() { printf '%s\n' "$1" | grep -Eq '^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.]+)?$'; }

check_environment() {
  case "$(uname -s)" in
    Darwin | Linux) ;;
    *) fail_env "Funciona en macOS y Linux; en $(uname -s) no está probado" ;;
  esac
  has tar || fail_env "Falta tar: instálalo con el gestor de paquetes de tu sistema"
  has sha256sum || has shasum || fail_env "Falta sha256sum o shasum, para verificar la descarga"
}

sha256_of() {
  if has sha256sum; then sha256sum "$1"; else shasum -a 256 "$1"; fi | awk '{ print tolower($1) }'
}

# fetch <args de curl>: solo HTTPS, también en las redirecciones, y hasta tres intentos si falla la conexión. Con límites:
# 15 segundos para conectar y 30 sin que llegue casi nada; sin ellos, curl espera para siempre a un servidor que deja de
# responder. No usa --retry: con él, el curl 8.14.1 de macOS sale con 0 aunque la descarga falle (corregido en la 8.15.0).
fetch() {
  for fetch_wait in 1 2 0; do
    fetch_status=0
    curl --proto '=https' --tlsv1.2 --connect-timeout 15 --speed-limit 1024 --speed-time 30 -fsSL "$@" || fetch_status=$?
    # 22: el servidor respondió con un error, por ejemplo un 404. Insistir no sirve.
    case "$fetch_status" in 0 | 22) break ;; esac
    sleep "$fetch_wait"
  done
  return "$fetch_status"
}

# La última versión, por la redirección de releases/latest: sin la API de GitHub ni su límite de consultas.
latest_version() {
  latest_url=$(fetch -I -o /dev/null -w '%{url_effective}' "$RELEASES/latest") ||
    fail "No se pudo saber la última versión en $RELEASES: revisa tu conexión y que haya un release, o indica MI_CLI_VERSION"
  case "$latest_url" in
    */releases/tag/v*) printf '%s' "${latest_url##*/releases/tag/v}" ;;
    *) fail "No hay un release publicado en $RELEASES" ;;
  esac
}

# download <url> <archivo>
download() {
  fetch -o "$2" "$1" || fail "No se pudo descargar $1: revisa tu conexión y que esa versión exista"
}

# Compara el SHA-256 de $1 con el de su .sha256 (formato `hash  nombre`). Detecta una descarga dañada; si el origen está
# comprometido, el .sha256 también: para eso está la attestation del release.
verify() {
  verify_expected=$(awk 'NR == 1 { print tolower($1) }' "$1.sha256")
  verify_actual=$(sha256_of "$1")
  if [ -z "$verify_expected" ] || [ "$verify_expected" != "$verify_actual" ]; then
    fail "El SHA-256 de $(basename "$1") no es el publicado: no instalé nada"
  fi
}

link_is_ours() { [ -L "$link" ] && [ "$(readlink "$link")" = "$home_dir/current/bin/mi-cli" ]; }
current_is_ours() { case "$(readlink "$home_dir/current" 2>/dev/null)" in versions/*) return 0 ;; *) return 1 ;; esac; }

# Si algo falla, todo queda como estaba: rmdir solo borra carpetas vacías.
cleanup() {
  [ -n "$work" ] || return 0
  rm -rf "$work"
  rmdir "$home_dir/versions" "$home_dir" 2>/dev/null || true
}

do_install() {
  if exists "$link" && ! link_is_ours; then
    fail "$link ya existe y no es de este instalador: no lo toco. Muévelo, o elige otra carpeta con MI_CLI_BIN_DIR"
  fi
  if exists "$home_dir/current" && ! current_is_ours; then
    fail "$home_dir/current ya existe y no es de este instalador: no lo toco. Elige otra carpeta con MI_CLI_HOME"
  fi

  if [ -n "${MI_CLI_ARCHIVE:-}" ]; then
    [ -f "$MI_CLI_ARCHIVE" ] || fail_env "No existe MI_CLI_ARCHIVE: $MI_CLI_ARCHIVE"
    [ -f "$MI_CLI_ARCHIVE.sha256" ] || fail_env "Falta $MI_CLI_ARCHIVE.sha256: sin él no se puede verificar"
    version=$(basename "$MI_CLI_ARCHIVE" .tar.gz)
    version=${version#mi-cli-}
  else
    has curl || fail_env "Falta curl: instálalo con el gestor de paquetes de tu sistema"
    version=${MI_CLI_VERSION:-$(latest_version)}
    version=${version#v}
  fi
  valid_version "$version" || fail_env "Versión inválida: $version (se espera algo como 0.2.0)"

  if [ -x "$home_dir/versions/$version/bin/mi-cli" ]; then
    ok "mi-cli $version ya está en $home_dir/versions/$version"
  else
    # Lo temporal va dentro del destino: así el `mv` final es en el mismo disco.
    mkdir -p "$home_dir/versions"
    work=$(mktemp -d "$home_dir/.install.XXXXXX")
    if [ -n "${MI_CLI_ARCHIVE:-}" ]; then
      archive=$MI_CLI_ARCHIVE
    else
      say "Descargando mi-cli $version de github.com/$REPO"
      archive="$work/mi-cli-$version.tar.gz"
      download "$RELEASES/download/v$version/mi-cli-$version.tar.gz.sha256" "$archive.sha256"
      download "$RELEASES/download/v$version/mi-cli-$version.tar.gz" "$archive"
    fi
    verify "$archive"
    tar -xzf "$archive" -C "$work" || fail "No se pudo descomprimir $(basename "$archive")"
    [ -x "$work/mi-cli-$version/bin/mi-cli" ] || fail "$(basename "$archive") no trae mi-cli-$version/bin/mi-cli"
    exists "$home_dir/versions/$version" && fail "$home_dir/versions/$version existe, pero está incompleta: revísala y bórrala"
    mv "$work/mi-cli-$version" "$home_dir/versions/$version"
    ok "mi-cli $version en $home_dir/versions/$version"
  fi
  activate
  path_notes
  say "Siguiente: mi-cli --help"
}

# Apunta `current` a la versión, crea el comando y deja solo esa versión y la anterior.
activate() {
  previous=$(readlink "$home_dir/current" 2>/dev/null || true)
  if [ "$previous" != "versions/$version" ]; then
    # Relativo: sigue valiendo si se mueve la carpeta. -n: reemplaza el enlace en vez de crear otro dentro de su destino.
    ln -sfn "versions/$version" "$home_dir/current"
    for old in "$home_dir"/versions/*; do
      case "$old" in "$home_dir/versions/$version" | "$home_dir/$previous") continue ;; esac
      if is_our_version "$old"; then rm -rf "$old"; fi
    done
  fi
  if link_is_ours; then return 0; fi
  mkdir -p "$bin_dir"
  ln -s "$home_dir/current/bin/mi-cli" "$link"
  ok "$link → $home_dir/current/bin/mi-cli"
}

# Una carpeta con nombre de versión y nuestro comando dentro: lo demás que haya en versions/ no se toca.
is_our_version() { valid_version "$(basename "$1")" && [ ! -L "$1" ] && [ -f "$1/bin/mi-cli" ]; }

path_notes() {
  notes_first=$(command -v mi-cli || true)
  case ":$PATH:" in
    *":$bin_dir:"*)
      # El primero del PATH es el que corre la terminal.
      if [ -n "$notes_first" ] && [ "$notes_first" != "$link" ]; then
        warn "Tu terminal usa otra copia, que va antes en el PATH: $notes_first"
      fi ;;
    *)
      info "$bin_dir no está en tu PATH. Agrega esta línea al archivo de arranque de tu shell (~/.zshrc o ~/.bashrc):"
      printf '      export PATH="%s:%s"\n' "$bin_dir" "\$PATH" ;;
  esac
}

do_uninstall() {
  if link_is_ours; then
    rm -f "$link"
    ok "Quité $link"
  elif exists "$link"; then
    warn "$link no es de este instalador: no lo toqué"
  fi
  if ! current_is_ours; then
    info "No hay nada instalado en $home_dir"
    return 0
  fi
  rm -f "$home_dir/current"
  for old in "$home_dir"/versions/*; do
    if is_our_version "$old"; then rm -rf "$old"; fi
  done
  # rmdir solo borra carpetas vacías: si hay algo tuyo, se queda.
  rmdir "$home_dir/versions" "$home_dir" 2>/dev/null || true
  if exists "$home_dir"; then info "Quedó $home_dir, con archivos que no son de este instalador"; else ok "Quité $home_dir"; fi
}

main() {
  action=do_install
  case "${1:-}" in
    "") ;;
    --uninstall) action=do_uninstall ;;
    -h | --help) usage; exit 0 ;;
    *) usage >&2; fail_env "Opción desconocida: $1" ;;
  esac
  data_home="$HOME/.local/share"
  case "${XDG_DATA_HOME:-}" in /*) data_home=$XDG_DATA_HOME ;; esac
  home_dir=${MI_CLI_HOME:-$data_home/mi-cli}
  bin_dir=${MI_CLI_BIN_DIR:-$HOME/.local/bin}
  home_dir=${home_dir%/} bin_dir=${bin_dir%/}
  link=$bin_dir/mi-cli
  case "$home_dir" in /*) ;; *) fail_env "MI_CLI_HOME debe ser una ruta absoluta: $home_dir" ;; esac
  case "$bin_dir" in /*) ;; *) fail_env "MI_CLI_BIN_DIR debe ser una ruta absoluta: $bin_dir" ;; esac
  check_environment
  trap cleanup EXIT
  trap 'exit 130' INT TERM
  "$action"
}

main "$@"
