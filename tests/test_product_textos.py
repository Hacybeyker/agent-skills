"""Tests de la mejora #79 de hb-product que siguen en 0.3.0: (b) los textos no se cortan a mitad de palabra; (e) el
texto de una propuesta que termina en punto no sale con dos; (f) una fuente por caso en los escenarios; (g) un hallazgo
mayormente en contra, en validacion.md y evidencia.md, y la métrica que nombra el riesgo que mide.

Los datos son inventados: la misma app de turnos de riego de test_product.py.
"""
import json
import os
import unittest

import test_product as base
from helpers import write

HOY = base.HOY
producto = base.producto

POR_CASO = {"pesimista": "S-MON-2", "base": "S-MON-3", "optimista": ["S-MON-3", "S-MON-4"]}


def setUpModule():
    os.environ["HB_PRODUCT_HOY"] = HOY
    for variable in ("CLAUDECODE", "AI_AGENT", "NO_COLOR"):
        os.environ.pop(variable, None)


# --- (b) · Sin cortes a mitad de palabra ----------------------------------------------------------------------------

class TextoCortoTest(unittest.TestCase):
    def test_corta_en_un_limite_de_palabra(self):
        texto = "A los 60 días del lanzamiento: instalaciones orgánicas al mes en las dos tiendas, sin campañas pagadas"
        corto = producto.texto_corto(texto, 90)
        self.assertEqual(corto, "A los 60 días del lanzamiento: instalaciones orgánicas al mes en las dos tiendas, "
                                "sin…")
        self.assertLessEqual(len(corto), 90)
        self.assertEqual(producto.texto_corto("corto", 90), "corto")
        self.assertEqual(producto.texto_corto("palabras sueltas, con coma", 18), "palabras sueltas…")
        self.assertEqual(producto.texto_corto("x" * 20, 10), "x" * 9 + "…")  # una sola palabra larga se corta igual


# --- (e) · Sin doble punto ------------------------------------------------------------------------------------------

class PropuestaConPuntoTest(base.Base):
    def test_la_propuesta_que_termina_en_punto_no_sale_con_dos(self):
        self.hasta_puerta1()
        salida = self.p("propuesta", "--texto", "Revisar el precio inventado del pago único.", "--ajustar", "1d")
        self.assertIn("✔ PR-1 registrada para la puerta 1: Revisar el precio inventado del pago único.", salida)
        self.assertNotIn("..", salida.replace("…", ""))
        self.assertEqual(producto.sin_punto("Con él."), "Con él")
        self.assertEqual(producto.sin_punto("Queda abierto..."), "Queda abierto...")
        self.assertEqual(producto.sin_punto("Sin punto"), "Sin punto")


# --- (f) · Una fuente por caso en los escenarios --------------------------------------------------------------------

class FuentePorCasoTest(base.Base):
    def entrada(self, fuente):
        return {"mercados": [{"mercado": "MX", "dau": {"pesimista": 100, "base": 200, "optimista": 300,
                                                       "fuente": "S-MON-1"},
                              "instalaciones_mes": {"pesimista": 500, "base": 1000, "optimista": 2000,
                                                    "fuente": fuente},
                              "compras": [{"nombre": "Pro", "tipo": "pago-unico", "precio": 4, "comision": 0.25,
                                           "conversion": {"pesimista": 0.01, "base": 0.02, "optimista": 0.03,
                                                          "fuente": "S-MON-1"}}]}]}

    def correr(self, fuente):
        write(self.carpeta / "mal.json", json.dumps(self.entrada(fuente)))
        return self.p("escenarios", "--entrada", "mal.json")

    def test_acepta_una_fuente_por_caso_y_lo_dice(self):
        self.hasta_puerta1()
        self.fuente("monetizacion", 2, "medido")  # S-MON-4 y S-MON-5
        salida = self.correr(POR_CASO)
        self.assertIn("✔ Pago único · Pro", salida)
        self.assertNotIn("Estimación", salida)
        self.assertIn("· Fuentes por caso: MX.instalaciones_mes: pesimista S-MON-2 · base S-MON-3 · optimista "
                      "S-MON-3 y S-MON-4.", salida)
        citas = self.datos()["escenarios"]["fuentes"]
        self.assertIn({"supuesto": "MX.instalaciones_mes", "pesimista": ["S-MON-2"], "base": ["S-MON-3"],
                       "optimista": ["S-MON-3", "S-MON-4"]}, citas)
        html = producto.seccion_escenarios(self.datos())
        self.assertIn("Fuentes de cada caso (3 supuestos)", html)
        self.assertIn("<b>MX.dau</b> · S-MON-1 (los tres casos)", html)
        self.assertIn("<b>MX.instalaciones_mes</b> · pesimista S-MON-2 · base S-MON-3 · optimista S-MON-3 y S-MON-4",
                      html)

    def test_sigue_aceptando_la_fuente_unica_y_la_lista(self):
        self.hasta_puerta1()
        for fuente in ("S-MON-2", ["S-MON-2", "S-MON-3"], "S-MON-2, S-MON-3"):
            salida = self.correr(fuente)
            self.assertIn("✔ Pago único · Pro", salida)
            self.assertNotIn("Fuentes por caso", salida)
        self.assertEqual(producto.fuentes_por_caso({"fuente": "S-1, S-2"}),
                         {c: ["S-1", "S-2"] for c in ("pesimista", "base", "optimista")})
        self.assertEqual(producto.fuentes_supuesto({"fuente": POR_CASO}), ["S-MON-2", "S-MON-3", "S-MON-4"])

    def test_un_caso_sin_fuente_es_estimacion_y_un_caso_que_no_existe_falla(self):
        self.hasta_puerta1()
        salida = self.correr({"pesimista": "S-MON-2", "base": "S-MON-3"})
        self.assertIn("⚠ Estimación: supuestos sin fuente: MX.instalaciones_mes (sin fuente en el caso optimista)",
                      salida)
        self.assertIn("✖ Pago único · Pro", salida)
        write(self.carpeta / "mal.json", json.dumps(self.entrada({"pesimista": "S-MON-2", "medio": "S-MON-3"})))
        self.assertIn("`medio` no es un caso", self.falla("escenarios", "--entrada", "mal.json"))
        write(self.carpeta / "mal.json", json.dumps(self.entrada({"pesimista": "S-MON-99", "base": "S-MON-3",
                                                                  "optimista": "S-MON-3"})))
        self.assertIn("cita la fuente S-MON-99, que no existe", self.falla("escenarios", "--entrada", "mal.json"))

    def test_por_analogia_si_un_caso_solo_tiene_fuentes_lejanas(self):
        self.hasta_puerta1()
        self.juzgar(1)
        self.p("decidir", "--puerta", 1, "--seguir")  # la 2b, abierta: su línea es estrategia
        analoga = self.fuente("estrategia", 1, "terceros", 3)[0]
        self.assertIn("Por analogía", self.correr({"pesimista": analoga, "base": "S-MON-2", "optimista": "S-MON-2"}))
        self.assertNotIn("Por analogía", self.correr({"pesimista": [analoga, "S-MON-3"], "base": "S-MON-2",
                                                      "optimista": "S-MON-2"}))


# --- (g) y documentación ---------------------------------------------------------------------------------------------

class DocumentacionTest(unittest.TestCase):
    def test_la_skill_lo_dice(self):
        referencias = base.SKILL / "references"
        validacion = (referencias / "validacion.md").read_text(encoding="utf-8")
        self.assertIn("**Un hallazgo mayormente en contra**", validacion)
        evidencia = (referencias / "evidencia.md").read_text(encoding="utf-8")
        self.assertIn("no por hacia dónde apunta", evidencia)
        prd = (referencias / "prd.md").read_text(encoding="utf-8")
        self.assertIn("Nómbralo en la columna Métrica («Mide HIP-04», «Mide los ingresos»)", prd)
        plantilla = (base.SKILL / "assets" / "plantillas" / "04-prd.md").read_text(encoding="utf-8")
        self.assertIn("«Mide HIP-…» o «Mide la monetización»", plantilla)
        self.assertIn("la columna Hipótesis de una funcionalidad no basta", plantilla)
        estrategia = (referencias / "estrategia.md").read_text(encoding="utf-8")
        self.assertIn('una por caso (`{"pesimista": "S-…", "base": "S-…", "optimista": "S-…"}`)', estrategia)
        escenarios = json.loads((base.SKILL / "assets" / "plantillas" / "escenarios.json").read_text(encoding="utf-8"))
        self.assertIn('{"pesimista": "S-…"', escenarios["_leeme"])


if __name__ == "__main__":
    unittest.main()
