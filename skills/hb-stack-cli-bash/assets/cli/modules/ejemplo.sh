# shellcheck shell=bash
# Módulo de ejemplo: asegura unas líneas en un archivo de configuración. Cópialo para el primero de verdad y bórralo.

ejemplo_file() {
  case "${XDG_CONFIG_HOME:-}" in
    /*) printf '%s/mi-cli/ejemplo.conf' "$XDG_CONFIG_HOME" ;;
    *) printf '%s/.config/mi-cli/ejemplo.conf' "$HOME" ;;
  esac
}
ejemplo_data() { printf '%s/data/ejemplo.txt' "$MI_CLI_ROOT"; }

ejemplo_doctor() {
  local missing
  section "Ejemplo"
  missing="$(missing_lines "$(ejemplo_file)" "$(ejemplo_data)")"
  if [ -z "$missing" ]; then
    ok "$(display_path "$(ejemplo_file)") está al día"
  else
    warn "A $(display_path "$(ejemplo_file)") le faltan líneas: corre mi-cli install"
  fi
}

ejemplo_install() {
  section "Ejemplo"
  ensure_lines "$(ejemplo_file)" "$(ejemplo_data)"
}

ejemplo_verify() { printf '  cat %s\n' "$(display_path "$(ejemplo_file)")"; }
