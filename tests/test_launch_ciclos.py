"""Tests de hb-launch: el ciclo de una versión nueva hasta «listo para publicar», el alcance por variante, la web
sin señales, las tareas al actualizar una fila, la ficha publicada sin fuentes duplicadas y los campos opcionales.
"""
import unittest

import test_launch as base
from helpers import write

lanzamiento = base.lanzamiento


def setUpModule():
    base.setUpModule()


class VersionNueva(base.Base):
    def subir_version(self):
        toml = self.proyecto / "gradle" / "libs.versions.toml"
        toml.write_text(toml.read_text(encoding="utf-8").replace('"1.4.0"', '"1.5.0"'), encoding="utf-8")
        self.detectar()

    def test_la_version_nueva_llega_a_listo_para_publicar(self):
        self.listo()
        self.p("publicar", "--tienda", "google-play", "--pista", "produccion")
        self.assertEqual(self.siguiente()["tipo"], "espera")
        self.subir_version()
        # Antes del ciclo, siguiente lo pide (en texto y en JSON)
        paso = self.siguiente()
        self.assertEqual((paso["tipo"], paso["quien"], paso["requiere_persona"]), ("ciclo", "orquestador", False))
        self.assertIn("ciclo", paso["pasos"][0]["comando"])
        self.assertIn("empieza su ciclo", self.p("siguiente"))
        self.p("ciclo")
        self.assertNotEqual(self.siguiente()["tipo"], "ciclo")
        # El ciclo de la versión nueva: 1b, 1d, puerta 1, la 2 y la puerta 2
        self.sesion_1b()
        self.sesion_1d()
        self.juicio(1)
        self.p("decidir", "--puerta", 1, "--juez")
        self.sesion_2()
        self.juicio(2)
        self.p("decidir", "--puerta", 2, "--juez")
        paso = self.siguiente()
        self.assertEqual((paso["tipo"], paso["estado_final"]), ("fin", "listo-para-publicar"))
        self.p("publicar", "--tienda", "google-play", "--pista", "produccion")
        self.assertEqual(len(self.datos()["publicaciones"]), 2)
        self.assertEqual(self.siguiente()["tipo"], "espera")

    def test_la_api_autorizada_publica_tambien_la_version_nueva(self):
        self.encargo_args = base.ENCARGO + ("--publica", "api", "--autoriza-api", "si", "--comando-publicar",
                                            "fastlane supply --track internal")
        self.listo()
        self.p("publicar", "--tienda", "google-play", "--pista", "interna", "--por", "api")
        self.subir_version()
        self.p("ciclo")
        self.sesion_1b()
        self.sesion_1d()
        self.juicio(1)
        self.p("decidir", "--puerta", 1, "--juez")
        self.sesion_2()
        self.juicio(2)
        self.p("decidir", "--puerta", 2, "--juez")
        self.assertEqual(self.siguiente()["tipo"], "publicacion")


class AlcancePorVariante(unittest.TestCase):
    def test_configuraciones_de_un_sabor(self):
        tipos = ["release", "debug", "qa"]
        casos = {"implementation": "publicada", "releaseImplementation": "publicada", "debugImplementation":
                 "depuracion", "freeDebugImplementation": "depuracion", "paidQaApi": "depuracion",
                 "freeImplementation": "publicada", "freeReleaseImplementation": "publicada",
                 "testImplementation": "pruebas", "freeDebugCompileOnly": "build", "ksp": "build"}
        for conf, esperado in casos.items():
            self.assertEqual(lanzamiento.alcance(conf, tipos), esperado, conf)


class WebSinSenales(base.Base):
    fixture = "android-simple"

    def test_un_package_json_de_herramientas_no_es_una_app_web(self):
        write(self.proyecto / "package.json", '{"name": "herramientas", "devDependencies": {"prettier": "3.0.0"}}')
        self.detectar()
        plataformas = [a["plataforma"] for a in self.datos()["deteccion"]["apps"]]
        self.assertNotIn("web", plataformas)

    def test_con_un_framework_web_si(self):
        write(self.proyecto / "package.json", '{"name": "sitio", "dependencies": {"react-dom": "18.0.0"}}')
        self.detectar()
        plataformas = [a["plataforma"] for a in self.datos()["deteccion"]["apps"]]
        self.assertIn("web", plataformas)


class FilasYTareas(base.Base):
    def setUp(self):
        super().setUp()
        self.sesion0()

    def test_actualizar_una_fila_a_codigo_crea_su_tarea(self):
        oficial = self.fuente()
        self.p("cumplimiento", "--tienda", "google-play", "--tema", "permisos", "--elemento", "AD_ID", "--estado",
               "cumple", "--fuentes", oficial)
        salida = self.p("cumplimiento", "--id", "C-1", "--estado", "bloqueante", "--correccion",
                        "Quitar el permiso AD_ID", "--urgencia", "alta", "--donde", "codigo")
        self.assertIn("tarea T-1 para hb-implement", salida)
        datos = self.datos()
        self.assertEqual(datos["filas"]["C-1"]["tarea"], "T-1")
        self.assertTrue(datos["tareas"]["T-1"]["bloquea"])
        # Pasar a riesgo no crea otra tarea: la que hay deja de bloquear
        self.assertNotIn("tarea T-", self.p("cumplimiento", "--id", "C-1", "--estado", "riesgo"))
        datos = self.datos()
        self.assertEqual(list(datos["tareas"]), ["T-1"])
        self.assertFalse(datos["tareas"]["T-1"]["bloquea"])


class FichaPublicada(base.Base):
    def test_la_misma_url_no_duplica_la_fuente(self):
        self.detectar()
        url = "https://play.google.com/store/apps/details?id=com.ejemplo.cartelera"
        self.p("tienda", "--tienda", "google-play", "--url", url, "--nota", "4,1")
        self.p("tienda", "--tienda", "google-play", "--url", url, "--nota", "4,3")
        fuentes = [f for f in self.datos()["fuentes"].values() if f.get("url") == url]
        self.assertEqual(len(fuentes), 1)
        self.assertIn("nota 4,3", fuentes[0]["resumen"])


class CamposOpcionales(base.Base):
    def test_las_notas_vacias_no_bloquean_la_ficha(self):
        self.sesion0()
        texto = lanzamiento.ficha_inicial(self.datos(), "es-419")
        self.assertIn("<!-- opcional", texto)
        self.assertIn("<por completar: hasta 4000 caracteres>", texto)
        write(self.carpeta / "ficha" / "es-419.md", self.ficha_completa() + "\n### Notas de la versión\n\n"
              "<!-- opcional: hasta 500 caracteres; si no aplica, déjalo vacío -->\n")
        campos = lanzamiento.leer_ficha(self.carpeta / "ficha" / "es-419.md")["google-play"]
        self.assertEqual(campos["notas"], "")
        errores = [t for nivel, t in lanzamiento.revisar_texto_ficha("google-play", campos, self.datos())
                   if nivel == "error"]
        self.assertEqual(errores, [])


if __name__ == "__main__":
    unittest.main()
