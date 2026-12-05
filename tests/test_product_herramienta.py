"""Tests de la mejora #56 de hb-product: los vacíos por peldaño se cuentan con su motivo en `estado` y en el reporte.
(La #57, que el modo autónomo se detuviera por un vacío de herramienta, ya no existe: desde 0.3.0 un vacío de
herramienta nunca detiene nada.)

Los datos son inventados: la misma app de turnos de riego de test_product.py.
"""
import os
import re
import unittest

import test_product as base

HOY = base.HOY
producto = base.producto


def setUpModule():
    os.environ["HB_PRODUCT_HOY"] = HOY
    for variable in ("CLAUDECODE", "AI_AGENT", "NO_COLOR"):
        os.environ.pop(variable, None)


def vacio_id(salida):
    return re.search(r"V-[A-Z]{3}-\d+", salida).group(0)


# --- #56 · Vacíos por peldaño con su motivo -------------------------------------------------------------------------

class PeldanosPorMotivoTest(base.Base):
    def nueva_con_lineas(self):
        """Una idea nueva con la etapa B cerrada y aprobada: dos análogos con tracción, un sustituto, la búsqueda de
        intentos, y 1b y 1c sin subir a los peldaños 4 y 5."""
        self.sesion0("nueva")
        self.p("tipo", "--nueva", "--motivo", "No hay apps de turnos de riego entre vecinos")
        fuentes = self.fuente("competencia", 3, "medido", peldano=3)
        for indice in range(2):
            self.p("competidor", "--nombre", "Turnos de limpieza %d" % indice, "--peldano", 3, "--fuentes",
                   fuentes[indice], "--descargas", "250k")
        self.p("competidor", "--nombre", "Lista en el ascensor", "--peldano", 4, "--fuentes", fuentes[2],
               "--sustituto", "gratuito", "--resuelve", "parcial")
        self.hallazgo("competencia", fuentes, "--critico", "--sin-contra", "nada")
        self.p("intento", "--resultado", "sin-rastro", "--texto", "Se buscaron apps cerradas y post-mortems")
        self.cerrar("1a", "01-investigacion/competencia.md")
        self.aprobar("1a")
        self.linea("1b", "voz-del-usuario", "usuario", 1)
        self.linea("1c", "demanda", "usuario", 1)
        self.linea("1d", "monetizacion", "terceros", 3)
        self.linea("1e", "politicas", "terceros", 1)
        self.linea("1h", "factibilidad", "terceros", 1)

    def vacio_peldano(self, peldano, motivo):
        return vacio_id(self.p("vacio", "--linea", "demanda", "--peldano", peldano, "--motivo", motivo, "--texto",
                               "Registro inventado del peldaño %s" % peldano, *(
                                   ["--buscadas", "foros y buscadores"] if motivo == "sin-resultados" else [])))

    def test_el_conteo_dice_el_motivo_de_cada_vacio_por_peldano(self):
        self.nueva_con_lineas()
        sin_resultado = self.vacio_peldano(2, "sin-resultados")
        sin_leer = self.vacio_peldano(4, "herramienta")
        sin_buscar = self.vacio_peldano(5, "presupuesto")
        conteo = producto.conteo_peldanos(producto.Registro(self.carpeta, self.datos()["criterios"]))
        self.assertEqual((conteo[2]["sin_resultado"], conteo[4]["sin_leer"], conteo[5]["sin_buscar"]),
                         ([sin_resultado], [sin_leer], [sin_buscar]))
        self.assertEqual((conteo[4]["sin_resultado"], conteo[5]["sin_resultado"]), ([], []))
        # registrados: ninguno es «no buscado»
        self.assertFalse(any(conteo[n]["no_buscado"] for n in (2, 4, 5)))
        salida = self.p("estado")
        self.assertIn("2 · variante: 0 (0 vigentes, 0 vencidos), buscado sin resultado (%s)" % sin_resultado, salida)
        self.assertIn("4 · sustituto: 0 (0 vigentes, 0 vencidos), sin leer por límite de las herramientas (%s)"
                      % sin_leer, salida)
        self.assertIn("5 · necesidad de fondo: 0 (0 vigentes, 0 vencidos), sin buscar por falta de presupuesto (%s)"
                      % sin_buscar, salida)
        self.assertEqual(salida.count("buscado sin resultado"), 1)
        self.p("reporte")
        html = (self.carpeta / producto.REPORTE).read_text(encoding="utf-8")
        self.assertIn("sin leer por límite de las herramientas (%s)" % sin_leer, html)
        self.assertIn("sin buscar por falta de presupuesto (%s)" % sin_buscar, html)


if __name__ == "__main__":
    unittest.main()
