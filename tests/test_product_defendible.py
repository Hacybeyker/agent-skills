"""Tests de hb-product: lo que queda de las decisiones #75 y #41 de 0.2.0 en 0.3.0.

#75 (a): lo defendible ya no da el 5 de un criterio del puntaje de la puerta 1: da la nota del valor agregado de la
puerta 2, que ordena la cartera y nunca descarta. 5 pide varios diferenciadores y alguno que se vea en la ficha y sea
difícil de copiar; con dos o más con evidencia (o apuestas de diseño), 4; con uno, 3; solo con evidencia en confianza
baja, 2, y sin nada propio (solo fallas básicas de los competidores), 1.

#75 (b): la confianza no es la dirección. Un hallazgo clave que confirma «la demanda es pequeña» con confianza alta deja
la demanda en confianza alta; la magnitud va a la nota (2, con `--bajo`), y la puerta no descarta por eso.

#41: la distribución (ASO) no es un vector de diferenciación: `diferenciador --vector distribucion` se rechaza y manda
a la 2b, como canal.

Los datos son inventados: la misma app de turnos de riego de test_product.py.
"""
import json
import os
import re
import unittest
from pathlib import Path

import test_product as base
from helpers import write

HOY = base.HOY


def setUpModule():
    os.environ["HB_PRODUCT_HOY"] = HOY
    for variable in ("CLAUDECODE", "AI_AGENT", "NO_COLOR"):
        os.environ.pop(variable, None)


class Base(base.Base):
    def con_diferenciadores(self, *specs):
        """La puerta 1 decidida y, en la 2a, un diferenciador por cada (se_ve, copiable, extra): con el dolor
        triangulado (H-VOZ-1) y, en extra, otras opciones de `diferenciador` (por ejemplo --basica). Devuelve la nota
        del valor agregado que imprime `diferenciador`."""
        self.hasta_puerta1()
        self.juzgar(1)
        self.p("decidir", "--puerta", 1, "--seguir")
        for numero, (se_ve, copiable, extra) in enumerate(specs, 1):
            self.p("diferenciador", "--origen", "queja", "--texto", "Diferenciador inventado %d" % numero,
                   "--se-ve", se_ve, "--copiable", copiable, "--motivo", "Motivo inventado", "--semanas", 2,
                   *(extra or ("--hallazgos", "H-VOZ-1")))
        return self.nota()

    def nota(self):
        return int(re.search(r"Nota del valor agregado: (\d) de 5", self.p("diferenciador")).group(1))


APUESTA = ("--apuesta", "--metrica", "Turnos marcados por semana", "--umbral", "3 de cada 4")


class NotaDelValorTest(Base):
    def test_uno_con_evidencia_es_3_aunque_se_vea_en_la_ficha_y_sea_dificil_de_copiar(self):
        self.assertEqual(self.con_diferenciadores(("ficha", "baja", None)), 3)

    def test_dos_con_evidencia_faciles_de_copiar_son_4(self):
        self.assertEqual(self.con_diferenciadores(("uso", "alta", None), ("ficha", "alta", None)), 4)

    def test_varios_con_uno_en_la_ficha_y_dificil_de_copiar_son_5(self):
        self.assertEqual(self.con_diferenciadores(("ficha", "baja", None), ("uso", "alta", None)), 5)

    def test_uno_dificil_de_copiar_que_solo_se_ve_en_el_uso_no_llega_a_5(self):
        self.assertEqual(self.con_diferenciadores(("uso", "baja", None), ("uso", "media", None)), 4)

    def test_una_apuesta_de_diseno_cuenta_como_uno_con_evidencia(self):
        self.assertEqual(self.con_diferenciadores(("uso", "media", APUESTA)), 3)

    def test_solo_las_fallas_basicas_de_los_competidores_son_1(self):
        self.assertEqual(self.con_diferenciadores(("uso", "alta", ("--hallazgos", "H-VOZ-1", "--basica"))), 1)

    def test_solo_con_evidencia_en_confianza_baja_es_2(self):
        self.hasta_puerta1()
        self.juzgar(1)
        self.p("decidir", "--puerta", 1, "--seguir")
        suelto, _ = self.hallazgo("diferenciacion", self.fuente("diferenciacion", 1, "usuario"))
        self.p("diferenciador", "--origen", "queja", "--texto", "Diferenciador inventado", "--hallazgos", suelto,
               "--se-ve", "ficha", "--copiable", "baja", "--motivo", "Motivo inventado", "--semanas", 2)
        self.assertEqual(self.nota(), 2)

    def test_la_nota_ordena_y_no_descarta(self):
        self.con_diferenciadores(("uso", "alta", ("--hallazgos", "H-VOZ-1", "--basica")))
        self.assertIn("· Nota del valor agregado: 1 de 5 (ordena la cartera; nunca descarta).",
                      self.cerrar("2a", "02-valor.md"))


class ConfianzaNoEsDireccionTest(Base):
    def test_demanda_pequena_en_alta_baja_la_nota_con_su_evidencia_y_no_la_confianza(self):
        self.investigacion()
        ruta = self.carpeta / "01-investigacion" / "demanda.json"
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        datos["hallazgos"][0]["texto"] = "La demanda es pequeña: las búsquedas de la categoría son pocas y estables"
        write(ruta, json.dumps(datos, ensure_ascii=False, indent=2))
        # sin la evidencia en contra citada, una nota bajo 3 no se registra: la falta de datos nunca baja la nota
        self.assertIn("demanda = 2 pide evidencia en contra: `--bajo demanda=H-…`",
                      self.falla("puntaje", "--valores", "2,4,4,4,3"))
        salida = self.p("puntaje", "--valores", "2,4,4,4,3", "--bajo", "demanda=H-DEM-1")
        self.assertIn("confianza alta · en contra: H-DEM-1", salida)  # confirmar que es pequeña sube la confianza
        self.assertIn("Total: 17/25 · confianza global: alta · prioridad normal", salida)
        self.assertIn("El total ordena la cartera: no descarta.", salida)
        self.assertEqual(self.datos()["puntaje"]["bajos"], {"demanda": ["H-DEM-1"]})


class DistribucionTest(Base):
    def test_la_distribucion_no_es_un_vector_y_manda_a_la_estrategia(self):
        self.assertNotIn("distribucion", base.producto.VECTORES)
        self.nuevo()
        hallazgo, _ = self.hallazgo("competencia", self.fuente("competencia", 1, "medido"))
        for vector in ("distribucion", "distribución", "aso"):
            error = self.falla("diferenciador", "--vector", vector, "--origen", "segmento", "--texto",
                               "Sale arriba en otro país", "--hallazgos", hallazgo, "--se-ve", "ficha", "--copiable",
                               "alta", "--motivo", "x", "--semanas", 1)
            self.assertIn("--vector %s no existe" % vector, error)
            self.assertIn("(la distribución va en la 2b, como canal)", error)
        self.assertIn("--vector magia no existe: usa uno de usabilidad", self.falla(
            "diferenciador", "--vector", "magia", "--texto", "x", "--hallazgos", hallazgo, "--se-ve", "uso",
            "--copiable", "baja", "--motivo", "x", "--semanas", 1))
        self.assertEqual(self.datos("01-investigacion/diferenciacion.json")["diferenciadores"], [])


class VersionTest(unittest.TestCase):
    """La versión que muestra el script es la de metadata.version del SKILL.md."""

    def test_version_del_script_igual_a_la_del_skill(self):
        raiz = Path(__file__).resolve().parent.parent / "skills" / "hb-product"
        skill = (raiz / "SKILL.md").read_text(encoding="utf-8")
        guion = (raiz / "scripts" / "producto.py").read_text(encoding="utf-8")
        en_skill = re.search(r'^\s*version:\s*"([^"]+)"', skill, re.M).group(1)
        en_guion = re.search(r'^VERSION = "([^"]+)"', guion, re.M).group(1)
        self.assertEqual(en_skill, en_guion)


if __name__ == "__main__":
    unittest.main()
