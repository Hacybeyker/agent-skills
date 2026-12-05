"""Tests de las mejoras #48 y #49 de hb-product, con el modo autónomo de 0.3.0: el tablero siempre al día (#48) y el
modo autónomo sin paradas, en el que el juez decide cada puerta con `decidir --juez` (#49).

Los datos son inventados: la misma app de turnos de riego de test_product.py.
"""
import json
import os
import unittest
from unittest import mock

import test_product as base
from helpers import ROOT, write

HOY = base.HOY
producto = base.producto
SKILL = ROOT / "skills" / "hb-product"


def setUpModule():
    os.environ["HB_PRODUCT_HOY"] = HOY
    for variable in ("CLAUDECODE", "AI_AGENT", "NO_COLOR"):
        os.environ.pop(variable, None)


class Base(base.Base):
    def json(self):
        return json.loads(self.p("siguiente", "--json").strip().splitlines()[-1])

    def tablero(self, raiz=None):
        return ((raiz or self.tmp) / "index.html").read_text(encoding="utf-8")


# --- #48 · Tablero siempre al día ----------------------------------------------------------------------------------

class TableroTest(Base):
    def test_nuevo_con_raiz_la_guarda_y_cada_comando_regenera_el_tablero(self):
        raiz = self.tmp / "ideas"
        raiz.mkdir()
        self.carpeta = raiz / "riego" / "product"
        salida = self.nuevo("Riego en turnos", "--raiz", raiz)
        self.assertIn("· Tablero actualizado: %s" % (raiz / "index.html"), salida)
        self.assertEqual(self.datos()["raiz"], os.path.join("..", ".."))
        html = self.tablero(raiz)
        self.assertIn(producto.MARCA_TABLERO, html)
        self.assertIn("Riego en turnos", html)
        self.assertFalse((self.carpeta / "reporte.html").exists())  # nuevo no escribe el reporte
        self.assertFalse((raiz / "riego" / "index.html").exists())
        self.completar("criterios.md")
        self.p("tipo", "--existente", "--provisional", "--motivo", "Triaje inventado")
        self.assertIn("· Tablero actualizado", self.cerrar("0", "00-idea.md"))
        self.assertIn("· Tablero actualizado", self.p("archivar", "--motivo", "La retomo en primavera"))
        self.assertIn("Pausada", self.tablero(raiz))
        salida = self.p("reabrir")
        self.assertIn("· Tablero actualizado", salida)
        self.assertIn("En curso", self.tablero(raiz))
        self.assertIn("--raiz: no existe la carpeta", self.falla("cerrar", "--sesion", "1a", "--raiz", raiz / "nada"))

    def test_sin_raiz_usa_el_tablero_mas_cercano_hacia_arriba(self):
        raiz = self.tmp / "ideas"
        raiz.mkdir()
        # un tablero anterior a la marca: se reconoce por su título y su pie
        write(raiz / "index.html", "<html><head><title>Tablero de ideas</title></head><body><footer>Generado por "
                                   "hb-product 0.1.0.</footer></body></html>")
        self.carpeta = raiz / "riego" / "product"
        self.assertIn("· Tablero actualizado: %s" % (raiz / "index.html"), self.nuevo())
        self.assertIn(producto.MARCA_TABLERO, self.tablero(raiz))
        self.assertFalse((raiz / "riego" / "index.html").exists())
        self.assertNotIn("raiz", self.datos())

    def test_sin_raiz_ni_tablero_usa_la_carpeta_que_contiene_la_idea(self):
        self.assertIn("· Tablero actualizado: %s" % (self.tmp / "index.html"), self.nuevo())
        self.assertIn("Riego en turnos", self.tablero())

    def test_nunca_pisa_un_index_html_que_no_genero_tablero(self):
        ajeno = "<html><body>Mi página</body></html>"
        write(self.tmp / "index.html", ajeno)
        salida = self.nuevo()
        self.assertIn("⚠ Tablero sin actualizar: %s no lo generó `tablero` y no se pisa" % (self.tmp / "index.html"),
                      salida)
        self.assertEqual(self.tablero(), ajeno)
        self.assertIn("no lo generó `tablero`: no se pisa", self.falla("tablero", "--raiz", self.tmp))
        self.assertEqual(self.tablero(), ajeno)

    def test_dentro_de_un_repositorio_sin_raiz_no_crea_un_index_html(self):
        (self.tmp / ".git").mkdir()
        salida = self.nuevo()
        self.assertIn("· Tablero: la carpeta está dentro de un repositorio y no tiene raíz fijada", salida)
        self.assertFalse((self.tmp / "index.html").exists())
        raiz = self.tmp / "ideas"
        raiz.mkdir()
        self.completar("criterios.md")
        self.completar("00-idea.md")
        self.p("tipo", "--existente", "--provisional", "--motivo", "Triaje inventado")
        self.assertIn("· Tablero actualizado: %s" % (raiz / "index.html"), self.p(
            "cerrar", "--sesion", "0", "--raiz", raiz))

    def test_un_fallo_del_tablero_no_hace_fallar_el_comando(self):
        self.hasta_puerta1()
        self.juzgar(1)
        with mock.patch.object(producto, "escribir_tablero", side_effect=RuntimeError("disco lleno")):
            salida = self.p("decidir", "--puerta", 1, "--juez")
        self.assertIn("⚠ No se pudo actualizar el tablero (RuntimeError: disco lleno); `tablero --raiz <carpeta>` lo "
                      "reintenta.", salida)
        self.assertEqual(self.datos("decisiones.json")[-1]["decision"], "seguir")

    def test_la_raiz_guardada_sobrevive_al_archivo(self):
        raiz = self.tmp / "ideas"
        raiz.mkdir()
        self.carpeta = raiz / "riego" / "product"
        self.nuevo("Riego en turnos", "--raiz", raiz)
        self.p("archivar", "--motivo", "La retomo en primavera")
        archivada = self.carpeta / "archivo" / "riego-en-turnos"
        datos = json.loads((archivada / "producto.json").read_text(encoding="utf-8"))
        self.assertEqual(producto.raiz_tablero(archivada, datos), (raiz, "guardada"))


# --- #49 · Modo autónomo: el juez decide cada puerta y nadie pregunta nada -----------------------------------------

class AutonomoTest(Base):
    EXTRA_NUEVO = ("--autonomo",)

    def nuevo(self, nombre="Riego en turnos", *extra):
        return super().nuevo(nombre, *(self.EXTRA_NUEVO + extra))

    def sin_cabida(self):
        """La puerta 1 lista para el juez, con la estimación de la 1h (4 semanas) por encima del presupuesto del dueño
        (2 semanas): la factibilidad calculada es 1 y sostiene el motivo de descarte K3."""
        self.EXTRA_NUEVO = self.EXTRA_NUEVO + ("--semanas", "2")
        self.investigacion()
        self.p("puntaje", "--valores", "4,4,1,4,3")
        self.completar("01-sintesis.md")
        self.citar_todo("01-sintesis.md")
        self.cerrar("1f")

    def descartar_k3(self):
        return self.juzgar(1, "descartar", "--motivo-descarte", "K3", valores={"P1-4": "no"})

    def test_nuevo_lo_deja_en_el_modo_autonomo(self):
        self.nuevo()
        criterios = self.datos()["criterios"]
        self.assertEqual((criterios["modo"], criterios["confirmar_descartes"]), ("autonomo", "no"))
        self.assertEqual(self.json()["modo"], "autonomo")

    def test_decidir_sin_juez_se_rechaza(self):
        self.hasta_puerta1()
        self.juzgar(1)
        for opcion in (("--seguir",), ("--pausar",), ("--reciclar", "1c"), ("--descartar", "Un motivo inventado")):
            error = self.falla("decidir", "--puerta", 1, *(opcion + ("--motivo", "El dueño quiere decidir esta")))
            self.assertIn("Modo autónomo: las puertas las decide el juez (`decidir --puerta 1 --juez`)", error)
            self.assertIn("criterio --clave modo --valor guiado", error)
        self.assertIn("--juez aplica el veredicto del juez tal cual: no lleva --motivo",
                      self.falla("decidir", "--puerta", 1, "--juez", "--motivo", "Porque sí, lo quiero"))
        self.assertEqual(self.datos("decisiones.json"), [])
        salida = self.p("decidir", "--puerta", 1, "--juez")
        self.assertIn("✔ Puerta 1 · Oportunidad: seguir (decide el juez)", salida)
        decision = self.datos("decisiones.json")[-1]
        self.assertEqual((decision["decision"], decision["por"], decision["contra_juez"]), ("seguir", "juez", False))

    def test_en_el_modo_guiado_el_dueno_decide(self):
        self.EXTRA_NUEVO = ()
        self.hasta_puerta1()
        self.juzgar(1)
        self.assertIn("(decide el dueño)", self.p("decidir", "--puerta", 1, "--seguir"))

    def test_siguiente_da_el_juicio_y_despues_la_decision_del_orquestador(self):
        self.hasta_puerta1()
        datos = self.json()
        self.assertEqual((datos["tipo"], datos["quien"], datos["requiere_persona"], datos["modo"]),
                         ("juicio", "subagente", False, "autonomo"))
        paso = datos["pasos"][0]
        self.assertEqual((paso["tipo"], paso["rol"], paso["puerta"], paso["subagente"]),
                         ("juicio", "juez", 1, {"modelo": "opus", "esfuerzo": "high"}))
        self.assertEqual([c["id"] for c in paso["rubrica"]], producto.claves_rubrica(1))
        self.assertIn("Usa hb-product como juez de la puerta 1 · Oportunidad", paso["texto"])
        self.juzgar(1)
        datos = self.json()
        self.assertEqual((datos["tipo"], datos["quien"], datos["requiere_persona"]), ("decision", "orquestador", False))
        self.assertIn("Nunca otro comando de decidir", datos["motivo"])
        paso = datos["pasos"][0]
        self.assertEqual((paso["tipo"], paso["quien"], paso["puerta"], paso["veredicto"]),
                         ("decision", "orquestador", 1, "seguir"))
        self.assertTrue(paso["comando"].endswith("decidir --puerta 1 --juez --carpeta product"))
        self.assertIn("PUERTA 1 · OPORTUNIDAD  →  el juez: SEGUIR", paso["texto"])
        self.assertIn("Modo autónomo: se aplica el veredicto del juez", self.p("siguiente"))
        self.p("decidir", "--puerta", 1, "--juez")
        self.assertEqual([p["sesion"] for p in self.json()["pasos"]], ["2a", "2b"])

    def test_un_descarte_del_juez_se_aplica_y_se_puede_reabrir(self):
        self.sin_cabida()
        self.descartar_k3()
        salida = self.p("decidir", "--puerta", 1, "--juez")
        self.assertIn("✔ Puerta 1 · Oportunidad: descartada (decide el juez)", salida)
        self.assertIn("· Motivo: K3 · No se puede construir", salida)
        archivada = self.carpeta / "archivo" / "riego-en-turnos"
        decision = json.loads((archivada / "decisiones.json").read_text(encoding="utf-8"))[-1]
        self.assertEqual((decision["decision"], decision["por"]), ("descartar", "juez"))
        self.assertNotIn("a_confirmar", decision)
        self.assertIn("reabrir --idea riego-en-turnos", salida)

    def test_con_confirmar_descartes_un_descarte_queda_pausado_a_confirmar(self):
        self.EXTRA_NUEVO = ("--autonomo", "--confirmar-descartes")
        self.sin_cabida()
        self.assertEqual(self.datos()["criterios"]["confirmar_descartes"], "si")
        self.descartar_k3()
        salida = self.p("decidir", "--puerta", 1, "--juez")
        self.assertIn("✔ Puerta 1 · Oportunidad: pausada (decide el juez)", salida)
        self.assertIn("· Motivo: Descarte del juez a confirmar por el dueño (K3 · No se puede construir", salida)
        archivada = self.carpeta / "archivo" / "riego-en-turnos"
        self.assertFalse((self.carpeta / "producto.json").exists())
        decision = json.loads((archivada / "decisiones.json").read_text(encoding="utf-8"))[-1]
        self.assertEqual((decision["decision"], decision["por"], decision["a_confirmar"]), ("pausar", "juez", True))
        self.assertEqual((decision["juicio"]["veredicto"], decision["juicio"]["motivo_descarte"]), ("descartar", "K3"))
        self.assertIn("Pausada", self.tablero())

    def test_confirmar_descartes_tambien_se_cambia_con_criterio(self):
        self.sin_cabida()
        self.assertIn("confirmar_descartes es si o no", self.falla(
            "criterio", "--clave", "confirmar_descartes", "--valor", "talvez", "--motivo", "Un valor inventado"))
        self.p("criterio", "--clave", "confirmar_descartes", "--valor", "si", "--motivo", "El dueño quiere revisarlos")
        self.descartar_k3()
        self.assertIn("pausada (decide el juez)", self.p("decidir", "--puerta", 1, "--juez"))

    def test_los_textos_de_las_sesiones_dicen_que_no_se_pregunta_nada(self):
        self.nuevo()
        paso = self.json()["pasos"][0]
        self.assertEqual(paso["sesion"], "0")
        self.assertFalse(paso["requiere_persona"])  # la sesión 0 no entrevista al dueño
        self.assertIn("Modo autónomo: no preguntes nada; un dato que falta va como supuesto explícito y sigues.",
                      paso["texto"])
        self.completar("criterios.md")
        self.p("tipo", "--existente", "--provisional", "--motivo", "Triaje inventado de la sesión 0")
        self.cerrar("0", "00-idea.md")
        pasos = self.json()["pasos"]
        self.assertEqual([p["sesion"] for p in pasos], list(producto.INVESTIGACION))
        for paso in pasos:
            self.assertIn("Modo autónomo: no preguntes nada", paso["texto"])
        self.assertIn("Modo autónomo: no preguntes nada", self.p("siguiente"))

    def test_en_el_modo_guiado_los_textos_no_lo_dicen(self):
        self.EXTRA_NUEVO = ()
        self.sesion0()
        self.assertNotIn("Modo autónomo", " ".join(p["texto"] for p in self.json()["pasos"]))

    def test_la_sesion_0_trae_el_texto_del_modo_autonomo(self):
        paso = self.json()["pasos"][0]
        self.assertIn("Usa hb-product en modo autónomo, sin preguntas:", paso["texto_autonomo"])
        self.assertIn("«Supuestos sin confirmar» de 00-idea.md", paso["texto_autonomo"])
        self.assertIn("criterio --clave modo --valor autonomo", paso["texto_autonomo"])

    def test_la_referencia_los_prompts_y_la_skill_describen_el_modo_autonomo(self):
        orquestacion = (SKILL / "references" / "orquestacion.md").read_text(encoding="utf-8")
        for texto in ("## Modo autónomo", "decidir --juez", "texto_autonomo", "confirmar_descartes"):
            self.assertIn(texto, orquestacion)
        self.assertIn("modo autónomo", (SKILL / "references" / "prompts.md").read_text(encoding="utf-8"))
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("--juez", skill)
        self.assertNotIn("--automatico", skill)
        self.assertLessEqual(len(skill.splitlines()), 500)


if __name__ == "__main__":
    unittest.main()
