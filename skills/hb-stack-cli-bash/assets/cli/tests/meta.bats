#!/usr/bin/env bats
# Reglas del proyecto que ninguna herramienta revisa.

load test_helper

setup() {
  setup_env
  cd "$REPO_ROOT" || return 1
}

@test "install.sh, el README y el CHANGELOG tienen la misma version" {
  version="$(sed -n 's/.*{MI_CLI_REF:-v\([^}]*\)}.*/\1/p' install.sh)"
  [ -n "$version" ]
  [ "$(sed -n 's/^## \[\([0-9][^]]*\)\].*/\1/p' CHANGELOG.md | head -n 1)" = "$version" ]
  for file in install.sh README.md; do
    urls="$(grep -o 'usuario/mi-cli/v[0-9][^/]*/install.sh' "$file" | sort -u)"
    [ "$urls" = "usuario/mi-cli/v$version/install.sh" ]
  done
}

@test "los nombres de los tests van en ASCII" {
  run -1 bash -c "LC_ALL=C grep -h '^@test' tests/*.bats | LC_ALL=C grep '[^[:print:]]'"
}

# Con Bash 3.2, un [[ ]] que falla a mitad de un test no lo hace fallar; un comando negado con !, en ninguna version.
@test "ninguna comprobacion puede fallar en silencio" {
  # shellcheck disable=SC2016 # $ es de la expresion regular
  run -1 bash -c 'grep -nE "^[[:space:]]*(\[\[|!) " tests/*.bats | grep -v "|| false$"'
}

# El Bash 3.2 de macOS toma los bytes de una letra con tilde pegada a $VAR como parte del nombre: va con ${VAR}.
@test "ninguna variable va pegada a un caracter no ASCII" {
  run -1 env LC_ALL=C grep -nE '\$[A-Za-z_][A-Za-z0-9_]*[^[:print:][:space:]]' install.sh bin/* lib/*.sh modules/*.sh
}
