"""Tests de hb-launch: los CSV de las consolas, los datos sueltos, los umbrales, la medición (sesión 4) y la puerta 3.

Las cifras son inventadas. La medición se prueba desde el punto de partida «medicion», que omite las sesiones 1a a 2.
"""
import tempfile
import unittest
from datetime import date
from pathlib import Path

import test_launch as base
from helpers import write

lanzamiento = base.lanzamiento


def setUpModule():
    base.setUpModule()


class LeerCsv(unittest.TestCase):
    def leer(self, contenido, nombre="metricas.csv"):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / nombre
            if isinstance(contenido, bytes):
                ruta.write_bytes(contenido)
            else:
                ruta.write_text(contenido, encoding="utf-8")
            return lanzamiento.leer_csv_metricas(ruta)

    def test_utf8_con_comas_y_miles(self):
        series, columnas = self.leer('Date,Daily User Installs,Daily User Uninstalls,Total Average Rating\n'
                                     '2026-11-01,10,1,4.5\n"Nov 2, 2026","1,234",2,4.4\n2026-11-03,,—,N/A\n'
                                     'Total,9999,0,0\n')
        self.assertEqual(series["instalaciones"], {"2026-11-01": 10.0, "2026-11-02": 1234.0})
        self.assertEqual(series["desinstalaciones"], {"2026-11-01": 1.0, "2026-11-02": 2.0})
        self.assertEqual(series["nota"], {"2026-11-01": 4.5, "2026-11-02": 4.4})
        self.assertEqual(columnas, {"instalaciones": "Daily User Installs", "desinstalaciones": "Daily User Uninstalls",
                                    "nota": "Total Average Rating"})

    def test_utf16_con_bom_y_tabuladores(self):
        texto = "Date\tInstalls\tCrash rate\n2026-11-01\t1.234,5\t1.5%\n2026-11-02\t20\t0,02\n"
        series, _ = self.leer(texto.encode("utf-16"))
        self.assertEqual(series["instalaciones"], {"2026-11-01": 1234.5, "2026-11-02": 20.0})
        self.assertAlmostEqual(series["tasa_cierres"]["2026-11-01"], 0.015)
        self.assertAlmostEqual(series["tasa_cierres"]["2026-11-02"], 0.02)

    def test_punto_y_coma_decimales_con_coma_y_fechas(self):
        series, columnas = self.leer("Fecha;Instalaciones;Retención D1\n01/11/2026;1234;35,5%\n"
                                     "02/11/2026;10;40\n20261103;5;0,3\n")
        self.assertEqual(columnas["retencion_d1"], "Retención D1")
        self.assertEqual(sorted(series["instalaciones"]), ["2026-11-01", "2026-11-02", "2026-11-03"])
        retencion = series["retencion_d1"]
        self.assertAlmostEqual(retencion["2026-11-01"], 0.355)
        self.assertAlmostEqual(retencion["2026-11-02"], 0.40)  # una tasa mayor que 1 es un porcentaje
        self.assertAlmostEqual(retencion["2026-11-03"], 0.3)

    def test_varias_filas_del_mismo_dia(self):
        series, _ = self.leer("Date,Country,Installs,Rating,D1 retention\n2026-11-01,PE,10,4.0,30\n"
                              "2026-11-01,MX,20,5.0,40\n")
        self.assertEqual(series["instalaciones"], {"2026-11-01": 30.0})  # se suman
        self.assertEqual(series["nota"], {"2026-11-01": 4.5})  # se promedian
        self.assertAlmostEqual(series["retencion_d1"]["2026-11-01"], 0.35)

    def test_errores(self):
        with self.assertRaisesRegex(lanzamiento.Fallo, "ninguna columna conocida"):
            self.leer("Date,Visitas raras\n2026-11-01,3\n")
        with self.assertRaisesRegex(lanzamiento.Fallo, "columna de fecha"):
            self.leer("Installs,Rating\n3,4\n")
        with self.assertRaisesRegex(lanzamiento.Fallo, "está vacío"):
            self.leer("\n\n")

    def test_numeros_y_fechas(self):
        casos = {("1,234", False): 1234.0, ("4,5", False): 4.5, ("1.234,5", False): 1234.5,
                 ("1,234.5", False): 1234.5, ("35%", False): 0.35, ("35", True): 0.35, ("0.35", True): 0.35,
                 ("$12.50", False): 12.5, ("1 234", False): 1234.0, ("n/a", False): None, ("abc", False): None}
        for (texto, tasa), esperado in casos.items():
            valor = lanzamiento.numero_csv(texto, tasa)
            if esperado is None:
                self.assertIsNone(valor, texto)
            else:
                self.assertAlmostEqual(valor, esperado, msg=texto)
        for texto in ("2026-11-03", "2026/11/03", "20261103", "Nov 03, 2026", "03 Nov 2026", "03/11/2026",
                      "03-11-2026"):
            self.assertEqual(lanzamiento.fecha_csv(texto), date(2026, 11, 3), texto)
        self.assertEqual(lanzamiento.fecha_csv("2026-11"), date(2026, 11, 1))
        self.assertIsNone(lanzamiento.fecha_csv("Total"))


class Medicion(base.Base):
    """Una app publicada que solo se mide (encargo --punto medicion): la sesión 4 se abre después de la 0."""

    def setUp(self):
        super().setUp()
        self.sesion0("--punto", "medicion")

    def csv(self, texto, nombre="play.csv"):
        ruta = self.tmp / nombre
        write(ruta, texto)
        return self.p("metricas", "--csv", ruta)

    def umbrales(self):
        self.p("umbral", "--metrica", "instalaciones", "--minimo", "100", "--origen", "encargo", "--texto",
               "Lo que pide el dueño en el encargo")
        self.p("umbral", "--metrica", "nota", "--minimo", "4,5", "--origen", "prd", "--texto",
               "La meta de calidad del PRD")
        self.p("umbral", "--metrica", "desinstalaciones", "--maximo", "5", "--origen", "supuesto", "--texto",
               "Sin datos: un supuesto")
        self.p("umbral", "--metrica", "resenas", "--minimo", "3", "--origen", "linea-base", "--texto",
               "La línea base de la ficha")

    def medir_y_cerrar(self):
        self.p("medir")
        archivo = self.carpeta / ("4-medicion-%s.md" % lanzamiento.hoy().isoformat())
        texto = archivo.read_text(encoding="utf-8")
        texto = texto.replace("<por completar: qué dice cada umbral, qué explica los resultados y qué falta medir>",
                              "La nota bajó por un fallo en el arranque.")
        texto = texto.replace("<por completar: seguir, iterar (tareas para hb-implement, una pasada de la ficha o una "
                              "idea para hb-product) o retirar, con los M-… que lo sostienen>", "Iterar con M-2.")
        archivo.write_text(texto, encoding="utf-8")
        self.p("cerrar", "--sesion", "4")
        return archivo

    def datos_del_periodo(self):
        # Del 2026-11-04 al 2026-12-01 (28 días hasta hoy); lo del 2026-10-01 queda fuera del período
        self.csv("Date,Daily User Installs,Daily User Uninstalls,Total Average Rating\n"
                 "2026-10-01,5000,0,5.0\n2026-11-10,60,2,4.6\n2026-11-30,50,1,4.2\n")

    def test_csv_y_linea_base(self):
        salida = self.csv("Date,Daily User Installs,Total Average Rating\n2026-11-30,10,4.5\n2026-12-01,\"1,234\",4.3\n")
        self.assertIn("✔ D-1 · play.csv: Instalaciones ← «Daily User Installs» (2 días); Nota media ← «Total Average "
                      "Rating» (2 días)", salida)
        datos = self.datos()
        self.assertEqual(datos["metricas"]["cargas"][0]["dias"], ["2026-11-30", "2026-12-01"])
        self.assertEqual(datos["metricas"]["series"]["instalaciones"]["2026-12-01"],
                         {"valor": 1234.0, "origen": "csv", "fuente": None, "carga": "D-1"})
        salida = self.p("metricas", "--linea-base", "--dias", "7")
        self.assertIn("Línea base de los 7 días hasta el 2026-12-01:", salida)
        self.assertIn("Instalaciones: 1 244 (suma, 2 días, CSV de la consola)", salida)
        self.assertIn("Nota media: 4,3 (ultimo, 2 días, CSV de la consola)", salida)
        linea = self.datos()["metricas"]["linea_base"]
        self.assertEqual((linea["desde"], linea["hasta"], linea["valores"]["instalaciones"]),
                         ("2026-11-25", "2026-12-01", 1244.0))
        self.assertIn("No existe", self.falla("metricas", "--csv", self.tmp / "no-hay.csv"))
        write(self.tmp / "malo.csv", "Date,Otra cosa\n2026-11-01,3\n")
        self.assertIn("ninguna columna conocida", self.falla("metricas", "--csv", self.tmp / "malo.csv"))

    def test_sin_metricas(self):
        self.assertIn("Sin métricas cargadas", self.p("metricas"))

    def test_dato_suelto(self):
        self.assertIn("--origen ficha", self.falla("metricas", "--metrica", "nota", "--valor", "4,2"))
        self.assertIn("--origen ficha", self.falla("metricas", "--metrica", "nota", "--valor", "4,2", "--origen",
                                                   "csv"))
        self.assertIn("cita su fuente", self.falla("metricas", "--metrica", "nota", "--valor", "4,2", "--origen",
                                                   "ficha"))
        self.assertIn("--metrica lleva", self.falla("metricas", "--metrica", "estrellas", "--valor", "4"))
        self.assertIn("--metrica lleva --valor", self.falla("metricas", "--metrica", "nota"))
        self.assertIn("no es un número", self.falla("metricas", "--metrica", "nota", "--valor", "mucho", "--origen",
                                                    "manual"))
        self.assertIn("--fecha va como", self.falla("metricas", "--metrica", "nota", "--valor", "4", "--origen",
                                                    "manual", "--fecha", "ayer"))
        fuente = self.fuente("4", "tienda", fecha=None)
        self.assertIn("✔ Nota media = 4,2 (2026-11-20, ficha pública)", self.p(
            "metricas", "--metrica", "nota", "--valor", "4,2", "--origen", "ficha", "--fuente", fuente, "--fecha",
            "2026-11-20"))
        self.p("metricas", "--metrica", "retencion_d7", "--valor", "25%", "--origen", "manual")
        series = self.datos()["metricas"]["series"]
        self.assertEqual(series["nota"]["2026-11-20"]["fuente"], fuente)
        self.assertAlmostEqual(series["retencion_d7"]["2026-12-01"]["valor"], 0.25)

    def test_umbral_validaciones(self):
        self.assertIn("--metrica lleva", self.falla("umbral", "--metrica", "estrellas", "--minimo", "4"))
        self.assertIn("uno de los dos", self.falla("umbral", "--metrica", "nota", "--origen", "prd", "--texto",
                                                   "La meta del PRD"))
        self.assertIn("uno de los dos", self.falla("umbral", "--metrica", "nota", "--minimo", "4", "--maximo", "5",
                                                   "--origen", "prd", "--texto", "La meta del PRD"))
        self.assertIn("--origen", self.falla("umbral", "--metrica", "nota", "--minimo", "4", "--texto",
                                             "La meta del PRD"))
        self.assertIn("--texto", self.falla("umbral", "--metrica", "nota", "--minimo", "4", "--origen", "prd",
                                            "--texto", "PRD"))
        self.assertIn("no es un número", self.falla("umbral", "--metrica", "nota", "--minimo", "alto", "--origen",
                                                    "prd", "--texto", "La meta del PRD"))
        self.assertIn("✔ U-1 · Retención al día 1 ≥ 30 % (el PRD de hb-product)", self.p(
            "umbral", "--metrica", "retencion_d1", "--minimo", "30", "--origen", "prd", "--texto", "La meta del PRD"))
        self.p("umbral", "--metrica", "retencion_d1", "--minimo", "30%", "--origen", "prd", "--texto",
               "La meta del PRD")
        self.assertAlmostEqual(self.datos()["umbrales"]["U-2"]["minimo"], 0.3)
        self.assertIn("U-1 quitado", self.p("umbral", "--quitar", "u-1"))
        self.assertEqual([u["id"] for u in lanzamiento.umbrales_vigentes(self.datos())], ["U-2"])
        self.assertIn("No existe el umbral", self.falla("umbral", "--quitar", "U-9"))

    def test_medir_cumple_incumple_y_sin_dato(self):
        self.assertIn("No hay umbrales", self.falla("medir"))
        self.umbrales()
        self.datos_del_periodo()
        salida = self.p("medir")
        self.assertIn("✔ Medición 4-2026-12-01: M-1 cumple, M-2 incumple, M-3 cumple, M-4 sin-dato", salida)
        filas = {f["id"]: f for f in self.datos()["mediciones"][0]["filas"]}
        self.assertEqual((filas["M-1"]["valor"], filas["M-1"]["dias_con_dato"]), (110.0, 2))  # sin lo de octubre
        self.assertEqual(filas["M-2"]["valor"], 4.2)  # la nota: el último valor del período
        self.assertEqual((filas["M-1"]["desde"], filas["M-1"]["hasta"]), ("2026-11-04", "2026-12-01"))
        self.assertIsNone(filas["M-4"]["valor"])
        texto = self.leer("4-medicion-2026-12-01.md")
        self.assertIn("| M-1 | U-1 | Instalaciones | 110 | ≥ 100 | 2 | CSV de la consola | ✔ cumple |", texto)
        self.assertIn("| M-2 | U-2 | Nota media | 4,2 | ≥ 4,5 | 2 | CSV de la consola | ✖ incumple |", texto)
        self.assertIn("| M-4 | U-4 | Reseñas nuevas | — | ≥ 3 | 0 | — | sin dato |", texto)
        self.assertIn("- 4 · Medición 2026-12-01: abierta", self.leer("estado.md"))

    def test_medir_conserva_el_texto_del_autor_y_el_periodo(self):
        self.umbrales()
        self.datos_del_periodo()
        self.p("medir")
        archivo = self.carpeta / "4-medicion-2026-12-01.md"
        texto = archivo.read_text(encoding="utf-8").replace(
            "<por completar: qué dice cada umbral, qué explica los resultados y qué falta medir>",
            "Lectura escrita por el analista.")
        archivo.write_text(texto, encoding="utf-8")
        self.p("metricas", "--metrica", "resenas", "--valor", "4", "--origen", "manual")
        self.p("medir", "--dias", "7", "--hasta", "2026-12-01")
        texto = archivo.read_text(encoding="utf-8")
        self.assertIn("Lectura escrita por el analista.", texto)
        self.assertEqual(texto.count("<!-- hb-launch:medicion -->"), 1)
        filas = {f["id"]: f for f in self.datos()["mediciones"][0]["filas"]}
        self.assertEqual(len(self.datos()["mediciones"]), 1, "la medición abierta se recalcula")
        self.assertEqual(filas["M-4"]["estado"], "cumple")
        self.assertEqual((filas["M-1"]["valor"], filas["M-1"]["estado"]), (50.0, "incumple"))  # solo 7 días
        self.assertIn("--hasta va como", self.falla("medir", "--hasta", "ayer"))

    def test_cerrar_la_4_y_la_puerta_3(self):
        self.umbrales()
        self.datos_del_periodo()
        self.p("medir")
        self.assertIn("4-medicion-2026-12-01.md:", self.falla("cerrar", "--sesion", "4"))
        self.medir_y_cerrar()
        self.assertIn("espera la decisión de la puerta 3", self.falla("medir"))
        paso = self.siguiente()
        self.assertEqual((paso["tipo"], paso["pasos"][0]["puerta"]), ("juicio", 3))
        self.assertEqual([c["id"] for c in paso["pasos"][0]["rubrica"]][-3:], ["P3-1", "P3-2", "P3-3"])
        self.assertIn("- 4 · Medición 2026-12-01: cerrada, esperando al juez", self.leer("estado.md"))
        self.assertIn("seguir con umbrales incumplidos (M-2) no se sigue de la medición", self.juicio_falla(3))
        self.assertIn("en la puerta 3 el veredicto es seguir, iterar, retirar", self.juicio_falla(3, "pausar"))
        # Retirar: solo con M-… incumplidos contra umbrales que no son supuestos
        self.assertIn("retirar lleva --metricas", self.juicio_falla(3, "retirar"))
        self.assertIn("M-4 está sin-dato", self.juicio_falla(3, "retirar", "--metricas", "M-4"))
        self.assertIn("M-1 está cumple", self.juicio_falla(3, "retirar", "--metricas", "M-1"))
        self.assertIn("M-9 no es de la medición actual", self.juicio_falla(3, "retirar", "--metricas", "M-9"))
        self.juicio(3, "iterar")
        self.p("decidir", "--puerta", 3, "--juez")
        paso = self.siguiente()
        self.assertEqual((paso["tipo"], paso["desde"]), ("espera", "2026-12-29"))
        self.assertIn("Siguiente paso: medir desde el 2026-12-29", self.p("siguiente"))
        self.assertIn("Medición: Iterar", self.leer("reporte.html"))
        # Al llegar la fecha, la sesión 4 se abre otra vez y los M-… siguen contando
        self.hoy("2026-12-29")
        paso = self.siguiente()
        self.assertEqual([p["sesion"] for p in paso["pasos"]], ["4"])
        salida = self.p("medir")
        self.assertIn("✔ Medición 4-2026-12-29: M-5", salida)
        self.assertTrue((self.carpeta / "4-medicion-2026-12-29.md").is_file())

    def test_iterar_pide_algo_incumplido(self):
        self.p("umbral", "--metrica", "instalaciones", "--minimo", "10", "--origen", "encargo", "--texto",
               "Lo que pide el dueño")
        self.datos_del_periodo()
        self.medir_y_cerrar()
        self.assertIn("iterar pide un umbral incumplido o un criterio con reservas", self.juicio_falla(3, "iterar"))
        self.juicio(3, "iterar", P3_3="reservas")

    def test_retirar_con_evidencia_y_en_el_modo_guiado(self):
        self.umbrales()
        self.datos_del_periodo()
        self.medir_y_cerrar()
        self.assertIn("M-3 está cumple", self.juicio_falla(3, "retirar", "--metricas", "M-3"))
        self.juicio(3, "retirar", "--metricas", "m-2")
        self.assertIn("El juez dice retirar", self.falla("decidir", "--puerta", 3, "--iterar"))
        self.p("decidir", "--puerta", 3, "--juez")
        decision = self.datos()["decisiones"][-1]
        self.assertEqual((decision["decision"], decision.get("a_confirmar")), ("retirar", None))
        self.assertIn("Decidido: retirar la app", self.p("siguiente"))
        paso = self.siguiente()
        self.assertEqual((paso["tipo"], paso["estado_final"], paso["requiere_persona"]), ("fin", "retirar", True))
        self.assertIn("Medición: Retirar", self.leer("reporte.html"))


class MedicionSupuesto(base.Base):
    """Un retiro nunca se apoya en un umbral supuesto."""

    def test_retirar_contra_un_supuesto(self):
        self.sesion0("--punto", "medicion")
        self.p("umbral", "--metrica", "instalaciones", "--minimo", "1000", "--origen", "supuesto", "--texto",
               "Sin datos del dueño")
        write(self.tmp / "play.csv", "Date,Installs\n2026-11-30,5\n")
        self.p("metricas", "--csv", self.tmp / "play.csv")
        self.p("medir")
        archivo = self.carpeta / "4-medicion-2026-12-01.md"
        texto = archivo.read_text(encoding="utf-8")
        archivo.write_text(texto.replace("<por completar", "completado"), encoding="utf-8")
        self.p("cerrar", "--sesion", "4")
        self.assertIn("M-1 mide contra un umbral supuesto (U-1)", self.juicio_falla(3, "retirar", "--metricas", "M-1"))

    def test_medir_pide_la_sesion_0(self):
        self.detectar()
        self.assertIn("Antes va la sesión 0", self.falla("medir"))


class RetirarAutonomo(base.Base):
    """En el modo autónomo, el juez puede recomendar retirar; retirarla de la tienda lo confirma el dueño."""

    encargo_args = base.ENCARGO + ("--modo", "autonomo", "--punto", "medicion")

    def test_retirar_queda_a_confirmar(self):
        self.sesion0()
        self.p("umbral", "--metrica", "instalaciones", "--minimo", "1000", "--origen", "encargo", "--texto",
               "Lo que pide el dueño")
        write(self.tmp / "play.csv", "Date,Installs\n2026-11-30,5\n")
        self.p("metricas", "--csv", self.tmp / "play.csv")
        self.p("medir")
        archivo = self.carpeta / "4-medicion-2026-12-01.md"
        archivo.write_text(archivo.read_text(encoding="utf-8").replace("<por completar", "completado"),
                           encoding="utf-8")
        self.p("cerrar", "--sesion", "4")
        self.juicio(3, "retirar", "--metricas", "M-1")
        paso = self.siguiente()
        self.assertEqual((paso["tipo"], paso["quien"]), ("decision", "orquestador"))
        self.assertIn("✔ Puerta 3 · Medición: retirar (decide el juez) · a confirmar por el dueño",
                      self.p("decidir", "--puerta", 3, "--juez"))
        self.assertIn("El juez recomienda retirar la app", self.p("siguiente"))
        paso = self.siguiente()
        self.assertEqual((paso["tipo"], paso["estado_final"], paso["requiere_persona"]), ("fin", "retirar", True))
        self.assertIn("El juez recomienda retirar", paso["motivo"])
        # El dueño confirma (o reabre la puerta): nada más se decide sobre ella
        self.assertIn("La puerta 3 no espera una decisión ahora", self.falla("decidir", "--puerta", 3, "--iterar"))
        self.p("decidir", "--puerta", 3, "--retirar", "Las instalaciones no llegan al mínimo")
        decision = self.datos()["decisiones"][-1]
        self.assertEqual((decision["por"], decision["motivo"]), ("dueño", "Las instalaciones no llegan al mínimo"))
        self.assertIn("Decidido: retirar la app (Las instalaciones no llegan al mínimo)", self.p("siguiente"))


if __name__ == "__main__":
    unittest.main()
