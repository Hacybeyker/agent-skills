"""hb-stack-cli-bash: el generador y las dos plantillas, que deben pasar ShellCheck y sus propios tests tal como salen.

Los tests de las plantillas corren con /bin/bash primero en el PATH: en macOS, el Bash 3.2 del sistema. Si falta bats o
shellcheck se saltan y lo dicen; en el CI, que los instala fijados por versión, su falta es un error.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROFILE = ROOT / "skills" / "hb-stack-cli-bash"
SCRIPT = PROFILE / "scripts" / "plantilla.py"
PLACEHOLDERS = re.compile(r"mi[-_]cli|MI_CLI|2026-01-01")


def read(relative):
    return (PROFILE / relative).read_text(encoding="utf-8")


def template(*args, **kwargs):
    return subprocess.run([sys.executable, "-I", str(SCRIPT)] + [str(arg) for arg in args], stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, universal_newlines=True, encoding="utf-8", **kwargs)


def files(folder):
    return sorted(path.relative_to(folder).as_posix() for path in Path(folder).rglob("*") if path.is_file())


class TemplateCase(unittest.TestCase):
    def setUp(self):
        self.work = Path(tempfile.mkdtemp(prefix="hb-stack-cli-bash-")).resolve()
        self.addCleanup(shutil.rmtree, str(self.work), True)

    def create(self, variant, name="mi-herramienta", *args):
        target = self.work / name
        result = template(variant, name, "--destino", target, *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return target

    def tool(self, name):
        path = shutil.which(name)
        if not path and os.environ.get("CI"):
            self.fail("falta %s: el CI debe instalarlo para que este test no se salte" % name)
        if not path:
            self.skipTest("%s no está instalado" % name)
        return path

    def check(self, command, cwd):
        env = dict(os.environ, PATH="/bin:/usr/bin:" + os.environ.get("PATH", ""))
        result = subprocess.run(command, cwd=str(cwd), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, universal_newlines=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, "%s\n%s" % (" ".join(command), result.stdout))
        return result.stdout


class ProfileTest(unittest.TestCase):
    def test_version_y_categoria(self):
        text = read("SKILL.md")
        self.assertRegex(text, r'(?m)^  version: "1\.1\.0"$')
        self.assertRegex(text, r"(?m)^  category: stack$")

    def test_enlaza_todas_sus_referencias(self):
        text = read("SKILL.md")
        for path in (PROFILE / "references").rglob("*.md"):
            self.assertIn("(%s)" % path.relative_to(PROFILE).as_posix(), text)

    def test_los_bloques_de_bash_tienen_sintaxis_valida(self):
        for path in sorted((PROFILE / "references").rglob("*.md")):
            for block in re.findall(r"(?ms)^ *```bash\n(.*?)^ *```", path.read_text(encoding="utf-8")):
                if re.search(r"<\w+>/", block):
                    continue  # un comando con huecos por llenar
                result = subprocess.run(["/bin/bash", "-n"], input=block, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                        universal_newlines=True, encoding="utf-8")
                self.assertEqual(result.returncode, 0, "%s\n%s\n%s" % (path.name, block, result.stderr))


class GeneratorTest(TemplateCase):
    def test_cambia_los_nombres_en_rutas_y_contenido(self):
        for variant in ("cli", "instalador"):
            with self.subTest(variant):
                target = self.create(variant, "otra-%s" % variant, "--repo", "ana/Repo.sh")
                for name in files(target):
                    text = (target / name).read_text(encoding="utf-8")
                    self.assertNotRegex(name + text, PLACEHOLDERS, name)
                    self.assertNotIn("usuario/", text, name)
                installer = (target / "install.sh").read_text(encoding="utf-8")
                self.assertIn("OTRA_%s_BIN_DIR" % variant.upper(), installer)
                self.assertIn("ana/Repo.sh", installer)

    def test_un_nombre_que_contiene_el_de_la_plantilla_no_se_repite(self):
        target = self.create("cli", "mi-cli-x")
        self.assertTrue((target / "bin" / "mi-cli-x").is_file())
        self.assertNotIn("mi-cli-x-x", (target / "install.sh").read_text(encoding="utf-8"))

    def test_trae_lo_que_promete(self):
        self.assertLessEqual({"bin/mi-herramienta", "lib/run.sh", "modules/ejemplo.sh", "install.sh", "README.md",
                              "CHANGELOG.md", "tests/cli.bats", "tests/install.bats", ".github/dependabot.yml",
                              ".github/workflows/validate.yml"}, set(files(self.create("cli"))))
        self.assertEqual(files(self.create("instalador", "otro")),
                         [".github/workflows/instalador.yml", "install.sh", "scripts/test-install.sh"])

    def test_los_ejecutables_lo_son_aunque_la_skill_perdiera_el_permiso(self):
        skill = self.work / "skill"
        shutil.copytree(str(PROFILE), str(skill))
        for path in skill.rglob("*"):
            if path.is_file():
                path.chmod(0o644)
        target = self.work / "demo"
        result = subprocess.run([sys.executable, "-I", str(skill / "scripts" / "plantilla.py"), "cli", "demo", "--destino",
                                 str(target)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(result.returncode, 0, result.stderr)
        executable = [name for name in files(target) if os.access(str(target / name), os.X_OK)]
        self.assertEqual(executable, ["bin/demo", "install.sh"])

    def test_no_pisa_nada(self):
        full = self.work / "llena"
        full.mkdir()
        (full / "mio.txt").write_text("mio", encoding="utf-8")
        a_file = self.work / "archivo"
        a_file.write_text("mio", encoding="utf-8")
        broken = self.work / "enlace"
        broken.symlink_to(self.work / "no-existe")
        empty = self.work / "real"
        empty.mkdir()
        link = self.work / "enlace-a-vacia"
        link.symlink_to(empty)
        for target in (full, a_file, broken, link):
            with self.subTest(target.name):
                result = template("cli", "demo", "--destino", target)
                self.assertEqual(result.returncode, 1)
                self.assertIn("no lo toco", result.stderr)
        self.assertEqual(files(full), ["mio.txt"])
        self.assertEqual(a_file.read_text(encoding="utf-8"), "mio")
        self.assertTrue(broken.is_symlink() and link.is_symlink())
        self.assertEqual(sorted(path.name for path in self.work.iterdir()),
                         ["archivo", "enlace", "enlace-a-vacia", "llena", "real"])

    def test_una_carpeta_vacia_se_usa_y_no_queda_nada_temporal(self):
        (self.work / "vacia").mkdir()
        result = template("instalador", "demo", "--destino", self.work / "vacia")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.work / "vacia" / "install.sh").is_file())
        self.assertEqual([path.name for path in self.work.iterdir()], ["vacia"])

    def test_sin_destino_usa_la_carpeta_actual(self):
        result = template("instalador", "demo", cwd=str(self.work))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("cd %s && sh scripts/test-install.sh" % (self.work / "demo"), result.stdout)

    def test_uso_incorrecto_sale_con_2(self):
        for args in (["cli", "Demo"], ["cli", "../demo"], ["cli", "-x"], ["cli", "a--b"], ["otra", "demo"], ["cli"],
                     ["cli", "demo", "--repo", "sin-barra"], ["cli", "demo", "--repo", "a/b\"; rm"]):
            with self.subTest(args):
                self.assertEqual(template(*args, cwd=str(self.work)).returncode, 2)
        self.assertEqual(list(self.work.iterdir()), [])


class CliTemplateTest(TemplateCase):
    def test_pasa_shellcheck(self):
        shellcheck = self.tool("shellcheck")
        target = self.create("cli")
        scripts = [name for name in files(target) if re.search(r"\.(?:sh|bash|bats)$|^bin/", name)]
        self.assertGreater(len(scripts), 8)
        self.check([shellcheck] + scripts, target)

    def test_pasa_sus_propios_tests(self):
        bats = self.tool("bats")
        output = self.check([bats, "tests"], self.create("cli", "mi-herramienta", "--repo", "ana/otro.nombre"))
        self.assertGreater(len(re.findall(r"(?m)^(?:ok \d+| ✓)", output)), 20)
        self.assertNotIn("# skip", output)


class InstallerTemplateTest(TemplateCase):
    def test_no_usa_retry_que_esconde_el_error(self):
        """curl 8.14.1, el de macOS 27, sale con 0 si falla con --retry."""
        for path in (PROFILE / "assets").rglob("*"):
            if path.is_file():
                self.assertNotRegex(path.read_text(encoding="utf-8"), r"(?m)^[^#\n]*--retry", path.name)

    def test_pasa_shellcheck_como_sh_y_como_bash(self):
        shellcheck = self.tool("shellcheck")
        target = self.create("instalador")
        for shell in ("sh", "bash"):
            self.check([shellcheck, "-s", shell, "install.sh", "scripts/test-install.sh"], target)

    def test_pasa_su_contrato_con_cada_shell(self):
        target = self.create("instalador", "mi-herramienta", "--repo", "ana/otro.nombre")
        for shell in ("sh", "/bin/bash", "dash"):
            with self.subTest(shell):
                if shutil.which(shell):
                    self.assertGreater(self.check(["sh", "scripts/test-install.sh", shell], target).count("ok "), 8)


if __name__ == "__main__":
    unittest.main()
