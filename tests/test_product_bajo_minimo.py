"""Tests de las mejoras #84 y #85 de hb-product, en lo que queda en 0.3.0.

(a) `fuente --vivo`: un dato vivo de una ficha o una búsqueda lleva la fecha de consulta, no avisa y es vigente.
(b) La demanda en confianza baja ya no deja la idea bajo un mínimo de puntaje (no hay mínimo: el total ordena la
cartera). Sin datos no es lo mismo que sin demanda: la nota de la demanda se estima en 3 con confianza baja, solo baja
con evidencia en contra en confianza media o alta, y el motivo K2 pide evidencia medida.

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


def llano(texto):
    return re.sub(r"\s+", " ", texto)


# --- (a) · fuente --vivo --------------------------------------------------------------------------------------------

class VivoTest(base.Base):
    def ficha(self, *extra):
        self.sitio += 1
        return self.p("fuente", "--linea", "competencia", "--url", "https://tienda.example/app-%d" % self.sitio,
                      "--tipo", "medido", "--peldano", 1, "--resumen", "Instalaciones y nota de la ficha", *extra)

    def test_lleva_la_fecha_de_consulta_no_avisa_y_es_vigente(self):
        self.nuevo()
        salida = self.ficha("--vivo")
        self.assertIn("vigente", salida)
        self.assertIn("Dato vivo de una ficha o una búsqueda: su fecha es la de consulta (%s)" % HOY, salida)
        self.assertNotIn("misma que la de consulta", salida)
        fuente = self.datos("01-investigacion/competencia.json")["fuentes"][0]
        self.assertEqual((fuente["publicada"], fuente["consultada"], fuente["vivo"]), (HOY, HOY, True))

    def test_con_otra_fecha_de_publicacion_o_un_archivo_falla(self):
        self.nuevo()
        self.assertIn("Con --vivo la fecha es la de consulta", self.falla(
            *self.args_ficha("--vivo", "--publicada", "2026-03")))
        self.assertIn("--vivo es para un dato vivo", self.falla(
            "fuente", "--linea", "voz-del-usuario", "--archivo", "/no/existe.csv", "--autor", "App A", "--tipo",
            "usuario", "--peldano", 1, "--resumen", "x", "--vivo"))

    def args_ficha(self, *extra):
        return ("fuente", "--linea", "competencia", "--url", "https://tienda.example/otra", "--tipo", "medido",
                "--peldano", 1, "--resumen", "x") + extra

    def test_sin_vivo_y_con_la_fecha_de_hoy_sugiere_vivo(self):
        self.nuevo()
        salida = llano(self.ficha("--publicada", HOY))
        self.assertIn("⚠ La fecha de publicación es la misma que la de consulta (%s). Si es un dato vivo de una ficha "
                      "o una búsqueda (instalaciones, precios, valoraciones, orden de resultados), regístralo con "
                      "`--vivo`" % HOY, salida)


# --- (b) · La demanda en confianza baja no baja la nota ni descarta --------------------------------------------------

class DemandaEnConfianzaBajaTest(base.Base):
    def demanda_baja(self):
        """La investigación con la demanda en confianza baja: H-DEM-1, el único hallazgo clave, bajado a mano, y
        H-DEM-2, con una sola fuente. Devuelve el ID de H-DEM-2."""
        self.investigacion()
        self.p("confianza", "--hallazgo", "H-DEM-1", "--bajar", "baja", "--motivo", "Datos de un solo mes")
        debil, _ = self.hallazgo("demanda", self.fuente("demanda", 1, "medido"), "--sin-contra",
                                 "Se buscó y no apareció")
        return debil

    def test_la_evidencia_en_confianza_baja_no_baja_la_nota(self):
        debil = self.demanda_baja()
        for citado in ("H-DEM-1", debil):
            error = llano(self.falla("puntaje", "--valores", "2,4,4,4,3", "--bajo", "demanda=%s" % citado))
            self.assertIn("demanda = 2 pide evidencia en contra: `--bajo demanda=H-…` con hallazgos de demanda, "
                          "competencia o voz-del-usuario en confianza media o alta", error)
            self.assertIn("Sin datos, la nota se estima en 3 con confianza baja", error)
        salida = self.p("puntaje", "--valores", "3,4,4,4,3")
        self.assertIn("confianza baja", salida.splitlines()[0])  # la demanda: la confianza baja, la nota no
        self.assertIn("Total: 18/25 · confianza global: baja · prioridad normal", salida)

    def test_la_factibilidad_no_se_baja_con_evidencia_en_contra(self):
        self.investigacion()
        self.assertIn("--bajo es \"<criterio>=H-…,H-…\", con un criterio de demanda, ingresos, riesgo, acceso",
                      self.falla("puntaje", "--valores", "3,4,4,4,3", "--bajo", "factibilidad=H-FAC-1"))

    def test_sin_evidencia_medida_en_contra_k2_no_se_sostiene(self):
        self.demanda_baja()
        self.p("puntaje", "--valores", "3,4,4,4,3")
        self.completar("01-sintesis.md")
        self.citar_todo("01-sintesis.md")
        self.cerrar("1f")
        k2 = next(l for l in self.p("puerta", "--n", 1).splitlines() if l.startswith("  K2 · "))
        self.assertIn("K2 pide evidencia medida de que no hay demanda", k2)
        self.assertIn("La falta de datos no es evidencia en contra", k2)
        error = self.falla("juicio", "--puerta", 1, "--rubrica", ",".join(
            "%s=no" % c for c in producto.claves_rubrica(1)), "--veredicto", "descartar", "--motivo-descarte", "K2",
            "--hallazgos", "H-DEM-1", "--texto", "La demanda tiene confianza baja en la primera pasada")
        self.assertIn("K2 pide evidencia medida de que no hay demanda", error)


if __name__ == "__main__":
    unittest.main()
