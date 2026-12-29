#!/usr/bin/env bats

load test_helper

setup() {
  setup_env
  INSTALLER="$REPO_ROOT/install.sh"
  DIR="$HOME/.local/share/mi-cli"
  LINK="$HOME/.local/bin/mi-cli"
  # Un origen de mentira con los archivos de este proyecto y dos versiones: la del instalador y una nueva.
  VERSION="$(sed -n 's/.*{MI_CLI_REF:-\(v[^}]*\)}.*/\1/p' "$INSTALLER")"
  export MI_CLI_REPO_URL="$TMP/origen/usuario/mi-cli"
  mkdir -p "$MI_CLI_REPO_URL"
  cp -R "$REPO_ROOT/bin" "$REPO_ROOT/lib" "$REPO_ROOT/modules" "$REPO_ROOT/data" "$MI_CLI_REPO_URL"
  git -C "$MI_CLI_REPO_URL" init --quiet
  git -C "$MI_CLI_REPO_URL" add -A
  git -C "$MI_CLI_REPO_URL" commit --quiet -m uno
  git -C "$MI_CLI_REPO_URL" tag -a "$VERSION" -m "$VERSION"
  git -C "$MI_CLI_REPO_URL" commit --quiet --allow-empty -m dos
  git -C "$MI_CLI_REPO_URL" tag -a v99.0.0 -m v99.0.0
}

@test "instala, el comando responde y la segunda vez no cambia nada" {
  run -0 "$INSTALLER"
  echo "$output" | grep -q "no .*en tu PATH"
  [ "$("$LINK" --version)" = "mi-cli $VERSION" ]
  before="$(snapshot)"
  run -0 "$INSTALLER"
  [ "$(snapshot)" = "$before" ]
}

@test "se instala por un pipe, como curl | bash" {
  # shellcheck disable=SC2016 # $1 es del bash -c
  run -0 bash -c 'cat "$1" | bash' _ "$INSTALLER"
  [ "$("$LINK" --version)" = "mi-cli $VERSION" ]
}

@test "git no espera para siempre a un servidor que no responde" {
  GIT="$(command -v git)"
  export GIT
  make_stub git <<'STUB'
case " $* " in *" clone "* | *" fetch "*) printf 'limite=%s\n' "${GIT_HTTP_LOW_SPEED_TIME:-ninguno}" >>"$CALLS" ;; esac
exec "$GIT" "$@"
STUB
  run -0 "$INSTALLER"
  MI_CLI_REF=v99.0.0 run -0 "$INSTALLER"
  [ "$(grep -c '^limite=60$' "$CALLS")" -eq 2 ]
}

@test "una descarga cortada no ejecuta nada" {
  before="$(snapshot)"
  for bytes in 500 3000 "$(($(wc -c <"$INSTALLER") - 12))"; do
    head -c "$bytes" "$INSTALLER" | bash >/dev/null 2>&1 || true
    [ "$(snapshot)" = "$before" ]
  done
}

@test "--dry-run no crea nada" {
  before="$(snapshot)"
  run -0 "$INSTALLER" --dry-run
  echo "$output" | grep -q "git clone"
  [ "$(snapshot)" = "$before" ]
}

@test "una opcion desconocida sale con 2" {
  run -2 "$INSTALLER" --no-existe
}

@test "pasa a otra version, y una que no existe deja la anterior" {
  run -0 "$INSTALLER"
  MI_CLI_REF=v99.0.0 run -0 "$INSTALLER"
  [ "$("$LINK" --version)" = "mi-cli v99.0.0" ]
  MI_CLI_REF=v100.0.0 run -1 "$INSTALLER"
  [ "$("$LINK" --version)" = "mi-cli v99.0.0" ]
}

@test "si la version no existe o no hay conexion, no deja nada a medias" {
  MI_CLI_REF=v100.0.0 run -1 "$INSTALLER"
  MI_CLI_REPO_URL="$TMP/no-existe" run -1 "$INSTALLER"
  [ -z "$(find "$HOME" -name '*mi-cli*')" ]
}

@test "lo ajeno queda intacto: un archivo, un enlace roto y una carpeta" {
  mkdir -p "$(dirname "$LINK")"
  echo mio >"$LINK"
  before="$(snapshot)"
  run -1 "$INSTALLER"
  run -0 "$INSTALLER" --uninstall
  [ "$(snapshot)" = "$before" ]
  rm "$LINK"
  ln -s /no/existe "$LINK"
  run -1 "$INSTALLER"
  [ ! -e "$DIR" ]
  run -0 "$INSTALLER" --uninstall
  [ "$(readlink "$LINK")" = /no/existe ]
  rm "$LINK"
  mkdir -p "$DIR"
  echo mio >"$DIR/notas.txt"
  run -1 "$INSTALLER"
  run -0 "$INSTALLER" --uninstall
  [ "$(cat "$DIR/notas.txt")" = mio ]
}

@test "--uninstall quita lo suyo y conserva la configuracion" {
  run -0 "$INSTALLER"
  run -0 "$LINK" install --yes
  run -0 "$INSTALLER" --uninstall
  echo "$output" | grep -q "se queda en $HOME/.config/mi-cli"
  [ ! -e "$DIR" ]
  [ ! -L "$LINK" ]
  [ -f "$HOME/.config/mi-cli/ejemplo.conf" ]
  run -0 "$INSTALLER" --uninstall
}

@test "un clon con trabajo no se cambia ni se borra" {
  run -0 "$INSTALLER"
  echo "# trabajo" >>"$DIR/lib/log.sh"
  MI_CLI_REF=v99.0.0 run -0 "$INSTALLER"
  [ "$(git -C "$DIR" describe --tags)" = "$VERSION" ]
  run -0 "$INSTALLER" --uninstall
  grep -q "# trabajo" "$DIR/lib/log.sh"
}

@test "avisa si otra copia va antes en el PATH" {
  make_stub mi-cli <<<'exit 0'
  run -0 "$INSTALLER"
  echo "$output" | grep -q "otra copia.*$STUBS/mi-cli"
}
