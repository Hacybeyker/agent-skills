# Scripts que ya existen

Un script que lleva años funcionando tiene usuarios que dependen de cómo se comporta. Se trabaja con su forma y se moderniza **solo lo que `## Modernización` de `AGENTS.md` decidió**. Lo demás es una línea al final del entregable.

## Antes de tocarlo

1. **Corre lo que hace hoy** en un `HOME` temporal y guarda la salida, el código y los archivos que deja. Es tu red.
2. Mira quién lo llama: otro script, un CI, un README, un alias. Opciones, códigos de salida y texto de la salida son su interfaz.
3. `bash -n` (o `sh -n`) y, si el proyecto ya usa ShellCheck, `shellcheck`. Si no lo usa, corre uno por tu cuenta y arregla solo lo que tocas: cientos de cambios de comillas en un PR esconden el que importa.
4. Mira el shebang y con qué se invoca de verdad: `sh script.sh` ignora un `#!/bin/bash`.

## Cómo agregar algo

- **Copia su estilo:** nombres, mensajes, forma de leer opciones.
- Lo nuevo va en una función, con `local`, aunque el resto no las use.
- Lo nuevo sí cumple lo que no se negocia: comillas, nada ajeno pisado, nada de `eval`, ningún secreto en argumentos.
- **No agregues `set -euo pipefail` a un script que no lo tenía.** Cambia todo lo que hoy falla en silencio y sigue. Es una decisión aparte, con sus pruebas.
- Un test para lo que cambias, aunque sea el primero: un script de contrato corre sin instalar nada ([testing.md](testing.md)).

## Lo que vas a encontrar

| Hoy | Por qué importa | Al tocar esa parte | Solo si se decidió |
| --- | --- | --- | --- |
| Un archivo largo, sin `main` | Cortado a mitad de una descarga, corre a medias | Lo nuevo, en una función | Envolverlo en `main "$@"`; después, separar en `lib/` y `modules/` |
| Se instala en `/usr/local/bin` con `sudo` | Pide permisos y afecta a todos los usuarios | Comprobar qué hay antes de reemplazarlo | Pasar a `~/.local/bin`, con aviso si queda la copia vieja |
| `ln -sf` o `cp` sin mirar el destino | Pisa un comando ajeno con el mismo nombre | Comprobar con `-e`, `-L` y `readlink` | — |
| Desinstalar con `rm -f <ruta fija>` | Borra lo que haya ahí, sea o no suyo | Comprobar que es propio | — |
| `read` desde stdin | Con `curl \| bash` lee el propio script | Leer de `/dev/tty` | Un `confirm` único y `--yes` |
| Sobrescribe archivos sin preguntar | Se pierde trabajo del usuario | Respaldo antes de escribir | Diff y confirmación en todos |
| `echo -e "\033[…"` siempre con color | Basura en un log o en un pipe | Seguir igual | Color solo en una terminal, con `NO_COLOR` |
| La versión escrita en dos o tres sitios | Una se queda atrás | Subirlas juntas | Un test que las compare |
| Pide Bash 4 sin decirlo | Falla en una Mac con un error que no se entiende | No sumar más; un mensaje claro si `BASH_VERSINFO` no alcanza | Bajar a 3.2 |
| `cd` sin comprobar | Lo siguiente corre en otra carpeta | `cd … \|\| exit 1` | — |
| Solo `bash -n` en el CI | Comprueba que se lee, no que funciona | — | ShellCheck y tests de contrato |

"Al tocar esa parte" vale para la línea que cambias, no para todo el archivo.

## Orden para modernizar

Cada paso es un PR que se puede publicar solo:

1. **Tests de contrato** sobre lo que hace hoy, sin cambiar el script. Lo que encuentren roto se anota.
2. **ShellCheck** en el CI, con los avisos viejos desactivados por archivo y su motivo, y arreglados de a poco.
3. **`main "$@"`** y funciones, sin cambiar qué hace. Los tests no cambian.
4. **Lo que pisa o borra**: comprobar que es propio, respaldar, confirmar.
5. **Un `run_cmd`** y `--dry-run`.
6. **La instalación** en `~/.local/bin`. Cambia lo que ve el usuario: versión mayor y nota en el CHANGELOG.
7. **Separar en `lib/` y `modules/`**, si el tamaño lo pide.

Reescribirlo de cero casi nunca compensa: el script viejo resuelve casos que nadie anotó. Si la decisión es cambiar de lenguaje, el instalador sigue la variante `instalador` y el contrato del paso 1 prueba los dos.
