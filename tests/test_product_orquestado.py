"""Tests de las mejoras #3 y #25 a #36 de hb-product, con el equipo de 0.3.0: el modo orquestado con `siguiente --json`
(#3, #35), con el rol y el modelo de cada autor, revisor y juez, y el modo autónomo, en el que el orquestador solo
aplica el veredicto del juez; el tipo de idea antes de las líneas (#28), los estados de los diferenciadores con las
mismas palabras (#25), la tracción bien contada (#30, #37), la vigencia por tipo de fuente (#31), el conteo por peldaño
(#32), las fechas con solo el año (#33) y el presupuesto de cada reapertura (#34).

Los datos son inventados: la misma app de turnos de riego de test_product.py.
"""
import contextlib
import io
import json
import os
import unittest

import test_product as base
from helpers import ROOT, write

HOY = base.HOY
producto = base.producto
REFERENCIAS = ROOT / "skills" / "hb-product" / "references"


def setUpModule():
    os.environ["HB_PRODUCT_HOY"] = HOY
    for variable in ("CLAUDECODE", "AI_AGENT", "NO_COLOR"):
        os.environ.pop(variable, None)


class Base(base.Base):
    def json(self, ok=True):
        salida = self.p("siguiente", "--json", ok=ok)
        return json.loads(salida.strip().splitlines()[-1]) if ok else salida

    def nueva_con_lineas(self, problema=True):
        """Una idea nueva cuya 1a confirmó el tipo antes de las demás líneas: dos análogos con tracción, un sustituto y
        la búsqueda de intentos. Con problema=False, ni 1b ni 1c subieron a los peldaños 4 y 5. Las seis líneas quedan
        cerradas y revisadas."""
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
        self.linea("1b", "voz-del-usuario", "usuario", 4 if problema else 1)
        self.linea("1c", "demanda", "usuario", 5 if problema else 1)
        self.linea("1d", "monetizacion", "terceros", 3)
        self.linea("1e", "politicas", "terceros", 1)
        self.linea("1h", "factibilidad", "terceros", 1)

    def cerrar_1f(self, valores="3,3,4,3,3"):
        """El puntaje y el caso de la oportunidad, con todos los hallazgos citados: la puerta 1, lista para el juez."""
        self.p("puntaje", "--valores", valores)
        self.completar("01-sintesis.md")
        self.citar_todo("01-sintesis.md")
        return self.cerrar("1f")


# --- #3 y #35 · Modo orquestado ------------------------------------------------------------------------------------

class OrquestadoTest(Base):
    def test_sin_idea_da_la_sesion_0_para_un_subagente_y_el_modelo_del_orquestador(self):
        datos = self.json()
        self.assertEqual((datos["tipo"], datos["quien"], datos["requiere_persona"]), ("sesion", "subagente", True))
        paso = datos["pasos"][0]
        self.assertEqual((paso["sesion"], paso["rol"], paso["subagente"]),
                         ("0", "jefe-producto", {"modelo": "opus", "esfuerzo": "high"}))
        self.assertIn("<pedido del usuario, tal cual>", paso["texto"])
        self.assertIn("en una sola tanda", paso["texto"])
        self.assertEqual(datos["orquestador"]["modelo"], "Haiku 5.5")
        self.assertIn("claude --model claude-haiku-5-5 --effort low", datos["orquestador"]["abrir"])

    def test_las_seis_lineas_van_en_paralelo_en_primer_plano(self):
        self.sesion0()
        datos = self.json()
        self.assertEqual([p["sesion"] for p in datos["pasos"]], ["1a", "1b", "1c", "1d", "1e", "1h"])
        self.assertTrue(datos["en_paralelo"])
        self.assertEqual(datos["plano"], "primero")
        self.assertIn("todos en un solo mensaje y en primer plano", datos["motivo"])
        self.assertIn("espera a que terminen todos", datos["motivo"])
        roles = {p["sesion"]: (p["rol"], p["subagente"]["modelo"]) for p in datos["pasos"]}
        self.assertEqual(roles, {"1a": ("analista-mercado", "sonnet"), "1b": ("investigador-usuarios", "sonnet"),
                                 "1c": ("analista-mercado", "sonnet"), "1d": ("analista-negocio", "sonnet"),
                                 "1e": ("legal", "opus"), "1h": ("lider-tecnico", "sonnet")})
        for paso in datos["pasos"]:
            self.assertEqual((paso["tipo"], paso["plano"], paso["reapertura"], paso["correccion"]),
                             ("sesion", "primero", 0, False))
            self.assertIn("Idea existente (provisional: la confirma 1a)", paso["texto"])
        self.assertIn("```text\nSiguiente paso", (self.carpeta / "estado.md").read_text(encoding="utf-8"))
        # en modo manual siguen siendo seis chats a la vez
        salida = self.p("siguiente")
        self.assertIn("6. Chat nuevo · Sesión 1h · Factibilidad · Líder técnico", salida)
        self.assertIn("Puedes abrir estos chats en paralelo (o un subagente por paso en el modo orquestado):", salida)

    def test_la_revision_de_cada_linea_va_apenas_cierra_con_el_modelo_del_revisor(self):
        self.sesion0()
        fuentes = self.fuente("competencia", 3, "medido")
        self.p("tipo", "--existente", "--motivo", "Hay dos apps directas con más de 100k descargas")
        self.p("competidor", "--nombre", "PlantaPlus", "--peldano", 1, "--fuentes", fuentes[0], "--descargas", "500k")
        self.sustituto(fuentes[1])
        self.hallazgo("competencia", fuentes, "--critico", "--sin-contra", "Se buscó y no apareció")
        self.cerrar("1a", "01-investigacion/competencia.md")
        datos = self.json()
        self.assertEqual([(p["tipo"], p["sesion"]) for p in datos["pasos"]],
                         [("sesion", "1b"), ("sesion", "1c"), ("sesion", "1d"), ("sesion", "1e"), ("sesion", "1h"),
                          ("revision", "1a")])
        revision = datos["pasos"][-1]
        self.assertEqual((revision["rol"], revision["subagente"]), ("revisor", {"modelo": "sonnet",
                                                                                "esfuerzo": "medium"}))
        self.assertIn("Usa hb-product como revisor", revision["texto"])
        self.assertIn("revision --sesion 1a --resultado aprobada|devuelta", revision["texto"])

    def test_la_1f_se_lanza_con_su_modelo_cuando_las_seis_estan_revisadas(self):
        self.investigacion()
        datos = self.json()
        self.assertEqual([(p["sesion"], p["rol"], p["subagente"]["modelo"], p["subagente"]["esfuerzo"])
                          for p in datos["pasos"]], [("1f", "jefe-producto", "opus", "high")])
        self.assertFalse(datos["en_paralelo"])

    def test_despues_de_la_puerta_1_van_la_2a_y_la_2b_a_la_vez(self):
        self.hasta_puerta1()
        self.juzgar(1)
        self.p("decidir", "--puerta", 1, "--juez")
        datos = self.json()
        self.assertEqual([(p["sesion"], p["roles"], p["subagente"]["modelo"]) for p in datos["pasos"]],
                         [("2a", ["disenador", "jefe-producto"], "opus"), ("2b", ["analista-negocio", "marketing"],
                                                                          "opus")])
        self.assertTrue(datos["en_paralelo"])

    def test_en_la_puerta_lanza_al_juez_y_despues_se_detiene_con_los_comandos_del_dueno(self):
        self.hasta_puerta1()
        datos = self.json()
        self.assertEqual((datos["tipo"], datos["quien"], datos["requiere_persona"]), ("juicio", "subagente", False))
        self.assertEqual((datos["pasos"][0]["rol"], datos["pasos"][0]["subagente"]["modelo"]), ("juez", "opus"))
        self.juzgar(1)
        datos = self.json()
        self.assertEqual((datos["tipo"], datos["quien"], datos["donde"], datos["modo"]),
                         ("puerta", "usuario", "terminal", "guiado"))
        self.assertIn("El orquestador nunca corre decidir en el modo guiado", datos["motivo"])
        paso = datos["pasos"][0]
        self.assertEqual((paso["veredicto"], paso["juicio"]), ("seguir", "Seguir"))
        self.assertTrue(paso["opciones"][0]["recomendado"])
        self.assertIn("decidir --puerta 1 --juez --carpeta product", paso["opciones"][0]["comando"])
        self.assertEqual([o["recomendado"] for o in paso["opciones"][1:]], [False, False, False])
        self.assertTrue(all("--motivo" in o["comando"] for o in paso["opciones"][1:]))
        self.assertIn("PUERTA 1 · OPORTUNIDAD  →  el juez: SEGUIR", paso["texto"])
        self.assertIn("consumo --sesion orquestador --incluye 0,1a,1b,1c,1d,1e,1h,1f --costo",
                      datos["costo"]["comando_orquestador"])
        self.assertIn("consumo --sesion <id> --tokens '<tokens>' --pasos '<pasos>'", datos["costo"]["comando_sesion"])
        self.assertEqual(datos["costo"]["sin_anotar"], ["0", "1a", "1b", "1c", "1d", "1e", "1h", "1f"])
        self.assertIn("La decisión es tuya, con el juicio delante (el agente nunca corre este comando)",
                      self.p("siguiente"))

    def test_en_el_modo_autonomo_el_orquestador_solo_aplica_el_veredicto_del_juez(self):
        self.hasta_puerta1()
        self.p("criterio", "--clave", "modo", "--valor", "autonomo", "--motivo", "El dueño no quiere paradas")
        self.assertEqual(self.json()["tipo"], "juicio")
        self.juzgar(1, "reciclar", "--sesion", "1c", valores={"P1-2": "reservas"})
        datos = self.json()
        self.assertEqual((datos["tipo"], datos["quien"], datos["requiere_persona"], datos["modo"]),
                         ("decision", "orquestador", False, "autonomo"))
        paso = datos["pasos"][0]
        self.assertEqual((paso["tipo"], paso["quien"], paso["veredicto"]), ("decision", "orquestador", "reciclar"))
        self.assertTrue(paso["comando"].endswith("decidir --puerta 1 --juez --carpeta product"))
        self.assertNotIn("opciones", paso)
        self.assertIn("Modo autónomo: las puertas las decide el juez", self.falla(
            "decidir", "--puerta", 1, "--reciclar", "1c"))
        self.p("decidir", "--puerta", 1, "--juez")
        datos = self.json()
        self.assertEqual([(p["sesion"], p["reapertura"]) for p in datos["pasos"]], [("1c", 1)])
        self.assertIn("El juez la recicló", datos["pasos"][0]["texto"])
        self.assertIn("Modo autónomo: no preguntes nada", datos["pasos"][0]["texto"])

    def test_otro_proveedor_no_tiene_alias_y_un_error_sale_en_json(self):
        self.sesion0()
        self.p("modelos", "--intermedio", "GPT 5.3 Codex")
        self.assertIsNone(self.json()["pasos"][0]["subagente"]["modelo"])
        write(self.carpeta / "producto.json", "{roto")
        error = json.loads(self.ultimo_stdout())
        self.assertEqual((error["tipo"], error["quien"]), ("error", "usuario"))

    def ultimo_stdout(self):
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            try:
                producto.main(["siguiente", "--json", "--carpeta", str(self.carpeta)])
            except SystemExit as fin:
                self.assertEqual(fin.code, 1)
        return salida.getvalue()

    def test_la_referencia_y_los_prompts_describen_el_modo_orquestado(self):
        texto = (REFERENCIAS / "orquestacion.md").read_text(encoding="utf-8")
        for frase in ("siguiente --json", "Espera a que terminen todos", "costo.comando_sesion", "nunca corre `decidir`",
                      "en paralelo", "`juicio`", "`decision`", "`decidir --juez`"):
            self.assertIn(frase, texto)
        prompts = (REFERENCIAS / "prompts.md").read_text(encoding="utf-8")
        self.assertIn("en modo orquestado", prompts)
        self.assertIn("claude --model claude-haiku-5-5 --effort low", prompts)

    def test_los_tokens_del_orquestador_no_se_cuentan_dos_veces(self):
        self.sesion0()
        self.p("consumo", "--sesion", "0", "--tokens", "20k")
        self.p("consumo", "--sesion", "orquestador", "--tokens", "50k", "--incluye", "0")
        self.assertIn("· 50 000 tokens", self.p("consumo"))


# --- #28 · El tipo antes de las líneas y la evidencia que no se buscó -----------------------------------------------

class TipoProvisionalTest(Base):
    def test_1a_confirma_el_tipo_provisional_de_la_sesion_0(self):
        self.sesion0("nueva")
        self.assertIn("Idea nueva (provisional: la confirma 1a): trabaja por analogía desde el inicio",
                      self.p("siguiente"))
        self.assertIn("nueva (provisional: la confirma 1a)", self.p("tipo"))
        self.completar("01-investigacion/competencia.md")
        self.assertIn("falta confirmar el tipo de idea", self.falla("cerrar", "--sesion", "1a"))
        self.p("tipo", "--nueva", "--motivo", "Confirmado: no hay directos")
        self.assertNotIn("provisional", self.p("tipo"))

    def cambio_de_tipo(self):
        """Una idea que cerró sus líneas como existente y resultó nueva: la 1c no buscó en los peldaños 4 y 5."""
        self.sesion0("existente")
        self.p("tipo", "--existente", "--motivo", "Parecía haber directos")
        fuentes = self.fuente("competencia", 3, "medido", peldano=3)
        for indice in range(2):
            self.p("competidor", "--nombre", "Turnos de limpieza %d" % indice, "--peldano", 3, "--fuentes",
                   fuentes[indice], "--descargas", "250k")
        self.p("competidor", "--nombre", "Lista en el ascensor", "--peldano", 4, "--fuentes", fuentes[2],
               "--sustituto", "gratuito", "--resuelve", "parcial")
        self.hallazgo("competencia", fuentes, "--critico", "--sin-contra", "nada")
        self.p("intento", "--resultado", "sin-rastro", "--texto", "Se buscaron apps cerradas")
        self.cerrar("1a", "01-investigacion/competencia.md")
        self.aprobar("1a")
        self.linea("1b", "voz-del-usuario", "usuario", 4)  # ya subió por la escalera: no se marca
        self.linea("1c", "demanda", "usuario", 1)  # trabajó con competencia: no buscó el problema
        self.linea("1d", "monetizacion", "terceros", 3)
        self.linea("1e", "politicas", "terceros", 1)
        return self.p("tipo", "--nueva", "--motivo", "Los directos resultaron análogos")

    def test_un_cambio_de_tipo_marca_las_lineas_que_no_buscaron_y_el_juez_las_recicla(self):
        salida = self.cambio_de_tipo()
        self.assertIn("⚠ A revisar por cambio de tipo: 1c (cerró como idea existente y no tiene fuentes de los "
                      "peldaños 4 y 5)", salida)
        self.assertIn("⚠ A revisar por cambio de tipo (la idea es nueva): 1c (cerró como idea existente",
                      self.p("siguiente"))  # la 1h sigue abierta
        self.assertIn("- **A revisar por cambio de tipo:** 1c", (self.carpeta / "estado.md").read_text(
            encoding="utf-8"))
        self.linea("1h", "factibilidad", "terceros", 1)
        self.cerrar_1f()
        self.juzgar(1, "reciclar", "--sesion", "1c", valores={"P1-1": "reservas"})
        self.p("decidir", "--puerta", 1, "--juez")
        self.assertIn("Idea nueva: trabaja por analogía desde el inicio. El juez la recicló", self.p("siguiente"))
        self.linea("1c", "demanda", "usuario", 5)
        self.assertEqual(producto.a_revisar_por_tipo(self.datos(), producto.Registro(
            self.carpeta, self.datos()["criterios"])), [])

    def test_el_aviso_del_cambio_de_tipo_no_habla_de_una_recomendacion(self):
        # bug del script: `tipo` (cmd_tipo) todavía dice «La puerta 1 no recomienda descartar … recomienda ajustarlas»,
        # pero en 0.3.0 la puerta no recomienda nada: el juez decide y recicla.
        self.assertNotIn("recomienda", self.cambio_de_tipo())

    def test_el_problema_buscado_sin_resultado_queda_registrado_por_peldano(self):
        self.nueva_con_lineas(problema=False)
        registro = producto.Registro(self.carpeta, self.datos()["criterios"])
        conteo = producto.conteo_peldanos(registro)
        self.assertTrue(conteo[4]["no_buscado"] and conteo[5]["no_buscado"])
        for peldano in (4, 5):
            self.p("vacio", "--linea", "demanda", "--peldano", peldano, "--motivo", "sin-resultados", "--texto",
                   "Busqué foros y prensa sobre el problema: nada", "--buscadas", "foros y prensa")
        self.assertIn("peldaño 4", self.p("vacio", "--linea", "demanda", "--peldano", 4, "--motivo", "presupuesto",
                                         "--texto", "x"))
        self.assertIn("un solo valor", self.falla("vacio", "--linea", "demanda", "--peldano", 4, "--mercado", "MX",
                                                  "--motivo", "presupuesto", "--texto", "x"))
        conteo = producto.conteo_peldanos(producto.Registro(self.carpeta, self.datos()["criterios"]))
        self.assertFalse(conteo[4]["no_buscado"] or conteo[5]["no_buscado"])
        self.assertEqual((len(conteo[4]["sin_resultado"]), len(conteo[4]["sin_buscar"])), (1, 1))
        texto = producto.texto_peldanos(conteo)
        self.assertIn("4 · sustituto: 0 (0 vigentes, 0 vencidos), buscado sin resultado (", texto)
        self.assertIn("sin buscar por falta de presupuesto (", texto)


# --- #32 · Conteo de hallazgos por peldaño -------------------------------------------------------------------------

class ConteoPeldanosTest(Base):
    def test_estado_y_reporte_cuentan_vigentes_y_vencidos(self):
        self.nueva_con_lineas()
        viejas = self.fuente("voz-del-usuario", 1, "usuario", 4, publicada="2020-03")
        self.hallazgo("voz-del-usuario", viejas, "--sin-contra", "nada")
        conteo = producto.conteo_peldanos(producto.Registro(self.carpeta, self.datos()["criterios"]))
        self.assertEqual((conteo[4]["vigentes"], conteo[4]["vencidos"]), (1, 1))
        self.assertTrue(conteo[2]["no_buscado"])
        salida = self.p("estado")
        self.assertIn("Hallazgos por peldaño: 1 · directo: 2 (2 vigentes, 0 vencidos)", salida)  # legal y la 1h
        self.assertIn("2 · variante: no buscado", salida)
        self.assertIn("4 · sustituto: 2 (1 vigente, 1 vencido)", salida)
        self.p("reporte")
        html = (self.carpeta / "reporte.html").read_text(encoding="utf-8")
        self.assertIn("<h2>Hallazgos por peldaño</h2>", html)
        self.assertIn("1 vigente · 1 vencido", html)


# --- #31 y #33 · Vigencia por tipo de fuente y fechas con solo el año ----------------------------------------------

class VigenciaTest(Base):
    def fuente_con(self, *extra, url="https://academia.example/estudio"):
        return self.p("fuente", "--linea", "demanda", "--url", url, "--tipo", "medido", "--peldano", 5, "--resumen",
                      "Estudio inventado", *extra)

    def test_solo_el_anio_cuenta_desde_el_1_de_enero_y_queda_aproximada(self):
        self.sesion0()
        salida = self.fuente_con("--publicada", "2025")
        self.assertIn("Solo el año: cuenta desde el 1 de enero de 2025", salida)
        self.assertIn("sin fecha o fuera de su ventana", salida)  # 2025-01-01 está fuera de 18 meses
        fuente = self.datos("01-investigacion/demanda.json")["fuentes"][0]
        self.assertEqual((fuente["publicada"], fuente["aproximada"]), ("2025-01-01", "anio"))
        self.assertIn("futuro", self.falla("fuente", "--linea", "demanda", "--url", "https://otra.example/a",
                                           "--publicada", "2027", "--tipo", "medido", "--peldano", 1, "--resumen",
                                           "x"))
        self.assertIn("AAAA (solo el año)", self.falla("fuente", "--linea", "demanda", "--url",
                                                       "https://otra.example/b", "--publicada", "25", "--tipo",
                                                       "medido", "--peldano", 1, "--resumen", "x"))

    def test_un_estudio_academico_vale_5_anios_pero_un_hallazgo_pide_una_fuente_reciente(self):
        self.sesion0()
        salida = self.fuente_con("--publicada", "2022", "--clase", "academica")
        self.assertIn("estudio académico · vigente", salida)
        viejas = [self.fuente_con("--publicada", "2023-0%d" % mes, "--clase", "academica",
                                  url="https://u%d.example/e" % mes) for mes in (2, 3)]
        ids = ["S-DEM-1", "S-DEM-2", "S-DEM-3"]
        self.assertTrue(all("vigente" in v for v in viejas))
        _, salida = self.hallazgo("demanda", ids, "--critico", "--sin-contra", "nada")
        self.assertIn("sin triangular", salida)
        self.assertIn("falta una fuente de los últimos 18 meses", salida)
        reciente = self.fuente("demanda", 1, "terceros", 5)
        _, salida = self.hallazgo("demanda", ids[:2] + reciente, "--critico", "--sin-contra", "nada")
        self.assertIn("triangulado", salida)
        self.assertNotIn("sin triangular", salida)

    def test_la_estadistica_oficial_rige_hasta_una_edicion_mas_nueva(self):
        self.sesion0()
        self.fuente_con("--publicada", "2023-05", "--clase", "estadistica", url="https://censo.example/2023")
        registro = producto.Registro(self.carpeta, self.datos()["criterios"])
        self.assertTrue(registro.vigente(registro.fuentes["S-DEM-1"]))
        self.assertIn("--reemplaza es de una estadística oficial", self.falla(
            "fuente", "--linea", "demanda", "--url", "https://censo.example/2026", "--publicada", "2026-05", "--tipo",
            "medido", "--peldano", 5, "--resumen", "x", "--reemplaza", "S-DEM-1"))
        salida = self.fuente_con("--publicada", "2026-05", "--clase", "estadistica", "--reemplaza", "S-DEM-1",
                                 url="https://censo.example/2026")
        self.assertIn("S-DEM-2 reemplaza a S-DEM-1: la edición anterior deja de ser vigente", salida)
        registro = producto.Registro(self.carpeta, self.datos()["criterios"])
        self.assertFalse(registro.vigente(registro.fuentes["S-DEM-1"]))
        self.assertIn("una norma (--tipo oficial)", self.falla(
            "fuente", "--linea", "politicas", "--url", "https://tienda.example/politica", "--publicada", "2026-05",
            "--tipo", "oficial", "--peldano", 1, "--resumen", "x", "--clase", "academica"))

    def test_una_fuente_sin_fecha_se_completa_con_el_anio_y_la_clase(self):
        self.sesion0()
        self.fuente_con("--publicada", "desconocida")
        salida = self.fuente_con("--publicada", "2024", "--clase", "academica")
        self.assertIn("no se duplica; se completó: publicada en 2024 (fecha aproximada: solo el año), estudio "
                      "académico", salida)
        self.assertIn("S-DEM-1: vigente", salida)


# --- #30 · Tracción bien contada -----------------------------------------------------------------------------------

class TraccionTest(Base):
    def setUp(self):
        super().setUp()
        self.sesion0("nueva")
        self.fuentes = self.fuente("competencia", 2, "medido", peldano=3)

    def fila(self, nombre):
        registro = producto.Registro(self.carpeta, self.datos()["criterios"])
        return registro, next(c for c in registro.competidores.values() if c["nombre"] == nombre)

    def test_cuentan_las_descargas_sobre_el_umbral_o_el_respaldo_no_la_nota(self):
        self.p("competidor", "--nombre", "Turnos de limpieza", "--peldano", 3, "--fuentes", self.fuentes[0],
               "--descargas", "250k")
        salida = self.p("competidor", "--nombre", "Turnos de basura", "--peldano", 3, "--fuentes", self.fuentes[0],
                        "--descargas", "40k", "--traccion", "40 mil descargas, bajo el umbral")
        self.assertIn("sin tracción", salida)
        self.assertIn("· La nota de tracción («40 mil descargas, bajo el umbral») es contexto y no cuenta", salida)
        self.p("competidor", "--nombre", "Programa de huertos", "--peldano", 2, "--fuentes", self.fuentes[1],
               "--respaldo", "Ministerio de ejemplo")
        registro, limpieza = self.fila("Turnos de limpieza")
        self.assertTrue(registro.con_traccion(limpieza))
        self.assertEqual(registro.motivo_traccion(limpieza), "250 000 descargas")
        registro, basura = self.fila("Turnos de basura")
        self.assertFalse(registro.con_traccion(basura))
        registro, huertos = self.fila("Programa de huertos")
        self.assertTrue(registro.con_traccion(huertos))
        self.assertEqual(registro.motivo_traccion(huertos), "respaldo institucional: Ministerio de ejemplo")
        matriz = self.p("matriz")
        self.assertIn("Turnos de limpieza ★", matriz)
        self.assertNotIn("Turnos de basura ★", matriz)
        self.assertIn("★ = con tracción (100 000 descargas o más", matriz)


# --- #37 · Tracción estimada por valoraciones ---------------------------------------------------------------------

class TraccionValoracionesTest(Base):
    def test_sin_descargas_las_valoraciones_estiman_la_traccion(self):
        self.sesion0("nueva")
        self.assertEqual(self.datos()["criterios"]["traccion_valoraciones"], 2000)
        fuente = self.fuente("competencia", 1, "medido", peldano=3)[0]
        salida = self.p("competidor", "--nombre", "Turnos de limpieza 0", "--peldano", 3, "--fuentes", fuente,
                        "--descargas", "40k", "--valoraciones", "9000")
        self.assertIn("sin tracción: 40 000 descargas, bajo el umbral", salida)
        self.assertIn("Con descargas registradas, las valoraciones no cuentan", salida)
        salida = self.p("competidor", "--nombre", "Turnos en tienda iOS", "--peldano", 3, "--fuentes", fuente,
                        "--valoraciones", "1500")
        self.assertIn("sin tracción: 1 500 valoraciones, bajo el umbral de 2 000", salida)
        salida = self.p("competidor", "--nombre", "Turnos en tienda iOS", "--peldano", 3, "--fuentes", fuente,
                        "--valoraciones", "3200")
        self.assertIn("con tracción: tracción estimada por valoraciones: 3 200, sin descargas publicadas (umbral "
                      "2 000)", salida)
        self.assertNotIn("descargas", salida.split("Columnas sin dato:")[-1].splitlines()[0])
        registro = producto.Registro(self.carpeta, self.datos()["criterios"])
        ios = next(c for c in registro.competidores.values() if c["nombre"] == "Turnos en tienda iOS")
        self.assertTrue(registro.por_valoraciones(ios))

    def test_el_umbral_se_cambia_con_criterio(self):
        self.nuevo()
        self.p("criterio", "--clave", "traccion_valoraciones", "--valor", 5000)
        self.assertEqual(self.datos()["criterios"]["traccion_valoraciones"], 5000)
        self.assertIn("| `traccion_valoraciones` | 5000 |", (self.carpeta / "criterios.md").read_text(encoding="utf-8"))
        self.assertIn("tracción estimada por valoraciones",
                      (REFERENCIAS / "analogia.md").read_text(encoding="utf-8"))
        self.assertIn("`--valoraciones`", (REFERENCIAS / "investigacion.md").read_text(encoding="utf-8"))


# --- #25 · Los estados de los diferenciadores con las mismas palabras -----------------------------------------------

class EstadosTest(Base):
    def test_el_listado_y_el_reporte_nombran_cada_estado_con_las_mismas_palabras(self):
        self.hasta_puerta1()
        self.juzgar(1)
        self.p("decidir", "--puerta", 1, "--juez")
        suelto, _ = self.hallazgo("voz-del-usuario", self.fuente("voz-del-usuario", 1, "usuario"), "--sin-contra",
                                  "nada")
        self.p("diferenciador", "--origen", "queja", "--texto", "Pago único en vez de suscripción", "--hallazgos",
               "H-VOZ-1", "--se-ve", "ficha", "--copiable", "media", "--motivo", "Les cuesta el ingreso recurrente",
               "--semanas", 2, "--principal")
        self.p("diferenciador", "--origen", "queja", "--texto", "Turnos en tres toques", "--hallazgos", suelto,
               "--se-ve", "uso", "--copiable", "media", "--motivo", "Les cuesta rehacerlo", "--semanas", 2)
        self.p("diferenciador", "--apuesta", "--origen", "momento", "--texto", "Aviso de lluvia que salta el turno",
               "--metrica", "Turnos saltados por lluvia", "--umbral", "20 % de los edificios", "--se-ve", "uso",
               "--copiable", "alta", "--motivo", "Solo pide el pronóstico", "--semanas", 1)
        listado = self.p("diferenciador")
        self.assertIn("✔ D-1 (principal): con evidencia · Pago único en vez de suscripción", listado)
        self.assertIn("⚠ D-2: con evidencia en confianza baja · Turnos en tres toques", listado)
        self.assertIn("◇ D-3: apuesta de diseño · Aviso de lluvia que salta el turno", listado)
        self.assertIn("· Igualar es paridad: no descarta", self.p(
            "frente", "--id", "D-1", "--resultado", "iguala", "--hallazgos", "H-VOZ-1", "--texto", "Ya es gratis"))
        self.p("reporte")
        html = (self.carpeta / "reporte.html").read_text(encoding="utf-8")
        for palabras in ("Con evidencia", "Con evidencia en confianza baja", "Apuesta de diseño"):
            self.assertIn(palabras, html)
        self.assertNotIn("No viable", html)

    def test_las_etiquetas_largas_hacen_salto_de_linea_en_el_telefono(self):
        self.assertNotIn("white-space:nowrap", producto.ESTILO)
        self.assertIn("white-space:normal;overflow-wrap:anywhere", producto.ESTILO)


# --- #34 · Cada reapertura tiene su propio presupuesto -------------------------------------------------------------

class PresupuestoReaperturaTest(Base):
    def test_la_reapertura_tiene_la_mitad_y_avisa_si_se_pasa(self):
        self.hasta_puerta1()
        self.juzgar(1)
        self.p("decidir", "--puerta", 1, "--reciclar", "1c", "--motivo", "Quiero más evidencia de demanda")
        salida = self.p("siguiente")
        self.assertIn("Reapertura 1: el presupuesto de esta pasada es de 8 búsquedas y 5 lecturas.", salida)
        self.assertIn("cada reapertura, 8 y 5", self.p("tipo"))
        salida = self.p("fuente", "--linea", "demanda", "--url", "https://nueva.example/a", "--publicada", "2026-06",
                        "--tipo", "medido", "--peldano", 1, "--resumen", "x", "--mercados", "MX")
        self.assertIn("Fuentes de la línea demanda en esta reapertura: 1 (presupuesto de lecturas de la reapertura: 5)",
                      salida)
        salida = self.p("cerrar", "--sesion", "1c", "--busquedas", 9, "--lecturas", 3)
        self.assertIn("9 de 8 búsquedas y 3 de 5 lecturas en la reapertura 1", salida)
        self.assertIn("⚠ Esta pasada se pasó de su presupuesto", salida)
        self.assertIn("Presupuesto excedido: 1c: reapertura 1 con 9 de 8 búsquedas", self.p("estado"))
        self.aprobar("1c")
        self.cerrar("1f")  # el juez lo lee en estado.md
        self.assertIn("- **Presupuesto excedido:** 1c: reapertura 1 con 9 de 8 búsquedas",
                      (self.carpeta / "estado.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
