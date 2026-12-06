"""Tests de hb-launch 0.2.0: aplicar las tareas de código con hb-implement (`encargo --aplicar tareas`) y verificarlas
con una detección nueva (`tarea --hecha`, `tarea --no-aplicada`).

Usa la cartelera de cine con anuncios de tests/fixtures/hb-launch-0.1.0/ y el monorepo de tests/fixtures/hb-launch-0.2.0/.
"""
import shutil
import unittest

import test_launch as base
import test_launch_visibilidad as vis

lanzamiento = base.lanzamiento


def setUpModule():
    base.setUpModule()


def pasos_de(paso, tipo):
    return [p for p in paso.get("pasos", []) if p["tipo"] == tipo]


class Aplicar(base.Base):
    """Con --aplicar tareas, después de la puerta 1 el orquestador manda cada tarea a hb-implement."""

    def preparar(self):
        """Una tarea media (la reseña dentro de la app, V-…) y una bloqueante (la brecha de la 1b) con su plan."""
        self.sesion0("--aplicar", "tareas")
        self.resenas = self.datos()["visibilidad"]["app:sin-resenas"]["id"]
        self.p("visibilidad", "--id", self.resenas, "--tarea")
        self.investigar(estado_brechas="bloqueante", donde="codigo")
        self.sesion_1d()
        tareas = self.datos()["tareas"]
        self.assertEqual((tareas["T-1"]["urgencia"], tareas["T-1"]["bloquea"]), ("media", False))
        self.assertEqual((tareas["T-2"]["urgencia"], tareas["T-2"]["bloquea"]), ("alta", True))

    def test_nada_antes_de_la_puerta_1(self):
        self.preparar()
        self.assertIsNone(lanzamiento.tarea_para_aplicar(self.datos()))
        paso = self.siguiente()
        self.assertEqual(paso["tipo"], "juicio")
        self.assertNotIn("hb-implement", self.p("siguiente"))

    def test_despues_de_la_puerta_1_va_en_paralelo_con_la_sesion_2(self):
        self.preparar()
        self.juicio(1)
        self.p("decidir", "--puerta", 1, "--juez")
        self.assertEqual(lanzamiento.tarea_para_aplicar(self.datos())["id"], "T-2", "la que bloquea va primero")
        paso = self.siguiente()
        self.assertEqual(paso["tipo"], "sesion")
        self.assertTrue(paso["en_paralelo"])
        self.assertEqual([p.get("sesion") for p in pasos_de(paso, "sesion")], ["2"])
        aplicar = pasos_de(paso, "implementacion")
        self.assertEqual(len(aplicar), 1)
        aplicar = aplicar[0]
        self.assertEqual((aplicar["tarea"], aplicar["rol"], aplicar["nivel"], aplicar["requiere_persona"],
                          aplicar["nombre"]), ("T-2", "lider-tecnico", "alto", False, "Aplicar T-2 con hb-implement"))
        texto = aplicar["texto"]
        self.assertTrue(texto.startswith("Usa hb-implement: implementa T-2 de %s" % (self.carpeta / "tareas.md")),
                        texto)
        tarea = self.datos()["tareas"]["T-2"]
        self.assertIn("«%s»; motivo: %s" % (tarea["texto"], tarea["motivo"]), texto)
        self.assertIn("Proyecto: %s." % self.proyecto, texto)
        self.assertIn("no hagas commit ni push", texto)
        self.assertIn("tarea --hecha T-2 --nota", texto)
        self.assertIn("tarea --no-aplicada T-2 --nota", texto)
        guiado = self.p("siguiente")
        self.assertIn("── Sesión 2 · ", guiado)
        self.assertIn("── Aplicar T-2 con hb-implement (líder técnico, modelo ", guiado)

    def test_sola_cuando_no_hay_sesiones_y_en_orden(self):
        self.preparar()
        self.juicio(1)
        self.p("decidir", "--puerta", 1, "--juez")
        self.sesion_2()
        paso = self.siguiente()
        self.assertEqual((paso["tipo"], paso["quien"], paso["requiere_persona"], paso["en_paralelo"]),
                         ("implementacion", "subagente", False, False))
        self.assertIn("hb-implement", paso["motivo"])
        self.assertEqual([p["tarea"] for p in paso["pasos"]], ["T-2"])
        guiado = self.p("siguiente")
        self.assertIn("Siguiente paso: aplicar T-2 con hb-implement (líder técnico, modelo ", guiado)
        self.assertIn("Usa hb-implement: implementa T-2", guiado)
        # hb-implement la hizo, pero el código de la cartelera no cambió: la detección todavía ve sus brechas
        salida = self.p("tarea", "--hecha", "T-2", "--nota", "PR 4")
        self.assertIn("✔ T-2 hecha", salida)
        self.assertIn("⚠ La detección todavía ve B-", salida)
        verificacion = self.datos()["tareas"]["T-2"]["verificacion"]
        self.assertTrue(verificacion["quedan"])
        self.assertTrue(all(q.startswith("B-") for q in verificacion["quedan"]))
        # Sigue la media
        self.assertEqual(self.siguiente()["pasos"][0]["tarea"], "T-1")
        self.assertIn("--no-aplicada lleva --nota", self.falla("tarea", "--no-aplicada", "T-1"))
        self.assertIn("--no-aplicada lleva --nota", self.falla("tarea", "--no-aplicada", "T-1", "--nota", "no"))
        self.assertIn("No existe la tarea T-9", self.falla("tarea", "--no-aplicada", "T-9", "--nota",
                                                           "Falta una decisión del dueño"))
        salida = self.p("tarea", "--no-aplicada", "t-1", "--nota", "Falta decidir el momento de la reseña")
        self.assertIn("T-1 queda sin aplicar: Falta decidir el momento de la reseña", salida)
        tarea = self.datos()["tareas"]["T-1"]
        self.assertEqual(tarea["no_aplicada"], "Falta decidir el momento de la reseña")
        self.assertNotIn("hecha", tarea)
        self.assertIsNone(lanzamiento.tarea_para_aplicar(self.datos()))
        self.assertEqual(self.siguiente()["tipo"], "juicio", "sin tareas para aplicar, sigue el juez de la puerta 2")
        # Hacerla después (a mano) la saca de las no aplicadas
        self.p("tarea", "--hecha", "T-1", "--nota", "La hizo el dueño")
        self.assertNotIn("no_aplicada", self.datos()["tareas"]["T-1"])

    def test_las_urgentes_antes_que_las_demas(self):
        self.sesion0("--aplicar", "tareas", "--punto", "medicion")  # sin la puerta 1: se mide y se aplica
        self.p("tarea", "--texto", "Cambio menor", "--motivo", "Una mejora baja", "--urgencia", "baja")
        self.p("tarea", "--texto", "Cambio urgente", "--motivo", "Un riesgo alto", "--urgencia", "alta")
        self.p("tarea", "--texto", "Cambio medio", "--motivo", "Un riesgo medio", "--urgencia", "media")
        orden = []
        while lanzamiento.tarea_para_aplicar(self.datos()):
            ident = lanzamiento.tarea_para_aplicar(self.datos())["id"]
            orden.append(ident)
            self.p("tarea", "--hecha", ident, "--nota", "Hecho")
        self.assertEqual(orden, ["T-2", "T-3", "T-1"])


class AplicarNo(base.Base):
    """Sin --aplicar tareas, hb-launch solo propone: nunca manda tareas a hb-implement."""

    def test_sin_autorizacion_no_se_aplica(self):
        self.sesion0()
        self.assertNotIn("aplicar", self.datos()["encargo"])
        resenas = self.datos()["visibilidad"]["app:sin-resenas"]["id"]
        self.p("visibilidad", "--id", resenas, "--tarea")
        self.investigar(estado_brechas="bloqueante", donde="codigo")
        self.sesion_1d()
        self.juicio(1)
        self.p("decidir", "--puerta", 1, "--juez")
        self.assertIsNone(lanzamiento.tarea_para_aplicar(self.datos()))
        self.assertFalse(pasos_de(self.siguiente(), "implementacion"))
        self.p("encargo", "--aplicar", "no")
        self.assertIsNone(lanzamiento.tarea_para_aplicar(self.datos()))
        self.assertIn("- Aplicar las tareas con hb-implement: no", self.leer("proyecto.md"))
        self.p("encargo", "--aplicar", "tareas")
        self.assertEqual(lanzamiento.tarea_para_aplicar(self.datos())["id"], "T-2")
        self.assertIn("invalid choice", self.falla("encargo", "--aplicar", "todo"))


class AplicarAutonomo(base.Base):
    """El modo autónomo no autoriza aplicar: lo deja como supuesto «no»."""

    encargo_args = ("--modo", "autonomo", "--supuestos")

    def test_supuesto_aplicar_no(self):
        salida = self.sesion0()
        datos = self.datos()
        self.assertEqual(datos["encargo"]["aplicar"], "no")
        supuesto = next(s for s in datos["supuestos"] if s["clave"] == "aplicar")
        self.assertIn("encargo --aplicar tareas", supuesto["motivo"])
        self.assertIn("Sesión 0", salida)
        # El dueño lo confirma después: deja de ser supuesto
        self.p("encargo", "--aplicar", "tareas")
        self.assertFalse([s for s in self.datos()["supuestos"] if s["clave"] == "aplicar"])


class TareaVerificada(vis.Base2):
    """`tarea --hecha` vuelve a detectar y comprueba que la mejora ya no aparece."""

    encargo_args = vis.RegistroVisibilidad.encargo_args

    def test_verificada_y_todavia_abierta(self):
        self.detectar()
        self.encargo("--aplicar", "tareas")
        enlaces = self.ident("android:enlaces-sin-verificar")
        self.p("visibilidad", "--id", enlaces, "--tarea")
        manifiesto = self.proyecto / "android" / "app" / "src" / "main" / "AndroidManifest.xml"
        manifiesto.write_text(manifiesto.read_text(encoding="utf-8").replace(
            "<intent-filter>\n                <action android:name=\"android.intent.action.VIEW\"",
            "<intent-filter android:autoVerify=\"true\">\n                <action android:name=\"android.intent.action."
            "VIEW\""), encoding="utf-8")
        salida = self.p("tarea", "--hecha", "T-1", "--nota", "autoVerify en el intent-filter")
        self.assertIn("✔ Verificada: la detección ya no ve lo que pidió la tarea.", salida)
        datos = self.datos()
        self.assertEqual(datos["tareas"]["T-1"]["verificacion"]["quedan"], [])
        self.assertFalse(self.mejora("android:enlaces-sin-verificar")["abierta"])
        # La detección nueva ya ve lo que sigue: la web no publica assetlinks.json
        assetlinks = self.ident("web:sin-assetlinks")
        self.p("visibilidad", "--id", assetlinks, "--tarea")
        salida = self.p("tarea", "--hecha", "T-2", "--nota", "Sin cambios todavía")
        self.assertIn("⚠ La detección todavía ve %s: revisa el cambio o explica en la nota por qué queda así." %
                      assetlinks, salida)
        self.assertEqual(self.datos()["tareas"]["T-2"]["verificacion"]["quedan"], [assetlinks])

    def test_sin_proyecto_no_verifica(self):
        self.detectar()
        self.encargo()
        self.p("tarea", "--texto", "Un cambio", "--motivo", "Una mejora inventada")
        shutil.rmtree(str(self.proyecto))
        salida = self.p("tarea", "--hecha", "T-1", "--nota", "Hecho")
        self.assertIn("✔ T-1 hecha", salida)
        self.assertNotIn("Verificada", salida)
        self.assertNotIn("verificacion", self.datos()["tareas"]["T-1"])


if __name__ == "__main__":
    unittest.main()
