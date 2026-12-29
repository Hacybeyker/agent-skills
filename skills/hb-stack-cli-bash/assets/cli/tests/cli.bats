#!/usr/bin/env bats
# Los nombres van en ASCII: con el Bash 3.2 de macOS, bats no encuentra algunos con tildes.
# Con ese mismo Bash, un [[ ]] que falla a mitad de un test no lo hace fallar, y un comando negado con ! no lo hace en
# ninguna versión: se usa [ ], grep o `run -1`, o se termina en `|| false`. meta.bats lo revisa.

load test_helper

setup() {
  setup_env
  CLI="$REPO_ROOT/bin/mi-cli"
  CONF="$HOME/.config/mi-cli/ejemplo.conf"
}

@test "la ayuda y la version terminan bien" {
  "$CLI" --help | grep -q "Uso: mi-cli"
  "$CLI" --version | grep -q "^mi-cli "
}

@test "sin subcomando o con una opcion desconocida sale con 2" {
  run -2 "$CLI"
  run -2 "$CLI" doctor --no-existe
  echo "$output" | grep -q "desconocido: --no-existe"
}

@test "se puede invocar por un enlace, tambien relativo y encadenado" {
  mkdir -p "$HOME/.local/bin"
  ln -s "$CLI" "$HOME/.local/bin/mi-cli"
  ln -s mi-cli "$HOME/.local/bin/otro"
  run -0 "$HOME/.local/bin/otro" doctor
}

@test "doctor no cambia nada" {
  before="$(snapshot)"
  run -0 "$CLI" doctor
  [ "$(snapshot)" = "$before" ]
}

@test "--dry-run no crea ni un archivo" {
  before="$(snapshot)"
  run -0 "$CLI" install --dry-run --yes
  echo "$output" | grep -q "se actualizar"
  [ "$(snapshot)" = "$before" ]
}

@test "install agrega lo que falta y la segunda vez no cambia nada" {
  run -0 "$CLI" install --yes
  grep -qx "saludo=hola" "$CONF"
  [ "$(find "$HOME/.local/state/mi-cli" -name '*.log' | wc -l)" -eq 1 ]
  before="$(snapshot)"
  run -0 "$CLI" install --yes
  [ "$(snapshot)" = "$before" ]
}

@test "conserva lo del usuario, respalda, y escribe a traves de su enlace" {
  mkdir -p "$HOME/dotfiles" "$(dirname "$CONF")"
  printf 'mio=1\nsaludo=hola' >"$HOME/dotfiles/ejemplo.conf"
  chmod 640 "$HOME/dotfiles/ejemplo.conf"
  ln -s "$HOME/dotfiles/ejemplo.conf" "$CONF"
  run -0 "$CLI" install --yes
  [ -L "$CONF" ]
  [ "$(cat "$HOME/dotfiles/ejemplo.conf")" = "$(printf 'mio=1\nsaludo=hola\ncolor=auto')" ]
  [ "$(mode_of "$HOME/dotfiles/ejemplo.conf")" = 640 ]
  [ "$(cat "$CONF".bak-*)" = "$(printf 'mio=1\nsaludo=hola')" ]
}

@test "sin terminal y sin --yes no cambia nada" {
  before="$(snapshot)"
  run -0 "$CLI" install
  echo "$output" | grep -q -- "--yes"
  [ "$(snapshot)" = "$before" ]
}

@test "si un modulo falla, lo dice y sale con 1" {
  [ "$(id -u)" -ne 0 ] || skip "root puede escribir en cualquier carpeta"
  mkdir -p "$HOME/.config"
  chmod 500 "$HOME/.config"
  run -1 "$CLI" install --yes
  chmod 700 "$HOME/.config"
  echo "$output" | grep -q "ejemplo"
}

@test "run_cmd en --dry-run solo muestra el comando, citado para la terminal" {
  # shellcheck source=lib/log.sh
  . "$REPO_ROOT/lib/log.sh"
  # shellcheck source=lib/run.sh
  . "$REPO_ROOT/lib/run.sh"
  MI_CLI_DRY_RUN=1 run -0 run_cmd touch "$HOME/it's & x"
  [ "$output" = "  [dry-run] touch '$HOME/it'\\''s & x'" ]
  [ ! -e "$HOME/it's & x" ]
  run -0 run_cmd touch "$HOME/it's & x"
  [ -e "$HOME/it's & x" ]
}

@test "los errores van a stderr" {
  "$CLI" --no-existe 2>/dev/null >"$TMP/out" || true
  [ ! -s "$TMP/out" ]
}
