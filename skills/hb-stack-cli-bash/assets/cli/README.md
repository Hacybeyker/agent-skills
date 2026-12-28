# mi-cli

Describe aquí qué hace y para quién.

## Instalar

En macOS o Linux, con `git` y sin `sudo`:

```bash
curl -fsSL https://raw.githubusercontent.com/usuario/mi-cli/v0.1.0/install.sh | bash
```

Deja el proyecto en `~/.local/share/mi-cli` y el comando en `~/.local/bin/mi-cli`. No edita tus archivos de arranque ni pisa lo que no creó. Para ver lo que haría sin cambiar nada, agrega `-s -- --dry-run` al final.

- **Actualizar:** corre el comando de la versión nueva.
- **Desinstalar:** el mismo comando con `-s -- --uninstall`.

## Usar

```bash
mi-cli doctor              # qué hay y qué falta; no cambia nada
mi-cli install --dry-run   # lo que haría
mi-cli install             # configura lo que falta; pregunta antes de cambiar un archivo tuyo
```

## Desarrollo

Funciona con el Bash 3.2 de macOS. Las pruebas usan [bats-core](https://github.com/bats-core/bats-core) y no tocan tu máquina:

```bash
git ls-files -z '*.sh' '*.bash' '*.bats' 'bin/*' | xargs -0 shellcheck
bats tests
```
