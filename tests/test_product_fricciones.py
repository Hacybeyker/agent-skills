"""Tests de la mejora #72 de hb-product que siguen en 0.3.0: (c) `competidor --anuncios si|no`; (d) `fuente` con una
URL ya registrada no pide --resumen ni lo demás para sumar un mercado; (e) `propuesta --hallazgos` sin --ajustar,
informativa; (f) `diferenciador --id` corrige uno registrado (en la 2a); (g) `hallazgo --id --en-contra`; (h) `nuevo` da
rutas absolutas y no pide otra vez el presupuesto de semanas; (i) `cerrar --sesion 0 --busquedas --lecturas` anota el
triaje.

Los datos son inventados: la misma app de turnos de riego de test_product.py.
"""
import os
import unittest

import test_product as base

HOY = base.HOY
producto = base.producto
SKILL = base.SKILL


def setUpModule():
    os.environ["HB_PRODUCT_HOY"] = HOY
    for variable in ("CLAUDECODE", "AI_AGENT", "NO_COLOR"):
        os.environ.pop(variable, None)


class Base(base.Base):
    def registro(self):
        return producto.Registro(self.carpeta, self.datos()["criterios"])

    def hasta_2a(self):
        """La puerta 1 decidida como seguir y la 2a abierta, con D-1 (con evidencia, H-VOZ-1) como principal."""
        self.hasta_puerta1()
        self.juzgar(1)
        self.p("decidir", "--puerta", 1, "--seguir")
        self.p("diferenciador", "--origen", "queja", "--texto", "Pago único en vez de suscripción", "--hallazgos",
               "H-VOZ-1", "--se-ve", "ficha", "--copiable", "media", "--motivo", "Les cuesta el ingreso recurrente",
               "--semanas", 2, "--principal")


# --- #72 (c), (d), (g), (h), (i) · Comandos de las sesiones -----------------------------------------------------------

class ComandosTest(Base):
    def fila(self, nombre):
        return next(f for f in self.datos("01-investigacion/competencia.json")["matriz"] if f["nombre"] == nombre)

    def test_anuncios_admite_si_y_no(self):
        self.sesion0()
        fuente = self.fuente("competencia")[0]
        self.p("competidor", "--nombre", "App inventada", "--peldano", 1, "--fuentes", fuente, "--anuncios", "sí")
        self.assertEqual(self.fila("App inventada")["anuncios"], "sí")
        self.p("competidor", "--nombre", "App inventada", "--peldano", 1, "--fuentes", fuente, "--anuncios", "pocos")
        self.assertEqual(self.fila("App inventada")["anuncios"], "pocos")  # un nivel posterior lo reemplaza
        self.p("competidor", "--nombre", "Otra inventada", "--peldano", 1, "--fuentes", fuente, "--anuncios", "no")
        self.assertEqual(self.fila("Otra inventada")["anuncios"], "ninguno")
        self.assertIn("ninguno, pocos, muchos, si o no", self.falla(
            "competidor", "--nombre", "Otra inventada", "--peldano", 1, "--fuentes", fuente, "--anuncios", "quizás"))

    def test_una_url_ya_registrada_suma_un_mercado_sin_resumen(self):
        self.sesion0()
        self.p("fuente", "--linea", "competencia", "--url", "https://tienda.example/app", "--publicada", "2026-06",
               "--tipo", "medido", "--peldano", 1, "--resumen", "Ficha inventada")
        salida = self.p("fuente", "--linea", "competencia", "--url", "https://tienda.example/app", "--mercados", "MX")
        self.assertIn("S-COM-1 ya estaba registrada con esa URL: no se duplica; se le agregó la cobertura MX", salida)
        self.assertEqual(self.datos("01-investigacion/competencia.json")["fuentes"][0]["mercados"], ["MX"])
        error = self.falla("fuente", "--linea", "competencia", "--url", "https://otra.example/app", "--mercados", "MX",
                           "--publicada", "2026-06", "--tipo", "medido")
        self.assertIn("Una fuente nueva lleva --publicada, --tipo, --peldano y --resumen: faltan --peldano y "
                      "--resumen", error)

    def test_en_contra_despues_recalcula_la_confianza(self):
        self.sesion0()
        identificador = self.hallazgo("demanda", self.fuente("demanda", 2) + self.fuente("demanda", 1, "medido"),
                                      "--critico", "--sin-contra", "Se buscó")[0]
        self.assertEqual(self.registro().evaluar(self.registro().hallazgos[identificador])["confianza"], "alta")
        contra = self.fuente("demanda", 1, "medido")[0]
        salida = self.p("hallazgo", "--id", identificador, "--en-contra", contra)
        self.assertIn("✔ %s suma %s en contra · mismo ID · confianza media · triangulado (antes: alta · triangulado)"
                      % (identificador, contra), salida)
        self.assertIn("· 1 en contra", salida)
        item = self.datos("01-investigacion/demanda.json")["hallazgos"][0]
        self.assertEqual(item["en_contra"], [contra])
        self.assertEqual(item["enlaces"][-1]["en_contra"], [contra])
        self.assertIn("· %s ya tenía en contra %s: nada que agregar." % (identificador, contra),
                      self.p("hallazgo", "--id", identificador, "--en-contra", contra))
        favor = item["fuentes"][0]
        self.assertIn("%s ya es evidencia a favor de %s" % (favor, identificador),
                      self.falla("hallazgo", "--id", identificador, "--en-contra", favor))
        self.cerrar("1c", "01-investigacion/demanda.md")
        otra = self.fuente("demanda", 1, "medido")[0]
        self.assertIn("Sumar evidencia en contra a %s cambia su confianza, y la sesión 1c" % identificador,
                      self.falla("hallazgo", "--id", identificador, "--en-contra", otra))

    def test_tantas_en_contra_como_a_favor_lo_avisa(self):
        self.sesion0()
        identificador = self.hallazgo("demanda", self.fuente("demanda", 1, "medido"), "--sin-contra", "Se buscó")[0]
        salida = self.p("hallazgo", "--id", identificador, "--en-contra", self.fuente("demanda", 1, "medido")[0])
        self.assertIn("⚠ Tiene tantas fuentes independientes en contra como a favor: queda refutado", salida)

    def test_nuevo_da_rutas_absolutas_y_no_pide_otra_vez_las_semanas(self):
        salida = self.nuevo()
        self.assertIn("completa %s y %s" % (self.carpeta / "00-idea.md", self.carpeta / "criterios.md"), salida)
        self.assertIn("el presupuesto de semanas ya está registrado: 6 semanas", salida)
        self.assertNotIn("el presupuesto de semanas va con `criterio`", salida)
        self.assertIn("cerrar --sesion 0 --busquedas <n> --lecturas <n>", salida)
        otra = self.tmp / "otra"
        self.carpeta = otra
        self.assertIn("el presupuesto de semanas va con `criterio`", self.p("nuevo", "--nombre", "Sin semanas"))

    def test_cerrar_la_sesion_0_anota_el_triaje(self):
        self.nuevo()
        self.completar("criterios.md")
        self.p("tipo", "--existente", "--provisional", "--motivo", "Triaje inventado de la sesión 0")
        self.completar("00-idea.md")
        salida = self.p("cerrar", "--sesion", "0", "--busquedas", 2, "--lecturas", 4)
        self.assertIn("· Triaje del tipo de idea: 2 de 3 búsquedas y 4 lecturas.", salida)
        self.assertNotIn("se pasó", salida)
        sesion = self.datos()["sesiones"]["0"]
        self.assertEqual(sesion["uso"], {"busquedas": 2, "lecturas": 4})
        self.assertEqual(sesion["pasadas"][0]["presupuesto"], {"busquedas": 3})
        self.assertEqual(producto.estado_pasada(sesion["pasadas"][0]), "primera pasada dentro del presupuesto")

    def test_el_triaje_que_se_pasa_lo_avisa(self):
        self.nuevo()
        self.completar("criterios.md")
        self.p("tipo", "--nueva", "--provisional", "--motivo", "Triaje inventado de la sesión 0")
        self.completar("00-idea.md")
        salida = self.p("cerrar", "--sesion", "0", "--busquedas", 5, "--lecturas", 1)
        self.assertIn("5 de 3 búsquedas y 1 lectura", salida)
        self.assertIn("⚠ El triaje se pasó de sus 3 búsquedas: dilo en 00-idea.md", salida)
        self.assertIn("son de una sesión que busca", self.falla("cerrar", "--sesion", "1f", "--busquedas", "1"))


# --- #72 (e) · Una propuesta informativa ------------------------------------------------------------------------------

class PropuestaInformativaTest(Base):
    def test_sin_ajustar_nombra_sus_hallazgos_y_no_cuenta_como_ajuste(self):
        self.hasta_puerta1()
        salida = self.p("propuesta", "--texto", "Un navegador leería la tendencia inventada", "--hallazgos", "H-DEM-1")
        self.assertIn("✔ PR-1 registrada para la puerta 1: Un navegador leería la tendencia inventada; sobre H-DEM-1, "
                      "informativa: no cuenta como ajuste", salida)
        self.assertIn("· Sin --ajustar es informativa", salida)
        propuesta = self.datos()["propuestas"][0]
        self.assertEqual((propuesta["ajustar"], propuesta["hallazgos"]), ("", ["H-DEM-1"]))
        self.assertIn("H-VOZ-99 no existe", self.falla("propuesta", "--texto", "x", "--hallazgos", "H-VOZ-99"))


# --- #72 (f) · Corregir un diferenciador ------------------------------------------------------------------------------

class CorregirDiferenciadorTest(Base):
    def test_corrige_sin_cambiar_el_id_y_deja_la_traza(self):
        self.hasta_2a()
        salida = self.p("diferenciador", "--id", "D-1", "--semanas", 9, "--copiable", "baja", "--motivo",
                        "Una patente inventada")
        self.assertIn("✔ D-1 corregido · mismo ID: --motivo Les cuesta el ingreso recurrente → Una patente inventada; "
                      "--copiable media → baja; --semanas 2 → 9", salida)
        self.assertIn("copiable: baja (Una patente inventada) · 9 semanas", salida)
        item = self.datos("01-investigacion/diferenciacion.json")["diferenciadores"][0]
        self.assertEqual((item["id"], item["copiable"], item["semanas"]), ("D-1", "baja", 9))
        self.assertEqual(item["correcciones"][0]["antes"], {"motivo": "Les cuesta el ingreso recurrente",
                                                            "copiable": "media", "semanas": 2})
        self.p("diferenciador", "--id", "D-1", "--semanas", 2)
        self.assertEqual(self.registro().diferenciadores["D-1"]["semanas"], 2)
        self.assertIn("nada que corregir", self.p("diferenciador", "--id", "D-1", "--semanas", 2))

    def test_valida_lo_que_corrige(self):
        self.hasta_2a()
        self.assertIn("--origen no va", self.falla("diferenciador", "--id", "D-1", "--origen", "queja",
                                                   "--semanas", 3))
        self.assertIn("pasa lo que corriges", self.falla("diferenciador", "--id", "D-1"))
        self.assertIn("No existe el diferenciador D-9", self.falla("diferenciador", "--id", "D-9", "--semanas", 1))
        self.assertIn("faltan --texto", self.falla("diferenciador", "--origen", "queja"))
        self.cerrar("2a", "02-valor.md")
        self.assertIn("Corregir un diferenciador es trabajo de la sesión 2a, que ya cerró",
                      self.falla("diferenciador", "--id", "D-1", "--semanas", 3))


class DocumentacionTest(unittest.TestCase):
    def test_la_skill_lo_describe(self):
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("cerrar --sesion 0 --busquedas", skill)
        self.assertLessEqual(len(skill.splitlines()), 500)
        referencias = SKILL / "references"
        diferenciacion = (referencias / "diferenciacion.md").read_text(encoding="utf-8")
        self.assertIn("diferenciador --id D-1 [--motivo", diferenciacion)
        investigacion = (referencias / "investigacion.md").read_text(encoding="utf-8")
        for texto in ("--en-contra S-…", "--anuncios"):
            self.assertIn(texto, investigacion)


if __name__ == "__main__":
    unittest.main()
