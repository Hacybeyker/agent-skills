#!/usr/bin/env python3
"""Corre los tests de unittest en paralelo: reparte las clases de test entre varios procesos y resume como unittest.

Da el mismo resultado que `python3 -m unittest discover -s tests`, en menos tiempo: cada clase corre entera en un
proceso, en el mismo orden interno, y los procesos toman la clase siguiente apenas terminan la suya (primero las clases
con más tests). Los tracebacks de lo que falla salen al final, completos.

Uso: scripts/run_tests.py [-s tests] [-j PROCESOS] [-v] [--parte N/M | --listar] [--desde BASE | CLASE…]
     (CLASE es un nombre como test_perf.CompareTest; sin clases, corre todas)

Con --parte 1/2 corre la mitad de las clases y con --parte 2/2, la otra: así el CI las reparte entre dos máquinas.
--listar no corre nada: imprime las clases, una por línea.

Con --desde (por ejemplo --desde origin/main) corre solo los módulos de test que puede afectar lo que cambió desde que
la rama se separó de BASE, incluido lo que no tiene commit. El CI lo usa en macOS, donde las máquinas son lentas y
escasas; en Linux corre siempre todo. Un módulo se ve afectado si cambió él, un test que importa o una skill que nombran:

- skills/<skill>/ y tests/fixtures/<skill>-…: los módulos que nombran esa skill, o que recorren todas.
- scripts/<archivo>: los que nombran ese archivo.
- Los .md de la raíz: ninguno. Los tests que los leen comparan textos, que dan lo mismo en cualquier sistema.
- Cualquier otra cosa (las utilidades de los tests, este script, el workflow, un archivo nuevo): todos.

Python 3.8 o superior, solo librería estándar.
"""
import argparse
import io
import multiprocessing
import os
import re
import subprocess
import sys
import time
import unittest

SKILL = re.compile(r"(?<![\w-])hb-[a-z]+(?:-[a-z]+)*(?![\w-])")
IMPORT = re.compile(r"(?m)^\s*(?:from|import)\s+(\w+)")


def iter_cases(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from iter_cases(item)
        else:
            yield item


def collect(start, names):
    """{"módulo.Clase": cantidad de tests} en el orden en que unittest las descubre, y los módulos que no importan."""
    sys.path.insert(0, start)
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromNames(names) if names else loader.discover(start, top_level_dir=start)
    groups, broken = {}, []
    for case in iter_cases(suite):
        cls = type(case)
        if cls.__module__ == "unittest.loader":  # un módulo que no se pudo importar: se corre aquí para mostrar el error
            broken.append(case)
            continue
        name = "%s.%s" % (cls.__module__, cls.__qualname__)
        groups[name] = groups.get(name, 0) + 1
    return groups, broken


def changed_paths(base):
    """Lo que cambió desde el merge-base con `base`, con lo que no tiene commit y los archivos nuevos. Un archivo movido
    cuenta en sus dos rutas."""
    def git(*args):
        result = subprocess.run(["git"] + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                universal_newlines=True, encoding="utf-8")
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip() or "git %s falló" % " ".join(args))
        return result.stdout
    root = git("rev-parse", "--show-toplevel").strip()
    merge_base = git("merge-base", base, "HEAD").strip()
    paths = git("-C", root, "diff", "--name-only", "--no-renames", "-z", merge_base).split("\0")
    paths += git("-C", root, "ls-files", "--others", "--exclude-standard", "-z").split("\0")
    return sorted({path for path in paths if path})


def affected_modules(start, paths):
    """(módulos de test que puede afectar un cambio en `paths`, None), o (None, la ruta que obliga a correr todos)."""
    texts = {}
    for name in sorted(os.listdir(start)):
        if name.startswith("test") and name.endswith(".py"):
            with open(os.path.join(start, name), encoding="utf-8") as handle:
                texts[name[:-3]] = handle.read()
    skills = {name: set(SKILL.findall(text)) for name, text in texts.items()}
    imports = {name: set(IMPORT.findall(text)) & set(texts) for name, text in texts.items()}
    selected = set()
    for path in paths:
        parts = path.split("/")
        if len(parts) == 1 and path.endswith(".md"):
            continue
        if len(parts) > 2 and parts[0] == "skills":
            selected |= {name for name in texts if parts[1] in skills[name] or '"skills").iterdir()' in texts[name]}
        elif len(parts) > 3 and parts[:2] == ["tests", "fixtures"] and parts[2].startswith("hb-"):
            selected |= {name for name in texts if any((parts[2] + "-").startswith(skill + "-") for skill in skills[name])}
        elif len(parts) == 2 and parts[0] == "tests" and parts[1][:-3] in texts:
            selected.add(parts[1][:-3])
        elif len(parts) == 2 and parts[0] == "scripts" and parts[1] != os.path.basename(__file__):
            using = {name for name in texts if parts[1] in texts[name]}
            if not using:
                return None, path
            selected |= using
        else:
            return None, path
    # Quien importa un test afectado usa sus clases base y sus datos: también se ve afectado.
    pending = list(selected)
    while pending:
        current = pending.pop()
        new = {name for name in texts if current in imports[name]} - selected
        selected |= new
        pending += new
    return sorted(selected), None


def part(text):
    """"1/2" → (1, 2)."""
    match = re.match(r"([1-9]\d*)/([1-9]\d*)$", text)
    if not match or int(match.group(1)) > int(match.group(2)):
        raise argparse.ArgumentTypeError("se espera N/M, con N entre 1 y M: %s" % text)
    return int(match.group(1)), int(match.group(2))


def run_group(job):
    """Corre una clase entera en este proceso. Devuelve (nombre, corridos, fallos, errores, omitidos, salida, segundos)."""
    start, name, verbosity = job
    if start not in sys.path:
        sys.path.insert(0, start)
    began = time.time()
    stream = io.StringIO()
    try:
        suite = unittest.TestLoader().loadTestsFromName(name)
    except Exception as error:  # la clase desapareció o su módulo no importa en este proceso
        return name, 0, 0, 1, 0, "ERROR al cargar %s: %r\n" % (name, error), time.time() - began
    result = unittest.TextTestRunner(stream=stream, verbosity=verbosity).run(suite)
    failed = len(result.failures) + len(result.unexpectedSuccesses)
    return (name, result.testsRun, failed, len(result.errors), len(result.skipped), stream.getvalue(),
            time.time() - began)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("-s", "--start", default="tests", help="la carpeta de los tests (por defecto tests)")
    parser.add_argument("-j", "--procesos", type=int, default=0,
                        help="cuántos procesos (por defecto, uno por núcleo, hasta 8)")
    parser.add_argument("-v", "--verbose", action="store_true", help="una línea por test, como unittest -v")
    parser.add_argument("--desde", metavar="BASE", help="solo los módulos que puede afectar lo que cambió desde BASE")
    parser.add_argument("--parte", metavar="N/M", type=part, help="solo la parte N de las M en que se reparten las clases")
    parser.add_argument("--listar", action="store_true", help="imprime las clases que correría, sin correrlas")
    parser.add_argument("clases", nargs="*", help="solo estas clases (módulo.Clase)")
    args = parser.parse_args(argv)
    if args.desde and args.clases:
        parser.error("--desde y las clases no van juntos")
    start = os.path.abspath(args.start)
    began = time.time()
    notes = sys.stderr if args.listar else sys.stdout
    wanted = args.clases
    if args.desde:
        try:
            modules, reason = affected_modules(start, changed_paths(args.desde))
        except RuntimeError as error:
            print("✖ No se pudo saber qué cambió desde %s: %s" % (args.desde, error), file=sys.stderr)
            return 2
        if modules is None:
            print("Todos los módulos: cambió %s" % reason, file=notes, flush=True)
        elif not modules:
            print("Ningún test que correr: lo que cambió desde %s no afecta a ninguno" % args.desde, file=notes)
            return 0
        else:
            print("Solo los %d módulos que puede afectar lo que cambió desde %s: %s"
                  % (len(modules), args.desde, " ".join(modules)), file=notes, flush=True)
            wanted = modules
    groups, broken = collect(start, wanted)
    order = sorted(groups, key=lambda item: -groups[item])
    if args.parte:  # alternando, cada parte lleva clases grandes y chicas
        order = order[args.parte[0] - 1::args.parte[1]]
        if groups and not order and not broken:
            print("Ninguna clase en la parte %d/%d: son %d en total" % (args.parte + (len(groups),)), file=notes)
            return 0
    if args.listar:
        print("\n".join(order))
        return 0
    workers = max(1, min(args.procesos or min(os.cpu_count() or 2, 8), len(order) or 1))
    verbosity = 2 if args.verbose else 1
    ran = failures = errors = skipped = 0
    reports = []
    if broken:
        stream = io.StringIO()
        result = unittest.TextTestRunner(stream=stream, verbosity=verbosity).run(unittest.TestSuite(broken))
        ran, errors = result.testsRun, len(result.errors)
        reports.append(stream.getvalue())
    jobs = [(start, name, verbosity) for name in order]
    done = 0
    with multiprocessing.get_context("spawn").Pool(workers) as pool:
        for name, count, failed, erred, omitted, output, seconds in pool.imap_unordered(run_group, jobs):
            done += 1
            ran, failures, errors, skipped = ran + count, failures + failed, errors + erred, skipped + omitted
            if failed or erred:
                reports.append(output)
                mark = "✖"
            else:
                mark = "·"
            if args.verbose:
                print(output.split("\n----------------------------------------------------------------------")[0].rstrip())
            print("%s %s (%d tests, %.1f s) [%d/%d]" % (mark, name, count, seconds, done, len(jobs)), flush=True)
    for output in reports:
        print("\n" + output.rstrip())
    print("\n" + "-" * 70)
    print("Ran %d tests in %.3fs (%d procesos)" % (ran, time.time() - began, workers))
    if not ran:
        print("\nNO TESTS RAN")
        return 5
    if failures or errors:
        parts = ["failures=%d" % failures] if failures else []
        parts += ["errors=%d" % errors] if errors else []
        parts += ["skipped=%d" % skipped] if skipped else []
        print("\nFAILED (%s)" % ", ".join(parts))
        return 1
    print("\nOK" + (" (skipped=%d)" % skipped if skipped else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
