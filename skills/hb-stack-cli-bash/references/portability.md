# Portabilidad

Lo de esta página está comprobado en macOS 27 (Bash 3.2.57), Bash 4.3, 4.4 y 5.3, Debian estable (dash) y Alpine (BusyBox), salvo donde se cita otra fuente.

## Declara qué soportas

El README y `check_environment` dicen lo mismo: sistemas, arquitecturas y versión de shell. Un sistema no soportado sale con `2` y un mensaje; uno que nadie probó se avisa, no se promete.

```bash
case "$(uname -s)" in
  Darwin | Linux) ;;
  *) fail_env "Funciona en macOS y Linux; en $(uname -s) no está probado" ;;
esac
case "$(uname -m)" in
  arm64 | aarch64) arch=arm64 ;;
  x86_64 | amd64) arch=x86_64 ;;
  *) fail_env "No hay un binario para $(uname -m)" ;;
esac
```

**Qué shell elegir:** `#!/usr/bin/env bash` compatible con 3.2 si basta con macOS y las distribuciones comunes; `#!/bin/sh` en POSIX sh si debe correr en Alpine o en una imagen mínima, que no traen Bash. El `/bin/bash` de macOS sigue en la 3.2.

## Bash 3.2

| No existe en 3.2 | Usa |
| --- | --- |
| `declare -A` | `case`, una función que recibe la clave, o una lista de texto con columnas |
| `mapfile`, `readarray` | `while IFS= read -r x; do lista+=("$x"); done < <(comando)` |
| `${x,,}`, `${x^^}` | `printf '%s' "$x" \| tr '[:upper:]' '[:lower:]'` |
| `declare -n` (4.3), `inherit_errexit` (4.4) | Pasar el nombre y leer con `${!nombre}`; comprobar cada `$(…)` |

Las trampas que no dan un error de sintaxis:

- **Un array vacío con `set -u`** falla en 3.2 y 4.3 (`unbound variable`): `"${args[@]+"${args[@]}"}"`. Desde 4.4, `"${args[@]}"` basta.
- **`$VAR` pegada a un carácter no ASCII.** En 3.2 con un locale UTF-8, `"$nombre…"` toma los bytes de `…` como parte del nombre: con `set -u` falla y sin él imprime basura. Siempre `"${nombre}…"`. Con `LC_ALL=C` no pasa, así que un CI sin locale no lo ve: hay un test que lo busca ([meta.bats](../assets/cli/tests/meta.bats)).
- **Las comillas en `${x//patrón/reemplazo}`.** Con todo entre comillas dobles, 3.2 deja en el resultado las comillas y las barras de un reemplazo literal; y desde Bash 5.2, un `&` del reemplazo sin comillas se cambia por lo que coincidió (`patsub_replacement`). La única forma que da lo mismo en todas: el reemplazo en una variable, comillas solo en ella y la asignación sin comillas por fuera.

  ```bash
  quote="'\\''"
  arg=${arg//\'/"$quote"} # no: "${arg//\'/\'\\\'\'}"
  ```

## `set -e` no es una red de seguridad

[POSIX](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html) y Bash lo ignoran en la condición de `if`, `while` y `until`, en todo lo que va antes de `&&` o `||`, después de `!`, y **dentro de cualquier función llamada en esos sitios**, aunque la función vuelva a hacer `set -e`.

```bash
paso() {
  false
  echo "llega aquí"
}
paso || echo "nunca se imprime" # set -e no actúa dentro de paso
```

- En una función que se llama con `||` o en un `if`, cada comando que puede fallar lleva `|| return 1`.
- `x="$(comando)"` sí detiene; `local x="$(comando)"` no, porque el código que cuenta es el de `local`.
- Un `for` sale con el código de la **última** vuelta: sin `set -e`, un fallo anterior se pierde.
- `set -o pipefail` está en Bash 3.2 y en POSIX.1-2024, pero el `/bin/dash` de macOS no lo acepta: en un `#!/bin/sh`, `set -eu` y sin tuberías cuyo primer comando pueda fallar en silencio.

### Una tubería que se cierra antes de tiempo

`head`, `grep -q`, `sed q` y un `awk` con `exit` terminan sin leer todo. Si lo de la izquierda sigue escribiendo, recibe SIGPIPE y sale con `141`; con `pipefail`, falla la tubería entera, y con `set -e` **el script se corta sin decir nada**, aunque el dato haya salido bien. Depende de quién va más rápido: una función que corre un comando por línea falló 200 de 200 veces con Bash 3.2 y 5.2; la misma lista, escrita de una vez, ninguna.

```bash
version="$(listar | awk '$1 == "jq" { print $2; exit }')"       # se puede cortar
version="$(listar | awk '$1 == "jq" && !visto++ { print $2 }')" # awk lee todo

lista="$(listar)"
if grep -q '^jq ' <<<"$lista"; then echo "está"; fi # sin tubería: también vale para head
```

**`mi-cli doctor | head` no es un error.** Un `trap … EXIT` que avisa "se detuvo sin terminar" salta también cuando quien lee la salida la cierra. Si un comando que solo lee debe distinguirlo, corre en un subshell y se mira cómo terminó:

```bash
cmd_doctor() {
  local status
  set +e
  (
    set -e
    run_doctor
  )
  status=$?
  set -e
  # Más de 128 es una señal. Donde SIGPIPE viene ignorada (los runners de GitHub), no hay señal: falla cada printf.
  if [ "$status" -ne 0 ] && [ "$status" -le 128 ] && printf '\n' 2>/dev/null; then
    error "doctor se detuvo sin terminar: falta lo que sigue a la última sección"
  fi
  exit "$status"
}
```

## macOS, Linux y Alpine

| Necesitas | Portable |
| --- | --- |
| SHA-256 | `sha256sum` si existe y, si no, `shasum -a 256` (macOS solo trae `sha256sum` en versiones recientes; Alpine no trae `shasum`) |
| Permisos de un archivo | `stat -c %a "$f" 2>/dev/null \|\| stat -f %Lp "$f"` |
| Resolver un enlace | El bucle de `readlink` de [architecture.md](architecture.md); `readlink -f` falta en macOS anteriores a 12.3 |
| Editar un archivo | Un temporal y `cat nuevo >archivo`: `sed -i` pide un argumento más en macOS |
| Escribir a través de un enlace | `cat`, no `cp` ni `mv` ([safe-changes.md](safe-changes.md)) |
| Temporales | `mktemp "${TMPDIR:-/tmp}/mi-cli.XXXXXX"`: `mktemp` no es POSIX, pero está en los tres con esta forma |
| Buscar un carácter no ASCII | `LC_ALL=C grep '[^[:print:][:space:]]'`: el `grep` de macOS no tiene `-P` |
| No correr nada con una lista vacía | `xargs -r` en Linux; el de macOS ya se comporta así y acepta `-r` en versiones recientes |
| `~/.local/bin` en el `PATH` | No lo des por hecho en ninguno |

**En macOS `/tmp`, `/var` y `/etc` son enlaces** a `/private/…`: dos rutas se comparan por su forma física (`cd "$dir" && pwd -P`) o con `[ a -ef b ]` en Bash.

**Imágenes mínimas:** Alpine no trae Bash ni `curl`, y Debian `slim` no trae `curl`, `wget` ni `unzip`. Comprueba lo que usas y di cómo instalarlo.

### Un límite de tiempo sin `timeout`

`timeout` entró a POSIX en 2024 y macOS no lo trajo hasta versiones recientes: no dependas de él. Un proceso en segundo plano y `kill`:

```bash
# with_timeout <segundos> <comando> [args...]: sale con 124 si se pasó del límite.
with_timeout() {
  local limit="$1" pid waited=0
  shift
  "$@" </dev/null 3>&- &
  pid=$!
  while kill -0 "$pid" 2>/dev/null; do
    if [ "$waited" -ge $((limit * 10)) ]; then
      kill "$pid" 2>/dev/null || true
      wait "$pid" 2>/dev/null || true
      return 124
    fi
    sleep 0.1
    waited=$((waited + 1))
  done
  wait "$pid"
}
```

`3>&-` cierra el descriptor que usa bats: si el hijo lo hereda, los tests [se quedan esperando](https://bats-core.readthedocs.io/en/stable/writing-tests.html).

### Leer una lista sin perderla

Un comando de dentro de `while read` que lee stdin (`ssh`, `ffmpeg`, un instalador) se come el resto de la lista y el bucle termina en la primera vuelta, sin error. Se lee por otro descriptor:

```bash
while IFS= read -r item <&3; do
  procesar "$item"
done 3< <(list_entries "$lista")
```

En POSIX sh no hay `< <(…)`: `done 3<"$archivo"`.

## POSIX sh

- No hay arrays, `[[ ]]`, `==` dentro de `[ ]`, `<<<`, `< <(…)`, `source` ni `${x//a/b}`. `$'\n'` entró en POSIX.1-2024, pero dash no lo entiende.
- **`local` no está en el estándar** ([SC3043](https://www.shellcheck.net/wiki/SC3043)). dash y BusyBox lo aceptan, pero la variante `instalador` usa variables globales con el prefijo de su función (`verify_expected`).
- `printf`, nunca `echo -e`: en dash imprime el `-e`.
- Se analiza con `shellcheck -s sh` **y** `shellcheck -s bash`: alguien lo va a correr con `| bash`.
- Se prueba con dash y con BusyBox, no solo con el `sh` de macOS, que es Bash 3.2.
