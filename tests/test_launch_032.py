"""Tests de hb-launch 0.3.2: lo que salió de la tercera prueba real.

Los assets simulados dentro de carpetas mocks, el conteo de observaciones, el texto del revisor de la sesión 2, las
fuentes que `listar juez` encuentra en los entregables, las tareas por la sesión que las creó, `checklist --ver` sin
error, el estado de `listar revisiones`, la contradicción entre la declaración y la política y los servicios que
reciben datos con una declaración vacía, DataStore como SharedPreferences, la atribución parcial, corregir el archivo de
una lectura, responder un hallazgo, la urgencia de una fila que sigue a su tarea, las novedades de la ficha, el supuesto
de documentos con una URL editable, una mejora nueva decidida en la misma llamada y el conteo del relleno.
"""
import unittest

import test_launch as base
from helpers import write

lanzamiento = base.lanzamiento


def setUpModule():
    base.setUpModule()


def ids(texto):
    return texto.split(" · ")[0].replace("✔", "").strip()


class Deteccion(base.Base):
    def test_assets_simulados_dentro_de_una_carpeta_mocks(self):
        write(self.proyecto / "app/src/main/assets/mocks/movie/123.json", "{}\n")
        write(self.proyecto / "app/src/main/assets/fuentes/roboto.ttf", "x")
        self.detectar()
        riesgos = {r["clave"]: r for r in self.datos()["deteccion"]["riesgos_codigo"]}
        self.assertEqual(riesgos["assets-simulados"]["archivos"], ["app/src/main/assets/mocks/movie/123.json"])

    def test_assets_reales_no_son_riesgo(self):
        write(self.proyecto / "app/src/main/assets/fuentes/roboto.ttf", "x")
        write(self.proyecto / "app/src/debug/assets/mocks/movie.json", "{}\n")
        self.detectar()
        self.assertNotIn("assets-simulados", {r["clave"] for r in self.datos()["deteccion"]["riesgos_codigo"]})

    def test_atribucion_parcial(self):
        write(self.proyecto / "app/src/main/java/com/ejemplo/peliculas/ui/AcercaDeScreen.kt",
              'Text("Data provided by TheMovieDB")\n')
        self.sesion0()
        brecha = self.datos()["brechas"]["sin-atribucion:tmdb"]
        self.assertIn("la interfaz ya nombra a TMDB (The Movie Database) (app/src/main/java/com/ejemplo/peliculas/ui/"
                      "AcercaDeScreen.kt), pero no se encontró el aviso", brecha["texto"])


class Observaciones(unittest.TestCase):
    def test_cuenta_solo_la_secuencia(self):
        contar = lanzamiento.contar_observaciones
        self.assertEqual(contar("1) Falta S-3 (de la 1a). 2) El título mide 28) caracteres. 3) Otra."), 3)
        self.assertEqual(contar("a) Una nota. b) Otra (S-4). c) La última."), 3)
        self.assertEqual(contar("Una sola nota sin numerar"), 1)
        self.assertEqual(contar("1) Una. 5) No sigue."), 1)


class Revision(base.Base):
    def test_el_revisor_de_la_2_lee_todos_los_entregables(self):
        self.hasta_p1()
        self.juicio(1)
        self.p("decidir", "--puerta", 1, "--juez")
        self.escribir_entregables()
        self.p("cerrar", "--sesion", "2")
        texto = next(p for p in self.siguiente()["pasos"] if p.get("tipo") == "revision")["texto"]
        self.assertIn("Lee el entregable (ficha/, legal/ con legal/notas.md y formularios/)", texto)
        self.assertIn("lanzamiento.py checklist --ver --carpeta", texto)
        self.assertIn("references/ficha.md", texto)

    def test_mensaje_de_la_revision(self):
        self.sesion0()
        self.sesion_1c(aprobar=False)
        salida = self.p("revision", "--sesion", "1c", "--resultado", "aprobada", "--observaciones",
                        "a) Una nota (S-1). b) Otra.")
        self.assertIn("(ronda 1, 2 observaciones guardadas)", salida)

    def test_estado_de_las_revisiones(self):
        self.sesion0()
        self.assertIn("1c · Medición: sin cerrar", self.p("listar", "revisiones", "--sesion", "1c"))
        self.sesion_1c(aprobar=False)
        self.assertIn("cerrada: espera su primera revisión", self.p("listar", "revisiones", "--sesion", "1c"))
        self.p("revision", "--sesion", "1c", "--resultado", "devuelta", "--observaciones", "1) Falta la fuente.")
        self.assertIn("reabierta para corregir lo de la ronda 1 (devuelta)",
                      self.p("listar", "revisiones", "--sesion", "1c"))
        self.p("cerrar", "--sesion", "1c")
        self.assertIn("cerrada otra vez: espera la ronda 2", self.p("listar", "revisiones", "--sesion", "1c"))


class Juez(base.Base):
    def test_listar_juez_encuentra_las_fuentes_de_los_entregables(self):
        self.sesion0()
        solo_entregable = self.fuente("1c")
        self.investigar()
        write(self.carpeta / "1-medicion.md", "# 1c\n\nEl plan de medición con U-1 (umbral de %s).\n" %
              solo_entregable)
        self.sesion_1d()
        salida = self.p("listar", "juez", "--puerta", 1)
        self.assertIn("Juicios anteriores de esta puerta: ninguno", salida)
        citadas = salida.split("Fuentes oficiales citadas")[1]
        self.assertIn("%s · 2026-11-01" % solo_entregable, citadas)

    def test_checklist_ver_no_es_un_error(self):
        self.hasta_p2()
        salida = self.p("checklist", "--ver")
        self.assertIn("K1", salida)


class Tareas(base.Base):
    def test_la_tarea_recuerda_la_sesion_que_la_creo(self):
        self.hasta_p1()
        self.juicio(1)
        self.p("decidir", "--puerta", 1, "--juez")
        t1 = ids(self.p("tarea", "--texto", "Mostrar las licencias en la app", "--motivo", "Pedido de legal"))
        self.assertEqual(self.datos()["tareas"][t1]["sesion"], "2")
        self.assertIn(t1, self.p("listar", "tareas", "--sesion", "2"))

    def test_la_urgencia_de_la_fila_sigue_a_su_tarea(self):
        self.sesion0()
        oficial = self.fuente()
        salida = self.p("cumplimiento", "--tema", "otro", "--estado", "riesgo", "--fuentes", oficial,
                        "--correccion", "Quitar el registro de red en la versión publicada", "--urgencia", "media",
                        "--donde", "codigo")
        fila = next(iter(self.datos()["filas"].values()))
        self.assertIn(fila["tarea"], salida)
        salida = self.p("cumplimiento", "--id", fila["id"], "--urgencia", "alta", "--nota",
                        "La política vigente ya lo exige")
        self.assertIn("urgencia de %s" % fila["tarea"], salida)
        self.assertEqual(self.datos()["tareas"][fila["tarea"]]["urgencia"], "alta")


class DeclaracionYPolitica(base.Base):
    def test_contradiccion_y_receptores(self):
        self.sesion0()
        write(self.carpeta / "fuentes/publicada.md", "# Privacidad\n\nInformación recopilada automáticamente: datos "
                                                    "de conexión a internet.\n\nNo recopilamos datos personales.\n")
        self.p("declaracion", "--politica", "fuentes/publicada.md")
        self.p("declaracion", "--tienda", "google-play", "--datos", "ninguno")
        brechas = self.datos()["brechas"]
        self.assertIn("Información recopilada automáticamente: datos de conexión a internet.",
                      brechas["contradiccion:google-play"]["texto"])
        self.assertTrue(brechas["contradiccion:google-play"]["abierta"])
        self.assertIn("TMDB (The Movie Database) recibe en cada llamada al menos la IP", brechas["receptores:google-play"]["texto"])

    def test_una_politica_que_niega_no_contradice(self):
        self.sesion0()
        write(self.carpeta / "fuentes/publicada.md", "# Privacidad\n\nNo recopilamos ningún dato.\n")
        self.p("declaracion", "--politica", "fuentes/publicada.md")
        self.p("declaracion", "--tienda", "google-play", "--datos", "ninguno")
        self.assertNotIn("contradiccion:google-play", self.datos()["brechas"])

    def test_datastore_cuenta_como_shared_preferences(self):
        self.sesion0()
        self.assertTrue(any(a["tipo"] == "DataStore" for a in self.datos()["deteccion"]["almacenamiento"]))
        write(self.carpeta / "fuentes/publicada.md", "# Privacidad\n\nGuardamos tus ajustes con SharedPreferences.\n")
        self.p("declaracion", "--politica", "fuentes/publicada.md")
        self.assertNotIn("politica-de-mas:shared-preferences", self.datos()["brechas"])


class CorregirLoRegistrado(base.Base):
    def test_el_archivo_de_una_lectura(self):
        self.sesion0()
        s1 = self.fuente("1b", "codigo", fecha=None)
        self.p("fuente", "--id", s1, "--archivo", "app/src/main/Api.kt:42")
        fuente = self.datos()["fuentes"][s1]
        self.assertEqual(fuente["url"], "app/src/main/Api.kt:42")
        self.assertEqual(fuente["historial"][0]["campo"], "archivo")
        s2 = self.fuente()
        self.assertIn("solo una lectura del código", self.falla("fuente", "--id", s2, "--archivo", "app/X.kt"))

    def test_responder_un_hallazgo(self):
        self.sesion0()
        s1 = self.fuente("1a", "tienda", fecha=None)
        h1 = ids(self.p("hallazgo", "--sesion", "1a", "--texto", "Los mocks van en el paquete", "--fuentes", s1,
                        "--para", "1b"))
        self.p("hallazgo", "--id", h1, "--respuesta", "Lo cubre C-14")
        self.assertIn("respuesta (", self.p("listar", "hallazgos"))
        self.assertFalse(self.datos()["hallazgos"][h1].get("obsoleto"))


class Ficha(base.Base):
    PAGINA = """<html><head>
<script type="application/ld+json">{"@context": "https://schema.org", "@type": "SoftwareApplication",
 "name": "Cartelera", "description": "Estrenos.", "applicationCategory": "ENTERTAINMENT",
 "author": {"@type": "Organization", "name": "Ejemplo"}}</script>
<meta itemprop="description" content="Estrenos.">
</head><body><div data-g-id="description">Mira los estrenos.</div>
<section><div>What's new</div><div itemprop="description">Corrección de errores.</div></section>
<a href="https://docs.google.com/document/d/abc/edit" aria-label="Privacy Policy">Privacy Policy</a>
</body></html>"""

    def test_novedades_y_documentos_con_url_editable(self):
        self.detectar()
        pagina = self.tmp / "ficha.html"
        write(pagina, self.PAGINA)
        self.p("tienda", "--tienda", "google-play", "--html", pagina)
        self.assertEqual(self.datos()["publicadas"]["google-play"]["novedades"], "Corrección de errores.")
        self.p("encargo", "--modo", "autonomo", "--supuestos")
        self.assertEqual(self.datos()["encargo"]["documentos_url"], "sin definir")
        supuesto = next(x for x in self.datos()["supuestos"] if x["clave"] == "documentos_url")
        self.assertIn("URL editable", supuesto["motivo"])

    def test_mejora_nueva_decidida_en_la_misma_llamada(self):
        self.sesion0()
        s1 = self.fuente("1a", "oficial")
        salida = self.p("visibilidad", "--nueva", "Las capturas muestran el splash", "--tema", "graficos",
                        "--prioridad", "alta", "--propuesta", "Rehacer las capturas", "--ficha", "--fuentes", s1)
        ident = ids(salida.splitlines()[0])
        mejora = next(v for v in self.datos()["visibilidad"].values() if v["id"] == ident)
        self.assertEqual(mejora["decision"]["tipo"], "ficha")

    def test_el_aviso_de_relleno_dice_cuanto(self):
        self.sesion0()
        texto = " ".join(["peliculas estrenos cartelera horarios funciones salas ciudad cines semana"] * 7)
        problemas = lanzamiento.revisar_texto_ficha("google-play", {"descripcion": texto}, self.datos())
        self.assertTrue(any("cartelera ×7" in t and "de las 63 palabras" in t for _, t in problemas), problemas)


if __name__ == "__main__":
    unittest.main()
