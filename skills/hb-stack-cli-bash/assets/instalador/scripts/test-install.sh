#!/bin/sh
# Contrato de install.sh: es la interfaz pública de mi-cli. Corre en un HOME temporal y sin red: un `curl` falso sirve
# dos releases inventados desde una carpeta. Sin dependencias, para que corra también en Alpine.
#
# Uso: sh scripts/test-install.sh [shell con el que se prueba]   (por defecto, sh)
set -eu

shell=${1:-sh}
installer=$(cd "$(dirname "$0")/.." && pwd -P)/install.sh
work=$(cd "$(mktemp -d)" && pwd -P) # la ruta física: en macOS, /tmp y /var son enlaces
trap 'rm -rf "$work"' EXIT

HOME=$work/home
MIRROR=$work/mirror
export HOME MIRROR
unset XDG_DATA_HOME MI_CLI_VERSION MI_CLI_HOME MI_CLI_BIN_DIR MI_CLI_ARCHIVE
home_dir=$HOME/.local/share/mi-cli
link=$HOME/.local/bin/mi-cli
mkdir -p "$HOME" "$MIRROR" "$work/stubs"
PATH=$work/stubs:/usr/bin:/bin:/usr/sbin:/sbin
export PATH

ok() { printf 'ok   %s\n' "$1"; }
fail() {
  printf 'FAIL %s\n' "$1" >&2
  if [ -f "$work/log" ]; then sed 's/^/     /' "$work/log" >&2; fi
  exit 1
}

# expect <código> <nombre> [VAR=valor...] -- [args de install.sh]
expect() {
  expect_code=$1 expect_name=$2 expect_status=0
  shift 2
  expect_env=""
  while [ "$1" != -- ]; do expect_env="$expect_env $1"; shift; done
  shift
  # shellcheck disable=SC2086 # las variables de los tests no llevan espacios
  env $expect_env "$shell" "$installer" "$@" >"$work/log" 2>&1 || expect_status=$?
  [ "$expect_status" = "$expect_code" ] || fail "$expect_name: salió con $expect_status y se esperaba $expect_code"
}

snapshot() {
  (cd "$HOME" && find . | LC_ALL=C sort && find . -type f -exec cksum {} + | LC_ALL=C sort)
}
unchanged() { [ "$(snapshot)" = "$before" ] || fail "$1: cambió algo"; }
version_is() { [ "$("$link" --version)" = "mi-cli $1" ] || fail "$2: no quedó activa la $1"; }

# --- Dos releases inventados y un curl falso -------------------------------------------------------------------------

make_release() {
  mkdir -p "$work/src/mi-cli-$1/bin"
  printf '#!/bin/sh\necho "mi-cli %s"\n' "$1" >"$work/src/mi-cli-$1/bin/mi-cli"
  chmod +x "$work/src/mi-cli-$1/bin/mi-cli"
  tar -czf "$MIRROR/mi-cli-$1.tar.gz" -C "$work/src" "mi-cli-$1"
  if command -v sha256sum >/dev/null; then
    (cd "$MIRROR" && sha256sum "mi-cli-$1.tar.gz" >"mi-cli-$1.tar.gz.sha256")
  else
    (cd "$MIRROR" && shasum -a 256 "mi-cli-$1.tar.gz" >"mi-cli-$1.tar.gz.sha256")
  fi
}
for version in 0.1.0 0.2.0 0.3.0; do make_release "$version"; done
echo 0.1.0 >"$MIRROR/latest"

# Responde a releases/latest y copia lo que haya en $MIRROR; lo demás falla, como un 404.
cat >"$work/stubs/curl" <<'STUB'
#!/bin/sh
# Sin límites de tiempo, un servidor que deja de responder cuelga la instalación: el test lo revisa.
case " $* " in *" --connect-timeout "*" --speed-time "*) ;; *) echo "$*" >>"$MIRROR/sin-limite" ;; esac
# Con $MIRROR/caida, la primera vez no hay conexión.
if [ -f "$MIRROR/caida" ]; then rm "$MIRROR/caida"; exit 6; fi
out="" url=""
while [ $# -gt 0 ]; do
  case "$1" in
    -o) out=$2; shift ;;
    -w | --proto | --connect-timeout | --speed-limit | --speed-time) shift ;;
    -*) ;;
    *) url=$1 ;;
  esac
  shift
done
case "$url" in
  https://github.com/usuario/mi-cli/releases/latest)
    printf 'https://github.com/usuario/mi-cli/releases/tag/v%s' "$(cat "$MIRROR/latest")" ;;
  https://github.com/usuario/mi-cli/releases/download/v*/*) cp "$MIRROR/${url##*/}" "$out" 2>/dev/null || exit 22 ;;
  *) exit 22 ;;
esac
STUB
chmod +x "$work/stubs/curl"

# --- El contrato -----------------------------------------------------------------------------------------------------

# El Bash 3.2 de macOS toma los bytes de una letra con tilde pegada a $VAR como parte del nombre: va con ${VAR}.
if LC_ALL=C grep -nE '\$[A-Za-z_][A-Za-z0-9_]*[^[:print:][:space:]]' "$installer" >"$work/log"; then
  fail "hay una variable pegada a un carácter no ASCII"
fi
ok "ninguna variable va pegada a un carácter no ASCII"

before=$(snapshot)
expect 0 "--help" -- --help
expect 2 "opción desconocida" -- --no-existe
expect 2 "versión inválida" MI_CLI_VERSION=../x --
expect 1 "versión que no existe" MI_CLI_VERSION=9.9.9 --
expect 0 "--uninstall sin nada instalado" -- --uninstall
[ -z "$(find "$HOME" -name '*mi-cli*')" ] || fail "un intento fallido dejó algo"
rm -rf "$HOME/.local"
unchanged "ayuda, errores y desinstalar sin nada"
ok "ayuda, opción desconocida (2) y versión que no existe (1), sin dejar nada"

for bytes in 600 5000 "$(($(wc -c <"$installer") - 12))"; do
  head -c "$bytes" "$installer" | "$shell" >/dev/null 2>&1 || true
  unchanged "descarga cortada en $bytes bytes"
done
ok "una descarga cortada no ejecuta nada"

cp "$MIRROR/mi-cli-0.1.0.tar.gz.sha256" "$work/bueno"
printf '%064d  mi-cli-0.1.0.tar.gz\n' 0 >"$MIRROR/mi-cli-0.1.0.tar.gz.sha256"
expect 1 "SHA-256 incorrecto" --
[ -z "$(find "$HOME" -name '*mi-cli*')" ] || fail "con un SHA-256 incorrecto quedó algo instalado"
cp "$work/bueno" "$MIRROR/mi-cli-0.1.0.tar.gz.sha256"
ok "un SHA-256 incorrecto no instala nada"

touch "$MIRROR/caida"
"$shell" <"$installer" >"$work/log" 2>&1 || fail "por un pipe, como curl … | sh, con una caída de la conexión"
version_is 0.1.0 "por un pipe"
grep -q "no está en tu PATH" "$work/log" || fail "no avisó que la carpeta no está en el PATH"
before=$(snapshot)
expect 0 "segunda corrida" --
unchanged "segunda corrida"
ok "se instala por un pipe, aunque se caiga la conexión una vez, y la segunda corrida no cambia nada"
[ ! -e "$MIRROR/sin-limite" ] || fail "hay descargas sin límite de tiempo: $(cat "$MIRROR/sin-limite")"
ok "ninguna descarga espera para siempre"

echo mio >"$home_dir/notas.txt" # lo ajeno que haya en la carpeta sobrevive a todo lo que sigue
mkdir -p "$home_dir/versions/mia"
echo 0.2.0 >"$MIRROR/latest"
expect 0 "actualizar" --
version_is 0.2.0 "actualizar"
[ "$(readlink "$home_dir/current")" = versions/0.2.0 ] || fail "current no es un enlace relativo a la versión"
expect 0 "volver a la anterior" MI_CLI_VERSION=v0.1.0 --
version_is 0.1.0 "volver a la anterior"
expect 0 "sin red" MI_CLI_ARCHIVE="$MIRROR/mi-cli-0.3.0.tar.gz" --
version_is 0.3.0 "sin red"
[ ! -e "$home_dir/versions/0.2.0" ] || fail "quedaron más versiones que la activa y la anterior"
[ -d "$home_dir/versions/0.1.0" ] || fail "no conservó la versión anterior"
ok "actualiza, vuelve a la anterior e instala un archivo sin red"

expect 0 "--uninstall" -- --uninstall
[ ! -L "$link" ] || fail "--uninstall dejó el enlace"
[ "$(find "$home_dir" | LC_ALL=C sort | tr '\n' ' ')" = "$home_dir $home_dir/notas.txt $home_dir/versions $home_dir/versions/mia " ] ||
  fail "--uninstall no dejó solo lo ajeno"
rm -rf "$HOME/.local"
expect 0 "instalar de nuevo" --
expect 0 "--uninstall" -- --uninstall
[ ! -e "$home_dir" ] || fail "--uninstall dejó $home_dir"
ok "--uninstall quita solo lo suyo"

mkdir -p "$(dirname "$link")"
for foreign in archivo enlace; do
  if [ "$foreign" = archivo ]; then echo mio >"$link"; else ln -s /no/existe "$link"; fi
  before=$(snapshot)
  expect 1 "un $foreign ajeno al instalar" --
  unchanged "un $foreign ajeno al instalar"
  expect 0 "un $foreign ajeno al desinstalar" -- --uninstall
  unchanged "un $foreign ajeno al desinstalar"
  if [ "$foreign" = enlace ]; then [ "$(readlink "$link")" = /no/existe ] || fail "cambió un enlace ajeno"; fi
  rm -f "$link"
done
mkdir -p "$HOME/otra"
ln -s /no/existe "$HOME/otra/current"
expect 1 "un current ajeno al instalar" MI_CLI_HOME="$HOME/otra" --
expect 0 "un current ajeno al desinstalar" MI_CLI_HOME="$HOME/otra" -- --uninstall
[ "$(readlink "$HOME/otra/current")" = /no/existe ] || fail "cambió un current ajeno"
ok "un archivo y un enlace roto ajenos quedan intactos"

printf '#!/bin/sh\n' >"$work/stubs/mi-cli"
chmod +x "$work/stubs/mi-cli"
expect 0 "otra copia en el PATH" PATH="$PATH:$HOME/.local/bin" --
grep -q "otra copia.*$work/stubs/mi-cli" "$work/log" || fail "no avisó de otra copia que va antes en el PATH"
ok "avisa si otra copia va antes en el PATH"
