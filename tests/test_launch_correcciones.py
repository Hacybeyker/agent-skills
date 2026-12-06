"""Tests de hb-launch 0.3.0: lo que salió de la prueba real de punta a punta.

La salida corta de los comandos que registran, las lecturas del código con su archivo, corregir lo registrado (fuentes,
hallazgos y tareas), los comandos de solo lectura (`listar`, `checklist --ver`), reabrir una sesión aprobada, los
entregables que describen tareas sin hacer (K9), las URL editables (M1), lo mínimo de la política (K5), la ficha
publicada leída de su página, las mejoras de visibilidad anotadas a mano y la detección nueva (el registro de red en la
versión publicada, la copia de seguridad, la orientación fija, la política dentro de la app y la atribución con logo).
"""
import json
import subprocess
import unittest

import test_launch as base
from helpers import write

lanzamiento = base.lanzamiento


def setUpModule():
    base.setUpModule()


def ids(texto):
    return texto.split(" · ")[0].replace("✔", "").strip()


class SalidaCorta(base.Base):
    """Un comando que registra no repite el paso siguiente; uno que mueve el flujo lo muestra en el modo guiado."""

    def test_registrar_no_repite_el_paso_siguiente(self):
        self.sesion0()
        salida = self.p("fuente", "--sesion", "1b", "--url", "https://example.com/p", "--tipo", "oficial", "--titulo",
                        "Política", "--fecha", "2026-11-01")
        self.assertNotIn("Siguiente paso", salida)
        salida = self.p("umbral", "--metrica", "instalaciones", "--minimo", "100", "--origen", "supuesto", "--texto",
                        "Sin datos todavía")
        self.assertNotIn("Siguiente paso", salida)
        self.assertIn("· El paso siguiente lo muestra `siguiente`.", salida)

    def test_cerrar_muestra_el_paso_en_el_guiado_y_no_en_el_autonomo(self):
        self.detectar()
        self.encargo()
        self.assertIn("Siguiente paso", self.p("cerrar", "--sesion", "0"))
        self.p("encargo", "--modo", "autonomo")
        self.sesion_1a(aprobar=False)
        salida = self.p("revision", "--sesion", "1a", "--resultado", "aprobada")
        self.assertNotIn("Siguiente paso", salida)
        self.assertIn("siguiente --json", salida)

    def test_textos_con_rutas_absolutas_y_cierre_sin_pegar_siguiente(self):
        self.sesion0()
        paso = next(p for p in self.siguiente()["pasos"] if p.get("sesion") == "1b")
        self.assertIn(str(lanzamiento.CARPETA_SKILL / "references" / "cumplimiento.md"), paso["texto"])
        self.assertIn("--carpeta %s" % self.carpeta, paso["texto"])
        self.assertIn("no pegues `siguiente`", paso["texto"])


class LecturasDelCodigo(base.Base):
    def setUp(self):
        super().setUp()
        self.sesion0()

    def test_va_con_archivo_relativo_y_resumen(self):
        self.assertIn("ruta relativa", self.falla("fuente", "--sesion", "1b", "--tipo", "codigo", "--titulo", "X",
                                                  "--archivo", "/Users/alguien/app/A.kt", "--resumen",
                                                  "Abre la pantalla de detalle"))
        self.assertIn("ruta relativa", self.falla("fuente", "--sesion", "1b", "--tipo", "codigo", "--titulo", "X",
                                                  "--archivo", "file:///tmp/A.kt", "--resumen", "Abre el detalle"))
        self.assertIn("a dónde lleva", self.falla("fuente", "--sesion", "1b", "--tipo", "codigo", "--titulo", "X",
                                                  "--archivo", "app/A.kt"))
        ident = ids(self.p("fuente", "--sesion", "1b", "--tipo", "codigo", "--titulo", "El botón Reproducir",
                           "--archivo", "app/src/main/Detalle.kt:42", "--resumen",
                           "Abre la página de TMDB de la película en el navegador, no la plataforma"))
        self.assertEqual(self.datos()["fuentes"][ident]["url"], "app/src/main/Detalle.kt:42")

    def test_oficial_sin_fecha_sugiere_la_vigencia_de_hoy(self):
        self.assertIn("--vigencia \"vigente al 2026-12-01\"", self.falla(
            "fuente", "--sesion", "1b", "--url", "https://example.com/x", "--tipo", "oficial", "--titulo", "X"))


class CorregirLoRegistrado(base.Base):
    def setUp(self):
        super().setUp()
        self.sesion0()

    def test_fuente_se_corrige_y_se_reemplaza(self):
        s1 = self.fuente()
        s2 = self.fuente()
        self.assertIn("lleva lo que cambia", self.falla("fuente", "--id", s1))
        self.assertIn("resumen", self.p("fuente", "--id", s1, "--resumen", "Solo con la pantalla bloqueada"))
        self.p("fuente", "--id", s1, "--reemplazada-por", s2)
        fuente = self.datos()["fuentes"][s1]
        self.assertEqual(fuente["resumen"], "Solo con la pantalla bloqueada")
        self.assertEqual(fuente["reemplazada_por"], s2)
        self.assertEqual(fuente["historial"][0]["campo"], "resumen")
        self.assertIn("otra fuente", self.falla("fuente", "--id", s1, "--reemplazada-por", s1))

    def test_lote_de_fuentes_todo_o_nada(self):
        lote = self.tmp / "lote.json"
        write(lote, json.dumps([{"tipo": "tienda", "url": "https://example.com/b/1", "titulo": "Búsqueda 1"},
                                {"tipo": "tienda", "url": "https://example.com/b/2", "titulo": "Búsqueda 2"}]))
        self.assertIn("2 fuentes del lote: S-1, S-2", self.p("fuente", "--sesion", "1a", "--lote", lote))
        write(lote, json.dumps([{"tipo": "tienda", "url": "https://example.com/b/3", "titulo": "Búsqueda 3"},
                                {"tipo": "oficial", "url": "https://example.com/b/4", "titulo": "Sin fecha"}]))
        self.assertIn("La fuente 2 del lote", self.falla("fuente", "--sesion", "1a", "--lote", lote))
        self.assertEqual(len(self.datos()["fuentes"]), 2, "un lote con un error no registra ninguna")
        write(lote, "{}")
        self.assertIn("una lista de fuentes", self.falla("fuente", "--sesion", "1a", "--lote", lote))

    def test_hallazgo_se_corrige_queda_obsoleto_y_se_dirige_a_otra_sesion(self):
        s1 = self.fuente("1a", "tienda", fecha=None)
        h1 = ids(self.p("hallazgo", "--sesion", "1a", "--texto", "Las capturas muestran pósters de terceros",
                        "--fuentes", s1, "--para", "1d"))
        self.assertIn("--para lleva", self.falla("hallazgo", "--sesion", "1a", "--texto", "X", "--fuentes", s1,
                                                 "--para", "9"))
        self.p("hallazgo", "--id", h1, "--texto", "Las capturas 2 y 3 muestran pósters de terceros")
        hallazgo = self.datos()["hallazgos"][h1]
        self.assertEqual(hallazgo["historial"][0]["texto"], "Las capturas muestran pósters de terceros")
        self.assertIn("motivo", self.falla("hallazgo", "--id", h1, "--obsoleto", "no"))
        self.p("hallazgo", "--id", h1, "--obsoleto", "Lo corrige el hallazgo siguiente")
        self.assertTrue(self.datos()["hallazgos"][h1]["obsoleto"])

    def test_tarea_se_corrige(self):
        self.assertIn("No existe C-1", self.falla("tarea", "--texto", "Quitar el log de red", "--motivo", "C-1"))
        t1 = ids(self.p("tarea", "--texto", "Quitar el log de red", "--motivo", "Pedido del revisor").replace(
            "✔ ", ""))
        self.p("tarea", "--id", t1, "--texto", "Dejar el log de red solo en depuración", "--urgencia", "alta")
        tarea = self.datos()["tareas"][t1]
        self.assertEqual((tarea["texto"], tarea["urgencia"]), ("Dejar el log de red solo en depuración", "alta"))
        self.assertIn("no existen", self.falla("tarea", "--id", t1, "--asumida-en", "legal/no-existe.md"))
        self.assertIn("lleva lo que cambia", self.falla("tarea", "--id", t1))


class HallazgosEnLaSesion(base.Base):
    def test_la_1d_recibe_los_hallazgos_dirigidos_y_el_plan_los_cita(self):
        self.sesion0()
        s1 = self.fuente("1a", "tienda", fecha=None)
        self.p("hallazgo", "--sesion", "1a", "--texto", "Marcas ajenas en las capturas", "--fuentes", s1, "--para",
               "1d")
        self.investigar()
        paso = next(p for p in self.siguiente()["pasos"] if p.get("sesion") == "1d")
        self.assertIn("H-1 (de la 1a): Marcas ajenas en las capturas", paso["texto"])
        write(self.carpeta / "2-plan.md", "# Plan\n\nNada.\n")
        self.assertIn("no dice qué se hace con el hallazgo H-1", self.falla("cerrar", "--sesion", "1d"))
        self.sesion_1d()


class Listar(base.Base):
    def test_listas_de_solo_lectura(self):
        self.sesion0()
        s1 = self.fuente()
        self.p("hallazgo", "--sesion", "1b", "--texto", "La política es un documento editable", "--fuentes", s1)
        self.assertIn("%s · 1b · oficial · 2026-11-01" % s1, self.p("listar", "fuentes"))
        self.assertEqual(self.p("listar", "fuentes", "--sesion", "1a").strip(), "(sin fuentes de la sesión 1a)")
        self.assertEqual(json.loads(self.p("listar", "fuentes", "--json"))[0]["id"], s1)
        self.assertIn("H-1 · 1b · La política es un documento editable", self.p("listar", "hallazgos"))
        self.sesion_1a(aprobar=False)
        self.p("revision", "--sesion", "1a", "--resultado", "devuelta", "--observaciones", "Falta el inglés")
        self.assertIn("devuelta: Falta el inglés", self.p("listar", "revisiones", "--sesion", "1a"))
        self.assertIn("B-", self.p("listar", "brechas"))

    def test_el_contexto_del_juez_y_el_checklist_sin_escribir(self):
        self.hasta_p1()
        salida = self.p("listar", "juez")
        for parte in ("Puerta 1 · Plan · rúbrica:", "Revisiones (con sus observaciones):", "Matriz de cumplimiento:",
                      "Visibilidad:", "Tareas:"):
            self.assertIn(parte, salida)
        self.assertIn("listar juez --puerta 1", self.siguiente()["pasos"][0]["texto"])
        self.juicio(1)
        self.p("decidir", "--puerta", 1, "--juez")
        self.sesion_2()
        (self.carpeta / "3-checklist.md").unlink()
        self.p("checklist", "--ver")
        self.assertFalse((self.carpeta / "3-checklist.md").exists(), "--ver no escribe nada")
        self.assertIn("Checklist:", self.p("listar", "juez", "--puerta", 2))


class Revision(base.Base):
    def test_la_correccion_tiene_su_propio_texto_y_la_segunda_vuelta_trae_la_primera(self):
        self.sesion0()
        self.sesion_1a(aprobar=False)
        self.p("revision", "--sesion", "1a", "--resultado", "devuelta", "--observaciones", "1) Falta el inglés")
        paso = next(p for p in self.siguiente()["pasos"] if p.get("sesion") == "1a")
        self.assertNotIn(lanzamiento.INSTRUCCIONES["1a"][:60], paso["texto"])
        self.assertIn("Corrige solo esos puntos", paso["texto"])
        self.p("cerrar", "--sesion", "1a")
        revision = next(p for p in self.siguiente()["pasos"] if p["tipo"] == "revision")
        self.assertIn("Segunda vuelta", revision["texto"])
        self.assertIn("«1) Falta el inglés»", revision["texto"])
        self.assertIn("--resultado aprobada --observaciones", revision["texto"])

    def test_reabrir_una_sesion_aprobada(self):
        self.sesion0()
        self.investigar()
        self.assertIn("no está cerrada", self.falla("reabrir", "--sesion", "1d", "--motivo",
                                                    "Algo que falta en el plan de verdad"))
        self.assertIn("--motivo lleva", self.falla("reabrir", "--sesion", "1a", "--motivo", "corto"))
        self.assertIn("Se reabren", self.falla("reabrir", "--sesion", "0", "--motivo", "Cualquier motivo largo"))
        salida = self.p("reabrir", "--sesion", "1a", "--motivo", "1-ficha.md dice que el botón abre la plataforma",
                        "--desde", "revisión de la 2")
        self.assertIn("reabierta para corregir", salida)
        datos = self.datos()
        self.assertFalse(lanzamiento.cerrada(datos, "1a"))
        self.assertTrue(lanzamiento.cerrada(datos, "1b"), "las demás sesiones quedan como están")
        paso = next(p for p in self.siguiente()["pasos"] if p.get("sesion") == "1a")
        self.assertIn("Reabierta después de aprobada (revisión de la 2): 1-ficha.md dice", paso["texto"])
        self.p("cerrar", "--sesion", "1a")
        revision = next(p for p in self.siguiente()["pasos"] if p["tipo"] == "revision")
        self.assertIn("Segunda vuelta", revision["texto"])
        self.aprobar("1a")


class Entregables(base.Base):
    def test_k9_un_documento_que_describe_una_tarea_sin_hacer(self):
        self.hasta_p2()
        t1 = ids(self.p("tarea", "--texto", "Mostrar el logo de TMDB en Acerca de", "--motivo", "Atribución de TMDB"))
        self.p("tarea", "--id", t1, "--asumida-en", "legal/atribuciones-es-419.md,ficha/es-419.md")
        k9 = [i for i in lanzamiento.items_checklist(self.carpeta, self.datos()) if i[0] == "K9"][0]
        self.assertEqual(k9[2], "falta")
        self.assertIn("ficha/es-419.md, legal/atribuciones-es-419.md describe %s (sin hacer)" % t1, k9[1])
        self.assertIn("Ya la describen: ficha/es-419.md, legal/atribuciones-es-419.md", self.leer("tareas.md"))
        self.p("tarea", "--hecha", t1, "--nota", "PR 12")
        k9 = [i for i in lanzamiento.items_checklist(self.carpeta, self.datos()) if i[0] == "K9"][0]
        self.assertEqual(k9[2], "ok")

    def test_m1_con_una_url_editable_y_m5_con_datos_del_duenio(self):
        self.encargo_args = base.ENCARGO[:-1] + ("https://docs.google.com/document/d/abc123/edit",)
        self.hasta_p2()
        m1 = [i for i in lanzamiento.items_checklist(self.carpeta, self.datos()) if i[0] == "M1"][0]
        self.assertIn("se puede editar", m1[1])
        self.assertIn("Publicar en la Web", m1[1])
        ruta = self.carpeta / "legal" / "terminos-es-419.md"
        write(ruta, ruta.read_text(encoding="utf-8") + "\nDomicilio: <lo completa el dueño: la dirección>\n")
        self.assertEqual(lanzamiento.pendientes_en(ruta), [], "lo del dueño no bloquea el cierre")
        m5 = [i for i in lanzamiento.items_checklist(self.carpeta, self.datos()) if i[0] == "M5"][0]
        self.assertIn("legal/terminos-es-419.md", m5[1])

    def test_url_editable(self):
        for url in ("https://docs.google.com/document/d/abc/edit", "https://docs.google.com/document/d/abc/edit?usp=x",
                    "https://docs.google.com/document/d/abc", "https://drive.google.com/file/d/abc/view",
                    "https://www.dropbox.com/s/abc/p.pdf"):
            self.assertTrue(lanzamiento.url_editable(url), url)
        for url in ("https://docs.google.com/document/d/e/2PACX-abc/pub", "https://ejemplo.com/privacidad", "", None):
            self.assertFalse(lanzamiento.url_editable(url), url)

    def test_lo_minimo_de_la_politica(self):
        self.assertEqual(len(lanzamiento.faltas_politica("Lo que usamos.")), 4)
        self.assertEqual(lanzamiento.faltas_politica(
            "Última actualización: 2026-11-01. Responsable: Ejemplo (hola@ejemplo.com). Tus derechos: acceso."), [])
        self.assertEqual(lanzamiento.faltas_politica(
            "Last updated: 2026-11-01. Controller: Example, https://ejemplo.com/contact. Your rights."), [])

    def test_las_plantillas_en_ingles(self):
        self.encargo_args = tuple(a if a != "es-419" else "es-419,en-US" for a in base.ENCARGO)
        self.hasta_p1()
        self.juicio(1)
        self.p("decidir", "--puerta", 1, "--juez")
        texto = self.leer("legal/privacidad-en-US.md")
        self.assertIn("<to complete", texto)
        self.assertNotIn("<por completar", texto)
        self.assertIn("<por completar", self.leer("legal/privacidad-es-419.md"))


class FichaPublicada(base.Base):
    PAGINA = """<html><head>
<meta property="og:title" content="Cartelera - Apps on Google Play">
<meta property="og:description" content="Los estrenos de tu ciudad">
<meta property="og:url" content="https://play.google.com/store/apps/details?id=com.ejemplo.peliculas">
<script type="application/ld+json">{"@context": "https://schema.org", "@type": "SoftwareApplication",
 "name": "Cartelera", "description": "Estrenos.", "applicationCategory": "ENTERTAINMENT",
 "contentRating": "Everyone", "author": {"@type": "Person", "name": "Ejemplo", "url": "https://ejemplo.com"},
 "aggregateRating": {"@type": "AggregateRating", "ratingValue": "4.5", "ratingCount": "12"}}</script>
</head><body><div class="x">4.5 star 12 reviews 50+ Downloads Everyone</div>
<div data-g-id="description">Mira los estrenos.<br>Guarda tus favoritos.</div>
<div>Updated on Nov 3, 2026</div>
<div>Support email soporte@ejemplo.com</div>
<a href="https://docs.google.com/document/d/abc/edit" target="_blank" aria-label="Privacy Policy https://docs.google.com/document/d/abc/edit">Privacy Policy</a>
<footer><a href="https://policies.google.com/privacy">Privacy Policy</a></footer></body></html>"""

    def test_tienda_lee_la_pagina_guardada(self):
        self.detectar()
        pagina = self.tmp / "ficha.html"
        write(pagina, self.PAGINA)
        salida = self.p("tienda", "--tienda", "google-play", "--html", pagina, "--descargas", "50+",
                        "--seguridad-datos", "No se comparten datos con terceros")
        self.assertIn("· Leído de la página:", salida)
        self.assertIn("⚠ La política de privacidad está en una URL editable", salida)
        ficha = self.datos()["publicadas"]["google-play"]
        self.assertEqual((ficha["titulo"], ficha["nota"], ficha["categoria"], ficha["clasificacion"]),
                         ("Cartelera", "4.5", "ENTERTAINMENT", "Everyone"))
        self.assertEqual(ficha["privacidad"], "https://docs.google.com/document/d/abc/edit")
        self.assertEqual((ficha["descripcion_corta"], ficha["descripcion"], ficha["descargas"], ficha["actualizada"],
                          ficha["correo"]), ("Estrenos.", "Mira los estrenos.\nGuarda tus favoritos.", "50+",
                                             "Nov 3, 2026", "soporte@ejemplo.com"))
        self.assertIn("--persona natural", salida)
        self.assertTrue(ficha["fuente"])
        brechas = self.datos()["brechas"]
        self.assertTrue(brechas["politica-editable:google-play"]["abierta"])
        self.assertIn("la ficha muestra: «No se comparten datos con terceros»",
                      brechas["sin-declaracion:google-play"]["texto"])
        proyecto = self.leer("proyecto.md")
        self.assertIn("## Ficha publicada en Google Play", proyecto)
        self.assertIn("- Categoría: ENTERTAINMENT", proyecto)
        visibilidad = self.datos()["visibilidad"]
        self.assertIn("ficha:titulo-solo-nombre:google-play", visibilidad)
        self.assertIn("ficha:descripcion-corta:google-play", visibilidad)
        self.assertIn("ficha:graficos-publicados:google-play", visibilidad)
        write(pagina, "<html></html>")
        self.assertIn("no trae datos estructurados", self.falla("tienda", "--tienda", "google-play", "--html", pagina))

    def test_supuestos_desde_la_ficha_publicada(self):
        self.detectar()
        self.p("tienda", "--tienda", "google-play", "--url", "https://play.google.com/store/apps/details?id=x",
               "--privacidad", "https://ejemplo.com/privacidad", "--correo", "hola@ejemplo.com")
        fuente = self.datos()["publicadas"]["google-play"]["fuente"]
        self.p("encargo", "--contacto", "hola@ejemplo.com", "--fuente", fuente)
        self.p("encargo", "--modo", "autonomo", "--supuestos")
        e = self.datos()["encargo"]
        self.assertEqual(e["documentos_url"], "https://ejemplo.com/privacidad")
        self.assertEqual(e["exito"], "lo que fijen los umbrales de la 1c")
        self.assertEqual(e["fuentes"]["contacto"], fuente)
        cuenta = next(s for s in self.datos()["supuestos"] if s["clave"] == "cuenta")
        self.assertIn("ya está publicada", cuenta["motivo"])
        self.assertIn("- Contacto público: hola@ejemplo.com (de %s)" % fuente, self.leer("proyecto.md"))
        self.assertIn("acompaña a los campos", self.falla("encargo", "--fuente", fuente))


class VisibilidadManual(base.Base):
    def test_una_mejora_anotada_a_mano_se_decide_y_se_cierra_con_su_tarea(self):
        self.sesion0()
        self.assertIn("lleva --nueva", self.falla("visibilidad", "--nueva", "Capturas viejas", "--tema", "graficos"))
        salida = self.p("visibilidad", "--nueva", "Las capturas publicadas muestran el splash", "--tema", "graficos",
                        "--prioridad", "alta", "--propuesta", "Rehacer las capturas con la interfaz actual")
        ident = ids(salida)
        self.assertIn("decídela con `visibilidad --id %s" % ident, salida)
        self.assertIn(ident, [v["id"] for v in lanzamiento.visibilidad_pendiente(self.datos())])
        self.p("visibilidad", "--id", ident, "--tarea")
        self.p("detectar")
        self.assertIn(ident, [v["id"] for v in lanzamiento.visibilidad_abierta(self.datos())],
                      "la detección no la cierra: no la ve")
        tarea = self.datos()["visibilidad"]["manual:%s" % ident[2:]]["decision"]["tarea"]
        self.p("tarea", "--hecha", tarea, "--nota", "capturas nuevas")
        self.assertNotIn(ident, [v["id"] for v in lanzamiento.visibilidad_abierta(self.datos())])


class Deteccion(base.Base):
    def test_registro_de_red_copia_de_seguridad_y_orientacion(self):
        write(self.proyecto / "core" / "network" / "src" / "main" / "Red.kt",
              "val log = HttpLoggingInterceptor().apply { level = HttpLoggingInterceptor.Level.BODY }\n")
        manifiesto = self.proyecto / "app" / "src" / "main" / "AndroidManifest.xml"
        texto = manifiesto.read_text(encoding="utf-8").replace(
            "<application", '<application android:allowBackup="true"', 1).replace(
            "<activity", '<activity android:screenOrientation="portrait"', 1)
        write(manifiesto, texto)
        catalogo = self.proyecto / "gradle" / "libs.versions.toml"
        write(catalogo, catalogo.read_text(encoding="utf-8").replace('target-sdk = "35"', 'target-sdk = "36"'))
        self.detectar()
        claves = {r["clave"] for r in self.datos()["deteccion"]["riesgos_codigo"]}
        self.assertIn("registro-red", claves)
        self.assertIn("copia-seguridad", claves)
        if "<activity" in texto:
            self.assertIn("orientacion-fija", claves)
        self.assertTrue(self.datos()["brechas"]["codigo:registro-red"]["abierta"])
        write(self.proyecto / "core" / "network" / "src" / "main" / "Red.kt",
              "val log = HttpLoggingInterceptor().apply { level = if (BuildConfig.DEBUG) "
              "HttpLoggingInterceptor.Level.BODY else HttpLoggingInterceptor.Level.NONE }\n")
        self.detectar()
        self.assertFalse(self.datos()["brechas"]["codigo:registro-red"]["abierta"])

    def test_politica_dentro_de_la_app_y_logo_de_tmdb(self):
        self.detectar()
        brechas = self.datos()["brechas"]
        self.assertNotIn("sin-politica-en-app", brechas)
        self.assertNotIn("sin-atribucion:tmdb", brechas)
        tmdb = next(s for s in self.datos()["deteccion"]["servicios"] if s["id"] == "tmdb")
        self.assertTrue(tmdb["receptor"])
        self.assertFalse(next(s for s in self.datos()["deteccion"]["servicios"] if s["id"] == "justwatch")[
            "receptor"], "JustWatch llega a través de TMDB: la app no lo llama")
        for ruta in self.proyecto.rglob("strings.xml"):
            write(ruta, ruta.read_text(encoding="utf-8").replace(
                '    <string name="privacy_policy">Política de privacidad</string>\n', ""))
        (self.proyecto / "app" / "src" / "main" / "res" / "drawable" / "tmdb_logo.xml").unlink()
        self.detectar()
        brechas = self.datos()["brechas"]
        self.assertTrue(brechas["sin-politica-en-app"]["abierta"])
        self.assertIn("el logo entre los recursos gráficos", brechas["sin-atribucion:tmdb"]["texto"])
        self.assertNotIn("el aviso en los textos", brechas["sin-atribucion:tmdb"]["texto"])

    def test_una_tarea_que_agrega_un_sdk_avisa(self):
        self.sesion0()
        t1 = ids(self.p("tarea", "--texto", "Guardar favoritos en la nube", "--motivo", "V-1"))
        build = self.proyecto / "app" / "build.gradle.kts"
        write(build, build.read_text(encoding="utf-8").replace(
            "    implementation(libs.datastore)", '    implementation(libs.datastore)\n'
                                                   '    implementation("com.google.firebase:firebase-firestore")'))
        salida = self.p("tarea", "--hecha", t1, "--nota", "PR 3")
        self.assertIn("La tarea agregó Cloud Firestore", salida)
        self.assertEqual(self.datos()["tareas"][t1]["verificacion"]["nuevos"], ["Cloud Firestore"])


class Ignorar(base.Base):
    def test_un_gitignore_propio_dentro_de_un_repo(self):
        subprocess.run(["git", "init", "-q", str(self.tmp)], check=True)
        self.detectar()
        salida = self.encargo()
        self.assertIn("creé launch/.gitignore con `*`", salida.replace(str(self.tmp) + "/", ""))
        self.assertEqual((self.carpeta / ".gitignore").read_text(encoding="utf-8").splitlines()[-1], "*")
        self.assertNotIn(".gitignore", self.p("encargo", "--objetivo", "Ver la cartelera"))
        self.assertIn("ya está fuera de git", self.p("encargo", "--versionar", "no"))


class FichaYMetricas(unittest.TestCase):
    def test_relleno_sin_palabras_comunes_y_nuevo_como_aviso(self):
        descripcion = " ".join(["your favorite movies with your friends"] * 12)
        problemas = lanzamiento.revisar_texto_ficha("google-play", {"titulo": "Cartelera: new releases",
                                                                    "descripcion": descripcion}, {})
        textos = [t for _, t in problemas]
        self.assertFalse(any("your" in t for t in textos if "relleno" in t), textos)
        nuevo = [(n, t) for n, t in problemas if "«new»" in t]
        self.assertEqual(nuevo[0][0], "aviso")
        self.assertFalse(any(n == "error" and "promoción" in t for n, t in problemas))

    def test_palabras_objetivo_como_frase(self):
        campos = {"titulo": "Dónde ver películas", "descripcion-corta": "Mira dónde está cada estreno",
                  "objetivo": "dónde ver películas, ver estreno"}
        textos = [t for _, t in lanzamiento.revisar_palabras("google-play", campos)]
        self.assertFalse(any("dónde ver películas" in t for t in textos), textos)
        self.assertTrue(any("«ver estreno»" in t and "no juntas" in t for t in textos), textos)

    def test_las_tasas_en_porcentaje(self):
        self.assertEqual(lanzamiento.valor_de("tasa_cierres", 0.0109), "1,09 %")
        self.assertEqual(lanzamiento.valor_de("instalaciones", 1200), "1 200")
        self.assertEqual(lanzamiento.valor_de("posicion", 8.3), "8,3")


class Matriz(base.Base):
    def test_la_matriz_muestra_sus_fuentes_y_avisa_una_brecha_resuelta(self):
        self.sesion0()
        oficial = self.fuente()
        brecha = lanzamiento.brechas_abiertas(self.datos())[0]["id"]
        self.p("cumplimiento", "--tema", "otro", "--estado", "riesgo", "--correccion", "Corregir lo de la brecha",
               "--urgencia", "media", "--donde", "documentos", "--fuentes", oficial, "--brechas", brecha)
        self.assertIn("fuentes %s · brechas %s" % (oficial, brecha), self.p("cumplimiento"))
        datos = self.datos()
        clave = next(k for k, b in datos["brechas"].items() if b["id"] == brecha)
        datos["brechas"][clave]["abierta"] = False
        lanzamiento.guardar(self.carpeta, datos)
        self.assertIn("ya está resuelta", self.p("cumplimiento", "--id", "C-1", "--brechas", brecha))

    def test_declaracion_dice_que_brechas_se_abren(self):
        self.sesion0()
        self.p("tienda", "--tienda", "google-play", "--privacidad", "https://ejemplo.com/p")
        salida = self.p("declaracion", "--tienda", "google-play", "--datos", "ninguno")
        self.assertIn("  + B-", salida)
        self.assertIn("− resueltas:", salida)


if __name__ == "__main__":
    unittest.main()
