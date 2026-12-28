# Seguridad

Un instalador corre con todos los permisos de quien lo invoca, y se copia de un README sin leerlo. Reglas en ese contexto.

## Descargas

- Solo HTTPS, también en las redirecciones: `curl --proto '=https' --tlsv1.2`.
- **Nada descargado se ejecuta sin comprobarlo.** Lo de terceros, con su SHA-256 fijado en el repo; lo propio, con su `.sha256` y una attestation. Qué protege cada uno, en [distribution.md](distribution.md).
- El instalador oficial de otra herramienta cambia sin aviso y no se puede fijar: se usa solo si no hay otra forma, se descarga antes de correrlo y se dice de dónde viene.
- Se verifica el archivo que se va a usar, no otra descarga de la misma URL.
- La cuarentena de macOS no se quita: se muestra el comando.

## Permisos

- Sin `sudo`. Si un paso lo necesita, se muestra el comando completo y el motivo, y lo corre el usuario.
- Si alguien corre la herramienta como root, `HOME` puede ser el de root o el del usuario: avisa o niégate, según lo que instale.
- Nunca SUID ni SGID en un script ([guía de Google](https://google.github.io/styleguide/shellguide.html)).
- Lo sensible nace privado: `umask 077` antes de crearlo. Un `chmod 600` después deja un instante en que otro usuario puede leerlo.

## Temporales y borrado

- `mktemp` y `mktemp -d`, nunca `/tmp/mi-cli.$$`: un nombre que se adivina permite dejar ahí un enlace.
- `rm -rf` sobre una variable comprobada: `rm -rf "${dir:?}"` se detiene si está vacía ([SC2115](https://www.shellcheck.net/wiki/SC2115)). Con `"$dir/"*` y `dir` vacía, borra desde la raíz.
- Antes de borrar una carpeta que eligió el usuario con una variable, se comprueba que es de la herramienta: alguien pondrá `MI_CLI_HOME=$HOME`.

## Entradas

- **Nada de `eval`** ni de `bash -c "… $variable …"`. Los argumentos van en un array y el comando se llama directo. Si hace falta `bash -c`, el dato va como argumento: `bash -c 'cat "$1"' _ "$archivo"`.
- Lo que llega de fuera se valida contra una forma conocida **antes** de armar una ruta o una URL: una versión con `../` escribe fuera de su carpeta.
- `--` antes de un argumento que puede empezar con guion: `git clone -- "$url"`, `rm -- "$archivo"`.
- La configuración se lee clave por clave, nunca con `source` ([safe-changes.md](safe-changes.md)).
- `IFS= read -r`, y `find -print0` con `xargs -0` para nombres de archivo: pueden tener espacios y saltos de línea.
- Un texto de fuera se imprime con `printf '%s'`, nunca como formato (`printf "$texto"`).

## Secretos

- No van en argumentos: cualquier usuario de la máquina los ve con `ps`, y quedan en el historial. [clig.dev](https://clig.dev/) tampoco recomienda variables de entorno: las heredan todos los procesos hijos. Un archivo privado, stdin o el llavero del sistema.
- Se piden con `read -rs` desde `/dev/tty`.
- `run_cmd` y `set -x` escriben lo que corre: un secreto nunca pasa por ahí. A `curl` se le da con `--config <archivo privado>` o por stdin, no con `-H "Authorization: …"`.
- Ni en el log ni en un mensaje de error.

## Archivos generados

- En un repo ajeno, no se escribe a través de un enlace: puede llevar fuera de la carpeta.
- Un valor que se inserta en YAML, JSON o en otro script se escapa para **ese** formato, o se valida contra una lista de caracteres permitidos.
- Heredoc con comillas (`<<'EOF'`) para lo literal: sin ellas, un `$(…)` de la plantilla se ejecuta al generarla.

## CI

Lo de [secure use de GitHub Actions](https://docs.github.com/en/actions/reference/security/secure-use):

- Actions fijadas por el SHA completo, con la versión en un comentario de la misma línea para que Dependabot las actualice.
- `permissions: contents: read` en el workflow, y lo demás solo en el job que lo necesita.
- `persist-credentials: false` en `checkout`.
- Un dato del evento (`${{ github.head_ref }}`, el título de un PR) va en `env:` y se lee como `"$VAR"`. Dentro de `run:` es una inyección de código.
- El release parte de cero, sin caché.

## Checklist

- [ ] Toda descarga es HTTPS y se verifica antes de usarse.
- [ ] Nada usa `sudo`, `eval` ni `source` de un archivo del usuario.
- [ ] Las variables que forman rutas o URLs se validaron.
- [ ] Todo `rm -rf` va sobre algo propio y comprobado.
- [ ] Ningún secreto en argumentos, logs, mensajes ni en el repo.
- [ ] El README dice qué garantiza la verificación y qué no.
