"""Tests de hb-launch (skills/hb-launch/scripts/lanzamiento.py): la detección del proyecto y las funciones puras.

Los proyectos de tests/fixtures/hb-launch-0.1.0/ son inventados (una cartelera de cine con anuncios, unas notas del
clima, la misma cartelera en iOS y en la web); cada test los copia a una carpeta temporal. La base `Base` y sus ayudas
(el flujo de cada sesión, los documentos y el juicio de cada puerta) las usan los demás test_launch_*.py.
"""
import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from helpers import ENV, ROOT, perf_argv, write

SKILL = ROOT / "skills" / "hb-launch"
SCRIPT = SKILL / "scripts" / "lanzamiento.py"
FIXTURES = ROOT / "tests" / "fixtures" / "hb-launch-0.1.0"
HOY = "2026-12-01"

spec = importlib.util.spec_from_file_location("lanzamiento", str(SCRIPT))
lanzamiento = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lanzamiento)

ENCARGO = ("--tiendas", "google-play", "--paises", "PE,MX", "--idiomas", "es-419", "--cuenta", "personal",
           "--persona", "natural", "--residencia", "PE", "--metricas", "csv", "--modo", "guiado", "--publica", "dueno",
           "--versionar", "no", "--documentos", "https://example.com/legal")


def setUpModule():
    os.environ["HB_LAUNCH_HOY"] = HOY
    for variable in ("CLAUDECODE", "AI_AGENT"):  # los tests dan lo mismo en una terminal, en un agente y en CI
        os.environ.pop(variable, None)


def rubrica(puerta, **valores):
    """R1=cumple,…: todo cumple salvo lo que se pase (P1_2="no" → P1-2=no)."""
    return ",".join("%s=%s" % (c, valores.get(c.replace("-", "_"), "cumple"))
                    for c in lanzamiento.claves_rubrica(puerta))


def foto(raiz):
    """{ruta: (tamaño, mtime)} de todos los archivos y carpetas: para comprobar que nada se escribió."""
    resultado = {}
    for actual, carpetas, archivos in os.walk(str(raiz)):
        for nombre in carpetas + archivos:
            ruta = os.path.join(actual, nombre)
            estado = os.stat(ruta)
            resultado[os.path.relpath(ruta, str(raiz))] = (estado.st_size, estado.st_mtime_ns)
    return resultado


class Base(unittest.TestCase):
    """Una carpeta temporal con el proyecto (copiado de un fixture) y la carpeta del lanzamiento fuera de él."""

    fixture = "android-anuncios"
    encargo_args = ENCARGO

    def setUp(self):
        os.environ["HB_LAUNCH_HOY"] = HOY
        self.tmp = Path(tempfile.mkdtemp(prefix="hb-launch-"))
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        self.proyecto = self.tmp / "app"
        if self.fixture:
            shutil.copytree(str(FIXTURES / self.fixture), str(self.proyecto))
        else:
            self.proyecto.mkdir()
        self.carpeta = self.tmp / "launch"
        self.n_fuente = 0

    # -- correr comandos -------------------------------------------------------------------------------------------

    def p(self, *args, ok=True):
        """Corre un comando en el mismo proceso. Devuelve la salida; con ok=False, el error."""
        salida, error = io.StringIO(), io.StringIO()
        argv = [str(a) for a in args] + ["--carpeta", str(self.carpeta), "--proyecto", str(self.proyecto)]
        with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(error):
            try:
                codigo = lanzamiento.main(argv)
            except SystemExit as fin:  # argparse, ficha, checklist y siguiente --json con error
                codigo = fin.code
        if ok:
            self.assertEqual(codigo, 0, error.getvalue() + salida.getvalue())
            return salida.getvalue()
        self.assertNotEqual(codigo, 0, salida.getvalue())
        return error.getvalue() + salida.getvalue()

    def falla(self, *args):
        return self.p(*args, ok=False)

    def cli(self, *args, cwd=None, hoy=HOY):
        """Corre el script de verdad: `python3 -I lanzamiento.py …` (con el bytecode guardado)."""
        env = dict(ENV, HB_LAUNCH_HOY=hoy)
        return subprocess.run(perf_argv(SCRIPT) + [str(a) for a in args], cwd=str(cwd or self.tmp), env=env,
                              capture_output=True, text=True, encoding="utf-8")

    def siguiente(self):
        return json.loads(self.p("siguiente", "--json"))

    def datos(self):
        return lanzamiento.cargar(self.carpeta)

    def leer(self, relativa):
        return (self.carpeta / relativa).read_text(encoding="utf-8")

    def hoy(self, fecha):
        os.environ["HB_LAUNCH_HOY"] = fecha

    # -- el flujo, sesión por sesión -------------------------------------------------------------------------------

    def detectar(self):
        return self.p("detectar")

    def encargo(self, *extra):
        return self.p("encargo", *(tuple(self.encargo_args) + extra))

    def sesion0(self, *extra):
        self.detectar()
        self.encargo(*extra)
        return self.p("cerrar", "--sesion", "0")

    def fuente(self, sesion="1b", tipo="oficial", fecha="2026-11-01"):
        self.n_fuente += 1
        donde = ("--url", "https://example.com/%s/%d" % (tipo, self.n_fuente)) if tipo != "codigo" else (
            "--archivo", "app/Codigo%d.kt" % self.n_fuente, "--resumen", "Lo que hace el código leído y a dónde lleva")
        extra = ("--fecha", fecha) if fecha else ()
        salida = self.p("fuente", "--sesion", sesion, *donde, "--tipo", tipo, "--titulo",
                        "Fuente inventada %d" % self.n_fuente, *extra)
        return salida.split(" · ")[0].replace("✔", "").strip()

    def aprobar(self, sesion):
        return self.p("revision", "--sesion", sesion, "--resultado", "aprobada")

    def sesion_1a(self, aprobar=True):
        self.fuente("1a", "tienda", fecha=None)
        idiomas = ", ".join(self.datos()["encargo"].get("idiomas") or [])
        write(self.carpeta / "1-ficha.md", "# 1a\n\nLa ficha en %s, las palabras clave y los competidores.\n" % idiomas)
        self.decidir_visibilidad()
        self.p("cerrar", "--sesion", "1a")
        if aprobar:
            self.aprobar("1a")

    def decidir_visibilidad(self):
        """Cada mejora de visibilidad alta o media, decidida para la ficha (la 1a no cierra sin decisión)."""
        for mejora in lanzamiento.visibilidad_sin_decidir(self.datos()):
            self.p("visibilidad", "--id", mejora["id"], "--ficha")

    def sesion_1c(self, aprobar=True):
        self.p("umbral", "--metrica", "instalaciones", "--minimo", "100", "--origen", "supuesto", "--texto",
               "Sin datos del dueño ni del PRD")
        write(self.carpeta / "1-medicion.md", "# 1c\n\nEl plan de medición con U-1.\n")
        self.p("cerrar", "--sesion", "1c")
        if aprobar:
            self.aprobar("1c")

    def cubrir_matriz(self, estado_brechas="riesgo", donde="documentos"):
        """Una fila «cumple» por cada tema que falta y una fila para todas las brechas sin fila."""
        oficial = self.fuente()
        datos = self.datos()
        for tienda, tema, elemento, _ in lanzamiento.temas_sin_fila(datos):
            extra = ("--elemento", elemento) if elemento else ()
            self.p("cumplimiento", "--tienda", tienda, "--tema", tema, "--estado", "cumple", "--fuentes", oficial,
                   *extra)
        sin_fila = [b["id"] for b in lanzamiento.brechas_sin_fila(self.datos())]
        if sin_fila:
            extra = ("--correccion", "Corregir lo que dice cada brecha", "--urgencia", "alta", "--donde", donde) \
                if estado_brechas in ("riesgo", "bloqueante") else ()
            self.p("cumplimiento", "--tema", "otro", "--estado", estado_brechas, "--fuentes", oficial, "--brechas",
                   ",".join(sin_fila), *extra)
        return oficial

    def sesion_1b(self, aprobar=True, **opciones):
        self.cubrir_matriz(**opciones)
        write(self.carpeta / "1-cumplimiento.md", "# 1b\n\nLa matriz con sus fuentes oficiales.\n")
        self.p("cerrar", "--sesion", "1b")
        if aprobar:
            self.aprobar("1b")

    def escribir_plan(self):
        datos = self.datos()
        bloqueantes = [f["id"] for f in lanzamiento.filas_abiertas(datos, "bloqueante")]
        riesgos = [f["id"] for f in lanzamiento.filas_abiertas(datos, "riesgo")]
        hallazgos = sorted(h["id"] for h in datos["hallazgos"].values() if not h.get("obsoleto"))
        write(self.carpeta / "2-plan.md", "# Plan\n\n## 1. Bloqueantes\n\n%s\n\n## 2. Riesgos\n\n%s\n\n"
              "## 3. Hallazgos\n\n%s\n" % ("\n".join("- %s" % i for i in bloqueantes) or "Ninguno.",
                                            "\n".join("- %s" % i for i in riesgos) or "Ninguno.",
                                            "\n".join("- %s" % i for i in hallazgos) or "Ninguno."))

    def sesion_1d(self):
        self.escribir_plan()
        return self.p("cerrar", "--sesion", "1d")

    def investigar(self, **opciones):
        self.sesion_1a()
        self.sesion_1b(**opciones)
        self.sesion_1c()

    def juicio(self, puerta, veredicto="seguir", *extra, **valores):
        return self.p("juicio", "--puerta", puerta, "--rubrica", rubrica(puerta, **valores), "--veredicto",
                      veredicto, "--texto", "Fundamento inventado del juez para esta puerta", *extra)

    def juicio_falla(self, puerta, veredicto="seguir", *extra, **valores):
        return self.falla("juicio", "--puerta", puerta, "--rubrica", rubrica(puerta, **valores), "--veredicto",
                          veredicto, "--texto", "Fundamento inventado del juez para esta puerta", *extra)

    def hasta_p1(self, **opciones):
        """Sesión 0, la investigación y el plan: la puerta 1 espera al juez."""
        self.sesion0()
        self.investigar(**opciones)
        self.sesion_1d()

    def texto_legal(self, quitar=()):
        """Un documento que nombra cada SDK, servicio y dato que el código usa (menos los alias de `quitar`)."""
        datos = self.datos()
        nombres = []
        for clave, _, alias in lanzamiento.nombres_requeridos(datos):
            if clave not in quitar:
                nombres.append(alias[0])
        for servicio in (datos.get("deteccion") or {}).get("servicios", []):
            if "servicio:" + servicio["id"] not in quitar:
                nombres.append(servicio["nombre"])
        return ("# Documento\n\nÚltima actualización: 2026-11-01\n\nResponsable: Ejemplo, soporte@ejemplo.com.\n\n"
                "Lo que la app usa:\n\n%s\n\nTus derechos: acceso, rectificación y supresión.\n" % "\n".join(
                    "- %s" % n for n in nombres))

    def ficha_completa(self):
        datos = self.datos()
        lineas = ["# Ficha", ""]
        for tienda in lanzamiento.tiendas_de(datos):
            lineas += ["## %s" % lanzamiento.TIENDAS[tienda], ""]
            if tienda == "google-play":
                lineas += ["### Título", "", "Cartelera de cine", "", "### Descripción corta", "",
                           "Los estrenos y los horarios de tu ciudad", "", "### Descripción completa", "",
                           "Una app independiente para ver los estrenos.", "", "### Palabras objetivo", "",
                           "cartelera de cine, estrenos", ""]
            elif tienda == "app-store":
                lineas += ["### Nombre", "", "Cartelera de cine", "", "### Subtítulo", "", "Estrenos y horarios", "",
                           "### Descripción", "", "Una app independiente para ver los estrenos.", "",
                           "### Palabras clave", "", "funciones,salas,peliculas", "", "### Palabras objetivo", "",
                           "cartelera, estrenos", ""]
            else:
                lineas += ["### Título", "", "Cartelera de cine: estrenos y horarios", "", "### Nombre", "",
                           "Cartelera de cine", "", "### Nombre corto", "", "Cartelera", "",
                           "### Descripción", "", "Los estrenos y los horarios de tu ciudad.", "",
                           "### Palabras objetivo", "", "cartelera de cine", ""]
            if tienda != "web":
                lineas += ["### Guion de capturas", "", "1. La cartelera de hoy.", "2. El detalle de una película.",
                           "3. Los horarios por sala.", "4. Las favoritas.", ""]
        return "\n".join(lineas)

    def escribir_entregables(self, quitar=()):
        datos = self.datos()
        for relativa, _, _, _ in lanzamiento.documentos_esperados(datos):
            write(self.carpeta / relativa, self.ficha_completa() if relativa.startswith("ficha/")
                  else self.texto_legal(quitar))

    def sesion_2(self, aprobar=True):
        self.escribir_entregables()
        self.p("cerrar", "--sesion", "2")
        if aprobar:
            self.aprobar("2")

    def hasta_p2(self, **opciones):
        """Hasta la puerta 2 esperando al juez (la puerta 1 seguida)."""
        self.hasta_p1(**opciones)
        self.juicio(1)
        self.p("decidir", "--puerta", 1, "--juez")
        self.sesion_2()

    def listo(self, **opciones):
        self.hasta_p2(**opciones)
        self.juicio(2)
        self.p("decidir", "--puerta", 2, "--juez")


# ---------------------------------------------------------------------------------------------------------------
# Detección

class DeteccionAndroid(Base):
    """El proyecto Android con anuncios: constantes, el catálogo de versiones, tipos de build y alcances."""

    def setUp(self):
        super().setUp()
        self.salida = self.detectar()
        self.d = self.datos()["deteccion"]

    def test_app_id_version_y_sdk(self):
        self.assertEqual(len(self.d["apps"]), 1, "el build.gradle.kts raíz (apply false) no es una app")
        app = self.d["apps"][0]
        self.assertEqual(app["plataforma"], "android")
        self.assertEqual(app["modulo"], "app")
        self.assertEqual(app["id"], "com.ejemplo.peliculas")  # por la constante APP_ID
        self.assertEqual(app["version"], "1.4.0")  # libs.versions.app.version.name.get()
        self.assertEqual(app["codigo"], "14")
        self.assertEqual(app["min_sdk"], "24")
        self.assertEqual(app["target_sdk"], "35")  # libs.versions.target.sdk ↵ .get()
        self.assertEqual(self.d["plataformas"], ["android"])
        self.assertEqual(self.d["nombre"], "Cartelera")

    def test_tipos_de_build(self):
        self.assertEqual(self.d["apps"][0]["tipos_build"], ["release", "debug", "qa"])

    def test_alcance_de_las_dependencias(self):
        sdks = {s["id"]: s for s in self.d["sdks"]}
        for publicada in ("admob", "crashlytics", "firebase-analytics", "datastore", "retrofit", "okhttp-logging",
                          "chucker-no-op"):
            self.assertTrue(sdks[publicada]["publicada"], publicada)
        self.assertFalse(sdks["chucker"]["publicada"])  # debugImplementation
        self.assertEqual(sdks["chucker"]["configs"], ["debugImplementation"])
        self.assertFalse(sdks["leakcanary"]["publicada"])  # "qaImplementation": qa es un tipo de build
        self.assertEqual(sdks["chucker-no-op"]["categoria"], "sin-efecto")
        self.assertEqual(sdks["chucker"]["categoria"], "depuracion")
        self.assertNotIn("mockwebserver", sdks)  # testImplementation: solo pruebas
        self.assertIn("core/network/build.gradle.kts", sdks["okhttp-logging"]["donde"])

    def test_alias_y_bundles_del_catalogo(self):
        sdks = {s["id"]: s for s in self.d["sdks"]}
        self.assertEqual(sdks["crashlytics"]["coordenadas"], ["com.google.firebase:firebase-crashlytics"])
        self.assertEqual(sdks["firebase-analytics"]["coordenadas"], ["com.google.firebase:firebase-analytics"])
        self.assertEqual(sdks["admob"]["coordenadas"], ["com.google.android.gms:play-services-ads"])

    def test_permisos_por_conjunto_de_fuentes(self):
        permisos = {p["corto"]: p for p in self.d["permisos"]}
        self.assertTrue(permisos["INTERNET"]["publicada"])
        self.assertTrue(permisos["AD_ID"]["publicada"])
        self.assertTrue(permisos["ACCESS_BACKGROUND_LOCATION"]["publicada"])
        self.assertFalse(permisos["SYSTEM_ALERT_WINDOW"]["publicada"], "src/qa no va en la versión publicada")
        self.assertEqual(permisos["SYSTEM_ALERT_WINDOW"]["donde"], ["app/src/qa/AndroidManifest.xml"])

    def test_tools_node_remove_quita_el_permiso_de_una_biblioteca(self):
        # El manifiesto de la app quita READ_CONTACTS (tools:node="remove") que declara un módulo que se lee después
        permisos = {p["corto"]: p for p in self.d["permisos"]}
        self.assertTrue(permisos["READ_CONTACTS"]["quitado"])
        self.assertFalse(permisos["READ_CONTACTS"]["publicada"])
        self.assertNotIn("READ_CONTACTS", lanzamiento.huella(self.d)["permisos"])
        self.assertIn("Permisos de la versión publicada: ACCESS_BACKGROUND_LOCATION, AD_ID, INTERNET\n", self.salida)

    def test_servicios_y_su_atribucion_en_la_interfaz(self):
        servicios = {s["id"]: s for s in self.d["servicios"]}
        self.assertEqual(sorted(servicios), ["justwatch", "tmdb"])  # watch/providers es de JustWatch
        self.assertEqual(servicios["tmdb"]["en_ui"], ["app/src/main/java/com/ejemplo/peliculas/ui/AcercaDeScreen.kt"])
        self.assertEqual(servicios["justwatch"]["en_ui"], [])
        self.assertTrue(servicios["tmdb"]["atribucion"])

    def test_hosts_sin_identificar_e_ignorados(self):
        hosts = [h["host"] for h in self.d["hosts"]]
        # api.themoviedb.org es TMDB; developer.android.com y example.com se ignoran; los textos de values/ y los
        # tests no son llamadas de la app
        self.assertEqual(hosts, ["metricas.cartelera-demo.test"])

    def test_almacenamiento_idiomas_y_versiones(self):
        self.assertEqual(self.d["almacenamiento"], [{"tipo": "DataStore", "archivos": [
            "app/src/main/java/com/ejemplo/peliculas/data/Ajustes.kt"]}])
        self.assertEqual(self.d["idiomas"], ["es"])
        self.assertEqual(self.d["idioma_base"], "en")  # values/ con traducciones: se supone inglés
        self.assertEqual(self.d["versiones"], [{"version": "1.4.0", "fecha": "2026-10-01"},
                                               {"version": "1.3.0", "fecha": "2026-08-15"}])
        self.assertEqual(self.d["tags"], [])

    def test_textos_de_fastlane_y_sin_producto(self):
        self.assertEqual(self.d["recursos_tienda"], {"google-play": {"es-419": {
            "titulo": "Cartelera", "descripcion-corta": "Estrenos y horarios de cine"}}})
        self.assertIsNone(self.d["producto"])
        self.assertIsNone(self.d["agents"])

    def test_avisos_y_proyecto_md(self):
        self.assertTrue(any("OkHttp logging interceptor" in a for a in self.d["avisos"]))
        texto = self.leer("proyecto.md")
        self.assertIn("# Proyecto · Cartelera", texto)
        self.assertIn("- Punto de partida: **Primer lanzamiento** (deducido)", texto)
        self.assertIn("| android | `app` | `com.ejemplo.peliculas` | 1.4.0 | 14 | 24 | 35 | release, debug, qa |", texto)
        self.assertIn("- `SYSTEM_ALERT_WINDOW` (solo depuración)", texto)
        self.assertIn("| Chucker | depuración | no (debugImplementation) |", texto)
        self.assertIn("https://play.google.com/store/apps/details?id=com.ejemplo.peliculas", texto)
        self.assertIn("- Host sin identificar: `metricas.cartelera-demo.test`", texto)
        self.assertIn("- DataStore (", texto)
        self.assertIn("y el predeterminado (se supone en)", texto)
        self.assertIn("## Brechas abiertas", texto)


class DeteccionVarios(Base):
    """Groovy, iOS, web, hb-product, AGENTS.md, tags de git y que la detección nunca escriba en el proyecto."""

    def test_android_simple_en_groovy(self):
        self.proyecto = self.tmp / "simple"
        shutil.copytree(str(FIXTURES / "android-simple"), str(self.proyecto))
        self.detectar()
        d = self.datos()["deteccion"]
        app = d["apps"][0]
        self.assertEqual((app["id"], app["version"], app["codigo"], app["min_sdk"], app["target_sdk"]),
                         ("com.ejemplo.notas", "2.0.1", "7", "23", "34"))
        self.assertEqual(sorted(s["id"] for s in d["sdks"]), ["datastore", "retrofit"])
        self.assertEqual(lanzamiento.datos_esperados(self.datos()), {})
        self.assertEqual([s["id"] for s in d["servicios"]], ["openweather"])
        self.assertEqual(d["servicios"][0]["en_ui"], ["app/src/main/res/values/strings.xml"])
        self.assertEqual(d["hosts"], [])  # api.openweathermap.org es el servicio, no un host desconocido
        self.assertEqual(d["idiomas"], [])
        self.assertIsNone(d["idioma_base"])
        self.assertEqual(d["nombre"], "Notas del clima")
        self.assertEqual(self.datos()["brechas"], {})

    def test_ios_sin_y_con_manifiesto_de_privacidad(self):
        self.proyecto = self.tmp / "ios"
        shutil.copytree(str(FIXTURES / "ios"), str(self.proyecto))
        self.detectar()
        d = self.datos()["deteccion"]
        self.assertEqual(d["plataformas"], ["ios"])
        app = d["apps"][0]
        self.assertEqual((app["id"], app["version"], app["codigo"], app["min_sdk"]),
                         ("com.ejemplo.peliculas.ios", "1.2.0", "5", "16.0"))  # el id de los tests no cuenta
        self.assertEqual(app["tipos_build"], ["Debug", "Release"])
        self.assertEqual([p["corto"] for p in d["permisos"]], ["NSCameraUsageDescription"])
        self.assertEqual(sorted(s["id"] for s in d["sdks"]), ["admob", "crashlytics"])
        self.assertEqual(d["idiomas"], ["en", "es"])
        self.assertEqual(d["nombre"], "Cartelera")
        self.assertEqual(sorted(a["tipo"] for a in d["almacenamiento"]), ["UserDefaults"])
        self.assertEqual(d["recursos_tienda"], {"app-store": {"es-MX": {"nombre": "Cartelera",
                                                                        "palabras-clave": "cine,estrenos"}}})
        self.assertTrue(any("PrivacyInfo.xcprivacy" in a for a in d["avisos"]))
        self.assertIn("sin-xcprivacy", self.datos()["brechas"])
        self.assertIn("https://itunes.apple.com/lookup?bundleId=com.ejemplo.peliculas.ios", self.leer("proyecto.md"))
        write(self.proyecto / "Cartelera" / "PrivacyInfo.xcprivacy", "<plist></plist>\n")
        self.detectar()
        datos = self.datos()
        self.assertEqual(datos["deteccion"]["privacidad_ios"], ["Cartelera/PrivacyInfo.xcprivacy"])
        self.assertFalse(datos["brechas"]["sin-xcprivacy"]["abierta"])

    def test_web_pwa(self):
        self.proyecto = self.tmp / "web"
        shutil.copytree(str(FIXTURES / "web-pwa"), str(self.proyecto))
        self.detectar()
        d = self.datos()["deteccion"]
        self.assertEqual(d["plataformas"], ["web"])
        app = d["apps"][0]
        self.assertTrue(app["pwa"])
        self.assertTrue(app["service_worker"])
        self.assertEqual(app["manifiesto"], "public/manifest.webmanifest")
        self.assertEqual((app["version"], app["nombre"], app["nombre_corto"]), ("0.3.0", "Cartelera Web", "Cartelera"))
        self.assertEqual([s["id"] for s in d["sdks"]], ["posthog"])
        self.assertEqual([s["id"] for s in d["servicios"]], ["tmdb"])
        self.assertEqual([h["host"] for h in d["hosts"]], ["eventos.cartelera-demo.test"])
        self.assertEqual([a["tipo"] for a in d["almacenamiento"]], ["localStorage"])
        self.assertEqual(lanzamiento.tiendas_de(self.datos()), ["web"])

    def test_carpeta_de_hb_product_y_agents(self):
        write(self.proyecto / "product" / "producto.json", json.dumps({"nombre": "Cartelera"}))
        write(self.proyecto / "product" / "04-prd.md", "# PRD\n")
        write(self.proyecto / "product" / "04-legal" / "privacidad-es.md", "# Privacidad\n")
        write(self.proyecto / "product" / "src" / "Fuera.kt", 'val x = "https://ajeno.cartelera-demo.test/"\n')
        self.detectar()
        d = self.datos()["deteccion"]
        self.assertEqual(d["producto"], {"carpeta": "product", "nombre": "Cartelera", "prd": True, "estrategia": False,
                                         "legal": ["product/04-legal/privacidad-es.md"], "validacion": False})
        self.assertNotIn("ajeno.cartelera-demo.test", [h["host"] for h in d["hosts"]])  # product/ no es código
        self.assertIn("- hb-product: product (PRD: sí; estrategia con los canales: no; documentos legales: product/04-legal/privacidad-es.md)",
                      self.leer("proyecto.md"))
        # La sección ## Producto de AGENTS.md dice otra carpeta
        write(self.proyecto / "AGENTS.md", "# Cartelera\n\n## Stack\n\n- Perfil: hb-stack-mobile-kotlin\n\n"
                                          "## Producto\n\n- Carpeta: `docs/producto`\n")
        write(self.proyecto / "docs" / "producto" / "producto.json", json.dumps({"nombre": "Otra"}))
        self.detectar()
        d = self.datos()["deteccion"]
        self.assertEqual(d["producto"]["carpeta"], "docs/producto")
        self.assertEqual(d["agents"], {"titulo": "Cartelera", "perfil": "hb-stack-mobile-kotlin", "producto": True,
                                       "lanzamiento": False})

    def test_tags_de_git(self):
        from helpers import commit_all, git, init_repo
        init_repo(self.proyecto)
        commit_all(self.proyecto, "inicio")
        git(self.proyecto, "tag", "v1.4.0")
        self.detectar()
        self.assertEqual([t["tag"] for t in self.datos()["deteccion"]["tags"]], ["v1.4.0"])

    def test_la_deteccion_no_escribe_en_el_proyecto(self):
        antes = foto(self.proyecto)
        self.detectar()
        self.encargo()
        self.p("cumplimiento", "--comparar")
        self.p("siguiente", "--json")
        self.p("estado")
        self.p("reporte")
        self.assertEqual(foto(self.proyecto), antes)
        self.assertTrue((self.carpeta / "lanzamiento.json").is_file())

    def test_sin_app_reconocida(self):
        self.proyecto = self.tmp / "vacio"
        self.proyecto.mkdir()
        write(self.proyecto / "README.md", "# Nada\n")
        salida = self.detectar()
        self.assertIn("sin plataforma", salida)
        self.assertTrue(any("No se reconoció" in a for a in self.datos()["deteccion"]["avisos"]))

    def test_proyecto_que_no_existe(self):
        self.proyecto = self.tmp / "no-existe"
        self.assertIn("No existe la carpeta del proyecto", self.falla("detectar"))

    def test_cambios_desde_la_deteccion_anterior(self):
        self.detectar()
        gradle = self.proyecto / "app" / "build.gradle.kts"
        gradle.write_text(gradle.read_text(encoding="utf-8").replace(
            "    implementation(libs.datastore)\n",
            "    implementation(libs.datastore)\n    implementation(\"io.sentry:sentry-android:7.0.0\")\n"),
            encoding="utf-8")
        salida = self.detectar()
        self.assertIn("· Cambió desde la detección anterior: sdks +sentry -∅", salida)


# ---------------------------------------------------------------------------------------------------------------
# Funciones puras

class Gradle(unittest.TestCase):
    def test_valor_gradle(self):
        catalogo = {"versions": {"appversionname": "3.1.0", "minsdk": "26"}, "libraries": {}, "bundles": {}}
        texto = ('val VERSION = "9.9"\nandroid {\n  versionName = libs.versions\n      .app.version.name\n'
                 '      .get()\n  minSdk = libs.versions.min.sdk.get().toInt()\n  targetSdk(35)\n'
                 '  versionCode = Config.CODE\n}\n')
        self.assertEqual(lanzamiento.valor_gradle(texto, "versionName", catalogo, {}), "3.1.0")
        self.assertEqual(lanzamiento.valor_gradle(texto, "minSdk(?:Version)?", catalogo, {}), "26")
        self.assertEqual(lanzamiento.valor_gradle(texto, "targetSdk(?:Version)?", catalogo, {}), "35")
        self.assertEqual(lanzamiento.valor_gradle(texto, "versionCode", catalogo, {"CODE": "12"}), "12")
        self.assertIsNone(lanzamiento.valor_gradle(texto, "applicationId", catalogo, {}))

    def test_alcance(self):
        tipos = ["release", "debug", "qa"]
        casos = {"implementation": "publicada", "api": "publicada", "releaseImplementation": "publicada",
                 "freeImplementation": "publicada", "debugImplementation": "depuracion",
                 '"qaImplementation"': "depuracion", "testImplementation": "pruebas",
                 "androidTestImplementation": "pruebas", "ksp": "build", "kapt": "build", "compileOnly": "build",
                 "debugRuntimeOnly": "depuracion", "alias": None, "project": None}
        for conf, esperado in casos.items():
            self.assertEqual(lanzamiento.alcance(conf, tipos), esperado, conf)

    def test_catalogo_toml(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "libs.versions.toml"
            write(ruta, '[versions]\nkotlin = "2.0.0" # comentario\n\n[libraries]\n'
                        'a-b = { module = "g.h:a-b", version.ref = "kotlin" }\nc = "g.h:c:1.0"\n'
                        'd-e = { group = "g.i", name = "d-e" }\n\n[bundles]\ntodo = ["a-b", "c"]\n')
            catalogo = lanzamiento.leer_toml_catalogo(ruta)
        self.assertEqual(catalogo["versions"], {"kotlin": "2.0.0"})
        self.assertEqual(catalogo["libraries"], {"ab": "g.h:a-b", "c": "g.h:c", "de": "g.i:d-e"})
        self.assertEqual(catalogo["bundles"], {"todo": ["ab", "c"]})


class Utilidades(unittest.TestCase):
    def test_hoy_fijado_y_mal_escrito(self):
        os.environ["HB_LAUNCH_HOY"] = "2026-03-04"
        try:
            self.assertEqual(lanzamiento.hoy().isoformat(), "2026-03-04")
            os.environ["HB_LAUNCH_HOY"] = "04/03/2026"
            with self.assertRaises(lanzamiento.Fallo):
                lanzamiento.hoy()
        finally:
            os.environ["HB_LAUNCH_HOY"] = HOY

    def test_numero(self):
        self.assertEqual(lanzamiento.numero(1234.0), "1 234")
        self.assertEqual(lanzamiento.numero(0.35), "0,35")
        self.assertEqual(lanzamiento.numero(None), "—")

    def test_bloque_conserva_el_texto_del_autor(self):
        texto = "# Medición\n\n<!-- hb-launch:medicion -->\nviejo\n<!-- /hb-launch:medicion -->\n\n## Lectura\n\nMío\n"
        nuevo = lanzamiento.bloque(texto, "medicion", "| tabla |")
        self.assertIn("<!-- hb-launch:medicion -->\n| tabla |\n<!-- /hb-launch:medicion -->", nuevo)
        self.assertNotIn("viejo", nuevo)
        self.assertTrue(nuevo.endswith("## Lectura\n\nMío\n"))
        self.assertTrue(lanzamiento.bloque("# Sin marcas", "x", "hola").endswith(
            "<!-- hb-launch:x -->\nhola\n<!-- /hb-launch:x -->\n"))


class LineaDeComandos(Base):
    """El script de verdad, en otro proceso: los códigos de salida, el candado y la carpeta por defecto."""

    def test_ayuda_de_cada_comando(self):
        for comando in ("detectar", "encargo", "tienda", "declaracion", "fuente", "hallazgo", "cumplimiento", "tarea",
                        "ficha", "metricas", "umbral", "medir", "cerrar", "revision", "juicio", "decidir", "checklist",
                        "publicar", "ciclo", "siguiente", "estado", "reporte"):
            resultado = self.cli(comando, "--help")
            self.assertEqual(resultado.returncode, 0, comando + resultado.stderr)
            self.assertIn("--carpeta", resultado.stdout)

    def test_error_sin_traza_y_sin_candado(self):
        resultado = self.cli("tienda", "--tienda", "google-play", "--carpeta", self.carpeta)
        self.assertEqual(resultado.returncode, 1)
        self.assertIn("✖ No hay ningún lanzamiento", resultado.stderr)
        self.assertNotIn("Traceback", resultado.stderr)
        self.assertFalse((self.carpeta / lanzamiento.CANDADO).exists())

    def test_carpeta_por_defecto_y_la_de_agents(self):
        resultado = self.cli("detectar", "--proyecto", self.proyecto)
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        self.assertTrue((self.proyecto / "launch" / "lanzamiento.json").is_file())
        self.assertFalse((self.proyecto / "launch" / lanzamiento.CANDADO).exists())
        # Desde la carpeta del lanzamiento, sin --carpeta ni --proyecto
        resultado = self.cli("estado", cwd=self.proyecto / "launch")
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        self.assertIn("# Estado · Cartelera", resultado.stdout)
        # La línea Carpeta: de ## Lanzamiento en AGENTS.md
        write(self.proyecto / "AGENTS.md", "# Cartelera\n\n## Lanzamiento\n\n- Carpeta: `docs/lanzamiento`\n")
        resultado = self.cli("detectar", "--proyecto", self.proyecto)
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        self.assertTrue((self.proyecto / "docs" / "lanzamiento" / "lanzamiento.json").is_file())

    def test_candado_viejo_se_quita(self):
        self.detectar()
        candado = self.carpeta / lanzamiento.CANDADO
        candado.write_text("", encoding="utf-8")
        viejo = candado.stat().st_mtime - 120
        os.utime(str(candado), (viejo, viejo))
        resultado = self.cli("estado", "--carpeta", self.carpeta)
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        self.assertFalse(candado.exists())

    def test_siguiente_json_sin_registro_y_con_registro_roto(self):
        resultado = self.cli("siguiente", "--json", "--carpeta", self.carpeta, "--proyecto", self.proyecto)
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        paso = json.loads(resultado.stdout)
        self.assertEqual((paso["tipo"], paso["quien"], paso["requiere_persona"]), ("sesion", "subagente", True))
        self.assertEqual(paso["pasos"][0]["sesion"], "0")
        self.assertIn("texto_autonomo", paso["pasos"][0])
        self.assertFalse(self.carpeta.exists(), "siguiente --json sin registro no crea nada")
        write(self.carpeta / "lanzamiento.json", "{roto")
        resultado = self.cli("siguiente", "--json", "--carpeta", self.carpeta, "--proyecto", self.proyecto)
        self.assertEqual(resultado.returncode, 1)
        paso = json.loads(resultado.stdout)
        self.assertEqual((paso["tipo"], paso["quien"], paso["requiere_persona"]), ("error", "usuario", True))
        self.assertIn("no es JSON válido", paso["motivo"])
        self.assertFalse((self.carpeta / lanzamiento.CANDADO).exists())

    def test_registro_de_una_version_mas_nueva(self):
        self.detectar()
        datos = json.loads(self.leer("lanzamiento.json"))
        datos["formato"] = lanzamiento.FORMATO + 1
        write(self.carpeta / "lanzamiento.json", json.dumps(datos))
        self.assertIn("versión más nueva", self.falla("estado"))


if __name__ == "__main__":
    unittest.main()
