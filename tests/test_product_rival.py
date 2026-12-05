"""Tests de hb-product: el rival a superar y la comparación con él (`frente`, informativa desde 0.3.0), el pago único
sobre las instalaciones nuevas del mes (#22), los vacíos de cobertura en cualquier línea (#21), el consumo sin anotar
con sus sesiones (#23) y las ideas con el mismo nombre en el tablero (#20).

Los datos son inventados: la misma app de turnos de riego de test_product.py.
"""
import json
import os
import re
import unittest

import test_product as base
from helpers import write

HOY = base.HOY


def setUpModule():
    os.environ["HB_PRODUCT_HOY"] = HOY
    for variable in ("CLAUDECODE", "AI_AGENT", "NO_COLOR"):
        os.environ.pop(variable, None)


class Base(base.Base):
    def matriz_sin_rival(self):
        """La sesión 0 y la matriz de la 1a de una idea existente, sin el rival marcado: RiegoFácil (C-1, de pago),
        PlantaPlus (C-2, gratis) y un sustituto que resuelve en parte (C-3)."""
        self.sesion0()
        fuentes = self.fuente("competencia", 3, "medido")
        self.p("tipo", "--existente", "--motivo", "Hay dos apps directas con más de 100k descargas")
        self.p("competidor", "--nombre", "RiegoFácil", "--peldano", 1, "--fuentes", fuentes[0], "--descargas", "1M",
               "--precio", "3,99 al mes")
        self.p("competidor", "--nombre", "PlantaPlus", "--peldano", 1, "--fuentes", fuentes[1], "--descargas", "500k",
               "--precio", "gratis")
        self.sustituto(fuentes[2])
        return fuentes

    def hasta_2a(self):
        """La puerta 1 decidida (seguir) y la sesión 2a abierta, con PlantaPlus (C-2) como rival y D-1, un
        diferenciador de precio sostenido por el dolor H-VOZ-1. Devuelve el ID del dolor."""
        self.hasta_puerta1()
        return self.abrir_2a()

    def abrir_2a(self):
        """Desde la puerta 1 lista para el juez: el juicio, la decisión de seguir y D-1 en la 2a."""
        self.juzgar(1)
        self.p("decidir", "--puerta", 1, "--seguir")
        self.p("diferenciador", "--origen", "queja", "--vector", "precio", "--texto",
               "Pago único en vez de suscripción", "--hallazgos", "H-VOZ-1", "--se-ve", "ficha", "--copiable", "media", "--motivo",
               "Les cuesta el ingreso recurrente", "--semanas", 2, "--principal")
        return "H-VOZ-1"


# --- El rival a superar es la alternativa gratis más fuerte: se marca en la 1a ---------------------------------------

class RivalTest(Base):
    def test_hay_un_solo_rival_y_marcar_otro_reemplaza_al_anterior(self):
        self.matriz_sin_rival()
        self.assertNotIn("· rival", self.p("matriz"))
        salida = self.p("competidor", "--nombre", "PlantaPlus", "--peldano", 1, "--fuentes", "S-COM-2", "--rival")
        self.assertIn("· Rival de referencia: C-2 (PlantaPlus), la alternativa gratis más fuerte.", salida)
        self.assertIn("igualarlo no descarta nada", salida)
        self.assertIn("1 · rival", self.p("matriz"))
        salida = self.p("competidor", "--nombre", "RiegoFácil", "--peldano", 1, "--fuentes", "S-COM-1", "--rival")
        self.assertIn("(antes: C-2)", salida)  # hay un solo rival: marcar otro reemplaza al anterior
        rivales = [c["id"] for c in self.datos("01-investigacion/competencia.json")["matriz"] if c.get("rival")]
        self.assertEqual(rivales, ["C-1"])

    def test_sin_rival_lleva_motivo_y_no_convive_con_un_rival(self):
        self.matriz_sin_rival()
        self.assertIn("lleva el motivo", self.falla("competidor", "--sin-rival", "no"))
        self.assertIn("--sin-rival va solo", self.falla("competidor", "--sin-rival", "Ninguna app gratis la resuelve",
                                                        "--nombre", "PlantaPlus"))
        self.assertIn("✔ Sin rival gratis: Ninguna app gratis resuelve la necesidad",
                      self.p("competidor", "--sin-rival", "Ninguna app gratis resuelve la necesidad"))
        self.assertIn("· Sin rival gratis: Ninguna app gratis resuelve la necesidad", self.p("matriz"))
        self.p("competidor", "--nombre", "PlantaPlus", "--peldano", 1, "--fuentes", "S-COM-2", "--rival")
        self.assertNotIn("sin_rival", self.datos("01-investigacion/competencia.json"))  # el rival lo reemplaza
        self.assertIn("Ya hay un rival de referencia (C-2 (PlantaPlus))",
                      self.falla("competidor", "--sin-rival", "Ninguna app gratis resuelve la necesidad"))
        self.assertIn("Falta --nombre, --peldano, --fuentes", self.falla("competidor"))
        self.assertIn("es un sustituto de pago", self.falla(
            "competidor", "--nombre", "Jardinero a domicilio", "--peldano", 4, "--fuentes", "S-COM-3", "--sustituto",
            "pago", "--resuelve", "si", "--rival"))

    def test_un_sustituto_gratis_que_resuelve_tambien_es_rival_y_no_descarta(self):
        self.matriz_sin_rival()
        self.p("competidor", "--nombre", "PlantaPlus", "--peldano", 1, "--fuentes", "S-COM-2", "--rival")
        salida = self.sustituto("S-COM-3", "Recordatorio del sistema", "nativo", "si")
        self.assertIn("No descarta nada.", salida)
        self.assertNotIn("la puerta 1 lo exige", salida)
        rivales = base.producto.Registro(self.carpeta, self.datos()["criterios"]).rivales()
        self.assertEqual([c["id"] for c in rivales], ["C-2", "C-4"])
        self.assertIn("C-2 (PlantaPlus); C-4 (Recordatorio del sistema)", self.p("matriz"))

    def test_la_matriz_no_dice_que_la_1a_no_cierra_sin_el_rival(self):
        # bug del script: el rival es informativo desde 0.3.0 (`cerrar --sesion 1a` no lo pide), pero `matriz`, sin
        # rival marcado en una idea existente, todavía dice «la sesión 1a no cierra sin eso»
        self.matriz_sin_rival()
        self.assertNotIn("no cierra sin eso", self.p("matriz"))


# --- La comparación con el rival (`frente`) es de la 2a y no descarta -----------------------------------------------

class FrenteTest(Base):
    def test_frente_es_de_la_2a_y_valida_el_diferenciador_el_competidor_y_los_hallazgos(self):
        self.hasta_puerta1()
        self.assertIn("empieza con la puerta 1 decidida", self.falla(
            "frente", "--id", "D-1", "--resultado", "supera", "--hallazgos", "H-VOZ-1", "--texto", "x"))
        voz = self.abrir_2a()
        self.assertIn("No existe el diferenciador D-9", self.falla(
            "frente", "--id", "D-9", "--resultado", "supera", "--hallazgos", voz, "--texto", "x"))
        self.assertIn("No existe este hallazgo: H-DIF-9", self.falla(
            "frente", "--id", "D-1", "--resultado", "supera", "--hallazgos", "H-DIF-9", "--texto", "x"))
        self.assertIn("Nombra el competidor con --rival C-…", self.falla(
            "frente", "--id", "D-1", "--rival", "C-9", "--resultado", "supera", "--hallazgos", voz, "--texto", "x"))
        # sin --rival, la comparación es con el rival marcado en la 1a
        self.assertIn("✔ D-1 frente a C-2 (PlantaPlus): lo supera", self.p(
            "frente", "--id", "D-1", "--resultado", "supera", "--hallazgos", voz, "--texto", "Sin suscripción"))
        # con --rival, con cualquier fila de la matriz: es informativa
        self.assertIn("✔ D-1 frente a C-1 (RiegoFácil): no lo supera", self.p(
            "frente", "--id", "D-1", "--rival", "C-1", "--resultado", "no", "--hallazgos", voz, "--texto", "Igual"))
        frente = self.datos("01-investigacion/diferenciacion.json")["diferenciadores"][0]["frente"]
        self.assertEqual(sorted(frente), ["C-1", "C-2"])
        self.assertEqual(frente["C-2"]["hallazgos"], [voz])
        self.cerrar("2a", "02-valor.md")
        self.assertIn("es trabajo de la sesión 2a, que ya cerró", self.falla(
            "frente", "--id", "D-1", "--resultado", "iguala", "--hallazgos", voz, "--texto", "x"))

    def test_la_2a_cierra_sin_comparar_con_el_rival(self):
        self.hasta_2a()
        self.assertIn("Sesión 2a · Valor agregado cerrada", self.cerrar("2a", "02-valor.md"))

    def test_sin_rival_marcado_pide_el_competidor(self):
        voz = self.hasta_2a()
        self.p("anular", "--id", "C-2", "--motivo", "Dejó de estar en la tienda")
        self.assertIn("Nombra el competidor con --rival C-…", self.falla(
            "frente", "--id", "D-1", "--resultado", "supera", "--hallazgos", voz, "--texto", "x"))

    def test_igualar_al_rival_es_paridad_y_no_descarta(self):
        voz = self.hasta_2a()
        salida = self.p("frente", "--id", "D-1", "--resultado", "iguala", "--hallazgos", voz, "--texto",
                        "PlantaPlus ya es gratis y sin anuncios")
        self.assertIn("✔ D-1 frente a C-2 (PlantaPlus): lo iguala (paridad)", salida)
        self.assertIn("· Igualar es paridad: no descarta.", salida)
        self.assertNotIn("no viable", salida)
        self.assertIn("· Frente a C-2 (PlantaPlus): lo iguala (paridad)", self.p("diferenciador"))
        self.assertIn("✔ D-1 es el diferenciador principal", self.p("principal", "--id", "D-1"))
        self.cerrar("2a", "02-valor.md")


# --- #22 · El pago único se cobra a las instalaciones nuevas del mes -------------------------------------------------

class EscenariosPorTipoTest(Base):
    ENTRADA = {"mercados": [{
        "mercado": "MX",
        "dau": {"pesimista": 600, "base": 600, "optimista": 600, "fuente": "S-MON-1"},
        "dau_mau": {"pesimista": 0.3, "base": 0.3, "optimista": 0.3, "fuente": "S-MON-1"},
        "instalaciones_mes": {"pesimista": 1000, "base": 1000, "optimista": 1000, "fuente": "S-MON-1"},
        "anuncios": [{"formato": "banner",
                      "impresiones_por_dau": {"pesimista": 4, "base": 4, "optimista": 4, "fuente": "S-MON-1"},
                      "ecpm": {"pesimista": 0.5, "base": 0.5, "optimista": 0.5, "fuente": "S-MON-1"}}],
        "compras": [
            {"nombre": "Extras", "tipo": "pago-unico", "precio": 3, "comision": 0.15,
             "conversion": {"pesimista": 0.05, "base": 0.05, "optimista": 0.05, "fuente": "S-MON-1"}},
            {"nombre": "Pro", "tipo": "suscripcion", "precio": 2, "comision": 0.30,
             "conversion": {"pesimista": 0.02, "base": 0.02, "optimista": 0.02, "fuente": "S-MON-1"}},
            {"nombre": "Pro anual", "tipo": "suscripcion", "periodo": "anio", "precio": 24, "comision": 0.30,
             "conversion": {"pesimista": 0.02, "base": 0.02, "optimista": 0.02, "fuente": "S-MON-1"}}]}]}

    def calcular(self, entrada):
        write(self.carpeta / "escenarios.json", json.dumps(entrada))
        return self.p("escenarios", "--entrada", "escenarios.json")

    def entrada(self):
        return json.loads(json.dumps(self.ENTRADA))

    def test_casos_conocidos_de_anuncios_pago_unico_y_suscripcion(self):
        self.hasta_puerta1()
        salida = self.calcular(self.entrada())
        # anuncios: 600 × 4 × 30 × 0,5 / 1000 = 36
        self.assertIn("✔ Anuncios · banner · 36 USD al mes en el caso base", salida)
        # pago único: 1000 instalaciones nuevas × 0,05 × 3 × (1 − 0,15) = 127,50
        self.assertIn("✔ Pago único · Extras · 127,50 USD al mes en el caso base", salida)
        # suscripción: 600 / 0,3 = 2000 usuarios del mes × 0,02 × 2 × (1 − 0,30) = 56
        self.assertIn("✔ Suscripción · Pro · 56 USD al mes en el caso base", salida)
        # la anual: 24 / 12 = 2 al mes, lo mismo
        self.assertIn("✔ Suscripción · Pro anual · 56 USD al mes en el caso base", salida)
        self.assertIn("| MX | 600 | 275,50 | 275,50 | 275,50 |", salida)
        self.assertIn("pago único: instalaciones nuevas del mes × conversión × precio × (1 − comisión)", salida)
        self.assertEqual(self.datos()["escenarios"]["calculo"], 2)

    def test_el_pago_unico_no_crece_con_los_usuarios_activos(self):
        self.hasta_puerta1()
        entrada = self.entrada()
        entrada["mercados"][0]["anuncios"] = []
        entrada["mercados"][0]["compras"] = entrada["mercados"][0]["compras"][:1]
        del entrada["mercados"][0]["dau_mau"]  # sin suscripción no hace falta
        self.assertIn("✔ Pago único · Extras · 127,50 USD", self.calcular(entrada))
        entrada["mercados"][0]["dau"] = {"pesimista": 60000, "base": 60000, "optimista": 60000, "fuente": "S-MON-1"}
        self.assertIn("✔ Pago único · Extras · 127,50 USD", self.calcular(entrada))  # antes: × 100
        entrada["mercados"][0]["instalaciones_mes"]["base"] = 2000
        self.assertIn("✔ Pago único · Extras · 255 USD", self.calcular(entrada))

    def test_cada_tipo_pide_lo_suyo(self):
        self.hasta_puerta1()
        entrada = self.entrada()
        del entrada["mercados"][0]["instalaciones_mes"]
        self.assertIn("`MX.instalaciones_mes` hace falta para un pago único", self.falla_con(entrada))
        entrada = self.entrada()
        del entrada["mercados"][0]["dau_mau"]
        self.assertIn("`MX.dau_mau` hace falta para una suscripción", self.falla_con(entrada))
        entrada = self.entrada()
        entrada["mercados"][0]["compras"][2]["periodo"] = "semana"
        self.assertIn("`MX.compras.Pro anual.periodo` es mes o anio", self.falla_con(entrada))
        entrada = self.entrada()
        entrada["mercados"][0]["instalaciones_mes"]["fuente"] = ""
        salida = self.calcular(entrada)
        self.assertIn("✖ Pago único · Extras · 127,50 USD al mes en el caso base · estimación: sin fuente en "
                      "MX.instalaciones_mes", salida)
        self.assertIn("✔ Suscripción · Pro", salida)  # la suscripción no depende de las instalaciones

    def falla_con(self, entrada):
        write(self.carpeta / "escenarios.json", json.dumps(entrada))
        return self.falla("escenarios", "--entrada", "escenarios.json")

    def test_la_plantilla_trae_los_dos_tipos(self):
        plantilla = json.loads((base.SKILL / "assets" / "plantillas" / "escenarios.json").read_text(encoding="utf-8"))
        tipos = {c["tipo"] for c in plantilla["mercados"][0]["compras"]}
        self.assertEqual(tipos, {"pago-unico", "suscripcion"})
        self.assertIn("instalaciones_mes", plantilla["mercados"][0])


# --- #21 · Cualquier línea registra vacíos por mercado, idioma y tienda ----------------------------------------------

class VacioEnCualquierLineaTest(Base):
    def setUp(self):
        super().setUp()
        self.sesion0()
        self.p("tipo", "--existente", "--motivo", "Hay dos apps directas con más de 100k descargas")

    def test_monetizacion_registra_un_vacio_de_tienda_y_queda_a_la_vista(self):
        salida = self.p("vacio", "--linea", "monetizacion", "--tienda", "google-play", "--motivo", "herramienta",
                        "--texto", "La ficha de precios es dinámica")
        self.assertIn("✔ V-MON-1 registrado: monetizacion · tienda google-play", salida)
        salida = self.p("cobertura", "--linea", "monetizacion")
        self.assertIn("⚠ tienda google-play · vacío, límite de las herramientas (V-MON-1)", salida)

    def test_diferenciacion_tambien_y_el_objetivo_se_sigue_validando(self):
        self.assertIn("✔ V-DIF-1 registrado", self.p("vacio", "--linea", "diferenciacion", "--idioma", "es",
                                                    "--motivo", "sin-resultados", "--texto", "Nada en español"))
        self.assertIn("no está en el objetivo", self.falla("vacio", "--linea", "demanda", "--tienda", "app-store",
                                                         "--motivo", "herramienta", "--texto", "x"))
        self.assertIn("idioma es · vacío", self.p("cobertura"))

    def test_una_fuente_de_la_linea_cubre_el_vacio(self):
        self.p("vacio", "--linea", "monetizacion", "--tienda", "google-play", "--motivo", "herramienta", "--texto",
               "Dinámica")
        self.fuente("monetizacion")  # cubre MX, es y google-play
        salida = self.p("cobertura", "--linea", "monetizacion")
        self.assertNotIn("google-play · vacío", salida)
        self.assertIn("0 vacíos registrados", salida)


# --- #23 · El consumo sin anotar dice qué sesiones faltan ------------------------------------------------------------

class ConsumoSinAnotarTest(Base):
    def test_dice_la_sesion_y_no_aparece_si_no_falta_ninguna(self):
        self.nuevo()
        self.p("consumo", "--sesion", "1a", "--tokens", "90k")
        self.completar("criterios.md")
        self.p("tipo", "--existente", "--provisional", "--motivo", "Triaje inventado de la sesión 0")
        self.cerrar("0", "00-idea.md")
        salida = self.p("siguiente")
        self.assertIn("Consumo sin anotar (opcional) de la sesión 0:", salida)
        self.assertNotIn("(opcional): 0", salida)
        self.assertIn("(sin anotar: la sesión 0)", (self.carpeta / "estado.md").read_text(encoding="utf-8"))
        self.p("consumo", "--sesion", "0", "--tokens", "20k")
        self.assertNotIn("Consumo sin anotar", self.p("siguiente"))
        self.assertIn("Consumo anotado:** sesión 1a: 90 000 tokens · sesión 0: 20 000 tokens",
                      (self.carpeta / "estado.md").read_text(encoding="utf-8"))


# --- #20 · Ideas con el mismo nombre en el tablero -------------------------------------------------------------------

class TableroNombresRepetidosTest(Base):
    def test_las_ideas_con_el_mismo_nombre_muestran_su_carpeta_y_su_fecha(self):
        raiz = self.tmp
        for carpeta in ("linterna", "linterna-2"):
            self.carpeta = raiz / carpeta / "product"
            self.p("nuevo", "--nombre", "Linterna", "--semanas", 2)
        self.carpeta = raiz / "riego" / "product"
        self.p("nuevo", "--nombre", "Riego en turnos", "--semanas", 6)
        salida = self.p("tablero", "--raiz", raiz)
        self.assertIn("· Linterna (carpeta linterna/product · creada el %s) · En curso" % HOY, salida)
        self.assertIn("· Linterna (carpeta linterna-2/product · creada el %s) · En curso" % HOY, salida)
        self.assertIn("· Riego en turnos · En curso", salida)  # un nombre único no lleva la carpeta
        html = (raiz / "index.html").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(r'<span class="nota">carpeta linterna(-2)?/product', html)), 2)
        self.assertNotIn("carpeta riego/product", html)


# --- Documentación ---------------------------------------------------------------------------------------------------

class DocumentacionTest(unittest.TestCase):
    def test_las_referencias_y_las_plantillas_explican_el_rival_y_frente(self):
        leer = lambda nombre: (base.SKILL / "references" / nombre).read_text(encoding="utf-8")
        plantilla = lambda nombre: (base.SKILL / "assets" / "plantillas" / nombre).read_text(encoding="utf-8")
        self.assertIn("`frente`", (base.SKILL / "SKILL.md").read_text(encoding="utf-8"))
        for texto in ("frente --id", "**informativa**", "paridad"):
            self.assertIn(texto, leer("diferenciacion.md"), texto)
        self.assertIn("la paridad no descarta", leer("estrategia.md"))
        self.assertIn("instalaciones_mes", leer("estrategia.md"))
        self.assertIn("Cualquier línea registra vacíos", leer("investigacion.md"))
        for texto in ("--rival", "--sin-rival", "El rival, informativo"):
            self.assertIn(texto, leer("investigacion.md"), texto)
        self.assertIn("## Rival de referencia", plantilla("competencia.md"))
        self.assertIn("## Comparación con el rival", plantilla("02-valor.md"))


if __name__ == "__main__":
    unittest.main()
