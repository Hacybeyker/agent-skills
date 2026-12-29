# Cambios seguros en la máquina del usuario

El orden es siempre el mismo: **detectar, mostrar, confirmar, respaldar, cambiar y comprobar.** La plantilla trae `run_cmd` y `confirm` ([run.sh](../assets/cli/lib/run.sh)) y `ensure_lines`, `backup_file` y `apply_file_change` ([fs.sh](../assets/cli/lib/fs.sh)).

## Un único punto de cambio

Todo lo que modifica la máquina pasa por `run_cmd`: en `--dry-run` lo muestra; si no, lo anota en el log y lo corre.

```bash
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
```

- **Una redirección se le escapa:** `run_cmd cat a >b` escribe `b` también en `--dry-run`, porque la redirección la hace el shell antes de llamar a la función. Va dentro de una función propia: `write_through() { cat "$1" >"$2"; }` y `run_cmd write_through a b`.
- **`run_cmd` anota sus argumentos:** un secreto nunca va ahí ([security.md](security.md)).
- Un test corre todo con `--dry-run` y compara `HOME` antes y después: es lo que prueba que nada se salta el punto único.

## Detectar antes de instalar

Algo puede estar aunque no lo haya puesto la herramienta. Se busca en todas las formas en que llega: el comando en el `PATH`, el gestor de paquetes, la app en `/Applications` y `~/Applications`, y el destino donde se instalaría.

| Estado | Cómo se reconoce | Qué se hace |
| --- | --- | --- |
| Falta | No aparece en ningún lado | Se instala |
| Propio | Está en el destino y coincide con la marca | Se actualiza si la versión fijada cambió |
| Ajeno | Está en el destino, sin marca o con otro SHA-256 | Se respeta y se avisa |
| Externo | Está en otra parte del `PATH` | Se usa ese y se dice |

**La marca** es un archivo en `~/.local/share/<cli>/` con la versión y el SHA-256 del binario instalado. Si el SHA-256 del binario no es el de la marca, alguien lo cambió: ya no es propio. Se escribe **primero el binario y después la marca**: si algo falla en medio, nunca queda una marca de algo que no está.

## Archivos del usuario

1. Se calcula el contenido nuevo en un temporal, agregando **solo lo que falta**. Si el archivo no termina en un salto de línea (`[ -n "$(tail -c 1 "$f")" ]`), se agrega antes: si no, lo nuevo queda pegado a la última línea y se pierden las dos.
2. Si es igual al actual, se dice "ya está al día" y se termina.
3. Se muestra el diff.
4. Se pide confirmación. En `--dry-run`, se termina aquí.
5. Se respalda al lado (`<archivo>.bak-<fecha>`), sin pisar otro respaldo del mismo segundo.
6. Se escribe **a través del enlace**, porque hay quien enlaza sus dotfiles, y sin cambiar los permisos.

Comprobado en macOS 27, Debian y Alpine, con un destino que es un enlace:

| Comando | Qué hace con el enlace |
| --- | --- |
| `cat nuevo >destino` | Escribe en el archivo real, en los tres |
| `cp nuevo destino` | Escribe en el archivo real en macOS y Debian; en Alpine **reemplaza el enlace** |
| `mv nuevo destino`, `install nuevo destino` | Reemplazan el enlace, en los tres |

Por eso la plantilla usa `cat`. No es atómico: si se corta, el respaldo tiene lo anterior.

### El archivo de arranque del shell

Se edita solo si el usuario lo acepta y siempre en **un único bloque marcado**, para poder actualizarlo y quitarlo:

```
# >>> mi-cli >>>
export PATH="$HOME/.local/bin:$PATH"
# <<< mi-cli <<<
```

- Si las marcas están incompletas o repetidas, la herramienta se niega y pide corregirlo a mano: adivinar borraría líneas ajenas. [`ensure_block`](https://github.com/Hacybeyker/dev-setup/blob/main/lib/fs.sh) lo implementa.
- En zsh es `${ZDOTDIR:-$HOME}/.zshrc`, que [leen las terminales interactivas](https://zsh.sourceforge.io/Doc/Release/Files.html). En Bash, una terminal interactiva lee `~/.bashrc`, pero una de login, como las que abre Terminal en macOS, lee [solo el primero que exista](https://www.gnu.org/software/bash/manual/html_node/Bash-Startup-Files.html) de `~/.bash_profile`, `~/.bash_login` y `~/.profile`.
- **Nunca crees `~/.bash_profile` si ya hay un `~/.bash_login` o un `~/.profile`:** Bash dejaría de leer el del usuario y se perderían sus variables. El bloque va en el que ya existe; `~/.profile` también lo lee `sh`, así que ahí va en POSIX.
- Lo más simple es no editarlo: mostrar la línea y que la agregue el usuario. Es lo que hace la plantilla.

### La configuración propia nunca se ejecuta

`source config.env` corre cualquier cosa que haya dentro. Se leen líneas `CLAVE=valor` conocidas y validadas, y lo demás se ignora con un aviso:

```bash
config_load() {
  local line key value
  [ -f "$1" ] || return 0
  while IFS= read -r line || [ -n "$line" ]; do
    case "$line" in '' | '#'*) continue ;; esac
    key="${line%%=*}" value="${line#*=}"
    case "$key=$value" in
      MI_CLI_EDITOR=vim | MI_CLI_EDITOR=nano | MI_CLI_AVISOS=[01]) printf -v "$key" '%s' "$value" ;;
      *) warn "config: línea ignorada: $line" ;;
    esac
  done <"$1"
}
```

Va en `${XDG_CONFIG_HOME:-$HOME/.config}/<cli>/`; una ruta relativa en una variable XDG [no es válida y se ignora](https://specifications.freedesktop.org/basedir/latest/).

## Confirmaciones

- Se leen de `/dev/tty`, porque con `curl … | bash` stdin es el script.
- **Sin terminal se rechazan** y se dice cómo aceptarlas (`--yes`). Un cambio que nadie aceptó no se hace.
- La respuesta por defecto es la que no cambia nada.
- A un comando hijo que se cae o se cuelga con esa entrada se le pasa `</dev/null`.

## Si algo falla a medias

- Lo que se arma en varios pasos va en una carpeta temporal **del mismo disco que el destino** y se mueve al final: un `mv` dentro del mismo disco es un solo paso.
- `trap cleanup EXIT` borra el temporal, también con un error o Ctrl-C.
- La carpeta de destino queda como estaba: si no existía, no aparece vacía.
- El mensaje dice si se puede reintentar tal cual.

## Instaladores externos

El instalador oficial de otra herramienta puede tocar `~/.zshrc` sin avisar. Se comparan los checksums de los archivos de arranque antes y después, y se dice cuál cambió. Cómo descargarlo y correrlo, en [distribution.md](distribution.md).

## CLI que genera archivos en un proyecto

Escribe en un repo, no en la configuración de una persona, y las reglas de los enlaces **se invierten**:

- **Se niega a escribir a través de un enlace.** En un repo ajeno, un enlace puede llevar la escritura fuera de la carpeta. Se comprueban el archivo y cada carpeta intermedia.
- **Confirma antes de sobrescribir** y, sin terminal, no sobrescribe.
- Una función por archivo generado (`gen_editorconfig`, `gen_ci`) y una lista de los que se generan: así se prueban por separado.
- El delimitador del heredoc decide quién expande. Lo que se copia literal va siempre con comillas:

```bash
gen_script() {
  cat <<'PLANTILLA'
echo "$HOME" # literal: lo expande quien corra el archivo generado
PLANTILLA
}
gen_header() {
  cat <<PLANTILLA
# Proyecto: $project_name
PLANTILLA
}
```

- Si un archivo necesita las dos cosas, se parte en dos heredocs. Escapar cada `$` de uno largo termina en un `$` olvidado.
- Un test genera todo en una carpeta temporal y revisa el resultado con su herramienta (`bash -n`, un validador de YAML).
