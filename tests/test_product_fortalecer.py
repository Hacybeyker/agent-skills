"""Tests de hb-product: lo que queda de las mejoras #63 y #64 en 0.3.0. Las hipótesis débiles o sin poner a prueba no
descartan (falta evidencia, no hay evidencia en contra); una hipótesis crítica refutada sin su corrección es el motivo
K5 de la puerta 2, y con su corrección no descarta.

Los datos son inventados: la misma app de turnos de riego de test_product.py.
"""
import os
import unittest

import test_product as base
from helpers import write

HOY = base.HOY
producto = base.producto

# HIP-02, la del principal (D-1), según la prueba: {d1} es su veredicto; {extra}, más filas. Sin la columna Corrección:
# una refutada queda sin su corrección.
TABLA = """# Validación

| ID | Hipótesis | Hallazgos | En contra | Diferenciador | Veredicto | Más riesgosa | Métrica y umbral |
| --- | --- | --- | --- | --- | --- | --- | --- |
| HIP-01 | Los vecinos quieren repartir el riego | H-DEM-1 | Se buscaron apps de riego cerradas: nada | — | sostenida | sí | 30 % vuelve a los 30 días |
| HIP-02 | El pago único atrae a quien no quiere suscripción | {hallazgos} | Una reseña inventada en contra | {d1} | {veredicto} | — | — |
{extra}"""


def tabla(veredicto="débil", d1="D-1", hallazgos="H-VOZ-1", extra=""):
    return TABLA.format(veredicto=veredicto, d1=d1, hallazgos=hallazgos, extra=extra)


def setUpModule():
    os.environ["HB_PRODUCT_HOY"] = HOY
    for variable in ("CLAUDECODE", "AI_AGENT", "NO_COLOR"):
        os.environ.pop(variable, None)


class Base(base.Base):
    def puerta2(self, texto):
        """Hasta el pre-mortem cerrado, con `texto` como tabla de hipótesis: la salida de `puerta --n 2`."""
        self.hasta_puerta2()
        write(self.carpeta / "03-validacion.md", texto)
        return self.p("puerta", "--n", 2)

    def k5(self, salida):
        return next(l for l in salida.splitlines() if l.startswith("  K5 · "))


# --- K5 · Solo una hipótesis refutada sin corrección descarta ---------------------------------------------------

class RefutadaTest(Base):
    def test_una_refutada_sin_correccion_sostiene_k5(self):
        salida = self.puerta2(tabla(veredicto="refutada"))
        self.assertIn("→ el registro lo permite si el juez cita la evidencia", self.k5(salida))
        error = self.falla("juicio", "--puerta", 2, "--rubrica", ",".join(
            "%s=no" % c for c in producto.claves_rubrica(2)), "--veredicto", "descartar", "--motivo-descarte", "K5",
            "--texto", "La hipótesis del pago único quedó refutada sin corrección")
        self.assertIn("K5 cita la evidencia en contra triangulada (--hallazgos)", error)
        salida = self.juzgar(2, "descartar", "--motivo-descarte", "K5", "--hallazgos", "H-VOZ-1",
                             valores={"P2-4": "no"})
        self.assertIn("✔ Juicio de la puerta 2 · Producto y negocio: Descartar (K5)", salida)

    def test_con_su_correccion_una_refutada_no_descarta(self):
        refutada = base.HIPOTESIS.replace("| D-1 | sostenida | — | — | — |",
                                          "| D-1 | refutada | — | — | Cambiar a una suscripción anual barata |")
        self.assertNotEqual(refutada, base.HIPOTESIS)
        salida = self.puerta2(refutada)
        self.assertIn("K5 pide una hipótesis refutada en 03-validacion.md sin una corrección", self.k5(salida))
        error = self.falla("juicio", "--puerta", 2, "--rubrica", ",".join(
            "%s=cumple" % c for c in producto.claves_rubrica(2)), "--veredicto", "descartar", "--motivo-descarte", "K5",
            "--hallazgos", "H-VOZ-1", "--texto", "La hipótesis del pago único quedó refutada")
        self.assertIn("K5 pide una hipótesis refutada", error)

    def test_una_debil_no_descarta(self):
        # falta evidencia, no hay evidencia en contra: el riesgo pasa a medirse después del lanzamiento
        self.assertIn("K5 pide una hipótesis refutada", self.k5(self.puerta2(tabla())))


class DocumentacionTest(unittest.TestCase):
    def test_las_referencias_dicen_la_regla(self):
        validacion = (base.SKILL / "references" / "validacion.md").read_text(encoding="utf-8")
        self.assertIn("Una hipótesis refutada sin corrección es el motivo de descarte K5", validacion)
        self.assertIn("Con su corrección, una refutada no descarta", validacion)
        puertas = (base.SKILL / "references" / "puertas.md").read_text(encoding="utf-8")
        self.assertIn("| K5 | Hipótesis crítica refutada, sin una corrección en el pre-mortem | 2 |", puertas)


if __name__ == "__main__":
    unittest.main()
