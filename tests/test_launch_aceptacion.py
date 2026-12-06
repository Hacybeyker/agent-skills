"""Tests de aceptación de hb-launch 0.1.0 (§ 10 de la especificación), de punta a punta y con proyectos inventados:

1. Una app Android publicada, con AGENTS.md y sin carpeta de hb-product: detección, matriz y plan priorizado.
2. Un primer lanzamiento que parte de una carpeta de hb-product (PRD y documentos legales de la 4b).
3. Una app web (PWA): omite lo que es propio de las tiendas.
4. El modo autónomo, sin cuenta ni CSV de métricas: termina «listo para publicar» sin pedir a nadie.
5. La coherencia legal: un SDK del código que falta en la política hace fallar la revisión de la sesión 2.
"""
import json
import re
import shlex
import subprocess
import sys
import unittest

import test_launch as base
from helpers import ENV, write

lanzamiento = base.lanzamiento
URL_FICHA = "https://play.google.com/store/apps/details?id=com.ejemplo.peliculas"


def setUpModule():
    base.setUpModule()


class AndroidPublicada(base.Base):
    """Criterio 1: la cartelera con anuncios, publicada en Google Play, con el AGENTS.md de hb-setup."""

    def test_deteccion_matriz_y_plan_sin_prd(self):
        write(self.proyecto / "AGENTS.md", "# Cartelera\n\n## Stack\n\n- Perfil: hb-stack-mobile-kotlin\n\n"
                                          "## Comandos\n\n| Para | Comando |\n| --- | --- |\n")
        salida = self.detectar()
        self.assertIn("solo depuración: Chucker, LeakCanary", salida)
        self.p("tienda", "--tienda", "google-play", "--url", URL_FICHA, "--nota", "4,1", "--descargas", "10 k+",
               "--privacidad", "https://example.com/privacidad")
        self.encargo()
        texto = self.leer("proyecto.md")
        self.assertIn("- Punto de partida: **App publicada** (deducido)", texto)
        self.assertIn("- AGENTS.md: sí (perfil hb-stack-mobile-kotlin)", texto)
        self.assertIn("- hb-product: no hay carpeta (se trabaja con el código y la ficha)", texto)
        self.p("cerrar", "--sesion", "0")
        # Lo publicado contra el código: la declaración y la política de privacidad
        write(self.carpeta / "legal" / "publicada-privacidad.md", "Usamos Google AdMob y Firebase para los anuncios "
                                                                  "y los fallos.\n")
        self.p("declaracion", "--politica", self.carpeta / "legal" / "publicada-privacidad.md")
        self.p("declaracion", "--tienda", "google-play", "--datos", "ids-dispositivo,info-app-rendimiento")
        brechas = self.datos()["brechas"]
        self.assertNotIn("politica:servicio:justwatch", brechas, "JustWatch solo es una fuente de datos que se "
                                                                 "atribuye: la política nombra a quien recibe datos")
        for clave in ("no-declarado:google-play:ubicacion", "politica:servicio:tmdb",
                      "sin-atribucion:justwatch", "permiso-sensible:ACCESS_BACKGROUND_LOCATION",
                      "desarrollo:okhttp-logging"):
            self.assertTrue(brechas[clave]["abierta"], clave)
        self.assertFalse(brechas["sin-declaracion:google-play"]["abierta"], "resuelta al registrar la declaración")
        self.assertNotIn("sin-politica:google-play", brechas)
        # La 1b: TMDB y JustWatch con sus condiciones de atribución y de uso comercial, con su fuente oficial
        terminos = self.fuente()
        self.p("cumplimiento", "--tienda", "google-play", "--tema", "terceros", "--elemento", "tmdb", "--estado",
               "riesgo", "--correccion", "Pedir a TMDB el acuerdo comercial porque la app muestra anuncios",
               "--urgencia", "alta", "--donde", "otro", "--fuentes", terminos, "--abogado")
        self.p("cumplimiento", "--tienda", "google-play", "--tema", "terceros", "--elemento", "justwatch",
               "--estado", "bloqueante", "--correccion", "Mostrar la atribución a JustWatch junto a las plataformas",
               "--urgencia", "alta", "--donde", "codigo", "--fuentes", terminos, "--brechas",
               brechas["sin-atribucion:justwatch"]["id"])
        self.sesion_1a()
        self.sesion_1b(estado_brechas="bloqueante", donde="codigo")
        self.sesion_1c()
        self.escribir_plan()
        self.p("cerrar", "--sesion", "1d")
        plan = self.leer("2-plan.md")
        datos = self.datos()
        bloqueantes = [f["id"] for f in lanzamiento.filas_abiertas(datos, "bloqueante")]
        riesgos = [f["id"] for f in lanzamiento.filas_abiertas(datos, "riesgo")]
        self.assertTrue(bloqueantes and riesgos)
        posicion = {i: re.search(r"\b%s\b" % i, plan).start() for i in bloqueantes + riesgos}
        self.assertLess(max(posicion[i] for i in bloqueantes), min(posicion[i] for i in riesgos))
        self.assertEqual(sorted(t["bloquea"] for t in datos["tareas"].values()), [True, True])
        paso = self.siguiente()
        self.assertEqual((paso["tipo"], paso["punto"]), ("juicio", "publicada"))
        self.juicio(1)
        self.p("decidir", "--puerta", 1, "--juez")
        self.assertIn("M3 · Revisión de un abogado antes de publicar: C-1", self.leer("3-checklist.md"))


class DesdeHbProduct(base.Base):
    """Criterio 2: un primer lanzamiento con la carpeta de hb-product (PRD y documentos legales de la 4b)."""

    fixture = "android-simple"
    encargo_args = base.ENCARGO + ("--objetivo", "Ingresos pequeños con anuncios", "--exito",
                                   "500 instalaciones en 28 días")

    def test_llega_a_la_puerta_1_desde_el_prd(self):
        write(self.proyecto / "product" / "producto.json", json.dumps({"nombre": "Notas del clima"}))
        write(self.proyecto / "product" / "04-prd.md", "# PRD\n\n| ID | Métrica | Meta |\n| --- | --- | --- |\n"
                                                       "| M-01 | Instalaciones | 500 en 28 días |\n")
        write(self.proyecto / "product" / "04-legal" / "privacidad-es.md", "# Política de privacidad\n")
        write(self.proyecto / "product" / "04-legal" / "terminos-es.md", "# Términos\n")
        self.sesion0()
        datos = self.datos()
        self.assertEqual(lanzamiento.punto_de(datos), "primer-lanzamiento")
        self.assertEqual(datos["deteccion"]["producto"]["legal"], ["product/04-legal/privacidad-es.md",
                                                                   "product/04-legal/terminos-es.md"])
        self.assertIn("(PRD: sí; estrategia con los canales: no; documentos legales: product/04-legal/privacidad-es.md, "
                      "product/04-legal/terminos-es.md)", self.leer("proyecto.md"))
        self.sesion_1a()
        self.sesion_1b()
        self.p("umbral", "--metrica", "instalaciones", "--minimo", "500", "--origen", "prd", "--texto",
               "M-01 del PRD de hb-product", "--dias", "28")
        write(self.carpeta / "1-medicion.md", "# 1c\n\nU-1 del PRD.\n")
        self.p("cerrar", "--sesion", "1c")
        self.aprobar("1c")
        self.sesion_1d()
        paso = self.siguiente()
        self.assertEqual((paso["tipo"], paso["pasos"][0]["puerta"]), ("juicio", 1))
        self.juicio(1)
        self.p("decidir", "--puerta", 1, "--juez")
        paso = self.siguiente()
        self.assertEqual([p["sesion"] for p in paso["pasos"]], ["2"])
        self.assertIn("Si existen los documentos de la 4b de hb-product, parte de ellos.", paso["pasos"][0]["texto"])
        documentos = [r for r, _, _, _ in lanzamiento.documentos_esperados(self.datos())]
        self.assertIn("legal/atribuciones-es-419.md", documentos)  # OpenWeather
        self.assertNotIn("legal/eliminacion-datos-es-419.md", documentos)
        self.assertEqual(self.datos()["umbrales"]["U-1"]["origen"], "prd")
        self.p("reporte")
        self.assertIn("el PRD de hb-product", self.leer("reporte.html"))


class WebPwa(base.Base):
    """Criterio 3: una PWA sin tienda de apps."""

    fixture = "web-pwa"
    encargo_args = ("--tiendas", "web", "--paises", "todos", "--idiomas", "es-419", "--persona", "natural",
                    "--metricas", "ninguno", "--modo", "guiado", "--publica", "dueno", "--versionar", "no")

    def test_omite_lo_propio_de_las_tiendas(self):
        self.sesion0()
        datos = self.datos()
        self.assertNotIn("cuenta", lanzamiento.faltas_encargo(datos))
        temas = [(t, tema, e) for t, tema, e, _ in lanzamiento.temas_requeridos(datos)]
        self.assertEqual(temas, [("web", "privacidad", None), ("web", "ley", None), ("web", "marcas", None),
                                 ("web", "terceros", "tmdb")])
        documentos = [r for r, _, _, _ in lanzamiento.documentos_esperados(datos)]
        self.assertFalse([r for r in documentos if r.startswith("formularios/")], documentos)
        self.assertIn("la web no tiene declaración", self.falla("declaracion", "--tienda", "web", "--datos",
                                                                 "ninguno"))
        self.assertEqual(sorted(datos["brechas"]), ["host:eventos.cartelera-demo.test", "sin-atribucion:tmdb"])
        self.investigar()
        self.sesion_1d()
        self.juicio(1)
        self.p("decidir", "--puerta", 1, "--juez")
        ficha = self.leer("ficha/es-419.md")
        self.assertIn("## Web", ficha)
        self.assertIn("### Nombre corto (short_name)", ficha)
        self.assertNotIn("Guion de capturas", ficha)
        self.sesion_2()
        salida = self.p("ficha")
        self.assertIn("Nombre corto (short_name): 9/12", salida)
        self.assertIn("Descripción (meta description): 41/160", salida)
        checklist = self.p("checklist")
        self.assertNotIn("M2", checklist)
        self.assertNotIn("M4", checklist)
        self.juicio(2)
        self.p("decidir", "--puerta", 2, "--juez")
        self.assertEqual(self.siguiente()["estado_final"], "listo-para-publicar")
        self.assertIn("Publicada 0.3.0 en Web", self.p("publicar", "--tienda", "web", "--pista", "produccion"))


class Autonomo(base.Base):
    """Criterio 4: sin cuenta ni CSV de métricas, el orquestador sigue `siguiente --json` hasta el final."""

    def hacer(self, paso):
        if paso["tipo"] == "sesion":
            sesion = paso["sesion"]
            if sesion == "0":
                self.p("cerrar", "--sesion", "0")
            elif sesion == "1a":
                self.sesion_1a(aprobar=False)
            elif sesion == "1b":
                self.sesion_1b(aprobar=False)
            elif sesion == "1c":
                self.sesion_1c(aprobar=False)
            elif sesion == "1d":
                self.sesion_1d()
            elif sesion == "2":
                self.escribir_entregables()
                self.p("cerrar", "--sesion", "2")
            else:
                self.fail("sesión inesperada: %s" % sesion)
        elif paso["tipo"] == "revision":
            self.aprobar(paso["sesion"])
        elif paso["tipo"] == "juicio":
            self.juicio(paso["puerta"])
        elif paso["tipo"] == "decision":
            comando = paso["comando"].replace("python3 -I", shlex.quote(sys.executable) + " -I")
            resultado = subprocess.run(comando, shell=True, env=dict(ENV, HB_LAUNCH_HOY=base.HOY),
                                       capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(resultado.returncode, 0, resultado.stderr)
        else:
            self.fail("paso inesperado: %s" % paso)

    def test_termina_listo_para_publicar_sin_pedir_a_nadie(self):
        primero = self.siguiente()
        self.assertTrue(primero["requiere_persona"])
        self.assertIn("modo autónomo", primero["pasos"][0]["texto_autonomo"])
        self.detectar()
        self.p("encargo", "--modo", "autonomo", "--supuestos")
        vistos = []
        for _ in range(40):
            paso = self.siguiente()
            if paso["tipo"] == "fin":
                break
            self.assertFalse(paso["requiere_persona"], paso)
            self.assertIn(paso["quien"], ("subagente", "orquestador"))
            vistos.append(paso["tipo"])
            for uno in paso["pasos"]:
                self.assertFalse(uno["requiere_persona"], uno)
                self.hacer(uno)
        self.assertEqual((paso["tipo"], paso["estado_final"], paso["requiere_persona"]),
                         ("fin", "listo-para-publicar", True))
        self.assertEqual(vistos.count("decision"), 2)
        self.assertNotIn("puerta", vistos)
        datos = self.datos()
        claves = [s["clave"] for s in datos["supuestos"]]
        for clave in ("tiendas", "idiomas", "paises", "cuenta", "metricas", "publica", "documentos_url"):
            self.assertIn(clave, claves)
        self.assertEqual(datos["encargo"]["metricas"], "ninguno")
        self.assertIn("## Supuestos sin confirmar", self.leer("proyecto.md"))
        self.assertIn("Supuestos sin confirmar", self.leer("reporte.html"))
        checklist = self.leer("3-checklist.md")
        self.assertIn("M1 · Los documentos legales están publicados en la web que elija el dueño", checklist)
        self.assertIn("M2 · Cuenta personal nueva de Google Play", checklist)
        self.assertEqual([d["por"] for d in datos["decisiones"]], ["juez", "juez"])
        self.assertTrue(all(u["origen"] == "supuesto" for u in datos["umbrales"].values()))


class CoherenciaLegalIos(base.Base):
    """Criterio 5, en iOS: Crashlytics está en el Podfile y la política no lo nombra."""

    fixture = "ios"
    encargo_args = ("--tiendas", "app-store", "--paises", "MX", "--idiomas", "es-MX", "--cuenta", "empresa",
                    "--persona", "empresa", "--metricas", "csv", "--modo", "guiado", "--publica", "dueno",
                    "--versionar", "si")

    def test_un_sdk_que_falta_hace_fallar_la_revision(self):
        write(self.proyecto / "Cartelera" / "PrivacyInfo.xcprivacy", "<plist></plist>\n")
        self.hasta_p1()
        self.juicio(1)
        self.p("decidir", "--puerta", 1, "--juez")
        documentos = [r for r, _, _, _ in lanzamiento.documentos_esperados(self.datos())]
        self.assertIn("formularios/app-store/etiqueta-privacidad.md", documentos)
        self.assertIn("### Palabras clave\n\ncine,estrenos\n", self.leer("ficha/es-MX.md"))  # de fastlane
        self.escribir_entregables()
        self.p("cerrar", "--sesion", "2")
        politica = self.carpeta / "legal" / "privacidad-es-MX.md"
        write(politica, self.texto_legal(quitar=("sdk:crashlytics",)))
        error = self.falla("revision", "--sesion", "2", "--resultado", "aprobada")
        self.assertIn("la política de privacidad en es-MX no menciona el SDK Firebase Crashlytics", error)
        write(politica, politica.read_text(encoding="utf-8") + "Los fallos los recoge Firebase Crashlytics.\n")
        self.aprobar("2")
        self.juicio(2)
        self.p("decidir", "--puerta", 2, "--juez")
        self.assertEqual(self.siguiente()["estado_final"], "listo-para-publicar")


if __name__ == "__main__":
    unittest.main()
