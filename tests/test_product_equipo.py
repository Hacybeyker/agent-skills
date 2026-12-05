"""Tests de hb-product 0.3.0: el juez y su rúbrica, los motivos de descarte K1 a K6 con su evidencia, la mezcla de
ingresos, la matriz legal de la 2c, el modo autónomo, la confirmación de descartes y la migración desde 0.2.0.

Los datos son inventados: la misma app de turnos de riego de test_product.py.
"""
import json
import os
import unittest

import test_product as base
from helpers import write

HOY = base.HOY
producto = base.producto


def setUpModule():
    os.environ["HB_PRODUCT_HOY"] = HOY
    for variable in ("CLAUDECODE", "AI_AGENT", "NO_COLOR"):
        os.environ.pop(variable, None)


def rubrica(puerta, **valores):
    return ",".join("%s=%s" % (c, valores.get(c.replace("-", "_"), "cumple")) for c in producto.claves_rubrica(puerta))


class Equipo(base.Base):
    """Una idea a la que se le pueden cambiar la estimación de la 1h, los bloqueos de la 1e y los costos del dueño."""

    semanas = 4
    bloquea = ()
    costos_mes = None

    def linea(self, sesion, nombre, tipo="terceros", peldano=1, *extra, aprobar=True):
        if nombre == "politicas" and self.bloquea:
            extra = extra + ("--bloquea", ",".join(self.bloquea))
        if sesion != "1h":
            return super().linea(sesion, nombre, tipo, peldano, *extra, aprobar=aprobar)
        fuentes = self.fuente(nombre, 2, tipo, peldano) + self.fuente(nombre, 1, "oficial", peldano)
        identificador, _ = self.hallazgo(nombre, fuentes, "--critico", "--sin-contra", "Se buscó y no apareció")
        self.p("factibilidad", "--semanas", self.semanas, "--supuestos", "Una app nativa sin backend propio")
        self.cerrar(sesion, producto.SESION[sesion]["archivo"])
        if aprobar:
            self.aprobar(sesion)
        return identificador

    def escenarios(self, dau=2000, fuente="S-MON-3"):
        if self.costos_mes is None:
            return super().escenarios(dau, fuente)
        entrada = {"costos_mes": {"pesimista": self.costos_mes, "base": self.costos_mes, "optimista": self.costos_mes},
                   "mercados": [{
                       "mercado": "MX", "dau": {"pesimista": dau / 2, "base": dau, "optimista": dau * 2,
                                                "fuente": fuente},
                       "anuncios": [{"formato": "banner",
                                     "impresiones_por_dau": {"pesimista": 5, "base": 5, "optimista": 5,
                                                             "fuente": fuente},
                                     "ecpm": {"pesimista": 0.4, "base": 0.4, "optimista": 0.4, "fuente": fuente}}]}]}
        write(self.carpeta / "escenarios.json", json.dumps(entrada))
        return self.p("escenarios", "--entrada", "escenarios.json")

    def juicio(self, puerta, veredicto, *extra, **valores):
        return self.p("juicio", "--puerta", puerta, "--rubrica", rubrica(puerta, **valores), "--veredicto", veredicto,
                      "--texto", "Fundamento inventado del juez para la puerta", *extra)

    def juicio_falla(self, puerta, veredicto, *extra, **valores):
        return self.falla("juicio", "--puerta", puerta, "--rubrica", rubrica(puerta, **valores), "--veredicto",
                          veredicto, "--texto", "Fundamento inventado del juez para la puerta", *extra)

    def hasta_2c(self, estado_ingreso="permitida"):
        """Puerta 1 seguida, diseño cerrado y la matriz legal registrada: la 2c cerrada y aprobada."""
        self.hasta_puerta1()
        self.juzgar(1)
        self.p("decidir", "--puerta", 1, "--seguir")
        self.diseno()
        oficial = self.fuente("cumplimiento", 1, "oficial")[0]
        self.p("cumplimiento", "--elemento", "D-1", "--estado", "permitida", "--fuentes", oficial)
        extra = () if estado_ingreso == "permitida" else ("--condicion", "La tienda prohíbe este cobro en el país")
        self.p("cumplimiento", "--elemento", "I-1", "--estado", estado_ingreso, "--fuentes", oficial, *extra)
        self.cerrar("2c", "02-cumplimiento.md")
        self.aprobar("2c")


# --- La rúbrica del juez --------------------------------------------------------------------------------------------

class JuicioTest(Equipo):
    def test_la_rubrica_va_completa_y_con_valores_validos(self):
        self.hasta_puerta1()
        salida = self.falla("juicio", "--puerta", 1, "--rubrica", "R1=cumple", "--veredicto", "seguir", "--texto",
                            "Fundamento inventado del juez para la puerta")
        self.assertIn("faltan: R2", salida)
        self.assertIn("lleva cumple, reservas o no", self.juicio_falla(1, "seguir", R1="quizá"))
        self.assertIn("--texto lleva el fundamento", self.falla(
            "juicio", "--puerta", 1, "--rubrica", rubrica(1), "--veredicto", "seguir", "--texto", "corto"))
        self.assertIn("no son de esta puerta: P2-1", self.falla(
            "juicio", "--puerta", 1, "--rubrica", rubrica(1) + ",P2-1=cumple", "--veredicto", "seguir", "--texto",
            "Fundamento inventado del juez para la puerta"))

    def test_no_se_juzga_antes_de_tiempo(self):
        self.investigacion()
        self.assertIn("todavía no se puede juzgar", self.juicio_falla(1, "seguir"))

    def test_lo_que_contradice_el_registro_se_rechaza(self):
        self.hasta_puerta1()
        salida = self.juicio_falla(1, "seguir", P1_2="no")
        self.assertIn("seguir pide la rúbrica cumplida", salida)
        self.assertIn("reciclar pide algún criterio con reservas", self.juicio_falla(1, "reciclar", "--sesion", "1c"))
        self.assertIn("reciclar lleva --sesion", self.juicio_falla(1, "reciclar", P1_2="reservas"))
        self.assertIn("--sesion va solo con el veredicto reciclar", self.juicio_falla(1, "seguir", "--sesion", "1c"))
        self.assertIn("pausar es para una idea sin motivo de descarte con prioridad baja",
                      self.juicio_falla(1, "pausar"))
        self.assertIn("--motivo-descarte va solo con el veredicto descartar",
                      self.juicio_falla(1, "seguir", "--motivo-descarte", "K2"))

    def test_r2_cumple_exige_que_toda_la_data_se_use(self):
        self.investigacion()
        self.p("puntaje", "--valores", "4,4,4,4,3")
        self.completar("01-sintesis.md")  # sin citar los hallazgos
        self.p("cerrar", "--sesion", "1f")
        self.assertIn("R2 «cumple» contradice `uso`", self.juicio_falla(1, "seguir"))
        self.juicio(1, "seguir", R2="reservas")

    def test_seguir_con_reservas_deja_los_riesgos_a_medir(self):
        self.hasta_puerta1()
        self.juicio(1, "seguir", P1_2="reservas")
        salida = self.p("decidir", "--puerta", 1, "--juez")
        self.assertIn("seguir (decide el juez)", salida)
        self.assertIn("Riesgos a medir después del lanzamiento: P1-2", salida)

    def test_la_puerta_muestra_lo_que_hay_sin_decidir(self):
        self.hasta_puerta1()
        salida = self.p("puerta", "--n", 1)
        self.assertNotIn("Viable", salida)
        self.assertNotIn("recomienda", salida)
        self.assertEqual(self.datos("decisiones.json") if (self.carpeta / "decisiones.json").exists() else [], [])


# --- Los motivos de descarte: solo K1 a K6, con su evidencia -------------------------------------------------------

class DescarteTest(Equipo):
    def test_sin_motivo_k_no_se_descarta(self):
        self.hasta_puerta1()
        salida = self.juicio_falla(1, "descartar")
        self.assertIn("descartar lleva --motivo-descarte K1 a K6", salida)
        self.assertIn("la falta de datos, la confianza baja, el puntaje o la cantidad de competidores nunca lo son",
                      salida)
        self.assertIn("K4 no es motivo de descarte en la puerta 1 (vale en la 2)",
                      self.juicio_falla(1, "descartar", "--motivo-descarte", "K4", "--hallazgos", "H-MON-1"))

    def test_k2_pide_la_demanda_baja_con_evidencia_medida(self):
        self.hasta_puerta1()
        self.assertIn("K2 pide evidencia medida de que no hay demanda",
                      self.juicio_falla(1, "descartar", "--motivo-descarte", "K2", "--hallazgos", "H-DEM-1"))

    def test_k2_con_la_demanda_baja_y_su_evidencia_descarta(self):
        self.investigacion()
        self.p("puntaje", "--valores", "2,4,4,4,3", "--bajo", "demanda=H-DEM-1")
        self.completar("01-sintesis.md")
        self.citar_todo("01-sintesis.md")
        self.p("cerrar", "--sesion", "1f")
        self.assertIn("K2 pide evidencia medida", self.juicio_falla(1, "descartar", "--motivo-descarte", "K2",
                                                                    "--hallazgos", "H-VOZ-1", P1_2="no"))
        self.juicio(1, "descartar", "--motivo-descarte", "K2", "--hallazgos", "H-DEM-1", P1_2="no")
        salida = self.p("decidir", "--puerta", 1, "--juez")
        self.assertIn("descartada (decide el juez)", salida)
        self.assertIn("K2 · Sin demanda", salida)
        archivada = self.carpeta / "archivo" / "riego-en-turnos"
        decision = json.loads((archivada / "decisiones.json").read_text(encoding="utf-8"))[-1]
        self.assertEqual((decision["decision"], decision["por"], decision["juicio"]["motivo_descarte"]),
                         ("descartar", "juez", "K2"))

    def test_k3_pide_que_no_quepa_en_el_presupuesto(self):
        self.hasta_puerta1()
        self.assertIn("K3 pide que la estimación de la 1h", self.juicio_falla(
            1, "descartar", "--motivo-descarte", "K3", "--hallazgos", "H-FAC-1"))

    def test_k3_con_la_estimacion_fuera_del_presupuesto(self):
        self.semanas = 10
        self.investigacion()
        self.assertIn("factibilidad = 4 no corresponde: con la estimación de la 1h es 1",
                      self.falla("puntaje", "--valores", "4,4,4,4,3"))
        self.p("puntaje", "--valores", "4,4,1,4,3")
        self.completar("01-sintesis.md")
        self.citar_todo("01-sintesis.md")
        self.p("cerrar", "--sesion", "1f")
        self.juicio(1, "descartar", "--motivo-descarte", "K3", "--hallazgos", "H-FAC-1", P1_4="no")

    def test_k1_pide_el_bloqueo_en_todas_las_tiendas_sin_mitigacion(self):
        self.hasta_puerta1()
        self.assertIn("K1 pide la prohibición en todas las tiendas del objetivo: Google Play no la tiene",
                      self.juicio_falla(1, "descartar", "--motivo-descarte", "K1", "--hallazgos", "H-POL-1"))

    def test_k1_con_el_bloqueo_descarta_y_con_mitigacion_no(self):
        self.bloquea = ("google-play",)
        self.investigacion()
        self.p("puntaje", "--valores", "4,4,4,1,3", "--bajo", "riesgo=H-POL-1")
        self.completar("01-sintesis.md")
        self.citar_todo("01-sintesis.md")
        self.p("cerrar", "--sesion", "1f")
        self.juicio(1, "descartar", "--motivo-descarte", "K1", "--hallazgos", "H-POL-1", P1_5="no")
        self.p("puntaje", "--valores", "4,4,4,3,3", "--mitigacion", "Se publica solo como web")
        self.assertIn("K1 es una prohibición sin mitigación, y el puntaje tiene una escrita", self.juicio_falla(
            1, "descartar", "--motivo-descarte", "K1", "--hallazgos", "H-POL-1", P1_5="no"))

    def test_k4_pide_el_neto_optimista_negativo(self):
        self.costos_mes = 5000
        self.hasta_2c()
        write(self.carpeta / "03-validacion.md", base.HIPOTESIS)
        self.cerrar("3")
        neto = self.datos()["escenarios"]["neto"]
        self.assertLess(neto["optimista"], 0)
        self.juicio(2, "descartar", "--motivo-descarte", "K4", "--hallazgos", "H-MON-1", P2_2="no")

    def test_k4_sin_neto_negativo_no_descarta(self):
        self.hasta_puerta2()
        self.assertIn("K4 pide que el caso optimista", self.juicio_falla(
            2, "descartar", "--motivo-descarte", "K4", "--hallazgos", "H-MON-1"))

    def test_k5_pide_una_refutada_sin_correccion(self):
        self.hasta_puerta2()
        self.assertIn("K5 pide una hipótesis refutada", self.juicio_falla(
            2, "descartar", "--motivo-descarte", "K5", "--hallazgos", "H-DEM-1"))
        refutada = base.HIPOTESIS.replace("| sostenida | sí |", "| refutada | sí |")
        write(self.carpeta / "03-validacion.md", refutada)
        self.juicio(2, "descartar", "--motivo-descarte", "K5", "--hallazgos", "H-DEM-1", P2_3="no")
        write(self.carpeta / "03-validacion.md", refutada.replace(
            "30 % vuelve a los 30 días | — |", "30 % vuelve a los 30 días | Turnos por piso en vez de por edificio |"))
        self.assertIn("K5 pide una hipótesis refutada en 03-validacion.md sin una corrección", self.juicio_falla(
            2, "descartar", "--motivo-descarte", "K5", "--hallazgos", "H-DEM-1"))

    def test_k6_pide_todas_las_formas_de_ingreso_prohibidas(self):
        self.hasta_puerta2()
        self.assertIn("K6 pide la mezcla de ingresos registrada", self.juicio_falla(
            2, "descartar", "--motivo-descarte", "K6", "--hallazgos", "H-POL-1"))

    def test_k6_con_la_unica_forma_prohibida(self):
        self.hasta_2c(estado_ingreso="no")
        write(self.carpeta / "03-validacion.md", base.HIPOTESIS)
        self.cerrar("3")
        self.juicio(2, "descartar", "--motivo-descarte", "K6", "--hallazgos", "H-POL-1", P2_2="no")


# --- Modo autónomo y confirmación de descartes ---------------------------------------------------------------------

class AutonomoTest(Equipo):
    def test_en_el_modo_autonomo_decide_el_juez(self):
        self.hasta_puerta1()
        self.p("criterio", "--clave", "modo", "--valor", "autonomo", "--motivo", "El dueño no quiere paradas")
        self.juzgar(1)
        self.assertIn("Modo autónomo: las puertas las decide el juez", self.falla("decidir", "--puerta", 1, "--seguir"))
        self.assertIn("--juez aplica el veredicto del juez tal cual", self.falla(
            "decidir", "--puerta", 1, "--juez", "--motivo", "Una razón cualquiera del dueño"))
        self.assertIn("seguir (decide el juez)", self.p("decidir", "--puerta", 1, "--juez"))

    def test_un_descarte_a_confirmar_queda_en_pausa_y_el_dueno_lo_confirma(self):
        self.semanas = 10
        self.investigacion()
        self.p("criterio", "--clave", "modo", "--valor", "autonomo", "--motivo", "El dueño no quiere paradas")
        self.p("criterio", "--clave", "confirmar_descartes", "--valor", "si", "--motivo", "El dueño los confirma")
        self.p("puntaje", "--valores", "4,4,1,4,3")
        self.completar("01-sintesis.md")
        self.citar_todo("01-sintesis.md")
        self.p("cerrar", "--sesion", "1f")
        self.juicio(1, "descartar", "--motivo-descarte", "K3", "--hallazgos", "H-FAC-1", P1_4="no")
        salida = self.p("decidir", "--puerta", 1, "--juez")
        self.assertIn("pausada (decide el juez)", salida)
        self.assertIn("Descarte del juez a confirmar por el dueño (K3", salida)
        salida = self.p("reabrir")
        self.assertIn("El juez pidió descartarla en la puerta 1 y el dueño lo confirma", salida)
        salida = self.p("decidir", "--puerta", 1, "--descartar", "No cabe en las 6 semanas del presupuesto")
        self.assertIn("descartada (decide el dueño)", salida)
        decision = json.loads((self.carpeta / "archivo" / "riego-en-turnos" / "decisiones.json").read_text(
            encoding="utf-8"))[-1]
        self.assertEqual((decision["decision"], decision["contra_juez"]), ("descartar", False))


# --- Ingresos, escenarios y la matriz legal --------------------------------------------------------------------------

class IngresosTest(Equipo):
    def abrir_2b(self):
        self.hasta_puerta1()
        self.juzgar(1)
        self.p("decidir", "--puerta", 1, "--seguir")

    def test_la_mezcla_combina_familias_y_no_reutiliza_ids(self):
        self.abrir_2b()
        self.p("ingresos", "--forma", "Banner en el inicio", "--familia", "anuncios", "--momento", "al abrir la app")
        self.p("ingresos", "--forma", "Propina después de un mes", "--familia", "aportes", "--momento",
               "al cumplir un mes de turnos")
        self.assertIn("I-2 quitada", self.p("ingresos", "--id", "I-2", "--quitar"))
        self.assertIn("I-3", self.p("ingresos", "--forma", "Pago único para el calendario", "--familia", "pagos",
                                    "--momento", "al armar el calendario"))
        salida = self.p("ingresos")
        self.assertIn("I-1", salida)
        self.assertIn("I-3", salida)
        self.assertNotIn("I-2 ·", salida)
        self.assertIn("lleva --familia", self.falla("ingresos", "--forma", "Otra", "--momento", "siempre"))

    def test_los_escenarios_suman_aportes_y_restan_los_costos(self):
        self.abrir_2b()
        entrada = {"costos_mes": {"pesimista": 10, "base": 10, "optimista": 10},
                   "mercados": [{"mercado": "MX",
                                 "dau": {"pesimista": 300, "base": 300, "optimista": 300, "fuente": "S-MON-3"},
                                 "instalaciones_mes": {"pesimista": 1000, "base": 1000, "optimista": 1000,
                                                       "fuente": "S-MON-3"},
                                 "aportes": [{"nombre": "Propina", "comision": 0,
                                              "monto": {"pesimista": 2, "base": 2, "optimista": 2},
                                              "conversion": {"pesimista": 0.01, "base": 0.01, "optimista": 0.01,
                                                             "fuente": "S-MON-3"}}]}]}
        write(self.carpeta / "escenarios.json", json.dumps(entrada))
        salida = self.p("escenarios", "--entrada", "escenarios.json")
        self.assertIn("Aporte · Propina", salida)
        neto = self.datos()["escenarios"]["neto"]
        self.assertEqual(neto["base"], 1000 * 0.01 * 2 - 10)
        del entrada["mercados"][0]["instalaciones_mes"]
        write(self.carpeta / "escenarios.json", json.dumps(entrada))
        self.assertIn("no tiene `instalaciones_mes`", self.falla("escenarios", "--entrada", "escenarios.json"))

    def test_la_2c_revisa_cada_diferenciador_y_forma_de_ingreso(self):
        self.abrir_2b()
        self.diseno()
        self.assertIn("la matriz de cumplimiento no dice nada de D-1 y I-1", self.falla("cerrar", "--sesion", "2c"))
        oficial = self.fuente("cumplimiento", 1, "oficial")[0]
        self.assertIn("cita su fuente oficial", self.falla("cumplimiento", "--elemento", "D-1", "--estado",
                                                           "permitida"))
        self.assertIn("--condicion dice", self.falla("cumplimiento", "--elemento", "I-1", "--estado", "condiciones",
                                                    "--fuentes", oficial))
        self.assertIn("No existe D-7", self.falla("cumplimiento", "--elemento", "D-7", "--estado", "permitida",
                                                  "--fuentes", oficial))
        self.p("cumplimiento", "--elemento", "D-1", "--estado", "permitida", "--fuentes", oficial)
        salida = self.p("cumplimiento", "--elemento", "I-1", "--estado", "condiciones", "--fuentes", oficial,
                        "--condicion", "Mostrar el precio final con impuestos", "--abogado")
        self.assertIn("revisión de un abogado recomendada", salida)
        self.assertIn("I-1 · con condiciones · Mostrar el precio final con impuestos · revisión de un abogado",
                      self.p("cumplimiento"))
        self.p("reporte")
        self.assertIn("Revisión de un abogado recomendada antes de lanzar: I-1",
                      (self.carpeta / "reporte.html").read_text(encoding="utf-8"))

    def test_una_forma_no_permitida_no_entra_al_mvp(self):
        self.hasta_2c(estado_ingreso="no")
        write(self.carpeta / "03-validacion.md", base.HIPOTESIS)
        self.cerrar("3")
        self.juzgar(2, "seguir")
        self.p("decidir", "--puerta", 2, "--seguir")
        write(self.carpeta / "04-prd.md", base.PRD)
        self.assertIn("F-01 usa I-1", self.falla("cerrar", "--sesion", "4"))


# --- El encargo y la privacidad --------------------------------------------------------------------------------------

class LegalTest(Equipo):
    def test_la_politica_de_privacidad_nombra_cada_dato_del_prd(self):
        self.hasta_puerta2()
        self.juzgar(2)
        self.p("decidir", "--puerta", 2, "--seguir")
        write(self.carpeta / "04-prd.md", base.PRD)
        self.cerrar("4")
        self.aprobar("4")
        for nombre in ("terminos", "privacidad", "declaraciones"):
            self.completar("04-legal/%s.md" % nombre)
        self.assertIn("no nombra «Turnos del edificio»", self.falla("cumplimiento", "--privacidad"))
        with (self.carpeta / "04-legal" / "privacidad.md").open("a", encoding="utf-8") as archivo:
            archivo.write("\nGuardamos los turnos del edificio en el teléfono.\n")
        self.assertIn("nombra cada dato y cada SDK del PRD", self.p("cumplimiento", "--privacidad"))
        self.assertIn("Puerta 3 · Alcance: le toca al juez.", self.cerrar("4b"))


# --- Migración desde 0.2.0 -------------------------------------------------------------------------------------------

class MigracionTest(Equipo):
    def a_formato_1(self, carpeta=None, archivada=False):
        """Convierte la idea en una de 0.2.0: formato 1, los criterios de entonces, la 1g y el archivo viejo."""
        carpeta = carpeta or self.carpeta
        datos = json.loads((carpeta / "producto.json").read_text(encoding="utf-8"))
        datos["formato"], datos["version"] = 1, "0.2.0"
        datos["criterios"].update(puntaje_minimo=17, puntaje_minimo_nueva=15, meta_obligatoria="no")
        datos["sesiones"]["1g"] = {"cerrada": "2026-05-01T10:00"}
        datos["puntaje"] = {"valores": {}, "total": 18}
        for sesion in ("1a", "1b", "1c", "1d", "1e"):
            datos["sesiones"][sesion].pop("revision", None)
        if archivada:
            datos["archivo"] = {"motivo": "No viable: el puntaje es 14/25, bajo el mínimo de 17", "fecha": "2026-05"}
        write(carpeta / "producto.json", json.dumps(datos))
        (carpeta / "01-investigacion" / "ingresos.md").rename(carpeta / "01-investigacion" / "monetizacion.md")
        write(carpeta / "decisiones.json", json.dumps([{"puerta": 1, "decision": "descartar", "vigente": True,
                                                        "fecha": "2026-05-02"}]))

    def test_una_idea_de_0_2_0_se_rechaza_hasta_migrarla(self):
        self.investigacion()
        self.a_formato_1()
        self.assertIn("migrar", self.falla("estado"))
        salida = self.p("migrar")
        self.assertIn("1 idea migrada al formato de hb-product %s" % producto.VERSION, salida)
        self.assertIn("puerta 1 reabierta", salida)
        datos = self.datos()
        self.assertEqual(datos["formato"], producto.FORMATO)
        self.assertNotIn("puntaje_minimo", datos["criterios"])
        self.assertEqual(datos["criterios"]["prioridad_baja"], 12)
        self.assertEqual(datos["migracion"]["criterios"]["puntaje_minimo"], 17)
        self.assertIn("1g", "".join(datos["migracion"]))
        self.assertIsNone(datos["puntaje"])
        self.assertEqual(datos["sesiones"]["1c"]["revision"]["estado"], "pendiente")
        self.assertTrue((self.carpeta / "01-investigacion" / "ingresos.md").exists())
        self.assertFalse(any(d["vigente"] for d in self.datos("decisiones.json")))
        self.assertIn("Nada que migrar", self.p("migrar"))

    def test_una_archivada_migrada_se_ve_por_reevaluar_y_reabrir_la_reevalua(self):
        self.investigacion()
        self.p("archivar", "--motivo", "Se descartó con las reglas viejas")
        archivada = self.carpeta / "archivo" / "riego-en-turnos"
        self.a_formato_1(archivada, archivada=True)
        self.p("migrar")
        self.assertIn("Por reevaluar", self.p("tablero", "--raiz", self.tmp))
        salida = self.p("reabrir")
        self.assertIn("reabierta", salida)
        self.assertNotIn("archivo", self.datos()["migracion"])
        self.assertIn("Revisión de la sesión 1a", self.p("siguiente"))


if __name__ == "__main__":
    unittest.main()
