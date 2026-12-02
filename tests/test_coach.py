"""Tests de la herramienta de hb-coach (skills/hb-coach/scripts/coach.py) en un proyecto temporal."""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from helpers import ENV, ROOT, init_repo

SKILL = ROOT / "skills" / "hb-coach"
SCRIPT = SKILL / "scripts" / "coach.py"
FIXTURE_301 = ROOT / "tests" / "fixtures" / "hb-coach-3.0.1" / "aprendizaje"
DAY0 = date(2026, 11, 13)

PLAN_BODY = """## Resumen

- **Meta:** escribir consultas con filtros y uniones.
- **Punto de partida:** nunca escribió SQL.

## Diagnóstico

| Pregunta | Resultado | Decisión |
|---|---|---|
| ¿Qué es una tabla? | Correcta | Empezar en 1.1 |

## Ruta de aprendizaje

### Módulo 1 · Consultas básicas 🟢 Básico

> **Meta del módulo:** leer datos de una tabla.

- [ ] **1.1 Primera** — a
  - Objetivo: elegir columnas.
- [ ] **1.2 Segunda** — b
- [ ] **Examen M1** — 6 a 10 preguntas y una tarea · aprueba con 80 %

### Módulo 2 · Uniones 🟡 Intermedio

- [ ] **2.1 Tercera** — c

### Módulo 3 · Proyecto final 🔴 Experto

- [ ] **3.1 Informe** — d

## Proyecto final

Un informe.

## Recursos

- [SQLite](https://sqlite.org/lang.html) — referencia.

"""

BLOCK = """## 📖 Teoría · 1. Qué devuelve SELECT

`SELECT` elige columnas.

### 🧩 Reto 1 · Dos columnas

Elige `title` y `year`.

**Resultado esperado**

```text
title | year
```

**Tu intento:** `SELECT title, year FROM juegos;` · **Veredicto:** ✔ resuelto sin pistas

**P1.** ¿Qué hace `FROM`? — tu respuesta: *la tabla* ✔

<details>
<summary>Respuesta completa</summary>

Indica la tabla de origen de las filas.

</details>
"""


FIXTURE_31 = ROOT / "tests" / "fixtures" / "hb-coach-3.1.0-a-medias" / "aprendizaje"
FIXTURE_PLANTILLA = ROOT / "tests" / "fixtures" / "hb-coach-3.0.1-plantilla"

# Cabecera y primer bloque de una lección en el modelo «el cuaderno es el aula»: se escriben antes de que
# el estudiante lo intente (sin soluciones) y su intento y la corrección llegan después con `corregir`.
HEADER = """## Objetivos

> **En una frase:** SELECT elige columnas de una tabla.

Al terminar podrás:

- Elegir columnas con SELECT.

**Bloques:**

1. **Qué devuelve SELECT** — 📖 → 🛠 reto → ❓ 2 preguntas
2. **Filtrar con WHERE** — 📖 → 🛠
"""

BLOQUE_1 = """## 📖 Teoría · Qué devuelve SELECT

`SELECT` elige columnas.

## 🛠 Práctica

### 🧩 Reto 1 · Dos columnas

Elige `title` y `year`.

**Resultado esperado**

Dos columnas y todas las filas.

<details>
<summary>Pista 1</summary>

Separa las columnas con comas.

</details>

## ❓ Preguntas · 1. SELECT

**P1.** ¿Qué hace `FROM`?

**P2.** Con esta tabla:

| a | b |
|---|---|
| 1 | 2 |

¿qué devuelve `SELECT b`?
"""

DETALLE = "\n\n<details>\n<summary>Respuesta completa</summary>\n\n%s\n\n</details>\n\n"

# Ejecuta el formato del cuaderno (sin DOM) con Node: una entrada JSON por nota, una salida por entrada.
FORMATO_JS = r"""
const fs = require("fs"), vm = require("vm");
const html = fs.readFileSync(process.argv[2], "utf8");
const m = /<script id="coach-formato">([\s\S]*?)<\/script>/.exec(html);
const ctx = {};
vm.createContext(ctx);
vm.runInContext(m[1], ctx);
const input = JSON.parse(fs.readFileSync(0, "utf8"));
const out = input.map((x) => x.op === "limpiar" ? ctx.CoachFormato.limpiar(x.texto)
  : JSON.parse(JSON.stringify(ctx.CoachFormato.bloques(x.texto))));
process.stdout.write(JSON.stringify(out));
"""


def epoch(day):
    return str(int(datetime(day.year, day.month, day.day, 12, tzinfo=timezone.utc).timestamp()))


def coach_module():
    spec = importlib.util.spec_from_file_location("coach_prosa", str(SCRIPT))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CoachTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.project = init_repo(Path(self.tmp.name))
        self.space = self.project / "aprendizaje"
        self.plan = self.space / "sql" / "PLAN.md"
        self.day = DAY0

    def tearDown(self):
        self.tmp.cleanup()

    # ---------------------------------------------------------------- utilidades

    def coach(self, *args, stdin=None, cwd=None):
        env = dict(ENV, SOURCE_DATE_EPOCH=epoch(self.day))
        env.pop("COACH_ROOT", None)
        return subprocess.run([sys.executable, str(SCRIPT)] + [str(a) for a in args], cwd=str(cwd or self.project),
                              env=env, input=stdin if stdin is not None else "", capture_output=True, text=True,
                              encoding="utf-8")

    def ok(self, *args, stdin=None, cwd=None):
        result = self.coach(*args, stdin=stdin, cwd=cwd)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def fails(self, *args, stdin=None):
        result = self.coach(*args, stdin=stdin)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        return result

    def read(self, rel):
        return (self.space / rel).read_text(encoding="utf-8")

    def init_topic(self):
        """Tema 'sql' con método acordado y un plan de tres módulos (el último, de proyecto)."""
        self.ok("init", "sql", "--tema", "SQL desde cero", "--area", "bases-de-datos")
        text = self.plan.read_text(encoding="utf-8")
        start, end = text.index("## Resumen"), text.index("## Huecos abiertos")
        self.plan.write_text(text[:start] + PLAN_BODY + text[end:], encoding="utf-8")
        self.ok("metodo", "--preguntas", "Sin predicción", "--practica", "problemas", "--ritmo", "3 x 45 min",
                "--profundidad", "normal", "--calentamiento", "sí", "--idioma", "español")

    def lesson_with_note(self, lid="1.1"):
        self.ok("leccion", "sql", lid)
        self.ok("nota", "sql", lid, "--forzar", stdin=BLOCK)
        self.ok("nota", "sql", lid, "--seccion", "objetivos", stdin="> **En una frase:** columnas.\n\n- Elegir columnas.")
        self.ok("nota", "sql", lid, "--seccion", "resumen", stdin="«SELECT elige columnas.»")
        self.ok("nota", "sql", lid, "--seccion", "fuentes", stdin="- [SELECT](https://sqlite.org/lang_select.html)")

    def note_path(self, lid):
        return next((self.space / "sql" / "lecciones").glob(lid + "-*.md"))

    def estado(self):
        return json.loads(self.ok("estado", "sql", "--json").stdout)["temas"][0]

    def lesson_line(self, lid):
        return next(l for l in self.plan.read_text(encoding="utf-8").splitlines() if "**%s " % lid in l)

    def siguiente(self):
        return json.loads(self.ok("siguiente", "sql", "--json").stdout)

    # ---------------------------------------------------------------- básicos

    def test_la_version_coincide_con_la_de_la_skill(self):
        version = re.search(r'^\s+version:\s*"([^"]+)"', (SKILL / "SKILL.md").read_text(encoding="utf-8"), re.M).group(1)
        self.assertEqual(self.ok("version").stdout.strip(), "hb-coach %s" % version)

    def test_init_crea_el_espacio_y_lo_excluye_de_git(self):
        self.ok("init", "sql", "--tema", "SQL", "--playground", "https://sqlite.org/fiddle/")
        for name in ("sql/PLAN.md", "sql/GLOSARIO.md", "sql/DUDAS.md", "sql/lecciones", "METODO.md", "README.md"):
            self.assertTrue((self.space / name).exists(), name)
        self.assertIn("/aprendizaje/", (self.project / ".git/info/exclude").read_text(encoding="utf-8"))
        plan = self.plan.read_text(encoding="utf-8")
        self.assertIn("formato: 2", plan)
        self.assertIn("playground: \"https://sqlite.org/fiddle/\"", plan)
        self.assertIn("**Examen M1**", plan)

    def test_init_con_root_fuera_del_proyecto_no_toca_git(self):
        outside = Path(self.tmp.name) / "fuera"
        outside.mkdir()
        lugar = Path(tempfile.mkdtemp())
        try:
            self.ok("init", "ingles", "--tema", "Inglés", "--root", lugar / "aprendizaje", "--mapa", cwd=outside)
            self.assertTrue((lugar / "aprendizaje" / "ingles" / "MAPA.md").is_file())
            self.assertNotIn("aprendizaje", (self.project / ".git/info/exclude").read_text(encoding="utf-8"))
        finally:
            shutil.rmtree(str(lugar))

    def test_un_comando_desconocido_termina_con_codigo_2(self):
        result = self.coach("nada")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Comando desconocido", result.stderr)

    # ---------------------------------------------------------------- método y siguiente

    def test_metodo_guarda_los_acuerdos_y_su_cambio(self):
        self.ok("init", "sql", "--tema", "SQL")
        self.ok("metodo", "--ritmo", "2 x 30 min", "--motivo", "Primera sesión")
        metodo = self.read("METODO.md")
        self.assertIn("| Ritmo | 2 x 30 min |", metodo)
        self.assertRegex(metodo, r"\| 2026-11-13 \| Acuerdo inicial: Ritmo: 2 x 30 min \| Primera sesión \|")
        self.assertIn("ritmo", self.ok("metodo").stdout)
        self.assertIn("Clave(s) de método desconocida(s): color", self.fails("metodo", "--color", "azul").stderr)

    def test_siguiente_sigue_el_orden_metodo_plan_leccion(self):
        self.ok("init", "sql", "--tema", "SQL")
        self.assertEqual(self.siguiente()["tipo"], "metodo")
        self.ok("metodo", "--preguntas", "x", "--practica", "x", "--ritmo", "x", "--profundidad", "x",
                "--calentamiento", "x", "--idioma", "x")
        self.assertEqual(self.siguiente()["tipo"], "plan")
        text = self.plan.read_text(encoding="utf-8")
        start, end = text.index("## Resumen"), text.index("## Huecos abiertos")
        self.plan.write_text(text[:start] + PLAN_BODY + text[end:], encoding="utf-8")
        step = self.siguiente()
        self.assertEqual((step["tipo"], step["leccion"]), ("leccion", "1.1"))
        self.assertTrue(any(" bloque sql 1.1 1" in c and c.endswith("<<'EOF'") for c in step["comandos"]))

    def test_siguiente_propone_repaso_y_examen_cuando_tocan(self):
        self.init_topic()
        self.lesson_with_note("1.1")
        self.ok("completar", "sql", "1.1")
        self.ok("completar", "sql", "1.2", "--forzar")
        self.assertEqual(self.siguiente()["tipo"], "examen")
        self.day = DAY0 + timedelta(days=3)
        step = self.siguiente()
        self.assertEqual(step["tipo"], "repaso")
        self.assertTrue(any("Examen M1" in m for m in step["meta"]))

    def test_siguiente_imprime_root_si_no_es_el_de_por_defecto(self):
        lugar = Path(tempfile.mkdtemp())
        try:
            self.ok("init", "sql", "--tema", "SQL", "--root", lugar)
            out = self.ok("siguiente", "--root", lugar).stdout
            self.assertIn("--root %s" % lugar.resolve(), out)
        finally:
            shutil.rmtree(str(lugar))

    # ---------------------------------------------------------------- lecciones y notas

    def test_leccion_se_niega_con_el_plan_sin_terminar(self):
        self.ok("init", "sql", "--tema", "SQL")
        self.assertIn("título de la plantilla", self.fails("leccion", "sql", "1.1").stderr)
        self.assertFalse(list((self.space / "sql" / "lecciones").iterdir()))

    def test_leccion_crea_la_nota_y_la_marca_como_actual(self):
        self.init_topic()
        self.ok("leccion", "sql", "1.2")
        self.assertTrue(self.note_path("1.2").is_file())
        self.assertEqual(self.estado()["actual"]["id"], "1.2")

    def test_nota_inserta_el_bloque_antes_del_cierre(self):
        self.init_topic()
        self.ok("leccion", "sql", "1.1")
        out = self.ok("nota", "sql", "1.1", "--forzar", stdin=BLOCK).stdout
        self.assertIn("bloque añadido (📖 Teoría · 1. Qué devuelve SELECT)", out)
        text = self.note_path("1.1").read_text(encoding="utf-8")
        self.assertLess(text.index("## 📖 Teoría"), text.index("## Resumen con tus palabras"))
        self.assertLess(text.index("## Objetivos"), text.index("## 📖 Teoría"))

    def test_nota_desde_archivo_reemplaza_seccion_y_anade_historial(self):
        self.init_topic()
        self.ok("leccion", "sql", "1.1")
        src = Path(self.tmp.name) / "fuentes.md"
        src.write_text("- [SQLite](https://sqlite.org)\n", encoding="utf-8")
        self.ok("nota", "sql", "1.1", "--seccion", "fuentes", "--desde", src, "--historial", "Atasco en la pista 2")
        text = self.note_path("1.1").read_text(encoding="utf-8")
        fuentes = text[text.index("## Fuentes"):text.index("## Historial")]
        self.assertIn("sqlite.org", fuentes)
        self.assertNotIn("COMPLETAR", fuentes)
        self.assertIn("| 2026-11-13 | Atasco en la pista 2 |", text)

    def test_nota_avisa_al_momento_de_codigo_y_etiquetas_largas(self):
        self.init_topic()
        self.ok("leccion", "sql", "1.1")
        block = "```mermaid\nflowchart LR\n  a[\"una etiqueta muchísimo más larga de la cuenta\"] --> b\n```\n"
        out = self.ok("nota", "sql", "1.1", stdin=block).stdout
        self.assertIn("etiqueta(s) de Mermaid de más de 24 caracteres", out)

    def test_nota_sin_contenido_termina_con_codigo_2(self):
        self.init_topic()
        self.ok("leccion", "sql", "1.1")
        self.assertIn("Falta el contenido", self.fails("nota", "sql", "1.1").stderr)

    def test_completar_se_niega_con_la_nota_a_medias(self):
        self.init_topic()
        self.ok("leccion", "sql", "1.1")
        self.assertIn("no está lista", self.fails("completar", "sql", "1.1").stderr)
        self.assertTrue(self.lesson_line("1.1").startswith("- [ ]"))
        self.ok("completar", "sql", "1.1", "--forzar")
        self.assertTrue(self.lesson_line("1.1").startswith("- [x]"))

    def test_completar_marca_avanza_y_programa_el_primer_repaso(self):
        self.init_topic()
        self.lesson_with_note("1.1")
        out = self.ok("completar", "sql", "1.1").stdout
        self.assertIn("Primer repaso: 2026-11-16", out)
        estado = self.estado()
        self.assertEqual((estado["hechas"], estado["total"], estado["actual"]["id"]), (1, 4, "1.2"))
        note = self.note_path("1.1").read_text(encoding="utf-8")
        self.assertIn("repaso: 2026-11-16", note)
        self.assertIn("repasos: 0", note)

    def test_completar_el_modulo_avisa_del_examen(self):
        self.init_topic()
        self.ok("completar", "sql", "1.1", "--convalidada")
        out = self.ok("completar", "sql", "1.2", "--forzar").stdout
        self.assertIn("Toca el examen del módulo: coach examen sql 1", out)

    def test_convalidar_y_reabrir(self):
        self.init_topic()
        self.ok("completar", "sql", "1.2", "--convalidada")
        self.assertIn("(convalidada)", self.lesson_line("1.2"))
        self.ok("reabrir", "sql", "1.2")
        line = self.lesson_line("1.2")
        self.assertTrue(line.startswith("- [ ]"))
        self.assertNotIn("convalidada", line)
        self.assertEqual(self.estado()["actual"]["id"], "1.2")

    def test_una_leccion_inexistente_termina_con_codigo_2(self):
        self.init_topic()
        self.assertIn("La lección 9.9 no existe", self.fails("completar", "sql", "9.9").stderr)

    def test_nota_reemplaza_varias_secciones_en_una_llamada(self):
        self.init_topic()
        self.ok("leccion", "sql", "1.1")
        out = self.ok("nota", "sql", "1.1", "--forzar", stdin="## Objetivos\n\n- Elegir columnas.\n\n" + BLOCK).stdout
        self.assertIn("sección «Objetivos» reemplazada", out)
        self.ok("nota", "sql", "1.1", stdin="## Resumen con tus palabras\n\n«Columnas.»\n\n## Fuentes\n\n- [SQLite](https://sqlite.org)")
        text = self.note_path("1.1").read_text(encoding="utf-8")
        self.assertEqual(text.count("## Objetivos"), 1)
        self.assertEqual(text.count("## Fuentes"), 1)
        self.assertNotIn("COMPLETAR", text)
        self.assertLess(text.index("## Objetivos"), text.index("## 📖 Teoría"))
        self.assertLess(text.index("## 📖 Teoría"), text.index("## Resumen con tus palabras"))
        self.ok("completar", "sql", "1.1")

    def test_completar_no_marca_en_curso_la_siguiente(self):
        self.init_topic()
        self.ok("completar", "sql", "1.1", "--convalidada")
        estado = self.estado()
        self.assertEqual(estado["actual"]["id"], "1.2")
        self.assertEqual(estado["actual"]["estado"], "pendiente")

    def test_metodo_sin_claves_no_escribe_nada(self):
        out = self.ok("metodo").stdout
        self.assertIn("se crea al guardar la primera clave", out)
        self.assertFalse(self.space.exists())
        self.assertNotIn("aprendizaje", (self.project / ".git/info/exclude").read_text(encoding="utf-8"))

    def test_metodo_prediccion_no_borra_la_regla_de_las_preguntas(self):
        self.ok("metodo", "--prediccion", "sí")
        metodo = self.read("METODO.md")
        self.assertIn("| Preguntas | Solo sobre lo ya explicado o practicado |", metodo)
        self.assertIn("| Predicción | sí |", metodo)

    def test_metodo_pide_ejemplos_simples_sin_analogias_ajenas(self):
        self.ok("metodo", "--ritmo", "2 x 45 min")
        self.assertIn("| Ejemplos | Simples, con tu código y tus nombres, sin analogías ajenas al tema. "
                      "Tres por concepto: mínimo, en tu contexto y «lo que sale mal» |", self.read("METODO.md"))

    def test_metodo_antes_de_init_crea_la_carpeta(self):
        self.ok("metodo", "--ritmo", "2 x 45 min")
        self.assertIn("| Ritmo | 2 x 45 min |", self.read("METODO.md"))
        self.assertIn("/aprendizaje/", (self.project / ".git/info/exclude").read_text(encoding="utf-8"))
        self.ok("init", "sql", "--tema", "SQL")
        self.assertIn("| Ritmo | 2 x 45 min |", self.read("METODO.md"))

    def test_el_ultimo_modulo_experto_no_necesita_examen(self):
        self.init_topic()
        text = self.plan.read_text(encoding="utf-8").replace("Módulo 3 · Proyecto final", "Módulo 3 · Simulacros")
        self.plan.write_text(text, encoding="utf-8")
        self.assertEqual(self.estado()["modulos"][-1]["proyecto"], True)
        self.assertNotIn("sin línea de examen: 2, 3", self.ok("check", "sql").stdout)

    # ---------------------------------------------------------------- bloques: el cuaderno es el aula

    def test_la_plantilla_de_leccion_no_trae_marcadores_ni_comentarios(self):
        self.init_topic()
        out = self.ok("leccion", "sql", "1.1").stdout
        self.assertIn(" bloque sql 1.1 1", out)
        text = self.note_path("1.1").read_text(encoding="utf-8")
        self.assertNotIn("[[", text)
        self.assertNotIn("<!--", text)
        self.assertIn("- a\n", text)
        err = self.fails("completar", "sql", "1.1").stderr
        self.assertIn("«Resumen con tus palabras» y «Fuentes» sin contenido", err)

    def test_bloque_crea_la_nota_con_la_cabecera_y_numera_el_bloque(self):
        self.init_topic()
        out = self.ok("bloque", "sql", "1.1", stdin=HEADER + "\n" + BLOQUE_1).stdout
        self.assertIn("bloque 1 de 2 en el cuaderno", out)
        self.assertIn("cuaderno.html#/t/sql/l/1.1/b1", out)
        self.assertIn("Espera: el intento del reto 1.", out)
        text = self.note_path("1.1").read_text(encoding="utf-8")
        self.assertIn("## 📖 Teoría · 1. Qué devuelve SELECT", text)
        self.assertIn("## 🛠 Práctica · 1. Qué devuelve SELECT", text)
        self.assertEqual(text.count("## Objetivos"), 1)
        self.assertNotIn("Al terminar podrás:\n\n- a\n", text)
        self.assertLess(text.index("## Objetivos"), text.index("## 📖 Teoría"))
        self.assertLess(text.index("## ❓ Preguntas · 1."), text.index("## Resumen con tus palabras"))
        step = self.siguiente()
        self.assertEqual((step["bloque"]["n"], step["bloque"]["total"]), (1, 2))
        self.assertEqual(step["bloque"]["espera"], "el intento del reto 1")
        self.assertTrue(step["bloque"]["enlace"].endswith("cuaderno.html#/t/sql/l/1.1/b1"))
        self.assertTrue(any(" corregir sql 1.1" in c for c in step["comandos"]))
        self.assertEqual(step["plan"], ["Objetivo: elegir columnas."])
        self.assertEqual(self.estado()["actual"]["bloque"]["espera"], "el intento del reto 1")

    def test_bloque_no_escribe_soluciones_ni_se_salta_lo_pendiente(self):
        self.init_topic()
        sol = BLOQUE_1 + "\n<details>\n<summary>Solución</summary>\n\nSELECT title, year;\n\n</details>\n"
        self.assertIn("solución", self.fails("bloque", "sql", "1.1", stdin=sol).stderr)
        self.assertFalse(list((self.space / "sql" / "lecciones").glob("1.1-*")))
        self.assertIn("coach corregir", self.fails("bloque", "sql", "1.1", stdin=BLOQUE_1 + "\n**Tu intento:** x").stderr)
        self.ok("bloque", "sql", "1.1", stdin=HEADER + BLOQUE_1)
        self.assertIn("ya está escrito", self.fails("bloque", "sql", "1.1", "1", stdin=BLOQUE_1).stderr)
        bloque_2 = "## 📖 Teoría · 2. WHERE\n\nFiltra filas.\n"
        self.assertIn("aún espera el intento del reto 1", self.fails("bloque", "sql", "1.1", stdin=bloque_2).stderr)
        self.assertIn("estás escribiendo el bloque 3", self.fails("bloque", "sql", "1.1", "3", "--forzar",
                                                                 stdin=bloque_2).stderr)
        self.ok("bloque", "sql", "1.1", "--forzar", stdin=bloque_2)
        self.assertIn("## 📖 Teoría · 2. WHERE", self.note_path("1.1").read_text(encoding="utf-8"))

    def test_corregir_un_reto_con_segundo_intento_y_la_solucion_al_cerrarlo(self):
        self.init_topic()
        self.ok("bloque", "sql", "1.1", stdin=HEADER + BLOQUE_1)
        solucion = "<details>\n<summary>Solución</summary>\n\n`SELECT title, year FROM juegos;`\n\n</details>"
        self.assertIn("después del intento", self.fails("corregir", "sql", "1.1", stdin=solucion).stderr)
        out = self.ok("corregir", "sql", "1.1",
                      stdin="**Tu intento:** `SELECT title year`\n\n**Veredicto:** ✘ falta la coma.").stdout
        self.assertIn("reto 1 intento registrado; queda el segundo intento", out)
        text = self.note_path("1.1").read_text(encoding="utf-8")
        self.assertNotIn("<summary>Solución", text)
        self.assertLess(text.index("<summary>Pista 1"), text.index("**Tu intento:**"))
        self.assertLess(text.index("**Tu intento:**"), text.index("## ❓ Preguntas"))
        self.assertEqual(self.siguiente()["bloque"]["espera"], "el segundo intento del reto 1 (la solución, al cerrarlo)")
        out = self.ok("corregir", "sql", "1.1", stdin="**Segundo intento:** `SELECT title, year` · **Veredicto:** ✔ "
                                                       "con la pista 1\n\n" + solucion).stdout
        self.assertIn("reto 1 cerrado", out)
        self.assertIn("espera las respuestas a P1–P2", out)

    def test_corregir_cada_pregunta_en_su_sitio_y_pasar_al_bloque_siguiente(self):
        self.init_topic()
        self.ok("bloque", "sql", "1.1", stdin=HEADER + BLOQUE_1)
        self.ok("corregir", "sql", "1.1", stdin="**Tu intento:** ok · **Veredicto:** ✔")
        self.assertIn("No encuentro la pregunta P9", self.fails("corregir", "sql", "1.1",
                                                                stdin="**P9.** tu respuesta: x ✔").stderr)
        out = self.ok("corregir", "sql", "1.1", stdin="**P1.** tu respuesta: *«la tabla»* ✔" + DETALLE % "El origen."
                      + "**P2.** *«a»* ✘ Pista: mira la columna.").stdout
        self.assertIn("P1 corregida · P2 espera el segundo intento", out)
        text = self.note_path("1.1").read_text(encoding="utf-8")
        self.assertIn("**P1.** ¿Qué hace `FROM`? — tu respuesta: *«la tabla»* ✔\n\n<details>", text)
        self.assertIn("**Tu respuesta:** *«a»* ✘ Pista: mira la columna.", text)
        self.assertLess(text.index("| 1 | 2 |"), text.index("**Tu respuesta:**"))
        self.assertEqual(text.count("**P2.**"), 1)
        out = self.ok("corregir", "sql", "1.1", stdin="**P2.** *«2»* ✔" + DETALLE % "La columna b.").stdout
        self.assertIn("**Segundo intento:** *«2»* ✔", self.note_path("1.1").read_text(encoding="utf-8"))
        self.assertIn("bloque 1 terminado: escribe el bloque 2 de 2 (Filtrar con WHERE)", out)
        self.assertTrue(any(" bloque sql 1.1 2" in c for c in self.siguiente()["comandos"]))
        self.ok("bloque", "sql", "1.1", stdin="## 📖 Teoría · WHERE\n\nFiltra filas.\n")
        self.assertIn("## 📖 Teoría · 2. WHERE", self.note_path("1.1").read_text(encoding="utf-8"))
        self.assertIn("bloques terminados", self.siguiente()["texto"])

    def test_completar_exige_el_cierre_con_contenido_y_nada_pendiente(self):
        self.init_topic()
        self.ok("bloque", "sql", "1.1", stdin=HEADER.replace("2. **Filtrar con WHERE** — 📖 → 🛠\n", "") + BLOQUE_1)
        self.ok("nota", "sql", "1.1", stdin="## Resumen con tus palabras\n\n«Columnas.»\n\n## Fuentes\n\n"
                                              "- [SQLite](https://sqlite.org)")
        self.assertIn("el bloque 1 aún espera el intento del reto 1", self.fails("completar", "sql", "1.1").stderr)
        self.ok("corregir", "sql", "1.1", stdin="**Tu intento:** ok · **Veredicto:** ✔\n\n**P1.** tu respuesta: *a* ✔"
                                                  "\n\n**P2.** tu respuesta: *2* ✔")
        self.ok("completar", "sql", "1.1")

    def test_nota_no_escribe_una_solucion_sin_el_intento(self):
        self.init_topic()
        self.ok("leccion", "sql", "1.1")
        reto = ("## 🛠 Práctica · 1. X\n\n### 🧩 Reto 1 · X\n\n**Resultado esperado**\n\nAlgo.\n\n"
                "<details>\n<summary>Solución</summary>\n\nY\n\n</details>")
        self.assertIn("sin el intento", self.fails("nota", "sql", "1.1", stdin=reto).stderr)
        self.assertIn("coach bloque", self.fails("nota", "sql", "1.1", stdin="## 📖 Teoría · 1. X\n\nAlgo.").stderr)
        self.ok("nota", "sql", "1.1", "--forzar", stdin=reto)
        self.assertIn("el reto 1 tiene la solución pero no el intento", self.ok("check", "sql").stdout)

    def test_el_repaso_se_hace_en_su_nota_del_dia(self):
        self.init_topic()
        self.lesson_with_note("1.1")
        self.ok("completar", "sql", "1.1")
        self.ok("hueco", "sql", "Confunde FROM con WHERE")
        self.assertIn("Aún no hay nota de repaso", self.fails("nota", "sql", "repaso", stdin="**P1.** x").stderr)
        self.day = DAY0 + timedelta(days=3)
        out = self.ok("repaso", "sql").stdout
        self.assertIn("repasos/2026-11-16.md", out)
        self.assertIn("cuaderno.html#/t/sql/repaso", out)
        nota = self.read("sql/repasos/2026-11-16.md")
        self.assertIn("- **1.1** Primera (lección)", nota)
        self.assertIn("- **H1** Confunde FROM con WHERE (hueco)", nota)
        self.ok("nota", "sql", "repaso", stdin="**P1.** (1.1) ¿Qué elige SELECT?\n\n**P2.** (H1) ¿Qué filtra WHERE?")
        self.assertIn("Respuesta completa", self.fails("nota", "sql", "repaso",
                                                       stdin="**P3.** x" + DETALLE % "y").stderr)
        out = self.ok("corregir", "sql", "repaso", stdin="**P1.** tu respuesta: *columnas* ✔\n\n"
                                                          "**P2.** tu respuesta: *columnas* ✘").stdout
        self.assertNotIn("Quedan por corregir", out)
        self.assertIn("el del primer intento", out)
        self.assertIn("solo hay preguntas", self.fails("corregir", "sql", "repaso", stdin="algo").stderr)
        self.ok("repaso", "sql", "1.1", "--bien")
        self.ok("repaso", "sql", "H1", "--mal")
        nota = self.read("sql/repasos/2026-11-16.md")
        self.assertIn("**P2.** (H1) ¿Qué filtra WHERE? — tu respuesta: *columnas* ✘", nota)
        self.assertIn("| 2026-11-16 | Lección 1.1: bien |", nota)
        self.assertIn("| 2026-11-16 | Hueco H1: a reforzar |", nota)

    def test_el_examen_se_corrige_en_su_nota(self):
        self.init_topic()
        out = self.ok("examen", "sql", "1").stdout
        self.assertIn(" corregir sql M1", out)
        self.assertIn("cuaderno.html#/t/sql/examen/1", out)
        exam = next((self.space / "sql" / "examenes").glob("m1-*.md"))
        self.assertNotIn("<!--", exam.read_text(encoding="utf-8"))
        self.assertNotIn("coach nota", exam.read_text(encoding="utf-8"))
        self.ok("nota", "sql", "M1", stdin="**P1.** ¿Qué hace WHERE?\n\n**P2.** ¿Y ORDER BY?")
        self.ok("nota", "sql", "M1", "--seccion", "tarea", stdin="Escribe una consulta con WHERE.")
        out = self.ok("corregir", "sql", "M1", stdin="**Tu intento:** `SELECT * FROM t WHERE a > 1;` · **Veredicto:** ✔"
                                                      "\n\n**P1.** tu respuesta: *filtra* ✔\n\n"
                                                      "**P2.** tu respuesta: *ordena* ✔").stdout
        self.assertIn("Todo corregido", out)
        self.assertIn(" examen sql 1 --resultado", out)
        text = exam.read_text(encoding="utf-8")
        self.assertIn("**Tu intento:**", text[text.index("## Tarea práctica"):text.index("## Resultado")])
        self.assertIn("**P1.** ¿Qué hace WHERE? — tu respuesta: *filtra* ✔", text)

    def test_build_escribe_el_latido_del_cuaderno(self):
        self.init_topic()
        self.ok("build")
        latido = (self.space / ".cuaderno-version.js").read_text(encoding="utf-8")
        huella = re.search(r'coachLatido\("([0-9a-f]{8})"\)', latido).group(1)
        self.assertIn('"huella":"%s"' % huella, (self.space / "cuaderno.html").read_text(encoding="utf-8"))
        self.ok("build")
        self.assertEqual((self.space / ".cuaderno-version.js").read_text(encoding="utf-8"), latido)
        self.ok("glosario", "sql", "Tabla", "Conjunto de filas.")
        self.assertNotEqual((self.space / ".cuaderno-version.js").read_text(encoding="utf-8"), latido)

    def test_bloque_rechaza_soluciones_con_otro_nombre_y_las_pistas_no_cierran(self):
        self.init_topic()
        for summary in ("💡 Ver solución", "Answer", "<b>Solución</b>", "Respuesta"):
            texto = BLOQUE_1 + "\n<details>\n<summary>%s</summary>\n\nx\n\n</details>\n" % summary
            self.assertIn("solución", self.fails("bloque", "sql", "1.1", stdin=texto).stderr, summary)
        pista = BLOQUE_1 + "\n<details>\n<summary>💡 Pista</summary>\n\nMira FROM.\n\n</details>\n"
        self.ok("bloque", "sql", "1.1", stdin=HEADER + pista.replace("Formato", "Formato de tu respuesta: ") +
                "\nFormato de tu respuesta: una línea.\n")
        self.ok("corregir", "sql", "1.1", stdin="**Tu intento:** ok · **Veredicto:** ✔")
        self.assertEqual(self.siguiente()["bloque"]["espera"], "las respuestas a P1–P2")

    def test_bloque_exige_secciones_de_bloque_preguntas_nuevas_y_orden(self):
        self.init_topic()
        self.assertIn("no es una sección de bloque", self.fails("bloque", "sql", "1.1",
                                                                stdin=BLOQUE_1 + "\n## Ejemplo\n\nAlgo.").stderr)
        self.assertIn("no tiene preguntas", self.fails("bloque", "sql", "1.1",
                                                       stdin="## ❓ Preguntas · 1. Nada\n\nPiensa.").stderr)
        self.assertIn("el 1, no el 2", self.fails("bloque", "sql", "1.1", "2", stdin=BLOQUE_1.replace("· 1.", "· 2.")).stderr)
        self.ok("bloque", "sql", "1.1", stdin=HEADER + BLOQUE_1)
        self.ok("corregir", "sql", "1.1", stdin="**Tu intento:** ok · **Veredicto:** ✔\n\n**P1.** tu respuesta: *a* ✔"
                                                  "\n\n**P2.** tu respuesta: *2* ✔")
        repetida = "## 🛠 Práctica · 2. X\n\n### 🧩 Reto 2 · X\n\n**Resultado esperado**\n\nAlgo.\n\n" \
                   "## ❓ Preguntas · 2. Y\n\n- **P1.** ¿Otra vez?"
        self.assertIn("la siguiente libre es P3", self.fails("bloque", "sql", "1.1", stdin=repetida).stderr)
        self.ok("bloque", "sql", "1.1", stdin=repetida.replace("**P1.**", "**P3.**"))
        self.ok("corregir", "sql", "1.1", stdin="**Tu intento:** y · **Veredicto:** ✔")
        self.assertEqual(self.siguiente()["bloque"]["espera"], "la respuesta a P3")

    def test_un_fallo_en_el_primer_intento_no_lleva_la_solucion(self):
        self.init_topic()
        self.ok("bloque", "sql", "1.1", stdin=HEADER + BLOQUE_1)
        solucion = "\n\n<details>\n<summary>Solución</summary>\n\nz\n\n</details>"
        self.assertIn("segundo intento", self.fails("corregir", "sql", "1.1",
                                                    stdin="**Tu intento:** x · **Veredicto:** ✘" + solucion).stderr)
        self.ok("corregir", "sql", "1.1", stdin="**Tu intento:** x · **Veredicto:** ✔" + solucion)
        self.assertIn("segundo intento", self.fails("corregir", "sql", "1.1",
                                                    stdin="**P1.** tu respuesta: *b* ✘" + DETALLE % "La tabla.").stderr)
        self.ok("corregir", "sql", "1.1", "--forzar", stdin="**P1.** tu respuesta: *b* ✘" + DETALLE % "La tabla.")

    def test_saltar_un_bloque_lo_deja_aplazado(self):
        self.init_topic()
        self.ok("bloque", "sql", "1.1", stdin=HEADER + BLOQUE_1)
        out = self.ok("bloque", "sql", "1.1", "--forzar", stdin="## 🛠 Práctica · 2. W\n\n### 🧩 Reto 2 · W\n\n"
                                                                  "**Resultado esperado**\n\nFilas.").stdout
        self.assertIn("aplazado", out)
        self.assertIn("**Aplazado:**", self.note_path("1.1").read_text(encoding="utf-8"))
        self.assertEqual(self.siguiente()["bloque"]["n"], 2)
        self.assertIn("reto 2 cerrado", self.ok("corregir", "sql", "1.1",
                                                stdin="**Tu intento:** w · **Veredicto:** ✔").stdout)
        self.ok("nota", "sql", "1.1", stdin="## Resumen con tus palabras\n\n«x»\n\n## Fuentes\n\n- [S](https://sqlite.org)")
        self.assertIn("quedan aplazados: reto 1, P1, P2", self.fails("completar", "sql", "1.1").stderr)

    def test_completar_pide_los_bloques_del_mapa_y_sin_mapa_se_puede_seguir(self):
        self.init_topic()
        self.ok("bloque", "sql", "1.1", stdin=HEADER + BLOQUE_1)
        self.ok("corregir", "sql", "1.1", stdin="**Tu intento:** ok · **Veredicto:** ✔\n\n**P1.** tu respuesta: *a* ✔"
                                                  "\n\n**P2.** tu respuesta: *2* ✔")
        self.ok("nota", "sql", "1.1", stdin="## Resumen con tus palabras\n\n«x»\n\n## Fuentes\n\n- [S](https://sqlite.org)")
        self.assertIn("faltan los bloques 2 del mapa", self.fails("completar", "sql", "1.1").stderr)
        self.ok("bloque", "sql", "1.2", stdin=BLOQUE_1)
        self.ok("corregir", "sql", "1.2", stdin="**Tu intento:** ok · **Veredicto:** ✔\n\n**P1.** tu respuesta: *a* ✔"
                                                  "\n\n**P2.** tu respuesta: *2* ✔")
        step = self.siguiente()
        self.assertIn("no tiene mapa", step["texto"])
        self.assertTrue(any(" bloque sql 1.2 2" in c for c in step["comandos"]))

    def test_una_pregunta_dentro_de_un_comentario_no_cuenta(self):
        self.init_topic()
        self.ok("bloque", "sql", "1.1", stdin=HEADER + BLOQUE_1.replace(
            "**P2.**", "<!-- para más adelante:\n**P9.** ¿Y JOIN?\n-->\n\n**P2.**"))
        self.ok("corregir", "sql", "1.1", stdin="**Tu intento:** ok · **Veredicto:** ✔\n\n**P1.** tu respuesta: *a* ✔"
                                                  "\n\n**P2.** tu respuesta: *2* ✔")
        self.assertIn("bloque 1 terminado", self.siguiente()["texto"])

    def test_una_nota_de_la_plantilla_30_no_cuenta_como_bloque(self):
        self.copy_fixture()
        plantilla = (FIXTURE_PLANTILLA / "2.1-primeros-pasos-con-hilt.md").read_text(encoding="utf-8")
        path = self.space / "hilt" / "lecciones" / "2.1-configurar-hilt-con-ksp.md"
        path.write_text(plantilla, encoding="utf-8")
        text = self.plan_hilt().replace('leccion_actual: "1.3"', 'leccion_actual: "2.1"')
        (self.space / "hilt" / "PLAN.md").write_text(text, encoding="utf-8")
        step = json.loads(self.ok("siguiente", "hilt", "--json").stdout)
        step = step.get("despues", step)
        self.assertIn("la nota aún no tiene bloques", step["texto"])
        out = self.ok("bloque", "hilt", "2.1", stdin=HEADER + BLOQUE_1).stdout
        self.assertIn("Quitadas 3 sección(es) de la plantilla", out)
        nota = path.read_text(encoding="utf-8")
        self.assertNotIn("[[COMPLETAR: subtítulo]]", nota)
        self.assertIn("## 📖 Teoría · 1. Qué devuelve SELECT", nota)

    def plan_hilt(self):
        return (self.space / "hilt" / "PLAN.md").read_text(encoding="utf-8")

    # ---------------------------------------------------------------- glosario y dudas

    def test_glosario_inserta_en_orden_y_actualiza(self):
        self.init_topic()
        self.ok("leccion", "sql", "1.1")
        self.ok("glosario", "sql", "Tabla", "Conjunto de filas.", "Columna", "Atributo.")
        self.ok("glosario", "sql", "Índice", "Estructura que acelera búsquedas.", "--leccion", "1.2")
        self.ok("glosario", "sql", "Tabla", "Conjunto de filas con las mismas columnas.")
        rows = [l for l in self.read("sql/GLOSARIO.md").splitlines() if l.startswith("| **")]
        self.assertEqual([re.search(r"\*\*(.+?)\*\*", r).group(1) for r in rows], ["Columna", "Índice", "Tabla"])
        self.assertIn("mismas columnas", rows[2])
        self.assertIn("[1.1](lecciones/1.1-primera.md)", rows[0])
        self.assertTrue(rows[1].endswith("| 1.2 |"))

    def test_duda_va_arriba_debajo_del_comentario(self):
        self.init_topic()
        self.ok("duda", "sql", "¿Primera?", "--respuesta", "Sí.")
        self.ok("duda", "sql", "¿Segunda?", "--respuesta", "No.", "--contexto", "Reto 1", "--fuente",
                "[SQLite](https://sqlite.org)")
        text = self.read("sql/DUDAS.md")
        self.assertNotIn("Aún no hay dudas", text)
        self.assertLess(text.index("-->"), text.index("¿Segunda?"))
        self.assertLess(text.index("¿Segunda?"), text.index("¿Primera?"))
        self.assertIn("- **Fuente:** [SQLite](https://sqlite.org)", text)
        self.assertEqual(self.estado()["slug"], "sql")

    # ---------------------------------------------------------------- huecos y repasos

    def test_hueco_abre_repasa_y_cierra_con_su_calendario(self):
        self.init_topic()
        self.ok("hueco", "sql", "Confunde FROM con WHERE", "--leccion", "1.1")
        gap = self.estado()["huecos"][0]
        self.assertEqual((gap["id"], gap["proximo_repaso"], gap["estado"], gap["intentos"]),
                         ("H1", "2026-11-14", "abierto", "2"))
        self.day = DAY0 + timedelta(days=1)
        self.ok("hueco", "sql", "H1", "--bien")
        gap = self.estado()["huecos"][0]
        self.assertEqual((gap["proximo_repaso"], gap["racha"]), ("2026-11-17", 1))
        self.ok("hueco", "sql", "H1", "--mal")
        gap = self.estado()["huecos"][0]
        self.assertEqual((gap["proximo_repaso"], gap["racha"], gap["intentos"]), ("2026-11-15", 0, "3"))
        self.ok("hueco", "sql", "H1", "--cerrar")
        self.assertEqual(self.estado()["huecos_abiertos"], [])
        self.assertIn("Indica uno", self.fails("hueco", "sql", "H1", "--bien", "--mal").stderr)

    def test_hueco_crea_la_seccion_si_falta(self):
        self.init_topic()
        text = self.plan.read_text(encoding="utf-8")
        start, end = text.index("## Huecos abiertos"), text.index("## Bitácora")
        self.plan.write_text(text[:start] + text[end:], encoding="utf-8")
        self.ok("hueco", "sql", "Algo")
        text = self.plan.read_text(encoding="utf-8")
        self.assertLess(text.index("## Huecos abiertos"), text.index("## Bitácora"))

    def test_repaso_lista_lo_vencido_mezclado_y_reprograma(self):
        self.init_topic()
        self.lesson_with_note("1.1")
        self.ok("completar", "sql", "1.1")
        self.ok("hueco", "sql", "Confunde FROM con WHERE")
        self.assertIn("Nada vence hoy", self.ok("repaso", "sql").stdout)
        self.day = DAY0 + timedelta(days=3)
        data = json.loads(self.ok("repaso", "sql", "--json").stdout)
        self.assertEqual(sorted(e["id"] for e in data["elementos"]), ["1.1", "H1"])
        leccion = next(e for e in data["elementos"] if e["id"] == "1.1")
        self.assertEqual(leccion["preguntas"][0]["pregunta"], "¿Qué hace `FROM`?")
        self.assertIn("tabla de origen", leccion["preguntas"][0]["respuesta"])
        again = json.loads(self.ok("repaso", "sql", "--json").stdout)
        self.assertEqual([e["id"] for e in data["elementos"]], [e["id"] for e in again["elementos"]])
        self.ok("repaso", "sql", "1.1", "--bien")
        note = self.note_path("1.1").read_text(encoding="utf-8")
        self.assertIn("repaso: 2026-11-23", note)
        self.assertIn("repasos: 1", note)
        self.ok("repaso", "sql", "1.1", "--mal")
        note = self.note_path("1.1").read_text(encoding="utf-8")
        self.assertIn("repaso: 2026-11-17", note)
        self.assertIn("Repaso espaciado: a reforzar", note)

    def test_una_leccion_se_consolida_tras_todos_sus_repasos(self):
        self.init_topic()
        self.lesson_with_note("1.1")
        self.ok("completar", "sql", "1.1")
        for _ in range(5):
            out = self.ok("repaso", "sql", "1.1", "--bien").stdout
        self.assertIn("consolidada", out)
        self.assertEqual(self.estado()["repasos"], {"vencidos": [], "proximo": None})

    # ---------------------------------------------------------------- exámenes y sesión

    def test_examen_prepara_la_nota_y_registra_el_resultado(self):
        self.init_topic()
        out = self.ok("examen", "sql", "1").stdout
        self.assertIn("cubre 1.1, 1.2", out)
        exam = next((self.space / "sql" / "examenes").glob("m1-*.md"))
        self.assertIn("- 1.1 Primera", exam.read_text(encoding="utf-8"))
        self.ok("nota", "sql", "M1", stdin="**P1.** ¿Qué hace WHERE? — tu respuesta: *filtra* ✔")
        self.ok("examen", "sql", "M1", "--resultado", "4/6", "--tarea", "si")
        self.assertRegex(self.lesson_line_exam(), r"^- \[ \] \*\*Examen M1\*\* — 4/6 \(66 %\) · tarea hecha el 2026-11-13 · repetir$")
        self.ok("examen", "sql", "1", "--resultado", "5/6", "--tarea", "si")
        self.assertRegex(self.lesson_line_exam(), r"^- \[x\] \*\*Examen M1\*\* — 5/6 \(83 %\) · tarea hecha · aprobado")
        exam_text = exam.read_text(encoding="utf-8")
        self.assertIn("estado: aprobado", exam_text)
        self.assertLess(exam_text.index("## Preguntas"), exam_text.index("**P1.**"))
        self.assertLess(exam_text.index("**P1.**"), exam_text.index("## Tarea práctica"))
        resultado = exam_text[exam_text.index("## Resultado"):exam_text.index("## Historial")]
        self.assertIn("**5/6 (83 %)** · tarea hecha · aprobado el 2026-11-13.", resultado)
        self.assertNotIn("Pendiente", resultado)
        self.assertTrue(self.estado()["examenes"][0]["hecho"])
        self.assertIn("aciertos/total", self.fails("examen", "sql", "1", "--resultado", "7/6", "--tarea", "si").stderr)

    def lesson_line_exam(self):
        return next(l for l in self.plan.read_text(encoding="utf-8").splitlines() if "**Examen M1**" in l)

    def test_examen_de_un_modulo_sin_linea_la_anade(self):
        self.init_topic()
        self.ok("examen", "sql", "2")
        lines = self.plan.read_text(encoding="utf-8").splitlines()
        i = next(i for i, l in enumerate(lines) if "**2.1 " in l)
        self.assertTrue(lines[i + 1].startswith("- [ ] **Examen M2**"))

    def test_el_examen_exige_la_tarea_y_se_repite_tras_repasar_sus_huecos(self):
        self.init_topic()
        self.ok("completar", "sql", "1.1", "--convalidada")
        self.ok("completar", "sql", "1.2", "--convalidada")
        self.assertIn("--tarea si", self.fails("examen", "sql", "1", "--resultado", "5/6").stderr)
        self.ok("examen", "sql", "1", "--resultado", "3/6", "--tarea", "si")
        self.ok("hueco", "sql", "Filtros con OR", "--examen", "1")
        gap = self.estado()["huecos"][0]
        self.assertEqual((gap["detectado"], gap["intentos"]), ("Examen M1 (2026-11-13)", "1"))
        self.assertNotEqual(self.siguiente()["tipo"], "examen")
        self.day = DAY0 + timedelta(days=1)
        self.ok("hueco", "sql", "H1", "--bien")
        self.assertEqual(self.siguiente()["tipo"], "examen")

    def test_el_repaso_tiene_un_limite_diario(self):
        self.init_topic()
        for i in range(8):
            self.ok("hueco", "sql", "Hueco %d" % i)
        self.day = DAY0 + timedelta(days=1)
        self.assertEqual(len(json.loads(self.ok("repaso", "sql", "--json").stdout)["elementos"]), 6)
        for i in range(1, 7):
            self.ok("hueco", "sql", "H%d" % i, "--bien")
        self.assertIn("Ya hiciste 6 repasos hoy", self.ok("repaso", "sql").stdout)
        self.assertEqual(self.siguiente()["tipo"], "leccion")

    def test_repaso_de_una_leccion_sin_completar_termina_con_codigo_2(self):
        self.init_topic()
        self.ok("leccion", "sql", "1.1")
        self.assertIn("no está completada", self.fails("repaso", "sql", "1.1", "--bien").stderr)

    def test_siguiente_avisa_de_un_espacio_en_el_home(self):
        home = Path(self.tmp.name) / "home"
        (home / "aprendizaje" / "ingles").mkdir(parents=True)
        (home / "aprendizaje" / "ingles" / "PLAN.md").write_text("---\ntema: Inglés\n---\n", encoding="utf-8")
        env = dict(ENV, SOURCE_DATE_EPOCH=epoch(self.day), HOME=str(home))
        result = subprocess.run([sys.executable, str(SCRIPT), "siguiente"], cwd=str(self.project), env=env,
                                capture_output=True, text=True, encoding="utf-8")
        self.assertIn("tiene: ingles", result.stdout)
        self.assertFalse(self.space.exists())

    def test_build_y_check_ignoran_el_material_de_practica(self):
        self.init_topic()
        junk = self.space / "sql" / "practica" / "node_modules" / "x"
        junk.mkdir(parents=True)
        (junk / "README.md").write_text("[roto](no.md)\n```\nsin cerrar\n", encoding="utf-8")
        self.ok("build")
        self.assertNotIn("practica/", (self.space / "cuaderno.html").read_text(encoding="utf-8"))
        self.assertNotIn("practica", self.ok("check", "sql").stdout)

    def test_check_entiende_vallas_anidadas(self):
        self.init_topic()
        with open(str(self.space / "sql/GLOSARIO.md"), "a", encoding="utf-8") as f:
            f.write("\n````markdown\n```sql\nSELECT 1;\n```\n````\n")
        self.assertNotIn("sin cerrar", self.ok("check", "sql").stdout)

    def test_doble_guion_termina_las_opciones(self):
        self.init_topic()
        self.ok("glosario", "sql", "--", "--force", "Opción que fuerza la operación.")
        self.assertIn("| **--force** |", self.read("sql/GLOSARIO.md"))

    def test_un_examen_suspendido_por_la_tarea_no_aprueba(self):
        self.init_topic()
        self.ok("examen", "sql", "1", "--resultado", "6/6", "--tarea", "no")
        self.assertTrue(self.lesson_line_exam().startswith("- [ ]"))

    def test_sesion_anade_la_bitacora_y_devuelve_el_siguiente_paso(self):
        self.init_topic()
        out = self.ok("sesion", "sql", "--logros", "Primeras consultas", "--lecciones", "1.1").stdout
        self.assertIn("check: sin errores", out)
        self.assertIn("Siguiente paso: Empezar la lección 1.1", out)
        self.assertIn("Sin repasos programados", out)
        last = [l for l in self.plan.read_text(encoding="utf-8").splitlines() if l.startswith("| 2026-")][-1]
        self.assertEqual(last, "| 2026-11-13 | 1.1 | Primeras consultas | Empezar la lección 1.1 · Primera. |")
        self.assertEqual(self.estado()["sesiones"], 1)

    # ---------------------------------------------------------------- estado, build y check

    def test_estado_json_resume_examenes_huecos_y_repasos(self):
        self.init_topic()
        estado = self.estado()
        self.assertEqual([e["modulo"] for e in estado["examenes"]], ["1"])
        self.assertEqual([m["proyecto"] for m in estado["modulos"]], [False, False, True])
        self.assertEqual(estado["formato"], 2)
        self.assertFalse(estado["pendiente"]["plan"])

    def test_build_genera_el_cuaderno(self):
        self.init_topic()
        self.ok("build")
        html = (self.space / "cuaderno.html").read_text(encoding="utf-8")
        self.assertIn("SQL desde cero", html)
        self.assertNotIn("\"__COACH_DATA__\"", html)

    def test_check_avisa_los_enlaces_rotos_sin_fallar(self):
        self.init_topic()
        with open(str(self.space / "sql/GLOSARIO.md"), "a", encoding="utf-8") as f:
            f.write("\n[roto](no-existe.md)\n")
        self.assertIn("enlace roto a no-existe.md", self.ok("check", "sql").stdout)

    def test_check_avisa_de_retos_sin_resultado_ni_intento(self):
        self.init_topic()
        self.ok("leccion", "sql", "1.1")
        self.ok("nota", "sql", "1.1", stdin="### 🧩 Reto 1 · Sin nada\n\nHaz algo.")
        self.ok("completar", "sql", "1.1", "--forzar")
        out = self.ok("check", "sql").stdout
        self.assertIn("no tiene **Resultado esperado**", out)
        self.assertIn("no registra el intento", out)

    def test_check_avisa_de_modulos_sin_examen(self):
        self.init_topic()
        self.assertIn("módulo(s) sin línea de examen: 2", self.ok("check", "sql").stdout)

    # ---------------------------------------------------------------- compatibilidad 3.0.1

    def copy_fixture(self):
        shutil.copytree(str(FIXTURE_301), str(self.space))

    def snapshot(self):
        return {p.relative_to(self.space).as_posix(): p.read_text(encoding="utf-8")
                for p in self.space.rglob("*.md") if ".respaldos" not in p.parts}

    def test_un_espacio_301_funciona_sin_migrar(self):
        self.copy_fixture()
        estado = json.loads(self.ok("estado", "hilt", "--json").stdout)["temas"][0]
        self.assertEqual((estado["hechas"], estado["total"], estado["formato"]), (2, 25, 1))
        self.assertEqual([g["id"] for g in estado["huecos_abiertos"]], ["H1", "H2"])
        self.assertEqual(estado["examenes"], [])
        check = self.ok("check", "hilt").stdout
        self.assertIn("Sin errores", check)
        self.assertNotIn("sin línea de examen", check)
        self.assertIn("coach migrar --dry-run", check)
        self.ok("build")

    def test_una_leccion_301_a_medias_espera_su_practica(self):
        self.copy_fixture()
        step = json.loads(self.ok("siguiente", "hilt", "--json").stdout)
        self.assertEqual(step["tipo"], "repaso")
        step = step["despues"]
        self.assertEqual((step["bloque"]["n"], step["bloque"]["total"]), (2, 2))
        self.assertEqual(step["bloque"]["espera"], "el intento de la práctica 2")
        out = self.ok("corregir", "hilt", "1.3",
                      stdin="**Tu intento:** el build falló con `MissingBinding` · **Veredicto:** ✔").stdout
        self.assertIn("práctica 2 cerrada", out)
        self.assertIn("bloques terminados", out)

    def test_una_leccion_31_a_medias_sigue_por_el_bloque_1(self):
        shutil.copytree(str(FIXTURE_31), str(self.space))
        step = json.loads(self.ok("siguiente", "algebra", "--json").stdout)
        self.assertIn("la nota aún no tiene bloques", step["texto"])
        self.assertTrue(any(" bloque algebra 1.3 1" in c for c in step["comandos"]))
        self.ok("bloque", "algebra", "1.3", stdin=HEADER + BLOQUE_1)
        text = next((self.space / "algebra" / "lecciones").glob("1.3-*.md")).read_text(encoding="utf-8")
        self.assertNotIn("<!--", text)
        self.assertNotIn("COMPLETAR", text[text.index("## Objetivos"):text.index("## 📖")])
        self.assertLess(text.index("## ❓ Preguntas · 1."), text.index("## Resumen con tus palabras"))
        step = json.loads(self.ok("siguiente", "algebra", "--json").stdout)
        self.assertEqual((step["bloque"]["n"], step["bloque"]["total"]), (1, 2))
        self.assertIn("Sin errores", self.ok("check", "algebra").stdout)

    def test_migrar_anade_sin_borrar_con_respaldo_e_idempotente(self):
        self.copy_fixture()
        before = self.snapshot()
        self.assertIn("simulación", self.ok("migrar", "--dry-run").stdout)
        self.assertEqual(self.snapshot(), before)
        out = self.ok("migrar").stdout
        self.assertIn("Copia de seguridad", out)
        backups = list((self.space / ".respaldos").iterdir())
        self.assertEqual(len(backups), 1)
        for rel, text in before.items():
            self.assertEqual((backups[0] / rel).read_text(encoding="utf-8"), text, rel)
        after = self.snapshot()
        for rel, text in before.items():
            new_lines = after[rel].splitlines()
            for line in text.splitlines():
                self.assertIn(line, new_lines, "%s perdió «%s»" % (rel, line))
        estado = json.loads(self.ok("estado", "hilt", "--json").stdout)["temas"][0]
        self.assertEqual(estado["formato"], 2)
        self.assertEqual([e["modulo"] for e in estado["examenes"]], ["1", "2", "3", "4", "5", "6"])
        self.assertIn("repaso: 2026-11-13", after["hilt/lecciones/1.2-di-manual-constructor-contenedor-y-fabricas.md"])
        self.assertIn("| Pasos |", after["METODO.md"])
        self.assertIn("no hay nada que migrar", self.ok("migrar").stdout)
        self.assertEqual(self.snapshot(), after)
        self.assertEqual(len(list((self.space / ".respaldos").iterdir())), 1)

    # ---------------------------------------------------------------- visor

    def formato(self, inputs):
        """Ejecuta CoachFormato (el <script id="coach-formato"> del cuaderno) con Node sobre cada entrada."""
        node = shutil.which("node")
        if not node:
            self.skipTest("Node no está instalado")
        harness = Path(self.tmp.name) / "formato.js"
        harness.write_text(FORMATO_JS, encoding="utf-8")
        result = subprocess.run([node, str(harness), str(SKILL / "assets" / "cuaderno.html")], input=json.dumps(inputs),
                                capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_el_cuaderno_nunca_muestra_marcadores_ni_comentarios(self):
        a_medias = next((FIXTURE_31 / "algebra" / "lecciones").glob("1.3-*.md")).read_text(encoding="utf-8")
        antigua = next((FIXTURE_301 / "hilt" / "lecciones").glob("1.3-*.md")).read_text(encoding="utf-8")
        plantilla = (FIXTURE_PLANTILLA / "2.1-primeros-pasos-con-hilt.md").read_text(encoding="utf-8")
        codigo = "```html\n<!-- en el código se queda -->\n```\n\nTexto `<!-- en línea -->` y <!-- fuera --> fin."
        limpia, vieja, vacia, cod = self.formato([{"op": "limpiar", "texto": t.split("\n---\n", 1)[-1]}
                                                  for t in (a_medias, antigua, plantilla)] + [{"op": "limpiar", "texto": codigo}])
        for etiqueta in ("Ejemplo mínimo", "En tu proyecto", "<details>", "Bloques de esta lección", "## Fuentes"):
            self.assertNotIn(etiqueta, vacia)
        self.assertIn("Configurar Hilt en la app.", vacia)
        for text in (limpia, vieja, vacia):
            self.assertNotIn("[[", text)
            self.assertNotIn("<!--", text)
        self.assertNotIn("## Resumen con tus palabras", limpia)
        self.assertNotIn("## Fuentes", limpia)
        self.assertNotIn("**Bloques:**", limpia)
        self.assertIn("## Historial", limpia)
        self.assertIn("- Aplicar las leyes de los exponentes", limpia)
        self.assertIn("<!-- en el código se queda -->", cod)
        self.assertIn("`<!-- en línea -->`", cod)
        self.assertNotIn("fuera", cod)

    def test_el_cuaderno_y_el_script_ven_los_mismos_bloques(self):
        coach = coach_module()
        self.init_topic()
        self.ok("bloque", "sql", "1.1", stdin=HEADER + BLOQUE_1)
        self.ok("corregir", "sql", "1.1", stdin="**Tu intento:** x · **Veredicto:** ✘ falta la coma")
        en_curso = self.note_path("1.1").read_text(encoding="utf-8")
        self.ok("corregir", "sql", "1.1", stdin="**Segundo intento:** y · **Veredicto:** ✔\n\n<details>\n<summary>"
                                                  "Solución</summary>\n\nz\n\n</details>\n\n**P1.** tu respuesta: *a* ✘")
        notas = [en_curso, self.note_path("1.1").read_text(encoding="utf-8")]
        for base in (FIXTURE_301 / "hilt", FIXTURE_31 / "algebra", SKILL / "assets" / "ejemplo" / "hilt",
                     SKILL / "assets" / "ejemplo" / "estadistica-ab"):
            notas += [p.read_text(encoding="utf-8") for p in sorted((base / "lecciones").glob("*.md"))]
        notas += [p.read_text(encoding="utf-8") for p in sorted(FIXTURE_PLANTILLA.glob("*.md"))]
        notas.append("## Objetivos\n\n**Bloques de la lección:**\n\n- **Uno** — 📖\n- **Dos** — 🛠\n\n"
                     "## Teoría · 1. Sin emoji\n\nTexto.\n\n## ❓ Preguntas · 1. Lista\n\n- **P1.** ¿Qué?\n"
                     "<!-- nota:\n**P7.** oculta\n-->\n\n<details>\n<summary>💡 Pista</summary>\n\nAlgo.\n\n</details>\n"
                     "\n## 🛠 Práctica · 2. Aplazada\n\n### 🧩 Reto 2 · X\n\n**Resultado esperado**\n\nY.\n\n"
                     "**Aplazado:** 2026-11-14\n")

        def resumen(info):
            return {"mapa": [[e["n"], e["titulo"]] for e in info["mapa"]],
                    "bloques": [[b["n"], b["titulo"], b["espera"]["texto"] if b["espera"] else None]
                                for b in info["bloques"]],
                    "retos": [[r["k"], r["estado"]] for r in info["retos"]],
                    "preguntas": [[q["k"], q["estado"]] for q in info["preguntas"]],
                    "actual": info["actual"]["n"] if info["actual"] else None,
                    "siguiente": info["siguiente"]["n"] if info["siguiente"] else None, "total": info["total"]}

        js = self.formato([{"op": "bloques", "texto": t.split("\n---\n", 1)[-1]} for t in notas])
        self.assertEqual(len(js), len(notas))
        for text, got in zip(notas, js):
            self.assertEqual(resumen(got), resumen(coach.note_blocks(text)), text[:120])

    def test_el_javascript_del_cuaderno_es_valido(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node no está instalado")
        html = (SKILL / "assets" / "cuaderno.html").read_text(encoding="utf-8")
        scripts = re.findall(r"<script(?: id=\"coach-formato\")?>(.*?)</script>", html, re.S)
        self.assertEqual(len(scripts), 3)
        js = Path(self.tmp.name) / "cuaderno.js"
        js.write_text("\n;\n".join(scripts), encoding="utf-8")
        result = subprocess.run([node, "--check", str(js)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


class CoachAvisosProsaTest(unittest.TestCase):
    """Avisos de prosa de check, nota y bloque: lo que el cuaderno rompe al mostrarlo y las remisiones sin repetir."""

    setUp = CoachTest.setUp
    tearDown = CoachTest.tearDown
    coach = CoachTest.coach
    ok = CoachTest.ok
    init_topic = CoachTest.init_topic
    note_path = CoachTest.note_path

    @classmethod
    def setUpClass(cls):
        cls.mod = coach_module()

    def avisos(self, text, nota=True):
        return self.mod.prose_warnings(text, nota)

    def linea(self, lid, fragmento):
        lines = self.note_path(lid).read_text(encoding="utf-8").split("\n")
        return next(i + 1 for i, l in enumerate(lines) if fragmento in l)

    # ---------------------------------------------------------------- <summary> en texto plano

    def test_summary_con_codigo_o_generico_avisa_con_su_texto_plano(self):
        avisos = self.avisos("<details>\n<summary>¿Por qué falta un `Set<Destino>`?</summary>\n\nA.\n\n</details>\n")
        self.assertEqual([l for l, _ in avisos], [2])
        self.assertIn("escríbelo en texto plano: «¿Por qué falta un Set de Destino?», sin código ni negrita", avisos[0][1])
        for summary in ("**Pista** 1", "Usa <code>x</code>", "Lazy<Cliente> o Provider<Cliente>", "<b>Ojo</b>",
                        "<em>Ojo</em>", "<strong>Ojo</strong>"):
            self.assertEqual(len(self.avisos("<summary>%s</summary>\n" % summary)), 1, summary)

    def test_summary_en_texto_plano_o_dentro_de_codigo_no_avisa(self):
        for text in ("<summary>Pista 1</summary>\n", "<summary>Set de Destino</summary>\n",
                     "```html\n<summary>`x` y List<Fila></summary>\n```\n",
                     "Se escribe así: `<summary>**x**</summary>`.\n"):
            self.assertEqual(self.avisos(text), [], text)

    # ---------------------------------------------------------------- genéricos sueltos

    def test_generico_en_la_prosa_avisa(self):
        avisos = self.avisos("Texto.\n\nLa consulta devuelve List<Fila> ordenada.\n")
        self.assertEqual([l for l, _ in avisos], [3])
        self.assertIn("«List<Fila>» fuera de código", avisos[0][1])
        self.assertIn("ponlo entre backticks", avisos[0][1])
        self.assertIn("«Proveedor<V>»", self.avisos("Pide Map<K, Proveedor<V>> al grafo.\n")[0][1])
        self.assertEqual(len(self.avisos("| Tipo | Uso |\n|---|---|\n| Lazy<Cliente> | tarde |\n")), 1)

    def test_generico_en_codigo_o_html_que_el_cuaderno_admite_no_avisa(self):
        for text in ("Devuelve `List<Fila>`.\n", "```kotlin\nval filas: List<Fila> = emptyList()\n```\n",
                     "~~~\nList<Fila>\n~~~\n", "Pulsa <kbd>Ctrl</kbd>.<br>H<sub>2</sub>O y x<sup>2</sup>\n",
                     "<details>\n<summary>Pista</summary>\n\nA.\n\n</details>\n", "Un Map<K, V> se ve tal cual.\n",
                     "Mira <https://example.com/a>.\n", "Escapado: List\\<Fila>.\n", "Si x < y y z > w.\n",
                     "<!-- coach: List<Fila> -->\n", "---\ntitulo: List<Fila>\n---\n\nTexto.\n"):
            self.assertEqual(self.avisos(text), [], text)

    # ---------------------------------------------------------------- remisiones

    def test_paso_que_la_nota_no_tiene_avisa(self):
        avisos = self.avisos("## 🛠 Práctica · 1. Capas\n\n1. Crea el modelo.\n2. Ejecuta los tests.\n\n"
                             "Pista: en el paso 7.2 lo viste.\n")
        self.assertEqual([l for l, _ in avisos], [6])
        self.assertIn("«paso 7.2» y la nota no tiene ese paso: repite aquí lo necesario (las líneas de código, el "
                      "nombre o el resultado) en lugar de remitir", avisos[0][1])

    def test_paso_que_la_nota_tiene_no_avisa(self):
        for text in ("**Paso 2 · Ejecuta los tests.**\n\nSi falla el paso 2, revisa el import.\n",
                     "### Paso 3 · Compila\n\nEn el paso 3 sale el error.\n",
                     "- **Paso 1:** crea el archivo.\n\nVuelve al paso 1 si falla.\n",
                     "1. Crea.\n2. Ejecuta.\n\nEn el paso 2 ves el resultado.\n",
                     "7. Comprueba:\n   1. Los tests.\n   2. El build.\n\nEn el paso 7.2 no se compila la app.\n"):
            self.assertEqual(self.avisos(text), [], text)

    def test_paso_en_la_teoria_avisa(self):
        for head in ("## 📖 Teoría · 1. Capas", "## Teoría · Capas"):
            avisos = self.avisos("%s\n\nEl ViewModel del paso 1 hace de todo.\n\n## 🛠 Práctica · 1. Capas\n\n"
                                 "1. Crea el modelo.\n" % head)
            self.assertEqual([l for l, _ in avisos], [3], head)
            self.assertIn("«paso 1» en la teoría: repite aquí lo necesario", avisos[0][1])

    def test_paso_en_la_teoria_que_dice_donde_esta_o_es_suyo_no_avisa(self):
        practica = "\n## 🛠 Práctica · 1. Capas\n\n1. Crea.\n2. Ejecuta.\n"
        for teoria in ("Tu código, del paso 2 de la práctica:", "Lo creas en el paso 1 de la parte 1.",
                       "**Paso 1.** Ordena la lista.\n\n**Paso 2.** Recórrela. Si el paso 1 falló, para."):
            self.assertEqual(self.avisos("## 📖 Teoría · 1. Capas\n\n%s\n%s" % (teoria, practica)), [], teoria)

    def test_paso_de_la_teoria_se_busca_en_la_teoria(self):
        practica = "## 🛠 Práctica · 1. Capas\n\n1. A.\n2. B.\n3. C.\n\nUsa el módulo del paso 3 de la teoría.\n"
        avisos = self.avisos("## 📖 Teoría · 1. Capas\n\nTexto.\n\n" + practica)
        self.assertEqual([l for l, _ in avisos], [11])
        self.assertIn("«paso 3 de la teoría» y la teoría no tiene ese paso", avisos[0][1])
        self.assertEqual(self.avisos("## 📖 Teoría · 1. Capas\n\n**Paso 3.** Conecta.\n\n" + practica), [])

    def test_codigos_opacos_avisan_y_las_preguntas_o_los_cuartiles_no(self):
        avisos = self.avisos("Repasa el E1.1 antes de seguir y luego la P2.3.\n")
        self.assertEqual([m for _, m in avisos][:1], ["código «E1.1» que obliga a ir a buscar: repite aquí lo necesario "
                                                      "(las líneas de código, el nombre o el resultado) en lugar de "
                                                      "remitir"])
        self.assertEqual(len(avisos), 2)
        self.assertEqual(self.avisos("**P1.** ¿Qué devuelve?\n\nEl Q3 menos el Q1 da el rango intercuartílico; "
                                     "el Q4 cierra el año.\n"), [])

    def test_frases_de_remision_avisan(self):
        avisos = self.avisos("Como vimos, el repositorio guarda.\nUsa tu código de antes.\n"
                             "Copia la versión buena de la consulta.\nLo de antes ya no sirve.\nComo ya dijimos, no.\n")
        self.assertEqual([l for l, _ in avisos], [1, 2, 3, 4, 5])
        self.assertIn("«Como vimos»: repite aquí lo necesario", avisos[0][1])

    def test_remisiones_en_el_historial_o_en_codigo_no_avisan(self):
        text = ("1. Crea.\n2. Ejecuta.\n\nTexto con `como vimos` y `E1.1` en código.\n\n```text\nComo vimos en el "
                "paso 9 y en E1.1\n```\n\n## Historial\n\n| Fecha | Qué pasó |\n|---|---|\n"
                "| 2026-11-13 | Como vimos, E1.1 y la versión buena del paso 2 |\n")
        self.assertEqual(self.avisos(text), [])

    def test_un_paso_que_no_existe_avisa_tambien_en_el_historial(self):
        avisos = self.avisos("1. Crea.\n\n## Historial\n\n- 2026-11-13: pista: en el paso 7.2 no compila la app.\n")
        self.assertEqual([l for l, _ in avisos], [5])
        self.assertIn("«paso 7.2» y la nota no tiene ese paso", avisos[0][1])

    def test_las_remisiones_solo_se_miran_en_las_notas(self):
        self.assertEqual(self.avisos("Como vimos, E1.1 y el paso 4.\n", nota=False), [])
        self.assertEqual(len(self.avisos("Devuelve List<Fila>.\n", nota=False)), 1)

    def test_summary_propone_el_texto_sin_el_html_que_admite_el_cuaderno(self):
        self.assertIn("«Pulsa Ctrl y Esc»", self.avisos("<summary>Pulsa <kbd>Ctrl</kbd> y `Esc`</summary>\n")[0][1])
        self.assertIn("«¿Qué pasa con Destino?»", self.avisos("<summary>¿Qué pasa con <Destino>?</summary>\n")[0][1])
        self.assertIn("«H2O»", self.avisos("<summary>**H<sub>2</sub>O**</summary>\n")[0][1])

    def test_summary_en_varias_lineas_avisa_una_vez_como_summary(self):
        avisos = self.avisos("<details>\n<summary>\n¿Por qué Set<Destino>?\n</summary>\n\nA.\n\n</details>\n")
        self.assertEqual([l for l, _ in avisos], [2])
        self.assertIn("«¿Por qué Set de Destino?»", avisos[0][1])

    def test_un_comentario_abierto_en_codigo_en_linea_no_tapa_el_resto(self):
        avisos = self.avisos("Un comentario se abre con `<!--`.\n\nDevuelve List<Fila>.\nComo vimos, sí.\n")
        self.assertEqual([l for l, _ in avisos], [3, 4])

    def test_lista_numerada_de_la_propia_teoria_cuenta_como_pasos(self):
        self.assertEqual(self.avisos("## 📖 Teoría · 1. Test A/B\n\n1. Define la métrica.\n2. Calcula la muestra.\n\n"
                                     "El paso 2 es el que más se olvida.\n"), [])

    def test_paso_como_verbo_o_como_tamano_no_avisa(self):
        self.assertEqual(self.avisos("Si paso 3 horas al día, avanzo.\nEl tamaño de paso 0,5 converge.\n"
                                     "Con un paso 0.01 tarda más.\n"), [])

    def test_pista_en_negrita_no_define_el_paso_y_una_tabla_si(self):
        avisos = self.avisos("1. Crea.\n2. Ejecuta.\n\n**Pista:** paso 7.2, revisa el import.\n")
        self.assertEqual([l for l, _ in avisos], [4])
        self.assertEqual(self.avisos("| Paso | Qué |\n|---|---|\n| Paso 3 | Compila |\n\nEn el paso 3 falla.\n"), [])

    def test_versiones_y_valores_no_son_codigos(self):
        self.assertEqual(self.avisos("Usa R4.3 y un nivel P0.05; la versión E2.10.3 también vale.\n"), [])

    def test_las_palabras_citadas_del_estudiante_no_avisan(self):
        self.assertEqual(self.avisos("**Tu intento:** «Como vimos, cambié lo de antes en el paso 9.»\n\n"
                                     "Lo de antes de la guerra cambió.\n"), [])

    def test_corregir_avisa_al_momento(self):
        self.init_topic()
        self.ok("bloque", "sql", "1.1", stdin=HEADER + BLOQUE_1)
        out = self.ok("corregir", "sql", "1.1", stdin="**Tu intento:** x · **Veredicto:** ✘ falta la coma\n\n"
                                                      "**Corrección:** Como vimos, la coma separa columnas.").stdout
        self.assertIn(":%d: «Como vimos»: repite aquí lo necesario" % self.linea("1.1", "Como vimos"), out)

    def test_bloque_no_repite_lo_que_la_nota_ya_tenia(self):
        self.init_topic()
        self.ok("leccion", "sql", "1.1")
        self.assertIn("«Como vimos»", self.ok("nota", "sql", "1.1", stdin="Como vimos, el índice ayuda.\n").stdout)
        self.assertNotIn("Como vimos", self.ok("bloque", "sql", "1.1", stdin=HEADER + BLOQUE_1).stdout)

    # ---------------------------------------------------------------- check, nota y bloque

    def test_check_avisa_con_archivo_linea_y_arreglo_sin_fallar(self):
        self.init_topic()
        self.ok("leccion", "sql", "1.1")
        self.ok("nota", "sql", "1.1", stdin="Pista: en el paso 7.2 lo viste.\n\nDevuelve List<Fila>.\n")
        with open(str(self.space / "sql" / "GLOSARIO.md"), "a", encoding="utf-8") as f:
            f.write("\nComo vimos, una fila.\n")
        result = self.ok("check", "sql")
        nota = "lecciones/%s" % self.note_path("1.1").name
        self.assertIn("%s:%d: «paso 7.2» y la nota no tiene ese paso: repite aquí lo necesario"
                      % (nota, self.linea("1.1", "paso 7.2")), result.stdout)
        self.assertIn("%s:%d: «List<Fila>» fuera de código" % (nota, self.linea("1.1", "List<Fila>")), result.stdout)
        self.assertNotIn("GLOSARIO.md:", result.stdout)
        self.assertIn("Sin errores", result.stdout)

    def test_nota_avisa_al_momento_solo_de_lo_que_anade(self):
        self.init_topic()
        self.ok("leccion", "sql", "1.1")
        out = self.ok("nota", "sql", "1.1", stdin="Como vimos, el índice ayuda.\n").stdout
        nota = "lecciones/%s" % self.note_path("1.1").name
        self.assertIn("%s:%d: «Como vimos»: repite aquí lo necesario" % (nota, self.linea("1.1", "Como vimos")), out)
        self.assertNotIn("Como vimos", self.ok("nota", "sql", "1.1", stdin="Un índice ordena una columna.\n").stdout)

    def test_bloque_avisa_al_momento(self):
        self.init_topic()
        bloque = HEADER + BLOQUE_1.replace("`SELECT` elige columnas.", "`SELECT` elige columnas y devuelve List<Fila>.")
        out = self.ok("bloque", "sql", "1.1", stdin=bloque).stdout
        self.assertIn(":%d: «List<Fila>» fuera de código" % self.linea("1.1", "List<Fila>"), out)


if __name__ == "__main__":
    unittest.main()
