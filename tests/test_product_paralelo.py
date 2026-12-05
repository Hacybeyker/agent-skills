"""Tests de las mejoras #65 y #66 de hb-product.

#65: el juez puede reciclar varias sesiones de la etapa a la vez (`juicio --sesion 2a 2b`) y `decidir` las reabre
juntas, con las que dependen de ellas; cada sesión se recicla una vez por puerta.
#66: (a) fortalecer un hallazgo de otra sesión, ya cerrada, desde la que se reabre: `hallazgo --reune` lo registra;
(b) `fuente` no cuenta en «esta reapertura» los extractos de pasadas anteriores; (c) la confianza de una fila de
hipótesis es la de sus hallazgos clave.

Los datos son inventados: la misma app de turnos de riego de test_product.py.
"""
import json
import os
import unittest

import test_product as base
from helpers import write

HOY = base.HOY
producto = base.producto

# HIP-02, la del principal (D-1), según la prueba: {d1} es su diferenciador; {extra}, más filas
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
    def json(self):
        return json.loads(self.p("siguiente", "--json").strip().splitlines()[-1])

    def puerta2(self, texto):
        """Hasta la puerta 2 con otra tabla de hipótesis en 03-validacion.md: devuelve lo que la puerta tiene hoy."""
        self.hasta_puerta2()
        write(self.carpeta / "03-validacion.md", texto)
        return self.p("puerta", "--n", 2)

    def reciclar(self, *sesiones):
        """El juicio de la puerta 2 que recicla esas sesiones, con el valor agregado en reservas."""
        return self.juzgar(2, "reciclar", "--sesion", *sesiones, valores={"P2-1": "reservas"})


# --- #65 · El juez recicla varias sesiones a la vez ---------------------------------------------------------------

class ReciclarVariasTest(Base):
    def setUp(self):
        super().setUp()
        self.hasta_puerta2()

    def test_el_juez_las_recicla_juntas_y_se_reabren_a_la_vez(self):
        self.assertIn("✔ Juicio de la puerta 2 · Producto y negocio", self.reciclar("2a", "2b"))
        paso = self.json()["pasos"][0]
        self.assertEqual((paso["tipo"], paso["veredicto"]), ("puerta", "reciclar"))
        self.assertIn("decidir --puerta 2 --juez", paso["opciones"][0]["comando"])
        salida = self.p("decidir", "--puerta", 2, "--juez")
        self.assertIn("✔ Puerta 2 · Producto y negocio: reciclar las sesiones 2a y 2b (decide el juez)", salida)
        self.assertIn("· Se reabren: 2a, 2b, 2c, 3.", salida)  # con las que dependen de ellas
        datos = self.datos()
        self.assertFalse(any(producto.cerrada(datos, s) for s in ("2a", "2b", "2c", "3")))
        decision = self.datos("decisiones.json")[-1]
        self.assertEqual((decision["decision"], decision["sesion"], decision["sesiones"], decision["por"]),
                         ("reciclar", "2a", ["2a", "2b"], "juez"))
        self.assertIn("El juez la recicló: «Fundamento inventado del juez para la puerta»",
                      producto.texto_sesion(self.carpeta, datos, "2b"))
        siguiente = self.json()
        self.assertEqual([p["sesion"] for p in siguiente["pasos"]], ["2a", "2b"])
        self.assertTrue(siguiente["en_paralelo"])
        self.assertEqual([p["reapertura"] for p in siguiente["pasos"]], [1, 1])
        self.assertIn("reciclar las sesiones 2a y 2b", (self.carpeta / "estado.md").read_text(encoding="utf-8"))

    def test_con_comas_tambien(self):
        self.reciclar("2b,2a")
        salida = self.p("decidir", "--puerta", 2, "--reciclar", "2a,2b")  # las mismas que el juez: no pide --motivo
        self.assertIn("(decide el dueño)", salida)
        self.assertFalse(self.datos("decisiones.json")[-1]["contra_juez"])

    def test_solo_una_va_en_contra_del_juez(self):
        self.reciclar("2a", "2b")
        error = self.falla("decidir", "--puerta", 2, "--reciclar", "2a")
        self.assertIn("El juez dice reciclar", error)
        self.assertIn("agrega --motivo", error)
        salida = self.p("decidir", "--puerta", 2, "--reciclar", "2a", "--motivo", "Primero el valor, luego el precio")
        self.assertIn("reciclar la sesión 2a (decide el dueño)", salida)
        self.assertTrue(self.datos("decisiones.json")[-1]["contra_juez"])
        self.assertTrue(producto.cerrada(self.datos(), "2b"))

    def test_solo_se_reciclan_sesiones_de_la_etapa(self):
        self.assertIn("solo se reciclan sesiones de esta etapa (2a, 2b, 2c, 3): 1c no", self.falla(
            "juicio", "--puerta", 2, "--rubrica", ",".join("%s=cumple" % c for c in producto.claves_rubrica(2)),
            "--veredicto", "reciclar", "--sesion", "1c", "3", "--texto", "Fundamento inventado del juez para la puerta"))
        self.reciclar("3")
        self.assertIn("--reciclar lleva sesiones de esta etapa (2a, 2b, 2c, 3): 1c no.", self.falla(
            "decidir", "--puerta", 2, "--reciclar", "1c", "3", "--motivo", "Una prueba inventada aquí"))

    def test_cada_sesion_se_recicla_una_vez_por_puerta(self):
        self.reciclar("2a", "2b")
        self.p("decidir", "--puerta", 2, "--juez")
        for sesion, archivo in (("2a", None), ("2b", None)):
            self.cerrar(sesion, archivo)
        self.aprobar("2a", "2b")
        self.cerrar("2c")
        self.aprobar("2c")
        self.cerrar("3")
        self.assertIn("la sesión 2b ya se recicló en esta puerta: un reciclaje se aplica una vez por sesión",
                      self.falla("juicio", "--puerta", 2, "--rubrica", "P2-1=reservas," + ",".join(
                          "%s=cumple" % c for c in producto.claves_rubrica(2) if c != "P2-1"), "--veredicto",
                          "reciclar", "--sesion", "2b", "2c", "--texto", "Fundamento inventado del juez para la puerta"))
        self.reciclar("2c")  # la 2c no se recicló todavía

    def test_las_sesiones_de_una_decision(self):
        self.assertEqual(producto.sesiones_de({"sesion": "2a", "sesiones": ["2a", "2b"]}), ["2a", "2b"])
        self.assertEqual(producto.sesiones_de({"sesion": "1c"}), ["1c"])
        self.assertEqual(producto.texto_ajuste({"sesion": None}), "")
        self.assertEqual(producto.texto_ajuste({"sesiones": ["2a", "2b"]}), " las sesiones 2a y 2b")


# --- #66 (a) · Fortalecer un hallazgo de otra sesión ----------------------------------------------------------------

class ReunirTest(Base):
    def test_reune_lleva_las_fuentes_y_las_reglas_del_original(self):
        self.hasta_puerta2()
        favor = self.fuente("demanda", 1, "terceros")
        contra = self.fuente("demanda", 1, "terceros")
        original, _ = self.hallazgo("demanda", favor, "--en-contra", contra[0], "--critico")
        nuevas = self.fuente("validacion", 2, "usuario")
        identificador, salida = self.hallazgo("validacion", nuevas, "--reune", original)
        self.assertIn("· Reúne %s: sus fuentes a favor y en contra, con las reglas de triangulación de la línea "
                      "validacion y la línea demanda." % original, salida)
        self.assertIn("cita ahora %s en su lugar" % identificador, salida)
        registro = producto.Registro(self.carpeta, self.datos()["criterios"])
        hallazgo = registro.hallazgos[identificador]
        self.assertEqual(hallazgo["fuentes"], favor + nuevas)
        self.assertEqual(hallazgo["en_contra"], contra)
        self.assertEqual((hallazgo["reune"], hallazgo["reglas"], hallazgo["critico"]), ([original], ["demanda"], True))
        evaluacion = registro.evaluar(hallazgo)
        self.assertEqual(evaluacion["confianza"], "baja")
        # sigue la regla de la demanda: sin una fuente medida no se triangula
        self.assertIn("falta una fuente de tipo medido (línea demanda)", evaluacion["faltan"])
        self.assertIn(original, registro.hallazgos)  # el original sigue registrado

    def test_reune_sin_reglas_ajenas_no_cambia_la_evaluacion(self):
        self.hasta_puerta2()
        original, _ = self.hallazgo("voz-del-usuario", self.fuente("voz-del-usuario", 2, "usuario"), "--sin-contra",
                                    "nada")
        self.p("confianza", "--hallazgo", original, "--bajar", "baja", "--motivo", "Dos reseñas inventadas y viejas")
        identificador, salida = self.hallazgo("validacion", self.fuente("validacion", 2, "usuario"), "--reune",
                                              original)
        self.assertIn("sus fuentes a favor y en contra y su confianza bajada a mano", salida)
        registro = producto.Registro(self.carpeta, self.datos()["criterios"])
        evaluacion = registro.evaluar(registro.hallazgos[identificador])
        self.assertEqual((evaluacion["independientes"], evaluacion["exige_medido"]), (4, False))
        self.assertEqual(evaluacion["confianza"], "baja")  # la bajada a mano viaja con sus fuentes
        self.assertEqual(registro.hallazgos[identificador]["sin_contra"], "nada")

    def test_reune_pide_un_hallazgo_de_otra_linea(self):
        self.hasta_puerta2()
        propio, _ = self.hallazgo("validacion", self.fuente("validacion", 1), "--sin-contra", "nada")
        error = self.falla("hallazgo", "--linea", "validacion", "--texto", "x", "--fuentes",
                           ",".join(self.fuente("validacion", 1)), "--reune", propio)
        self.assertIn("%s ya es de la línea validacion: súmale las fuentes con `hallazgo --id %s --fuentes S-…`" % (
            propio, propio), error)
        self.assertIn("H-DEM-99 no existe", self.falla("hallazgo", "--linea", "validacion", "--texto", "x",
                                                       "--fuentes", "S-VAL-1", "--reune", "H-DEM-99"))
        self.assertIn("--reune no va", self.falla("hallazgo", "--id", propio, "--fuentes", "S-VAL-1", "--reune",
                                                  "H-DEM-1"))

    def test_la_guia_lo_dice(self):
        validacion = (base.SKILL / "references" / "validacion.md").read_text(encoding="utf-8")
        self.assertIn("## Fortalecer un hallazgo de otra sesión", validacion)
        self.assertIn("cita el nuevo en lugar del original", validacion)
        self.assertIn("--reune H-…", (base.SKILL / "references" / "evidencia.md").read_text(encoding="utf-8"))


# --- #66 (b) · Los extractos de pasadas anteriores no son de esta reapertura ---------------------------------------

class ExtractosReaperturaTest(Base):
    def extracto(self):
        self.sitio += 1
        return self.p("fuente", "--linea", "validacion", "--url", "https://extracto%d.example/x" % self.sitio,
                      "--publicada", "2026-06", "--tipo", "terceros", "--peldano", 1, "--resumen", "Dato inventado",
                      "--mercados", "MX", "--extracto")

    def test_solo_cuenta_los_de_esta_pasada(self):
        self.hasta_puerta2()
        self.reciclar("3")
        self.p("decidir", "--puerta", 2, "--juez")
        self.assertIn("más 1 extracto de búsqueda", self.extracto())
        self.cerrar("3")
        self.reciclar("2c")  # reabre la 2c y, con ella, la 3 otra vez
        self.p("decidir", "--puerta", 2, "--juez")
        self.assertEqual(self.datos()["sesiones"]["3"]["reaperturas"], 2)
        self.assertEqual(len(self.datos()["sesiones"]["3"]["extractos_base"]), 1)
        salida = self.extracto()
        self.assertIn("Fuentes de la línea validacion en esta reapertura: 0", salida)
        self.assertIn("más 1 extracto de búsqueda, que no cuenta como lectura", salida)
        self.assertNotIn("más 2 extractos", salida)

    def test_sin_el_dato_de_antes_cuenta_todos(self):
        self.hasta_puerta2()
        self.reciclar("3")
        self.p("decidir", "--puerta", 2, "--juez")
        self.extracto()
        datos = self.datos()
        del datos["sesiones"]["3"]["extractos_base"]  # una reapertura de antes de #66
        write(self.carpeta / "producto.json", json.dumps(datos))
        self.assertIn("más 2 extractos de búsqueda", self.extracto())


# --- #66 (c) · La confianza de una fila de hipótesis es la de sus hallazgos clave ------------------------------------

class ConfianzaFilaTest(Base):
    def filas(self, hallazgos):
        write(self.carpeta / "03-validacion.md", tabla(hallazgos=hallazgos))
        registro = producto.Registro(self.carpeta, self.datos()["criterios"])
        return {f["id"]: f for f in producto.hipotesis(self.carpeta, registro)}

    def test_un_hallazgo_que_solo_complementa_no_baja_la_fila(self):
        self.hasta_puerta2()
        clave, _ = self.hallazgo("validacion", self.fuente("validacion", 3, "usuario"), "--sin-contra", "nada",
                                 "--critico")
        complemento, _ = self.hallazgo("validacion", self.fuente("validacion", 1), "--sin-contra", "nada")
        fila = self.filas("%s, %s" % (clave, complemento))["HIP-02"]
        self.assertEqual((fila["nivel"], fila["claves"]), (3, [clave]))
        # si el débil también es clave, la fila toma el menor
        debil, _ = self.hallazgo("validacion", self.fuente("validacion", 1), "--sin-contra", "nada", "--critico")
        self.assertEqual(self.filas("%s, %s" % (clave, debil))["HIP-02"]["nivel"], 1)
        # sin ninguno clave, el menor de todos
        self.assertEqual(self.filas(complemento)["HIP-02"]["nivel"], 1)

    def test_la_guia_lo_dice(self):
        validacion = (base.SKILL / "references" / "validacion.md").read_text(encoding="utf-8")
        self.assertIn("la menor de sus **hallazgos clave**", validacion)


class DocumentacionTest(unittest.TestCase):
    def test_las_referencias_dicen_la_regla(self):
        self.assertIn("una vez cada una por puerta", (base.SKILL / "SKILL.md").read_text(encoding="utf-8"))
        self.assertIn("`en_paralelo`", (base.SKILL / "references" / "orquestacion.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
