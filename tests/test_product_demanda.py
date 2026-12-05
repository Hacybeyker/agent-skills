"""Tests de la mejora #53 de hb-product: los extractos de búsqueda que no cuentan como lectura y las fuentes que se
suman a un hallazgo ya registrado.

Los datos son inventados: la misma app de turnos de riego de test_product.py.
"""
import json
import os
import unittest

import test_product as base
from helpers import ROOT

HOY = base.HOY
producto = base.producto
SKILL = ROOT / "skills" / "hb-product"


def setUpModule():
    os.environ["HB_PRODUCT_HOY"] = HOY
    for variable in ("CLAUDECODE", "AI_AGENT", "NO_COLOR"):
        os.environ.pop(variable, None)


class Base(base.Base):
    def registro(self):
        return producto.Registro(self.carpeta, self.datos()["criterios"])

    def json(self):
        return json.loads(self.p("siguiente", "--json").strip().splitlines()[-1])


# --- #53 · Extractos de búsqueda y fuentes sumadas a un hallazgo -----------------------------------------------------

class ExtractoTest(Base):
    def extracto(self, url="https://buscador.example/resultado-1", *extra):
        return self.p("fuente", "--linea", "demanda", "--url", url, "--publicada", "2026-06", "--tipo", "medido",
                      "--peldano", 1, "--resumen", "Cifra de descargas vista en el extracto", "--mercados", "MX",
                      *extra)

    def test_no_cuenta_como_lectura_y_queda_marcado(self):
        self.sesion0()
        self.fuente("demanda", 1, "medido")
        salida = self.extracto("https://buscador.example/resultado-1", "--extracto")
        self.assertIn("Extracto de un resultado de búsqueda: no cuenta como lectura", salida)
        self.assertIn("Fuentes de la línea demanda: 1 (presupuesto de lecturas: 10) · más 1 extracto de búsqueda, que "
                      "no cuenta como lectura", salida)
        guardada = self.datos("01-investigacion/demanda.json")["fuentes"][-1]
        self.assertTrue(guardada["extracto"])
        # abrir la página después: la misma URL sin --extracto pasa a leída
        salida = self.extracto("https://buscador.example/resultado-1")
        self.assertIn("se abrió la página: ahora cuenta como lectura", salida)
        self.assertIn("Fuentes de la línea demanda: 2 (presupuesto de lecturas: 10)\n", salida)
        guardada = self.datos("01-investigacion/demanda.json")["fuentes"][-1]
        self.assertNotIn("extracto", guardada)
        self.assertIn("leida", guardada)

    def test_cuenta_para_la_confianza_como_cualquier_fuente(self):
        self.sesion0()
        ids = self.fuente("demanda", 2, "medido")
        salida = self.extracto("https://buscador.example/resultado-9", "--extracto")
        ids.append(salida.split("✔ ")[1].split(" ")[0])
        identificador, _ = self.hallazgo("demanda", ids, "--critico", "--sin-contra", "nada")
        registro = self.registro()
        con_extracto = registro.evaluar(registro.hallazgos[identificador])
        self.extracto("https://buscador.example/resultado-9")  # la misma fuente, ya leída
        registro = self.registro()
        leida = registro.evaluar(registro.hallazgos[identificador])
        self.assertEqual((con_extracto["nivel"], con_extracto["triangulado"]), (leida["nivel"], leida["triangulado"]))
        self.assertTrue(con_extracto["triangulado"])

    def test_triangulacion_y_reporte_lo_muestran(self):
        self.investigacion()
        salida = self.extracto("https://buscador.example/resultado-3", "--extracto")
        fuente = salida.split("✔ ")[1].split(" ")[0]
        otras = self.fuente("demanda", 2, "medido")
        identificador, _ = self.hallazgo("demanda", otras + [fuente], "--critico", "--sin-contra", "nada")
        salida = self.p("triangulacion")
        self.assertIn("%s: extracto de búsqueda (no se abrió la página)" % fuente, salida)
        self.assertIn("1 fuente de extracto de búsqueda", salida)
        self.p("reporte")
        html = (self.carpeta / "reporte.html").read_text(encoding="utf-8")
        self.assertIn("extracto de búsqueda: no se abrió la página", html)

    def test_no_vale_con_un_archivo_y_una_norma_vista_asi_no_basta_sola(self):
        self.sesion0()
        # feedback #82 b: una norma vista solo en un extracto se registra, pero no basta sola (test_product_tiendas.py)
        salida = self.p("fuente", "--linea", "politicas", "--url", "https://tienda.example/politica",
                        "--publicada", "2026-06", "--tipo", "oficial", "--peldano", 1, "--resumen", "x", "--extracto")
        self.assertIn("no basta sola", salida)
        ruta = self.tmp / "resenas.csv"
        ruta.write_text("fecha,estrellas,texto\n2026-06-01,2,Muy lenta\n", encoding="utf-8")
        error = self.falla("fuente", "--linea", "voz-del-usuario", "--archivo", ruta, "--autor", "App · Play",
                           "--publicada", "auto", "--tipo", "usuario", "--peldano", 1, "--resumen", "x", "--extracto")
        self.assertIn("--extracto es lo visto en un resultado de búsqueda", error)

    def test_las_lecturas_estimadas_de_una_linea_no_cuentan_los_extractos(self):
        self.sesion0()
        for indice in range(9):
            self.extracto("https://buscador.example/r-%d" % indice, "--extracto")
        self.assertEqual(producto.lecturas(self.registro().fuentes.values()), 0)
        for indice in range(9):
            self.extracto("https://buscador.example/r-%d" % indice)  # abiertas: ahora sí son lecturas
        self.assertEqual(producto.lecturas(self.registro().fuentes.values()), 9)


class SumarFuentesTest(Base):
    def setUp(self):
        super().setUp()
        self.sesion0()
        self.uno = self.fuente("demanda", 1, "medido")[0]
        self.id, _ = self.hallazgo("demanda", [self.uno], "--critico", "--sin-contra", "nada")

    def guardado(self):
        return next(h for h in self.datos("01-investigacion/demanda.json")["hallazgos"] if h["id"] == self.id)

    def test_suma_fuentes_sin_cambiar_el_id_y_recalcula_la_confianza(self):
        antes = self.guardado()
        nuevas = self.fuente("demanda", 2, "medido")
        salida = self.p("hallazgo", "--id", self.id, "--fuentes", ",".join(nuevas))
        self.assertIn("✔ %s suma %s · mismo ID · confianza alta · triangulado (antes: baja · sin triangular)" % (
            self.id, ", ".join(nuevas)), salida)
        despues = self.guardado()
        self.assertEqual(despues["fuentes"], [self.uno] + nuevas)
        for clave in ("id", "texto", "critico", "fecha", "sin_contra", "competidores"):
            self.assertEqual(antes[clave], despues[clave], clave)
        self.assertEqual(despues["enlaces"][-1]["fuentes"], nuevas)
        self.assertEqual(len(self.datos("01-investigacion/demanda.json")["hallazgos"]), 1)
        self.assertIn("ya tenía %s: nada que agregar" % nuevas[0], self.p("hallazgo", "--id", self.id, "--fuentes",
                                                                          nuevas[0]))

    def test_pide_la_sesion_duena_abierta(self):
        self.completar("01-investigacion/demanda.md")
        self.p("cerrar", "--sesion", "1c")
        nueva = self.fuente("demanda", 1, "medido")[0]
        error = self.falla("hallazgo", "--id", self.id, "--fuentes", nueva)
        self.assertIn("la sesión 1c (Demanda), dueña del hallazgo, ya cerró", error)
        self.assertIn("propuesta --texto", error)
        self.assertEqual(self.guardado()["fuentes"], [self.uno])

    def test_valida_las_fuentes(self):
        self.assertIn("No existe esta fuente: S-DEM-9", self.falla("hallazgo", "--id", self.id, "--fuentes",
                                                                   "S-DEM-9"))
        contra = self.fuente("demanda", 1, "medido")[0]
        otro, _ = self.hallazgo("demanda", self.fuente("demanda", 1, "medido"), "--en-contra", contra)
        self.assertIn("a favor y en contra a la vez", self.falla("hallazgo", "--id", otro, "--fuentes", contra))
        self.assertIn("--critico no va", self.falla("hallazgo", "--id", self.id, "--fuentes", contra, "--critico"))

    def test_la_ayuda_y_las_referencias_lo_explican(self):
        import contextlib
        import io
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida), self.assertRaises(SystemExit):
            producto.main(["hallazgo", "--help"])
        self.assertIn("--fuentes S-…, le suma fuentes", " ".join(salida.getvalue().split()))
        investigacion = (SKILL / "references" / "investigacion.md").read_text(encoding="utf-8")
        self.assertIn("hallazgo --id H-… --fuentes S-…", investigacion)
        self.assertIn("Extractos de búsqueda", investigacion)
        self.assertIn("`--extracto`", (SKILL / "references" / "evidencia.md").read_text(encoding="utf-8"))


# --- #54 · Textos al día ------------------------------------------------------------------------------------------

class TextosTest(unittest.TestCase):
    def test_ningun_texto_dice_como_mucho_viable_con_reservas(self):
        texto = (SKILL / "scripts" / "producto.py").read_text(encoding="utf-8")
        self.assertNotIn("como mucho, Viable con reservas", texto)
        self.assertNotIn("la demanda queda en confianza baja u otro", (SKILL / "SKILL.md").read_text(
            encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
