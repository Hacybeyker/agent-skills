"""Tests de scripts/run_tests.py (la suite en paralelo) y de tests/perf_rapido.py (perf.py sin compilarlo cada vez)."""
import importlib.util
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

from helpers import ROOT, commit_all, init_repo, perf_argv, run

RUNNER = ROOT / "scripts" / "run_tests.py"
PASSING = """
import unittest


class Uno(unittest.TestCase):
    def test_a(self):
        self.assertTrue(True)

    def test_b(self):
        self.assertEqual(1 + 1, 2)


class Dos(unittest.TestCase):
    def test_c(self):
        self.assertIn("a", "abc")
"""
FAILING = """
import unittest


class Tres(unittest.TestCase):
    def test_falla(self):
        self.assertEqual("esperado", "obtenido")

    @unittest.skip("a propósito")
    def test_omitido(self):
        pass
"""


class RunTestsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, text):
        (self.dir / name).write_text(textwrap.dedent(text), encoding="utf-8")

    def run_tests(self, *args):
        return subprocess.run([sys.executable, str(RUNNER), "-s", str(self.dir)] + list(args), capture_output=True,
                              text=True, encoding="utf-8", timeout=300)

    def test_todo_en_verde(self):
        self.write("test_uno.py", PASSING)
        result = self.run_tests("-j", "2")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Ran 3 tests in", result.stdout)
        self.assertIn("(2 procesos)", result.stdout)
        self.assertTrue(result.stdout.rstrip().endswith("OK"), result.stdout)
        self.assertIn("· test_uno.Uno (2 tests,", result.stdout)

    def test_un_fallo_sale_completo_y_el_codigo_es_1(self):
        self.write("test_uno.py", PASSING)
        self.write("test_tres.py", FAILING)
        result = self.run_tests()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("Ran 5 tests in", result.stdout)
        self.assertIn("FAIL: test_falla (test_tres.Tres", result.stdout)
        self.assertIn("AssertionError: 'esperado' != 'obtenido'", result.stdout)
        self.assertIn("FAILED (failures=1, skipped=1)", result.stdout)
        self.assertIn("✖ test_tres.Tres", result.stdout)

    def test_un_modulo_que_no_importa_es_un_error(self):
        self.write("test_uno.py", PASSING)
        self.write("test_roto.py", "import modulo_que_no_existe\n")
        result = self.run_tests()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("modulo_que_no_existe", result.stdout)
        self.assertIn("FAILED (errors=1)", result.stdout)

    def test_solo_las_clases_pedidas(self):
        self.write("test_uno.py", PASSING)
        self.write("test_tres.py", FAILING)
        result = self.run_tests("-v", "test_uno.Dos")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Ran 1 test", result.stdout)
        self.assertIn("test_c", result.stdout)
        self.assertNotIn("Tres", result.stdout)

    def test_sin_tests(self):
        result = self.run_tests()
        self.assertEqual(result.returncode, 5, result.stdout + result.stderr)
        self.assertIn("NO TESTS RAN", result.stdout)


def load_runner():
    spec = importlib.util.spec_from_file_location("run_tests", str(RUNNER))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class DesdeTest(unittest.TestCase):
    """--desde BASE: solo los módulos que puede afectar lo que cambió, y ante la duda, todos."""

    CASE = "import unittest\n%s\n\nclass %s(unittest.TestCase):\n    def test_x(self):\n        self.assertTrue(%r)\n"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = init_repo(Path(tmp.name).resolve())
        self.write("skills/hb-uno/SKILL.md", "uno")
        self.write("skills/hb-uno-web/SKILL.md", "uno web")
        self.write("skills/hb-dos/scripts/dos.py", "dos = 2\n")
        self.write("scripts/revisar.py", "x = 1\n")
        self.write("tests/helpers.py", "")
        self.write("tests/fixtures/hb-dos-0.1.0/dato.txt", "dato")
        self.write("tests/test_uno.py", self.CASE % ("", "Uno", "hb-uno"))
        self.write("tests/test_uno_web.py", self.CASE % ("", "UnoWeb", "hb-uno-web"))
        self.write("tests/test_dos.py", self.CASE % ("", "Dos", "hb-dos"))
        self.write("tests/test_hereda.py", self.CASE % ("import test_dos", "Hereda", "algo"))
        self.write("tests/test_nieto.py", self.CASE % ("from test_hereda import unittest", "Nieto", "algo"))
        self.write("tests/test_revisar.py", self.CASE % ("", "Revisar", "revisar.py"))
        self.write("README.md", "hola")
        self.write("install.sh", "true")
        self.write(".gitignore", "__pycache__/\n")
        commit_all(self.repo, "base")
        run(["git", "branch", "base"], self.repo)

    def write(self, name, text):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def desde(self, *args):
        return run([sys.executable, RUNNER, "--desde", "base", *args], self.repo)

    def selected(self, *changed):
        for name in changed:
            self.write(name, "# cambio\n" + (self.repo / name).read_text(encoding="utf-8"))
        result = self.desde()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        run(["git", "checkout", "-q", "--", "."], self.repo)
        first = result.stdout.split("\n")[0]
        ran = {line.split()[1].split(".")[0] for line in result.stdout.split("\n") if line.startswith("· ")}
        if first.startswith("Solo los"):
            self.assertEqual(set(first.split(": ")[1].split()), ran)
        return first, ran

    def test_una_skill_corre_los_que_la_nombran_y_no_los_de_un_nombre_parecido(self):
        self.assertEqual(self.selected("skills/hb-uno/SKILL.md")[1], {"test_uno"})
        self.assertEqual(self.selected("skills/hb-uno-web/SKILL.md")[1], {"test_uno_web"})

    def test_quien_importa_un_test_afectado_tambien_corre(self):
        for name in ("skills/hb-dos/scripts/dos.py", "tests/fixtures/hb-dos-0.1.0/dato.txt", "tests/test_dos.py"):
            with self.subTest(name):
                self.assertEqual(self.selected(name)[1], {"test_dos", "test_hereda", "test_nieto"})
        self.assertEqual(self.selected("tests/test_nieto.py")[1], {"test_nieto"})

    def test_un_script_corre_los_que_lo_nombran(self):
        self.assertEqual(self.selected("scripts/revisar.py", "README.md")[1], {"test_revisar"})

    def test_ante_la_duda_corre_todos_y_dice_por_que(self):
        every = {"test_uno", "test_uno_web", "test_dos", "test_hereda", "test_nieto", "test_revisar"}
        for name in ("tests/helpers.py", "install.sh"):
            with self.subTest(name):
                first, ran = self.selected("skills/hb-uno/SKILL.md", name)
                self.assertEqual((first, ran), ("Todos los módulos: cambió %s" % name, every))
        self.write("scripts/nuevo.py", "x = 1\n")  # un script que ningún test nombra, y sin commit
        self.assertEqual(self.selected(), ("Todos los módulos: cambió scripts/nuevo.py", every))

    def test_solo_documentos_de_la_raiz_no_corre_ninguno(self):
        self.assertEqual(self.selected("README.md")[1], set())
        self.write("README.md", "otro")
        self.assertIn("Ningún test que correr", self.desde().stdout)

    def test_cuenta_desde_que_la_rama_se_separo_y_un_archivo_movido_en_sus_dos_rutas(self):
        run(["git", "mv", "skills/hb-uno/SKILL.md", "skills/hb-dos/SKILL.md"], self.repo)
        commit_all(self.repo, "mover")
        self.assertEqual(self.selected()[1], {"test_uno", "test_dos", "test_hereda", "test_nieto"})
        run(["git", "checkout", "-q", "-b", "otra", "base"], self.repo)
        self.write("skills/hb-uno-web/SKILL.md", "otro")
        commit_all(self.repo, "otra rama")
        run(["git", "branch", "-f", "base", "main"], self.repo)  # la base avanzó: lo suyo no cuenta
        self.assertEqual(self.selected()[1], {"test_uno_web"})

    def test_listar_deja_en_la_salida_solo_las_clases(self):
        self.write("skills/hb-dos/scripts/dos.py", "dos = 3\n")
        result = self.desde("--listar")
        self.assertEqual(result.stdout.split(), ["test_dos.Dos", "test_hereda.Hereda", "test_nieto.Nieto"])
        self.assertIn("Solo los 3 módulos", result.stderr)
        self.write("install.sh", "false")
        self.assertEqual(len(self.desde("--listar").stdout.split()), 6)
        run(["git", "checkout", "-q", "--", "."], self.repo)
        self.assertEqual(self.desde("--listar").stdout, "")

    def test_un_fallo_entre_los_elegidos_sale_con_1(self):
        self.write("tests/test_uno.py", self.CASE % ("# hb-uno", "Uno", ""))
        self.assertEqual(self.desde().returncode, 1)

    def test_una_base_que_no_existe_es_un_error_y_no_corre_nada(self):
        result = run([sys.executable, RUNNER, "--desde", "no-existe"], self.repo)
        self.assertEqual(result.returncode, 2)
        self.assertIn("No se pudo saber qué cambió desde no-existe", result.stderr)
        self.assertNotIn("Ran", result.stdout)
        self.assertEqual(self.desde("test_uno.Uno").returncode, 2)  # una cosa o la otra

    def test_ningun_modulo_de_este_repo_queda_sin_quien_lo_elija(self):
        """Un test nuevo que no nombra su skill no correría nunca en los PR de macOS."""
        runner = load_runner()
        tests = str(ROOT / "tests")
        found = {"test_run_tests"}  # el de este script: si cambia, corren todos
        for path in sorted(ROOT.glob("skills/*/SKILL.md")) + sorted(ROOT.glob("scripts/*.*")):
            modules, _ = runner.affected_modules(tests, [path.relative_to(ROOT).as_posix()])
            found |= set(modules or ())
        self.assertEqual({path.stem for path in (ROOT / "tests").glob("test_*.py")} - found, set())
        coach, _ = runner.affected_modules(tests, ["skills/hb-coach/SKILL.md"])
        self.assertIn("test_coach", coach)
        self.assertNotIn("test_perf", coach)  # los de hb-performance son casi tres cuartos del tiempo


class ParteTest(unittest.TestCase):
    """--parte N/M reparte las clases entre máquinas: ninguna se pierde ni se repite."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tests = Path(tmp.name)
        for number in range(1, 6):
            body = "".join("    def test_%d(self):\n        self.assertTrue(%d != 4)\n" % (i, number) for i in range(number))
            (self.tests / ("test_m%d.py" % number)).write_text(
                "import unittest\n\nclass C%d(unittest.TestCase):\n%s" % (number, body), encoding="utf-8")

    def run_tests(self, *args):
        return run([sys.executable, RUNNER, "-s", self.tests, *args], self.tests)

    def ran(self, *args):
        return [line.split()[1] for line in self.run_tests(*args).stdout.split("\n") if line[:2] in ("· ", "✖ ")]

    def test_entre_todas_las_partes_corre_cada_clase_una_vez_y_alterna_por_tamano(self):
        every = ["test_m%d.C%d" % (n, n) for n in (5, 4, 3, 2, 1)]
        self.assertEqual(self.run_tests("--listar").stdout.split(), every)
        self.assertEqual(sorted(self.ran("--parte", "1/2")), sorted(every[0::2]))
        self.assertEqual(sorted(self.ran("--parte", "2/2")), sorted(every[1::2]))
        for total in (1, 3):
            found = [name for n in range(total) for name in self.ran("--parte", "%d/%d" % (n + 1, total))]
            self.assertEqual(sorted(found), sorted(every))

    def test_solo_falla_la_parte_que_tiene_el_fallo(self):
        self.assertEqual(self.run_tests("--parte", "1/2").returncode, 0)
        self.assertEqual(self.run_tests("--parte", "2/2").returncode, 1)

    def test_un_modulo_que_no_importa_falla_en_cualquier_parte(self):
        (self.tests / "test_roto.py").write_text("import no_existe\n", encoding="utf-8")
        for number in ("1/2", "9/9"):
            result = self.run_tests("--parte", number)
            self.assertEqual(result.returncode, 1)
            self.assertIn("no_existe", result.stdout)

    def test_mas_partes_que_clases_no_es_un_error_y_una_parte_mal_escrita_si(self):
        result = self.run_tests("--parte", "9/9")
        self.assertEqual((result.returncode, result.stdout), (0, "Ninguna clase en la parte 9/9: son 5 en total\n"))
        for bad in ("0/2", "3/2", "1", "1/0", "a/b", "1/2x"):
            with self.subTest(bad):
                self.assertEqual(self.run_tests("--parte", bad).returncode, 2)

    def test_listar_no_corre_nada(self):
        (self.tests / "test_m9.py").write_text(
            "import pathlib, unittest\n\nclass C9(unittest.TestCase):\n    def test_x(self):\n"
            "        pathlib.Path(%r).touch()\n" % str(self.tests / "corrio"), encoding="utf-8")
        result = self.run_tests("--listar", "test_m9")
        self.assertEqual((result.returncode, result.stdout), (0, "test_m9.C9\n"))
        self.assertFalse((self.tests / "corrio").exists())


class PerfRapidoTest(unittest.TestCase):
    """perf_rapido.py corre el script como `python3 -I <script>`: mismo __main__, __file__, argumentos, salida y código
    de salida; la segunda vez, del bytecode guardado."""

    def test_igual_que_correrlo_directo(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "eco.py"
            script.write_text(textwrap.dedent("""
                import os
                import sys
                print(__name__, os.path.basename(__file__), sys.argv[1:], sys.modules["__main__"].__file__ == __file__)
                sys.exit(int(sys.argv[1]))
            """), encoding="utf-8")
            direct = subprocess.run([sys.executable, "-I", str(script), "3", "b c"], capture_output=True, text=True)
            for _ in range(2):  # la primera compila y guarda; la segunda usa lo guardado
                fast = subprocess.run(perf_argv(script) + ["3", "b c"], capture_output=True, text=True)
                self.assertEqual((fast.returncode, fast.stdout, fast.stderr),
                                 (direct.returncode, direct.stdout, direct.stderr))
            self.assertEqual(direct.stdout, "__main__ eco.py ['3', 'b c'] True\n")
            script.write_text("print('otro')\n", encoding="utf-8")  # el archivo cambió: no usa lo guardado
            self.assertEqual(subprocess.run(perf_argv(script), capture_output=True, text=True).stdout, "otro\n")

    def test_un_error_muestra_el_archivo_y_la_linea_del_script(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "roto.py"
            script.write_text("x = 1\nraise ValueError('mal')\n", encoding="utf-8")
            fast = subprocess.run(perf_argv(script), capture_output=True, text=True)
            self.assertEqual(fast.returncode, 1)
            self.assertIn("line 2", fast.stderr)
            self.assertIn(str(script), fast.stderr)
            self.assertIn("ValueError: mal", fast.stderr)


if __name__ == "__main__":
    unittest.main()
