"""Tests de hb-design (skills/hb-design/scripts/diseno.py): las reaperturas y los textos de `siguiente`.

Toda sesión reabierta por un reciclaje recibe el texto del juez (también la que depende de la reciclada); la 5 sabe
qué tareas se aplicaron desde la puerta; «Vuelve a integrar» dice qué tokens cambiaron; los supuestos después del
brief, las revisiones de antes del reciclaje, las decisiones y el contexto acotado del juez. Usa el proyecto inventado
de test_design_flujo, en carpetas temporales.
"""
import json
import os
import unittest

from test_design_flujo import Base, HOY, RUBRICA_2, diseno, ejecutar

TEXTO_RECICLAR = ("A1 con reservas: el radio de las tarjetas queda chico; la 2 lo sube y la 3 pide la ventana de "
                  "600 dp en el carrito.")


def setUpModule():
    os.environ["HB_DESIGN_HOY"] = HOY


class ReaperturaTest(Base):
    def reciclar(self, sesion, texto=TEXTO_RECICLAR):
        self.correr("juicio", "--puerta", "2", "--rubrica", RUBRICA_2.replace("A1=cumple", "A1=reservas"),
                    "--veredicto", "reciclar", "--sesion", sesion, "--texto", texto)
        return self.correr("decidir", "--puerta", "2", "--juez")

    def subir_un_radio(self):
        ruta = self.carpeta / "tokens" / "base.tokens.json"
        documento = json.loads(ruta.read_text(encoding="utf-8"))
        nombre = next(k for k in documento["radius"] if not k.startswith("$"))
        valor = documento["radius"][nombre]["$value"]
        valor["value"] = valor["value"] + 1
        ruta.write_text(json.dumps(documento, ensure_ascii=False), encoding="utf-8")
        return "radius.%s" % nombre

    def texto_de(self, sesion):
        paso = self.siguiente("sesion")
        return next(p["texto"] for p in paso["pasos"] if p.get("sesion") == sesion and p["tipo"] == "sesion")

    # REC-1, REC-2, REC-3 y T8-1
    def test_reciclar_la_2_llega_a_la_3_y_a_la_5_con_el_texto_del_juez(self):
        self.hasta_puerta_2()
        self.reciclar("2")
        texto = self.texto_de("2")
        self.assertIn(TEXTO_RECICLAR, texto)
        self.assertNotIn("Parte de la dirección elegida", texto)
        self.assertLess(texto.index("Reapertura:"), texto.index("Las reglas de tu sesión siguen valiendo"))
        token = self.subir_un_radio()
        self.correr("tokens", "--traducir", "css")
        salida = self.correr("cerrar", "--sesion", "2")
        tarea = self.datos()["tareas"]["T-4"]
        self.assertTrue(tarea["texto"].startswith("Vuelve a integrar los tokens: la sesión 2 se reabrió después de "
                                                  "T-1 y 1 token cambió: %s (claro " % token), tarea["texto"])
        self.assertNotIn("conecta el tema claro y el oscuro (el del sistema)", tarea["texto"])
        self.assertIn("· T-4: Vuelve a integrar", salida)
        self.correr("revision", "--sesion", "2", "--resultado", "aprobada")
        texto = self.texto_de("3")
        self.assertIn("recicló la 2 y esta depende de ella", texto)
        self.assertIn(TEXTO_RECICLAR, texto)
        self.assertIn("actualiza lo que cambió en la 2 (tokens/ y `diseno.py listar tokens`)", texto)
        self.assertIn("no se puede cumplir, no lo fuerces", texto)
        self.correr("cerrar", "--sesion", "3")
        self.correr("revision", "--sesion", "3", "--resultado", "aprobada")
        self.assertEqual(self.siguiente("tareas")["pasos"][0]["tareas"], ["T-4"])
        self.correr("tarea", "--hecha", "T-4", "--nota", "Tokens copiados otra vez")
        texto = self.texto_de("5")
        self.assertIn(TEXTO_RECICLAR, texto)
        self.assertIn("Lo que cambió es el código: desde la puerta se aplicaron T-4", texto)
        self.assertNotIn("actualiza lo que cambió en la 2", texto)
        self.assertIn("Tu auditoría ya existe", texto)

    # S3b-2, S3c-2 y A5c-4
    def test_la_3_reciclada_resuelve_sus_hallazgos_de_especificacion(self):
        self.hasta_puerta_2_sin_cerrar()
        self.correr("hallazgo", "--sesion-afectada", "3", "--severidad", "2", "--pantalla", "carrito", "--texto",
                    "La especificación del carrito no define la ventana ancha", "--correccion",
                    "Agregar la versión de 600 dp a screens/carrito.md")
        self.correr("tarea", "--texto", "Separar el total del botón en el carrito", "--pantalla", "carrito")
        salida = self.correr("cerrar", "--sesion", "5")
        self.assertIn("· Tareas de la auditoría por aplicar ahora: T-4", salida)
        self.assertIn("· Hallazgos de la especificación abiertos (decide el juez si recicla): A-2 (afecta a la 3)",
                      salida)
        self.correr("tarea", "--hecha", "T-4", "--nota", "Total separado del botón")
        self.correr("cerrar", "--sesion", "5")  # la reverificación
        self.reciclar("3")
        texto = self.texto_de("3")
        self.assertIn("Reapertura: el juez de la puerta 2 recicló la 3. ", texto)
        self.assertIn("A-2 (La especificación del carrito no define la ventana ancha)", texto)
        self.assertIn("`diseno.py hallazgo --id A-… --resuelto \"<qué cambiaste>\"`", texto)
        self.assertIn("crea su tarea", texto)

    def hasta_puerta_2_sin_cerrar(self):
        self.etapa_0()
        self.etapa_1()
        self.puerta_1()
        self.etapa_2()
        self.etapa_3()
        self.etapa_4()
        self.etapa_5(cerrar=False)

    # S2b-2, S3c-1 y R2-2
    def test_revisiones_de_antes_del_reciclaje_y_decisiones(self):
        self.etapa_0()
        self.etapa_1()
        self.puerta_1()
        self.etapa_2()
        self.etapa_3(aprobar=False)
        self.correr("revision", "--sesion", "3", "--resultado", "aprobada", "--observaciones",
                    "1) El carrito no dice qué pasa sin conexión.")
        self.etapa_4()
        self.etapa_5()
        self.reciclar("3")
        _, salida, _ = ejecutar("listar", "revisiones", "--sesion", "3", "--carpeta", self.carpeta)
        self.assertIn("· antes de la reapertura 1:", salida)
        self.assertIn("aprobada: 1) El carrito no dice qué pasa sin conexión.", salida)
        _, salida, _ = ejecutar("listar", "decisiones", "--carpeta", self.carpeta)
        self.assertIn("Puerta 1 · ", salida)
        self.assertIn("elegir a (decide el juez)", salida)
        self.assertIn("Puerta 2 · ", salida)
        self.assertIn("reciclar 3", salida)
        self.assertIn("Lo que dijo el juez: %s" % TEXTO_RECICLAR, salida)
        self.assertNotIn("ya no vigente", salida.split("Puerta 2")[1])
        self.assertIn("`diseno.py listar decisiones`", diseno.texto_revision(self.carpeta, diseno.cargar(self.carpeta),
                                                                             "3"))


class TextosTest(Base):
    # ORQ-1
    def test_siguiente_con_el_modo_antes_del_brief(self):
        paso = self.siguiente("sesion")
        self.assertTrue(paso["requiere_persona"])
        self.assertIsNone(paso["modo"])
        codigo, salida, _ = ejecutar("siguiente", "--json", "--modo", "autonomo", "--carpeta", self.carpeta)
        paso = json.loads(salida)
        self.assertEqual((codigo, paso["requiere_persona"], paso["modo"]), (0, False, "autonomo"))
        self.assertFalse(paso["pasos"][0]["requiere_persona"])
        self.assertTrue(paso["pasos"][0]["texto"].startswith("Usa hb-design en modo autónomo, sin preguntas"))
        self.assertFalse(self.carpeta.exists())
        self.correr("detectar", "--proyecto", self.proyecto)
        self.assertTrue(self.siguiente("sesion")["requiere_persona"])
        codigo, salida, _ = ejecutar("siguiente", "--json", "--modo", "autonomo", "--carpeta", self.carpeta)
        paso = json.loads(salida)
        self.assertFalse(paso["requiere_persona"])
        self.assertIn("brief --modo autonomo --supuestos", paso["pasos"][0]["texto"])
        self.assertIsNone(self.datos()["brief"].get("modo"))  # no se guarda: lo registra brief

    # S0-1
    def test_brief_sin_modo_no_repite_la_opcion(self):
        self.correr("detectar", "--proyecto", self.proyecto)
        salida = self.correr("brief", "--producto", "Pedidos de verduras a productores del barrio")
        self.assertNotIn("--modo guiado --modo", salida)
        self.assertIn("brief --modo guiado --publico \"…\" --tono \"…\"", salida)

    # R3-1
    def test_supuesto_despues_del_brief(self):
        self.etapa_0()
        salida = self.correr("supuesto", "--clave", "Ancho tablet", "--valor", "600 dp", "--motivo",
                             "El brief no dice el ancho de la tablet")
        self.assertIn("✔ Supuesto ancho-tablet = 600 dp (sesión 1)", salida)
        self.correr("supuesto", "--clave", "ancho-tablet", "--valor", "640 dp", "--motivo",
                    "La pantalla más chica de la tablet de la prueba")
        self.assertIn("reemplaza", self.correr("supuesto", "--clave", "ancho-tablet", "--valor", "600 dp",
                                                "--motivo", "Vuelve a la ventana compacta"))
        self.assertIn("es del brief", self.correr("supuesto", "--clave", "tono", "--valor", "x", "--motivo",
                                                  "Un motivo largo de verdad", codigo=1))
        self.assertIn("--motivo", self.correr("supuesto", "--clave", "otro", "--valor", "x", "--motivo", "corto",
                                              codigo=1))
        _, salida, _ = ejecutar("listar", "supuestos", "--carpeta", self.carpeta)
        self.assertEqual(salida.count("ancho-tablet = "), 1)
        self.assertIn("ancho-tablet = 600 dp: Vuelve a la ventana compacta (sesión 1)", salida)
        _, salida, _ = ejecutar("listar", "juez", "--puerta", "1", "--carpeta", self.carpeta)
        self.assertIn("Supuesto de la sesión 1: ancho-tablet = 600 dp", salida)
        self.assertIn("ancho-tablet", (self.carpeta / "proyecto.md").read_text(encoding="utf-8"))
        self.assertIn("diseno.py supuesto --clave", self.siguiente("sesion")["pasos"][0]["texto"])

    # S3-1 y S3-2
    def test_tareas_del_duenio_aparte_y_estado_corto(self):
        self.etapa_0()
        self.etapa_1()
        self.puerta_1()
        self.etapa_2()
        self.correr("tarea", "--texto", "Fotos reales de los productores para el inicio", "--duenio")
        _, salida, _ = ejecutar("listar", "tareas", "--carpeta", self.carpeta)
        self.assertIn("Para el dueño (no van a hb-implement ni bloquean):", salida)
        linea = next(l for l in salida.splitlines() if "Fotos reales" in l)
        self.assertIn("· para el dueño ·", linea)
        self.assertLess(salida.index("T-1 ·"), salida.index("Para el dueño"))
        estado = self.correr("estado")
        self.assertIn("- Tareas: 1 por aplicar · 1 para el dueño · ", estado)
        self.assertNotIn("Usa hb-design", estado)
        self.assertIn("Siguiente paso: sesión 3. (el texto de cada paso: `diseno.py siguiente`)", estado)
        self.assertIn("Usa hb-design", (self.carpeta / "estado.md").read_text(encoding="utf-8"))

    # P2b-1
    def test_listar_juez_acotado_con_detalle(self):
        self.etapa_0()
        self.etapa_1()
        self.puerta_1()
        self.etapa_2()
        largo = "Construir el carrito con sus estados " + "y una explicación que no termina " * 20
        self.correr("tarea", "--texto", largo, "--pantalla", "carrito")
        contexto = diseno.contexto_juez(self.carpeta, diseno.cargar(self.carpeta), 2)
        corto = self.imprimir(contexto)
        self.assertIn("--detalle", corto.splitlines()[0])
        self.assertNotIn(largo.strip(), corto)
        self.assertIn("Construir el carrito con sus estados y una", corto)
        self.assertIn(largo.strip(), self.imprimir(contexto, detalle=True))
        codigo, salida, _ = ejecutar("listar", "juez", "--puerta", "2", "--detalle", "--carpeta", self.carpeta)
        self.assertEqual(codigo, 0)
        self.assertIn(largo.strip(), salida)

    def imprimir(self, contexto, detalle=False):
        import contextlib
        import io
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            diseno.imprimir_contexto_juez(contexto, detalle=detalle)
        return salida.getvalue()

    # ORQ-2
    def test_notas_de_la_3_solo_en_las_tareas_de_la_especificacion(self):
        nota = "Alinear los textos del carrito"
        self.etapa_0()
        real = diseno.cargar(self.carpeta)
        real["sesiones"]["3"] = {"revision": {"estado": "aprobada", "rondas": [
            {"resultado": "aprobada", "observaciones": "1) %s." % nota}]}}
        integracion = {"id": "T-1", "texto": "Integra los tokens", "integracion": True, "sesion": "2"}
        pantalla = {"id": "T-2", "texto": "El carrito", "pantalla": "carrito", "sesion": "3"}
        auditoria = {"id": "T-3", "texto": "Separar el total", "pantalla": "carrito", "sesion": "5"}
        self.assertNotIn(nota, diseno.texto_aplicar(self.carpeta, real, integracion))
        self.assertNotIn(nota, diseno.texto_aplicar(self.carpeta, real, auditoria))
        texto = diseno.texto_aplicar(self.carpeta, real, pantalla)
        self.assertIn("Contexto, no encargo", texto)
        self.assertIn(nota, texto)
        self.assertIn("la 4 no edita", texto)


class CambiosDeTokensTest(unittest.TestCase):
    def test_comparar_dos_integraciones(self):
        antes = {"light": {"color.text": "#111111", "radius.sm": "4px", "viejo": "1"},
                 "dark": {"color.text": "#eeeeee", "radius.sm": "4px", "viejo": "1"}}
        despues = {"light": {"color.text": "#111111", "radius.sm": "6px", "nuevo": "2"},
                   "dark": {"color.text": "#ffffff", "radius.sm": "6px", "nuevo": "2"}}
        self.assertEqual(diseno.cambios_de_tokens(antes, despues), [
            "color.text (oscuro #eeeeee → #ffffff)", "+nuevo", "radius.sm (claro 4px → 6px, oscuro 4px → 6px)",
            "−viejo"])
        self.assertEqual(diseno.cambios_de_tokens(antes, antes), [])


if __name__ == "__main__":
    unittest.main()
