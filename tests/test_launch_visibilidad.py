"""Tests de hb-launch 0.2.0: la detección de cualquier web (monorepos, frameworks y cómo arman las páginas, sitios sin
npm), lo que el código ya tiene para encontrarse (SEO en la web; reseñas, enlaces e íconos en las apps), las mejoras
de visibilidad V-… (cuáles aparecen, sus IDs, sus decisiones y su verificación), las puertas que las piden, la ficha
(campos de la web y palabras objetivo) y las métricas nuevas.

Los proyectos de tests/fixtures/hb-launch-0.2.0/ son inventados (la misma cartelera de cine en un monorepo con Next.js
y Android, en React con Vite y en Hugo); los demás se arman en carpetas temporales.
"""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import test_launch as base
from helpers import ROOT, write

lanzamiento = base.lanzamiento
FIXTURES = ROOT / "tests" / "fixtures" / "hb-launch-0.2.0"


def setUpModule():
    base.setUpModule()


def paquete(dependencias=None, desarrollo=None, **extra):
    datos = dict({"name": "cartelera", "private": True, "dependencies": dependencias or {},
                  "devDependencies": desarrollo or {}}, **extra)
    return json.dumps(datos)


class Base2(base.Base):
    """La base de test_launch con un proyecto de tests/fixtures/hb-launch-0.2.0/."""

    fixture = None
    fixture2 = "monorepo-next"

    def setUp(self):
        super().setUp()
        if self.fixture2:
            shutil.rmtree(str(self.proyecto))
            shutil.copytree(str(FIXTURES / self.fixture2), str(self.proyecto))

    def mejora(self, clave):
        return self.datos()["visibilidad"][clave]

    def ident(self, clave):
        return self.mejora(clave)["id"]

    def claves_abiertas(self):
        return sorted(c for c, v in self.datos()["visibilidad"].items() if v.get("abierta"))


class Carpeta(unittest.TestCase):
    """Un proyecto armado en una carpeta temporal con `archivos({ruta: texto})`."""

    def setUp(self):
        self.raiz = Path(tempfile.mkdtemp(prefix="hb-launch-web-"))
        self.addCleanup(shutil.rmtree, str(self.raiz), True)

    def archivos(self, contenido):
        for relativa, texto in contenido.items():
            write(self.raiz / relativa, texto)

    def webs(self, contenido=None):
        self.archivos(contenido or {})
        return lanzamiento.detectar_web(self.raiz, {})

    def resumen(self, contenido=None):
        apps, react_native = self.webs(contenido)
        return [(a["modulo"], a["framework"], a["render"]) for a in apps], react_native


# ---------------------------------------------------------------------------------------------------------------
# Detección de la web

class DeteccionWebFixtures(Base2):
    """Los tres proyectos inventados de 0.2.0, con `detectar` completo."""

    def test_monorepo_con_next_y_android(self):
        salida = self.detectar()
        d = self.datos()["deteccion"]
        self.assertEqual(d["plataformas"], ["android", "web"])
        webs = [a for a in d["apps"] if a["plataforma"] == "web"]
        self.assertEqual(len(webs), 1, "la raíz con workspaces y turbo.json no es una app, ni packages/config")
        web = webs[0]
        self.assertEqual((web["modulo"], web["framework"], web["render"], web["id"], web["version"], web["pwa"]),
                         ("apps/web", "Next.js", "ssr", "cartelera-web", "1.2.0", False))
        android = next(a for a in d["apps"] if a["plataforma"] == "android")
        self.assertEqual((android["modulo"], android["id"]), ("android/app", "com.ejemplo.cartelera"))
        seo = web["seo"]
        self.assertEqual(seo["titulo"], ["apps/web/app/layout.tsx"])  # metadata de Next.js
        self.assertEqual(seo["descripcion"], ["apps/web/app/layout.tsx"])
        self.assertEqual(seo["og"], ["apps/web/app/layout.tsx"])
        self.assertEqual(seo["lang"], ["apps/web/app/layout.tsx"])
        self.assertEqual(seo["robots"], ["apps/web/public/robots.txt"])
        self.assertFalse(seo["robots_bloquea"], "Disallow: /panel/ no bloquea todo el sitio")
        for clave in ("sitemap", "canonical", "twitter", "jsonld", "favicon", "noindex", "assetlinks", "aasa"):
            self.assertEqual(seo[clave], [], clave)
        self.assertEqual(d["visibilidad_app"]["enlaces_https"], ["android/app/src/main/AndroidManifest.xml"])
        self.assertEqual(d["visibilidad_app"]["enlaces_verificados"], [])
        self.assertIn("  - web `cartelera-web` · versión 1.2.0 · Next.js, páginas en el servidor (SSR) (en apps/web)\n",
                      salida)
        self.assertIn("· Visibilidad (ASO y SEO): 4 media, 4 baja (`visibilidad` las lista)\n", salida)

    def test_web_con_vite_que_arma_todo_en_el_navegador(self):
        self.proyecto = self.tmp / "vite"
        shutil.copytree(str(FIXTURES / "web-vite"), str(self.proyecto))
        salida = self.detectar()
        web = self.datos()["deteccion"]["apps"][0]
        self.assertEqual((web["modulo"], web["framework"], web["render"]), (".", "React", "csr"))
        self.assertTrue(web["seo"]["robots_bloquea"])
        self.assertEqual(web["seo"]["titulo"], ["index.html"])
        self.assertEqual(web["seo"]["descripcion"], [])
        self.assertIn("· React, páginas solo en el navegador (CSR)\n", salida)
        self.assertEqual(self.datos()["deteccion"]["visibilidad_app"], {}, "sin app móvil no se revisa")

    def test_sitio_hugo_sin_npm(self):
        self.proyecto = self.tmp / "hugo"
        shutil.copytree(str(FIXTURES / "sitio-hugo"), str(self.proyecto))
        self.detectar()
        d = self.datos()["deteccion"]
        self.assertEqual(d["plataformas"], ["web"])
        web = d["apps"][0]
        self.assertEqual((web["framework"], web["render"], web["id"]), ("Hugo", "ssg", "hugo"))
        self.assertEqual(web["seo"]["sitemap"], ["Hugo (lo genera solo)"])
        self.assertEqual(web["seo"]["titulo"], ["layouts/_default/baseof.html"])
        self.assertEqual(web["seo"]["canonical"], ["layouts/_default/baseof.html"])
        self.assertEqual(web["seo"]["robots"], [])
        write(self.proyecto / "hugo.toml", (self.proyecto / "hugo.toml").read_text(encoding="utf-8") +
              "enableRobotsTXT = true\n")
        self.detectar()
        self.assertEqual(self.datos()["deteccion"]["apps"][0]["seo"]["robots"], ["Hugo (enableRobotsTXT)"])


class FrameworksWeb(Carpeta):
    """framework_web: el framework y cómo arma las páginas, por sus dependencias y su configuración."""

    def framework(self, todas, config=None):
        self.archivos(config or {})
        return lanzamiento.framework_web(self.raiz, todas)

    def test_next(self):
        self.assertEqual(self.framework({"next": "15", "react-dom": "19"}), ("Next.js", "ssr"))
        self.assertEqual(self.framework({"next": "15"}, {"next.config.mjs": "export default { output: 'export' };\n"}),
                         ("Next.js", "ssg"))

    def test_nuxt(self):
        self.assertEqual(self.framework({"nuxt": "3", "vue": "3"}), ("Nuxt", "ssr"))
        self.assertEqual(self.framework({"nuxt": "3"}, {"nuxt.config.ts": "export default defineNuxtConfig({ ssr: false "
                                                                          "})\n"}), ("Nuxt", "csr"))

    def test_astro(self):
        self.assertEqual(self.framework({"astro": "4"}), ("Astro", "ssg"))
        self.assertEqual(self.framework({"astro": "4"}, {"astro.config.mjs": "export default defineConfig({ output: "
                                                                             "'server' });\n"}), ("Astro", "ssr"))

    def test_sveltekit(self):
        self.assertEqual(self.framework({"@sveltejs/kit": "2", "@sveltejs/adapter-node": "5"}), ("SvelteKit", "ssr"))
        self.assertEqual(self.framework({"@sveltejs/kit": "2", "@sveltejs/adapter-static": "3", "svelte": "4"}),
                         ("SvelteKit", "ssg"))

    def test_angular(self):
        self.assertEqual(self.framework({"@angular/core": "18"}), ("Angular", "csr"))
        self.assertEqual(self.framework({"@angular/core": "18", "@angular/ssr": "18"}), ("Angular", "ssr"))

    def test_vite_con_react_y_prerender(self):
        self.assertEqual(self.framework({"react": "18", "react-dom": "18", "vite": "5"}), ("React", "csr"))
        self.assertEqual(self.framework({"react-dom": "18", "vite": "5", "react-snap": "1"}), ("React", "ssg"))
        self.assertEqual(self.framework({"vue": "3", "vite-ssg": "0.23"}), ("Vue", "ssg"))
        self.assertEqual(self.framework({"vite": "5"}), ("Vite", "csr"))

    def test_sin_framework(self):
        self.assertEqual(self.framework({"eslint": "9", "typescript": "5"}), (None, None))


class SitiosSinNpm(Carpeta):
    """sitio_sin_npm y detectar_web: Hugo, Jekyll, Django, Rails y Laravel."""

    def test_hugo_por_hugo_toml_o_config_toml_con_base_url(self):
        self.archivos({"hugo.toml": "title = 'Cartelera'\n"})
        self.assertEqual(lanzamiento.sitio_sin_npm(self.raiz), ("Hugo", "ssg"))
        (self.raiz / "hugo.toml").unlink()
        self.archivos({"config.toml": "[build]\ntarget = 'x86'\n"})
        self.assertEqual(lanzamiento.sitio_sin_npm(self.raiz), (None, None), "un config.toml cualquiera no es Hugo")
        self.archivos({"config.toml": "title = 'Cartelera'\nbaseURL = 'https://cartelera.example.com/'\n"})
        self.assertEqual(lanzamiento.sitio_sin_npm(self.raiz), ("Hugo", "ssg"))

    def test_jekyll(self):
        self.archivos({"_config.yml": "title: Cartelera\n"})
        self.assertEqual(lanzamiento.sitio_sin_npm(self.raiz), ("Jekyll", "ssg"))

    def test_django_solo_con_plantillas(self):
        self.archivos({"manage.py": "import django\n"})
        self.assertEqual(lanzamiento.sitio_sin_npm(self.raiz), (None, None), "una API de Django no es una web")
        self.archivos({"cartelera/templates/base.html": "<html><head><title>Cartelera</title></head></html>\n"})
        self.assertEqual(lanzamiento.sitio_sin_npm(self.raiz), ("Django", "ssr"))

    def test_rails_solo_con_la_gema_y_las_vistas(self):
        self.archivos({"Gemfile": "source 'https://rubygems.org'\ngem 'sinatra'\n",
                       "app/views/layouts/application.html.erb": "<html></html>\n"})
        self.assertEqual(lanzamiento.sitio_sin_npm(self.raiz), (None, None), "un Gemfile sin rails no es Rails")
        self.archivos({"Gemfile": "source 'https://rubygems.org'\ngem \"rails\", \"~> 7.1\"\n"})
        self.assertEqual(lanzamiento.sitio_sin_npm(self.raiz), ("Rails", "ssr"))
        (self.raiz / "app" / "views" / "layouts" / "application.html.erb").unlink()
        self.assertEqual(lanzamiento.sitio_sin_npm(self.raiz), (None, None), "Rails sin vistas es una API")

    def test_laravel_y_rails_con_un_package_json_de_assets(self):
        # El package.json de Laravel trae Vite para los assets: las páginas las arma Blade en el servidor
        resumen = self.resumen({"artisan": "#!/usr/bin/env php\n", "resources/views/inicio.blade.php": "<html>\n",
                                "package.json": paquete(desarrollo={"vite": "5", "laravel-vite-plugin": "1"})})
        self.assertEqual(resumen, ([(".", "Laravel", "ssr")], False))

    def test_rails_con_esbuild_y_hugo_con_tailwind(self):
        self.assertEqual(self.resumen({"Gemfile": "gem 'rails'\n", "app/views/inicio.html.erb": "<html>\n",
                                       "package.json": paquete(desarrollo={"esbuild": "0.24"})}),
                         ([(".", "Rails", "ssr")], False))
        (self.raiz / "Gemfile").unlink()
        self.assertEqual(self.resumen({"hugo.toml": "baseURL = 'https://cartelera.example.com/'\n",
                                       "package.json": paquete(desarrollo={"tailwindcss": "3"})}),
                         ([(".", "Hugo", "ssg")], False))


class DeteccionWebVarios(Carpeta):
    """detectar_web: monorepos, paquetes de herramientas, React Native y HTML estático."""

    def test_paquete_de_herramientas_no_es_una_web(self):
        self.assertEqual(self.resumen({"package.json": paquete(desarrollo={"eslint": "9", "prettier": "3"})}),
                         ([], False))

    def test_una_libreria_del_monorepo_no_es_una_web(self):
        raiz = paquete(desarrollo={"turbo": "2"}, workspaces=["packages/*", "apps/*"])
        ui = paquete(desarrollo={"react-dom": "18", "vite": "5"}, peerDependencies={"react": "18"})
        config = paquete(desarrollo={"react-dom": "18"}, exports={".": "./index.js"})
        self.assertEqual(self.resumen({"package.json": raiz, "packages/ui/package.json": ui,
                                       "packages/config/package.json": config}), ([], False))

    def test_react_native_no_es_una_web(self):
        self.assertEqual(self.resumen({"package.json": paquete({"react-native": "0.76", "react-dom": "18"})}),
                         ([], True))

    def test_expo_tampoco(self):
        self.assertEqual(self.resumen({"package.json": paquete({"expo": "52", "react-dom": "18"})}), ([], True))

    def test_html_estatico(self):
        self.assertEqual(self.resumen({"index.html": "<html lang='es'><head><title>Cartelera</title></head></html>\n"}),
                         ([(".", "HTML", "estatico")], False))

    def test_raices_de_un_monorepo(self):
        for marca in ("pnpm-workspace.yaml", "turbo.json", "nx.json", "lerna.json", None):
            with self.subTest(marca=marca):
                shutil.rmtree(str(self.raiz))
                self.raiz.mkdir()
                archivos = {"package.json": paquete({"react-dom": "18"}, **({"workspaces": ["apps/*"]} if not marca
                                                                            else {})),
                            "apps/web/package.json": paquete({"astro": "4"}), "apps/web/src/pages/index.astro": "x\n",
                            "packages/config/package.json": paquete(desarrollo={"eslint": "9"})}
                if marca:
                    archivos[marca] = "{}\n"
                self.assertEqual(self.resumen(archivos), ([("apps/web", "Astro", "ssg")], False))
                raices = [lanzamiento.relativo(r, self.raiz) for r in lanzamiento.raices_web(self.raiz)]
                self.assertEqual(raices[0], ".", "la raíz va primero")
                self.assertIn("apps/web", raices)

    def test_el_id_de_una_web_sin_nombre_es_su_carpeta(self):
        self.archivos({"turbo.json": "{}\n", "package.json": paquete(),
                       "apps/sitio/package.json": json.dumps({"dependencies": {"next": "15"}})})
        apps, _ = self.webs()
        self.assertEqual([(a["modulo"], a["id"]) for a in apps], [("apps/sitio", "sitio")])


# ---------------------------------------------------------------------------------------------------------------
# Lo que el código ya tiene para encontrarse

class RobotsTxt(unittest.TestCase):
    def test_bloquea_todo(self):
        casos = {"User-agent: *\nDisallow: /\n": True,
                 "User-agent: *\nDisallow: / # todo\n": True,
                 "User-agent: Googlebot\nUser-agent: *\nDisallow: /\n": True,
                 "User-agent: *\nDisallow: /panel/\n": False,
                 "User-agent: *\nDisallow:\n": False,
                 "User-agent: *\nDisallow: /\nAllow: /\n": False,
                 "User-agent: *\nDisallow: /\nAllow: /$\n": False,
                 # Googlebot sigue su propio grupo si lo hay: ese decide
                 "User-agent: Googlebot\nDisallow: /\n\nUser-agent: *\nAllow: /\n": True,
                 "User-agent: Googlebot\nAllow: /\n\nUser-agent: *\nDisallow: /\n": False,
                 "User-agent: Googlebot\nDisallow: /privado/\n\nUser-agent: *\nDisallow: /\n": False,
                 "User-agent: *\nDisallow: /*\n": True,
                 "User-agent: AhrefsBot\nDisallow: /\n": False,
                 "user-agent: *\ndisallow: /\n": True,
                 "": False}
        for texto, esperado in casos.items():
            self.assertEqual(lanzamiento.robots_bloquea(texto), esperado, texto)


class Seo(Carpeta):
    """detectar_seo, a través de detectar_web."""

    def seo(self, contenido, dependencias=None):
        contenido = dict({"package.json": paquete(dependencias or {"react-dom": "18"}, {"vite": "5"})}, **contenido)
        apps, _ = self.webs(contenido)
        self.assertEqual(len(apps), 1)
        return apps[0]["seo"]

    def test_cada_clave_encontrada_o_no(self):
        html = ('<!doctype html>\n<html lang="es">\n<head>\n<title>Cartelera</title>\n'
                '<meta name="description" content="Los estrenos de tu ciudad">\n'
                '<meta property="og:title" content="Cartelera">\n<meta name="twitter:card" content="summary">\n'
                '<link rel="canonical" href="https://cartelera.example.com/">\n'
                '<link rel="alternate" hreflang="en" href="https://cartelera.example.com/en/">\n'
                '<link rel="icon" href="/favicon.svg">\n'
                '<script type="application/ld+json">{"@context": "https://schema.org", "@type": "WebSite"}</script>\n'
                '<meta name="apple-itunes-app" content="app-id=123456789">\n</head>\n<body></body>\n</html>\n')
        seo = self.seo({"index.html": html})
        for clave in ("titulo", "descripcion", "og", "twitter", "canonical", "hreflang", "jsonld", "lang",
                      "favicon", "banner_ios"):
            self.assertEqual(seo[clave], ["index.html"], clave)
        for clave in ("noindex", "robots", "sitemap", "assetlinks", "aasa", "related_applications"):
            self.assertEqual(seo[clave], [], clave)
        self.assertFalse(seo["robots_bloquea"])

    def test_nada_en_una_pagina_vacia(self):
        seo = self.seo({"index.html": "<html><body></body></html>\n"})
        self.assertEqual({c for c in lanzamiento.SEO_CLAVES if seo[c]}, set())

    def test_titulo_solo_en_el_contexto_del_head(self):
        # Un `title:` cualquiera en un componente no es el título de la página
        seo = self.seo({"index.html": "<html><body></body></html>\n",
                        "src/Tarjeta.jsx": "const tarjeta = { title: 'Estreno', description: 'Detalle' };\n"})
        self.assertEqual((seo["titulo"], seo["descripcion"]), ([], []))

    def test_noindex(self):
        seo = self.seo({"index.html": '<html><head><meta name="robots" content="noindex"></head></html>\n'})
        self.assertEqual(seo["noindex"], ["index.html"])

    def test_robots_que_bloquea_o_que_permite(self):
        self.assertTrue(self.seo({"index.html": "<html></html>\n",
                                  "public/robots.txt": "User-agent: *\nDisallow: /\n"})["robots_bloquea"])
        seo = self.seo({"public/robots.txt": "User-agent: *\nAllow: /\n"})
        self.assertFalse(seo["robots_bloquea"])
        self.assertEqual(seo["robots"], ["public/robots.txt"])

    def test_sitemap_por_archivo_o_por_paquete(self):
        self.assertEqual(self.seo({"index.html": "<html></html>\n", "public/sitemap.xml": "<urlset/>\n"})["sitemap"],
                         ["public/sitemap.xml"])
        shutil.rmtree(str(self.raiz / "public"))
        seo = self.seo({}, {"next": "15", "next-sitemap": "4"})
        self.assertEqual(seo["sitemap"], ["paquete next-sitemap"])
        self.assertEqual(seo["robots"], ["paquete next-sitemap"])  # next-sitemap también genera robots.txt

    def test_assetlinks_y_aasa_en_well_known(self):
        # recorrer() salta las carpetas que empiezan con punto: .well-known se revisa por rutas fijas
        seo = self.seo({"index.html": "<html></html>\n", "public/.well-known/assetlinks.json": "[]\n",
                        "static/.well-known/apple-app-site-association": "{}\n"})
        self.assertEqual(seo["assetlinks"], ["public/.well-known/assetlinks.json"])
        self.assertEqual(seo["aasa"], ["static/.well-known/apple-app-site-association"])

    def test_related_applications_del_manifiesto(self):
        manifiesto = {"name": "Cartelera", "short_name": "Cartelera", "related_applications": [
            {"platform": "play", "id": "com.ejemplo.cartelera"}]}
        seo = self.seo({"index.html": "<html></html>\n", "public/manifest.webmanifest": json.dumps(manifiesto)})
        self.assertEqual(seo["related_applications"], ["manifiesto web"])


class VisibilidadApp(Carpeta):
    """detectar_visibilidad_app y detectar_graficos_tienda."""

    def ver(self, contenido):
        self.archivos(contenido)
        return lanzamiento.detectar_visibilidad_app(self.raiz)

    def test_resenas_dentro_de_la_app(self):
        casos = {"app/src/main/java/com/ejemplo/Resenas.kt": "val gestor = ReviewManagerFactory.create(contexto)\n",
                 "Cartelera/Resenas.swift": "import StoreKit\nrequestReview(in: escena)\n",
                 "app/build.gradle.kts": 'implementation("com.google.android.play:review-ktx:2.0.2")\n'}
        for ruta, texto in casos.items():
            with self.subTest(ruta=ruta):
                shutil.rmtree(str(self.raiz))
                self.raiz.mkdir()
                self.assertEqual(self.ver({ruta: texto})["resenas"], [ruta])

    def test_sin_resenas(self):
        self.assertEqual(self.ver({"app/src/main/java/Inicio.kt": "fun inicio() = Unit\n"})["resenas"], [])

    def manifiesto(self, apertura, esquema="https"):
        return ('<manifest xmlns:android="http://schemas.android.com/apk/res/android"><application><activity>'
                '<intent-filter><action android:name="android.intent.action.MAIN" /></intent-filter>'
                '%s<action android:name="android.intent.action.VIEW" />'
                '<data android:scheme="%s" android:host="cartelera.example.com" /></intent-filter>'
                '</activity></application></manifest>\n' % (apertura, esquema))

    def test_enlaces_https_sin_verificar_y_verificados(self):
        ruta = "app/src/main/AndroidManifest.xml"
        v = self.ver({ruta: self.manifiesto("<intent-filter>")})
        self.assertEqual((v["enlaces_https"], v["enlaces_verificados"]), ([ruta], []))
        v = self.ver({ruta: self.manifiesto('<intent-filter android:autoVerify="true">')})
        self.assertEqual((v["enlaces_https"], v["enlaces_verificados"]), ([], [ruta]))
        v = self.ver({ruta: self.manifiesto("<intent-filter>", esquema="cartelera")})
        self.assertEqual((v["enlaces_https"], v["enlaces_verificados"]), ([], []), "un esquema propio no es web")

    def test_universal_links_e_iconos(self):
        v = self.ver({"Cartelera/Cartelera.entitlements": "<plist><array><string>applinks:cartelera.example.com"
                                                          "</string></array></plist>\n",
                      "app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml":
                          '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android" />\n',
                      "Cartelera/Assets.xcassets/AppIcon.appiconset/Contents.json": "{}\n"})
        self.assertEqual(v["enlaces_universales"], ["Cartelera/Cartelera.entitlements"])
        self.assertEqual(v["icono_adaptativo"], ["app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml"])
        self.assertEqual(v["icono_ios"], ["Cartelera/Assets.xcassets/AppIcon.appiconset"])

    def test_entitlements_sin_applinks(self):
        v = self.ver({"Cartelera/Cartelera.entitlements": "<plist><dict/></plist>\n"})
        self.assertEqual(v["enlaces_universales"], [])

    def test_graficos_de_fastlane(self):
        imagenes = "fastlane/metadata/android/es-419/images/"
        self.archivos({imagenes + "phoneScreenshots/1.png": "x", imagenes + "phoneScreenshots/2.jpg": "x",
                       imagenes + "phoneScreenshots/notas.txt": "x", imagenes + "featureGraphic.png": "x",
                       imagenes + "icon.png": "x", "fastlane/metadata/android/en-US/images/phoneScreenshots/1.png": "x",
                       "fastlane/metadata/android/pt-BR/title.txt": "Cartelera\n",
                       "fastlane/screenshots/es-MX/1.png": "x", "fastlane/screenshots/es-MX/2.png": "x",
                       "fastlane/screenshots/es-MX/3.PNG": "x"})
        graficos = lanzamiento.detectar_graficos_tienda(self.raiz)
        self.assertEqual(graficos, {
            "google-play": {"es-419": {"capturas": 2, "grafico_destacado": True, "icono": True},
                            "en-US": {"capturas": 1, "grafico_destacado": False, "icono": False}},
            "app-store": {"es-MX": {"capturas": 3}}})

    def test_sin_fastlane(self):
        self.assertEqual(lanzamiento.detectar_graficos_tienda(self.raiz), {})


# ---------------------------------------------------------------------------------------------------------------
# Las mejoras V-…: cuáles aparecen

SEO_COMPLETO = {clave: ["index.html"] for clave in lanzamiento.SEO_CLAVES if clave != "noindex"}


def web(modulo=".", render="ssg", pwa=False, **seo):
    """Una app web con todo el SEO salvo lo que se pase (titulo=[] → no tiene título)."""
    completo = dict(SEO_COMPLETO, noindex=[], robots_bloquea=False)
    completo.update(seo)
    return {"plataforma": "web", "modulo": modulo, "framework": "Astro", "render": render, "pwa": pwa,
            "seo": completo}


APP_COMPLETA = {"resenas": ["a.kt"], "enlaces_https": [], "enlaces_verificados": ["AndroidManifest.xml"],
                "enlaces_universales": ["App.entitlements"], "icono_adaptativo": ["ic.xml"],
                "icono_ios": ["AppIcon.appiconset"]}


class CalcularVisibilidad(unittest.TestCase):
    """calcular_visibilidad sobre un registro armado a mano."""

    def calcular(self, apps, tiendas, idiomas=("es-419",), app=None, graficos=None, idiomas_app=()):
        datos = {"encargo": {"tiendas": list(tiendas), "idiomas": list(idiomas)},
                 "deteccion": {"apps": apps, "visibilidad_app": dict(APP_COMPLETA, **(app or {})),
                               "graficos_tienda": graficos or {}, "idiomas": list(idiomas_app), "idioma_base": None}}
        return {clave: (tienda, tema, prioridad, donde)
                for clave, tienda, tema, prioridad, _, _, donde in lanzamiento.calcular_visibilidad(datos)}

    def test_una_web_completa_no_pide_nada(self):
        self.assertEqual(self.calcular([web()], ["web"]), {})

    def test_prioridad_de_cada_falta_de_la_web(self):
        sin_nada = {c: [] for c in SEO_COMPLETO}
        mejoras = self.calcular([web(render="csr", noindex=["index.html"], robots_bloquea=True, **sin_nada)], ["web"],
                                app={"enlaces_verificados": [], "enlaces_universales": []})
        prioridades = {clave.split(":")[-1]: valor[2] for clave, valor in mejoras.items()}
        self.assertEqual(prioridades, {"csr": "alta", "robots-bloquea": "alta", "noindex": "alta",
                                       "sin-titulo": "alta", "sin-descripcion": "alta", "sin-robots": "media",
                                       "sin-sitemap": "media", "sin-canonical": "media", "sin-og": "media",
                                       "sin-lang": "media", "sin-twitter": "baja", "sin-jsonld": "baja",
                                       "sin-favicon": "baja"})
        self.assertEqual(mejoras["web:.:csr"], ("web", "indexacion", "alta", "codigo"))
        self.assertEqual(mejoras["web:.:sin-og"][1], "compartir")

    def test_cada_web_de_un_monorepo_lleva_su_clave(self):
        mejoras = self.calcular([web("apps/web", render="csr"), web("apps/docs", titulo=[])], ["web"])
        self.assertEqual(sorted(mejoras), ["web:apps/docs:sin-titulo", "web:apps/web:csr"])

    def test_hreflang_solo_con_mas_de_un_idioma(self):
        self.assertEqual(self.calcular([web(hreflang=[])], ["web"], idiomas=("es-419", "es-MX")), {},
                         "dos variantes del español son un solo idioma")
        mejoras = self.calcular([web(hreflang=[])], ["web"], idiomas=("es-MX", "en-US"))
        self.assertEqual(sorted(mejoras), ["web:.:sin-hreflang"])
        self.assertEqual(mejoras["web:.:sin-hreflang"][2], "media")
        self.assertEqual(self.calcular([web()], ["web"], idiomas=("es-MX", "en-US")), {}, "ya declara hreflang")

    def test_es_419_no_es_un_hreflang_valido(self):
        mejoras = self.calcular([web()], ["web"], idiomas=("es-419", "en-US"))
        self.assertEqual(sorted(mejoras), ["web:.:hreflang-region"])
        self.assertEqual(self.calcular([web()], ["web"], idiomas=("es-419",)), {}, "con un solo idioma no hay hreflang")

    def test_smart_app_banner_solo_con_app_de_ios(self):
        self.assertEqual(self.calcular([web(banner_ios=[])], ["web"]), {})
        ios = {"plataforma": "ios", "modulo": "."}
        mejoras = self.calcular([web(banner_ios=[]), ios], ["web", "app-store"])
        self.assertEqual(mejoras["web:.:sin-banner-ios"], ("web", "enlaces", "baja", "codigo"))

    def test_related_applications_solo_en_una_pwa_con_app_de_android(self):
        android = {"plataforma": "android", "modulo": "app"}
        self.assertNotIn("web:.:sin-app-relacionada",
                         self.calcular([web(related_applications=[]), android], ["web", "google-play"]))
        self.assertNotIn("web:.:sin-app-relacionada", self.calcular([web(pwa=True, related_applications=[])], ["web"]))
        mejoras = self.calcular([web(pwa=True, related_applications=[]), android], ["web", "google-play"])
        self.assertEqual(mejoras["web:.:sin-app-relacionada"][2], "baja")

    def test_la_web_solo_se_revisa_si_va_en_el_encargo(self):
        android = {"plataforma": "android", "modulo": "app"}
        mejoras = self.calcular([web(render="csr", titulo=[]), android], ["google-play"])
        self.assertEqual([c for c in mejoras if c.startswith("web:")], [])

    def test_resenas_en_la_app(self):
        android = {"plataforma": "android", "modulo": "app"}
        mejoras = self.calcular([android], ["google-play"], app={"resenas": []})
        self.assertEqual(mejoras["app:sin-resenas"], ("google-play", "resenas", "media", "codigo"))
        self.assertEqual(self.calcular([android], ["google-play"]), {})
        self.assertEqual(self.calcular([android], ["web"], app={"resenas": []}), {}, "sin tienda de apps no aplica")

    def test_enlaces_de_android(self):
        android = {"plataforma": "android", "modulo": "app"}
        sin_verificar = {"enlaces_https": ["AndroidManifest.xml"], "enlaces_verificados": []}
        mejoras = self.calcular([android], ["google-play"], app=sin_verificar)
        self.assertEqual(mejoras["android:enlaces-sin-verificar"], ("google-play", "enlaces", "media", "codigo"))
        self.assertNotIn("android:sin-app-links", mejoras)
        # Sin enlaces https: App Links solo cuando hay web
        self.assertEqual(self.calcular([android], ["google-play"], app={"enlaces_verificados": []}), {})
        mejoras = self.calcular([android, web()], ["google-play", "web"], app={"enlaces_verificados": []})
        self.assertEqual(sorted(mejoras), ["android:sin-app-links"])
        self.assertEqual(mejoras["android:sin-app-links"][2], "baja")

    def test_assetlinks_y_aasa_cuando_la_app_verifica(self):
        moviles = [{"plataforma": "android", "modulo": "app"}, {"plataforma": "ios", "modulo": "."}]
        mejoras = self.calcular(moviles + [web(assetlinks=[], aasa=[])], ["google-play", "app-store", "web"])
        self.assertEqual(mejoras["web:sin-assetlinks"], ("web", "enlaces", "media", "codigo"))
        self.assertEqual(mejoras["web:sin-aasa"], ("web", "enlaces", "media", "codigo"))
        # Sin la web en el encargo, la mejora queda sin tienda
        mejoras = self.calcular(moviles + [web(assetlinks=[], aasa=[])], ["google-play", "app-store"])
        self.assertEqual((mejoras["web:sin-assetlinks"][0], mejoras["web:sin-aasa"][0]), (None, None))
        # La app no verifica: nada que publicar
        mejoras = self.calcular(moviles + [web(assetlinks=[], aasa=[])], ["google-play", "app-store", "web"],
                                app={"enlaces_verificados": [], "enlaces_universales": []})
        self.assertNotIn("web:sin-assetlinks", mejoras)
        self.assertNotIn("web:sin-aasa", mejoras)

    def test_ficha_en_los_idiomas_de_la_app(self):
        android = {"plataforma": "android", "modulo": "app"}
        mejoras = self.calcular([android], ["google-play"], idiomas=("es-419",), idiomas_app=("es", "en", "pt-BR"))
        self.assertEqual(mejoras["ficha:idiomas"], (None, "idiomas", "media", "ficha"))
        self.assertEqual(self.calcular([android], ["google-play"], idiomas=("es-419", "en-US", "pt-BR"),
                                       idiomas_app=("es", "en", "pt-BR")), {})

    def test_capturas_y_grafico_destacado_de_fastlane(self):
        moviles = [{"plataforma": "android", "modulo": "app"}, {"plataforma": "ios", "modulo": "."}]
        graficos = {"google-play": {"es-419": {"capturas": 3, "grafico_destacado": False},
                                    "en-US": {"capturas": 4, "grafico_destacado": True}},
                    "app-store": {"es-MX": {"capturas": 2}, "en-US": {"capturas": 3}}}
        mejoras = self.calcular(moviles, ["google-play", "app-store"], graficos=graficos)
        self.assertEqual(mejoras, {
            "ficha:capturas:google-play:es-419": ("google-play", "graficos", "media", "ficha"),
            "ficha:grafico-destacado:es-419": ("google-play", "graficos", "alta", "ficha"),
            "ficha:capturas:app-store:es-MX": ("app-store", "graficos", "baja", "ficha")})
        self.assertEqual(self.calcular(moviles, ["app-store"], graficos=graficos),
                         {"ficha:capturas:app-store:es-MX": ("app-store", "graficos", "baja", "ficha")},
                         "los gráficos de Google Play solo cuentan si va a Google Play")


# ---------------------------------------------------------------------------------------------------------------
# El registro de las mejoras: IDs, decisiones y verificación

class RegistroVisibilidad(Base2):
    """El monorepo con Next.js y Android: `visibilidad` lista y decide; `detectar` verifica."""

    encargo_args = ("--tiendas", "google-play,web", "--paises", "PE", "--idiomas", "es-419", "--cuenta",
                    "personal", "--persona", "natural", "--residencia", "PE", "--metricas", "csv", "--modo", "guiado",
                    "--publica", "dueno", "--versionar", "no", "--documentos", "https://example.com/legal")

    def setUp(self):
        super().setUp()
        self.detectar()
        self.encargo()

    def test_ids_estables_al_volver_a_detectar(self):
        antes = {c: v["id"] for c, v in self.datos()["visibilidad"].items()}
        self.assertEqual(sorted(antes), ["android:enlaces-sin-verificar", "android:sin-icono-adaptativo",
                                         "app:sin-resenas", "web:apps/web:sin-canonical", "web:apps/web:sin-favicon",
                                         "web:apps/web:sin-jsonld", "web:apps/web:sin-sitemap",
                                         "web:apps/web:sin-twitter"])
        self.assertEqual(sorted(antes.values(), key=lambda i: int(i[2:])), ["V-%d" % n for n in range(1, 9)])
        self.detectar()
        self.p("visibilidad")
        self.assertEqual({c: v["id"] for c, v in self.datos()["visibilidad"].items()}, antes)

    def test_listado(self):
        salida = self.p("visibilidad")
        resenas = self.ident("app:sin-resenas")
        self.assertIn("%s · media · Google Play · Reseñas dentro de la app: la app no pide reseñas" % resenas, salida)
        self.assertIn("%s · media · Google Play · Enlaces entre la web y la app: la app abre enlaces https sin verificar"
                      " el dominio (android/app/src/main/AndroidManifest.xml)" % self.ident(
                          "android:enlaces-sin-verificar"), salida)
        self.assertIn("%s · baja · Web · Datos estructurados" % self.ident("web:apps/web:sin-jsonld"), salida)
        self.assertEqual(salida.count("[sin decidir]"), 8)
        self.assertNotIn("Hechas y verificadas", salida)

    def test_queda_verificada_cuando_el_codigo_cambia(self):
        enlaces = self.ident("android:enlaces-sin-verificar")
        manifiesto = self.proyecto / "android" / "app" / "src" / "main" / "AndroidManifest.xml"
        texto = manifiesto.read_text(encoding="utf-8")
        manifiesto.write_text(texto.replace("<intent-filter>\n                <action android:name=\"android.intent."
                                            "action.VIEW\"",
                                            "<intent-filter android:autoVerify=\"true\">\n                <action "
                                            "android:name=\"android.intent.action.VIEW\""), encoding="utf-8")
        self.detectar()
        mejora = self.mejora("android:enlaces-sin-verificar")
        self.assertFalse(mejora["abierta"])
        self.assertIn("verificada", mejora)
        # La app ahora verifica el dominio y la web del monorepo no publica assetlinks.json: aparece una nueva
        assetlinks = self.mejora("web:sin-assetlinks")
        self.assertEqual((assetlinks["id"], assetlinks["prioridad"], assetlinks["tienda"]), ("V-9", "media", "web"))
        salida = self.p("visibilidad")
        self.assertIn("Hechas y verificadas por la detección: %s" % enlaces, salida)
        self.assertNotIn("%s · media" % enlaces, salida)
        write(self.proyecto / "apps" / "web" / "public" / ".well-known" / "assetlinks.json", "[]\n")
        self.detectar()
        self.assertFalse(self.mejora("web:sin-assetlinks")["abierta"])
        # Si el cambio se revierte, la mejora vuelve a abrirse con su mismo ID
        manifiesto.write_text(texto, encoding="utf-8")
        self.detectar()
        mejora = self.mejora("android:enlaces-sin-verificar")
        self.assertEqual((mejora["id"], mejora["abierta"]), (enlaces, True))
        self.assertNotIn("verificada", mejora)

    def test_decisiones(self):
        resenas, sitemap = self.ident("app:sin-resenas"), self.ident("web:apps/web:sin-sitemap")
        icono, canonical = self.ident("android:sin-icono-adaptativo"), self.ident("web:apps/web:sin-canonical")
        self.assertIn("✔ %s · en la ficha (sesión 2)" % sitemap, self.p("visibilidad", "--id", sitemap, "--ficha"))
        self.assertIn("✔ %s · en la consola de la tienda" % canonical, self.p("visibilidad", "--id", canonical.lower(),
                                                                              "--consola", "--nota", "Search Console"))
        self.assertIn("✔ %s · descartada" % icono, self.p("visibilidad", "--id", icono, "--descartar",
                                                          "La app usa un ícono vectorial único a propósito"))
        registro = self.datos()["visibilidad"]
        self.assertEqual(registro["web:apps/web:sin-sitemap"]["decision"]["tipo"], "ficha")
        self.assertEqual(registro["web:apps/web:sin-canonical"]["decision"]["nota"], "Search Console")
        self.assertEqual(registro["android:sin-icono-adaptativo"]["decision"]["motivo"],
                         "La app usa un ícono vectorial único a propósito")
        # --tarea crea la tarea con la urgencia de la prioridad, y una segunda vez la reusa
        self.assertIn("✔ %s · tarea para hb-implement (T-1)" % resenas, self.p("visibilidad", "--id", resenas,
                                                                              "--tarea"))
        tarea = self.datos()["tareas"]["T-1"]
        self.assertEqual((tarea["urgencia"], tarea["bloquea"], tarea["motivo"]),
                         ("media", False, "%s · Reseñas dentro de la app" % resenas))
        self.assertIn("In-App Review", tarea["texto"])
        self.p("visibilidad", "--id", resenas, "--tarea", "--texto", "Otro texto")
        self.assertEqual(sorted(self.datos()["tareas"]), ["T-1"])
        self.assertEqual(self.mejora("app:sin-resenas")["decision"]["tarea"], "T-1")
        baja = self.ident("web:apps/web:sin-jsonld")
        self.p("visibilidad", "--id", baja, "--tarea", "--texto", "Agregar JSON-LD de WebSite")
        tarea = self.datos()["tareas"]["T-2"]
        self.assertEqual((tarea["urgencia"], tarea["texto"]), ("baja", "Agregar JSON-LD de WebSite"))
        salida = self.p("visibilidad")
        self.assertIn("[tarea para hb-implement T-1]", salida)
        self.assertIn("[descartada La app usa un ícono vectorial único a propósito]", salida)
        self.assertIn("## T-1 · ", self.leer("tareas.md"))

    def test_decision_con_fuente(self):
        fuente = self.fuente("1a", "oficial")
        sitemap = self.ident("web:apps/web:sin-sitemap")
        self.p("visibilidad", "--id", sitemap, "--ficha", "--fuentes", fuente)
        self.assertEqual(self.mejora("web:apps/web:sin-sitemap")["decision"]["fuentes"], [fuente])
        self.falla("visibilidad", "--id", sitemap, "--ficha", "--fuentes", "S-99")

    def test_validaciones(self):
        resenas = self.ident("app:sin-resenas")
        una = "Una decisión por mejora"
        self.assertIn(una, self.falla("visibilidad", "--id", resenas))
        self.assertIn(una, self.falla("visibilidad", "--id", resenas, "--ficha", "--consola"))
        self.assertIn(una, self.falla("visibilidad", "--id", resenas, "--tarea", "--descartar",
                                      "No aplica a esta app de ejemplo"))
        self.assertIn("--descartar lleva el motivo", self.falla("visibilidad", "--id", resenas, "--descartar",
                                                                "no aplica"))
        self.assertIn("No existe la mejora V-99", self.falla("visibilidad", "--id", "V-99", "--ficha"))
        self.assertNotIn("decision", self.mejora("app:sin-resenas"))
        # Una mejora hecha (verificada) ya no se decide
        write(self.proyecto / "android" / "app" / "src" / "main" / "java" / "Resenas.kt",
              "val gestor = ReviewManagerFactory.create(contexto)\n")
        self.detectar()
        self.assertIn("%s ya no aparece en la detección: está hecha" % resenas,
                      self.falla("visibilidad", "--id", resenas, "--ficha"))

    def test_sin_deteccion(self):
        self.carpeta = self.tmp / "otra"
        self.p("encargo", "--tiendas", "web")
        self.assertIn("Primero `detectar`", self.falla("visibilidad"))

    def test_proyecto_md_y_reporte(self):
        texto = self.leer("proyecto.md")
        self.assertIn("## Visibilidad (ASO y SEO)", texto)
        self.assertIn("- Web `apps/web` · Next.js, páginas en el servidor (SSR) · tiene: título, meta description, "
                      "Open Graph, <html lang>, robots.txt · no se encontró: twitter:card, canonical, hreflang, JSON-LD, "
                      "sitemap, favicon\n", texto)
        self.assertIn("- App · tiene: enlaces https sin verificar\n", texto)
        resenas = self.ident("app:sin-resenas")
        self.assertIn("- %s · media · Reseñas dentro de la app: " % resenas, texto)
        self.assertIn("[sin decidir]", texto)
        self.p("visibilidad", "--id", resenas, "--tarea")
        self.assertIn("[tarea para hb-implement T-1]", self.leer("proyecto.md"))
        self.p("reporte")
        html = self.leer("reporte.html")
        self.assertIn("Visibilidad (ASO y SEO)", html)
        self.assertIn("sin decidir", html)
        self.assertIn("tarea para hb-implement T-1", html)


class VisibilidadSinMejoras(Base2):
    """Un sitio sin nada que mejorar: el listado lo dice y proyecto.md también."""

    fixture2 = "sitio-hugo"

    def test_nada_pendiente(self):
        public = self.proyecto / "static"
        write(public / "robots.txt", "User-agent: *\nAllow: /\n")
        write(public / "favicon.svg", "<svg/>\n")
        baseof = self.proyecto / "layouts" / "_default" / "baseof.html"
        baseof.write_text(baseof.read_text(encoding="utf-8").replace(
            "</head>", '<meta property="og:title" content="{{ .Title }}">\n<meta name="twitter:card" '
                       'content="summary">\n<script type="application/ld+json">{"@context": "https://schema.org"}'
                       '</script>\n</head>'), encoding="utf-8")
        self.detectar()
        self.assertEqual(self.datos()["visibilidad"], {})
        self.assertIn("Sin mejoras de visibilidad pendientes", self.p("visibilidad"))
        self.assertIn("- Web `.` · Hugo, páginas generadas de antemano (SSG) · tiene: ", self.leer("proyecto.md"))


# ---------------------------------------------------------------------------------------------------------------
# Las puertas: la 1a, la puerta 1 y el checklist (K8)

class PuertasVisibilidad(Base2):
    """La web con Vite: tres mejoras altas (CSR, robots.txt que bloquea, sin meta description)."""

    fixture2 = "web-vite"
    encargo_args = ("--tiendas", "web", "--paises", "todos", "--idiomas", "es-419", "--persona", "natural",
                    "--metricas", "ninguno", "--modo", "guiado", "--publica", "dueno", "--versionar", "no")

    def test_mejoras_de_la_web(self):
        self.sesion0()
        registro = self.datos()["visibilidad"]
        self.assertEqual({c: v["prioridad"] for c, v in registro.items()}, {
            "web:.:csr": "alta", "web:.:robots-bloquea": "alta", "web:.:sin-descripcion": "alta",
            "web:.:sin-sitemap": "media", "web:.:sin-canonical": "media", "web:.:sin-og": "media",
            "web:.:sin-twitter": "baja", "web:.:sin-jsonld": "baja", "web:.:sin-favicon": "baja"})
        self.assertEqual([v["id"] for v in lanzamiento.visibilidad_sin_decidir(self.datos())],
                         ["V-1", "V-2", "V-3", "V-4", "V-5", "V-6"], "las bajas no piden decisión")

    def test_la_1a_no_cierra_sin_decidir_las_altas_y_medias(self):
        self.sesion0()
        write(self.carpeta / "1-ficha.md", "# 1a\n\nLa ficha en es-419 y la web.\n")
        error = self.falla("cerrar", "--sesion", "1a")
        self.assertIn("la mejora V-1 (alta) no tiene decisión: `visibilidad --id V-1", error)
        self.assertIn("la mejora V-6 (media) no tiene decisión", error)
        self.assertNotIn("V-7", error)
        self.decidir_visibilidad()
        self.p("cerrar", "--sesion", "1a")

    def test_la_puerta_1_no_sigue_con_una_mejora_sin_decidir(self):
        self.assertIn("P1-5", lanzamiento.claves_rubrica(1))
        self.hasta_p1()
        indice = self.proyecto / "index.html"
        indice.write_text(indice.read_text(encoding="utf-8").replace(
            "<title>", '<meta name="robots" content="noindex" />\n    <title>'), encoding="utf-8")
        self.detectar()
        nueva = self.ident("web:.:noindex")
        error = self.juicio_falla(1)
        self.assertIn("seguir pide cada mejora de visibilidad alta o media decidida: %s (`visibilidad`)" % nueva, error)
        self.p("visibilidad", "--id", nueva, "--tarea")
        self.juicio(1)
        # Con P1-5 sin cumplir, seguir no vale
        self.assertIn("P1-5", self.juicio_falla(1, P1_5="no"))

    def avanzar_con_la_alta_como_tarea(self):
        self.sesion0()
        self.csr = self.ident("web:.:csr")
        self.p("visibilidad", "--id", self.csr, "--tarea")
        tarea = self.datos()["tareas"]["T-1"]
        self.assertEqual((tarea["urgencia"], tarea["bloquea"]), ("alta", False))
        self.investigar()
        self.sesion_1d()
        self.juicio(1)
        self.p("decidir", "--puerta", 1, "--juez")
        self.sesion_2()

    def test_k8_falla_con_la_tarea_abierta_y_pasa_al_hacerla(self):
        self.avanzar_con_la_alta_como_tarea()
        salida = self.falla("checklist")
        self.assertIn("✖ K8 · Las mejoras de visibilidad de prioridad alta (ASO y SEO) están decididas y sus tareas, "
                      "hechas: %s" % self.csr, salida)
        self.assertIn("seguir pide el checklist automático completo", self.juicio_falla(2))
        # Marcarla hecha sin cambiar el código no basta: la detección todavía la ve
        self.assertIn("La detección todavía ve %s" % self.csr,
                      self.p("tarea", "--hecha", "T-1", "--nota", "PR 3: prerender de las páginas públicas"))
        self.assertIn("✖ K8", self.falla("checklist"))
        # Con el prerender en el código, `detectar` la cierra y K8 pasa
        paquete = self.proyecto / "package.json"
        texto = paquete.read_text(encoding="utf-8")
        paquete.write_text(texto.replace('"devDependencies": {', '"devDependencies": {"vite-plugin-prerender": "1.0.0", ', 1),
                           encoding="utf-8")
        self.detectar()
        self.assertFalse(self.datos()["visibilidad"]["web:.:csr"]["abierta"])
        self.assertIn("✔ K8", self.p("checklist"))
        self.juicio(2)

    def test_una_tarea_hecha_que_no_cerro_la_mejora_da_otra_tarea(self):
        self.avanzar_con_la_alta_como_tarea()
        self.p("tarea", "--hecha", "T-1")
        self.p("visibilidad", "--id", self.csr, "--tarea")
        self.assertEqual(self.datos()["visibilidad"]["web:.:csr"]["decision"]["tarea"], "T-2")

    def test_k8_pasa_si_la_alta_se_decide_de_otra_forma(self):
        self.avanzar_con_la_alta_como_tarea()
        self.falla("checklist")
        self.p("visibilidad", "--id", self.csr, "--descartar", "La web es un panel privado detrás de un inicio de sesión")
        self.assertIn("✔ K8", self.p("checklist"))


# ---------------------------------------------------------------------------------------------------------------
# La ficha: los campos de la web y las palabras objetivo

class FichaVisibilidad(unittest.TestCase):
    datos = {"deteccion": {"servicios": [], "apps": [{"plataforma": "web", "pwa": False}]}}
    pwa = {"deteccion": {"servicios": [], "apps": [{"plataforma": "web", "pwa": True}]}}

    def revisar(self, tienda, datos=None, **campos):
        return lanzamiento.revisar_texto_ficha(tienda, campos, datos or self.datos)

    def test_campos_de_la_web(self):
        campos = {"titulo": "Cartelera de cine", "descripcion": "Los estrenos de tu ciudad", "objetivo": "cartelera"}
        self.assertEqual(self.revisar("web", **campos), [])
        problemas = self.revisar("web", self.pwa, **campos)
        self.assertIn(("error", "falta Nombre (name del manifiesto)"), problemas)
        self.assertIn(("error", "falta Nombre corto (short_name)"), problemas)
        self.assertEqual(self.revisar("web", self.pwa, nombre="Cartelera", **dict(campos, **{"nombre-corto": "Cine"})),
                         [])
        self.assertIn(("error", "falta Título (title)"), self.revisar("web", descripcion="Texto", objetivo="texto"))

    def test_largo_de_la_web_es_un_aviso(self):
        problemas = self.revisar("web", titulo="c" * 61, descripcion="d" * 161, objetivo="c")
        self.assertIn(("aviso", "Título (title) tiene 61 caracteres y Google corta el resultado alrededor de 60"),
                      problemas)
        self.assertIn(("aviso", "Descripción (meta description) tiene 161 caracteres y Google corta el resultado "
                                "alrededor de 160"), problemas)
        self.assertFalse([p for p in problemas if p[0] == "error"])

    def test_palabras_objetivo(self):
        play = {"titulo": "Cartelera de cine", "descripcion-corta": "Los estrenos de tu ciudad",
                "descripcion": "Horarios de todas las salas y preventa de entradas.",
                "capturas": "1. Hoy\n2. Detalle\n3. Horarios\n4. Favoritas"}
        sin = self.revisar("google-play", **play)
        self.assertEqual(sin, [("aviso", "sin «Palabras objetivo» no se comprueba el ASO: anota las búsquedas que esta "
                                         "ficha quiere ganar")])
        self.assertIn("no se comprueba el SEO", self.revisar("web", titulo="Cartelera", descripcion="Hoy")[0][1])
        self.assertEqual(self.revisar("google-play", objetivo="<por completar: las búsquedas>", **play),
                         [("error", "Palabras objetivo está por completar")])
        self.assertEqual(self.revisar("google-play", objetivo="cartelera de cine, Estrenos", **play), [])
        problemas = self.revisar("google-play", objetivo="horarios, preventa de entradas, cine en casa", **play)
        self.assertEqual(problemas, [
            ("aviso", "«horarios» solo está en la descripción: pesa más en Título o Descripción corta"),
            ("aviso", "«preventa de entradas» solo está en la descripción: pesa más en Título o Descripción corta"),
            ("aviso", "la palabra objetivo «cine en casa» no aparece en la ficha")])

    def test_palabras_clave_de_app_store(self):
        comun = {"nombre": "Cartelera", "subtitulo": "Estrenos de cine", "descripcion": "Texto",
                 "capturas": "1. Hoy", "objetivo": "cartelera"}
        self.assertEqual(self.revisar("app-store", **dict(comun, **{"palabras-clave": "funciones,salas,peliculas"})),
                         [])
        textos = [t for _, t in self.revisar("app-store", **dict(comun, **{
            "palabras-clave": "funciones, salas,cine,tv,app,juego"}))]
        self.assertIn("las palabras clave llevan espacios después de las comas: son bytes perdidos", textos)
        self.assertIn("las palabras clave repiten lo que ya dicen el nombre o el subtítulo (cine): App Store ya las "
                      "indexa", textos)
        self.assertIn("palabras clave de 2 caracteres o menos (tv): Apple pide más largas", textos)
        self.assertIn("las palabras clave llevan «app» o «juego»: no suman búsquedas", textos)

    def test_reglas_de_google_play(self):
        base_ = {"titulo": "Cartelera de cine", "descripcion-corta": "Los estrenos de tu ciudad",
                 "descripcion": "Horarios de todas las salas.", "objetivo": "cartelera de cine"}
        textos = [t for _, t in self.revisar("google-play", capturas="1. Hoy\n2. Detalle\n3. Horarios", **base_)]
        self.assertIn("el guion tiene menos de 4 capturas: Google Play pide al menos 4 de 1080 px o más para que la app "
                      "pueda salir en sus recomendaciones", textos)
        self.assertNotIn("menos de 4", " ".join(t for _, t in self.revisar(
            "google-play", capturas="- Hoy\n- Detalle\n- Horarios\n- Favoritas", **base_)))
        repetida = dict(base_, descripcion="Los estrenos de tu ciudad. Y los horarios de todas las salas.")
        self.assertIn(("aviso", "la descripción completa repite la descripción corta: la política de metadatos pide no "
                                "repetirla"), self.revisar("google-play", capturas="1.a\n2.b\n3.c\n4.d", **repetida))
        for promocion in ("sin anuncios", "No Ads", "ad-free"):
            with self.subTest(promocion=promocion):
                titulo = dict(base_, titulo="Cartelera %s" % promocion)
                problemas = self.revisar("google-play", capturas="1. a\n2. b\n3. c\n4. d", **titulo)
                self.assertTrue([t for n, t in problemas if n == "error" and "el título dice «" in t], problemas)

    def test_ficha_inicial_trae_palabras_objetivo(self):
        datos = {"encargo": {"tiendas": ["google-play", "web"], "idiomas": ["es-419"]},
                 "deteccion": {"recursos_tienda": {}, "apps": []}}
        texto = lanzamiento.ficha_inicial(datos, "es-419")
        self.assertEqual(texto.count("### Palabras objetivo"), 2)
        self.assertIn("### Título (title)", texto)
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "es-419.md"
            write(ruta, texto)
            fichas = lanzamiento.leer_ficha(ruta)
        self.assertIn(lanzamiento.PENDIENTE, fichas["google-play"]["objetivo"])
        self.assertIn(("error", "Palabras objetivo está por completar"),
                      lanzamiento.revisar_texto_ficha("web", fichas["web"], {"deteccion": {}}))


# ---------------------------------------------------------------------------------------------------------------
# Las métricas nuevas

class MetricasVisibilidad(unittest.TestCase):
    def leer(self, contenido):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "metricas.csv"
            ruta.write_text(contenido, encoding="utf-8")
            return lanzamiento.leer_csv_metricas(ruta)

    def test_csv_de_la_ficha_de_google_play(self):
        series, columnas = self.leer(
            '"Date","Package name","Country","Store listing acquisitions","Store listing visitors",'
            '"Store listing conversion rate"\n'
            '"2026-11-01","com.ejemplo.cartelera","PE","30","1000","3.0%"\n'
            '"2026-11-01","com.ejemplo.cartelera","MX","10","500","2.0%"\n'
            '"2026-11-02","com.ejemplo.cartelera","PE","12","400","3.0%"\n')
        self.assertEqual(columnas, {"adquisiciones_ficha": "Store listing acquisitions",
                                    "visitantes_ficha": "Store listing visitors",
                                    "conversion_ficha": "Store listing conversion rate"})
        self.assertEqual(series["adquisiciones_ficha"], {"2026-11-01": 40.0, "2026-11-02": 12.0})
        self.assertEqual(series["visitantes_ficha"], {"2026-11-01": 1500.0, "2026-11-02": 400.0})
        self.assertAlmostEqual(series["conversion_ficha"]["2026-11-01"], 0.025)  # se promedia por día
        self.assertAlmostEqual(series["conversion_ficha"]["2026-11-02"], 0.03)

    def test_csv_de_search_console(self):
        series, columnas = self.leer("Date,Clicks,Impressions,CTR,Position\n2026-11-01,12,400,3%,8.3\n"
                                     "2026-11-02,8,300,2.5%,9.1\n")
        self.assertEqual(sorted(columnas), ["clics", "ctr", "impresiones", "posicion"])
        self.assertEqual(series["clics"], {"2026-11-01": 12.0, "2026-11-02": 8.0})
        self.assertEqual(series["impresiones"], {"2026-11-01": 400.0, "2026-11-02": 300.0})
        self.assertAlmostEqual(series["ctr"]["2026-11-01"], 0.03)
        self.assertAlmostEqual(series["ctr"]["2026-11-02"], 0.025)
        # La posición media no es una tasa: 8,3 es la posición 8,3, no 0,083
        self.assertEqual(series["posicion"], {"2026-11-01": 8.3, "2026-11-02": 9.1})

    def test_impresiones_de_app_store_no_se_mezclan_con_las_de_google(self):
        series, columnas = self.leer("Date,Unique Impressions,Unique Product Page Views,Total Downloads\n"
                                     "2026-11-01,900,300,45\n")
        self.assertEqual(columnas["impresiones_tienda"], "Unique Impressions")
        self.assertNotIn("impresiones", columnas)
        self.assertEqual(series["impresiones_tienda"], {"2026-11-01": 900.0})

    def test_tasas_percibidas_de_android_vitals(self):
        series, columnas = self.leer("Date,User-perceived ANR rate,User-perceived crash rate\n2026-11-01,0.30%,1.1%\n")
        self.assertEqual(columnas, {"tasa_anr": "User-perceived ANR rate",
                                    "tasa_cierres": "User-perceived crash rate"})
        self.assertAlmostEqual(series["tasa_anr"]["2026-11-01"], 0.003)
        self.assertAlmostEqual(series["tasa_cierres"]["2026-11-01"], 0.011)
        self.assertNotIn("anr", series, "la tasa de ANR no es el conteo de ANR")

    def test_es_tasa(self):
        self.assertTrue(lanzamiento.es_tasa("ctr"))
        self.assertTrue(lanzamiento.es_tasa("tasa_anr"))
        self.assertFalse(lanzamiento.es_tasa("posicion"))
        self.assertFalse(lanzamiento.es_tasa("clics"))


class UmbralEstandar(base.Base):
    """Un umbral del estándar (Android vitals, Core Web Vitals) sostiene un retiro; uno supuesto no."""

    def test_umbral_estandar_y_retirar(self):
        self.sesion0("--punto", "medicion")
        salida = self.p("umbral", "--metrica", "tasa_anr", "--maximo", "0,47%", "--origen", "estandar", "--texto",
                        "El umbral de mal comportamiento de Android vitals")
        self.assertIn("el estándar de la tienda o de Google", salida)
        self.assertAlmostEqual(self.datos()["umbrales"]["U-1"]["maximo"], 0.0047)
        self.p("umbral", "--metrica", "posicion", "--maximo", "10", "--origen", "encargo", "--texto",
               "Estar en la primera página de Google")
        self.assertEqual(self.datos()["umbrales"]["U-2"]["maximo"], 10.0, "la posición no se divide entre 100")
        write(self.tmp / "vitals.csv", "Date,User-perceived ANR rate\n2026-11-30,0.9%\n")
        write(self.tmp / "search.csv", "Date,Clicks,Position\n2026-11-30,3,7.5\n")
        self.p("metricas", "--csv", self.tmp / "vitals.csv")
        self.p("metricas", "--csv", self.tmp / "search.csv")
        self.p("medir")
        filas = {f["umbral"]: f for f in self.datos()["mediciones"][-1]["filas"]}
        self.assertEqual((filas["U-1"]["estado"], filas["U-2"]["estado"]), ("incumple", "cumple"))
        archivo = self.carpeta / "4-medicion-2026-12-01.md"
        archivo.write_text(archivo.read_text(encoding="utf-8").replace("<por completar", "completado"),
                           encoding="utf-8")
        self.p("cerrar", "--sesion", "4")
        self.assertIn("M-2 está cumple", self.juicio_falla(3, "retirar", "--metricas", "M-2"))
        self.juicio(3, "retirar", "--metricas", "M-1")

    def test_origen_desconocido(self):
        self.sesion0("--punto", "medicion")
        self.falla("umbral", "--metrica", "lcp", "--maximo", "2.5", "--origen", "otro", "--texto", "Core Web Vitals")
        self.p("umbral", "--metrica", "lcp", "--maximo", "2.5", "--origen", "estandar", "--texto", "Core Web Vitals")
        self.assertEqual(self.datos()["umbrales"]["U-1"]["maximo"], 2.5)


if __name__ == "__main__":
    unittest.main()
