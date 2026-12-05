"""Tests de la mejora #83 de hb-product que siguen en 0.3.0: el rival de una tienda que sale del objetivo deja de
contar (quitar una tienda es un cambio de criterio con su motivo, nunca automático).

Desde 0.3.0 la paridad con el rival es informativa: ya no hay aviso de paridad al cerrar la 1g (que pasó a la 2a), ni
«Qué cambiaría» de la puerta 1, ni el tope de la demanda de un solo mercado.

Los datos son inventados: la misma app de turnos de riego de test_product.py.
"""
import os
import unittest

import test_product as base
import test_product_tiendas as tiendas

HOY = base.HOY


def setUpModule():
    os.environ["HB_PRODUCT_HOY"] = HOY
    for variable in ("CLAUDECODE", "AI_AGENT", "NO_COLOR"):
        os.environ.pop(variable, None)


class QuitarTiendaTest(tiendas.Base):
    def test_quitarla_de_verdad_deja_de_contar_su_rival(self):
        self.competencia()
        self.dos_tiendas()
        self.plataformas("PlantaPlus", "S-COM-2", "ios")
        self.plataformas("RiegoLibre", "S-COM-1", "android", "--rival", "--tienda", "google-play")
        self.assertEqual([c["id"] for c in self.registro().rivales()], ["C-2", "C-4"])
        # el cambio de criterio no se hace solo: el objetivo sigue igual hasta que se pide con su motivo
        self.assertEqual(self.datos()["objetivo"]["tiendas"], ["google-play", "app-store"])
        self.p("objetivo", "--tiendas", "app-store", "--motivo", "Lanzamos primero en iPhone")
        registro = self.registro()
        self.assertEqual([c["id"] for c in registro.rivales()], ["C-2"])  # C-4 era solo de Google Play
        self.assertEqual(registro.tiendas_sin_rival(), [])


if __name__ == "__main__":
    unittest.main()
