"""Tests de hb-launch: el revisor, las puertas 1 y 2 (el juez y su rúbrica, las decisiones del dueño o del juez), la
publicación, las formas de `siguiente --json` y los archivos que genera el script.
"""
import shlex
import subprocess
import sys
import unittest

import test_launch as base
from helpers import ENV

lanzamiento = base.lanzamiento
rubrica = base.rubrica


def setUpModule():
    base.setUpModule()


class Revisor(base.Base):
    def setUp(self):
        super().setUp()
        self.sesion0()
        self.sesion_1a(aprobar=False)

    def test_devuelta_una_vez_reabre_la_sesion_como_correccion(self):
        self.assertIn("--observaciones", self.falla("revision", "--sesion", "1a", "--resultado", "devuelta",
                                                    "--observaciones", "corta"))
        salida = self.p("revision", "--sesion", "1a", "--resultado", "devuelta", "--observaciones",
                        "Falta la búsqueda en inglés")
        self.assertIn("devuelta: el autor corrige una vez y vuelve a cerrar", salida)
        datos = self.datos()
        self.assertFalse(lanzamiento.cerrada(datos, "1a"))
        self.assertEqual(lanzamiento.estado_revision(datos, "1a"), "devuelta")
        paso = next(p for p in self.siguiente()["pasos"] if p.get("sesion") == "1a")
        self.assertEqual(paso["tipo"], "sesion")
        self.assertIn("Corrección pedida por el revisor (una sola vuelta): Falta la búsqueda en inglés",
                      paso["texto"])
        self.assertIn("no tiene una revisión pendiente (devuelta)", self.falla("revision", "--sesion", "1a",
                                                                                "--resultado", "aprobada"))
        self.p("cerrar", "--sesion", "1a")
        self.assertEqual(lanzamiento.estado_revision(self.datos(), "1a"), "pendiente")
        self.aprobar("1a")
        self.assertEqual(lanzamiento.estado_revision(self.datos(), "1a"), "aprobada")

    def test_segunda_devuelta_queda_observada_y_pasa_al_juez(self):
        for _ in range(2):
            self.p("revision", "--sesion", "1a", "--resultado", "devuelta", "--observaciones",
                   "Faltan los competidores de la búsqueda")
            if lanzamiento.estado_revision(self.datos(), "1a") == "devuelta":
                self.p("cerrar", "--sesion", "1a")
        datos = self.datos()
        self.assertEqual(lanzamiento.estado_revision(datos, "1a"), "observada")
        self.assertTrue(lanzamiento.cumplido(datos, "1a"))
        self.assertNotIn("1a", lanzamiento.revisiones_pendientes(datos))
        self.assertIn("- 1a · Ficha y visibilidad (ASO y SEO): cerrada · revisión observada", self.leer("estado.md"))
        self.sesion_1b()
        self.sesion_1c()
        self.sesion_1d()
        error = self.juicio_falla(1)
        self.assertIn("R4 «cumple» contradice las revisiones: 1a cerró con observaciones sin resolver", error)
        self.juicio(1, R4="reservas")

    def test_solo_pasan_por_el_revisor_las_sesiones_con_revision(self):
        self.assertIn("Pasan por el revisor las sesiones 1a, 1b, 1c, 2", self.falla(
            "revision", "--sesion", "0", "--resultado", "aprobada"))
        self.assertIn("no tiene una revisión pendiente (abierta)", self.falla(
            "revision", "--sesion", "1b", "--resultado", "aprobada"))
        self.assertIn("ya está cerrada", self.falla("cerrar", "--sesion", "1a"))
        self.assertIn("No existe la sesión", self.falla("cerrar", "--sesion", "9"))


class PuertaUno(base.Base):
    def setUp(self):
        super().setUp()
        self.hasta_p1()

    def test_siguiente_pide_al_juez(self):
        paso = self.siguiente()
        self.assertEqual((paso["tipo"], paso["quien"], paso["requiere_persona"]), ("juicio", "subagente", False))
        juez = paso["pasos"][0]
        self.assertEqual((juez["rol"], juez["nivel"], juez["puerta"], juez["nombre"]), ("juez", "alto", 1, "Plan"))
        self.assertEqual([c["id"] for c in juez["rubrica"]], ["R1", "R2", "R3", "R4", "P1-1", "P1-2", "P1-3", "P1-4",
                                                           "P1-5"])
        self.assertEqual(juez["subagente"], {"modelo": "opus", "esfuerzo": "high"})
        self.assertIn("juicio --puerta 1 --rubrica", juez["texto"])

    def test_rubrica_y_fundamento(self):
        self.assertIn("faltan: P1-4", self.falla("juicio", "--puerta", 1, "--rubrica",
                                                 "R1=cumple,R2=cumple,R3=cumple,R4=cumple,P1-1=cumple,P1-2=cumple,"
                                                 "P1-3=cumple", "--veredicto", "seguir", "--texto",
                                                 "Fundamento inventado del juez para esta puerta"))
        self.assertIn("no son de esta puerta: P2-1", self.falla("juicio", "--puerta", 1, "--rubrica",
                                                                 rubrica(1) + ",P2-1=cumple", "--veredicto", "seguir",
                                                                 "--texto", "Fundamento inventado del juez"))
        self.assertIn("lleva cumple, reservas o no", self.falla("juicio", "--puerta", 1, "--rubrica",
                                                               rubrica(1, R1="quizas"), "--veredicto", "seguir",
                                                               "--texto", "Fundamento inventado del juez"))
        self.assertIn("--texto lleva el fundamento", self.falla("juicio", "--puerta", 1, "--rubrica", rubrica(1),
                                                                "--veredicto", "seguir", "--texto", "Bien"))
        self.assertIn("(la que espera es la 1)", self.juicio_falla(2))
        self.assertIn("en la puerta 1 el veredicto es seguir, reciclar, pausar", self.juicio_falla(1, "iterar"))
        self.assertIn("en la puerta 1 el veredicto es", self.juicio_falla(1, "retirar", "--metricas", "M-1"))

    def test_seguir_pide_la_rubrica_sin_no_y_la_matriz_completa(self):
        self.assertIn("seguir pide la rúbrica cumplida, aunque sea con reservas: P1-2 no cumple",
                      self.juicio_falla(1, P1_2="no"))
        self.p("tienda", "--tienda", "google-play", "--privacidad", "https://example.com/p")
        self.p("declaracion", "--tienda", "google-play", "--datos", "ninguno")
        self.assertIn("V-", self.juicio_falla(1), "la ficha publicada trae una mejora que decidir (sus capturas)")
        self.decidir_visibilidad()
        self.assertIn("seguir pide la matriz completa", self.juicio_falla(1))
        self.cubrir_matriz()
        self.juicio(1)

    def test_reciclar_reglas(self):
        self.assertIn("reciclar lleva --sesion: las de esta etapa que se reabren (1a, 1b, 1c, 1d)",
                      self.juicio_falla(1, "reciclar", P1_3="reservas"))
        self.assertIn("solo se reciclan sesiones de esta etapa: 2 no",
                      self.juicio_falla(1, "reciclar", "--sesion", "2", P1_3="reservas"))
        self.assertIn("reciclar pide algún criterio con reservas o sin cumplir",
                      self.juicio_falla(1, "reciclar", "--sesion", "1b"))
        self.assertIn("--sesion va solo con reciclar", self.juicio_falla(1, "seguir", "--sesion", "1b"))
        self.assertIn("--metricas va solo con retirar", self.juicio_falla(1, "seguir", "--metricas", "M-1"))
        self.juicio(1, "reciclar", "--sesion", "1b", P1_3="reservas")
        salida = self.p("decidir", "--puerta", 1, "--juez")
        self.assertIn("· Se reabren: 1b, 1d", salida)
        datos = self.datos()
        self.assertFalse(lanzamiento.cerrada(datos, "1b"))
        self.assertFalse(lanzamiento.cerrada(datos, "1d"))
        self.assertTrue(lanzamiento.cerrada(datos, "1a"))
        self.assertEqual(datos["sesiones"]["1b"]["reaperturas"], 1)
        self.assertEqual(datos["sesiones"]["1b"]["revisiones_anteriores"][0]["estado"], "aprobada")
        self.assertFalse(any(j.get("vigente") for j in datos["juicios"]))
        paso = self.siguiente()
        self.assertEqual([p["sesion"] for p in paso["pasos"]], ["1b"])
        self.assertIn("Reapertura por el juez de la puerta 1: Fundamento inventado del juez", paso["pasos"][0]["texto"])
        # Rehechas las sesiones, la puerta espera un juicio nuevo; la 1b no se recicla dos veces
        self.p("cerrar", "--sesion", "1b")
        self.aprobar("1b")
        self.sesion_1d()
        self.assertEqual(self.siguiente()["tipo"], "juicio")
        self.assertIn("1b ya se recicló en esta puerta", self.juicio_falla(1, "reciclar", "--sesion", "1b",
                                                                          P1_3="reservas"))
        self.juicio(1, "reciclar", "--sesion", "1a", P1_3="reservas")

    def test_pausar_reglas_y_reabrir(self):
        self.assertIn("pausar es para lo que no se puede completar ahora", self.juicio_falla(1, "pausar"))
        self.juicio(1, "pausar", P1_4="no")
        self.p("decidir", "--puerta", 1, "--juez")
        paso = self.siguiente()
        self.assertEqual((paso["tipo"], paso["estado_final"], paso["requiere_persona"]), ("fin", "pausado", True))
        self.assertIn("pausado en la puerta 1", paso["motivo"])
        self.assertIn("Pausado en la puerta 1", self.p("siguiente"))
        self.assertEqual(lanzamiento.sesiones_abiertas(self.datos()), [])
        self.assertIn("Pausado", self.leer("reporte.html"))
        self.p("decidir", "--puerta", 1, "--reabrir")
        self.assertEqual(self.siguiente()["tipo"], "juicio", "una pausa se retoma con un juicio nuevo")
        self.assertIn("ninguna decisión vigente", self.falla("decidir", "--puerta", 1, "--reabrir"))

    def test_decision_del_dueno_en_el_modo_guiado(self):
        self.assertIn("Falta el juicio", self.falla("decidir", "--puerta", 1, "--juez"))
        self.assertIn("Elige una decisión", self.falla("decidir", "--puerta", 1, "--juez", "--seguir"))
        self.juicio(1)
        paso = self.siguiente()
        self.assertEqual((paso["tipo"], paso["quien"], paso["requiere_persona"], paso["donde"]),
                         ("puerta", "usuario", True, "terminal"))
        self.assertEqual(paso["pasos"][0]["veredicto"], "seguir")
        self.assertIn("decidir --puerta 1 --juez", paso["pasos"][0]["comando"])
        self.assertIn("PUERTA 1 · PLAN  →  el juez: SEGUIR", paso["pasos"][0]["texto"])
        self.assertIn("En la puerta 1 se decide", self.falla("decidir", "--puerta", 1, "--iterar"))
        self.assertIn("El juez dice seguir", self.falla("decidir", "--puerta", 1, "--reciclar", "1b"))
        self.assertIn("--reciclar lleva sesiones de esta etapa: 2 no", self.falla(
            "decidir", "--puerta", 1, "--reciclar", "2", "--motivo", "Quiero rehacerla"))
        salida = self.p("decidir", "--puerta", 1, "--reciclar", "1c", "--motivo", "El dueño quiere otro umbral")
        self.assertIn("reciclar 1c (decide el dueño, contra el juez)", salida)
        decision = self.datos()["decisiones"][-1]
        self.assertEqual((decision["por"], decision["contra_juez"], decision["motivo_decision"]),
                         ("dueño", True, "El dueño quiere otro umbral"))
        self.assertEqual([p["sesion"] for p in self.siguiente()["pasos"]], ["1c"])

    def test_reabrir_la_puerta_1_deshace_la_2(self):
        self.juicio(1)
        self.p("decidir", "--puerta", 1, "--seguir")
        self.sesion_2()
        self.juicio(2)
        self.p("decidir", "--puerta", 2, "--juez")
        self.p("decidir", "--puerta", 1, "--reabrir")
        datos = self.datos()
        self.assertIsNone(lanzamiento.decision_vigente(datos, 1))
        self.assertIsNone(lanzamiento.decision_vigente(datos, 2))
        self.assertEqual(self.siguiente()["tipo"], "puerta", "el juicio de la puerta 1 sigue vigente")


class PuertaDos(base.Base):
    """Un bloqueante que se corrige en el código: la tarea bloquea la puerta 2 hasta que hb-implement la hace."""

    def setUp(self):
        super().setUp()
        self.hasta_p2(estado_brechas="bloqueante", donde="codigo")

    def test_seguir_pide_el_checklist_completo(self):
        error = self.juicio_falla(2)
        self.assertIn("seguir pide el checklist automático completo", error)
        salida = self.falla("checklist")
        self.assertIn("✖ K1 · Sin filas bloqueantes abiertas", salida)
        self.assertIn("✖ K6 · Las tareas de código de los bloqueantes están hechas: T-1", salida)
        texto = self.leer("3-checklist.md")
        self.assertIn("- [x] K2 · Cada brecha", texto)
        self.assertIn("- [x] K5 · Los documentos legales", texto)
        self.assertIn("- [ ] (manual) M1 · Los documentos legales están publicados en https://example.com/legal", texto)
        self.assertIn("- [ ] (manual) M2 · Cuenta personal nueva de Google Play", texto)
        self.assertIn("- [ ] (manual) M4 · Las capturas siguen el guion de cada ficha", texto)
        self.assertIn("La IA no reemplaza a un abogado", texto)

    def test_pausar_hasta_que_hb_implement_haga_la_tarea(self):
        self.juicio(2, "pausar")  # con la rúbrica cumplida, pausar vale si el checklist no está completo
        self.p("decidir", "--puerta", 2, "--juez")
        paso = self.siguiente()
        self.assertEqual((paso["tipo"], paso["estado_final"]), ("fin", "pausado"))
        self.assertIn("decidir --puerta 2 --reabrir", self.p("siguiente"))
        fila = next(f["id"] for f in self.datos()["filas"].values() if f["estado"] == "bloqueante")
        self.p("tarea", "--hecha", "T-1", "--nota", "PR 7")
        self.p("cumplimiento", "--id", fila, "--estado", "cumple", "--nota", "Corregido en el código")
        self.p("checklist")
        self.p("decidir", "--puerta", 2, "--reabrir")
        self.assertEqual(self.siguiente()["tipo"], "juicio")
        self.juicio(2)
        self.p("decidir", "--puerta", 2, "--juez")
        paso = self.siguiente()
        self.assertEqual((paso["tipo"], paso["estado_final"]), ("fin", "listo-para-publicar"))

    def test_reciclar_la_sesion_2(self):
        self.juicio(2, "reciclar", "--sesion", "2", P2_3="reservas")
        self.p("decidir", "--puerta", 2, "--juez")
        self.assertFalse(lanzamiento.cerrada(self.datos(), "2"))
        self.assertTrue(lanzamiento.cerrada(self.datos(), "1d"), "reciclar la 2 no toca la etapa anterior")
        self.p("cerrar", "--sesion", "2")
        self.aprobar("2")
        self.assertIn("2 ya se recicló en esta puerta", self.juicio_falla(2, "reciclar", "--sesion", "2",
                                                                         P2_3="reservas"))


class Autonomo(base.Base):
    encargo_args = ("--modo", "autonomo", "--supuestos")

    def test_el_juez_decide_y_el_orquestador_corre_el_comando(self):
        self.hasta_p1()
        self.juicio(1)
        paso = self.siguiente()
        self.assertEqual((paso["tipo"], paso["quien"], paso["requiere_persona"]), ("decision", "orquestador", False))
        self.assertIn("Modo autónomo: las puertas las decide el juez", self.falla("decidir", "--puerta", 1,
                                                                                  "--seguir"))
        comando = paso["pasos"][0]["comando"].replace("python3 -I", shlex.quote(sys.executable) + " -I")
        self.assertTrue(comando.startswith("cd %s && " % shlex.quote(str(self.tmp))))
        resultado = subprocess.run(comando, shell=True, env=dict(ENV, HB_LAUNCH_HOY=base.HOY), capture_output=True,
                                   text=True, encoding="utf-8")
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        self.assertIn("seguir (decide el juez)", resultado.stdout)
        self.assertEqual(lanzamiento.decision_vigente(self.datos(), 1)["por"], "juez")

    def test_supuestos_y_encargo(self):
        self.detectar()
        self.assertIn("--supuestos es del modo autónomo", self.falla("encargo", "--supuestos"))
        salida = self.encargo()
        self.assertIn("· Supuesto: tiendas = google-play", salida)
        self.assertIn("· Supuesto: idiomas = en-US, es-419", salida)  # values-es y values/ (inglés)
        self.assertIn("· Supuesto: cuenta = personal", salida)
        self.assertNotIn("· Falta", salida)
        texto = self.leer("proyecto.md")
        self.assertIn("## Supuestos sin confirmar", texto)
        self.assertIn("- metricas = ninguno: sin acceso a la consola: se mide con la ficha pública", texto)
        # Lo que el dueño confirma deja de ser supuesto
        self.p("encargo", "--cuenta", "empresa")
        self.assertNotIn("cuenta", [s["clave"] for s in self.datos()["supuestos"]])
        self.assertIn("idiomas", [s["clave"] for s in self.datos()["supuestos"]])


class Encargo(base.Base):
    def test_faltas_validaciones_y_modelos(self):
        self.detectar()
        salida = self.p("encargo", "--tiendas", "google-play", "--versionar", "no")
        self.assertIn("· Falta: idiomas, paises, persona, metricas, modo, publica, cuenta", salida)
        self.assertIn("· launch no está dentro de un repo git: no hace falta ignorarla.", salida)
        self.assertIn("falta el encargo: idiomas", self.falla("cerrar", "--sesion", "0"))
        self.assertIn("--dias lleva", self.falla("encargo", "--dias", "0"))
        self.assertIn("--modelos lleva", self.falla("encargo", "--modelos", "rapido=algo"))
        self.assertIn("--comando-publicar", self.falla("encargo", "--publica", "api", "--autoriza-api", "si"))
        self.encargo("--modelos", "alto=Claude Fable 6,intermedio=gpt-x")
        datos = self.datos()
        self.assertEqual(lanzamiento.alias_subagente(datos, "alto"), "fable")
        self.assertIsNone(lanzamiento.alias_subagente(datos, "intermedio"))
        self.p("cerrar", "--sesion", "0")
        paso = self.siguiente()
        self.assertEqual(paso["pasos"][0]["modelo"], "Claude Fable 6")
        texto = self.leer("proyecto.md")
        self.assertIn("- Países: PE, MX", texto)
        self.assertIn("- Cuenta de desarrollador: personal", texto)
        self.assertIn("- Objetivo: _sin dato_", texto)

    def test_encargo_antes_de_detectar(self):
        self.encargo()
        paso = self.siguiente()
        self.assertIn("detectar", " ".join(self.p("siguiente").split()))
        self.assertEqual(paso["tipo"], "sesion")


class Publicacion(base.Base):
    def test_el_duenio_publica(self):
        self.listo()
        paso = self.siguiente()
        self.assertEqual((paso["tipo"], paso["quien"], paso["requiere_persona"], paso["estado_final"]),
                         ("fin", "usuario", True, "listo-para-publicar"))
        self.assertEqual(paso["checklist"], str(self.carpeta / "3-checklist.md"))
        self.assertIn("Publicar lo hace el dueño", paso["motivo"])
        self.assertIn("Listo para publicar", self.leer("reporte.html"))
        self.assertIn("✔ Publicada 1.5.0 en Google Play, pista cerrada (2026-11-30)", self.p(
            "publicar", "--tienda", "google-play", "--pista", "cerrada", "--version", "1.5.0", "--fecha",
            "2026-11-30"))
        self.assertIn("--fecha va como", self.falla("publicar", "--tienda", "google-play", "--pista", "cerrada",
                                                    "--fecha", "ayer"))

    def test_la_api_autorizada_publica(self):
        self.encargo_args = base.ENCARGO + ("--publica", "api", "--autoriza-api", "si", "--comando-publicar",
                                            "fastlane supply --track internal", "--pista", "interna")
        self.listo()
        paso = self.siguiente()
        self.assertEqual((paso["tipo"], paso["quien"], paso["requiere_persona"]), ("publicacion", "orquestador", False))
        publicacion = paso["pasos"][0]
        self.assertEqual((publicacion["comando"], publicacion["pista"]), ("fastlane supply --track internal",
                                                                         "interna"))
        self.assertIn("publicar --tienda <tienda> --pista interna --por api", publicacion["registrar"])
        self.p("publicar", "--tienda", "google-play", "--pista", "interna", "--por", "api")
        self.assertEqual(self.siguiente()["tipo"], "espera")

    def test_la_api_sin_autorizacion_no_publica(self):
        self.encargo_args = base.ENCARGO + ("--publica", "api", "--comando-publicar", "fastlane supply")
        self.listo()
        paso = self.siguiente()
        self.assertEqual((paso["tipo"], paso["estado_final"]), ("fin", "listo-para-publicar"))


class ArchivosGenerados(base.Base):
    def test_siguiente_en_paralelo_y_revisiones(self):
        self.sesion0()
        paso = self.siguiente()
        self.assertEqual((paso["tipo"], paso["en_paralelo"], paso["requiere_persona"]), ("sesion", True, False))
        self.assertEqual([p["sesion"] for p in paso["pasos"]], ["1a", "1b", "1c"])
        cumplimiento = paso["pasos"][1]
        self.assertEqual((cumplimiento["roles"], cumplimiento["referencia"]), (["legal", "lider-tecnico"],
                                                                               "references/cumplimiento.md"))
        self.assertEqual(paso["pasos"][2]["subagente"], {"modelo": "sonnet", "esfuerzo": "medium"})
        self.assertEqual(paso["orquestador"], {"modelo": "Haiku 5.5", "esfuerzo": "bajo"})
        self.assertEqual((paso["punto"], paso["modo"], paso["titulo"]), ("primer-lanzamiento", "guiado", "Cartelera"))
        self.assertTrue(paso["avisos"])
        self.sesion_1a(aprobar=False)
        paso = self.siguiente()
        revision = [p for p in paso["pasos"] if p["tipo"] == "revision"]
        self.assertEqual([(p["sesion"], p["rol"], p["nivel"]) for p in revision], [("1a", "revisor", "intermedio")])
        self.assertIn("revision --sesion 1a --resultado aprobada", revision[0]["texto"])
        self.assertIn("Siguiente paso: sesiones 1b, 1c y revisión de 1a.", self.p("siguiente"))

    def test_estado_reporte_y_sin_restos(self):
        self.sesion0()
        texto = self.p("estado")
        self.assertIn("# Estado · Cartelera", texto)
        self.assertIn("- Punto de partida: Primer lanzamiento · modo guiado", texto)
        self.assertIn("- Matriz: 0 cumple, 0 riesgo, 0 bloqueante, 0 no aplica · brechas abiertas sin fila: 4 · "
                      "tareas abiertas: 0", texto)
        for linea in ("- 0 · Encargo: cerrada", "- 1a · Ficha y visibilidad (ASO y SEO): abierta", "- 1d · Plan priorizado: esperando",
                      "- Puerta 1 · Plan: pendiente", "- 2 · Entregables: esperando", "## Siguiente paso"):
            self.assertIn(linea, texto)
        self.assertIn("sigue hb-launch con %s" % (self.carpeta / "estado.md"), texto)
        self.assertFalse((self.carpeta / "3-checklist.md").exists(), "el checklist aparece con la sesión 2")
        self.assertFalse((self.carpeta / "tareas.md").exists())
        self.assertIn("✔ Reporte:", self.p("reporte"))
        html = self.leer("reporte.html")
        self.assertTrue(html.startswith("<!doctype html>"))
        for parte in ("<title>Cartelera · lanzamiento</title>", "Cumplimiento", "Brechas entre el código",
                      "Tareas para hb-implement", "Glosario", "Google AdMob"):
            self.assertIn(parte, html)
        self.assertNotIn("<script", html)
        self.assertEqual(sorted(p.name for p in self.carpeta.iterdir() if p.name.startswith(".") or ".tmp" in p.name),
                         [], "ni el candado ni archivos temporales")

    def test_checklist_y_tareas_con_la_sesion_2(self):
        self.listo()
        self.assertTrue((self.carpeta / "3-checklist.md").is_file())
        self.assertFalse((self.carpeta / "tareas.md").exists(), "sin tareas de código")
        self.assertIn("✔ K1", self.p("checklist"))
        texto = self.leer("estado.md")
        self.assertIn("- Puerta 2 · Listo para publicar: seguir (decide juez)", texto)
        self.assertIn("- 2 · Entregables: cerrada · revisión aprobada", texto)


if __name__ == "__main__":
    unittest.main()
