#!/usr/bin/env python3
"""Crea un CLI o un instalador de shell nuevo desde la plantilla del perfil, con su nombre y sus prefijos de variables.

- `cli`: bin/, lib/, un módulo de ejemplo, install.sh (clon fijado a un tag), tests con bats, workflow, Dependabot,
  CHANGELOG y README.
- `instalador`: install.sh (release con SHA-256, en POSIX sh), su test de contrato y el workflow.

No pisa nada: si la carpeta de destino existe y no está vacía, se detiene. Arma todo en una carpeta temporal al lado y la
mueve al final: si algo falla, no queda nada a medias. No usa la red ni crea el repo de git.

Uso: python3 -I plantilla.py <cli|instalador> <nombre> [--repo usuario/repo] [--destino carpeta]
Python 3.8 o superior, solo librería estándar.
"""
import argparse
import datetime
import os
import pathlib
import re
import shlex
import shutil
import sys
import tempfile

ASSETS = pathlib.Path(__file__).resolve().parent.parent / "assets"
VARIANTS = ("cli", "instalador")
NAME = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
REPO = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?/[A-Za-z0-9._-]+")
# Los nombres de la plantilla. Se cambian en una sola pasada, así un nombre que los contiene (mi-cli-x) no se repite
TEMPLATE_NAMES = re.compile(r"usuario/mi-cli|mi-cli|mi_cli|MI_CLI|\b2026-01-01\b")


def fail(message, code=1):
    print("✖ %s" % message, file=sys.stderr)
    return code


def replacements(name, repo):
    snake = name.replace("-", "_")
    return {"usuario/mi-cli": repo, "mi-cli": name, "mi_cli": snake, "MI_CLI": snake.upper(),
            "2026-01-01": datetime.date.today().isoformat()}


def render(source, target, names):
    """Copia la plantilla `source` en `target`, con los nombres cambiados en las rutas y en el texto. Lo que empieza con
    un shebang de shell y no es un test de bats queda ejecutable, aunque la skill se haya copiado sin ese permiso."""
    def rename(text):
        return TEMPLATE_NAMES.sub(lambda found: names[found.group(0)], text)

    for path in sorted(source.rglob("*")):
        relative = path.relative_to(source)
        if path.is_dir() or path.name in (".DS_Store",) or "__pycache__" in relative.parts:
            continue
        destination = target / rename(relative.as_posix())
        destination.parent.mkdir(parents=True, exist_ok=True)
        text = rename(path.read_text(encoding="utf-8"))
        destination.write_text(text, encoding="utf-8")
        executable = text.startswith("#!") and path.suffix != ".bats"
        destination.chmod(0o755 if executable else 0o644)


def create(variant, name, repo, target):
    """Crea el proyecto en `target`. Lanza OSError si no puede; entonces no deja nada."""
    target.parent.mkdir(parents=True, exist_ok=True)
    work = pathlib.Path(tempfile.mkdtemp(prefix=".%s." % name, dir=str(target.parent)))
    try:
        project = work / name
        project.mkdir()
        render(ASSETS / variant, project, replacements(name, repo))
        if target.is_dir():
            target.rmdir()  # vacía: ya se comprobó, y rmdir no borra otra cosa
        os.rename(str(project), str(target))
    finally:
        shutil.rmtree(str(work), ignore_errors=True)


def next_steps(variant, name, repo, target, repo_given):
    cd = "cd %s && " % shlex.quote(str(target))
    lines = ["✔ %s (%s) en %s" % (name, variant, target), "", "Pruébalo:"]
    if variant == "cli":
        lines += ["  %s./bin/%s doctor" % (cd, name), "  %sbats tests" % cd]
    else:
        lines += ["  %ssh scripts/test-install.sh" % cd]
    lines += ["", "Después:"]
    if not repo_given:
        lines.append("  - Cambia %s por tu repo: %sgrep -rn %s ." % (repo, cd, repo))
    if variant == "cli":
        lines += ["  - Reemplaza modules/ejemplo.sh por tu primer módulo, y la descripción del README y de bin/%s." % name,
                  "  - Crea el repo y, con todo listo, el tag v0.1.0: es la versión que instala install.sh."]
    else:
        lines += ["  - Publica en cada release %s-<versión>.tar.gz y su .sha256 (el formato, al inicio de install.sh)." % name,
                  "  - En un repo que ya existe, copia los archivos que no tenga: este script no escribe sobre él."]
    lines.append("  - Crea su AGENTS.md con hb-setup.")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("variante", choices=VARIANTS)
    parser.add_argument("nombre", help="el del comando, en kebab-case (por ejemplo mi-herramienta)")
    parser.add_argument("--repo", help="usuario/repo de GitHub (por defecto, usuario/<nombre>, para cambiarlo después)")
    parser.add_argument("--destino", help="la carpeta que se crea (por defecto, ./<nombre>)")
    args = parser.parse_args(argv)
    if not NAME.fullmatch(args.nombre):
        return fail("el nombre va en kebab-case, con minúsculas, números y guiones: %s" % args.nombre, 2)
    if args.repo and not REPO.fullmatch(args.repo):
        return fail("--repo va como usuario/repo: %s" % args.repo, 2)
    repo = args.repo or "usuario/%s" % args.nombre
    target = pathlib.Path(os.path.abspath(os.path.expanduser(args.destino or args.nombre)))
    if os.path.lexists(str(target)) and (not target.is_dir() or target.is_symlink() or any(target.iterdir())):
        return fail("%s ya existe y no es una carpeta vacía: no lo toco. Elige otra con --destino" % target)
    try:
        create(args.variante, args.nombre, repo, target)
    except OSError as error:
        return fail("no se pudo crear %s: %s" % (target, error))
    print(next_steps(args.variante, args.nombre, repo, target, bool(args.repo)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
