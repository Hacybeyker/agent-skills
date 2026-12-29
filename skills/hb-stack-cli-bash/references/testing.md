# Pruebas y CI

Un test de shell que toca la máquina de quien lo corre es peor que no tenerlo. Primero el aislamiento, después los casos.

## Aislamiento

| Qué | Cómo |
| --- | --- |
| `HOME` | Una carpeta temporal por test, por su ruta física (`pwd -P`): en macOS `/tmp` es un enlace |
| `PATH` | `$STUBS:/usr/bin:/bin`: lo del sistema y los comandos falsos, nada de Homebrew ni de quien desarrolla |
| Red | **Un `curl` falso que falla por defecto.** Un test que lo olvidó falla en vez de descargar |
| git | `GIT_CONFIG_GLOBAL=/dev/null` y `GIT_CONFIG_NOSYSTEM=1`, con un autor inventado |
| Entorno | `unset` de las variables propias y de las `XDG_*` |
| Terminal | Una variable propia (`MI_CLI_NONINTERACTIVE`) que apaga `/dev/tty`: si no, un test se queda esperando una respuesta |

Un comando falso registra cómo lo llamaron, y el test mira el registro:

```bash
make_stub() {
  { printf '#!/bin/sh\n'; cat; } >"$STUBS/$1"
  chmod +x "$STUBS/$1"
  hash -r # Bash recuerda dónde encontró cada comando
}

make_stub brew <<'STUB'
printf 'brew %s\n' "$*" >>"$CALLS"
STUB
run "$CLI" install --yes
grep -qx 'brew install jq' "$CALLS"
```

Las variables que existen solo para los tests lo dicen donde se leen, y no salen en `--help`. Con una basta casi siempre: si hacen falta muchas, falta una función que reciba el dato.

## Casos que no pueden faltar

- [ ] La segunda corrida no cambia nada.
- [ ] `--dry-run` y `doctor` no crean ni un archivo: se compara `HOME` entero antes y después, con nombres **y contenido**.
- [ ] Llega por un pipe (`cat install.sh | bash`) y cortado en varios puntos no hace nada.
- [ ] Se invoca por un enlace, también relativo y encadenado.
- [ ] Un SHA-256 incorrecto, una versión que no existe y la falta de red no dejan nada instalado.
- [ ] Un archivo, un enlace **roto** y una carpeta ajenos quedan intactos, al instalar y al desinstalar.
- [ ] `--uninstall` quita lo suyo y conserva la configuración y lo ajeno.
- [ ] Una opción desconocida sale con `2`.
- [ ] Un paso que falla no detiene a los demás, se dice y el código es `1`.
- [ ] Sin terminal y sin `--yes`, una confirmación se rechaza.
- [ ] La versión de `install.sh`, el README y el CHANGELOG coinciden.

La función que compara:

```bash
snapshot() {
  (cd "$HOME" && find . | LC_ALL=C sort && find . -type f -exec cksum {} + | LC_ALL=C sort)
}
```

**Comprueba que el test falla cuando debe.** Quita la protección (el `-L`, la verificación del SHA-256) y corre los tests: si siguen en verde, el caso no está cubierto.

## bats (variante `cli`)

[bats-core](https://bats-core.readthedocs.io/en/stable/) corre con Bash 3.2. Lo que sorprende:

- **Un `[[ … ]]` que falla a mitad de un test no lo hace fallar en Bash 3.2.** Solo cuenta si es la última línea. Usa `[ … ]` o `grep -q`, que sí lo detienen: con `[[ ]]`, el test pasa en la Mac y no revisa nada.
- **`! comando` no hace fallar un test en ninguna versión**, salvo en la última línea: `set -e` no mira un comando negado. Usa `run -1 comando`, o termina en `|| false`, que también arregla el `[[ ]]`. La plantilla trae un test que busca los dos casos ([meta.bats](../assets/cli/tests/meta.bats)).
- **Los nombres de los tests van en ASCII.** Con el Bash 3.2 de macOS y un locale UTF-8, bats no encuentra algunos con tildes.
- `run -2 comando` comprueba el código de salida, y pide `bats_require_minimum_version 1.5.0`.
- `run` captura en `$output` y `$status`, y nunca falla por sí mismo. `run --separate-stderr` deja los errores en `$stderr`.
- Un proceso en segundo plano cierra el descriptor 3 (`3>&-`), o bats espera a que termine.
- `BATS_TEST_TMPDIR` es una carpeta por test que bats borra.

Un `run` con un pipe va dentro de `bash -c`: `run cat x | bash` captura solo el `cat`.

## Test de contrato (variante `instalador`)

Un script de shell sin dependencias, [scripts/test-install.sh](../assets/instalador/scripts/test-install.sh), porque también corre dentro de Alpine y en el CI de un proyecto de otro stack:

- Recibe el shell con el que se prueba: `sh scripts/test-install.sh /bin/bash`.
- Fabrica sus propios releases y un `curl` falso que los sirve desde una carpeta.
- `expect <código> <nombre> -- [args]` corre el instalador y, si el código no es el esperado, muestra la salida.
- Prueba la interfaz pública (opciones, variables, códigos y lo que queda en el disco), no las funciones.

Con un build de verdad se le puede pasar la carpeta de los archivos, como hace el [de testigo](https://github.com/Hacybeyker/testigo/blob/HEAD/scripts/test-install.sh).

## CI

- **Linux y macOS.** En macOS, `/bin` primero en el `PATH`, para correr con el Bash 3.2 del sistema y no con el que instaló la imagen. Muestra `bash --version` en el log.
- **La máquina de macOS es lo que más tarda.** En tres repos, en diciembre de 2026, `macos-15-intel` empezó siempre en 12 minutos o menos; `macos-15` y `macos-26` esperaron hasta una hora, y a veces GitHub canceló el job sin haberlo empezado. Para probar scripts da igual el procesador: usa `macos-15-intel`, que [se retira en noviembre de 2027](https://github.com/actions/runner-images/issues/15456). Un binario para Apple silicon sí necesita una de las otras.
- **ShellCheck** sobre todo lo que es shell, también lo que no tiene extensión: `git ls-files -z '*.sh' '*.bash' '*.bats' 'bin/*' | xargs -0 shellcheck`. Un POSIX sh, con `-s sh` y con `-s bash`.
- **Alpine y Debian** en un contenedor, si el README los promete.
- **Herramientas fijadas:** las actions por SHA con su versión al lado, bats por tag y commit, ShellCheck por versión. Dos versiones de ShellCheck no avisan lo mismo: usa en local la del CI.
- `permissions: contents: read` y `persist-credentials: false` ([security.md](security.md)).

Un runner no es una máquina nueva: trae Homebrew, git y las Command Line Tools. Lo que depende de que falten se prueba con comandos falsos.
