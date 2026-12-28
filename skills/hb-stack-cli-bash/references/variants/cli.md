# Variante `cli`

Un comando que queda instalado, con subcomandos. Bash compatible con 3.2 y tests con `bats-core`. El código completo está en [assets/cli/](../../assets/cli/README.md): esto explica cómo crece.

## Opciones

Un bucle con `case`, sin `getopts` (no lee opciones largas) ni `getopt` (el de macOS tampoco):

```bash
main() {
  local command=""
  while [ $# -gt 0 ]; do
    case "$1" in
      doctor | install)
        [ -z "$command" ] || die_usage "Solo se admite un subcomando"
        command="$1"
        ;;
      --only)
        [ -n "${2:-}" ] || die_usage "--only necesita un módulo"
        ONLY="$2"
        shift
        ;;
      --dry-run) MI_CLI_DRY_RUN=1 ;;
      -y | --yes) MI_CLI_ASSUME_YES=1 ;;
      -h | --help) usage; exit 0 ;;
      -V | --version) printf 'mi-cli %s\n' "$(mi_cli_version)"; exit 0 ;;
      *) die_usage "Opción o subcomando desconocido: $1" ;;
    esac
    shift
  done
  if [ -z "$command" ]; then
    usage >&2
    exit 2
  fi
  "cmd_$command"
}
```

- Las opciones valen antes y después del subcomando.
- `--help` y `--version` responden sin comprobar requisitos: son lo primero que alguien corre cuando algo falla.
- `"cmd_$command"` es seguro porque `command` solo puede tener lo que dejó pasar el `case`.
- La versión sale del tag del clon (`git describe`), así que no hay un número más que subir.

## Agregar un módulo

`modules/jq.sh`, y `jq` en `MI_CLI_MODULES`, en el orden en que debe correr:

```bash
# shellcheck shell=bash
# jq, para leer JSON en la terminal.

jq_doctor() {
  section "jq"
  if command -v jq >/dev/null 2>&1; then
    ok "jq en $(display_path "$(command -v jq)")"
  else
    warn "Falta jq: corre mi-cli install"
  fi
}

jq_install() {
  section "jq"
  if command -v jq >/dev/null 2>&1; then
    ok "jq ya está"
    return 0
  fi
  if ! command -v brew >/dev/null 2>&1; then
    error "Falta Homebrew, con el que se instala jq"
    return 1
  fi
  run_cmd brew install jq </dev/null || return 1
  is_dry_run || ok "jq instalado"
}

jq_verify() { printf '  jq --version\n'; }
```

- **`doctor` y `install` detectan con la misma función** cuando la detección tiene más de una línea (`jq_state`, con los estados de [safe-changes.md](../safe-changes.md)). Si no, uno dice que falta y el otro que ya está.
- Cada comando que puede fallar lleva `|| return 1`: `set -e` no actúa ahí dentro ([portability.md](../portability.md)).
- En `--dry-run`, `run_cmd` devuelve `0` sin haber hecho nada: lo que sigue no puede suponer que el archivo existe.
- Su test: falta y se instala, ya está y no se llama a `brew`, `brew` falla y el resto sigue.

## Un paso del que dependen los demás

Si el gestor de paquetes no se pudo instalar, los módulos que lo usan van a fallar uno por uno con el mismo motivo. Ese paso corre antes y corta:

```bash
cmd_install() {
  base_install || die "Sin lo básico no se puede seguir: resuelve lo de arriba y vuelve a intentar"
  run_modules install
}
```

## Cuando crece

Cada cosa, cuando haya un caso real. [dev-setup](https://github.com/Hacybeyker/dev-setup) tiene todas:

| Necesidad | Solución |
| --- | --- |
| No todos quieren todo | Grupos opcionales: una función `<módulo>_group` dice a cuál pertenece, y el usuario los elige con `--with` o en su configuración |
| Recordar lo elegido | `~/.config/<cli>/config.env`, leído clave por clave y nunca con `source` |
| Muchos paquetes | Una lista del gestor (un `Brewfile`), y el módulo solo la recorre |
| El resumen no se lee | Agruparlo: instalado, ya estaba, omitido, falló |
| `update` | Actualiza **solo** lo que gestiona la herramienta. Un `brew upgrade` sin nombres actualiza todo lo del usuario |
| Proteger la rama en uso | Avisar si el clon tiene cambios antes de actualizarse a sí mismo |

## Su instalador

`install.sh` va por clon fijado a un tag ([distribution.md](../distribution.md)) y es autónomo: llega solo por la red, así que repite sus cuatro funciones de mensajes en vez de usar `lib/`. Es la única duplicación aceptada.

Si el CLI pasa a publicar releases, se cambia por el de la variante [`instalador`](instalador.md) y se mantienen los nombres de las variables.

## DoD

```bash
git ls-files -z '*.sh' '*.bash' '*.bats' 'bin/*' | xargs -0 shellcheck
bats tests
```

`git ls-files` no ve un archivo nuevo hasta que se agrega con `git add`.
