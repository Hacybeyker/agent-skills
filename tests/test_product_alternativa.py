"""Tests de las mejoras #60 y #62 de hb-product: la fila del chat orquestador (`consumo --chat`), que el mismo chat
actualiza en cada parada sin contar dos veces su /cost acumulado (#60), y las fricciones menores de #62: el presupuesto
de las sesiones de diseño, el mensaje del resumen demasiado largo, el estado de cada pasada en el aviso de presupuesto
excedido y las opciones de `confianza` en las referencias.

Los datos son inventados: la misma app de turnos de riego de test_product.py.
"""
import json
import os
import unittest

import test_product as base

HOY = base.HOY
producto = base.producto


def setUpModule():
    os.environ["HB_PRODUCT_HOY"] = HOY
    for variable in ("CLAUDECODE", "AI_AGENT", "NO_COLOR"):
        os.environ.pop(variable, None)


class Base(base.Base):
    def json(self):
        return json.loads(self.p("siguiente", "--json").strip().splitlines()[-1])


# --- #60 · La fila del chat orquestador -------------------------------------------------------------------------------

class ChatOrquestadorTest(Base):
    def orquestador(self, *args):
        return [f for f in self.datos()["consumo"] if f["sesion"] == "orquestador"]

    def test_el_mismo_chat_actualiza_su_fila_aunque_no_comparta_sesiones(self):
        self.hasta_puerta1()
        datos = self.json()
        self.assertEqual((datos["costo"]["chat"], datos["costo"]["chat_nuevo"]), ("orq-1", "orq-1"))
        self.assertIn("--costo '<USD que muestra /cost>' --chat orq-1", datos["costo"]["comando_orquestador"])
        self.p("consumo", "--sesion", "orquestador", "--incluye", "0,1a,1b,1c,1d,1e,1h,1f", "--costo", "3.00",
               "--chat", "orq-1")
        datos = self.json()
        self.assertEqual((datos["costo"]["chat"], datos["costo"]["chat_nuevo"]), ("orq-1", "orq-2"))
        self.assertIn("si este chat no anotó antes, usa --chat orq-2", datos["costo"]["recordatorio"])
        # la parada siguiente del mismo chat: otras sesiones, el /cost acumulado
        salida = self.p("consumo", "--sesion", "orquestador", "--incluye", "2a", "--costo", "4.50", "--chat", "orq-1")
        self.assertIn("total anotado: 4,50 USD", salida)
        filas = self.orquestador()
        self.assertEqual(len(filas), 1)
        self.assertEqual((filas[0]["chat"], filas[0]["costo"], filas[0]["incluye"][-1]), ("orq-1", 4.5, "2a"))
        self.assertIn("orquestador (orq-1)", self.p("consumo"))

    def test_otro_chat_va_en_otra_fila(self):
        self.hasta_puerta1()
        self.p("consumo", "--sesion", "orquestador", "--incluye", "0,1a", "--costo", "3.00", "--chat", "orq-1")
        self.p("consumo", "--sesion", "orquestador", "--incluye", "1b", "--costo", "1.00", "--chat", "orq-2")
        self.assertEqual([(f["chat"], f["costo"]) for f in self.orquestador()], [("orq-1", 3.0), ("orq-2", 1.0)])
        self.assertIn("Total: 4 USD", self.p("consumo"))
        self.assertEqual(self.json()["costo"]["chat"], "orq-2")  # el último que anotó

    def test_una_fila_anotada_sin_chat_es_orq_1_y_se_actualiza(self):
        self.hasta_puerta1()
        self.p("consumo", "--sesion", "orquestador", "--incluye", "0,1a", "--costo", "3.00")
        datos = self.datos()
        for fila in datos["consumo"]:
            fila.pop("chat", None)  # como la anotó una versión anterior
        (self.carpeta / "producto.json").write_text(json.dumps(datos), encoding="utf-8")
        self.assertIn("--chat orq-1", self.json()["costo"]["comando_orquestador"])
        self.p("consumo", "--sesion", "orquestador", "--incluye", "1b", "--costo", "4.50", "--chat", "orq-1")
        filas = self.orquestador()
        self.assertEqual([(f["chat"], f["costo"], f["incluye"]) for f in filas], [("orq-1", 4.5, ["0", "1a", "1b"])])

    def test_sin_chat_cada_fila_nueva_queda_con_el_suyo(self):
        self.hasta_puerta1()
        self.p("consumo", "--sesion", "orquestador", "--incluye", "0", "--costo", "1")
        self.p("consumo", "--sesion", "orquestador", "--incluye", "1a", "--costo", "2")  # otro chat (como antes)
        self.assertEqual([f["chat"] for f in self.orquestador()], ["orq-1", "orq-2"])

    def test_chat_solo_va_con_el_orquestador_y_sin_espacios(self):
        self.hasta_puerta1()
        self.assertIn("--chat va con --sesion orquestador", self.falla("consumo", "--sesion", "1a", "--costo", "1",
                                                                       "--chat", "orq-1"))
        self.assertIn("--chat es un nombre corto", self.falla("consumo", "--sesion", "orquestador", "--costo", "1",
                                                              "--chat", "mi chat"))

    def test_la_regla_esta_en_la_referencia_y_en_el_prompt(self):
        for nombre in ("orquestacion.md", "prompts.md", "modelos.md"):
            texto = (base.SKILL / "references" / nombre).read_text(encoding="utf-8")
            self.assertIn("--chat", texto, nombre)
        texto = (base.SKILL / "references" / "orquestacion.md").read_text(encoding="utf-8")
        self.assertIn("Cada chat anota siempre con el mismo `--chat`", texto)
        self.assertIn("costo.chat_nuevo", texto)


# --- #62 · Fricciones menores -----------------------------------------------------------------------------------------

class FriccionesTest(Base):
    def test_las_sesiones_de_diseno_anotan_su_presupuesto_y_el_estado_avisa(self):
        self.hasta_puerta1()
        self.juzgar(1)
        self.p("decidir", "--puerta", 1, "--seguir")
        self.p("diferenciador", "--origen", "queja", "--texto", "Pago único en vez de suscripción", "--hallazgos",
               "H-VOZ-1", "--se-ve", "ficha", "--copiable", "media", "--motivo", "Les cuesta el ingreso recurrente",
               "--semanas", 2)
        self.completar("02-valor.md")
        salida = self.p("cerrar", "--sesion", "2a", "--busquedas", 16, "--lecturas", 3)
        self.assertIn("· Presupuesto usado por la línea diferenciacion: 16 de 15 búsquedas y 3 de 10 lecturas en la "
                      "primera pasada.", salida)
        self.assertIn("⚠ Esta pasada se pasó de su presupuesto: dilo en el entregable; el revisor y el juez lo ven.",
                      salida)
        self.p("ingresos", "--forma", "Pago único para desbloquear los turnos", "--familia", "pagos", "--momento",
               "cuando arma el primer calendario")
        self.escenarios()
        self.completar("02-estrategia.md")
        salida = self.p("cerrar", "--sesion", "2b", "--busquedas", 4, "--lecturas", 2)
        self.assertIn("4 de 15 búsquedas y 2 de 10 lecturas en la primera pasada", salida)
        self.assertNotIn("se pasó", salida)
        self.assertEqual(self.datos()["sesiones"]["2b"]["uso"], {"busquedas": 4, "lecturas": 2})
        self.assertIn("Presupuesto excedido:** 2a: primera pasada con 16 de 15 búsquedas",
                      (self.carpeta / "estado.md").read_text(encoding="utf-8"))

    def test_las_demas_sesiones_no_anotan_busquedas(self):
        self.hasta_puerta1()
        self.assertIn("las que tienen presupuesto (1a, 1b, 1c, 1d, 1e, 1h, 2a, 2b, 2c, 3)",
                      self.falla("cerrar", "--sesion", "1f", "--busquedas", 1))

    def test_el_resumen_largo_dice_el_limite_real(self):
        self.nuevo()
        args = ["fuente", "--linea", "competencia", "--url", "https://sitio.example/a", "--publicada", "2026-06",
                "--tipo", "terceros", "--peldano", 1, "--resumen"]
        error = self.falla(*args, "x" * 450)
        self.assertIn("El resumen de una fuente tiene 400 caracteres como máximo (y 3 líneas): este tiene 450, "
                      "sobran 50", error)
        self.assertNotIn("1 líneas", error)
        self.assertIn("3 líneas como máximo: este tiene 4", self.falla(*args, "a\nb\nc\nd"))

    def test_el_aviso_de_presupuesto_dice_el_estado_de_cada_pasada(self):
        datos = {"tipo": {"valor": "existente"}, "sesiones": {"1d": {"pasadas": [
            {"reapertura": 1, "busquedas": 3, "lecturas": 4, "presupuesto": {"busquedas": 8, "lecturas": 5}},
            {"reapertura": 0, "busquedas": 15, "lecturas": 11, "presupuesto": {"busquedas": 15, "lecturas": 10}}]},
            "1c": {"pasadas": [
                {"reapertura": 0, "busquedas": 9, "lecturas": 4, "presupuesto": {"busquedas": 15, "lecturas": 10}}]}}}
        excedidas = producto.pasadas_excedidas(datos)
        self.assertEqual(excedidas, [("1d", "primera pasada con 11 de 10 lecturas; reapertura 1 dentro del "
                                            "presupuesto")])  # la 1c, dentro: no se nombra
        datos["sesiones"]["1d"]["pasadas"][0].update(busquedas=9, lecturas=6)
        self.assertEqual(producto.texto_excedidas(producto.pasadas_excedidas(datos)),
                         "1d: primera pasada con 11 de 10 lecturas; reapertura 1 con 9 de 8 búsquedas y 6 de 5 "
                         "lecturas")

    def test_las_referencias_muestran_las_opciones_de_confianza(self):
        self.assertIn("(`confianza`)", (base.SKILL / "SKILL.md").read_text(encoding="utf-8"))
        texto = (base.SKILL / "references" / "evidencia.md").read_text(encoding="utf-8")
        self.assertIn("`producto.py confianza --hallazgo H-… --bajar <media|baja> --motivo", texto)


if __name__ == "__main__":
    unittest.main()
