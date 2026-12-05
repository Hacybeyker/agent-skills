"""Tests de la mejora #76 de hb-product que siguen en 0.3.0: el aviso de presupuesto excedido sale por pasada, y
`estado` guarda la historia completa de las pasadas de cada línea (la primera y cada reciclaje).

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
    def reciclar(self, sesion, busquedas=3, lecturas=2):
        """La puerta 1 lista, el juez recicla la sesión y la decisión lo aplica; la sesión cierra con ese uso."""
        self.hasta_puerta1()
        self.juzgar(1, "reciclar", "--sesion", sesion, valores={"R3": "reservas"})
        self.p("decidir", "--puerta", 1, "--juez")
        return self.p("cerrar", "--sesion", sesion, "--busquedas", busquedas, "--lecturas", lecturas)


class PresupuestoExcedidoTest(Base):
    def pasadas(self, primera, reapertura=None):
        datos = {"sesiones": {"1d": {"pasadas": [
            {"reapertura": 0, "busquedas": primera[0], "lecturas": primera[1],
             "presupuesto": {"busquedas": 15, "lecturas": 10}}]}}}
        if reapertura:
            datos["sesiones"]["1d"]["pasadas"].append(
                {"reapertura": 1, "busquedas": reapertura[0], "lecturas": reapertura[1],
                 "presupuesto": {"busquedas": 8, "lecturas": 5}})
        return datos

    def test_el_aviso_de_la_puerta_sale_solo_si_la_ultima_pasada_se_excedio(self):
        datos = self.pasadas((15, 11), (3, 4))
        self.assertEqual(producto.pasadas_excedidas(datos, vigente=True), [])  # la reapertura quedó dentro
        self.assertEqual(producto.pasadas_excedidas(datos), [  # la historia completa (estado)
            ("1d", "primera pasada con 11 de 10 lecturas; reapertura 1 dentro del presupuesto")])
        self.assertEqual(producto.pasadas_excedidas(self.pasadas((15, 11), (9, 4)), vigente=True), [
            ("1d", "primera pasada con 11 de 10 lecturas; reapertura 1 con 9 de 8 búsquedas")])
        self.assertEqual(producto.pasadas_excedidas(self.pasadas((15, 11)), vigente=True), [
            ("1d", "primera pasada con 11 de 10 lecturas")])
        self.assertEqual(producto.pasadas_excedidas(self.pasadas((15, 10), (8, 5)), vigente=True), [])

    def test_el_reciclaje_que_se_pasa_lo_avisa_y_estado_guarda_cada_pasada(self):
        salida = self.reciclar("1d", lecturas=6)
        self.assertIn("· Presupuesto usado por la línea monetizacion: 3 de 8 búsquedas y 6 de 5 lecturas en la "
                      "reapertura 1.", salida)
        self.assertIn("⚠ Esta pasada se pasó de su presupuesto", salida)
        self.assertIn("- Presupuesto excedido: 1d: reapertura 1 con 6 de 5 lecturas", self.p("estado"))
        datos = self.datos()
        pasadas = datos["sesiones"]["1d"]["pasadas"]
        pasadas[-1]["lecturas"] = 4  # la reapertura, dentro del presupuesto; la primera pasada se excedió
        pasadas.insert(0, {"reapertura": 0, "busquedas": 15, "lecturas": 11,
                           "presupuesto": {"busquedas": 15, "lecturas": 10}})
        (self.carpeta / "producto.json").write_text(json.dumps(datos), encoding="utf-8")
        self.assertIn("- Presupuesto excedido: 1d: primera pasada con 11 de 10 lecturas; reapertura 1 dentro del "
                      "presupuesto", self.p("estado"))


if __name__ == "__main__":
    unittest.main()
