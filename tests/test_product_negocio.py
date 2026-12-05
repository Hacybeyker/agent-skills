"""Tests de la mejora #78 de hb-product que siguen en 0.3.0: varias fuentes por supuesto de los escenarios, la
comisión de la tienda con otra tasa, la lectura fallida y la suma de los supuestos de varios mercados.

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


# --- #78 · Los escenarios ------------------------------------------------------------------------------------------

class VariasFuentesTest(base.Base):
    def entrada(self, fuente):
        return {"mercados": [{"mercado": "MX", "dau": {"pesimista": 100, "base": 200, "optimista": 300,
                                                       "fuente": "S-MON-1"},
                              "instalaciones_mes": {"pesimista": 500, "base": 1000, "optimista": 2000,
                                                    "fuente": fuente},
                              "compras": [{"nombre": "Pro", "tipo": "pago-unico", "precio": 4, "comision": 0.25,
                                           "conversion": {"pesimista": 0.01, "base": 0.02, "optimista": 0.03,
                                                          "fuente": "S-MON-1"}}]}]}

    def correr(self, fuente):
        write(self.carpeta / "mal.json", json.dumps(self.entrada(fuente)))
        return self.p("escenarios", "--entrada", "mal.json")

    def test_un_supuesto_acepta_varias_fuentes_y_la_forma_de_siempre(self):
        self.hasta_puerta1()
        for fuente in ("S-MON-2", ["S-MON-2", "S-MON-3"], "S-MON-2, S-MON-3"):
            salida = self.correr(fuente)
            self.assertIn("✔ Pago único · Pro", salida)  # viable con evidencia: todos sus supuestos citan su fuente
            self.assertNotIn("Estimación", salida)
        write(self.carpeta / "mal.json", json.dumps(self.entrada(["S-MON-2", "S-MON-99"])))
        self.assertIn("cita la fuente S-MON-99, que no existe", self.falla("escenarios", "--entrada", "mal.json"))
        self.assertEqual(producto.fuentes_supuesto({"fuente": ["S-1", " S-2", "S-1"]}), ["S-1", "S-2"])
        self.assertEqual(producto.fuentes_supuesto({"fuente": "S-1, S-2"}), ["S-1", "S-2"])
        self.assertEqual(producto.fuentes_supuesto({"pesimista": 1}), [])

    def test_por_analogia_solo_si_ninguna_fuente_es_directa(self):
        self.hasta_puerta1()
        self.juzgar(1)
        self.p("decidir", "--puerta", 1, "--seguir")  # la 2b, abierta: su línea es estrategia
        analoga = self.fuente("estrategia", 1, "terceros", 3)[0]
        self.assertIn("Por analogía", self.correr(analoga))
        self.assertNotIn("Por analogía", self.correr([analoga, "S-MON-2"]))

    def test_la_comision_admite_otra_tasa(self):
        self.hasta_puerta1()
        self.assertIn("✔ Pago único · Pro", self.correr("S-MON-2"))  # 0.25: ni 0.15 ni 0.30
        plantilla = (base.SKILL / "assets" / "plantillas" / "escenarios.json").read_text(encoding="utf-8")
        self.assertIn("fuente oficial", plantilla)
        self.assertNotIn("(0.15 o 0.30)", plantilla)

    def test_suma_los_supuestos_de_varios_mercados(self):
        supuestos = producto.supuestos_escenarios([
            {"instalaciones_mes": {"pesimista": 400, "base": 800}, "retencion": {"d30": {"pesimista": 0.03,
                                                                                       "base": 0.05}}},
            {"instalaciones_mes": 600, "retencion": {"d30": {"pesimista": 0.02, "base": 0.04}}}])
        self.assertEqual(supuestos["instalaciones_mes"], {"pesimista": 1000.0, "base": 1400.0})
        self.assertEqual(supuestos["retencion"]["d30"], {"pesimista": 0.02, "base": 0.05})


class DocumentacionTest(unittest.TestCase):
    def test_la_skill_lo_dice(self):
        referencias = base.SKILL / "references"
        investigacion = (referencias / "investigacion.md").read_text(encoding="utf-8")
        self.assertIn("Una lectura fallida no cuenta como lectura", investigacion)
        estrategia = (referencias / "estrategia.md").read_text(encoding="utf-8")
        self.assertIn('"fuente": ["S-MON-1", "S-MON-2"]', estrategia)
        self.assertIn("fuente oficial", estrategia)
        validacion = (referencias / "validacion.md").read_text(encoding="utf-8")
        self.assertIn("descarta con menos de", validacion)


if __name__ == "__main__":
    unittest.main()
