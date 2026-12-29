# Distribución

## Clon o release

| | Clon fijado a un tag | Release con SHA-256 |
| --- | --- | --- |
| Cuándo | El producto son los scripts: no hay nada que compilar | Hay un build, un binario por plataforma, o quien instala puede no tener `git` |
| Necesita | `git` | `curl`, `tar` y `sha256sum` o `shasum` |
| Integridad | git comprueba los objetos; confías en el tag y en la cuenta que lo movió | El SHA-256 detecta una descarga dañada; la attestation, de dónde salió |
| Volver atrás | Correr el instalador de la versión anterior | La versión anterior sigue en el disco |
| Sin red | No | Sí: el archivo y su `.sha256` |
| Trabajar en el código | El clon ya es el repo | Un clon aparte |
| Ejemplo | [dev-setup](https://github.com/Hacybeyker/dev-setup/blob/main/install.sh), plantilla [cli](../assets/cli/install.sh) | [testigo](https://github.com/Hacybeyker/testigo/blob/HEAD/install.sh), plantilla [instalador](../assets/instalador/install.sh) |

Empieza con el clon si dudas: no necesita un workflow de release. Pasa a release cuando aparezca un build o alguien sin `git`.

## Una línea que no puede dejar nada a medias

```bash
curl -fsSL https://raw.githubusercontent.com/<usuario>/<repo>/v1.2.0/install.sh | bash
```

- **Todo en funciones y `main "$@"` en la última línea.** Bash ejecuta lo que va leyendo: con la descarga cortada, un script plano corre hasta donde llegó. Así, lo cortado solo define funciones o da un error de sintaxis.
- **stdin es el script.** Una pregunta se lee de `/dev/tty`; a un hijo que lee stdin se le pasa `</dev/null`, o se come el resto del script.
- **`-f` en `curl`:** sin él, la página de error de un 404 llega a bash como si fuera el script.
- El README muestra también cómo revisarlo antes: descargar, leer y correr.
- Con opciones: `curl … | bash -s -- --dry-run`.

### Correr el instalador de otra herramienta

`curl -fsSL <url> | bash` **desde dentro de un script** esconde el error: si la descarga falla, bash recibe un script vacío y termina con `0`. Primero se descarga, se comprueba y después se corre:

```bash
run_installer() {
  local url="$1" script code status=0
  shift
  if is_dry_run; then
    printf '  [dry-run] descargar y correr %s\n' "$url"
    return 0
  fi
  script="$(new_temp_file)" || return 1
  code="$(curl --proto '=https' --tlsv1.2 --connect-timeout 15 --speed-limit 1024 --speed-time 30 \
    -sSL -o "$script" -w '%{http_code}' "$url")" || code=000
  case "$code" in
    2??) run_cmd bash "$script" "$@" || status=$? ;;
    000) error "Falló la conexión con $url: no se corrió nada"; status=1 ;;
    *) error "$url respondió HTTP $code: no se corrió nada"; status=1 ;;
  esac
  rm -f "$script"
  return "$status"
}
```

Distinguir "falló la conexión" de "HTTP 403" le ahorra al usuario buscar en el sitio equivocado: lo segundo suele ser un proxy. Antes y después se comparan los archivos de arranque ([safe-changes.md](safe-changes.md)).

## Con clon

- **La URL y la ref apuntan al mismo tag.** El `install.sh` de `v1.2.0` instala `v1.2.0`: lo que alguien revisó es lo que corre. La ref vive en `${MI_CLI_REF:-v1.2.0}`.
- **`git clone --no-checkout` y después `checkout`.** `clone --branch` con un tag anotado muestra `warning: … is not a commit!` en algunas versiones de git, aunque termine bien.
- Se clona en una carpeta temporal al lado y se mueve al final.
- Si la carpeta ya es el clon, sin cambios y en un tag, pasa a la versión pedida. **En una rama o con cambios, alguien trabaja ahí: se usa tal cual.** Si es otra cosa, no se toca.
- En una Mac nueva `/usr/bin/git` existe, pero solo abre la ventana de las Command Line Tools: se comprueba con `xcode-select -p`.

## Con release

| Paso | Cómo | Por qué |
| --- | --- | --- |
| Última versión | La redirección de `releases/latest`, con `curl -fsSLI -o /dev/null -w '%{url_effective}'` | La API de GitHub limita las consultas sin cuenta |
| Descargar | `curl --proto '=https' --tlsv1.2 -fsSL` con límites de tiempo, y un reintento propio si falla la conexión | Sin `--proto`, una redirección [puede pasar a otro protocolo](https://curl.se/docs/manpage.html). Los límites y `--retry`: mira abajo |
| Verificar | SHA-256 **antes** de descomprimir | Descomprimir ya es confiar |
| Descomprimir | En un temporal dentro del destino | El `mv` final es en el mismo disco |
| Activar | `versions/<v>/` y un enlace relativo `current` | Volver atrás es cambiar un enlace, y vale si se mueve la carpeta |
| Limpiar | Se conserva la activa y la anterior | Volver atrás sin red |
| Sin red | `MI_CLI_ARCHIVE=<archivo>` con su `.sha256` al lado | Redes cerradas y pruebas |

`.tar.gz` antes que `.zip`: `unzip` no está en una imagen mínima de Debian ni en muchos servidores.

**`curl --retry` puede esconder el error.** Con esa opción, curl 8.14.1 sale con `0` ante un 404, una descarga cortada, el disco lleno o la falta de conexión: `curl … || fail` no se entera. Se corrigió [en la 8.15.0](https://curl.se/changes.html) ("fix return code when --retry is used but not triggered"), pero es la versión que trae macOS 27. El `fetch` de la plantilla reintenta sin ella.

**Sin límites, `curl` y `git` esperan para siempre** a un servidor que acepta la conexión y deja de responder. El usuario ve el instalador quieto, sin un error que buscar:

| Con | Límite |
| --- | --- |
| `curl` | `--connect-timeout 15 --speed-limit 1024 --speed-time 30`: se rinde si en 30 segundos llega menos de 1 KB por segundo. No `--max-time`, que corta también una descarga grande que avanza |
| `git` por HTTPS | `GIT_HTTP_LOW_SPEED_LIMIT=1000` y `GIT_HTTP_LOW_SPEED_TIME=60`, exportadas y respetando las del usuario. No valen por SSH |

### Qué protege un SHA-256 y qué no

**Publicado al lado del archivo**, detecta una descarga dañada o incompleta. Si alguien controla el release, cambia los dos: no protege de un origen comprometido. Para eso:

| Opción | Cuándo |
| --- | --- |
| Fijar el SHA-256 en el repo, en `data/` | Descargas de terceros: si el archivo cambia, no se instala |
| Attestation de procedencia ([artifact attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations)) | Lo propio: `gh attestation verify <archivo> -R <usuario>/<repo>` prueba qué repo y qué workflow lo construyeron |
| [Releases inmutables](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases) | Lo propio: después de publicar, ni el tag ni los archivos cambian |

Dilo así en el README. "Verificado con SHA-256" sin más promete algo que no da.

## El comando en el `PATH`

- `~/.local/bin`, que es [lo que recomienda XDG](https://specifications.freedesktop.org/basedir/latest/) para los ejecutables de una persona, con `<PREFIJO>_BIN_DIR` para cambiarlo. Nunca `/usr/local/bin` con `sudo`.
- Es un enlace al clon o a `current`: actualizar no lo toca.
- Antes de crearlo: si hay algo ahí que no es de la herramienta, se detiene **antes de descargar nada**.
- Si `~/.local/bin` no está en el `PATH`, se muestra la línea que falta. No se edita el archivo de arranque sin permiso.
- Si otra copia va antes en el `PATH`, se avisa con su ruta: el usuario creería que actualizó y seguiría usando la otra.

## Actualizar y desinstalar

- **Actualizar es volver a instalar.** Un solo camino que probar.
- **Aviso de versión nueva:** opcional, con una variable para apagarlo, un límite de un par de segundos, mudo sin conexión y nunca con la salida en un pipe. No envía nada más que la consulta.
- **`--uninstall` quita solo lo propio**, comprobado igual que al instalar: el enlace que apunta a lo suyo, las carpetas de versión con su comando dentro, el clon sin cambios. `rmdir` para el resto: solo borra carpetas vacías. La configuración se queda, y se dice dónde.
- Un binario en cuarentena de macOS: `curl` no pone la marca `com.apple.quarantine`, pero un navegador sí. La herramienta **no la quita**: la detecta con `xattr -p` y muestra `xattr -d com.apple.quarantine <ruta>` para que decida el usuario.

## Versiones y publicación

[SemVer](https://semver.org/lang/es/), con el tag `vX.Y.Z`, y [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/). La interfaz pública de un CLI son sus subcomandos, opciones, códigos de salida, variables de entorno y los archivos que lee: quitar uno es una versión mayor.

**La versión vive en el tag y en los lugares que la fijan:** la ref por defecto de `install.sh`, el comando del README y el CHANGELOG. Suben juntos en el mismo commit y un test lo comprueba. `hb-release` los actualiza.

Con clon, publicar es subir el tag. Con release, un workflow que empieza al subir el tag `v*`:

1. **Controles:** el tag tiene la forma `vX.Y.Z`, coincide con la versión del build y con una sección del CHANGELOG, y su commit está en la rama principal.
2. **Build y attestation**, con `id-token: write` y `attestations: write` solo en ese job.
3. **Prueba** del instalador con esos archivos, en cada sistema y arquitectura soportados.
4. **Borrador con todos los archivos y después publicado.** Un release inmutable no acepta archivos nuevos.
5. **Instalar lo publicado** con `curl … | bash`, como un usuario.

[release.yml de testigo](https://github.com/Hacybeyker/testigo/blob/HEAD/.github/workflows/release.yml) hace los cinco. La plantilla no lo trae, porque el build depende de cada proyecto.
