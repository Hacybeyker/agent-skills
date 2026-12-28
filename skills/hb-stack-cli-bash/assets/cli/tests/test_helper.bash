# shellcheck shell=bash
# Aísla cada test de la máquina: HOME temporal, PATH mínimo con comandos falsos que registran sus llamadas, git sin la
# configuración de nadie y sin preguntas.
bats_require_minimum_version 1.5.0

setup_env() {
  # shellcheck disable=SC2034 # la usan los .bats
  REPO_ROOT="$(cd "$BATS_TEST_DIRNAME/.." && pwd -P)"
  # La carpeta temporal, por su ruta física: en macOS, /tmp y /var son enlaces.
  TMP="$(cd "$BATS_TEST_TMPDIR" && pwd -P)"
  STUBS="$TMP/stubs"
  export HOME="$TMP/home" CALLS="$TMP/calls.log"
  mkdir -p "$STUBS" "$HOME"
  : >"$CALLS"
  export PATH="$STUBS:/usr/bin:/bin" NO_COLOR=1 MI_CLI_NONINTERACTIVE=1
  export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
  export GIT_AUTHOR_NAME=test GIT_AUTHOR_EMAIL=test@example.com GIT_COMMITTER_NAME=test GIT_COMMITTER_EMAIL=test@example.com
  unset XDG_CONFIG_HOME XDG_DATA_HOME XDG_STATE_HOME MI_CLI_DRY_RUN MI_CLI_ASSUME_YES MI_CLI_REF MI_CLI_DIR MI_CLI_BIN_DIR
  # Red de seguridad: ningún test descarga nada.
  make_stub curl <<'STUB'
printf 'curl %s\n' "$*" >>"$CALLS"
echo "curl: (6) Could not resolve host" >&2
exit 6
STUB
}

# make_stub <nombre>: crea un comando falso con el cuerpo que llega por stdin.
make_stub() {
  { printf '#!/bin/sh\n'; cat; } >"$STUBS/$1"
  chmod +x "$STUBS/$1"
  hash -r # Bash recuerda dónde encontró cada comando: sin esto puede seguir usando el anterior
}

# Qué hay en HOME, con el contenido de cada archivo: para comprobar que algo no cambió nada.
snapshot() {
  (cd "$HOME" && find . | LC_ALL=C sort && find . -type f -exec cksum {} + | LC_ALL=C sort)
}

mode_of() { stat -c %a "$1" 2>/dev/null || stat -f %Lp "$1"; }
