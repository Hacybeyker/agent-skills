"""Tests del juicio de cada puerta en la salida de hb-product (el banner, las opciones de la decisión y el color), de la
decisión del dueño contra el juez, del reporte y del tablero con el juicio (#17 y #19) y del consumo sin costo en USD
(#18).

Desde 0.3.0 no hay un veredicto automático: el juez califica la puerta con su rúbrica y, en el modo guiado, el dueño
decide con el juicio delante; decidir distinto del juez pide --motivo.

Los datos son inventados: la misma app de turnos de riego de test_product.py.
"""
import json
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
    def reporte(self, carpeta=None):
        return ((carpeta or self.carpeta) / "reporte.html").read_text(encoding="utf-8")

    def descartada_por_el_dueno(self):
        """La puerta 1 juzgada «seguir» (con H-DEM-1 en la demanda) y descartada por el dueño contra el juez."""
        self.hasta_puerta1()
        self.juzgar(1, valores={"P1-2": "cumple:H-DEM-1"})
        return self.p("decidir", "--puerta", 1, "--descartar", "Sin tiempo para una app de riego (H-DEM-1)",
                      "--motivo", "Prefiero dedicar el año a otra idea")


# --- El juicio de la puerta en la salida ---------------------------------------------------------------------------

class JuicioTest(Base):
    def test_siguiente_muestra_el_juicio_primero_y_la_opcion_del_juez_sin_motivo(self):
        self.hasta_puerta1()
        self.assertIn("Puerta 1 · Oportunidad: le toca al juez.", self.p("siguiente"))
        self.juzgar(1)
        salida = self.p("siguiente")
        lineas = salida.splitlines()
        inicio = next(i for i, l in enumerate(lineas) if l.startswith("━"))
        self.assertEqual(lineas[inicio + 1], "🟢  PUERTA 1 · OPORTUNIDAD  →  el juez: SEGUIR")
        self.assertIn("  ✔ R1 · Cobertura", salida)
        self.assertIn("Fundamento: Fundamento inventado del juez para la puerta", salida)
        comandos = [l for l in lineas if l.startswith("   ") and "decidir --puerta" in l]
        self.assertTrue(comandos[0].startswith("   ★ Lo que dice el juez (seguir): cd "))
        self.assertIn("decidir --puerta 1 --juez", comandos[0])
        self.assertNotIn("--motivo", comandos[0])
        self.assertTrue(all("--motivo" in c for c in comandos[1:]))  # lo que va contra el juez lleva --motivo
        self.assertFalse(any("--seguir" in c for c in comandos))  # el veredicto del juez va solo con --juez
        salida = self.p("decidir", "--puerta", 1, "--juez")
        self.assertIn("✔ Puerta 1 · Oportunidad: seguir (decide el juez)", salida)
        decision = self.datos("decisiones.json")[-1]
        self.assertEqual((decision["decision"], decision["por"], decision["contra_juez"]), ("seguir", "juez", False))
        self.assertEqual(decision["juicio"]["veredicto"], "seguir")
        self.assertNotIn("motivo_decision", decision)

    def test_decidir_contra_el_juez_pide_motivo_y_queda_registrado(self):
        self.hasta_puerta1()
        self.juzgar(1)
        error = self.falla("decidir", "--puerta", 1, "--pausar")
        self.assertIn("El juez dice seguir. Para decidir distinto, agrega --motivo", error)
        self.assertIn("al menos 10 caracteres", self.falla("decidir", "--puerta", 1, "--pausar", "--motivo", "porque"))
        salida = self.p("decidir", "--puerta", 1, "--pausar", "--motivo", "Quiero probar otra idea primero")
        self.assertIn("✔ Puerta 1 · Oportunidad: pausada (decide el dueño)", salida)
        self.assertIn("· Motivo: Quiero probar otra idea primero", salida)
        archivo = self.carpeta / "archivo" / "riego-en-turnos"
        decision = json.loads((archivo / "decisiones.json").read_text(encoding="utf-8"))[-1]
        self.assertEqual((decision["decision"], decision["por"], decision["contra_juez"]), ("pausar", "dueño", True))
        self.assertEqual(decision["motivo_decision"], "Quiero probar otra idea primero")
        self.assertIn("P1 → pausar (dueño, contra el juez)", self.reporte(archivo))

    def test_decidir_lo_mismo_que_el_juez_no_pide_motivo(self):
        self.hasta_puerta1()
        self.juzgar(1)
        self.assertIn("seguir (decide el dueño)", self.p("decidir", "--puerta", 1, "--seguir"))
        self.assertFalse(self.datos("decisiones.json")[-1]["contra_juez"])

    def test_el_color_solo_en_una_terminal(self):
        self.hasta_puerta1()
        self.juzgar(1)
        texto = self.p("siguiente")
        self.assertNotIn("\033[", texto)  # en un chat o en un archivo, el color lo da la marca
        self.assertNotIn("\033[", (self.carpeta / "estado.md").read_text(encoding="utf-8"))
        pintado = producto.con_color(texto, activo=True)
        lineas = [l for l in pintado.splitlines() if l.startswith("\033[")]
        self.assertEqual(len(lineas), 1)  # el título del juicio
        self.assertTrue(lineas[0].startswith("\033[1;32m🟢"))
        self.assertEqual(producto.con_color(texto, activo=False), texto)


# --- #19 y #17 · El juicio en el reporte y en el tablero ------------------------------------------------------------

class ReporteJuicioTest(Base):
    def test_el_banner_va_arriba_del_reporte_con_el_juicio(self):
        self.hasta_puerta1()
        self.juzgar(1)
        self.p("reporte")
        html = self.reporte()
        self.assertLess(html.index('<section class="veredicto bien">'), html.index("Resumen ejecutivo"))
        self.assertIn("🟢 Seguir</p>", html)
        self.assertIn("Puerta 1 · Oportunidad · el juez: seguir", html)
        self.assertIn("<h3>Rúbrica</h3>", html)
        self.assertIn("Modo guiado: la decisión es tuya, con el juicio delante.", html)

    def test_sin_juicio_todavia_lo_dice(self):
        self.nuevo()
        self.p("reporte")
        self.assertIn("Todavía sin juicio", self.reporte())

    def test_los_hallazgos_que_decidieron_van_abiertos_con_sus_fuentes(self):
        self.descartada_por_el_dueno()
        html = self.reporte(self.carpeta / "archivo" / "riego-en-turnos")
        resumen = html[html.index("Resumen ejecutivo"):html.index("Puntaje por criterio")]
        self.assertIn("Los hallazgos que decidieron", resumen)
        decisivos = resumen[resumen.index("Los hallazgos que decidieron"):]
        self.assertIn("H-DEM-1", decisivos[:decisivos.index("</li>")])  # el que cita el juicio, primero
        self.assertIn('href="https://', decisivos)  # con sus fuentes enlazadas
        self.assertNotIn("<details", decisivos)  # abiertos, no plegados
        self.assertTrue(3 <= decisivos.count("<li>") <= 5)
        banner = html[html.index('<section class="veredicto'):html.index("Resumen ejecutivo")]
        self.assertIn("✖ Descartada en la puerta 1</p>", banner)  # el estado final como titular (#45)
        self.assertIn("P1 → descartar (dueño, contra el juez)", banner)

    def test_plurales_reales_y_competidores_con_conteo(self):
        self.hasta_puerta1()
        self.p("reporte")
        html = self.reporte()
        for palabra in ("hallazgo(s)", "confirmado(s)", "semana(s)", "idea(s)", "hueco(s)", "vacío(s)",
                        "viable(s)", "registrado(s)"):
            self.assertNotIn(palabra, html)
        self.assertIn("1 hallazgo, 1 confirmado", html)
        competidores = html[html.index("Competidores y sustitutos"):html.index("Cobertura por mercado")]
        self.assertIn("<details><summary>1 hallazgo</summary><p class=\"ref\">H-VOZ-1</p></details>", competidores)

    def test_tablero_con_estados_que_no_se_cruzan_y_el_juicio_de_cada_idea(self):
        raiz = self.tmp
        self.carpeta = raiz / "riego" / "product"
        self.descartada_por_el_dueno()
        self.carpeta = raiz / "linterna" / "product"
        self.p("nuevo", "--nombre", "Linterna", "--semanas", 2)
        self.p("archivar", "--motivo", "La retomo cuando tenga tiempo")
        self.carpeta = raiz / "huerto" / "product"
        self.hasta_puerta1()
        self.juzgar(1)
        salida = self.p("tablero", "--raiz", raiz)
        self.assertIn("✔ Tablero con 3 ideas", salida)
        self.assertIn("· Riego en turnos (carpeta riego/product/archivo/riego-en-turnos · creada el %s) · Descartada "
                      "en la puerta 1 · P1 → descartar (dueño, contra el juez)" % HOY, salida)
        self.assertIn("· Linterna · Pausada (archivada a mano) · ", salida)
        html = (raiz / "index.html").read_text(encoding="utf-8")
        conteo = dict((etiqueta, int(n)) for n, etiqueta in re.findall(
            r'<div class="cifra"><b>(\d+)</b><span>([^<]+)</span>', html))
        self.assertEqual(conteo, {"en curso": 1, "lista para construir": 0, "descartada": 1, "pausada": 1})
        self.assertEqual(sum(conteo.values()), 3)  # cada idea en un solo estado
        self.assertNotIn("Archivada", html)
        self.assertIn("Cada idea está en un solo estado", html)
        self.assertIn('class="veredicto compacto mal"', html)
        self.assertIn('class="veredicto compacto bien"', html)  # el juicio de la puerta que toca
        self.assertIn("P1 → descartar (dueño, contra el juez)", html)  # el recorrido, con quién decidió
        self.assertIn("Pausada (archivada a mano)", html)

    def test_el_glosario_no_explica_el_veredicto_automatico_que_ya_no_existe(self):
        self.nuevo()
        self.p("reporte")
        glosario = self.reporte()
        glosario = glosario[glosario.index("<h2>Glosario</h2>"):]
        for texto in ("No viable", "Viable para probar", "Decisión automática", "prueba de que eso hace elegir"):
            self.assertNotIn(texto, glosario)


# --- #18 · Consumo sin costo en USD y el del orquestador -----------------------------------------------------------

class ConsumoSinCostoTest(Base):
    def test_sin_costo_dice_sin_dato_y_muestra_los_tokens(self):
        self.hasta_puerta1()
        self.p("consumo", "--sesion", "1a", "--tokens", "102800", "--modelo", "Sonnet 5.5")
        salida = self.p("consumo", "--sesion", "1b", "--tokens", "91k")
        self.assertIn("total anotado: sin dato en USD · 193 800 tokens", salida)
        self.assertNotIn("0 USD", salida)
        self.assertIn("Total: sin dato en USD · 193 800 tokens", self.p("consumo"))
        self.assertIn("total sin dato en USD · 193 800 tokens", self.p("estado"))
        self.p("reporte")
        html = self.reporte()
        self.assertIn("<b>Total anotado:</b> sin dato en USD · 193 800 tokens", html)
        self.assertNotIn("0 USD", html[html.index(">Costo<"):])
        self.p("consumo", "--sesion", "1c", "--costo", "0.40")
        self.assertIn("Total: 0,40 USD (sin dato en USD: 1a, 1b) · 193 800 tokens", self.p("consumo"))

    def test_siguiente_pide_el_consumo_del_orquestador_al_llegar_a_la_puerta(self):
        self.hasta_puerta1()
        self.assertNotIn("orquestador", self.p("siguiente"))  # sin consumo anotado, no se pide
        self.p("consumo", "--sesion", "1a", "--tokens", "45k")
        salida = self.p("siguiente")
        self.assertIn("Consumo del chat orquestador (si lo usaste): al terminar, anota lo que muestre /cost", salida)
        self.assertIn("producto.py consumo --sesion orquestador --incluye 0,1a,1b,1c,1d,1e,1h,1f --costo '<USD que "
                      "muestra /cost>' --chat orq-1 --carpeta product", salida)  # sin --tokens: no se cuentan dos veces
        self.assertIn("cd %s && python3 -I " % self.tmp, salida)
        self.p("consumo", "--sesion", "orquestador", "--costo", "1.20", "--incluye", "1a")
        # el orquestador solo dijo que corrió la 1a: las demás siguen sin un chat que las cubra (feedback #46)
        self.assertIn("--incluye 0,1b,1c,1d,1e,1h,1f --costo", self.p("siguiente"))
        self.p("consumo", "--sesion", "orquestador", "--costo", "1.80", "--incluye", "0,1a,1b,1c,1d,1e,1h,1f")
        self.assertNotIn("Consumo del chat orquestador", self.p("siguiente"))
        filas = [f for f in self.datos()["consumo"] if f["sesion"] == "orquestador"]
        self.assertEqual(len(filas), 1)  # el mismo chat (comparte la 1a): /cost es acumulado y actualiza su fila
        self.assertEqual(filas[0]["costo"], 1.8)

    def test_mientras_hay_sesiones_abiertas_no_lo_pide(self):
        self.sesion0()
        self.p("consumo", "--sesion", "0", "--tokens", "20k")
        self.assertNotIn("Consumo del chat orquestador", self.p("siguiente"))


class DocumentacionJuicioTest(unittest.TestCase):
    """El juez califica y, en el modo guiado, el dueño decide. La documentación lo dice."""

    def test_skill_y_referencias_dicen_quien_decide(self):
        skill = (base.SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("en el **modo guiado** la toma el dueño, con el juicio delante", skill)
        self.assertIn("contra el juez, con `--motivo`", skill)
        self.assertIn("`decidir --puerta <n> --juez`", skill)
        puertas = (base.SKILL / "references" / "puertas.md").read_text(encoding="utf-8")
        self.assertIn("## La decisión", puertas)
        for texto in ("Viable con reservas", "Viable para probar", "la skill recomienda"):
            self.assertNotIn(texto, puertas)


if __name__ == "__main__":
    unittest.main()
