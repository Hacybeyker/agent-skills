#!/usr/bin/env python3
"""Arma la sección `## DoD` de AGENTS.md con lo que de verdad hace fallar un PR, sin inventar herramientas.

- Con CI: lee los workflows (.github/workflows/*.yml), las acciones compuestas locales que invocan
  (`uses: ./.github/actions/<nombre>`) y los workflows reutilizables (`uses: ./.github/workflows/<archivo>`, los de
  `workflow_call`), y junta las tareas de verificación que corren: lint, formato, análisis estático, tests, cobertura y el
  build. Las que no pueden hacer fallar un PR o no se pueden correr en local (una cobertura con mínimo 0, un análisis que
  necesita el token de un servicio externo, un reporte) van en una línea aparte, con el motivo.
  De los pasos de shell toma las herramientas de verificación y los scripts propios del repo, en el orden del CI y sin
  repetir los que corren en dos jobs. Lo que prepara el runner (instalar, clonar, `export PATH`, `--version`) no cuenta;
  lo que depende del runner y lo que no reconoce se nombra en esa línea aparte, nunca se calla. Los pasos de shell de un
  workflow que no corre en un PR ni en un push a una rama (por tag, manual, programado) no cuentan.
- Sin CI, o si no reconoce ningún paso suyo: lo arma desde el build, en este orden: el formateador (si está configurado),
  los linters y el análisis estático configurados, los tests (si existen) y el build del artefacto principal. Sin nada de
  eso, compilar. En un proyecto de shell: `shellcheck` solo si ya lo usa, los tests de bats y los de contrato y, sin nada
  de eso, la sintaxis. Lleva una línea de origen ("DoD derivado del build; el proyecto no tiene CI").

La forma (S2): el formateador en su propia invocación y, después, una sola invocación con todos los checks, los tests y
el build (en Gradle, `./gradlew a:check b:test c:assemble`: así el formateo y los checks nunca corren en paralelo). Cada
comando empieza con `cd <ruta del proyecto> && …`. Un comando con un pipe o un `for` va en su propio paso, porque
`perf.py cerrar --dod` corre por separado lo que está unido con `&&`. No agrega herramientas, tests ni CI: eso es de
`## Modernización`.

Uso: python3 -I dod.py [--repo .]
Python 3.8 o superior, solo librería estándar.
"""
import argparse
import json
import os
import pathlib
import re
import shlex
import subprocess
import sys

WORKFLOWS = (".github/workflows",)
YAML = ("*.yml", "*.yaml")
# Tareas de Gradle que no verifican nada (publican, suben, limpian o generan reportes)
GRADLE_SKIP = re.compile(r"(?:^|:)(?:clean|publish\w*|upload\w*|appDistribution\w*|firebase\w*|dependencyUpdates|"
                         r"dependencies|tasks|help|wrapper|properties|signingReport|bundle\w*Release\w*|"
                         r"assemble\w*Release\w*AndroidTest)$")
GRADLE_REPORT = re.compile(r"(?:^|:)(?:kover\w*Report\w*|jacoco\w*Report\w*|\w+HtmlReport|\w+XmlReport)$", re.I)
GRADLE_COVERAGE = re.compile(r"(?:^|:)(?:koverVerify\w*|jacoco\w*CoverageVerification\w*|\w*CoverageVerification)$",
                             re.I)
GRADLE_EXTERNAL = re.compile(r"(?:^|:)(?:sonar\w*|sonarqube\w*|codecov\w*|coveralls\w*|snyk\w*|dependencyCheck\w*)$",
                             re.I)
GRADLE_FORMATTERS = (("org.jlleitschuh.gradle.ktlint", "ktlintFormat"), ("ktlint", "ktlintFormat"),
                     ("com.diffplug.spotless", "spotlessApply"), ("spotless", "spotlessApply"),
                     ("com.ncorti.ktfmt", "ktfmtFormat"), ("ktfmt", "ktfmtFormat"))
EXTERNAL_TOOLS = re.compile(r"\b(sonar\w*|codecov|coveralls|snyk|deepsource|codacy|codeclimate)\b", re.I)
COVERAGE_ZERO = re.compile(r"minBound\s*\(\s*0\s*\)|minValue\s*=\s*0\b|minimum\s*=\s*(?:\"0(?:\.0+)?\"|0(?:\.0+)?)\b|"
                           r"minimum\s*=\s*BigDecimal\(\s*\"?0(?:\.0+)?\"?\s*\)", re.I)
# Los comandos de shell del CI, por su primera palabra. Preparar el runner no es verificar:
SHELL_PREPARE = re.compile(
    r"^(?:apt|apt-get|brew|dnf|yum|apk|pacman|choco|winget|snap|corepack|nvm|asdf|mise|sdkmanager|rustup|pip3?|pipx|gem|"
    r"gh|git|mkdir|chmod|chown|cp|mv|rm|ln|touch|curl|wget|tar|unzip|gunzip|zip|install|sleep|wait)(?=\s|$)|"
    r"^docker\s+(?:login|pull|info|buildx\s+create|compose\s+(?:up|pull|down))\b|"
    r"^python3?\s+-m\s+(?:venv|virtualenv|pip|ensurepip)\b|^uv\s+(?:sync|pip|venv|python|tool)\b|"
    r"^poetry\s+(?:install|config|lock)\b|^cargo\s+(?:install|fetch|login)\b|^go\s+(?:install|get|mod)\b|"
    r"^(?:flutter|dart)\s+(?:pub|config|precache|doctor|upgrade)\b|^pre-commit\s+install\b|"
    r"^(?:npx|(?:npm|pnpm|yarn|bun)(?:\s+(?:exec|dlx|x))?)\s+(?:--\s+)?playwright\s+install\b|"
    r"^yarn$|^(?:npm|pnpm|yarn|bun|bundle)\s+(?:i|ci|add|install|set|config)(?=\s|$)|"
    r"^(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?(?:install|setup|release|upload)(?=[\s:_-]|$)|"
    r"^make\s(?:.*\s)?(?:install|setup|release|upload)(?=[\s:_-]|$)|"
    r"^(?:ba|z)?sh\s+<\(\s*curl\b|^(?:ba|da|z|k)?sh$|(?<![\w-])(?:deploy|publish|login)(?![\w-])")
# Muestra algo o prepara la sesión: ni verifica ni prepara
SHELL_QUIET = re.compile(
    r"^(?:echo|printf|cat|ls|pwd|head|tail|sed|awk|tr|cut|wc|sort|uniq|tee|date|uname|whoami|env|export|unset|set|shopt|"
    r"source|\.|trap|true|:|local|readonly|declare|which|type|umask|ulimit|exit|return|break|continue|read|for|select|"
    r"case|done|fi|esac|\}|\{|\))(?=[\s;)]|$)|^command\s+-v\b|"
    r"^git\s+(?:-\S+\s+(?:\S+\s+)?)*(?:ls-files|log|status|show|rev-parse|describe|config|branch|tag)\b|"
    r"^[A-Za-z_]\w*\+?=(?:\$\(.*\)|\"[^\"]*\"|'[^']*'|\([^)]*\)|\S*)$|(?:\s(?:--version|-version|--help)|"
    r"^(?:go|flutter|docker)\s+version)$|(?:^|/)gradlew?(?=\s|$)", re.S)
# Compara o busca algo: solo quien lo escribió sabe si vale en local
SHELL_ASSERT = re.compile(r"^(?:test|\[\[?|\(\(|e?grep|diff|cmp)(?=\s|$)|^git\s+diff\s.*--(?:exit-code|quiet|check)\b")
SHELL_VERIFY = re.compile(
    r"^(?:shellcheck|shfmt|checkbashisms|bats|shellspec|agentskills|actionlint|yamllint|markdownlint(?:-cli2)?|hadolint|"
    r"zizmor|pre-commit|ruff|mypy|pytest|flake8|black|isort|pylint|pyright|tox|nox|swiftlint|xcodebuild|swift|cargo|go|"
    r"flutter|dart|make|bundle|npm|pnpm|yarn|npx|bun|bunx|eslint|prettier|tsc|vitest|jest|mvn|dotnet)(?=\s|$)|"
    r"^(?:ba|da|z|k)?sh\s+-n\b|^(?:uv|poetry)\s+run\b|^python3?\s+(?:-\w+\s+)*-m\s+\w")
SHELL_INTERPRETER = re.compile(r"^(?:python3?|bash|sh|dash|zsh|node|ruby|perl)$")
# Un script que instala o publica (`install.sh`, `apt-install.sh`), pero no el que lo prueba (`test_install.sh`)
SHELL_INSTALLER = re.compile(r"^(?!.*(?:test|check|verif|valid|lint))(?:.*[-_.])?"
                             r"(?:install|uninstall|setup|bootstrap|deploy|publish|release|upload)(?:[-_.]|$)", re.I)
# Lo que va delante del comando: una palabra del shell, `sudo`, `VAR=valor`, `timeout 60`, `xargs -0`, `find … -exec`
SHELL_PREFIX = re.compile(
    r"^(?:(?:then|do|else|elif|if|while|until|time|exec|sudo|!|\{|\()(?=\s|$)|env(?=\s+[A-Za-z_]\w*=)|"
    r"[A-Za-z_]\w*=(?:\"[^\"]*\"|'[^']*'|[^\s\"'()]*)(?=\s+\S)|timeout\s+(?:-\S+\s+)*\S+(?=\s)|"
    r"xargs\s+(?:-[nPLIsd]\s*\S+\s+|-\S+\s+)*(?=[^\s-])|find\s.*?\s-exec(?:dir)?(?=\s))\s*", re.S)
# Un trozo de un comando: entre comillas, un `$(…)`, una redirección con `&`, un operador, un comentario o una letra
SHELL_TOKEN = re.compile(
    r"'[^']*'|\"(?:\\.|\$\((?:[^()]|\([^()]*\))*\)|\$(?!\()|[^\"\\$])*\"|\$\((?:[^()]|\([^()]*\))*\)|`[^`]*`|\\.|"
    r"\d*[<>]&[\d-]*|&>>?|&&|\|\||;;|[;&|]|[ \t]#[^\n]*|.", re.S)
SHELL_START = r"(?:^|[;&|({!]|\b(?:do|then|else|time)\b)\s*"
SHELL_OPEN = re.compile(SHELL_START + r"(?:for|while|until|select|if|case)\b|\(\)\s*\{|^\{(?=\s|$)")
SHELL_CLOSE = re.compile(SHELL_START + r"(?:done|fi|esac|\})(?=[\s;)&|]|$)")
HEREDOC = re.compile(r"(?<!<)<<(?!<)-?\s*\\?(['\"]?)(\w+)\1")
# Lo que existe igual en la máquina de cualquiera; cualquier otra variable sin definir es del CI
SHELL_LOCAL = {"HOME", "PWD", "OLDPWD", "PATH", "TMPDIR", "USER", "SHELL", "LANG", "IFS", "RANDOM", "SECONDS", "HOSTNAME",
               "UID", "EUID", "BASH_VERSION"}
SHEBANG = re.compile(r"^#!\s*\S*?(?:/|\s)(?:-\S+\s+)*((?:ba|da|a|z|k)?sh)\b")
SHELL_CONTRACT = re.compile(r"^(?:tests?|run[-_]?tests?|test[-_](?!helper|lib|common|util)[\w-]+|[\w-]+[-_]test)"
                            r"\.(?:sh|bash)$")
SHELL_TEST = re.compile(r"\b(?:bats|pytest|unittest|tests?|spec)\b|\btest[-_]|[-_]tests?\b", re.I)
SHELL_LINT = re.compile(r"\b(?:shellcheck|shfmt|ruff|mypy|\w*lint)\b|\bsh\s+-n\b")
SHELL_MANY = 10  # con más archivos, el comando los pide a git en lugar de nombrarlos uno por uno
OTHER_BUILDS = ("pom.xml", "go.mod", "Cargo.toml", "Package.swift")
NODE_VERIFY = ("format:check", "lint", "typecheck", "type-check", "check", "test", "build")
NODE_FORMAT = ("format", "fmt", "prettier")


def read(path):
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def yaml_scalar(value):
    """El valor de un `run:` de una línea: sin las comillas de YAML o, si no las tiene, sin el comentario final."""
    if value[:1] == "'":
        return re.match(r"'((?:[^']|'')*)", value).group(1).replace("''", "'")
    if value[:1] == '"':
        return re.sub(r"\\(.)", lambda found: {"n": "\n", "t": "\t"}.get(found.group(1), found.group(1)),
                      re.match(r'"((?:\\.|[^"\\])*)', value).group(1))
    return re.sub(r"\s+#.*$", "", value)


def yaml_steps(text):
    """Los pasos de un workflow o de una acción compuesta, en orden: [(comando de su `run:` o None, referencia de su
    `uses: ./…` o None, bloque del paso, [carpetas de los artefactos que el job ya descargó])]. Lectura por líneas (sin
    PyYAML): run en una línea o en un bloque `|`/`>`."""
    lines = text.splitlines()
    steps, artifacts = [], []
    index = 0
    while index < len(lines):
        line = lines[index]
        step_start = index
        found = re.match(r"^(\s*(?:-\s+)?)run:\s*(.*)$", line)
        used = re.match(r"^\s*(?:-\s+)?uses:\s*['\"]?([^'\"\s#]+)", line)
        if used and used.group(1).startswith("./"):
            steps.append((None, used.group(1).rstrip("/"), step_block(lines, step_start), []))
        elif used and "/download-artifact@" in used.group(1):
            artifacts += re.findall(r"(?m)^\s*path:\s*['\"]?(?:\./)?([^'\"\s#]+?)/?['\"]?\s*(?:#.*)?$",
                                    step_block(lines, step_start))
        elif re.match(r"^\s*steps:", line):
            artifacts = []  # otro job: no ve los artefactos que descargó el anterior
        if not found:
            index += 1
            continue
        indent, value = len(found.group(1)), found.group(2).strip()
        if value[:1] in ("|", ">"):
            body, index = [], index + 1
            while index < len(lines) and (not lines[index].strip() or len(lines[index]) - len(lines[index].lstrip())
                                          > indent):
                body.append(lines[index].strip())
                index += 1
            command = (" " if value[0] == ">" else "\n").join(part for part in body if part and part[0] != "#")
        else:
            command, index = yaml_scalar(value), index + 1
        if command:
            steps.append((command, None, step_block(lines, step_start), list(artifacts)))
    return steps


def step_block(lines, at):
    """El texto del paso de `lines[at]` (desde su `-` hasta el siguiente paso del mismo nivel): para ver su `env`."""
    start = at
    while start > 0 and not re.match(r"^\s*-\s", lines[start]):
        start -= 1
    indent = len(lines[start]) - len(lines[start].lstrip())
    end = start + 1
    while end < len(lines) and (not lines[end].strip() or len(lines[end]) - len(lines[end].lstrip()) > indent):
        end += 1
    return "\n".join(lines[start:end])


def runs_on_pr(text):
    """¿El workflow corre en un PR o en un push a una rama? Uno que solo corre por tag, a mano o programado no."""
    found = re.search(r"(?m)^(?:on|'on'|\"on\")\s*:[ \t]*(.*)$", text)
    if not found:
        return True
    if found.group(1).split("#")[0].strip():
        return bool(re.search(r"\b(?:push|pull_request\w*|merge_group)\b", found.group(1)))
    events = re.split(r"(?m)^[^\s#-]", text[found.end():])[0]
    if re.search(r"(?m)^[ \t]*(?:-\s+)?(?:pull_request\w*|merge_group)\b", events):
        return True
    push = re.search(r"(?m)^([ \t]*)(?:-\s+)?push\b.*\n?((?:\1[ \t]+.*\n?|[ \t]*\n)*)", events)
    return bool(push) and not (re.search(r"\btags(?:-ignore)?:", push.group(0)) and "branches" not in push.group(0))


def ci_commands(repo):
    """([(comando, archivo, bloque, artefactos, ¿corre en un PR?)], [archivos leídos]) de los workflows, con los pasos de
    lo local que invocan en su lugar."""
    files = [path for folder in WORKFLOWS for pattern in YAML for path in sorted((repo / folder).glob(pattern))]
    seen, out = set(), []

    def visit(path, on_pr):
        if path in seen or not path.is_file() or repo not in path.parents:
            return
        seen.add(path)
        for command, ref, block, artifacts in yaml_steps(read(path)):
            if command:
                out.append((command, path.relative_to(repo).as_posix(), block, artifacts, on_pr))
                continue
            target = (repo / ref).resolve()
            for candidate in [target] if target.suffix in (".yml", ".yaml") else [target / "action.yml",
                                                                                  target / "action.yaml"]:
                visit(candidate, on_pr)

    # Primero los que corren en un PR: un workflow_call que invoca uno de ellos también corre en el PR
    for on_pr in (True, False):
        for path in files:
            if on_pr is False or runs_on_pr(read(path)):
                visit(path, on_pr)
    return out, sorted(path.relative_to(repo).as_posix() for path in seen)


def gradle_tasks(command):
    """Las tareas de las invocaciones de Gradle de un comando (sin las opciones)."""
    tasks = []
    command = re.sub(r"\$\{\{.*?\}\}", "$CI", command)  # `-Dtoken=${{ secrets.X }}` es una opción, no una tarea
    for line in command.replace("\\\n", " ").splitlines():
        for chunk in re.split(r"&&|;|\|\|", line):
            try:
                words = shlex.split(chunk)
            except ValueError:
                words = chunk.split()
            for position, word in enumerate(words):
                if re.search(r"(?:^|/)gradlew?$", word):
                    rest = words[position + 1:]
                    skip = False
                    for item in rest:
                        if skip:
                            skip = False
                            continue
                        if item.startswith("-"):
                            skip = item in ("-x", "--exclude-task", "-p", "--project-dir", "-c", "--settings-file")
                            continue
                        if re.fullmatch(r"[\w:.-]+", item):
                            tasks.append(item)
                    break
    return tasks


def build_files(repo):
    return [path for pattern in ("build.gradle", "build.gradle.kts", "*/build.gradle", "*/build.gradle.kts",
                                 "*/*/build.gradle", "*/*/build.gradle.kts", "gradle/libs.versions.toml",
                                 "settings.gradle", "settings.gradle.kts")
            for path in sorted(repo.glob(pattern))]


def gradle_formatter(repo):
    text = "\n".join(read(path) for path in build_files(repo))
    return next((task for plugin, task in GRADLE_FORMATTERS if plugin in text), None)


def coverage_zero(repo):
    return any(COVERAGE_ZERO.search(read(path)) for path in build_files(repo))


def classify_gradle(tasks, repo, external):
    """([verificación en orden], [(tarea, motivo)] fuera del DoD)."""
    keep, out = [], []
    zero = coverage_zero(repo)
    for task in tasks:
        if task in keep or any(task == name for name, _ in out):
            continue
        if GRADLE_SKIP.search(task):
            continue
        if re.search(r"(?:^|:)(?:ktlintFormat|spotlessApply|ktfmtFormat|formatKotlin)$", task):
            continue  # el formateador va en su propia invocación
        if GRADLE_EXTERNAL.search(task) or (task in external):
            out.append((task, "necesita %s, el token de un servicio externo: no se corre en local" % external.get(
                task, "un token del CI")))
        elif GRADLE_REPORT.search(task):
            out.append((task, "genera un reporte: no puede hacer fallar un PR"))
        elif GRADLE_COVERAGE.search(task) and zero:
            out.append((task, "la cobertura mínima configurada es 0: no puede hacer fallar un PR"))
        else:
            keep.append(task)
    return sorted(keep, key=task_rank), out


def task_rank(task):
    """El orden de la invocación única: análisis (lint, formato verificado, estático), tests y cobertura, y el build.
    Dentro de cada grupo, el orden del CI (sorted es estable)."""
    name = task.rsplit(":", 1)[-1]
    if re.match(r"(?:assemble|build|bundle|package)", name, re.I):
        return 2
    if re.search(r"test|kover|jacoco|coverage", name, re.I):
        return 1
    return 0


def shell_split(text, marks):
    """`text` partido por los operadores `marks` que están fuera de comillas y de `$(…)`, sin los comentarios."""
    parts = [""]
    for token in SHELL_TOKEN.findall(text):
        if token in marks:
            parts.append("")
        elif not re.match(r"[ \t]#", token):
            parts[-1] += token
    return [part.strip() for part in parts if part.strip()]


def shell_units(command):
    """Los comandos de un paso, en orden: cada línea se parte por `&&` y `;`; un `for`, un `if`, un `while`, una función o
    un heredoc van enteros, con sus saltos de línea."""
    text = re.sub(r"(&&|\|\||(?<!\|)\|)[ \t]*\n", r"\1 ", re.sub(r"[ \t]*\\\n", " ", command))
    units, depth, end = [], 0, None
    for line in text.splitlines():
        inside = depth > 0 or end is not None
        if end is None:
            bare = re.sub(r"'[^']*'|\"(?:\\.|[^\"\\])*\"", "''", line)
            depth = max(0, depth + len(SHELL_OPEN.findall(bare)) - len(SHELL_CLOSE.findall(bare)))
            here = HEREDOC.search(line)
            end = here.group(2) if here else None
        elif line.strip() == end:
            end = None
        if inside:
            units[-1] += "\n" + line
        elif depth or end is not None or SHELL_OPEN.search(line):
            units.append(line)
        else:
            units += shell_split(line, ("&&", ";"))
    return units


def shell_kind(command, folder, loops):
    """Qué hace un comando simple: "verifica", "instala" (un instalador del repo), "prepara", "calla" (muestra algo),
    "comprueba" (compara algo) o "desconocido"."""
    text, before = command.strip(), None
    while text != before:
        before, text = text, SHELL_PREFIX.sub("", text, count=1)
    if not text or SHELL_QUIET.search(text):
        return "calla"
    first = re.match(r"\"[^\"]*\"|'[^']*'|\S+", text).group(0)
    word, rest = first.strip("'\""), text[len(first):]
    if re.match(r"/|\$|~|\.?venv/|node_modules/", word):  # /usr/bin/python3, .venv/bin/pytest
        text = word.rsplit("/", 1)[-1] + rest
    for kind, pattern in (("calla", SHELL_QUIET), ("comprueba", SHELL_ASSERT), ("prepara", SHELL_PREPARE),
                          ("verifica", SHELL_VERIFY)):
        if pattern.search(text):
            return kind
    script = word
    if SHELL_INTERPRETER.match(text.split()[0]):
        script = next((item.strip("'\"") for item in rest.split() if not item.startswith("-")), "")
    looped = loops.get(script.strip("${}")) if script.startswith("$") else None
    if looped is not None:
        return "verifica" if any(own_file(folder, item) for item in looped) else "desconocido"
    if own_file(folder, script):
        return "instala" if SHELL_INSTALLER.match(script.rsplit("/", 1)[-1]) else "verifica"
    if script[:1] in ("$", "/", "~") and SHELL_INSTALLER.match(script.rsplit("/", 1)[-1]):
        return "prepara"  # el instalador de una herramienta que el paso acaba de descargar
    return "prepara" if re.search(r"(?:^|\s)sudo\s", command) else "desconocido"  # con sudo, configura el runner


def own_file(folder, name):
    """¿`name` (una ruta o un patrón relativos) es un archivo del proyecto?"""
    if not name or name.startswith(("/", "~", "$", "-")):
        return False
    try:
        return any(path.is_file() for path in folder.glob(re.sub(r"^(?:\./)+", "", name)))
    except (ValueError, NotImplementedError, IndexError):
        return False


def ci_only(text, block, artifacts, assigned):
    """Por qué un comando no corre igual en local, o None: usa algo que solo existe en el runner."""
    found = re.search(r"\$\{\{\s*(.*?)\s*\}\}", text)
    if found:
        return "depende de `%s`, que solo existe en el CI" % found.group(1)
    bare = "".join(token for token in SHELL_TOKEN.findall(text) if token[0] != "'")
    names = [first or second for first, second in re.findall(
        r"(?<!\\)\$(?:\{([A-Za-z_]\w*)(?!\w|:?[-=+])[^}]*\}|([A-Za-z_]\w*))", bare)]
    own = set(re.findall(r"(?:^|[\s;(])([A-Za-z_]\w*)=", bare)) | set(re.findall(r"\bfor\s+(\w+)", bare)) | {
        name for group in re.findall(r"\bread\s+((?:-\w+\s+|\w+\s*)+)", bare) for name in group.split()}
    for name in names:
        if name in assigned:
            return "usa `$%s`, que el paso calcula antes: complétalo a mano" % name
        if name not in own and name not in SHELL_LOCAL:
            return "depende de `$%s`, que define el CI: complétalo a mano si aplica en local" % name
    for path in artifacts:
        if re.search(r"(?<![\w./-])(?:\./)?%s(?![\w.-])" % re.escape(path), text):
            return "usa `%s`, un artefacto que el CI descarga de otro job" % path
    secret = next((name for name in re.findall(r"secrets\.(\w+)", block) if name != "GITHUB_TOKEN"), None)
    if secret:
        return "necesita el secreto `%s` del CI: no se corre en local" % secret
    if re.search(r"(?m)^\s*(?:-\s+)?continue-on-error:\s*true\b", block):
        return "el CI la deja fallar (`continue-on-error`): no puede hacer fallar un PR"
    if re.search(r"\|\|\s*(?:true|:|echo\b[^;|&]*)\s*$", text):
        return "ignora su propio error: no puede hacer fallar un PR"
    return None


def in_one_line(unit, folder):
    """El comando listo para una línea del DoD, o None si hay que copiarlo a mano. Un `for` o un `if` va como `bash -ec`,
    que se detiene en el primer error igual que el CI; también lo que corre en otra carpeta."""
    lines = [shell_split(line, ()) for line in unit.splitlines()]
    text = ""
    for part in (line[0] for line in lines if line):
        glue = "" if not text else " " if re.search(r"(?:\b(?:do|then|else)|[{(;|&])$", text) else "; "
        text += glue + part
    text = re.sub(r"(?<![\w./-])(?:python|/usr(?:/local)?/bin/python3?)(?=\s)", "python3", text)
    if "`" in text or HEREDOC.search(unit) or re.search(r"(?:^|[;\s])case\s", text):
        return None
    if folder != ".":
        text = "cd %s; %s" % (shlex.quote(folder), text)
    return "bash -ec %s" % shlex.quote(text) if folder != "." or SHELL_OPEN.search(unit) else text


def shell_steps(command, block, artifacts, repo):
    """([comandos de verificación], [(lo que no entra, motivo)]) de los comandos de shell de un paso del CI."""
    keep, out, doubts, installs, assigned = [], [], [], False, set()
    where = re.search(r"(?m)^\s*(?:-\s+)?working-directory:\s*['\"]?(?:\./)?([^'\"\s#]+)", block)
    folder = where.group(1).rstrip("/") if where else "."
    title = re.search(r"(?m)^\s*(?:-\s+)?name:\s*(.+?)\s*$", block)
    title = "«%s»" % title.group(1).strip("'\"") if title else None
    language = re.search(r"(?m)^\s*(?:-\s+)?shell:\s*['\"]?(\w+)", block)
    if language and language.group(1) not in ("bash", "sh"):
        return [], [(title or "`%s`" % one_line(command).replace("`", "'"),
                     "no es un paso de shell (%s): complétalo a mano si verifica algo" % language.group(1))]
    for unit in shell_units(command):
        moved = re.fullmatch(r"cd\s+['\"]?(?:\./)?([^'\"\s]+)['\"]?", unit)
        if moved:
            folder = os.path.normpath(os.path.join(folder, moved.group(1)))
            continue
        body = HEREDOC.split(unit)[0] if HEREDOC.search(unit) else unit
        loops = {name: items.split() for name, items in re.findall(r"\bfor\s+(\w+)\s+in\s+([^;\n]*)", body)}
        kinds = {shell_kind(part, repo / folder, loops) for part in shell_split(body, ("&&", "||", "|", ";", "&", "\n"))}
        name = title if title and ("\n" in unit or "`" in unit) else "`%s`" % one_line(unit).replace("`", "'")
        installs = installs or "prepara" in kinds
        if "instala" in kinds:
            out.append((name, "instala o publica: no es un paso del DoD"))
        elif "verifica" in kinds or "desconocido" in kinds:
            reason, line = ci_only(unit, block, artifacts, assigned), in_one_line(unit, folder)
            if not reason and re.match(r"[~/$]|\.\.(?:/|$)", folder):
                reason = "corre fuera del proyecto (`%s`)" % folder
            if reason:
                out.append((name, reason))
            elif "verifica" not in kinds:
                out.append((name, "no lo reconozco: complétalo a mano si verifica algo"))
            elif line is None:
                out.append((name, "no cabe en una línea: complétalo a mano"))
            else:
                keep.append(line)
        elif "comprueba" in kinds:
            doubts.append((name, "no lo reconozco: complétalo a mano si verifica algo"))
        assigned |= set(re.findall(r"(?m)^\s*(?:export\s+)?([A-Za-z_]\w*)=", body))
    # un `test` junto a una instalación comprueba lo que se acaba de instalar: es parte de preparar el runner
    return keep, out + ([] if installs else doubts)


def from_ci(repo):
    commands, files = ci_commands(repo)
    if not files:
        return None
    tasks, external, other, skipped = [], {}, [], []
    for command, _, block, artifacts, on_pr in commands:
        secret = re.search(r"secrets\.(\w+)", block)
        found = gradle_tasks(command)
        if found:
            if secret or EXTERNAL_TOOLS.search(command):
                for task in found:
                    if EXTERNAL_TOOLS.search(task) or (secret and EXTERNAL_TOOLS.search(block)):
                        external[task] = secret.group(1) if secret else "un token"
            tasks += found
        tool = EXTERNAL_TOOLS.search(command) if not found else None
        if tool:
            skipped.append(("`%s`" % one_line(command), "necesita el token de %s: no se corre en local" % tool.group(1)))
        elif on_pr:
            keep, out = shell_steps(command, block, artifacts, repo)
            other += keep
            skipped += out
    keep, out = classify_gradle(tasks, repo, external)
    return {"gradle": keep, "otros": list(dict.fromkeys(other)), "archivos": files,
            "fuera": [("`%s`" % task, why) for task, why in out] + list(dict.fromkeys(skipped)),
            "origen": "los pasos de verificación del CI (%s)" % ", ".join(files)}


def one_line(text):
    return " ".join(text.split())[:100]


def android_app_modules(repo):
    out = []
    for path in build_files(repo):
        if path.name.startswith("build.gradle") and re.search(r"com\.android\.application|android\.application",
                                                              read(path)):
            module = path.parent.relative_to(repo).as_posix()
            out.append("" if module == "." else ":" + module.replace("/", ":"))
    return out


def project_files(repo):
    """Los archivos del proyecto, con la ruta relativa: los de git (también los nuevos sin registrar) o, sin git, los de
    las carpetas que no son ocultas ni de dependencias."""
    try:
        done = subprocess.run(["git", "-C", str(repo), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=60)
        names = done.stdout.decode("utf-8", "replace").split("\0") if done.returncode == 0 else []
    except (OSError, subprocess.SubprocessError):
        names = []
    if not any(names):
        names = [path.relative_to(repo).as_posix() for path in repo.rglob("*")]
        names = [name for name in names if not re.search(r"(?:^|/)(?:\.[^/]+|node_modules|venv|vendor)/", name)]
    return sorted({name for name in names if name and (repo / name).is_file()})


def shell_scripts(repo):
    """([(ruta, intérprete)] de los scripts de shell, [rutas de los *.bats]), por la extensión o por el shebang."""
    scripts, bats = [], []
    for name in project_files(repo):
        base = name.rsplit("/", 1)[-1]
        if base.endswith(".bats"):
            bats.append(name)
            continue
        if base in ("gradlew", "mvnw") or not (base.endswith((".sh", ".bash")) or "." not in base):
            continue
        try:
            with open(str(repo / name), "rb") as stream:
                head = stream.readline(200).decode("utf-8", "replace")
        except OSError:
            continue
        found = SHEBANG.match(head)
        if found or base.endswith((".sh", ".bash")):
            shell = found.group(1) if found else "bash"  # una biblioteca sin shebang la carga un script
            scripts.append((name, "sh" if shell in ("sh", "dash", "ash") else shell))
    return scripts, bats


def many(names, command, repo, one_by_one=False):
    """`command` sobre los archivos: nombrados o, si son muchos y hay git, pedidos a git (así entran los nuevos)."""
    if len(names) <= SHELL_MANY or not (repo / ".git").exists():
        if one_by_one:
            return " && ".join("%s %s" % (command, shlex.quote(name)) for name in names)
        return "%s %s" % (command, " ".join(shlex.quote(name) for name in names))
    patterns = sorted({"*" + pathlib.PurePath(name).suffix if pathlib.PurePath(name).suffix else name for name in names})
    return "git ls-files -z %s | xargs -0 %s%s" % (" ".join(shlex.quote(item) for item in patterns),
                                                   "-n 1 " if one_by_one else "", command)


def from_shell(repo):
    """([comandos], ¿tiene tests?) de un proyecto de shell sin CI, con lo que el proyecto ya usa; ([], False) si no hay
    scripts."""
    scripts, bats = shell_scripts(repo)
    names = [name for name, _ in scripts]
    steps = []
    directive = re.compile(r"(?m)^\s*#\s*shellcheck\s+\w[\w-]*=")
    if names and ((repo / ".shellcheckrc").is_file() or any(directive.search(read(repo / name)) for name in names)):
        steps.append(many(names, "shellcheck", repo))
    folders = sorted({name.rpartition("/")[0] or "." for name in bats})
    tests = ["bats %s" % " ".join(shlex.quote(folder) for folder in folders)] if folders else []
    for name, shell in scripts:
        if SHELL_CONTRACT.match(name.rsplit("/", 1)[-1]):
            path = shlex.quote(name if "/" in name else "./" + name)
            tests.append(path if os.access(str(repo / name), os.X_OK) else "%s %s" % (shell, shlex.quote(name)))
    if not steps + tests:
        for shell in sorted({shell for _, shell in scripts}):
            steps.append(many([name for name, own in scripts if own == shell], "%s -n" % shell, repo, one_by_one=True))
    return steps + tests, bool(tests)


def from_build(repo, no_ci="el proyecto no tiene CI"):
    """Sin CI: el formateador, los linters y el análisis configurados, los tests y el build del artefacto principal."""
    if (repo / "gradlew").is_file() or build_files(repo):
        text = "\n".join(read(path) for path in build_files(repo))
        apps = android_app_modules(repo)
        tasks = []
        if re.search(r"ktlint", text):
            tasks.append("ktlintCheck")
        if re.search(r"detekt", text):
            tasks.append("detekt")
        if re.search(r"spotless", text):
            tasks.append("spotlessCheck")
        if apps and re.search(r"\blint(?:Options)?\s*\{", text):
            tasks += ["%s:lintDebug" % app for app in apps]
        has_tests = any(repo.glob("**/src/test")) or any(repo.glob("**/src/test*/**/*.kt")) or any(
            repo.glob("**/src/test*/**/*.java"))
        if has_tests:
            tasks.append("testDebugUnitTest" if apps else "test")
        tasks += ["%s:assembleDebug" % app for app in apps] if apps else ["assemble"]
        return {"gradle": tasks, "otros": [], "fuera": [], "tests": has_tests,
                "origen": "DoD derivado del build; %s%s" % (no_ci, "" if has_tests else " ni tests")}
    package = repo / "package.json"
    if package.is_file():
        try:
            scripts = json.loads(read(package) or "{}").get("scripts") or {}
        except (ValueError, AttributeError):
            scripts = {}
        manager = "pnpm" if (repo / "pnpm-lock.yaml").is_file() else "yarn" if (repo / "yarn.lock").is_file() else "npm"
        run = (lambda name: "%s run %s" % (manager, name)) if manager == "npm" else (lambda name: "%s %s" % (manager, name))
        formatter = next((run(name) for name in NODE_FORMAT if name in scripts), None)
        verify = [run(name) for name in NODE_VERIFY if name in scripts]
        has_tests = "test" in scripts
        if not verify:
            verify = [run("build")] if "build" in scripts else ["node --check %s" % (
                "index.js" if (repo / "index.js").is_file() else "<archivo de entrada>")]
        return {"formato": formatter, "otros": [" && ".join(verify)], "gradle": [], "fuera": [], "tests": has_tests,
                "origen": "DoD derivado del build; %s%s" % (no_ci, "" if has_tests else " ni tests")}
    if (repo / "pyproject.toml").is_file() or any(repo.glob("*.py")):
        config = read(repo / "pyproject.toml")
        steps = []
        formatter = "ruff format ." if "ruff" in config else "black ." if "black" in config else None
        if "ruff" in config:
            steps.append("ruff check .")
        if "mypy" in config:
            steps.append("mypy .")
        has_tests = (repo / "tests").is_dir() or any(repo.glob("test_*.py"))
        if has_tests:
            steps.append("python3 -m pytest" if "pytest" in config else "python3 -m unittest discover -s tests")
        steps.append("python3 -m compileall -q .")
        return {"formato": formatter, "otros": [" && ".join(steps)], "gradle": [], "fuera": [], "tests": has_tests,
                "origen": "DoD derivado del build; %s%s" % (no_ci, "" if has_tests else " ni tests")}
    steps, has_tests = from_shell(repo) if not any((repo / name).is_file() for name in OTHER_BUILDS) else ([], False)
    if steps:
        return {"formato": None, "otros": steps, "gradle": [], "fuera": [], "tests": has_tests,
                "origen": "DoD derivado de los scripts; %s" % (
                    no_ci if has_tests else "%s, build ni tests: %s" % (
                        no_ci, "solo analiza los scripts" if "shellcheck" in steps[0] else "valida la sintaxis"))}
    return {"formato": None, "otros": ["<comando que compila o ejecuta el proyecto>"], "gradle": [], "fuera": [],
            "tests": False, "origen": "%s, build ni tests: completa el comando que lo compila" % no_ci}


def grouped(checks):
    """Los comandos en pasos: los simples seguidos van unidos con `&&`; uno con un pipe, un `||` o un `for` va solo,
    porque `perf.py cerrar --dod` parte cada paso por `&&`."""
    steps, alone = [], True
    for check in checks:
        special = check.startswith("bash -ec ") or len(shell_split(check, ("|", "||", ";", "&"))) > 1
        if alone or special:
            steps.append([])
        steps[-1].append(check)
        alone = special
    return [" && ".join(step) for step in steps]


def step_label(command):
    """"Checks", "Tests" o "Checks y tests". Un linter que revisa los tests sigue siendo un check."""
    tests = {bool(SHELL_TEST.search(part)) and not SHELL_LINT.search(part) for part in shell_split(command, ("&&",))}
    return "Checks y tests" if len(tests) == 2 else "Tests" if tests == {True} else "Checks"


def dod(repo):
    """La sección `## DoD` como texto, lista para AGENTS.md."""
    repo = pathlib.Path(repo).resolve()
    data = from_ci(repo)
    if not data:
        data = from_build(repo)
    elif not data["gradle"] and not data["otros"]:  # el plan B, sin callar lo que el CI corre y no reconocí
        no_steps = "no reconocí ningún paso de verificación en el CI (%s)" % ", ".join(data["archivos"])
        data = dict(from_build(repo, no_steps), fuera=data["fuera"])
    cd = "cd %s && " % shlex.quote(str(repo))
    steps = []
    formatter = data.get("formato") if "formato" in data else (gradle_formatter(repo) if data["gradle"] else None)
    if formatter and data["gradle"] and not formatter.startswith(("./", "gradle")):
        formatter = "./gradlew %s" % formatter
    if formatter:
        steps.append(("Formato", formatter))
    checks = grouped((["./gradlew %s" % " ".join(data["gradle"])] if data["gradle"] else []) + data["otros"])
    for number, command in enumerate(checks):
        label = "Checks, tests y build, en una sola invocación" if data["gradle"] and number == 0 else \
            "Checks, tests y build" if len(checks) == 1 else step_label(command)
        steps.append((label, command))
    lines = ["## DoD", "", "Antes de dar una tarea por terminada, en este orden:", ""]
    lines += ["%d. %s: `%s%s`" % (number, label, cd, command) for number, (label, command) in enumerate(steps, 1)]
    lines.append("")
    if data["fuera"]:
        lines.append("Fuera del DoD: %s." % "; ".join("%s (%s)" % (name, why) for name, why in data["fuera"]))
    lines.append("Origen: %s." % data["origen"])
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--repo", default=".", help="la raíz del proyecto (por defecto, la carpeta actual)")
    args = parser.parse_args(argv)
    repo = pathlib.Path(args.repo)
    if not repo.is_dir():
        print("✖ %s no es una carpeta" % repo, file=sys.stderr)
        return 2
    sys.stdout.write(dod(repo))
    return 0


if __name__ == "__main__":
    sys.exit(main())
