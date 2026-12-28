# Variante `instalador`

Un solo archivo autónomo que instala algo, sea de este stack o de otro (un CLI en Kotlin, Go o Python, un binario). Lo prueba un script de contrato sin dependencias. El código completo está en [assets/instalador/](../../assets/instalador/install.sh).

## POSIX sh o Bash

| | `#!/bin/sh` | `#!/usr/bin/env bash` |
| --- | --- | --- |
| Cuándo | Debe correr en Alpine, contenedores o servidores mínimos | Basta con macOS y las distribuciones comunes |
| El README dice | `\| sh` | `\| bash` |
| Se analiza con | `shellcheck -s sh` y `-s bash` | `shellcheck` |
| Se prueba con | dash, BusyBox y Bash 3.2 | Bash 3.2 y 5 |

Lo que decide es dónde corre **lo que se instala**: si el producto necesita glibc o Java, un instalador para Alpine no sirve de nada.

**El shebang no cuenta con `curl … | bash`:** corre el shell que diga el README. Por eso un POSIX sh se prueba con los dos.

## Las tres formas

### Release con SHA-256

La de la plantilla. Lo que deja en el disco:

```
~/.local/share/mi-cli/
  versions/0.1.0/bin/mi-cli
  versions/0.2.0/bin/mi-cli
  current -> versions/0.2.0
~/.local/bin/mi-cli -> ~/.local/share/mi-cli/current/bin/mi-cli
```

El orden evita dejar algo a medias:

1. Leer opciones, comprobar el entorno y **mirar los destinos**. Un comando ajeno detiene todo antes de usar la red.
2. Resolver la versión. Si ya está en `versions/`, se salta la descarga.
3. Descargar el `.sha256` y el archivo a un temporal dentro de la carpeta de destino.
4. Verificar y recién entonces descomprimir.
5. Comprobar que trae el comando y moverlo a `versions/<v>`.
6. Cambiar `current` y crear el enlace del comando.
7. Avisar del `PATH`.

`ln -sfn` cambia `current`: sin `-n`, si `current` ya apunta a una carpeta, el enlace nuevo se crea **dentro** de ella.

### Un binario por plataforma

El nombre del archivo lleva el sistema y la arquitectura, y solo se aceptan los que se publican:

```bash
platform() {
  case "$(uname -s)-$(uname -m)" in
    Darwin-arm64) printf 'macos-arm64' ;;
    Darwin-x86_64) printf 'macos-x86_64' ;;
    Linux-x86_64) printf 'linux-x86_64' ;;
    Linux-aarch64 | Linux-arm64) printf 'linux-arm64' ;;
    *) fail_env "No hay un binario para $(uname -s) $(uname -m)" ;;
  esac
}
# Aparte: el exit de fail_env dentro de $(…) solo termina ese subshell, y es la asignación la que detiene al script.
platform=$(platform)
```

En Linux, un binario enlazado con glibc no corre en Alpine: publica uno estático o dilo. En una Mac con Apple Silicon, `uname -m` responde `x86_64` si la terminal corre con Rosetta; `sysctl -n sysctl.proc_translated` responde `1` en ese caso.

### Enlaces a un clon

Para un repo que el usuario ya clonó y quiere editar en vivo (skills, dotfiles, plantillas). No usa la red. [install.sh de agent-skills](https://github.com/Hacybeyker/agent-skills/blob/main/install.sh) lo hace en 60 líneas:

```bash
REPO="$(cd "$(dirname "$0")" && pwd -P)"
points_to_repo() { case "$(readlink "$1")" in "$REPO"/*) return 0 ;; *) return 1 ;; esac; }

link_one() { # <origen en el repo> <enlace>
  if [ -e "$2" ] && [ ! -L "$2" ]; then
    warn "$2 existe y no es un enlace: no lo toco"
  elif [ -L "$2" ] && ! points_to_repo "$2"; then
    warn "$2 apunta a $(readlink "$2"), no a este repo: no lo toco"
  else
    ln -sfn "$1" "$2" && ok "$2"
  fi
}
```

- La carpeta del repo, por su ruta física: si no, el mismo clon por dos rutas parece ajeno.
- Al instalar se quitan los enlaces propios que quedaron rotos porque el archivo ya no existe en el repo.
- Un `git pull` actualiza sin reinstalar. Mover el clon rompe los enlaces: se vuelve a correr.
- **`--uninstall` quita los enlaces que apuntan a este repo** y nada más.

## Sumarlo a un proyecto de otro stack

1. Genera la plantilla en una carpeta nueva y copia al repo `install.sh`, `scripts/test-install.sh` y `.github/workflows/instalador.yml`. Si ya hay un CI, pasa sus pasos ahí.
2. Ajusta el formato del archivo publicado (`mi-cli-<versión>/bin/mi-cli`) al que produce tu build, en el instalador y en `make_release` del test.
3. En `AGENTS.md`, el perfil del proyecto no cambia. En `## Stack` se suma, **después** de `Perfil:`:

   ```markdown
   - Instalador: `install.sh` sigue `hb-stack-cli-bash`, variante `instalador`
   ```

4. Suma al `## DoD` el `shellcheck` y el test de contrato.

Si el producto necesita un runtime (Java, Node, Python), el instalador lo comprueba, dice cuál falta y cómo instalarlo, y sale con `2`. No lo instala.

## Interfaz pública

Otros lo llaman desde scripts, Dockerfiles y CI: quitar o renombrar algo de esto es una versión mayor.

- Opciones: `--uninstall`, `--help` y las que sumes.
- Variables: `<PREFIJO>_VERSION`, `_HOME`, `_BIN_DIR`, `_ARCHIVE`.
- Códigos de salida y dónde deja cada cosa.
- La URL: `raw.githubusercontent.com/<repo>/HEAD/install.sh` sigue siendo la misma aunque cambie la rama principal.
