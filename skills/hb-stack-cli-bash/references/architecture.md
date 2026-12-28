# Arquitectura

El código completo está en la plantilla ([assets/cli/](../assets/cli/bin/mi-cli)). Aquí va el porqué y lo que la plantilla no trae por ser mínima.

## ¿Shell u otro lenguaje?

La [guía de Google](https://google.github.io/styleguide/shellguide.html) recomienda pasar a un lenguaje estructurado cuando un script supera las 100 líneas o su flujo de control no es directo. El tamaño solo no decide; decide el trabajo:

| Shell | Otro lenguaje |
| --- | --- |
| Llama a otros comandos (`brew`, `git`, `curl`) y revisa cómo salieron | Transforma datos, hace cálculos o maneja JSON anidado |
| Tiene que correr en una máquina recién instalada, sin nada más | Puede exigir un runtime o publicar un binario |
| Su estado es lo que hay en el disco | Guarda estado propio o necesita estructuras y concurrencia |

[dev-setup](https://github.com/Hacybeyker/dev-setup) pasa de las 3000 líneas y sigue en Bash porque prepara una Mac nueva, donde todavía no hay otra cosa. Lo sostienen los módulos, las listas de datos y sus tests; sin eso, a ese tamaño ya habría que cambiar.

## Estructura de la variante `cli`

- **`bin/<cli>`** es ejecutable, no lleva extensión y solo lee opciones, carga `lib/` y `modules/`, y reparte.
- **`lib/*.sh`** no es ejecutable y empieza con `# shellcheck shell=bash`. No hace nada al cargarse, salvo definir funciones y constantes.
- **`modules/<área>.sh`** conoce una herramienta o un área. Si dos módulos necesitan lo mismo, eso va a `lib/`.
- **`.shellcheckrc`** con `external-sources=true` y `source-path=SCRIPTDIR/..` deja que ShellCheck siga los `source` ([directivas](https://github.com/koalaman/shellcheck/wiki/Directive)).

La raíz se resuelve aunque el comando se invoque por un enlace, con un bucle de `readlink`: `readlink -f` [no existe en macOS anteriores a 12.3](https://scriptingosx.com/2022/03/some-cli-updates-in-macos-monterey/) ni en POSIX.

```bash
resolve_root() {
  local source="${BASH_SOURCE[0]}" dir
  while [ -L "$source" ]; do
    dir="$(cd -P "$(dirname "$source")" && pwd)"
    source="$(readlink "$source")"
    case "$source" in /*) ;; *) source="$dir/$source" ;; esac
  done
  cd -P "$(dirname "$source")/.." && pwd
}
```

## Flujo de un comando

1. `main` lee las opciones. Una desconocida, o ningún subcomando, sale con `2`.
2. `cmd_<subcomando>` llama a `run_modules <acción>`.
3. `run_modules` corre `<módulo>_<acción>` en los módulos que la definen, en orden.
4. El cierre dice qué pasó, cómo verificarlo y qué le toca al usuario. Sale con `1` si algo falló.

Las funciones por convención se descubren con `declare -F`: un módulo define solo las que necesita.

| Función | Qué hace |
| --- | --- |
| `<módulo>_doctor` | Dice qué hay y qué falta. Solo lee |
| `<módulo>_install` | Instala o configura lo que falta |
| `<módulo>_update` | Actualiza lo que gestiona la herramienta, y nada más |
| `<módulo>_verify` | Imprime los comandos para comprobar el resultado |
| `<módulo>_next_steps` | Anota lo que solo puede hacer el usuario (un login, abrir otra terminal) |

**Un paso que falla se anota con su motivo y no detiene a los demás**, salvo que sea la base de todo (sin el gestor de paquetes no se puede seguir). El precio: al llamar a la función con `||`, `set -e` queda sin efecto **dentro** de ella ([portability.md](portability.md)). Por eso, en un módulo, cada comando que puede fallar lleva su `|| return 1`.

```bash
run_modules() {
  local action="$1" module
  for module in $MI_CLI_MODULES; do
    declare -F "${module}_${action}" >/dev/null || continue
    "${module}_${action}" || FAILED_MODULES="$FAILED_MODULES $module"
  done
}
```

## `doctor` solo lee, de verdad

- No crea archivos: tampoco un log, una caché ni una carpeta de configuración.
- No exige red. Si consulta una versión nueva, lleva un límite de tiempo y calla sin conexión.
- Usa `git --no-optional-locks`: un `git status` normal [puede refrescar el índice](https://git-scm.com/docs/git), y eso es escribir.
- No ejecuta un binario que se descarga en su primer uso (los envoltorios tipo `gradlew`). Mira si está, no lo corre.
- Un test compara todo lo que hay en `HOME` antes y después.

## Datos separados del código

Paquetes, versiones, URLs y SHA-256 van en listas de texto en `data/`: una línea por elemento, columnas separadas por espacios y `#` para comentar. Agregar algo es editar la lista, y el diff del PR se entiende solo.

```bash
# data/binarios.txt: <arquitectura> <versión> <url> <sha256>
while read -r arch version url sha <&3; do
  [ "$arch" = "$(uname -m)" ] || continue
  install_binary "$version" "$url" "$sha" || return 1
done 3< <(list_entries "$MI_CLI_ROOT/data/binarios.txt")
```

El descriptor 3 evita que un comando de dentro del bucle consuma la lista por stdin ([SC2095](https://www.shellcheck.net/wiki/SC2095)).

## Mensajes

- `✔` hecho o ya estaba, `⚠` aviso, `✖` error, `·` información. El símbolo dice el estado: el color solo ayuda.
- Color únicamente si **ese descriptor** es una terminal, `TERM` no es `dumb` y `NO_COLOR` está vacío o no existe ([no-color.org](https://no-color.org/), [clig.dev](https://clig.dev/)).
- Un error dice qué pasó y qué hacer: "Falta git: instálalo con xcode-select --install y vuelve a intentar".
- Las rutas se muestran con `~`.
- Un log por ejecución que cambia algo, en `~/.local/state/<cli>/` (en una herramienta solo para macOS, `~/Library/Logs/<cli>/`). Se crea con el primer cambio: la segunda corrida no deja nada.
- Al final: resumen, comandos para verificar y "lo que te toca".

Cuando los módulos son muchos, el resumen se agrupa por categorías (instalado, ya estaba, omitido, falló, cambiado por un instalador externo): [steps.sh](https://github.com/Hacybeyker/dev-setup/blob/main/lib/steps.sh) lo resuelve en 90 líneas. Con tres módulos sobra.

## Estilo

Lo de la guía de Google, con lo que más se olvida:

- Dos espacios, `minusculas_con_guion_bajo` en funciones y variables, `MAYUSCULAS` en constantes y variables de entorno. Las de entorno llevan el prefijo del proyecto (`MI_CLI_`).
- `local`, y la asignación aparte cuando es un `$(…)` cuyo error importa: `local x=$(comando)` esconde el código de salida ([SC2155](https://www.shellcheck.net/wiki/SC2155)).
- `printf '%s\n' "$x"` en vez de `echo "$x"`: `echo` cambia entre shells con `-e`, `-n` y las barras.
- Toda expansión entre comillas, y los argumentos en un array, no en un texto que después se parte.
- El código que hace algo está en funciones; fuera de ellas, solo constantes y la llamada a `main`.
- Un comentario dice por qué, sobre todo si la forma obvia falla en algún sistema.

## Principios

- **KISS y YAGNI:** empieza con un módulo y tres archivos en `lib/`. Grupos opcionales, configuración y resumen por categorías llegan cuando hay un caso real.
- **DRY donde importa:** un solo `run_cmd` y un solo `apply_file_change`. Dos caminos para cambiar algo son dos formas de saltarse `--dry-run`.
- **Responsabilidad única:** un módulo, un área; una función, una acción de la tabla de arriba.
- **Abierto a extensión:** un módulo nuevo no cambia los demás ni el flujo; un elemento nuevo no cambia el módulo.
