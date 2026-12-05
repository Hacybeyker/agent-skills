"""Tests de la mejora #70 de hb-product: (a) `triangulacion` y `detalle_confianza` dicen lo que de verdad le falta a
cada hallazgo para subir de confianza (no «triangular» a uno ya triangulado): la evidencia en contra, el peldaño, fuentes
que no sean solo opinión o una confianza bajada a mano; (b) `triangulacion` marca con «…» los resúmenes cortados.

Los datos son inventados: la misma app de turnos de riego de test_product.py.
"""
import os
import unittest

import test_product as base

HOY = base.HOY
producto = base.producto


def setUpModule():
    os.environ["HB_PRODUCT_HOY"] = HOY
    for variable in ("CLAUDECODE", "AI_AGENT", "NO_COLOR"):
        os.environ.pop(variable, None)


# --- #70 · Lo que le falta a cada hallazgo para subir de confianza ----------------------------------------------------

class ParaSubirTest(base.Base):
    def setUp(self):
        super().setUp()
        self.sesion0()  # las líneas 1a a 1e quedan abiertas para registrar hallazgos

    def registro(self):
        return producto.Registro(self.carpeta, self.datos()["criterios"])

    def triangulado(self, linea="demanda"):
        """Un hallazgo clave triangulado y en confianza alta: dos fuentes de terceros y una medida, de peldaño 1."""
        fuentes = self.fuente(linea, 2) + self.fuente(linea, 1, "medido")
        return self.hallazgo(linea, fuentes, "--critico", "--sin-contra", "Se buscó")[0]

    def subir(self, identificador, objetivo=None):
        registro = self.registro()
        return registro.para_subir(registro.hallazgos[identificador], objetivo)

    def test_triangulado_en_el_peldano_5_y_con_evidencia_en_contra(self):
        en_contra = self.fuente("demanda", 1, "medido")[0]
        identificador = self.hallazgo("demanda", self.fuente("demanda", 3, "medido", 5), "--critico", "--en-contra",
                                      en_contra)[0]
        registro = self.registro()
        evaluacion = registro.evaluar(registro.hallazgos[identificador])
        self.assertEqual((evaluacion["triangulado"], evaluacion["confianza"]), (True, "baja"))
        faltan = self.subir(identificador)
        self.assertEqual([clase for clase, _ in faltan], ["contra", "peldano", "fuentes"])
        self.assertEqual(faltan[0][1], "1 fuente independiente en contra le baja un nivel, así que para media "
                                       "necesita confianza alta en las fuentes a favor")
        self.assertEqual(faltan[1][1], "el peldaño 5, necesidad de fondo, llega como mucho a confianza media: alta "
                                       "pide fuentes de peldaño 1 o 2")
        self.assertEqual(faltan[2][1], "faltan 3 fuentes independientes y vigentes de peldaño 1 o 2 (tiene 0 de 3), "
                                       "con una de tipo medido y al menos 2 en total que no sean solo opinión (tiene 0)")
        # ya triangulado: lo que le falta es todo lo de subir, no triangular
        self.assertEqual(producto.detalle_confianza(registro, registro.hallazgos[identificador]),
                         [texto for _, texto in faltan])
        salida = self.p("triangulacion")
        self.assertIn("    ↑ triangulado, pero para subir a confianza media: 1 fuente independiente en contra", salida)

    def test_solo_opinion_pide_fuentes_que_no_lo_sean(self):
        identificador = self.hallazgo("competencia", self.fuente("competencia", 3, "opinion"), "--sin-contra",
                                      "Se buscó")[0]
        registro = self.registro()
        self.assertEqual(registro.evaluar(registro.hallazgos[identificador])["confianza"], "media")
        self.assertEqual(self.subir(identificador),
                         [("fuentes", "faltan 2 fuentes independientes que no sean solo opinión (tiene 0 de 2)")])

    def test_bajada_a_mano_lo_dice_y_no_pide_triangular(self):
        identificador = self.triangulado()
        self.p("confianza", "--hallazgo", identificador, "--bajar", "baja", "--motivo", "Las fuentes se contradicen")
        self.assertEqual(self.subir(identificador, 2), [("manual", "la confianza está bajada a mano a baja")])
        registro = self.registro()
        self.assertEqual(producto.detalle_confianza(registro, registro.hallazgos[identificador], 2),
                         ["la confianza está bajada a mano a baja"])

    def test_en_el_peldano_6_triangular_no_alcanza(self):
        identificador = self.hallazgo("monetizacion", self.fuente("monetizacion", 2, "medido", 6), "--critico",
                                      "--sin-contra", "Se buscó")[0]
        registro = self.registro()
        hallazgo = registro.hallazgos[identificador]
        detalle = producto.detalle_confianza(registro, hallazgo)
        self.assertEqual(detalle, ["falta 1 fuente independiente y vigente (tiene 2 de 3)",
                                   "el peldaño 6, hipótesis general, llega como mucho a confianza baja: media pide "
                                   "fuentes de peldaño 1 a 5"])
        self.assertIn("    ↑ además de triangular, para subir a confianza media: el peldaño 6, hipótesis general",
                      self.p("triangulacion"))

    def test_tantas_en_contra_como_a_favor_pide_mas_a_favor(self):
        en_contra = ",".join(self.fuente("demanda", 3, "medido"))
        identificador = self.hallazgo("demanda", self.fuente("demanda", 3, "medido"), "--en-contra", en_contra)[0]
        faltan = self.subir(identificador)
        self.assertIn(("contra", "más fuentes independientes a favor que en contra (tiene 3 a favor y 3 en contra)"),
                      faltan)

    def test_sin_triangular_y_sin_otro_motivo_solo_pide_triangular(self):
        identificador = self.hallazgo("demanda", self.fuente("demanda", 1, "medido"), "--critico", "--sin-contra",
                                      "Se buscó")[0]
        registro = self.registro()
        hallazgo = registro.hallazgos[identificador]
        self.assertEqual(producto.detalle_confianza(registro, hallazgo, 2),
                         ["faltan 2 fuentes independientes y vigentes (tiene 1 de 3)"])
        self.assertIn("✖ %s" % identificador, self.p("triangulacion"))
        self.assertNotIn("↑", self.p("triangulacion"))

    def test_en_alta_no_le_falta_nada(self):
        identificador = self.triangulado()
        registro = self.registro()
        self.assertEqual(registro.evaluar(registro.hallazgos[identificador])["confianza"], "alta")
        self.assertEqual(registro.para_subir(registro.hallazgos[identificador]), [])


# --- #70 (b) · Los resúmenes cortados llevan «…» ----------------------------------------------------------------------

class ResumenCortadoTest(base.Base):
    def test_triangulacion_marca_el_corte(self):
        self.sesion0()
        largo = "Un hallazgo inventado y largo " * 8
        self.p("hallazgo", "--linea", "competencia", "--texto", largo, "--fuentes",
               ",".join(self.fuente("competencia", 1)), "--critico", "--sin-contra", "Se buscó")
        self.p("hallazgo", "--linea", "competencia", "--texto", "Corto e inventado", "--fuentes",
               ",".join(self.fuente("competencia", 1)), "--critico", "--sin-contra", "Se buscó")
        lineas = self.p("triangulacion").split("\n")
        cortado = next(linea for linea in lineas if linea.startswith("    Un hallazgo inventado"))
        self.assertTrue(cortado.endswith("…"), cortado)
        # como mucho 160 caracteres y en un límite de palabra (feedback #79 b): antes, justo 160
        self.assertLessEqual(len(cortado.strip()), 160)
        self.assertTrue(largo.startswith(cortado.strip()[:-1] + " "), cortado)
        self.assertIn("    Corto e inventado", lineas)


if __name__ == "__main__":
    unittest.main()
