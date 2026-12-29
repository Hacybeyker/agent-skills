---
name: hb-stack-cli-bash
description: 'Perfil de stack para CLI e instaladores en shell (Bash 3.2 o POSIX sh) que otra persona corre en su máquina, en macOS y Linux: se instalan con una línea y sin sudo, no pisan nada ajeno y se pueden correr dos veces sin sorpresas. Cubre módulos, cambios seguros (detectar, simular, respaldar, confirmar), portabilidad, distribución por clon fijado a un tag o por release con SHA-256, tests con bats o de contrato, CI y seguridad. Variantes: cli (un comando que queda instalado) e instalador (un solo install.sh, también el de un proyecto de otro stack). Trae una plantilla que funciona tal cual. Úsala al crear, implementar, revisar o diseñar scripts de shell: un CLI, un subcomando, un install.sh, un curl | bash, su desinstalación, sus tests o su release. Respeta los scripts que ya existen y no siguen esto, y solo moderniza lo que el usuario decidió.'
license: MIT
compatibility: "La plantilla se genera con Python 3.8+ solo con su librería estándar (en macOS viene con las Command Line Tools)."
metadata:
  author: hacybeyker
  version: "1.1.0"
  category: stack
---

# hb-stack-cli-bash

Cómo se construye un CLI o un instalador de shell que otra persona corre en su máquina. Se basa en la [guía de shell de Google](https://google.github.io/styleguide/shellguide.html), [ShellCheck](https://www.shellcheck.net/wiki/), el manual de Bash, [POSIX.1-2024](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html), [clig.dev](https://clig.dev/) y [XDG Base Directory](https://specifications.freedesktop.org/basedir/latest/), y en dos proyectos públicos: [dev-setup](https://github.com/Hacybeyker/dev-setup) (un CLI) y [testigo](https://github.com/Hacybeyker/testigo) (un instalador con releases).

Es el **objetivo** para código nuevo en proyectos que ya siguen este stack. En un script que no lo sigue (un solo archivo largo, `sudo`, sin tests), lo que manda es `AGENTS.md`: se trabaja con lo que hay, como dice [legacy.md](references/legacy.md), y se moderniza **solo lo decidido en `## Modernización`**.

## 1. Antes de escribir código

1. Lee `AGENTS.md`. **Lo que diga el proyecto prevalece** sobre este perfil: sistemas soportados, versión de Bash, dónde instala, comandos del DoD.
2. Elige la variante: la que indique `AGENTS.md` (`Variante: cli` o `Variante: instalador`). Si no lo indica:

   | Variante | Cuándo | Lenguaje | Tests |
   | --- | --- | --- | --- |
   | [`cli`](references/variants/cli.md) | Queda un comando instalado, con subcomandos u opciones. Su `install.sh` sigue además la otra variante | Bash compatible con 3.2 | `bats-core` |
   | [`instalador`](references/variants/instalador.md) | El producto es el `install.sh`, o es el de un proyecto de otro stack | Un solo archivo autónomo: POSIX sh si debe correr en Linux mínimos (dash, Alpine), Bash 3.2 si no | Un test de contrato en shell, sin dependencias |

3. **Si llegaste por la línea `Instalador:` de `AGENTS.md`**, el proyecto es de otro stack: este perfil vale solo para ese archivo y su test.
4. Lee **solo** las referencias que la tarea necesita (tabla de la sección 5).
5. **¿Shell es lo adecuado?** Sí, si el trabajo es llamar a otros comandos en una máquina que puede no tener nada más. Si procesa datos, guarda estado o necesita estructuras, usa otro lenguaje y distribúyelo con la variante `instalador` (criterio en [architecture.md](references/architecture.md)).
6. **¿Es un proyecto nuevo?** Empieza con la plantilla (sección 6), no desde cero.
7. **No migres ni propongas migrar** salvo que el usuario lo pida o `## Modernización` lo haya decidido. Si ves una oportunidad clara, una línea al final del entregable.

### Precedencia frente a otras fuentes

| Tipo de conocimiento | Orden |
| --- | --- |
| **Decisiones:** dónde instala, sistemas soportados, distribución, estrategia de tests | `AGENTS.md` > este perfil > skills externas |
| **Hechos técnicos:** qué opción existe en qué sistema, cómo se comporta cada shell | Lo que se comprueba en el sistema real y la documentación oficial, siempre que no contradiga una decisión |

Si compruebas que un dato técnico de este perfil quedó viejo, sigue lo comprobado y avisa para actualizar el perfil.

## 2. Arquitectura

```
bin/<cli>              resuelve su raíz, lee las opciones y reparte: sin lógica de negocio
lib/                   utilidades sin estado del negocio: log, run, fs (y prompt o config, si crecen)
modules/<área>.sh      <área>_doctor, _install, _update, _verify, _next_steps: el CLI las descubre
data/                  listas de texto: paquetes, versiones, URLs, SHA-256
install.sh             autónomo: no puede usar lib/, porque llega solo por la red
tests/                 *.bats y test_helper.bash
```

- **Regla de dependencia:** `bin → modules → lib`. `lib/` no conoce ningún módulo, y un módulo no llama a otro.
- **Todo cambio en la máquina pasa por `run_cmd`**, que respeta `--dry-run` y lo anota en el log. Todo cambio en un archivo del usuario pasa por `apply_file_change`.
- **Agregar algo es editar una lista de `data/`**, no el código.
- En la variante `instalador` todo vive en funciones de un solo archivo, y la última línea es `main "$@"`.

Detalle en [architecture.md](references/architecture.md).

## 3. Contrato de entrada y salida

| Qué | Contrato |
| --- | --- |
| Códigos de salida | `0` bien · `1` error · `2` uso incorrecto o entorno no soportado · `130` interrumpido con Ctrl-C |
| Salidas | El resultado va a stdout; los avisos y los errores, a stderr. Color solo en una terminal y sin `NO_COLOR` |
| `--help`, `--version` | Responden siempre, sin red ni requisitos, y salen con `0` |
| `doctor` | Solo lee: no crea archivos, no exige red y sale con `0` aunque falte algo por instalar |
| `--dry-run` | Muestra cada cambio y no crea ni un archivo |
| Confirmaciones | Se leen de `/dev/tty`. Sin terminal se rechazan; `--yes` las acepta |
| Segunda corrida | No cambia nada y lo dice |
| Lo ajeno | Un archivo, un enlace o una copia que no creó la herramienta se respeta y se avisa, al instalar y al desinstalar |
| `--uninstall` | Quita solo lo propio. La configuración del usuario se queda |

## 4. Reglas que bloquean el merge

- **Nada pisa ni borra algo ajeno.** Antes de crear un archivo o un enlace se comprueba con `[ -e "$x" ] || [ -L "$x" ]`: `-e` solo no ve un enlace roto.
- **Sin `sudo`.** El comando va en `~/.local/bin`. Si un paso necesita permisos, se muestra el comando para que lo corra el usuario.
- **Ningún archivo de arranque del shell se edita sin permiso**, y solo dentro de un bloque marcado.
- **Una descarga tiene un límite de tiempo y se verifica antes de usarse**, y nada descargado se ejecuta con `curl … | bash` desde dentro del script ([distribution.md](references/distribution.md)).
- **Un archivo de configuración nunca se carga con `source`** ni se pasa a `eval`: se leen claves conocidas y validadas.
- Todo dentro de funciones y `main "$@"` en la última línea de lo que se instala por la red.
- `set -euo pipefail` en Bash y `set -eu` en POSIX sh, sin confiar en ellos dentro de `if`, `&&` y `||`, donde `set -e` no actúa ([portability.md](references/portability.md)).
- Nada de Bash 4 (`declare -A`, `mapfile`, `${x,,}`) en lo que corre con el `/bin/bash` de macOS. En un `#!/bin/sh`, nada de Bash.
- `${VAR}` con llaves cuando lo que sigue no es ASCII (`${nombre}…`).
- `rm -rf` solo sobre una variable que no puede estar vacía (`"${dir:?}"`) y que se comprobó que es propia.
- ShellCheck sin avisos. Una excepción lleva su `# shellcheck disable=SCxxxx` con el motivo al lado.
- Ningún secreto en argumentos, en el log ni en el repo ([security.md](references/security.md)).
- Ninguna dependencia que haya que instalar antes, salvo que el proyecto la justifique.
- Toda lógica nueva llega con su test, y los tests no tocan la máquina ni la red ([testing.md](references/testing.md)). La lista de casos que no pueden faltar está ahí.

## 5. Referencias

| Necesitas… | Lee |
| --- | --- |
| Decidir si shell es lo adecuado, estructura, módulos, `doctor`, listas de datos, mensajes, estilo, principios (KISS, YAGNI, DRY) | [architecture.md](references/architecture.md) |
| Cambiar algo en la máquina del usuario: `run_cmd`, detección, archivos con respaldo y diff, bloque del shell, configuración, marca de lo instalado, generar archivos en un proyecto | [safe-changes.md](references/safe-changes.md) |
| Bash 3.2, POSIX sh, diferencias entre macOS, Linux y Alpine, trampas de `set -e` y de las tuberías, límites de tiempo | [portability.md](references/portability.md) |
| Instalar con una línea, clon o release, SHA-256 y attestations, `PATH`, actualizar, desinstalar, publicar | [distribution.md](references/distribution.md) |
| bats, test de contrato, comandos falsos, casos obligatorios, CI en Linux y macOS | [testing.md](references/testing.md) |
| Descargas, permisos, secretos, entradas, temporales, endurecer el CI | [security.md](references/security.md) |
| El script ya existe y no sigue esto: cómo tocarlo sin reescribirlo | [legacy.md](references/legacy.md) |
| Variante `cli`: opciones, agregar un módulo, grupos opcionales, su instalador por clon | [variants/cli.md](references/variants/cli.md) |
| Variante `instalador`: release con SHA-256, enlaces a un clon, binarios por plataforma, sumarlo a un proyecto de otro stack | [variants/instalador.md](references/variants/instalador.md) |

## 6. Plantilla y herramientas

Un proyecto nuevo, con su nombre y sus prefijos de variables, en una carpeta que no existe o está vacía:

```bash
cd <carpeta-donde-va> && python3 -I <carpeta-de-la-skill>/scripts/plantilla.py cli <nombre> --repo <usuario>/<repo>
cd <carpeta-donde-va> && python3 -I <carpeta-de-la-skill>/scripts/plantilla.py instalador <nombre> --repo <usuario>/<repo>
```

Sale funcionando: pasa ShellCheck y sus propios tests con el Bash 3.2 de macOS, en Debian y en Alpine. Los archivos están en `assets/cli/` y `assets/instalador/`: léelos como código de referencia aunque no generes nada. Después, `hb-setup` crea su `AGENTS.md`.

| Tarea | Herramienta |
| --- | --- |
| Análisis de los scripts | `shellcheck` (cada aviso `SCxxxx` tiene su página en la wiki) |
| Tests de la variante `cli` | [bats-core](https://bats-core.readthedocs.io/en/stable/) |
| Probar en Linux y en Alpine desde macOS | `docker run --rm -v "$PWD:/repo:ro" -w /repo alpine:3.25 sh scripts/test-install.sh` |
| Publicar una versión | `hb-release` |

## 7. Checklist de calidad

- [ ] Pasa el DoD del proyecto (por ejemplo `shellcheck` y `bats tests`), con `/bin/bash` 3.2 si soporta macOS.
- [ ] Se trabajó con los sistemas, la versión de shell y la forma de distribuir de `AGENTS.md`; ninguna migración fuera de `## Modernización`.
- [ ] Corrido dos veces en un `HOME` temporal, la segunda no cambia nada; `--dry-run` y `doctor` no crean ni un archivo.
- [ ] Un archivo, un enlace (también roto) y otra copia en el `PATH` que no son de la herramienta quedan intactos al instalar y al desinstalar.
- [ ] Si algo falla a medias (sin red, SHA-256 incorrecto, versión que no existe), todo queda como estaba y se puede reintentar.
- [ ] Funciona por un pipe, invocado por un enlace y sin terminal.
- [ ] Todo cambio pasa por `run_cmd` y todo archivo del usuario por `apply_file_change`.
- [ ] La versión coincide en `install.sh`, el README y el CHANGELOG.
- [ ] Cada paso que falla dice qué pasó y qué hacer, y el código de salida lo refleja.
- [ ] Se dijo qué sistemas no se probaron.
- [ ] Se cumple [security.md](references/security.md) si la tarea descarga, ejecuta o guarda algo sensible.
