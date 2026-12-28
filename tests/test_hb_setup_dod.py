"""hb-setup 1.3.0: el DoD refleja lo que corre el CI o, sin CI, lo que el build tiene (S1), con la forma que `perf.py
cerrar --dod` sabe correr (S2); la sección de rendimiento de hb-performance se conserva y se revisa sin reescribirla
(S3), y los archivos locales de las herramientas de IA quedan fuera de git sin tocar .gitignore (S4). Datos inventados."""
import importlib.util
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from helpers import ENV, ROOT, commit_all, init_repo, run, write

SKILL = ROOT / "skills" / "hb-setup"
DOD = SKILL / "scripts" / "dod.py"
CONTEXTO = SKILL / "scripts" / "contexto.py"
PERF = ROOT / "skills" / "hb-performance" / "scripts" / "perf.py"

CI = """name: CI
on: [pull_request]
jobs:
  verificar:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: ./.github/actions/verificar
      - name: Tests
        run: ./gradlew testDebugUnitTest --stacktrace
      - name: Cobertura
        run: ./gradlew koverXmlReport koverVerify
      - name: Análisis externo
        run: ./gradlew sonar
        env:
          SONAR_TOKEN: ${{ secrets.SONAR_TOKEN }}
  build:
    uses: ./.github/workflows/build.yml
"""
ACTION = """name: Verificar
runs:
  using: composite
  steps:
    - name: Lint
      shell: bash
      run: |
        ./gradlew ktlintCheck detekt \\
          :app:lintDebug
"""
REUSABLE = """on:
  workflow_call:
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - run: ./gradlew :app:assembleDebug
      - run: ./gradlew publishToMavenLocal
"""
APP_BUILD = ('plugins {\n    id("com.android.application")\n    id("org.jlleitschuh.gradle.ktlint")\n'
             '    id("org.jetbrains.kotlinx.kover")\n}\n\nkover { reports { verify { rule { minBound(0) } } } }\n')


def load_perf():
    spec = importlib.util.spec_from_file_location("perf_para_s2", str(PERF))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class DodBase(unittest.TestCase):
    def setUp(self):
        self.repo = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.repo), True)

    def dod(self):
        result = run([sys.executable, "-I", DOD, "--repo", self.repo], self.repo)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def commands(self, text):
        prefix = "cd %s && " % self.repo.resolve()
        out = []
        for line in text.splitlines():
            if re.match(r"\d+\. ", line):
                command = line.split("`", 1)[1].rsplit("`", 1)[0]
                self.assertTrue(command.startswith(prefix), command)  # S2: todos empiezan con cd a la ruta
                out.append(command[len(prefix):])
        self.assertTrue(out, text)  # la sección nunca sale sin pasos
        return out

    def outside(self, text):
        return next((line for line in text.splitlines() if line.startswith("Fuera del DoD:")), "")

    def workflow(self, steps, name="ci.yml", on="on: [pull_request]", jobs=""):
        """Un workflow con un job y esos pasos (cada uno, el texto YAML de su contenido)."""
        body = "\n".join("      - " + step.strip("\n").replace("\n", "\n        ") for step in steps)
        write(self.repo / ".github" / "workflows" / name,
              "name: CI\n%s\njobs:\n  uno:\n    runs-on: ubuntu-latest\n    steps:\n%s\n%s" % (on, body, jobs))


class DodFromCiTest(DodBase):
    """S1: con CI, el DoD junta lo que corren los workflows, las acciones compuestas locales y los workflow_call."""

    def setUp(self):
        super().setUp()
        write(self.repo / ".github" / "workflows" / "ci.yml", CI)
        write(self.repo / ".github" / "workflows" / "build.yml", REUSABLE)
        write(self.repo / ".github" / "actions" / "verificar" / "action.yml", ACTION)
        write(self.repo / "app" / "build.gradle.kts", APP_BUILD)
        write(self.repo / "gradlew", "#!/bin/sh\n")

    def test_lee_la_accion_compuesta_y_el_workflow_reutilizable(self):
        text = self.dod()
        commands = self.commands(text)
        self.assertEqual(commands[0], "./gradlew ktlintFormat")  # S2: el formateador, en su propia invocación
        self.assertEqual(commands[1], "./gradlew ktlintCheck detekt :app:lintDebug testDebugUnitTest :app:assembleDebug")
        self.assertEqual(len(commands), 2)  # S2: una sola invocación con checks, tests y build
        self.assertNotIn("publishToMavenLocal", text)
        self.assertIn(".github/actions/verificar/action.yml", text)
        self.assertIn(".github/workflows/build.yml", text)

    def test_lo_que_no_puede_hacer_fallar_un_pr_va_aparte_con_el_motivo(self):
        text = self.dod()
        outside = next(line for line in text.splitlines() if line.startswith("Fuera del DoD:"))
        self.assertIn("`koverVerify` (la cobertura mínima configurada es 0", outside)
        self.assertIn("`sonar` (necesita SONAR_TOKEN", outside)
        self.assertIn("`koverXmlReport` (genera un reporte", outside)
        self.assertNotIn("koverVerify", self.commands(text)[1])

    def test_una_cobertura_con_minimo_real_entra_al_dod(self):
        write(self.repo / "app" / "build.gradle.kts", APP_BUILD.replace("minBound(0)", "minBound(80)"))
        self.assertIn("koverVerify", self.commands(self.dod())[1])

    def test_perf_cerrar_dod_lo_corre_tal_cual(self):
        """S2 ↔ P2: el DoD que escribe hb-setup es el que `perf.py cerrar --dod` lee: el formateador primero y solo, y
        después una sola invocación."""
        write(self.repo / "AGENTS.md", "# Demo\n\n%s\n## Git\n\n- Conventional Commits\n" % self.dod())
        steps, skipped, applied, unresolved = load_perf().dod_plan(self.repo)
        self.assertEqual([step["formato"] for step in steps], [True, False])
        self.assertTrue(steps[1]["comando"].endswith(":app:lintDebug testDebugUnitTest :app:assembleDebug"))
        self.assertEqual((skipped, applied, unresolved), ([], [], []))  # "Fuera del DoD" y "Origen" solo informan


class DodWithoutCiTest(DodBase):
    """S1: sin CI, el DoD nunca queda vacío: sale del build, con su línea de origen, sin agregar nada."""

    def test_con_formateador_y_tests(self):
        write(self.repo / "gradlew", "#!/bin/sh\n")
        write(self.repo / "app" / "build.gradle.kts", APP_BUILD)
        write(self.repo / "app" / "src" / "test" / "kotlin" / "AppTest.kt", "class AppTest\n")
        text = self.dod()
        self.assertEqual(self.commands(text), ["./gradlew ktlintFormat",
                                               "./gradlew ktlintCheck testDebugUnitTest :app:assembleDebug"])
        self.assertIn("Origen: DoD derivado del build; el proyecto no tiene CI.", text)

    def test_sin_tests_el_dod_es_compilar(self):
        write(self.repo / "gradlew", "#!/bin/sh\n")
        write(self.repo / "app" / "build.gradle.kts", 'plugins { id("com.android.application") }\n')
        text = self.dod()
        self.assertEqual(self.commands(text), ["./gradlew :app:assembleDebug"])
        self.assertIn("Origen: DoD derivado del build; el proyecto no tiene CI ni tests.", text)

    def test_un_script_sin_build_valida_la_sintaxis(self):
        write(self.repo / "instalar.sh", "#!/bin/sh\necho hola\n")
        text = self.dod()
        self.assertEqual(self.commands(text), ["sh -n instalar.sh"])  # el intérprete, el de su shebang
        self.assertIn("valida la sintaxis", text)

    def test_varios_scripts_de_bash_en_la_raiz(self):
        for name in ("principal.sh", "instalar.sh", "quitar.sh"):
            write(self.repo / name, "#!/usr/bin/env bash\necho hola\n")
        self.assertEqual(self.commands(self.dod()), ["bash -n instalar.sh && bash -n principal.sh && bash -n quitar.sh"])

    def test_node_con_el_gestor_del_lockfile(self):
        write(self.repo / "package.json", '{"scripts": {"format": "prettier -w .", "lint": "eslint .", '
                                          '"test": "vitest", "build": "vite build"}}')
        write(self.repo / "pnpm-lock.yaml", "lockfileVersion: 9\n")
        self.assertEqual(self.commands(self.dod()), ["pnpm format", "pnpm lint && pnpm test && pnpm build"])


JOB_MACOS = """  dos:
    runs-on: macos-latest
    steps:
      - name: Tests con el Bash del sistema
        run: |
          export PATH="/bin:$PATH"
          bash --version | head -n 1
          bats tests
          /usr/bin/python3 scripts/revisar.py
"""


class DodShellCiTest(DodBase):
    """1.9.0: de los pasos de shell del CI entran las herramientas de verificación y los scripts propios, en su orden; lo
    demás se nombra con su motivo y nunca se calla."""

    def setUp(self):
        super().setUp()
        write(self.repo / "scripts" / "revisar.py", "print('ok')\n")
        write(self.repo / "scripts" / "test_install.sh", "#!/usr/bin/env bash\ntrue\n")
        write(self.repo / "install.sh", "#!/usr/bin/env bash\ntrue\n")

    def test_un_cli_de_shell_deja_fuera_la_preparacion_y_no_repite_entre_jobs(self):
        self.workflow([
            "uses: actions/checkout@v7",
            "name: Herramientas\nrun: |\n  python -m venv .venv\n  .venv/bin/pip install --quiet shellcheck-py==1.0\n"
            '  echo "$PWD/.venv/bin" >> "$GITHUB_PATH"',
            'name: bats\nrun: |\n  git clone --quiet --branch "$BATS_VERSION" https://example.com/bats.git '
            '"$RUNNER_TEMP/bats"\n  test "$(git -C "$RUNNER_TEMP/bats" rev-parse HEAD)" = "$BATS_COMMIT"\n'
            '  "$RUNNER_TEMP/bats/install.sh" "$HOME/.local"',
            "run: git ls-files -z '*.sh' '*.bats' | xargs -0 --no-run-if-empty shellcheck",
            "run: bats tests",
            "run: python scripts/revisar.py # en paralelo",
        ], jobs=JOB_MACOS)
        text = self.dod()
        self.assertEqual(self.commands(text), [
            "git ls-files -z '*.sh' '*.bats' | xargs -0 --no-run-if-empty shellcheck",  # con un pipe: en su propio paso
            "bats tests && python3 scripts/revisar.py"])
        self.assertIn("1. Checks: `", text)
        self.assertIn("2. Checks y tests: `", text)
        self.assertEqual(self.outside(text), "")
        self.assertIn("Origen: los pasos de verificación del CI (.github/workflows/ci.yml).", text)

    def test_un_bucle_corre_como_en_el_ci_y_se_detiene_en_el_primer_error(self):
        self.workflow(['run: |\n  for item in uno dos; do # cada una\n    shellcheck "$item"\n  done',
                       "run: python scripts/revisar.py", "run: scripts/test_install.sh"])
        commands = self.commands(self.dod())
        self.assertEqual(commands, ["bash -ec 'for item in uno dos; do shellcheck \"$item\"; done'",
                                    "python3 scripts/revisar.py && scripts/test_install.sh"])
        fails_first = commands[0].replace("shellcheck", "test dos =")
        self.assertNotEqual(subprocess.run(["bash", "-c", "true && " + fails_first]).returncode, 0)

    def test_un_bucle_sobre_scripts_propios(self):
        self.workflow(['run: for t in scripts/test_*.sh; do bash "$t"; done'])
        self.assertEqual(self.commands(self.dod()), ["bash -ec 'for t in scripts/test_*.sh; do bash \"$t\"; done'"])

    def test_lo_que_depende_del_runner_va_aparte_con_el_motivo(self):
        self.workflow([
            "uses: actions/download-artifact@v8\nwith:\n  name: paquete\n  path: dist",
            'env:\n  BASE_REF: ${{ github.base_ref }}\nrun: python scripts/revisar.py "origin/$BASE_REF"',
            "run: scripts/test_install.sh ${{ matrix.os }}",
            "run: bash scripts/test_install.sh dist",
            'run: shellcheck "$RUNNER_TEMP/otro.sh"',
            "env:\n  CLAVE: ${{ secrets.CLAVE }}\nrun: scripts/test_install.sh --remoto",
            "continue-on-error: true\nrun: shellcheck -o all install.sh",
            "run: shellcheck viejo.sh || true",
            'run: |\n  version=$(cat VERSION)\n  scripts/test_install.sh "$version"',
            "run: ./install.sh",
            "run: shellcheck install.sh",
        ])
        text = self.dod()
        self.assertEqual(self.commands(text), ["shellcheck install.sh"])
        outside = self.outside(text)
        for expected in ('`python scripts/revisar.py "origin/$BASE_REF"` (depende de `$BASE_REF`',
                         "`scripts/test_install.sh ${{ matrix.os }}` (depende de `matrix.os`",
                         "`bash scripts/test_install.sh dist` (usa `dist`, un artefacto",
                         '`shellcheck "$RUNNER_TEMP/otro.sh"` (depende de `$RUNNER_TEMP`',
                         "`scripts/test_install.sh --remoto` (necesita el secreto `CLAVE`",
                         "`shellcheck -o all install.sh` (el CI la deja fallar",
                         "`shellcheck viejo.sh || true` (ignora su propio error",
                         '`scripts/test_install.sh "$version"` (usa `$version`, que el paso calcula antes',
                         "`./install.sh` (instala o publica"):
            self.assertIn(expected, outside)

    def test_el_artefacto_de_un_job_no_afecta_a_otro(self):
        self.workflow(["uses: actions/download-artifact@v8\nwith:\n  path: dist"], jobs=(
            "  dos:\n    runs-on: ubuntu-latest\n    steps:\n      - run: shellcheck dist/a.sh\n"))
        self.assertEqual(self.commands(self.dod()), ["shellcheck dist/a.sh"])

    def test_lo_que_no_reconoce_se_nombra(self):
        self.workflow([
            "run: shellcheck install.sh",
            "run: revisor-raro --todo src",
            "name: Letras con tilde\nrun: |\n  if grep -n 'á' install.sh; then\n    echo no\n    exit 1\n  fi",
            "name: Con heredoc\nrun: |\n  python3 - <<'EOF'\n  import sys\n  shellcheck = 1\n  EOF",
            "run: grep -q hola README.md",
        ])
        text = self.dod()
        self.assertEqual(self.commands(text), ["shellcheck install.sh"])
        outside = self.outside(text)
        for name in ("`revisor-raro --todo src`", "«Letras con tilde»", "«Con heredoc»", "`grep -q hola README.md`"):
            self.assertIn("%s (no lo reconozco: complétalo a mano" % name, outside)

    def test_si_no_reconoce_ninguno_usa_el_plan_b_y_lo_dice(self):
        self.workflow(["run: revisor-raro --todo src"])
        text = self.dod()
        self.assertEqual(self.commands(text), ["bash scripts/test_install.sh"])
        self.assertIn("`revisor-raro --todo src` (no lo reconozco", self.outside(text))
        self.assertIn("Origen: DoD derivado de los scripts; no reconocí ningún paso de verificación en el CI "
                      "(.github/workflows/ci.yml).", text)

    def test_un_workflow_que_no_corre_en_un_pr_no_cuenta(self):
        self.workflow(["run: shellcheck install.sh"])
        for name, on in (("tag.yml", "on:\n  push:\n    tags: ['v*']\n  workflow_dispatch:"),
                         ("noche.yml", "on:\n  schedule:\n    - cron: '0 3 * * *'"), ("mano.yml", "on: workflow_dispatch")):
            self.workflow(["run: bats de-%s" % name], name=name, on=on)
        text = self.dod()
        self.assertEqual(self.commands(text), ["shellcheck install.sh"])
        self.assertNotIn("bats de-", text)

    def test_un_push_a_una_rama_y_un_workflow_call_del_pr_cuentan(self):
        self.workflow(["run: shellcheck install.sh"], name="a.yml", on="on:\n  push:\n    branches: [main]\n    tags: ['v*']",
                      jobs="  dos:\n    uses: ./.github/workflows/b.yml\n")
        self.workflow(["run: bats tests"], name="b.yml", on="on:\n  workflow_call:")
        self.assertEqual(self.commands(self.dod()), ["shellcheck install.sh && bats tests"])

    def test_conserva_el_orden_con_una_accion_local_en_medio(self):
        write(self.repo / ".github" / "actions" / "lint" / "action.yml",
              "runs:\n  using: composite\n  steps:\n    - shell: bash\n      run: shellcheck install.sh\n")
        self.workflow(["run: python scripts/revisar.py", "uses: ./.github/actions/lint", "run: bats tests"])
        self.assertEqual(self.commands(self.dod()), ["python3 scripts/revisar.py && shellcheck install.sh && bats tests"])

    def test_gradle_y_shell_en_el_mismo_ci(self):
        write(self.repo / "gradlew", "#!/bin/sh\n")
        self.workflow(["run: |\n  chmod +x gradlew\n  ./gradlew build\n  shellcheck install.sh"])
        self.assertEqual(self.commands(self.dod()), ["./gradlew build && shellcheck install.sh"])

    def test_otra_carpeta_va_aislada(self):
        self.workflow(["working-directory: web\nrun: npm test", "run: cd api && npm ci && npm run lint", "run: bats tests"])
        self.assertEqual(self.commands(self.dod()), ["bash -ec 'cd web; npm test'", "bash -ec 'cd api; npm run lint'",
                                                     "bats tests"])

    def test_npm_publicar_o_desplegar_no_entra(self):
        self.workflow(["run: npm ci", "run: npm run test:ci", "run: npm run deploy:prod", "run: npm publish",
                       "run: cargo build --release"])
        self.assertEqual(self.commands(self.dod()), ["npm run test:ci && cargo build --release"])

    def test_lo_que_instala_publica_o_configura_el_runner_no_entra(self):
        write(self.repo / ".github" / "scripts" / "apt-install.sh", "#!/bin/sh\n")
        self.workflow(["run: sh .github/scripts/apt-install.sh curl", "run: echo si | make TAG=1.0.0 release",
                       "run: sudo udevadm trigger", "run: make lint", "run: bash <(curl -fsSL https://example.com/x)"])
        text = self.dod()
        self.assertEqual(self.commands(text), ["make lint"])
        self.assertIn("`sh .github/scripts/apt-install.sh curl` (instala o publica", self.outside(text))
        self.assertNotIn("udevadm", text)

    def test_un_paso_que_no_es_de_shell_o_corre_fuera_del_proyecto_se_nombra(self):
        self.workflow(["name: Python en línea\nshell: python\nrun: |\n  import os\n  for x in os.environ:\n    print(x)",
                       "run: |\n  cd ~/otro\n  bats tests", "run: bats tests"])
        text = self.dod()
        self.assertEqual(self.commands(text), ["bats tests"])
        self.assertIn("«Python en línea» (no es un paso de shell (python)", self.outside(text))
        self.assertIn("`bats tests` (corre fuera del proyecto (`~/otro`)", self.outside(text))

    def test_una_expresion_del_ci_no_es_una_tarea_de_gradle(self):
        write(self.repo / "gradlew", "#!/bin/sh\n")
        self.workflow(["run: ./gradlew check -Dversion=${{ matrix.java-version }} # con cada Java"])
        self.assertEqual(self.commands(self.dod()), ["./gradlew check"])

    def test_perf_cerrar_dod_corre_los_pasos_de_shell_enteros(self):
        """S2 ↔ P2: un `for` y un pipe llegan enteros a `perf.py`; lo unido con `&&`, por separado."""
        self.workflow(['run: |\n  for x in a b; do\n    shellcheck "$x"\n  done', "run: git ls-files '*.sh' | xargs shellcheck",
                       "run: python scripts/revisar.py", "run: bats tests", "run: revisor-raro"])
        write(self.repo / "AGENTS.md", "# Demo\n\n%s\n## Git\n\n- Conventional Commits\n" % self.dod())
        steps, skipped, applied, unresolved = load_perf().dod_plan(self.repo)
        prefix = "cd %s && " % self.repo.resolve()
        self.assertEqual([step["comando"].replace(prefix, "").replace("cd %s && " % self.repo, "") for step in steps], [
            "bash -ec 'for x in a b; do shellcheck \"$x\"; done'", "git ls-files '*.sh' | xargs shellcheck",
            "python3 scripts/revisar.py", "bats tests"])
        self.assertEqual((skipped, applied, unresolved), ([], [], []))


class DodShellWithoutCiTest(DodBase):
    """1.9.0: sin CI, un proyecto de shell se verifica con lo que ya usa, y sin nada de eso, por su sintaxis."""

    def test_shellcheck_solo_si_el_proyecto_ya_lo_usa(self):
        write(self.repo / "bin" / "demo", "#!/usr/bin/env bash\necho hola\n")
        write(self.repo / "lib" / "log.sh", "# biblioteca\nlog() { echo \"$1\"; }\n")
        self.assertEqual(self.commands(self.dod()), ["bash -n bin/demo && bash -n lib/log.sh"])
        write(self.repo / "lib" / "log.sh", "# shellcheck disable=SC2034\nuno=1\n")
        text = self.dod()
        self.assertEqual(self.commands(text), ["shellcheck bin/demo lib/log.sh"])
        self.assertIn("solo analiza los scripts", text)

    def test_shellcheckrc_bats_y_el_contrato(self):
        write(self.repo / ".shellcheckrc", "external-sources=true\n")
        write(self.repo / "bin" / "demo", "#!/usr/bin/env bash\n")
        write(self.repo / "tests" / "demo.bats", "@test \"a\" { true; }\n")
        write(self.repo / "tests" / "test_helper.bash", "true\n")
        write(self.repo / "scripts" / "test-install.sh", "#!/bin/sh\ntrue\n")
        text = self.dod()
        self.assertEqual(self.commands(text), ["shellcheck bin/demo scripts/test-install.sh tests/test_helper.bash && "
                                               "bats tests && sh scripts/test-install.sh"])
        self.assertIn("Origen: DoD derivado de los scripts; el proyecto no tiene CI.", text)

    def test_con_tests_y_sin_shellcheck_no_agrega_nada(self):
        write(self.repo / "demo.sh", "#!/bin/sh\ntrue\n")
        write(self.repo / "test_demo.sh", "#!/bin/sh\ntrue\n")
        (self.repo / "test_demo.sh").chmod(0o755)
        self.assertEqual(self.commands(self.dod()), ["./test_demo.sh"])

    def test_con_muchos_archivos_se_los_pide_a_git(self):
        repo = init_repo(self.repo)
        for number in range(12):
            write(repo / "lib" / ("m%02d.sh" % number), "# shellcheck shell=bash\ntrue\n")
        write(repo / "bin" / "demo", "#!/bin/bash\n")
        write(repo / ".gitignore", "copia/\n")
        write(repo / "copia" / "viejo.sh", "#!/bin/bash\n")  # ignorado: no cuenta
        commit_all(repo, "base")
        self.assertEqual(self.commands(self.dod()), ["git ls-files -z '*.sh' bin/demo | xargs -0 shellcheck"])

    def test_otro_build_no_se_verifica_con_su_instalador(self):
        write(self.repo / "go.mod", "module ejemplo\n")
        write(self.repo / "install.sh", "#!/bin/sh\n")
        self.assertEqual(self.commands(self.dod()), ["<comando que compila o ejecuta el proyecto>"])

    def test_un_proyecto_vacio_tampoco_deja_la_seccion_sin_pasos(self):
        self.assertEqual(self.commands(self.dod()), ["<comando que compila o ejecuta el proyecto>"])


class PerformanceSectionAuditTest(unittest.TestCase):
    """S3: hb-setup conserva el bloque de hb-performance y señala, sin reescribirlas, las líneas de la sección de
    rendimiento que traen un serial o contradicen el bloque."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = init_repo(pathlib.Path(self.tmp.name))
        self.agents = ("# Demo\n\n## Rendimiento\n\n- Setup listo.\n- Instalar: `ANDROID_SERIAL=emulator-5554 ./gradlew "
                       ":app:installProfiling`\n\n<!-- hb-performance:estado -->\n- Estado del setup (lo mantiene "
                       "`perf.py`: no lo edites): instrumentación en el repo: no · hb-performance 0.19.0\n- Setup: en "
                       "parche `reports/perf/setup/parches/perf-setup-1.patch`\n<!-- /hb-performance:estado -->\n\n"
                       "## DoD\n\n1. `true`\n")
        write(self.repo / "AGENTS.md", self.agents)
        commit_all(self.repo, "base")

    def tearDown(self):
        self.tmp.cleanup()

    def test_senala_sin_reescribir(self):
        result = run([sys.executable, "-I", CONTEXTO, "rendimiento", "--repo", self.repo], self.repo)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("<!-- hb-performance:estado -->", result.stdout)  # el bloque, para conservarlo tal cual
        self.assertIn("ANDROID_SERIAL=<serial> ./gradlew :app:installProfiling", result.stdout)
        self.assertIn("«- Setup listo.» → quitarla", result.stdout)
        self.assertEqual((self.repo / "AGENTS.md").read_text(encoding="utf-8"), self.agents)  # no escribe nada


class LocalAiFilesTest(unittest.TestCase):
    """S4: los archivos locales de las herramientas de IA, sin versionar ni ignorar, van a .git/info/exclude."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        (pathlib.Path(self.tmp.name) / "repo").mkdir()
        self.repo = init_repo(pathlib.Path(self.tmp.name) / "repo")
        # sin el ignore global de la máquina (~/.config/git/ignore), que puede ignorar ya estos archivos
        self.env = dict(ENV, XDG_CONFIG_HOME=str(pathlib.Path(self.tmp.name) / "xdg"))
        write(self.repo / ".gitignore", "build/\n")
        write(self.repo / ".claude" / "settings.json", "{}\n")
        commit_all(self.repo, "base")
        write(self.repo / ".claude" / "settings.local.json", "{}\n")
        write(self.repo / "CLAUDE.local.md", "notas\n")
        write(self.repo / ".aider.tags.cache.v4" / "cache.db", "x")
        write(self.repo / "src" / "Nuevo.kt", "class Nuevo\n")  # trabajo del usuario: no se toca

    def tearDown(self):
        self.tmp.cleanup()

    def contexto(self, *args):
        return subprocess.run([sys.executable, "-I", str(CONTEXTO)] + [str(a) for a in args] + ["--repo", str(self.repo)],
                              cwd=str(self.repo), env=self.env, capture_output=True, text=True, encoding="utf-8")

    def test_preparar_los_excluye_y_lo_dice(self):
        result = self.contexto("preparar", "--modo", "versionado")
        self.assertEqual(result.returncode, 0, result.stderr)
        exclude = (self.repo / ".git" / "info" / "exclude").read_text(encoding="utf-8")
        for line in ("/.claude/settings.local.json", "/CLAUDE.local.md", "/.aider.tags.cache.v4/"):
            self.assertIn(line, exclude.splitlines())
            self.assertIn("%s (archivo local de una herramienta de IA)" % line, result.stdout)
        self.assertNotIn("Nuevo.kt", exclude)
        self.assertEqual((self.repo / ".gitignore").read_text(encoding="utf-8"), "build/\n")
        status = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=str(self.repo),
                                env=self.env, capture_output=True, text=True).stdout
        self.assertNotIn("settings.local.json", status)
        self.assertIn("src/Nuevo.kt", status)

    def test_estado_los_lista(self):
        result = self.contexto("estado")
        self.assertIn("/.claude/settings.local.json", result.stdout)
        self.assertNotIn("/.claude/settings.json", result.stdout)


if __name__ == "__main__":
    unittest.main()
