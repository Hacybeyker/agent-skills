"""Tests de las mejoras #80 y #82 de hb-product que siguen en 0.3.0.

#80: el rival es por tienda del objetivo: la 1a marca la alternativa gratis más fuerte de cada tienda (`competidor
--rival --tienda`, o `--sin-rival --tienda`) y no cierra sin la de cada una. Desde 0.3.0 la comparación de la 2a con
cada rival (`frente`) es informativa: sirve para el posicionamiento y no descarta.
#82: `--sin-contra` lleva un texto y la ayuda lo dice; una norma vista en un extracto se registra, pero no basta sola;
un peldaño buscado sin resultado dice dónde se buscó (`vacio --buscadas`); `hallazgo --id --texto` corrige el texto.

Los datos son inventados: la misma app de turnos de riego de test_product.py.
"""
import contextlib
import io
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


class Base(base.Base):
    def competencia(self, rival=True):
        """La sesión 0 y la matriz de la 1a, todavía abierta: RiegoFácil (C-1, de pago), PlantaPlus (C-2, gratis y, con
        rival, el rival marcado) y un sustituto (C-3)."""
        self.sesion0()
        fuentes = self.fuente("competencia", 3, "medido")
        self.p("tipo", "--existente", "--motivo", "Hay dos apps directas con más de 100k descargas")
        self.p("competidor", "--nombre", "RiegoFácil", "--peldano", 1, "--fuentes", fuentes[0], "--descargas", "1M",
               "--precio", "3,99 al mes")
        self.p("competidor", "--nombre", "PlantaPlus", "--peldano", 1, "--fuentes", fuentes[1], "--descargas", "500k",
               "--precio", "gratis", "--modelo", "sin anuncios", *(["--rival"] if rival else []))
        self.sustituto(fuentes[2])
        self.hallazgo("competencia", fuentes, "--critico", "--sin-contra", "Se buscó y no apareció")
        self.completar("01-investigacion/competencia.md")

    def dos_tiendas(self):
        """El objetivo pasa a Google Play y App Store (después de la sesión 0, con su motivo)."""
        self.p("objetivo", "--tiendas", "google-play,app-store", "--motivo", "La idea también apunta a iPhone")

    def plataformas(self, nombre, fuente, plataformas, *extra):
        return self.p("competidor", "--nombre", nombre, "--peldano", 1, "--fuentes", fuente, "--plataformas",
                      plataformas, *extra)

    def registro(self):
        return producto.Registro(self.carpeta, self.datos()["criterios"])

    def rivales(self):
        return {c["id"]: c.get("rival_tiendas") for c in self.datos("01-investigacion/competencia.json")["matriz"]
                if c.get("rival")}


# --- #80 · El rival es por tienda del objetivo -----------------------------------------------------------------------

class RivalPorTiendaTest(Base):
    def test_un_solo_rival_sin_plataformas_o_en_todas_las_tiendas_no_cambia_nada(self):
        self.competencia()
        self.dos_tiendas()
        self.assertEqual(self.registro().tiendas_sin_rival(), [])  # sin plataformas: cuenta en todas
        salida = self.plataformas("PlantaPlus", "S-COM-2", "android,ios")
        self.assertEqual(self.registro().tiendas_sin_rival(), [])
        self.assertNotIn("Falta el rival", salida)

    def test_un_rival_que_no_esta_en_una_tienda_se_avisa_y_no_impide_cerrar_la_1a(self):
        self.competencia(rival=False)
        self.dos_tiendas()
        salida = self.plataformas("PlantaPlus", "S-COM-2", "ios", "--rival")
        self.assertIn("· Rival por tienda del objetivo: Google Play: falta (C-2 (PlantaPlus), el rival marcado, no "
                      "está en Google Play (plataformas: ios)) · App Store: C-2 (PlantaPlus).", salida)
        self.assertIn("⚠ Falta el rival de Google Play: márcalo con `competidor --nombre … --rival --tienda "
                      "google-play`", salida)
        self.assertEqual(self.registro().tiendas_sin_rival(), ["google-play"])
        self.p("vacio", "--linea", "competencia", "--tienda", "app-store", "--motivo", "presupuesto", "--texto",
               "La tienda llegó al objetivo después")
        self.cerrar("1a")  # desde 0.3.0 el rival es informativo: su falta no impide cerrar

    def test_el_aviso_del_rival_que_falta_no_dice_que_la_puerta_lo_pide(self):
        self.competencia(rival=False)
        self.dos_tiendas()
        self.assertNotIn("la puerta 1 lo pide", self.plataformas("PlantaPlus", "S-COM-2", "ios", "--rival"))

    def test_el_rival_de_una_tienda_reemplaza_solo_al_de_esa_tienda(self):
        self.competencia()
        self.dos_tiendas()
        self.plataformas("PlantaPlus", "S-COM-2", "ios")
        salida = self.plataformas("RiegoLibre", "S-COM-1", "android", "--rival", "--tienda", "google-play")
        self.assertIn("· Rival de referencia: C-4 (RiegoLibre), la alternativa gratis más fuerte en Google Play.",
                      salida)
        self.assertIn("Google Play: C-4 (RiegoLibre) · App Store: C-2 (PlantaPlus)", salida)
        self.assertEqual(self.rivales(), {"C-2": ["app-store"], "C-4": ["google-play"]})
        registro = self.registro()
        self.assertEqual([c["id"] for c in registro.rivales()], ["C-2", "C-4"])
        self.assertEqual(registro.tiendas_sin_rival(), [])
        # el de App Store, por su tienda: C-2 deja de serlo y C-4 lo es de las dos
        self.plataformas("RiegoLibre", "S-COM-1", "android,ios", "--rival", "--tienda", "app-store")
        self.assertEqual(self.rivales(), {"C-4": ["google-play", "app-store"]})
        # sin --tienda, vale para todas y reemplaza a los demás, como siempre
        self.plataformas("PlantaPlus", "S-COM-2", "ios", "--rival")
        self.assertEqual(self.rivales(), {"C-2": None})
        self.assertEqual(self.registro().tiendas_sin_rival(), ["google-play"])

    def test_sin_rival_en_una_tienda_y_sus_validaciones(self):
        self.competencia()
        self.dos_tiendas()
        self.plataformas("PlantaPlus", "S-COM-2", "ios")
        self.assertEqual(self.registro().tiendas_sin_rival(), ["google-play"])
        salida = self.p("competidor", "--sin-rival", "En Google Play ninguna app gratis reparte turnos", "--tienda",
                        "google-play")
        self.assertIn("✔ Sin rival gratis en Google Play: En Google Play ninguna app gratis reparte turnos", salida)
        self.assertIn("Google Play: sin rival gratis (En Google Play ninguna app gratis reparte turnos) · App Store: "
                      "C-2 (PlantaPlus)", salida)
        self.assertEqual(self.registro().tiendas_sin_rival(), [])
        self.assertIn("huawei no está entre las tiendas del objetivo", self.falla(
            "competidor", "--sin-rival", "Ninguna gratis en esa tienda", "--tienda", "huawei"))
        self.assertIn("--tienda va con --rival", self.falla("competidor", "--nombre", "RiegoLibre", "--peldano", 1,
                                                             "--fuentes", "S-COM-1", "--tienda", "google-play"))
        self.sustituto("S-COM-3", "Planilla compartida", "gratuito", "si")  # un sustituto fuerte, en todas
        self.assertIn("En App Store ya hay un rival de referencia", self.falla(
            "competidor", "--sin-rival", "Ninguna gratis en App Store", "--tienda", "app-store"))
        # marcar después el rival de esa tienda quita su «sin rival»
        self.plataformas("RiegoLibre", "S-COM-1", "android", "--rival", "--tienda", "google-play")
        self.assertNotIn("sin_rival_tiendas", self.datos("01-investigacion/competencia.json"))

    def test_el_principal_que_iguala_al_rival_de_una_tienda_se_compara_y_no_descarta(self):
        self.hasta_puerta1()
        self.juzgar(1)
        self.p("decidir", "--puerta", 1, "--seguir")
        self.dos_tiendas()
        self.plataformas("PlantaPlus", "S-COM-2", "ios")
        self.plataformas("RiegoLibre", "S-COM-1", "android", "--rival", "--tienda", "google-play")
        self.p("diferenciador", "--origen", "queja", "--texto", "Pago único en vez de suscripción", "--hallazgos",
               "H-VOZ-1", "--se-ve", "ficha", "--copiable", "media", "--motivo", "Les cuesta el ingreso recurrente",
               "--semanas", 2, "--principal")
        salida = self.p("frente", "--id", "D-1", "--rival", "C-4", "--resultado", "iguala", "--hallazgos", "H-VOZ-1",
                        "--texto", "RiegoLibre también es de pago único")
        self.assertIn("✔ D-1 frente a C-4 (RiegoLibre): lo iguala (paridad)", salida)
        self.assertIn("· Igualar es paridad: no descarta.", salida)
        self.p("frente", "--id", "D-1", "--rival", "C-2", "--resultado", "supera", "--hallazgos", "H-VOZ-1", "--texto",
               "Sin suscripción")
        salida = self.p("diferenciador")  # sin opciones: lista cada comparación, rival por rival
        self.assertIn("✔ D-1 (principal): con evidencia", salida)
        self.assertIn("· Frente a C-4 (RiegoLibre): lo iguala (paridad)", salida)
        self.assertIn("· Frente a C-2 (PlantaPlus): lo supera", salida)
        self.assertIn("· Rival por tienda del objetivo: Google Play: C-4 (RiegoLibre) · App Store: C-2 (PlantaPlus).",
                      self.p("matriz"))


# --- #82 · Textos y fricciones de la 1a a la 1e ------------------------------------------------------------------------

class FriccionesTest(Base):
    def ayuda(self, comando):
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida), self.assertRaises(SystemExit):
            producto.main([comando, "--help"])
        return re.sub(r"\s+", " ", salida.getvalue())

    def test_a_la_ayuda_dice_que_sin_contra_lleva_un_texto(self):
        ayuda = self.ayuda("hallazgo")
        self.assertIn('--sin-contra "<qué buscaste>"', ayuda)
        self.assertIn("lleva un texto", ayuda)
        self.sesion0()
        self.assertIn("expected one argument", self.falla("hallazgo", "--linea", "demanda", "--texto", "x",
                                                          "--fuentes", "S-DEM-1", "--sin-contra"))

    def test_b_una_norma_vista_en_un_extracto_se_registra_pero_no_basta_sola(self):
        self.sesion0()
        url = "https://tienda.example/politicas/ninos"
        salida = self.p("fuente", "--linea", "politicas", "--url", url, "--publicada", "2026-06", "--tipo", "oficial",
                        "--version", "junio de 2026", "--peldano", 1, "--resumen", "La norma de apps para niños",
                        "--extracto")
        self.assertIn("· Fuente oficial vista en un extracto (junio de 2026): cuenta como cualquier fuente, pero no "
                      "basta sola", salida)
        fuente = re.search(r"S-POL-\d+", salida).group(0)
        identificador, salida = self.hallazgo("politicas", [fuente], "--critico", "--sin-contra", "nada")
        evaluacion = self.registro().evaluar(self.registro().hallazgos[identificador])
        self.assertFalse(evaluacion["triangulado"])
        self.assertIn("%s es un extracto de un buscador, que no basta solo; abre la página y repite `fuente` con la "
                      "misma URL y sin --extracto" % fuente, self.p("triangulacion"))
        # al abrir la página, la misma URL sin --extracto: basta sola
        self.p("fuente", "--linea", "politicas", "--url", url)
        evaluacion = self.registro().evaluar(self.registro().hallazgos[identificador])
        self.assertTrue(evaluacion["triangulado"])
        self.assertEqual(evaluacion["oficial"], [fuente])

    def test_c_un_peldano_sin_resultados_dice_donde_se_busco(self):
        self.sesion0("nueva")
        error = self.falla("vacio", "--linea", "demanda", "--peldano", 5, "--motivo", "sin-resultados", "--texto",
                           "Nada sobre la necesidad")
        self.assertIn("dice dónde se buscó: --buscadas", error)
        self.assertIn("va con --motivo sin-resultados", self.falla(
            "vacio", "--linea", "demanda", "--peldano", 5, "--motivo", "presupuesto", "--texto", "x",
            "--buscadas", "foros"))
        salida = self.p("vacio", "--linea", "demanda", "--peldano", 5, "--motivo", "sin-resultados", "--texto",
                        "Nada sobre la necesidad; Reddit quedó sin buscar", "--buscadas", "foros y prensa local")
        self.assertIn("(se buscó en foros y prensa local y no hay, V-DEM-1)", salida)
        self.assertEqual(self.datos("01-investigacion/demanda.json")["vacios"][0]["buscadas"], "foros y prensa local")
        # en un mercado sigue siendo opcional
        self.assertIn("(se buscó y no hay, V-DEM-2)", self.p("vacio", "--linea", "demanda", "--mercado", "MX",
                                                             "--motivo", "sin-resultados", "--texto", "Nada en MX"))

    def test_d_hallazgo_id_texto_corrige_el_texto_sin_cambiar_el_id(self):
        self.sesion0()
        fuentes = self.fuente("demanda", 2, "medido")
        identificador, _ = self.hallazgo("demanda", fuentes, "--sin-contra", "nada")
        salida = self.p("hallazgo", "--id", identificador, "--texto", "Texto corregido del hallazgo")
        self.assertIn("✔ %s con el texto corregido · mismo ID, mismas fuentes y misma confianza" % identificador,
                      salida)
        guardado = self.datos("01-investigacion/demanda.json")["hallazgos"][0]
        self.assertEqual((guardado["id"], guardado["texto"], guardado["fuentes"]),
                         (identificador, "Texto corregido del hallazgo", fuentes))
        self.assertEqual(guardado["enlaces"][-1]["texto_anterior"], "Hallazgo inventado")
        self.assertIn("ya tenía ese texto", self.p("hallazgo", "--id", identificador, "--texto",
                                                   "Texto corregido del hallazgo"))
        self.assertIn("--texto va con el texto corregido", self.falla("hallazgo", "--id", identificador, "--texto",
                                                                      " "))
        self.completar("01-investigacion/demanda.md")
        self.p("cerrar", "--sesion", "1c")
        error = self.falla("hallazgo", "--id", identificador, "--texto", "Otro texto")
        self.assertIn("la sesión 1c (Demanda), dueña del hallazgo, ya cerró", error)


if __name__ == "__main__":
    unittest.main()
