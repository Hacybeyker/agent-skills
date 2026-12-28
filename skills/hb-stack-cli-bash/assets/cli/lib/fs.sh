# shellcheck shell=bash
# Cambios seguros en archivos del usuario: solo lo que falta, con diff, confirmación y respaldo.

new_temp_file() { mktemp "${TMPDIR:-/tmp}/mi-cli.XXXXXX"; }

# La ruta con ~ en vez de la carpeta personal, para mostrarla.
display_path() {
  case "$1" in "$HOME"/*) printf '%s/%s' '~' "${1#"$HOME"/}" ;; *) printf '%s' "$1" ;; esac
}

# Las líneas útiles de una lista de data/: sin líneas vacías ni comentarios (un # al inicio o después de un espacio).
list_entries() { sed -e 's/^#.*$//' -e 's/[[:space:]][[:space:]]*#.*$//' -e '/^[[:space:]]*$/d' "$1"; }

# missing_lines <archivo> <lista>: las líneas de la lista que el archivo no tiene.
missing_lines() {
  local line
  while IFS= read -r line <&3; do
    grep -qsxF -- "$line" "$1" || printf '%s\n' "$line"
  done 3< <(list_entries "$2")
}

# ensure_lines <archivo> <lista>: agrega al final las que faltan, sin tocar las demás.
ensure_lines() {
  local file="$1" missing new
  missing="$(missing_lines "$file" "$2")"
  if [ -z "$missing" ]; then
    ok "$(display_path "$file") ya está al día"
    return 0
  fi
  new="$(new_temp_file)" || return 1
  if [ -s "$file" ]; then
    cat "$file" >"$new" || return 1
    [ -z "$(tail -c 1 "$file")" ] || printf '\n' >>"$new"
  fi
  printf '%s\n' "$missing" >>"$new"
  apply_file_change "$file" "$new"
}

# backup_file <archivo>: lo copia al lado, sin pisar otro respaldo del mismo segundo.
backup_file() {
  local base dest n=1
  [ -e "$1" ] || return 0
  base="$1.bak-$(date +%Y%m%d-%H%M%S)"
  dest="$base"
  while [ -e "$dest" ]; do
    dest="$base-$n"
    n=$((n + 1))
  done
  run_cmd cp -p "$1" "$dest" || return 1
  info "Respaldo: $(display_path "$dest")"
}

# Escribe a través de un enlace (hay quien enlaza sus dotfiles) y conserva los permisos. `mv` reemplazaría el enlace, y el
# `cp` de Alpine también.
write_through() { cat "$1" >"$2"; }

# apply_file_change <archivo> <nuevo>: muestra el diff, pide confirmación, respalda y escribe. Siempre borra <nuevo>.
apply_file_change() {
  local file="$1" new="$2" current=/dev/null status=0
  [ ! -e "$file" ] || current="$file"
  info "Cambios en $(display_path "$file"):"
  diff -u -L "actual" -L "nuevo" "$current" "$new" || true
  if is_dry_run; then
    printf '  [dry-run] se actualizaría %s\n' "$(display_path "$file")"
  elif ! confirm "¿Aplicar este cambio en $(display_path "$file")?"; then
    if can_prompt; then
      info "Sin cambios en $(display_path "$file")"
    else
      warn "Sin cambios en $(display_path "$file"): acéptalo en una terminal o con --yes"
    fi
  elif run_cmd mkdir -p "$(dirname "$file")" && backup_file "$file" && run_cmd write_through "$new" "$file"; then
    ok "$(display_path "$file") actualizado"
  else
    error "No se pudo escribir $(display_path "$file")"
    status=1
  fi
  rm -f "$new"
  return "$status"
}
