"""Tests de hb-launch: el punto de partida, las brechas, la matriz de cumplimiento, la ficha, la coherencia legal de la
sesión 2 y el plan de la 1d. Los proyectos son los inventados de tests/fixtures/hb-launch-0.1.0/.
"""
import unittest

import test_launch as base
from helpers import write

lanzamiento = base.lanzamiento
URL_FICHA = "https://play.google.com/store/apps/details?id=com.ejemplo.peliculas"


def setUpModule():
    base.setUpModule()


class PuntoDePartida(base.Base):
    def test_primer_lanzamiento(self):
        self.detectar()
        datos = self.datos()
        self.assertEqual(lanzamiento.punto_de(datos), "primer-lanzamiento")
        self.assertEqual(lanzamiento.omitidas(datos), ())

    def test_publicada_despues_de_tienda(self):
        self.detectar()
        salida = self.p("tienda", "--tienda", "google-play", "--url", URL_FICHA, "--nota", "4,3", "--descargas",
                        "10 k+", "--privacidad", "https://example.com/privacidad")
        self.assertIn("punto de partida: App publicada", salida)
        datos = self.datos()
        self.assertEqual(lanzamiento.punto_de(datos), "publicada")
        self.assertEqual(datos["fuentes"]["S-1"]["tipo"], "tienda")
        self.assertEqual(datos["publicadas"]["google-play"]["fuente"], "S-1")
        # La nota de la ficha queda como número: se mide contra un umbral
        self.assertEqual(datos["metricas"]["series"]["nota"]["2026-12-01"]["valor"], 4.3)
        self.assertIn("(registrada)", self.leer("proyecto.md"))
        self.assertIn("Nota media: 4,3", self.p("metricas"))
        self.assertIn("--tienda lleva", self.falla("tienda", "--tienda", "otra"))

    def test_punto_forzado_medicion(self):
        self.sesion0("--punto", "medicion")
        datos = self.datos()
        self.assertEqual(lanzamiento.punto_de(datos), "medicion")
        self.assertEqual(lanzamiento.omitidas(datos), ("1a", "1b", "1c", "1d", "2"))
        self.assertTrue(lanzamiento.puerta_omitida(datos, 1))
        self.assertTrue(lanzamiento.puerta_omitida(datos, 2))
        self.assertIn("- Punto de partida: **Medición**\n", self.leer("proyecto.md"))  # sin «(deducido)»
        paso = self.siguiente()
        self.assertEqual([p["sesion"] for p in paso["pasos"]], ["4"])
        self.assertIn("no se hace en este punto de partida", self.falla("cerrar", "--sesion", "1b"))
        estado = self.leer("estado.md")
        self.assertIn("- 1b · Cumplimiento: omitida (medición)", estado)
        self.assertIn("- Puerta 1 · Plan: omitida", estado)
        self.assertIn("- Puerta 2 · Listo para publicar: omitida", estado)

    def test_publicar_pide_la_puerta_2(self):
        self.sesion0()
        self.assertIn("puerta 2", self.falla("publicar", "--tienda", "google-play", "--pista", "interna"))
        self.assertIn("una tienda del encargo", self.falla("publicar", "--tienda", "app-store", "--pista", "interna"))

    def test_medicion_y_version_nueva(self):
        self.listo()
        self.p("publicar", "--tienda", "google-play", "--pista", "produccion")
        datos = self.datos()
        self.assertEqual(lanzamiento.punto_de(datos), "medicion")  # la misma versión: toca medir
        self.assertEqual(datos["publicaciones"][0]["version"], "1.4.0")
        paso = self.siguiente()
        self.assertEqual((paso["tipo"], paso["desde"]), ("espera", "2026-12-29"))
        self.assertIn("- 3 · Publicación: 1.4.0 en Google Play, pista produccion (2026-12-01)", self.leer("estado.md"))
        # Sube la versión, agrega un permiso y un SDK, y vuelve a detectar
        toml = self.proyecto / "gradle" / "libs.versions.toml"
        toml.write_text(toml.read_text(encoding="utf-8").replace('"1.4.0"', '"1.5.0"'), encoding="utf-8")
        manifiesto = self.proyecto / "app" / "src" / "main" / "AndroidManifest.xml"
        manifiesto.write_text(manifiesto.read_text(encoding="utf-8").replace(
            '<uses-permission android:name="android.permission.INTERNET" />',
            '<uses-permission android:name="android.permission.INTERNET" />\n'
            '    <uses-permission android:name="android.permission.CAMERA" />'), encoding="utf-8")
        gradle = self.proyecto / "app" / "build.gradle.kts"
        gradle.write_text(gradle.read_text(encoding="utf-8").replace(
            "    implementation(libs.datastore)\n",
            "    implementation(libs.datastore)\n    implementation(\"io.sentry:sentry-android:7.0.0\")\n"),
            encoding="utf-8")
        self.detectar()
        datos = self.datos()
        self.assertEqual(lanzamiento.punto_de(datos), "version-nueva")
        self.assertEqual(datos["deteccion"]["cambios"], {"permisos": {"nuevos": ["CAMERA"], "quitados": []},
                                                         "sdks": {"nuevos": ["sentry"], "quitados": []}})
        self.assertIn("nuevo:permisos:CAMERA", datos["brechas"])
        self.assertIn("nuevo:sdks:sentry", datos["brechas"])
        self.assertIn("## Cambios desde la última publicación", self.leer("proyecto.md"))
        self.assertEqual(lanzamiento.omitidas(datos), ("1a", "1c"))
        # Un ciclo nuevo reabre las sesiones que tocan: la 1b, no la 1a ni la 1c
        self.assertIn("punto de partida: Versión nueva", self.p("ciclo"))
        paso = self.siguiente()
        self.assertEqual([p["sesion"] for p in paso["pasos"]], ["1b"])
        self.assertIn("no se hace en este punto de partida", self.falla("cerrar", "--sesion", "1a"))
        faltan = lanzamiento.temas_sin_fila(self.datos())
        self.assertEqual([(t, tema, e) for t, tema, e, _ in faltan], [("google-play", "permisos", "CAMERA")])

    def test_ciclo_pide_una_publicacion_o_una_medicion(self):
        self.sesion0()
        self.assertIn("Un ciclo nuevo empieza después", self.falla("ciclo"))


class Brechas(base.Base):
    def setUp(self):
        super().setUp()
        self.detectar()

    def brechas(self):
        return {clave: b for clave, b in self.datos()["brechas"].items()}

    def abiertas(self):
        return sorted(clave for clave, b in self.brechas().items() if b.get("abierta"))

    def test_brechas_de_la_deteccion(self):
        brechas = self.brechas()
        self.assertEqual({clave: b["id"] for clave, b in brechas.items()}, {
            "permiso-sensible:ACCESS_BACKGROUND_LOCATION": "B-1", "sin-atribucion:justwatch": "B-2",
            "desarrollo:okhttp-logging": "B-3", "host:metricas.cartelera-demo.test": "B-4"})
        self.assertEqual(brechas["permiso-sensible:ACCESS_BACKGROUND_LOCATION"]["tienda"], "google-play")
        self.assertIn("JustWatch", brechas["sin-atribucion:justwatch"]["texto"])

    def test_sin_declaracion_y_sin_politica(self):
        self.p("tienda", "--tienda", "google-play", "--url", URL_FICHA, "--sin-privacidad")
        self.assertIn("sin-declaracion:google-play", self.abiertas())
        self.assertIn("sin-politica:google-play", self.abiertas())
        self.p("tienda", "--tienda", "google-play", "--privacidad", "https://example.com/privacidad")
        self.assertNotIn("sin-politica:google-play", self.abiertas())

    def test_no_declarado(self):
        self.p("tienda", "--tienda", "google-play", "--url", URL_FICHA, "--privacidad", "https://example.com/p")
        salida = self.p("declaracion", "--tienda", "google-play", "--datos", "ids-dispositivo,actividad-app")
        self.assertIn("✔ Declaración de datos de Google Play: Dispositivo u otros identificadores", salida)
        abiertas = self.abiertas()
        self.assertNotIn("sin-declaracion:google-play", abiertas)
        for dato in ("ubicacion", "ubicacion-aproximada", "info-app-rendimiento"):
            self.assertIn("no-declarado:google-play:%s" % dato, abiertas)
        for dato in ("ids-dispositivo", "actividad-app"):
            self.assertNotIn("no-declarado:google-play:%s" % dato, abiertas)
        self.assertIn("(Firebase Analytics, Google AdMob y Firebase Crashlytics)",
                      self.brechas()["no-declarado:google-play:info-app-rendimiento"]["texto"])

    def test_declaracion_valida_sus_datos(self):
        self.assertIn("--datos", self.falla("declaracion", "--tienda", "google-play"))
        self.assertIn("no existen", self.falla("declaracion", "--tienda", "google-play", "--datos", "gustos").lower())
        self.assertIn("la web no tiene declaración", self.falla("declaracion", "--tienda", "web", "--datos",
                                                                 "ninguno"))
        self.assertIn("No existe la fuente S-9", self.falla("declaracion", "--tienda", "google-play", "--datos",
                                                           "ninguno", "--fuente", "S-9"))
        self.assertIn("Lleva --tienda", self.falla("declaracion"))

    def test_politica_publicada(self):
        politica = self.carpeta / "legal" / "publicada-privacidad.md"
        write(politica, "Usamos Google AdMob y Firebase. Guardamos tus ajustes en tu dispositivo. Tu identificador "
                        "de publicidad, tu ubicación, los fallos y la actividad en la app.\n")
        self.p("declaracion", "--politica", politica)
        abiertas = self.abiertas()
        self.assertIn("politica:servicio:tmdb", abiertas)
        self.assertNotIn("politica:servicio:justwatch", abiertas, "solo una fuente de datos: va en atribuciones")
        for nombrado in ("politica:sdk:admob", "politica:sdk:crashlytics", "politica:sdk:firebase-analytics",
                         "politica:dato:ubicacion", "politica:dato:almacenamiento-local"):
            self.assertNotIn(nombrado, abiertas)
        self.assertEqual(self.datos()["declaraciones"]["politica"]["archivo"], "legal/publicada-privacidad.md")
        fuera = self.tmp / "politica.md"
        write(fuera, "texto\n")
        self.assertIn("dentro de", self.falla("declaracion", "--politica", fuera))
        self.assertIn("No existe", self.falla("declaracion", "--politica", self.carpeta / "no-hay.md"))
        # La política corregida cierra las brechas que le tocaban
        write(politica, politica.read_text(encoding="utf-8") + "Mostramos datos de TMDB y de JustWatch.\n")
        self.p("cumplimiento", "--comparar")
        self.assertFalse([c for c in self.abiertas() if c.startswith("politica:")])

    def test_ids_estables_y_resueltas_conservadas(self):
        self.p("cumplimiento", "--comparar")
        self.p("cumplimiento", "--comparar")
        self.assertEqual(sorted(b["id"] for b in self.brechas().values()), ["B-1", "B-2", "B-3", "B-4"])
        self.p("tienda", "--tienda", "google-play", "--url", URL_FICHA, "--sin-privacidad")
        self.assertEqual(self.brechas()["sin-declaracion:google-play"]["id"], "B-5")
        self.assertEqual(self.brechas()["sin-politica:google-play"]["id"], "B-6")
        self.p("declaracion", "--tienda", "google-play", "--datos", "ninguno")
        brechas = self.brechas()
        self.assertFalse(brechas["sin-declaracion:google-play"]["abierta"])
        self.assertTrue(brechas["sin-declaracion:google-play"]["resuelta"].startswith("2026-12-01"))
        nuevas = sorted(int(b["id"][2:]) for c, b in brechas.items() if c.startswith("no-declarado:"))
        self.assertEqual(nuevas[0], 7, "los IDs nunca se reusan")
        self.p("tienda", "--tienda", "google-play", "--privacidad", "https://example.com/p")
        self.assertFalse(self.brechas()["sin-politica:google-play"]["abierta"])
        self.p("tienda", "--tienda", "google-play", "--sin-privacidad")
        reabierta = self.brechas()["sin-politica:google-play"]
        self.assertEqual((reabierta["id"], reabierta["abierta"]), ("B-6", True))
        self.assertNotIn("resuelta", reabierta)
        salida = self.p("cumplimiento", "--comparar")
        self.assertIn("B-6 · Google Play: la ficha publicada no enlaza una política de privacidad", salida)
        self.assertIn("Datos que el código recoge o envía: ", salida)


class Matriz(base.Base):
    def setUp(self):
        super().setUp()
        self.detectar()
        self.encargo()

    def fila(self, *args):
        return self.p("cumplimiento", "--tienda", "google-play", *args)

    def test_fuente_oficial_obligatoria(self):
        terceros = self.fuente(tipo="terceros")
        codigo = self.fuente(tipo="codigo", fecha=None)
        self.assertIn("fuente oficial", self.falla("cumplimiento", "--tema", "anuncios", "--estado", "cumple",
                                                    "--fuentes", terceros))
        self.assertIn("cita su fuente", self.falla("cumplimiento", "--tema", "anuncios", "--estado", "cumple"))
        self.assertIn("No existen", self.falla("cumplimiento", "--tema", "anuncios", "--estado", "cumple", "--fuentes",
                                               "S-99"))
        self.assertIn("C-1", self.p("cumplimiento", "--tema", "tecnico", "--estado", "cumple", "--fuentes", codigo))
        self.assertIn("C-2", self.p("cumplimiento", "--tema", "pagos", "--estado", "no-aplica", "--fuentes",
                                    terceros))
        self.assertIn("--estado lleva", self.falla("cumplimiento", "--tema", "pagos", "--fuentes", terceros))

    def test_fuentes_y_hallazgos(self):
        self.assertIn("lleva su fecha", self.falla("fuente", "--sesion", "1b", "--url", "https://example.com/a",
                                                   "--tipo", "oficial", "--titulo", "Política"))
        self.assertIn("AAAA", self.falla("fuente", "--sesion", "1b", "--url", "https://example.com/a", "--tipo",
                                         "oficial", "--titulo", "Política", "--fecha", "1/11/2026"))
        self.assertIn("http", self.falla("fuente", "--sesion", "1b", "--url", "example.com/a", "--tipo", "terceros",
                                         "--titulo", "Análisis"))
        self.assertIn("--sesion lleva", self.falla("fuente", "--sesion", "9", "--url", "https://example.com/a",
                                                   "--tipo", "terceros", "--titulo", "Análisis"))
        self.p("fuente", "--sesion", "1b", "--url", "https://example.com/a", "--tipo", "oficial", "--titulo",
               "Política", "--vigencia", "vigente al 2026-12-01")
        self.assertIn("ya está registrada", self.falla("fuente", "--sesion", "1b", "--url", "https://example.com/a",
                                                       "--tipo", "oficial", "--titulo", "Otra", "--fecha", "2026"))
        self.assertIn("S-2", self.p("fuente", "--sesion", "1a", "--url", "https://example.com/a", "--tipo",
                                    "tienda", "--titulo", "La misma, en otra sesión"))
        self.assertIn("No existen", self.falla("hallazgo", "--sesion", "1b", "--texto", "Algo", "--fuentes", "S-7"))
        self.assertIn("H-1 · Algo", self.p("hallazgo", "--sesion", "1b", "--texto", "Algo", "--fuentes", "s-1"))
        self.assertEqual(self.datos()["hallazgos"]["H-1"]["fuentes"], ["S-1"])

    def test_riesgo_y_bloqueante_piden_correccion_urgencia_y_donde(self):
        oficial = self.fuente()
        self.assertIn("--correccion", self.falla("cumplimiento", "--tema", "marcas", "--estado", "riesgo",
                                                 "--fuentes", oficial, "--donde", "ficha"))
        self.assertIn("--urgencia", self.falla("cumplimiento", "--tema", "marcas", "--estado", "bloqueante",
                                               "--fuentes", oficial, "--donde", "ficha", "--correccion",
                                               "Quitar la marca del título"))
        self.assertIn("--donde", self.falla("cumplimiento", "--tema", "marcas", "--estado", "riesgo", "--fuentes",
                                            oficial, "--correccion", "Quitar la marca del título"))
        self.p("cumplimiento", "--tema", "marcas", "--estado", "riesgo", "--fuentes", oficial, "--correccion",
               "Quitar la marca del título", "--donde", "ficha")
        self.assertEqual(self.datos()["filas"]["C-1"]["urgencia"], "media")
        self.assertEqual(self.datos()["tareas"], {}, "solo --donde codigo crea una tarea")

    def test_donde_codigo_crea_una_tarea(self):
        oficial = self.fuente()
        salida = self.fila("--tema", "permisos", "--elemento", "ACCESS_BACKGROUND_LOCATION", "--estado", "bloqueante",
                           "--fuentes", oficial, "--correccion", "Pedir la ubicación aproximada", "--urgencia", "alta",
                           "--donde", "codigo")
        self.assertIn("tarea T-1 para hb-implement", salida)
        self.fila("--tema", "terceros", "--elemento", "tmdb", "--estado", "riesgo", "--fuentes", oficial,
                  "--correccion", "Mostrar el logo de TMDB en Acerca de", "--urgencia", "baja", "--donde", "codigo")
        tareas = self.datos()["tareas"]
        self.assertEqual((tareas["T-1"]["bloquea"], tareas["T-1"]["urgencia"]), (True, "alta"))
        self.assertEqual((tareas["T-2"]["bloquea"], tareas["T-2"]["urgencia"]), (False, "baja"))
        self.assertEqual(tareas["T-1"]["motivo"], "C-1 · Permisos")
        texto = self.leer("tareas.md")
        self.assertLess(texto.index("## T-1"), texto.index("## T-2"))
        self.assertIn("- Urgencia: alta (bloquea la publicación)", texto)
        self.assertIn("«Implementa T-1 de launch/tareas.md»", texto)
        self.p("tarea", "--hecha", "t-1", "--nota", "PR 12")
        texto = self.leer("tareas.md")
        self.assertIn("## T-1 · Pedir la ubicación aproximada ✔ hecha", texto)
        self.assertIn("- Hecha el 2026-12-01: PR 12", texto)
        self.assertLess(texto.index("## T-2"), texto.index("## T-1"), "lo hecho va al final")
        self.assertIn("No existe la tarea", self.falla("tarea", "--hecha", "T-9"))
        self.assertIn("--motivo", self.falla("tarea", "--texto", "Algo"))
        self.assertIn("T-3 · Quitar el log", self.p("tarea", "--texto", "Quitar el log", "--motivo", "B-3",
                                                     "--urgencia", "alta", "--bloquea"))

    def test_actualizar_una_fila_con_id(self):
        oficial = self.fuente()
        otra = self.fuente()
        self.fila("--tema", "marcas", "--estado", "bloqueante", "--fuentes", oficial, "--correccion",
                  "Quitar la marca ajena del título", "--urgencia", "alta", "--donde", "ficha")
        self.p("cumplimiento", "--id", "c-1", "--estado", "cumple", "--nota", "Título corregido", "--fuentes", otra,
               "--brechas", "B-1", "--abogado")
        fila = self.datos()["filas"]["C-1"]
        self.assertEqual(fila["estado"], "cumple")
        self.assertIn("resuelta", fila)
        self.assertEqual(fila["historial"][0]["estado"], "bloqueante")
        self.assertEqual((fila["fuentes"], fila["brechas"], fila["abogado"]), (["S-1", "S-2"], ["B-1"], True))
        self.assertIn("No existe la fila", self.falla("cumplimiento", "--id", "C-9", "--estado", "cumple"))
        # Una fila que pasa a riesgo lleva su corrección y dónde se corrige
        self.fila("--tema", "clasificacion", "--estado", "cumple", "--fuentes", oficial)
        self.assertIn("--correccion", self.falla("cumplimiento", "--id", "C-2", "--estado", "riesgo"))
        self.p("cumplimiento", "--id", "C-2", "--estado", "riesgo", "--correccion", "Responder de nuevo el cuestionario",
               "--donde", "consola")
        fila = self.datos()["filas"]["C-2"]
        self.assertEqual((fila["estado"], fila["donde"], fila["urgencia"]), ("riesgo", "consola", "media"))
        self.assertNotIn("resuelta", fila)

    def test_temas_requeridos_por_tienda(self):
        requeridos = [(t, tema, e) for t, tema, e, _ in lanzamiento.temas_requeridos(self.datos())]
        self.assertEqual(requeridos, [
            ("google-play", "datos", None), ("google-play", "privacidad", None), ("google-play", "ley", None),
            ("google-play", "cuenta", None), ("google-play", "clasificacion", None), ("google-play", "marcas", None),
            ("google-play", "permisos", "ACCESS_BACKGROUND_LOCATION"), ("google-play", "permisos", "AD_ID"),
            ("google-play", "permisos", "INTERNET"), ("google-play", "anuncios", None),
            ("google-play", "terceros", "justwatch"), ("google-play", "terceros", "tmdb")])
        self.p("encargo", "--tiendas", "google-play,app-store")
        tiendas = {t for t, _, _, _ in lanzamiento.temas_requeridos(self.datos())}
        self.assertEqual(tiendas, {"google-play", "app-store"})
        self.assertIn("--tiendas lleva", self.falla("encargo", "--tiendas", "huawei"))

    def test_una_fila_cubre_por_elemento_y_tienda(self):
        oficial = self.fuente()
        # El nombre completo del permiso cubre el tema del permiso
        self.fila("--tema", "permisos", "--elemento", "com.google.android.gms.permission.AD_ID", "--estado", "cumple",
                  "--fuentes", oficial)
        # Una fila de otra tienda no cubre Google Play; una fila sin tienda cubre todas
        self.p("cumplimiento", "--tienda", "app-store", "--tema", "marcas", "--estado", "cumple", "--fuentes", oficial)
        self.p("cumplimiento", "--tema", "terceros", "--elemento", "TMDB,justwatch", "--estado", "cumple",
               "--fuentes", oficial)
        faltan = [(tema, e) for _, tema, e, _ in lanzamiento.temas_sin_fila(self.datos())]
        self.assertNotIn(("permisos", "AD_ID"), faltan)
        self.assertIn(("marcas", None), faltan)
        self.assertNotIn(("terceros", "tmdb"), faltan)
        self.assertNotIn(("terceros", "justwatch"), faltan)

    def test_la_1b_cubre_temas_y_brechas(self):
        self.p("cerrar", "--sesion", "0")
        write(self.carpeta / "1-cumplimiento.md", "# 1b\n\nLa matriz.\n")
        error = self.falla("cerrar", "--sesion", "1b")
        self.assertIn("falta la fila de Google Play · el permiso AD_ID", error)
        self.assertIn("la brecha B-1 no la cubre ninguna fila (`cumplimiento --brechas B-1`)", error)
        salida = self.p("cumplimiento")
        self.assertIn("Temas sin fila:", salida)
        self.assertIn("Brechas sin fila:", salida)
        self.assertIn("La matriz está vacía.", salida)
        self.cubrir_matriz()
        self.p("cerrar", "--sesion", "1b")
        self.assertIn("C-13 · todas · Otro · —: RIESGO", self.p("cumplimiento"))
        # Aparece una brecha nueva antes de la revisión: el revisor no puede aprobar
        self.p("tienda", "--tienda", "google-play", "--url", URL_FICHA, "--privacidad", "https://example.com/p")
        error = self.falla("revision", "--sesion", "1b", "--resultado", "aprobada")
        self.assertIn("la brecha B-5 no tiene fila", error)
        self.cubrir_matriz()
        # Y una tienda nueva en el encargo pide sus temas
        self.p("encargo", "--tiendas", "google-play,app-store")
        self.assertIn("falta la fila de App Store · Cuenta de desarrollador",
                      self.falla("revision", "--sesion", "1b", "--resultado", "aprobada"))
        self.p("encargo", "--tiendas", "google-play")
        self.aprobar("1b")
        self.assertEqual(lanzamiento.estado_revision(self.datos(), "1b"), "aprobada")


class Ficha(unittest.TestCase):
    """Las funciones de la ficha, sin el registro: títulos, alias, límites y políticas de metadatos."""

    datos = {"deteccion": {"servicios": [{"nombre": "TMDB (The Movie Database)"}]}}

    def revisar(self, tienda, **campos):
        campos.setdefault("capturas", "1. Inicio")
        return lanzamiento.revisar_texto_ficha(tienda, campos, self.datos)

    def textos(self, tienda, **campos):
        return [(nivel, texto) for nivel, texto in self.revisar(tienda, **campos)
                if "«Palabras objetivo»" not in texto and "menos de 4 capturas" not in texto]  # test_launch_visibilidad

    def test_leer_ficha_con_titulos_y_alias(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "en-US.md"
            write(ruta, "# Ficha\n\n## Google Play (Android)\n\n### Title (30)\n\nMovie board\n\n### Short "
                        "description\n\nShowtimes\n\n### Full description\n\nLine one\nLine two\n\n### What's new\n\n"
                        "Fixes\n\n### Screenshots\n\n1. Home\n\n### Otro campo\n\nse ignora\n\n## App Store\n\n"
                        "### Keywords\n\nmovies,cinema\n\n## Web\n\n### Short name\n\nMovies\n")
            fichas = lanzamiento.leer_ficha(ruta)
        self.assertEqual(fichas["google-play"], {"titulo": "Movie board", "descripcion-corta": "Showtimes",
                                                 "descripcion": "Line one\nLine two", "notas": "Fixes",
                                                 "capturas": "1. Home"})
        self.assertEqual(fichas["app-store"], {"palabras-clave": "movies,cinema"})
        self.assertEqual(fichas["web"], {"nombre-corto": "Movies"})

    def test_limites_por_tienda(self):
        problemas = self.textos("google-play", titulo="x" * 31, **{"descripcion-corta": "y" * 81,
                                                                   "descripcion": "z"})
        self.assertIn(("error", "Título tiene 31 caracteres y el límite es 30"), problemas)
        self.assertIn(("error", "Descripción corta tiene 81 caracteres y el límite es 80"), problemas)
        # Las palabras clave de App Store cuentan bytes: 60 caracteres con tilde son 120 bytes
        problemas = self.textos("app-store", nombre="Cartelera", subtitulo="Estrenos", descripcion="Texto",
                                **{"palabras-clave": "á" * 60})
        self.assertIn(("error", "Palabras clave tiene 120 bytes y el límite es 100"), problemas)
        self.assertEqual(self.textos("app-store", nombre="Cartelera", subtitulo="Estrenos", descripcion="Texto",
                                     **{"palabras-clave": "a" * 100}), [])
        problemas = self.textos("web", titulo="Cartelera", descripcion="d" * 161, **{"nombre-corto": "c" * 13})
        self.assertIn(("error", "Nombre corto (short_name) tiene 13 caracteres y el límite es 12"), problemas)
        # Google no fija un límite para la meta description: pasarse es un aviso
        self.assertIn(("aviso", "Descripción (meta description) tiene 161 caracteres y Google corta el resultado "
                                "alrededor de 160"), problemas)

    def test_obligatorios_por_completar_y_capturas(self):
        problemas = self.textos("google-play", titulo="<por completar: hasta 30 caracteres>", descripcion="Texto")
        self.assertIn(("error", "Título está por completar"), problemas)
        self.assertIn(("error", "falta Descripción corta"), problemas)
        problemas = lanzamiento.revisar_texto_ficha("google-play", {"titulo": "Cartelera", "descripcion-corta": "Hoy",
                                                                    "descripcion": "Texto"}, self.datos)
        self.assertEqual(problemas[0], ("error", "falta el guion de capturas"))
        self.assertEqual(self.textos("web", titulo="Cartelera", descripcion="Texto"), [])
        self.assertIn(("error", "falta Título (title)"), self.textos("web", nombre="Cartelera", descripcion="Texto"))

    def test_emojis_y_promocion_en_el_titulo(self):
        comun = {"descripcion-corta": "Hoy", "descripcion": "Texto"}
        problemas = self.textos("google-play", titulo="Cartelera 🎬", **comun)
        self.assertEqual(problemas[0][0], "error")
        self.assertIn("emojis", problemas[0][1])
        problemas = self.textos("google-play", titulo="Cartelera gratis", **comun)
        self.assertEqual(problemas, [("error", "el título dice «gratis»: la política de metadatos no permite rango, "
                                               "precio ni promoción en el nombre")])
        problemas = self.textos("app-store", nombre="Cartelera 🎬 gratis", subtitulo="Hoy", descripcion="Texto",
                                **{"palabras-clave": "cine"})
        self.assertEqual([n for n, _ in problemas], ["aviso", "aviso"])  # en App Store es un aviso
        problemas = self.textos("google-play", titulo="CARTELERA", **comun)
        self.assertEqual(problemas, [("aviso", "el título lleva palabras en mayúsculas (CARTELERA): solo si son parte "
                                               "de la marca")])
        problemas = self.textos("google-play", titulo="Cartelera", descripcion="Texto",
                                **{"descripcion-corta": "La mejor app de cine"})
        self.assertEqual([n for n, _ in problemas], ["aviso"])

    def test_marcas_ajenas_sin_aviso(self):
        comun = {"titulo": "Cartelera", "descripcion-corta": "Hoy"}
        problemas = self.textos("google-play", descripcion="Mira qué hay en Netflix y en TMDB.", **comun)
        self.assertEqual(problemas, [("aviso", "la ficha nombra marcas ajenas (Netflix, TMDB) sin aclarar que la app "
                                               "no es oficial ni está afiliada")])
        self.assertEqual(self.textos("google-play", descripcion="Mira qué hay en Netflix. No es una app oficial.",
                                     **comun), [])

    def test_relleno_de_palabras_clave(self):
        texto = " ".join(["cine estrenos cartelera"] * 10 + ["otra palabra distinta cada vez %d" % i
                                                             for i in range(10)])
        problemas = self.textos("google-play", titulo="Cartelera", descripcion=texto, **{"descripcion-corta": "Hoy"})
        self.assertTrue(any("relleno" in t for _, t in problemas), problemas)


class FichaComando(base.Base):
    def test_ficha_por_idioma_y_codigo_de_salida(self):
        self.detectar()
        self.assertIn("no tiene idiomas", self.falla("ficha"))
        self.encargo("--idiomas", "es-419,en-US")
        write(self.carpeta / "ficha" / "es-419.md", self.ficha_completa())
        salida = self.falla("ficha")
        self.assertIn("✖ falta ficha/en-US.md", salida)
        self.assertIn("Título: 17/30", salida)
        salida = self.p("ficha", "--idioma", "es-419")
        self.assertIn("✔ dentro de los límites y sin problemas de política", salida)
        write(self.carpeta / "ficha" / "en-US.md", "# Ficha\n\n## App Store\n\n### Nombre\n\nMovies\n")
        self.assertIn("ficha/en-US.md no tiene la sección de Google Play", self.falla("ficha", "--idioma", "en-US"))


class CoherenciaLegal(base.Base):
    """Criterio 5 de la especificación: un SDK del código que falta en la política hace fallar la revisión."""

    def setUp(self):
        super().setUp()
        self.hasta_p1()
        self.juicio(1)
        self.p("decidir", "--puerta", 1, "--juez")

    def test_plantillas_de_la_sesion_2(self):
        for relativa in ("legal/privacidad-es-419.md", "legal/terminos-es-419.md", "legal/atribuciones-es-419.md",
                         "formularios/google-play/seguridad-datos.md", "formularios/google-play/clasificacion.md",
                         "formularios/google-play/contenido-app.md"):
            self.assertTrue((self.carpeta / relativa).is_file(), relativa)
        self.assertFalse((self.carpeta / "legal" / "eliminacion-datos-es-419.md").exists(), "sin SDK de cuentas")
        self.assertFalse((self.carpeta / "formularios" / "app-store").exists())
        self.assertIn("Política de privacidad · Cartelera (es-419)", self.leer("legal/privacidad-es-419.md"))
        ficha = self.leer("ficha/es-419.md")
        self.assertIn("## Google Play\n\n### Título\n\nCartelera\n", ficha)  # el texto de fastlane
        self.assertIn("### Descripción corta\n\nEstrenos y horarios de cine\n", ficha)
        self.assertIn("<por completar: hasta 4000 caracteres>", ficha)
        error = self.falla("cerrar", "--sesion", "2")
        self.assertIn("la política de privacidad en es-419 tiene", error)
        self.assertIn("ficha Google Play es-419: Descripción completa está por completar", error)

    def test_un_sdk_que_falta_en_la_politica_no_cierra(self):
        self.escribir_entregables(quitar=("sdk:admob",))
        error = self.falla("cerrar", "--sesion", "2")
        self.assertIn("legal/privacidad-es-419.md: la política de privacidad en es-419 no menciona el SDK Google AdMob",
                      error)
        self.escribir_entregables()
        self.p("cerrar", "--sesion", "2")

    def test_un_sdk_que_falta_en_la_politica_hace_fallar_la_revision(self):
        self.escribir_entregables()
        self.p("cerrar", "--sesion", "2")
        politica = self.carpeta / "legal" / "privacidad-es-419.md"
        write(politica, self.texto_legal(quitar=("sdk:admob",)))
        error = self.falla("revision", "--sesion", "2", "--resultado", "aprobada")
        self.assertIn("No se puede aprobar la sesión 2", error)
        self.assertIn("no menciona el SDK Google AdMob", error)
        self.assertIn("no menciona el SDK Google AdMob", self.falla("checklist"))
        write(politica, politica.read_text(encoding="utf-8") + "Los anuncios los muestra Google Mobile Ads.\n")
        self.aprobar("2")

    def test_atribuciones_nombran_cada_servicio(self):
        self.escribir_entregables()
        write(self.carpeta / "legal" / "atribuciones-es-419.md", "# Atribuciones\n\nDatos de TMDB.\n")
        self.assertIn("el aviso de atribuciones no menciona JustWatch", self.falla("cerrar", "--sesion", "2"))

    def test_formulario_de_datos_nombra_cada_categoria(self):
        self.escribir_entregables()
        write(self.carpeta / "formularios" / "google-play" / "seguridad-datos.md",
              self.texto_legal(quitar=("dato:ubicacion", "dato:ubicacion-aproximada")))
        error = self.falla("cerrar", "--sesion", "2")
        self.assertIn("Seguridad de los datos de Google Play no menciona el dato «Ubicación precisa»", error)
        self.assertIn("no menciona el dato «Ubicación aproximada»", error)
        self.assertNotIn("Seguridad de los datos de Google Play no menciona el SDK", error)

    def test_un_sdk_de_cuentas_pide_la_eliminacion_de_datos(self):
        gradle = self.proyecto / "app" / "build.gradle.kts"
        gradle.write_text(gradle.read_text(encoding="utf-8").replace(
            "    implementation(libs.datastore)\n",
            "    implementation(libs.datastore)\n    implementation(\"com.google.firebase:firebase-auth:23.0.0\")\n"),
            encoding="utf-8")
        self.detectar()
        esperados = [r for r, _, _, _ in lanzamiento.documentos_esperados(self.datos())]
        self.assertIn("legal/eliminacion-datos-es-419.md", esperados)


class Plan(base.Base):
    """La 1d: cada bloqueante y cada riesgo citado, y lo bloqueante primero."""

    def setUp(self):
        super().setUp()
        self.sesion0()
        self.sesion_1a()
        self.sesion_1b(estado_brechas="bloqueante", donde="codigo")
        oficial = self.fuente()
        self.p("cumplimiento", "--tema", "marcas", "--estado", "riesgo", "--fuentes", oficial, "--correccion",
               "Aclarar en la ficha que la app no es oficial", "--donde", "ficha")
        self.bloqueante = lanzamiento.filas_abiertas(self.datos(), "bloqueante")[0]["id"]
        self.riesgo = lanzamiento.filas_abiertas(self.datos(), "riesgo")[0]["id"]

    def test_la_1d_espera_la_investigacion(self):
        self.assertIn("antes va 1c", self.falla("cerrar", "--sesion", "1d"))
        self.sesion_1c(aprobar=False)
        self.assertIn("antes va 1c", self.falla("cerrar", "--sesion", "1d"))

    def test_cada_fila_citada_y_lo_bloqueante_primero(self):
        self.sesion_1c()
        self.assertIn("2-plan.md:", self.falla("cerrar", "--sesion", "1d"))  # la plantilla por completar
        write(self.carpeta / "2-plan.md", "# Plan\n\n- %s\n" % self.bloqueante)
        self.assertIn("2-plan.md no menciona %s (riesgo)" % self.riesgo, self.falla("cerrar", "--sesion", "1d"))
        write(self.carpeta / "2-plan.md", "# Plan\n\n- %s\n- %s\n" % (self.riesgo, self.bloqueante))
        self.assertIn("lo que arriesga un strike va primero: %s aparece después de un riesgo" % self.bloqueante,
                      self.falla("cerrar", "--sesion", "1d"))
        write(self.carpeta / "2-plan.md", "# Plan\n\n- %s\n- %s\n" % (self.bloqueante, self.riesgo))
        self.p("cerrar", "--sesion", "1d")
        self.assertEqual(self.siguiente()["tipo"], "juicio")


if __name__ == "__main__":
    unittest.main()
