"""Tests de hb-launch 0.3.1: lo que salió de la segunda prueba real.

El texto del juez en las sesiones que reabre un reciclaje (también las dependientes) y en la etapa siguiente cuando
sigue con reservas, los textos del revisor y del juez, `listar` (vacíos, filtros y lo que trae `listar juez`), ver y
corregir una fila de la matriz, el motivo de una tarea, las lecturas del código del mismo archivo, la propuesta
corregida de una mejora, la línea base sin datos, `--carpeta` antes del comando, la detección nueva (botones que
prometen, assets simulados y lo que la política describe sin que el código lo tenga), la ficha por idioma, los
servicios que reciben datos y quién resuelve cada falta del checklist.
"""
import unittest

import test_launch as base
from helpers import write

lanzamiento = base.lanzamiento


def setUpModule():
    base.setUpModule()


def ids(texto):
    return texto.split(" · ")[0].replace("✔", "").strip()


class TextoDelJuez(base.Base):
    """Lo que pide el juez llega a cada sesión que reabre y a la etapa siguiente."""

    def test_la_dependiente_reciclada_recibe_el_texto_del_juez(self):
        self.hasta_p1()
        self.juicio(1, "reciclar", "--sesion", "1b", P1_3="reservas")
        self.p("decidir", "--puerta", 1, "--juez")
        self.p("cerrar", "--sesion", "1b")
        revision = next(p for p in self.siguiente()["pasos"] if p.get("tipo") == "revision")
        self.assertIn("Vuelve reciclada por el juez de la puerta 1: comprueba primero que se resolvió lo que pidió "
                      "(«Fundamento inventado del juez", revision["texto"])
        self.aprobar("1b")
        paso = self.siguiente()
        self.assertEqual([p["sesion"] for p in paso["pasos"]], ["1d"])
        self.assertIn("Reapertura por el juez de la puerta 1 (recicló la 1b y esta depende de ella): Fundamento "
                      "inventado del juez", paso["pasos"][0]["texto"])

    def test_seguir_con_reservas_llega_a_la_sesion_2(self):
        self.hasta_p1()
        self.juicio(1, "seguir", P1_3="reservas")
        self.p("decidir", "--puerta", 1, "--juez")
        texto = self.siguiente()["pasos"][0]["texto"]
        self.assertIn("El juez de la puerta 1 siguió con reservas en P1-3. Lo que dejó para esta etapa", texto)
        self.assertIn("Los archivos ya existen con su plantilla", texto)

    def test_seguir_sin_reservas_no_agrega_nada(self):
        self.hasta_p1()
        self.juicio(1)
        self.p("decidir", "--puerta", 1, "--juez")
        self.assertNotIn("Lo que dejó para esta etapa", self.siguiente()["pasos"][0]["texto"])

    def test_reabrir_una_pausa_sugiere_reabrir_la_sesion(self):
        self.hasta_p1()
        self.juicio(1, "pausar", P1_4="no")
        self.p("decidir", "--puerta", 1, "--juez")
        self.assertIn("reabrir --sesion 2", self.p("decidir", "--puerta", 1, "--reabrir"))


class TextosDeRevisionYJuez(base.Base):
    def test_el_revisor_recibe_sus_comandos_uno_por_uno(self):
        self.sesion0()
        self.sesion_1c(aprobar=False)
        texto = next(p for p in self.siguiente()["pasos"] if p.get("tipo") == "revision" and p["sesion"] == "1c")[
            "texto"]
        self.assertIn("lanzamiento.py listar umbrales --carpeta", texto)
        self.assertIn("listar fuentes --sesion 1c --carpeta", texto)
        self.assertNotIn("cumplimiento --comparar", texto)
        self.assertIn("una fila mal clasificada", texto)
        self.assertIn("ni leas estado.md", texto)

    def test_la_revision_confirma_la_ronda_y_las_observaciones(self):
        self.sesion0()
        self.sesion_1c(aprobar=False)
        salida = self.p("revision", "--sesion", "1c", "--resultado", "devuelta", "--observaciones",
                        "1) Falta la fuente del umbral. 2) El plan no dice cuándo se mide.")
        self.assertIn("(ronda 1, 2 observaciones guardadas)", salida)

    def test_el_juez_de_la_puerta_2_usa_solo_listar_juez(self):
        self.hasta_p2()
        texto = self.siguiente()["pasos"][0]["texto"]
        self.assertIn("Seguir pide el checklist automático completo (viene en `listar juez`)", texto)


class Listar(base.Base):
    def test_vacios_y_filtros_de_fuentes(self):
        self.sesion0()
        s1 = self.fuente()
        s2 = self.fuente("1a", "tienda", fecha=None)
        self.assertIn("(sin hallazgos)", self.p("listar", "hallazgos"))
        self.assertIn("(sin umbrales)", self.p("listar", "umbrales"))
        solo = self.p("listar", "fuentes", "--ids", s2.lower())
        self.assertIn(s2, solo)
        self.assertNotIn(s1 + " ·", solo)
        oficiales = self.p("listar", "fuentes", "--tipo", "oficial")
        self.assertIn(s1, oficiales)
        self.assertNotIn(s2 + " ·", oficiales)

    def test_tareas_por_sesion(self):
        self.hasta_p1()
        c1 = sorted(self.datos()["filas"])[0]
        t1 = ids(self.p("tarea", "--texto", "Quitar el registro de red", "--motivo", c1))
        self.assertIn(t1, self.p("listar", "tareas", "--sesion", "1b"))
        self.assertIn("(sin tareas de la sesión 1a)", self.p("listar", "tareas", "--sesion", "1a"))

    def test_listar_juez_trae_el_encargo_los_juicios_y_las_fuentes(self):
        self.hasta_p1()
        self.juicio(1, "seguir", P1_3="reservas")
        salida = self.p("listar", "juez", "--puerta", 1)
        self.assertIn("Encargo: tiendas", salida)
        self.assertIn("Juicios anteriores de esta puerta", salida)
        self.assertIn("(vigente)", salida)
        self.assertIn("Fuentes oficiales citadas", salida)
        self.assertIn("2026-11-01", salida)


class Matriz(base.Base):
    def test_ver_y_corregir_una_fila(self):
        self.sesion0()
        self.cubrir_matriz()
        fila = sorted(self.datos()["filas"].values(), key=lambda f: int(f["id"][2:]))[0]
        vista = self.p("cumplimiento", "--id", fila["id"])
        self.assertIn("%s · " % fila["id"], vista)
        salida = self.p("cumplimiento", "--id", fila["id"], "--elemento", "INTERNET", "--nota",
                        "El permiso que revisa esta fila")
        self.assertIn("cambió:", salida)
        corregida = self.datos()["filas"][fila["id"]]
        self.assertEqual(corregida["elementos"], ["INTERNET"])
        self.assertIn("elementos", corregida["historial"][-1])
        self.assertIn("antes (", self.p("cumplimiento", "--id", fila["id"]))

    def test_resumen_de_la_matriz(self):
        self.sesion0()
        self.cubrir_matriz()
        self.assertIn("Resumen: ", self.p("cumplimiento"))


class MotivoDeLaTarea(base.Base):
    def test_un_id_que_no_existe_se_rechaza(self):
        self.sesion0()
        self.assertIn("No existe C-9", self.falla("tarea", "--texto", "Un cambio", "--motivo", "C-9"))
        self.assertIn("No existe H-2", self.falla("tarea", "--texto", "Un cambio", "--motivo", "h-2 del revisor"))
        self.assertIn("--motivo lleva", self.falla("tarea", "--texto", "Un cambio", "--motivo", "x"))
        s1 = self.fuente("1a", "tienda", fecha=None)
        h1 = ids(self.p("hallazgo", "--sesion", "1a", "--texto", "Las capturas muestran pósters de terceros",
                        "--fuentes", s1))
        t1 = ids(self.p("tarea", "--texto", "Cambiar las capturas", "--motivo", h1.lower() + " · capturas"))
        self.assertEqual(self.datos()["tareas"][t1]["motivo"], h1 + " · capturas")


class Fuentes(base.Base):
    def test_el_mismo_archivo_con_otra_lectura(self):
        self.sesion0()
        args = ("fuente", "--sesion", "1b", "--tipo", "codigo", "--archivo", "app/Api.kt", "--titulo", "La API")
        self.p(*args, "--resumen", "Llama a la API de películas con la clave en la URL")
        self.p(*args, "--resumen", "El botón de detalle abre la página web de la película")
        self.assertIn("ya está registrada", self.falla(*args, "--resumen",
                                                       "Llama a la API de películas con la clave en la URL"))


class Visibilidad(base.Base):
    def test_la_propuesta_corregida_no_se_pisa(self):
        self.sesion0()
        mejora = sorted(self.datos()["visibilidad"].values(), key=lambda v: int(v["id"][2:]))[0]
        self.p("visibilidad", "--id", mejora["id"], "--propuesta", "Una propuesta corregida por la 1d")
        self.detectar()
        corregida = next(v for v in self.datos()["visibilidad"].values() if v["id"] == mejora["id"])
        self.assertEqual(corregida["propuesta"], "Una propuesta corregida por la 1d")
        self.assertEqual(corregida["historial"][0]["propuesta"], mejora["propuesta"])

    def test_resenas_en_una_app_solo_android(self):
        self.sesion0()
        resenas = self.datos()["visibilidad"]["app:sin-resenas"]
        self.assertEqual(resenas["tienda"], "google-play")
        self.assertNotIn("StoreKit", resenas["propuesta"])


class Varios(base.Base):
    def test_linea_base_sin_datos(self):
        self.sesion0()
        self.assertIn("No hay nada que guardar como línea base", self.p("metricas", "--linea-base"))

    def test_carpeta_antes_del_comando(self):
        resultado = self.cli("--carpeta", self.carpeta, "--proyecto", self.proyecto, "detectar")
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        self.assertTrue((self.carpeta / "proyecto.md").is_file())

    def test_version_android(self):
        self.assertEqual((lanzamiento.version_android(36), lanzamiento.version_android(34),
                          lanzamiento.version_android(30)), (16, 14, None))

    def test_servicios_que_reciben_datos(self):
        self.sesion0()
        proyecto = self.leer("proyecto.md")
        self.assertIn("recibe datos de la app", proyecto)
        self.assertIn("en cada llamada a", proyecto)
        self.assertIn("Servicios que reciben datos en cada llamada", self.p("cumplimiento", "--comparar"))

    def test_el_checklist_dice_quien_resuelve(self):
        self.sesion0()
        self.cubrir_matriz(estado_brechas="bloqueante", donde="codigo")
        items = {i[0]: i for i in lanzamiento.items_checklist(self.carpeta, self.datos())}
        self.assertIn("(lo resuelve hb-implement)", items["K1"][1])
        self.assertIn("(las hace hb-implement)", items["K6"][1])


class Deteccion(base.Base):
    def test_boton_que_promete_y_assets_simulados(self):
        write(self.proyecto / "app/src/main/res/values/botones.xml",
              '<resources>\n    <string name="reproducir">Reproducir</string>\n</resources>\n')
        write(self.proyecto / "app/src/main/java/com/ejemplo/peliculas/ui/Detalle.kt",
              "val intent = Intent(Intent.ACTION_VIEW, Uri.parse(url))\n")
        write(self.proyecto / "app/src/main/assets/mock_peliculas.json", "[]\n")
        self.detectar()
        riesgos = {r["clave"]: r for r in self.datos()["deteccion"]["riesgos_codigo"]}
        self.assertIn("«Reproducir»", riesgos["boton-promete"]["texto"])
        self.assertEqual(riesgos["boton-promete"]["archivos"], ["app/src/main/res/values/botones.xml"])
        self.assertEqual(riesgos["assets-simulados"]["archivos"], ["app/src/main/assets/mock_peliculas.json"])

    def test_sin_abrir_urls_el_boton_no_es_riesgo(self):
        write(self.proyecto / "app/src/main/res/values/botones.xml",
              '<resources>\n    <string name="reproducir">Reproducir</string>\n</resources>\n')
        self.detectar()
        claves = {r["clave"] for r in self.datos()["deteccion"]["riesgos_codigo"]}
        self.assertNotIn("boton-promete", claves)
        self.assertNotIn("assets-simulados", claves)

    def test_la_politica_describe_lo_que_el_codigo_no_tiene(self):
        self.sesion0()
        write(self.carpeta / "fuentes/publicada.md", "# Privacidad\n\nGuardamos tus favoritas en una base de datos "
                                                    "local (Room) en tu dispositivo.\n")
        self.p("declaracion", "--politica", "fuentes/publicada.md")
        self.assertEqual(self.datos()["declaraciones"]["politica"]["archivo"], "fuentes/publicada.md")
        brecha = self.datos()["brechas"].get("politica-de-mas:base-local")
        self.assertTrue(brecha and brecha["abierta"])
        self.assertIn("el código no lo tiene", brecha["texto"])


class FichaPorIdioma(base.Base):
    PAGINA = """<html><head>
<script type="application/ld+json">{"@context": "https://schema.org", "@type": "SoftwareApplication",
 "name": "Cartelera", "description": "Movie premieres.", "applicationCategory": "ENTERTAINMENT",
 "author": {"@type": "Organization", "name": "Ejemplo"}}</script>
</head><body><div data-g-id="description">Find the premieres.</div></body></html>"""

    def test_tienda_con_idioma(self):
        self.detectar()
        pagina = self.tmp / "en.html"
        write(pagina, self.PAGINA)
        salida = self.p("tienda", "--tienda", "google-play", "--html", pagina, "--idioma", "en-US")
        self.assertIn("No vino en la página", salida)
        self.assertNotIn("--persona natural", salida)
        ficha = self.datos()["publicadas"]["google-play"]
        self.assertEqual(ficha["textos"]["en-US"]["descripcion_corta"], "Movie premieres.")
        self.assertEqual(ficha["textos"]["en-US"]["descripcion"], "Find the premieres.")
        self.assertIn("- En en-US: título «Cartelera»", self.leer("proyecto.md"))


if __name__ == "__main__":
    unittest.main()
