"""Tests de hb-design (skills/hb-design/scripts/diseno.py): el flujo.

detectar, brief y supuestos, fuentes, sesiones con sus plantillas, revisor, juez, decisiones, tareas, auditoría,
`siguiente --json`, estado y reporte. El proyecto es inventado (una feria de productores del barrio hecha con Next.js) y
cada test trabaja en una carpeta temporal. Lo que dejaría hb-implement en el código lo escriben los tests.
"""
import collections
import contextlib
import importlib.util
import io
import json
import os
import re
import tempfile
import unittest
from pathlib import Path

from helpers import ROOT, write

SCRIPT = ROOT / "skills" / "hb-design" / "scripts" / "diseno.py"
PLANTILLAS = ROOT / "skills" / "hb-design" / "assets" / "plantillas"
HOY = "2026-12-01"

spec = importlib.util.spec_from_file_location("diseno_flujo", str(SCRIPT))
diseno = importlib.util.module_from_spec(spec)
spec.loader.exec_module(diseno)

PNG = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x01w\x00\x00\x02\x00\x08\x02\x00\x00\x00"
RUBRICA_1 = "R1=cumple,R2=cumple,R3=cumple,R4=cumple,D1=cumple,D2=cumple,D3=cumple,D4=reservas,D5=cumple"
RUBRICA_2 = "R1=cumple,R2=cumple,R3=cumple,R4=cumple,A1=cumple,A2=cumple,A3=cumple,A4=cumple,A5=cumple,A6=cumple,A7=cumple"
TEXTO_JUEZ = "La dirección sirve al público del barrio y pasa todos sus pares AA en claro y oscuro."


def ejecutar(*argumentos):
    """main() en el proceso: (código, salida, errores)."""
    salida, errores = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(errores):
        codigo = diseno.main([str(a) for a in argumentos])
    return codigo, salida.getvalue(), errores.getvalue()


def sin_herramientas():
    return collections.OrderedDict([("navegador", None), ("lighthouse", None), ("node", None), ("npx", None)])


def setUpModule():
    os.environ["HB_DESIGN_HOY"] = HOY


def instantanea(raiz, excepto):
    """Las rutas y el contenido de los archivos del proyecto, sin la carpeta del diseño."""
    excepto = Path(excepto).resolve()
    resultado = {}
    for ruta in Path(raiz).rglob("*"):
        if ruta.is_file() and excepto not in ruta.resolve().parents:
            resultado[str(ruta.relative_to(raiz))] = ruta.read_bytes()
    return resultado


def rellenar(ruta, por_seccion=None):
    """Reemplaza cada línea `<por completar…>` por texto (o el que diga `por_seccion` para su título)."""
    por_seccion = por_seccion or {}
    lineas, titulo = [], None
    for linea in Path(ruta).read_text(encoding="utf-8").splitlines():
        if linea.startswith("#"):
            titulo = linea.lstrip("#").strip()
        if "<por completar" in linea:
            if titulo and titulo.startswith("Dirección") and "·" in titulo:
                lineas.append("Una dirección completa, con su porqué y sus riesgos.")
                continue
            lineas.append(por_seccion.get(titulo, "Texto escrito para la prueba, sin marcas pendientes."))
        else:
            lineas.append(linea)
    texto = "\n".join(lineas) + "\n"
    texto = re.sub(r"^(## Dirección [ABC]) · <por completar[^\n]*$", r"\1 · Nombre propio", texto, flags=re.M)
    Path(ruta).write_text(texto, encoding="utf-8")


class Base(unittest.TestCase):
    """Un proyecto web inventado (Next.js) con dos pantallas y su carpeta design/."""

    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.temporal = Path(temporal.name).resolve()
        self.proyecto = self.temporal / "feria"
        self.proyecto.mkdir()
        write(self.proyecto / "package.json", json.dumps({
            "name": "feria-barrio", "description": "Pedidos a productores del barrio",
            "dependencies": {"next": "15.0.0", "react": "19.0.0"}}))
        write(self.proyecto / "app" / "page.tsx", "export default function Inicio() { return <main>Hola</main>; }\n")
        write(self.proyecto / "app" / "carrito" / "page.tsx",
              "export default function Carrito() { return <main style={{color: '#333333'}}>Carrito</main>; }\n")
        self.carpeta = self.proyecto / "design"
        original = diseno.buscar_herramientas
        diseno.buscar_herramientas = sin_herramientas
        self.addCleanup(setattr, diseno, "buscar_herramientas", original)

    # -- utilidades ------------------------------------------------------------------------------------------------

    def correr(self, *argumentos, codigo=0):
        resultado, salida, errores = ejecutar(*(list(argumentos) + ["--carpeta", self.carpeta]))
        self.assertEqual(resultado, codigo, "%s\n%s%s" % (" ".join(map(str, argumentos)), salida, errores))
        return salida + errores

    def siguiente(self, tipo=None):
        codigo, salida, errores = ejecutar("siguiente", "--json", "--carpeta", self.carpeta)
        self.assertEqual(codigo, 0, salida + errores)
        paso = json.loads(salida)
        if tipo:
            self.assertEqual(paso["tipo"], tipo, json.dumps(paso, ensure_ascii=False)[:600])
        return paso

    def datos(self):
        return json.loads((self.carpeta / "diseno.json").read_text(encoding="utf-8"))

    def direccion(self, identificador, nombre):
        datos = json.loads((PLANTILLAS / "direccion.json").read_text(encoding="utf-8"))
        datos.update(id=identificador, nombre=nombre)
        if identificador == "b":
            datos["tipografia"]["razon"] = 1.2
            datos["bordes"]["radios"] = [0, 2, 4, 8, 999]
        write(self.carpeta / "directions" / ("%s.json" % identificador), json.dumps(datos, ensure_ascii=False))

    def png(self, ruta):
        ruta = Path(ruta)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_bytes(PNG)
        return ruta

    # -- las etapas del recorrido ------------------------------------------------------------------------------------

    def etapa_0(self, modo="autonomo", extra=()):
        self.correr("detectar", "--proyecto", self.proyecto)
        if modo == "autonomo":
            self.correr("brief", "--modo", "autonomo", "--supuestos", "--producto",
                        "Pedidos de verduras a productores del barrio", "--pantallas", "inicio,carrito", *extra)
        else:
            self.correr("brief", "--modo", "guiado", "--producto", "Pedidos de verduras a productores del barrio",
                        "--publico", "Vecinos que compran desde el celular", "--tono", "cálido, cercano y claro",
                        "--plataformas", "web", "--pantallas", "inicio,carrito", "--traducir", "css", "--aplicar",
                        "no", *extra)
        self.correr("cerrar", "--sesion", "0")

    def etapa_1(self):
        self.direccion("a", "Mercado de mañana")
        self.direccion("b", "Taller de barrio")
        rellenar(self.carpeta / "directions" / "1-direcciones.md")
        self.correr("fuente", "--sesion", "1", "--tipo", "principios", "--url", "https://example.org/guia/estados",
                    "--titulo", "Guía de estados vacíos", "--vigencia", "vigente al 2026-12-01", "--resumen",
                    "Los estados vacíos explican qué falta y ofrecen la acción para llenarlo.")
        self.correr("cerrar", "--sesion", "1")

    def puerta_1(self, direccion="a"):
        self.correr("juicio", "--puerta", "1", "--rubrica", RUBRICA_1, "--veredicto", "elegir", "--direccion",
                    direccion, "--texto", TEXTO_JUEZ)
        self.correr("decidir", "--puerta", "1", "--juez")

    def etapa_2(self, aprobar=True):
        self.correr("tokens", "--semilla")
        self.correr("tokens", "--traducir", "css")
        rellenar(self.carpeta / "tokens" / "2-tokens.md")
        self.correr("fuente", "--sesion", "2", "--tipo", "oficial", "--url", "https://example.org/formato-tokens",
                    "--titulo", "Formato de tokens", "--fecha", "2025-10")
        self.correr("cerrar", "--sesion", "2")
        if aprobar:
            self.correr("revision", "--sesion", "2", "--resultado", "aprobada")

    def etapa_3(self, aprobar=True):
        for pantalla in ("inicio", "carrito"):
            rellenar(self.carpeta / "screens" / ("%s.md" % pantalla), {
                "Celular": "Título, lista de productos y la acción principal (componente: `boton-principal`, el "
                           "de la acción), con los estados vacíos de S-1.",
                "Tareas": "Las tareas de esta pantalla están en tareas.md."})
        self.correr("estado")  # el script deja la plantilla de cada componente nombrado
        rellenar(self.carpeta / "components" / "boton-principal.md", {
            "Tokens": "`color.primary.default`, `color.primary.on` y `color.focus.ring`.",
            "Vacío": "No aplica: un botón no tiene contenido propio que pueda faltar."})
        for pantalla in ("inicio", "carrito"):
            self.correr("tarea", "--texto", "Construir la pantalla %s según screens/%s.md, con sus estados" % (
                pantalla, pantalla), "--pantalla", pantalla, "--archivos", "app/%spage.tsx" % (
                    "" if pantalla == "inicio" else "carrito/"))
        self.correr("cerrar", "--sesion", "3")
        if aprobar:
            self.correr("revision", "--sesion", "3", "--resultado", "aprobada")

    def etapa_4(self):
        """Lo que haría hb-implement (lo escribe el test) y la verificación de cada tarea."""
        write(self.proyecto / "app" / "page.tsx", "export default function Inicio() {\n  return <main style={{color: "
              "'var(--color-text-default)'}}>Hola</main>;\n}\n")
        write(self.proyecto / "app" / "carrito" / "page.tsx", "export default function Carrito() {\n  return <main "
              "style={{background: 'var(--color-background-default)'}}>Carrito</main>;\n}\n")
        write(self.proyecto / "app" / "tokens.css", (self.carpeta / "tokens" / "generated" / "tokens.css").read_text(
            encoding="utf-8"))
        salida = self.correr("tarea", "--hecha", "T-1", "--nota", "Tokens copiados en app/tokens.css", "--archivos",
                             "app/tokens.css")
        self.assertIn("✔ T-1 hecha y revisada con el escaneo", salida)
        self.assertIn("· app/tokens.css: generado por hb-design (la traducción de los tokens), excluido", salida)
        self.correr("tarea", "--hecha", "T-2", "--nota", "Pantalla de inicio con sus estados")
        self.correr("tarea", "--hecha", "T-3", "--nota", "Pantalla del carrito con sus estados")

    def etapa_5(self, cerrar=True):
        self.correr("auditar", "--sin-herramienta", "lighthouse", "--motivo", "No está instalado en esta máquina")
        afuera = self.png(self.temporal / "capturas" / "suelta.png")
        for pantalla in ("inicio", "carrito"):
            for ancho in (375, 1280):
                for tema in ("claro", "oscuro"):
                    if (pantalla, ancho, tema) == ("inicio", 375, "claro"):
                        self.correr("auditar", "--captura", afuera, "--pantalla", pantalla, "--ancho", ancho,
                                    "--tema", tema)
                        continue
                    nombre = "audit/screenshots/%s-%d-%s.png" % (pantalla, ancho, tema)
                    self.png(self.carpeta / nombre)
                    self.correr("auditar", "--captura", nombre, "--pantalla", pantalla, "--ancho", ancho, "--tema",
                                tema)
            self.correr("auditar", "--contraste", "#1d1f1a,#ffffff", "--pantalla", pantalla, "--tema", "claro",
                        "--donde", "Texto de cada fila")
            self.correr("auditar", "--contraste", "#eef0ea,#121410", "--pantalla", pantalla, "--tema", "oscuro",
                        "--donde", "Texto de cada fila")
        for numero in range(1, 11):
            self.correr("heuristica", "--n", "N%d" % numero, "--estado", "cumple", "--nota", "Sin problemas vistos")
        self.correr("hallazgo", "--heuristica", "N8", "--severidad", "2", "--pantalla", "carrito", "--texto",
                    "El total se ve muy cerca del botón", "--correccion", "Separar el total con space.4")
        self.correr("auditar", "--codigo")
        rellenar(self.carpeta / "audit" / "5-auditoria.md")
        if cerrar:
            self.correr("cerrar", "--sesion", "5")

    def hasta_puerta_2(self, modo="autonomo"):
        self.etapa_0(modo)
        self.etapa_1()
        self.puerta_1()
        self.etapa_2()
        self.etapa_3()
        self.etapa_4()
        self.etapa_5()


class DetectarTest(Base):
    def test_web_con_agents_y_carpeta(self):
        write(self.proyecto / "AGENTS.md", "# Feria\n\nPedidos a productores del barrio.\n\n## Stack\n\n- Perfil: "
              "hb-stack-web-ejemplo\n\n## Diseño\n\n- Carpeta: `docs/design`\n\n## Git\n\nRamas cortas.\n")
        antes = instantanea(self.proyecto, self.proyecto / "docs" / "design")
        codigo, salida, errores = ejecutar("detectar", "--proyecto", self.proyecto)
        self.assertEqual(codigo, 0, salida + errores)
        carpeta = self.proyecto / "docs" / "design"
        self.assertTrue((carpeta / "proyecto.md").is_file())
        self.assertFalse((self.proyecto / "design").exists())
        texto = (carpeta / "proyecto.md").read_text(encoding="utf-8")
        self.assertIn("Next.js (web)", texto)
        self.assertIn("`hb-stack-web-ejemplo`", texto)
        self.assertIn("Carpeta: `docs/design`", texto)
        self.assertIn("carrito (`app/carrito/page.tsx`)", texto)
        self.assertIn("inicio (`app/page.tsx`)", texto)
        self.assertIn("#333333 ×1", texto)
        self.assertIn("| navegador | ✖ no encontrada | Las capturas", texto)
        self.assertIn("Traducción de los tokens según el stack: css", texto)
        self.assertEqual(instantanea(self.proyecto, carpeta), antes)
        datos = json.loads((carpeta / "diseno.json").read_text(encoding="utf-8"))
        self.assertEqual(datos["deteccion"]["plataformas"], ["web"])
        self.assertEqual(datos["proyecto"], os.path.join("..", ".."))

    def test_el_perfil_es_el_de_su_linea_no_el_del_instalador(self):
        """0.1.1: `Instalador:` puede nombrar un perfil de shell en un proyecto con `Perfil: ninguno`."""
        instalador = "- Instalador: `install.sh` sigue `hb-stack-cli-bash`, variante `instalador`\n"
        for linea, esperado in (("- Perfil: ninguno\n", None), ("- **Perfil:** ninguno\n", None),
                                ("- Perfil: hb-stack-web-ejemplo\n", "hb-stack-web-ejemplo")):
            write(self.proyecto / "AGENTS.md", "# Feria\n\n## Stack\n\n%s%s" % (linea, instalador))
            deteccion = diseno.detectar_proyecto(self.proyecto, self.proyecto / "design")
            self.assertEqual(deteccion["perfil"], esperado, linea)

    def test_stacks_nativos(self):
        otro = self.temporal / "nativa"
        write(otro / "settings.gradle.kts", 'rootProject.name = "huerta"\n')
        write(otro / "app" / "build.gradle.kts", 'plugins { id("com.android.application") }\nandroid {\n  '
              'buildFeatures { compose = true }\n}\n')
        write(otro / "app" / "src" / "main" / "java" / "Inicio.kt", "@Composable\nfun PedidoDetalleScreen() {}\n")
        write(otro / "ios" / "App.swift", "import SwiftUI\nstruct CanastaView: View { var body: some View { "
              "Text(\"x\") } }\n")
        deteccion = diseno.detectar_proyecto(otro, otro / "design")
        stacks = {s["stack"] for s in deteccion["stacks"]}
        self.assertEqual(stacks, {"compose", "swiftui"})
        self.assertEqual(deteccion["nombre"], "huerta")
        nombres = [p["nombre"] for p in deteccion["pantallas"]]
        self.assertIn("pedido-detalle", nombres)
        self.assertIn("canasta", nombres)
        self.assertEqual(diseno.destinos_detectados(deteccion), ["compose", "swiftui"])

    def test_flutter_no_cuenta_android_ni_ios(self):
        otro = self.temporal / "movil"
        write(otro / "pubspec.yaml", "name: huerta\ndependencies:\n  flutter:\n    sdk: flutter\n")
        write(otro / "android" / "app" / "build.gradle", "apply plugin: 'com.android.application'\nandroid {\n}\n")
        write(otro / "ios" / "Runner" / "AppDelegate.swift", "import UIKit\n")
        write(otro / "lib" / "inicio.dart", "class InicioScreen extends StatelessWidget {}\n")
        deteccion = diseno.detectar_proyecto(otro, otro / "design")
        self.assertEqual([s["stack"] for s in deteccion["stacks"]], ["flutter"])
        self.assertEqual(deteccion["plataformas"], ["android", "ios"])
        self.assertEqual([p["nombre"] for p in deteccion["pantallas"]], ["inicio"])

    def test_herramientas_solo_por_nombre(self):
        diseno.buscar_herramientas = lambda: collections.OrderedDict([
            ("navegador", "Chromium"), ("lighthouse", None), ("node", "node"), ("npx", "npx")])
        self.correr("detectar", "--proyecto", self.proyecto)
        texto = (self.carpeta / "proyecto.md").read_text(encoding="utf-8")
        self.assertIn("| navegador | ✔ Chromium | — |", texto)
        self.assertIn("| lighthouse | ✖ no encontrada |", texto)

    def test_versionar_no_en_un_repo(self):
        (self.proyecto / ".git").mkdir()
        self.etapa_0("autonomo")
        self.assertEqual((self.carpeta / ".gitignore").read_text(encoding="utf-8"), diseno.GITIGNORE)
        self.assertIn("no se versiona", (self.carpeta / "proyecto.md").read_text(encoding="utf-8"))
        self.correr("brief", "--versionar", "si", "--motivo", "El equipo quiere los tokens en el repo")
        self.assertFalse((self.carpeta / ".gitignore").exists())

    def test_fuera_de_git_no_crea_gitignore(self):
        self.etapa_0("autonomo")
        self.assertFalse((self.carpeta / ".gitignore").exists())


class BriefTest(Base):
    def test_supuestos_del_modo_autonomo(self):
        write(self.proyecto / "README.md", "# Feria\n\nUna feria en línea para comprar a productores del barrio.\n")
        self.correr("detectar", "--proyecto", self.proyecto)
        salida = self.correr("brief", "--modo", "autonomo", "--supuestos")
        self.assertEqual(len(salida.strip().splitlines()), 1)  # los que registran imprimen una línea
        b = self.datos()["brief"]
        self.assertEqual(b["tono"], "claro, confiable y sobrio; no debe parecer recargado ni genérico")
        self.assertEqual(b["presupuesto"], {"lcp": 2.5, "inp": 200, "cls": 0.1})
        self.assertEqual(b["accesibilidad"], "AA")
        self.assertEqual(b["aplicar"], "no")
        self.assertEqual(b["traducir"], ["css"])
        self.assertEqual(b["plataformas"], ["web"])
        self.assertEqual(b["pantallas"], ["inicio", "carrito"])
        self.assertEqual(b["herramientas"], {"navegador": "no", "lighthouse": "no"})
        self.assertIn("Una feria en línea", b["producto"])
        self.assertIn("#333333", b["restricciones"])
        texto = (self.carpeta / "proyecto.md").read_text(encoding="utf-8")
        self.assertIn("## Supuestos sin confirmar", texto)
        self.assertIn("- Tono = claro, confiable y sobrio; no debe parecer recargado ni genérico:", texto)
        self.correr("cerrar", "--sesion", "0")

    def test_lo_que_dice_el_dueno_no_es_supuesto(self):
        self.correr("detectar", "--proyecto", self.proyecto)
        self.correr("brief", "--modo", "autonomo", "--supuestos", "--tono",
                    "cálido, cercano y claro; no debe parecer frío")
        claves = {s["clave"] for s in self.datos()["supuestos"]}
        self.assertNotIn("tono", claves)
        self.assertIn("publico", claves)
        self.correr("brief", "--publico", "Vecinos del barrio")
        self.assertNotIn("publico", {s["clave"] for s in self.datos()["supuestos"]})

    def test_supuestos_solo_en_autonomo(self):
        self.correr("detectar", "--proyecto", self.proyecto)
        salida = self.correr("brief", "--modo", "guiado", "--supuestos", codigo=1)
        self.assertIn("--supuestos es del modo autónomo", salida)

    def test_cerrar_0_pide_el_brief_y_la_deteccion(self):
        self.correr("brief", "--producto", "Una feria del barrio")
        salida = self.correr("cerrar", "--sesion", "0", codigo=1)
        self.assertIn("correr `detectar`", salida)
        self.assertIn("el brief no tiene", salida)

    def test_motivo_despues_de_la_sesion_0(self):
        self.etapa_0("guiado")
        salida = self.correr("brief", "--tono", "sobrio", codigo=1)
        self.assertIn("--motivo", salida)
        self.correr("brief", "--tono", "sobrio y directo", "--motivo", "El dueño lo corrigió al ver el tablero")
        cambio = self.datos()["cambios_brief"][-1]
        self.assertEqual(cambio["campos"], ["tono"])
        self.assertIn("Cambios del brief", (self.carpeta / "proyecto.md").read_text(encoding="utf-8"))

    def test_validaciones(self):
        self.correr("detectar", "--proyecto", self.proyecto)
        self.assertIn("en segundos", self.correr("brief", "--presupuesto", "lcp=2500", codigo=1))
        self.assertIn("navegador=si|no", self.correr("brief", "--herramientas", "navegador=quizas", codigo=1))
        self.assertIn("--traducir", self.correr("brief", "--traducir", "xml", codigo=1))
        self.correr("brief", "--pantallas", "Inicio,Detalle del pedido", "--modelos", "alto=Opus 9,economico=otro")
        datos = self.datos()
        self.assertEqual(datos["brief"]["pantallas"], ["inicio", "detalle-del-pedido"])
        self.assertEqual(datos["modelos"], {"alto": "Opus 9", "economico": "otro"})


class FuenteTest(Base):
    def test_reglas(self):
        self.etapa_0()
        self.assertIn("vigente al", self.correr("fuente", "--sesion", "1", "--tipo", "oficial", "--url",
                                                "https://example.org/wcag", "--titulo", "WCAG", codigo=1))
        self.assertIn("3 líneas", self.correr("fuente", "--sesion", "1", "--tipo", "referencia", "--url",
                                              "https://example.org/x", "--titulo", "X", "--resumen", "a\nb\nc\nd",
                                              codigo=1))
        self.assertIn("No existe", self.correr("fuente", "--sesion", "1", "--tipo", "codigo", "--archivo",
                                               "app/no-existe.tsx", "--titulo", "Lectura", "--resumen",
                                               "Lo que dice este archivo", codigo=1))
        salida = self.correr("fuente", "--sesion", "1", "--tipo", "codigo", "--archivo", "app/carrito/page.tsx:1",
                             "--titulo", "Color del carrito", "--resumen", "El carrito usa #333333 para el texto")
        self.assertIn("S-1", salida)
        self.correr("fuente", "--sesion", "1", "--tipo", "oficial", "--url", "https://example.org/wcag", "--titulo",
                    "WCAG 2.2", "--fecha", "2024-12-12")
        self.assertIn("ya está registrada", self.correr("fuente", "--sesion", "1", "--tipo", "oficial", "--url",
                                                        "https://example.org/wcag", "--titulo", "WCAG", "--fecha",
                                                        "2024", codigo=1))
        self.correr("fuente", "--id", "S-2", "--resumen", "Contraste mínimo de 4.5 para el texto")
        codigo, salida, _ = ejecutar("listar", "fuentes", "--json", "--carpeta", self.carpeta)
        fuentes = json.loads(salida)
        self.assertEqual([f["id"] for f in fuentes], ["S-1", "S-2"])
        self.assertEqual(fuentes[1]["resumen"], "Contraste mínimo de 4.5 para el texto")


class RecorridoAutonomoTest(Base):
    def test_de_la_sesion_0_al_fin(self):
        antes = instantanea(self.proyecto, self.carpeta)
        paso = self.siguiente("sesion")  # sin registro: la sesión 0 con su texto autónomo
        self.assertEqual(paso["pasos"][0]["sesion"], "0")
        self.assertIn("texto_autonomo", paso["pasos"][0])
        self.assertTrue(paso["pasos"][0]["texto"].startswith("Usa hb-design: <pedido del usuario"))
        self.assertFalse(self.carpeta.exists())

        self.correr("detectar", "--proyecto", self.proyecto)
        paso = self.siguiente("sesion")
        self.assertEqual(paso["pasos"][0]["sesion"], "0")
        self.correr("brief", "--modo", "autonomo", "--supuestos", "--producto",
                    "Pedidos de verduras a productores del barrio", "--pantallas", "inicio,carrito")
        salida = self.correr("cerrar", "--sesion", "0")
        self.assertIn("· El orquestador sigue con `siguiente --json`.", salida)

        paso = self.siguiente("sesion")
        autor = paso["pasos"][0]
        self.assertEqual((autor["sesion"], autor["rol"], autor["nivel"]), ("1", "director-arte", "alto"))
        self.assertEqual(autor["subagente"], {"modelo": "opus", "esfuerzo": "high"})
        self.assertTrue(Path(autor["referencia"]).is_file())
        self.assertIn("no preguntes nada", autor["texto"])
        self.assertIn(str(ROOT / "skills" / "hb-design" / "references" / "fuentes.md"), autor["texto"])
        for clave in ("tipo", "quien", "requiere_persona", "motivo", "pasos", "en_paralelo", "modo", "orquestador",
                      "carpeta_skill", "carpeta", "proyecto", "estado", "reporte"):
            self.assertIn(clave, paso)
        self.assertEqual(paso["orquestador"]["modelo"], "Haiku 5.5")
        plantilla = (self.carpeta / "directions" / "1-direcciones.md").read_text(encoding="utf-8")
        self.assertIn("# 1 · Dirección visual · feria-barrio", plantilla)
        self.assertNotIn("{{nombre}}", plantilla)

        self.etapa_1()
        self.assertTrue((self.carpeta / "directions" / "tablero.html").is_file())
        paso = self.siguiente("juicio")
        juez = paso["pasos"][0]
        self.assertEqual((juez["rol"], juez["nivel"], juez["puerta"]), ("juez", "alto", 1))
        self.assertEqual([c["id"] for c in juez["rubrica"]], ["R1", "R2", "R3", "R4", "D1", "D2", "D3", "D4", "D5"])
        self.assertIn("listar juez --puerta 1", juez["texto"])
        codigo, salida, _ = ejecutar("listar", "juez", "--puerta", "1", "--carpeta", self.carpeta)
        self.assertIn("a · Mercado de mañana · pasa AA en claro y oscuro", salida)
        self.correr("juicio", "--puerta", "1", "--rubrica", RUBRICA_1, "--veredicto", "elegir", "--direccion", "a",
                    "--texto", TEXTO_JUEZ)
        paso = self.siguiente("decision")
        self.assertEqual(paso["quien"], "orquestador")
        self.assertIn("decidir --puerta 1 --juez", paso["pasos"][0]["comando"])
        self.correr("decidir", "--puerta", "1", "--juez")
        self.assertTrue((self.carpeta / "reporte.html").is_file())
        self.assertEqual(diseno.direccion_elegida(self.datos()), "a")

        paso = self.siguiente("sesion")
        self.assertEqual(paso["pasos"][0]["sesion"], "2")
        self.assertIn("La puerta 1 eligió la dirección a (decide el juez)", paso["pasos"][0]["texto"])
        self.assertTrue((self.carpeta / "tokens" / "2-tokens.md").is_file())
        self.etapa_2(aprobar=False)
        integracion = self.datos()["tareas"]["T-1"]
        self.assertTrue(integracion["integracion"])
        paso = self.siguiente("sesion")
        self.assertEqual([p["tipo"] for p in paso["pasos"]], ["revision"])
        self.assertEqual(paso["pasos"][0]["nivel"], "intermedio")
        self.correr("revision", "--sesion", "2", "--resultado", "aprobada")

        paso = self.siguiente("sesion")
        self.assertEqual(paso["pasos"][0]["sesion"], "3")
        self.assertTrue((self.carpeta / "screens" / "inicio.md").is_file())
        self.assertIn("# Pantalla · carrito", (self.carpeta / "screens" / "carrito.md").read_text(encoding="utf-8"))
        self.etapa_3(aprobar=False)
        self.assertIn("# Componente · boton-principal",
                      (self.carpeta / "components" / "boton-principal.md").read_text(encoding="utf-8"))
        self.siguiente("sesion")
        self.correr("revision", "--sesion", "3", "--resultado", "aprobada")

        paso = self.siguiente("tareas")  # sin --aplicar tareas: las hace el dueño
        self.assertEqual(paso["quien"], "usuario")
        self.assertEqual(paso["pasos"][0]["tareas"], ["T-1", "T-2", "T-3"])
        self.etapa_4()
        hecha = self.datos()["tareas"]["T-1"]["hecha"]["verificacion"]
        self.assertEqual(hecha["colores"], 0)

        paso = self.siguiente("sesion")
        self.assertEqual(paso["pasos"][0]["sesion"], "5")
        self.assertTrue((self.carpeta / "audit" / "screenshots").is_dir())
        self.etapa_5(cerrar=False)
        self.assertTrue((self.carpeta / "audit" / "screenshots" / "inicio-375-claro.png").is_file())
        self.correr("cerrar", "--sesion", "5")
        paso = self.siguiente("juicio")
        self.assertEqual(paso["pasos"][0]["puerta"], 2)
        codigo, salida, _ = ejecutar("listar", "juez", "--puerta", "2", "--json", "--carpeta", self.carpeta)
        contexto = json.loads(salida)
        self.assertEqual(len(contexto["capturas"]), 8)
        self.assertEqual(contexto["bloquean_seguir"]["hallazgos_graves"], [])
        self.correr("juicio", "--puerta", "2", "--rubrica", RUBRICA_2, "--veredicto", "seguir", "--texto",
                    "Lo implementado cumple los tokens, los estados y el contraste medido en los dos temas.")
        self.siguiente("decision")
        self.correr("decidir", "--puerta", "2", "--juez")
        paso = self.siguiente("fin")
        self.assertEqual(paso["estado_final"], "terminado")
        codigo, salida, _ = ejecutar("siguiente", "--carpeta", self.carpeta)
        self.assertIn("No queda ningún paso: el diseño está aplicado y auditado (reporte: %s)." % (
            self.carpeta / "reporte.html"), salida)
        estado = (self.carpeta / "estado.md").read_text(encoding="utf-8")
        self.assertIn("- Puerta 2 · Auditoría: seguir (decide el juez)", estado)

        despues = instantanea(self.proyecto, self.carpeta)
        cambiados = sorted(k for k in set(antes) | set(despues) if antes.get(k) != despues.get(k))
        # solo lo que escribió «hb-implement» (el test) en la etapa 4
        self.assertEqual(cambiados, [os.path.join("app", "carrito", "page.tsx"), os.path.join("app", "page.tsx"),
                                     os.path.join("app", "tokens.css")])


class GuiadoTest(Base):
    def test_la_puerta_la_decide_el_dueno(self):
        self.etapa_0("guiado")
        self.etapa_1()
        self.correr("juicio", "--puerta", "1", "--rubrica", RUBRICA_1, "--veredicto", "elegir", "--direccion", "a",
                    "--texto", TEXTO_JUEZ)
        paso = self.siguiente("puerta")
        self.assertEqual(paso["quien"], "usuario")
        self.assertTrue(paso["requiere_persona"])
        self.assertIn("decidir --puerta 1 --juez", paso["pasos"][0]["comando"])
        salida = self.correr("decidir", "--puerta", "1", "--elegir", "b", codigo=1)
        self.assertIn("--motivo", salida)
        salida = self.correr("decidir", "--puerta", "1", "--elegir", "b", "--motivo",
                             "Prefiero los bordes más rectos de la b")
        self.assertIn("elegir b (decide el dueño, contra el juez)", salida)
        self.assertIn("── Sesión 2 · Tokens", salida)  # en el guiado, el paso siguiente completo
        decision = self.datos()["decisiones"][-1]
        self.assertEqual((decision["direccion"], decision["por"], decision["contra_juez"]), ("b", "dueño", True))
        self.assertEqual(diseno.direccion_elegida(self.datos()), "b")
        reporte = (self.carpeta / "reporte.html").read_text(encoding="utf-8")
        self.assertIn("Prefiero los bordes más rectos de la b", reporte)
        self.assertIn("contra el juez", reporte)

    def test_el_autonomo_solo_aplica_al_juez(self):
        self.etapa_0("autonomo")
        self.etapa_1()
        self.correr("juicio", "--puerta", "1", "--rubrica", RUBRICA_1, "--veredicto", "elegir", "--direccion", "a",
                    "--texto", TEXTO_JUEZ)
        salida = self.correr("decidir", "--puerta", "1", "--elegir", "b", "--motivo", "Otra preferencia", codigo=1)
        self.assertIn("las decide el juez", salida)

    def test_pausar_y_reabrir(self):
        self.etapa_0("guiado")
        self.etapa_1()
        self.correr("juicio", "--puerta", "1", "--rubrica", RUBRICA_1.replace("D3=cumple", "D3=no"), "--veredicto",
                    "pausar", "--texto", "Falta saber qué colores de la marca actual no se pueden cambiar.")
        self.correr("decidir", "--puerta", "1", "--juez")
        paso = self.siguiente("fin")
        self.assertEqual(paso["estado_final"], "pausado")
        self.correr("decidir", "--puerta", "1", "--reabrir")
        self.siguiente("juicio")  # la pausa se retoma con un juicio nuevo


class RevisorTest(Base):
    def test_devuelta_dos_veces_queda_observada(self):
        self.etapa_0()
        self.etapa_1()
        self.puerta_1()
        self.etapa_2(aprobar=False)
        self.correr("revision", "--sesion", "2", "--resultado", "devuelta", "--observaciones",
                    "1) 2-tokens.md no dice cómo se elige el tema.")
        paso = self.siguiente("sesion")
        self.assertEqual(paso["pasos"][0]["sesion"], "2")
        self.assertIn("Corrección pedida por el revisor", paso["pasos"][0]["texto"])
        self.correr("cerrar", "--sesion", "2")
        self.assertEqual(sum(1 for t in self.datos()["tareas"].values() if t.get("integracion")), 1)
        paso = self.siguiente("sesion")
        revisor = paso["pasos"][0]["texto"]
        self.assertIn("segunda vuelta", revisor)
        self.assertIn("«1) 2-tokens.md no dice cómo se elige el tema.»", revisor)
        self.assertNotIn("ninguna marca copiada", revisor)  # la ronda 2 no repite la lista completa
        self.assertEqual(revisor.count(diseno.GUION), 1)  # el script, una sola vez
        salida = self.correr("revision", "--sesion", "2", "--resultado", "devuelta", "--observaciones",
                             "1) Sigue sin decir cómo se elige el tema.")
        self.assertIn("queda observada", salida)
        paso = self.siguiente("sesion")
        self.assertEqual(paso["pasos"][0]["sesion"], "3")  # observada cuenta como hecha
        datos = diseno.cargar(self.carpeta)
        problemas = diseno.validar_juicio(self.carpeta, datos, 2, diseno.leer_rubrica(RUBRICA_2, 2), "seguir",
                                          None, [])
        self.assertTrue(any("R4 «cumple» contradice" in p for p in problemas))
        problemas = diseno.validar_juicio(self.carpeta, datos, 2, diseno.leer_rubrica(
            RUBRICA_2.replace("R4=cumple", "R4=reservas"), 2), "seguir", None, [])
        self.assertFalse(any("R4" in p for p in problemas))

    def test_reabrir_una_sesion_aprobada(self):
        self.etapa_0()
        self.etapa_1()
        self.puerta_1()
        self.etapa_2()
        self.assertIn("15 caracteres", self.correr("reabrir", "--sesion", "2", "--motivo", "corto", codigo=1))
        self.correr("reabrir", "--sesion", "2", "--motivo", "color.text.muted del oscuro apunta al claro")
        paso = self.siguiente("sesion")
        self.assertEqual(paso["pasos"][0]["sesion"], "2")
        self.assertIn("Reabierta después de cerrada", paso["pasos"][0]["texto"])


class CerrarTest(Base):
    def test_cerrar_1_exige_direcciones_fuente_y_genera_el_tablero(self):
        self.etapa_0()
        self.direccion("a", "Mercado de mañana")
        salida = self.correr("cerrar", "--sesion", "1", codigo=1)
        self.assertIn("Hay 1 dirección", salida)
        self.assertIn("1-direcciones.md tiene", salida)
        self.assertIn("fuente de principios", salida)
        self.direccion("b", "Taller de barrio")
        rellenar(self.carpeta / "directions" / "1-direcciones.md")
        self.correr("fuente", "--sesion", "1", "--tipo", "principios", "--url", "https://example.org/p", "--titulo",
                    "Principios", "--vigencia", "vigente al 2026-12-01")
        self.assertFalse((self.carpeta / "directions" / "tablero.html").exists())
        self.correr("cerrar", "--sesion", "1")
        self.assertTrue((self.carpeta / "directions" / "tablero.html").is_file())

    def test_cerrar_3_exige_estados_tokens_y_tareas(self):
        self.etapa_0()
        self.etapa_1()
        self.puerta_1()
        self.etapa_2()
        rellenar(self.carpeta / "screens" / "inicio.md", {"Celular": "Lista (componente: tarjeta-producto)."})
        self.correr("estado")
        ruta = self.carpeta / "components" / "tarjeta-producto.md"
        rellenar(ruta, {"Tokens": "`color.primary.default` y `color.danger`"})
        texto = ruta.read_text(encoding="utf-8")
        texto = re.sub(r"### Error\n\n[^\n]*\n", "### Error\n\nNo aplica:\n", texto)
        ruta.write_text(texto, encoding="utf-8")
        salida = self.correr("cerrar", "--sesion", "3", codigo=1)
        self.assertIn("screens/carrito.md tiene", salida)
        self.assertIn("cita tokens que no existen: color.danger", salida)
        self.assertIn("«No aplica» del estado «Error» va con su motivo", salida)
        self.assertIn("ninguna tarea para la pantalla inicio", salida)

    def test_cerrar_3_celular_primero(self):
        self.etapa_0()
        self.etapa_1()
        self.puerta_1()
        self.etapa_2()
        ruta = self.carpeta / "screens" / "inicio.md"
        rellenar(ruta)
        texto = ruta.read_text(encoding="utf-8")
        celular = re.search(r"## Celular\n.*?(?=## )", texto, re.S).group(0)
        texto = texto.replace(celular, "").replace("## Estados", celular + "## Estados")
        ruta.write_text(texto, encoding="utf-8")
        self.assertIn("«Celular» va antes", self.correr("cerrar", "--sesion", "3", codigo=1))

    def test_la_4_no_se_cierra(self):
        self.etapa_0()
        self.assertIn("La sesión 4 no se cierra", self.correr("cerrar", "--sesion", "4", codigo=1))
        self.assertIn("antes va la puerta 1", self.correr("cerrar", "--sesion", "2", codigo=1))

    def test_cerrar_5_exige_la_auditoria(self):
        self.etapa_0()
        self.etapa_1()
        self.puerta_1()
        self.etapa_2()
        self.etapa_3()
        self.etapa_4()
        salida = self.correr("cerrar", "--sesion", "5", codigo=1)
        self.assertIn("heurísticas N1, N2", salida)
        self.assertIn("capturas de inicio: 375 px claro", salida)
        self.assertIn("ningún contraste medido en carrito, tema oscuro", salida)
        self.assertIn("las medidas de lcp, inp, cls", salida)
        self.assertIn("auditar --codigo", salida)
        self.correr("auditar", "--sin-herramienta", "navegador", "--motivo", "Sin navegador en esta máquina")
        self.assertNotIn("capturas de", self.correr("cerrar", "--sesion", "5", codigo=1))


class JuicioTest(Base):
    def test_validaciones_de_la_puerta_1(self):
        self.etapa_0()
        self.etapa_1()
        self.assertIn("20 caracteres", self.correr("juicio", "--puerta", "1", "--rubrica", RUBRICA_1, "--veredicto",
                                                   "elegir", "--direccion", "a", "--texto", "corto", codigo=1))
        self.assertIn("faltan: D5", self.correr("juicio", "--puerta", "1", "--rubrica", RUBRICA_1.replace(
            ",D5=cumple", ""), "--veredicto", "elegir", "--direccion", "a", "--texto", TEXTO_JUEZ, codigo=1))
        self.assertIn("no existe", self.correr("juicio", "--puerta", "1", "--rubrica", RUBRICA_1, "--veredicto",
                                               "elegir", "--direccion", "c", "--texto", TEXTO_JUEZ, codigo=1))
        self.assertIn("algún criterio que no es «cumple»", self.correr(
            "juicio", "--puerta", "1", "--rubrica", RUBRICA_1.replace("D4=reservas", "D4=cumple"), "--veredicto",
            "reciclar", "--sesion", "1", "--texto", TEXTO_JUEZ, codigo=1))
        self.assertIn("se recicla 1", self.correr("juicio", "--puerta", "1", "--rubrica", RUBRICA_1, "--veredicto",
                                                  "reciclar", "--sesion", "2", "--texto", TEXTO_JUEZ, codigo=1))
        self.assertIn("no espera un juicio", self.correr("juicio", "--puerta", "2", "--rubrica", RUBRICA_2,
                                                         "--veredicto", "seguir", "--texto", TEXTO_JUEZ, codigo=1))

    def test_elegir_pide_los_pares_aa(self):
        self.etapa_0()
        self.etapa_1()
        datos = json.loads((self.carpeta / "directions" / "b.json").read_text(encoding="utf-8"))
        datos["paleta"]["claro"]["texto-suave"] = "#bbbbbb"
        write(self.carpeta / "directions" / "b.json", json.dumps(datos))
        self.assertIn("no pasa todos sus pares AA", self.correr(
            "juicio", "--puerta", "1", "--rubrica", RUBRICA_1, "--veredicto", "elegir", "--direccion", "b", "--texto",
            TEXTO_JUEZ, codigo=1))

    def test_seguir_en_la_puerta_2(self):
        self.hasta_puerta_2()
        self.correr("hallazgo", "--heuristica", "N5", "--severidad", "3", "--pantalla", "carrito", "--texto",
                    "Quitar un producto no se puede deshacer", "--correccion", "Aviso con deshacer unos segundos")
        self.correr("auditar", "--contraste", "#9a9a9a,#ffffff", "--pantalla", "inicio", "--tema", "claro",
                    "--donde", "Texto secundario")
        salida = self.correr("juicio", "--puerta", "2", "--rubrica", RUBRICA_2, "--veredicto", "seguir", "--texto",
                             "Todo cumple según lo registrado en la auditoría.", codigo=1)
        self.assertIn("hallazgos de severidad 3 o 4 abiertos: A-2", salida)
        self.assertIn("contrastes medidos bajo el mínimo", salida)
        self.correr("hallazgo", "--id", "A-2", "--resuelto", "Aviso con deshacer agregado y verificado")
        self.correr("auditar", "--contraste", "#595959,#ffffff", "--pantalla", "inicio", "--tema", "claro",
                    "--donde", "Texto secundario")
        self.correr("juicio", "--puerta", "2", "--rubrica", RUBRICA_2, "--veredicto", "seguir", "--texto",
                    "Todo cumple según lo registrado en la auditoría.")

    def test_medida_sobre_el_presupuesto(self):
        self.hasta_puerta_2()
        self.correr("auditar", "--medida", "lcp=3.4", "--medida", "cls=0.02", "--origen", "manual", "--pantalla",
                    "inicio")
        salida = self.correr("juicio", "--puerta", "2", "--rubrica", RUBRICA_2, "--veredicto", "seguir", "--texto",
                             "Todo cumple según lo registrado en la auditoría.", codigo=1)
        self.assertIn("medidas sobre el presupuesto: LCP 3.4 s en inicio", salida)

    def test_reciclar_2_reabre_3_y_5(self):
        self.hasta_puerta_2()
        texto = "A1 con reservas: el texto suave del oscuro queda justo; la 2 debe subirle el contraste."
        self.correr("juicio", "--puerta", "2", "--rubrica", RUBRICA_2.replace("A1=cumple", "A1=reservas"),
                    "--veredicto", "reciclar", "--sesion", "2", "--texto", texto)
        salida = self.correr("decidir", "--puerta", "2", "--juez")
        self.assertIn("· Se reabren: 2, 3, 5", salida)
        datos = self.datos()
        for sesion in ("2", "3", "5"):
            self.assertFalse(datos["sesiones"][sesion].get("cerrada"), sesion)
        self.assertTrue(all(t.get("hecha") for t in datos["tareas"].values()))  # las hechas siguen hechas
        paso = self.siguiente("sesion")
        self.assertEqual([p["sesion"] for p in paso["pasos"]], ["2"])
        self.assertIn(texto, paso["pasos"][0]["texto"])
        self.correr("cerrar", "--sesion", "2")
        nueva = self.datos()["tareas"]["T-4"]
        self.assertTrue(nueva["integracion"])
        self.assertTrue(nueva["texto"].startswith("Vuelve a integrar"))
        self.correr("revision", "--sesion", "2", "--resultado", "aprobada")
        paso = self.siguiente("sesion")
        self.assertEqual(paso["pasos"][0]["sesion"], "3")
        self.assertIn("recicló la 2 y esta depende de ella", paso["pasos"][0]["texto"])
        datos = diseno.cargar(self.carpeta)
        problemas = diseno.validar_juicio(self.carpeta, datos, 2, diseno.leer_rubrica(RUBRICA_2.replace(
            "A1=cumple", "A1=reservas"), 2), "reciclar", None, ["2"])
        self.assertTrue(any("ya se recicló" in p for p in problemas), problemas)


class TareasTest(Base):
    def preparar(self, extra=()):
        self.etapa_0(extra=extra)
        self.etapa_1()
        self.puerta_1()
        self.etapa_2()
        self.etapa_3()

    def test_no_aplicada_no_bloquea_la_5(self):
        self.preparar()
        self.correr("tarea", "--hecha", "T-1", "--nota", "Tokens copiados al proyecto")
        self.correr("tarea", "--hecha", "T-2", "--nota", "Pantalla de inicio con sus estados")
        self.siguiente("tareas")
        salida = self.correr("tarea", "--no-aplicada", "T-3", "--nota", "Falta el servicio del carrito")
        self.assertIn("el orquestador no la vuelve a mandar", salida)
        paso = self.siguiente("sesion")
        self.assertEqual(paso["pasos"][0]["sesion"], "5")
        tareas = (self.carpeta / "tareas.md").read_text(encoding="utf-8")
        self.assertIn("## No aplicadas", tareas)
        self.assertIn("Falta el servicio del carrito", tareas)

    def test_hecha_verifica_con_el_escaneo(self):
        self.preparar()
        salida = self.correr("tarea", "--hecha", "T-3", "--nota", "Carrito con sus estados", "--archivos",
                             "app/carrito/page.tsx")
        self.assertIn("app/carrito/page.tsx:1  #333333", salida)
        self.assertIn("⚠ T-3 hecha y revisada con el escaneo: 1 color fijo", salida)
        self.assertIn("⚠ app/carrito/page.tsx no cambió desde que se creó T-3", salida)
        self.assertEqual(self.datos()["tareas"]["T-3"]["hecha"]["verificacion"]["colores"], 1)
        self.assertIn("ya está hecha", self.correr("tarea", "--hecha", "T-3", "--nota", "otra vez lo mismo",
                                                   codigo=1))
        self.assertIn("rutas relativas", self.correr("tarea", "--id", "T-2", "--archivos", "/tmp/x.tsx", codigo=1))
        self.correr("tarea", "--id", "T-2", "--texto", "Construir la pantalla de inicio con su estado vacío",
                    "--urgencia", "alta")
        self.assertEqual(self.datos()["tareas"]["T-2"]["urgencia"], "alta")

    def test_aplicar_tareas_las_manda_el_orquestador(self):
        self.preparar()
        self.correr("brief", "--aplicar", "tareas", "--motivo", "El dueño autorizó aplicar las tareas")
        paso = self.siguiente("implementacion")
        implementacion = paso["pasos"][0]
        self.assertEqual(implementacion["tarea"], "T-1")  # la integración de los tokens primero
        self.assertEqual(implementacion["nivel"], "intermedio")
        self.assertIn("Usa la skill hb-implement:", implementacion["texto"])
        self.assertNotIn("/hb-implement", implementacion["texto"])
        self.assertIn("tarea --hecha T-1", implementacion["texto"])
        self.correr("tarea", "--hecha", "T-1", "--nota", "Tokens copiados al proyecto")
        self.assertEqual(self.siguiente("implementacion")["pasos"][0]["tarea"], "T-2")

    def test_las_de_la_auditoria_no_bloquean_la_5(self):
        self.preparar()
        self.etapa_4()
        self.siguiente("sesion")
        self.correr("tarea", "--texto", "Quitar el color fijo del carrito y usar color.text.default", "--pantalla",
                    "carrito")
        self.assertEqual(self.datos()["tareas"]["T-4"]["sesion"], "5")
        paso = self.siguiente("sesion")
        self.assertEqual(paso["pasos"][0]["sesion"], "5")


class AuditoriaTest(Base):
    def test_registros_y_errores(self):
        self.etapa_0()
        self.assertIn("No existe la captura", self.correr("auditar", "--captura", "no.png", "--pantalla", "inicio",
                                                          "--ancho", "375", "--tema", "claro", codigo=1))
        write(self.carpeta / "audit" / "screenshots" / "texto.png", "no es una imagen")
        self.assertIn("no es una imagen", self.correr("auditar", "--captura", "audit/screenshots/texto.png",
                                                      "--pantalla", "inicio", "--ancho", "375", "--tema", "claro",
                                                      codigo=1))
        self.png(self.carpeta / "audit" / "screenshots" / "x.png")
        self.assertIn("no está en el brief", self.correr("auditar", "--captura", "audit/screenshots/x.png",
                                                         "--pantalla", "perfil", "--ancho", "375", "--tema",
                                                         "claro", codigo=1))
        self.assertIn("una sola cosa", self.correr("auditar", codigo=1))
        salida = self.correr("auditar", "--contraste", "#777777,#ffffff", "--pantalla", "inicio", "--tema",
                             "claro", "--donde", "Texto de ayuda")
        self.assertIn("✖ Contraste 4.47:1", salida)
        self.assertEqual(len(salida.strip().splitlines()), 1)
        salida = self.correr("auditar", "--contraste", "#777777,#ffffff", "--pantalla", "inicio", "--tema",
                             "claro", "--donde", "Borde del campo", "--minimo", "3")
        self.assertIn("✔", salida)
        salida = self.correr("auditar", "--medida", "lcp=2.1", "--medida", "tbt=150", "--origen", "lighthouse",
                             "--pantalla", "inicio")
        self.assertIn("LCP 2.1 s (≤ 2.5 s ✔), TBT 150 ms", salida)
        self.assertIn("en segundos", self.correr("auditar", "--medida", "lcp=2100", "--origen", "manual",
                                                 "--pantalla", "inicio", codigo=1))
        self.correr("auditar", "--contraste", "#595959,#ffffff", "--pantalla", "inicio", "--tema", "claro",
                    "--donde", "Texto de ayuda")
        contrastes = self.datos()["auditoria"]["contrastes"]
        self.assertEqual(len(contrastes), 2)  # el mismo lugar se reemplaza al medirlo otra vez
        self.assertTrue(all(c["pasa"] for c in contrastes))

    def test_hallazgos_y_heuristicas(self):
        self.etapa_0()
        self.assertIn("N1 a N10", self.correr("heuristica", "--n", "N11", "--estado", "cumple", "--nota", "nota x",
                                              codigo=1))
        self.assertIn("--correccion", self.correr("hallazgo", "--heuristica", "N4", "--severidad", "2",
                                                  "--pantalla", "inicio", "--texto", "Dos estilos de botón",
                                                  codigo=1))
        self.correr("hallazgo", "--heuristica", "N4", "--severidad", "0", "--pantalla", "todas", "--texto",
                    "Una observación menor sin impacto")
        codigo, salida, _ = ejecutar("listar", "hallazgos", "--carpeta", self.carpeta)
        self.assertIn("A-1 · N4 · severidad 0 · todas", salida)

    def test_codigo_sin_registro_no_crea_la_carpeta(self):
        codigo, salida, _ = ejecutar("auditar", "--codigo", "--proyecto", self.proyecto)
        self.assertEqual(codigo, 0)
        self.assertIn("app/carrito/page.tsx:1  #333333", salida)
        self.assertFalse(self.carpeta.exists())


class ReporteTest(Base):
    def test_ambos_temas_escapado_y_capturas(self):
        self.hasta_puerta_2()
        self.correr("brief", "--producto", "Feria <script>alert(1)</script> & más", "--motivo",
                    "Prueba de escapado en el reporte")
        salida = self.correr("reporte")
        self.assertIn("✔ Reporte:", salida)
        html = (self.carpeta / "reporte.html").read_text(encoding="utf-8")
        self.assertIn("prefers-color-scheme:dark", html)
        self.assertIn("color-scheme:light dark", html)
        self.assertNotIn("<script>", html)
        self.assertIn("Feria &lt;script&gt;alert(1)&lt;/script&gt; &amp; más", html)
        self.assertIn('src="audit/screenshots/inicio-375-claro.png"', html)
        self.assertIn("Tema claro", html)
        self.assertIn("Tema oscuro", html)
        self.assertIn("color.text.default", html)
        self.assertIn("Visibilidad del estado del sistema", html)
        self.assertIn("A-1", html)
        self.assertIn("Puerta 1 · Dirección", html)
        self.assertIn("Mercado de mañana", html)
        self.assertIn("Sin medidas (sin Lighthouse)", html)
        self.assertIn("Escaneo del código", html)
        self.assertIn('name="viewport"', html)

    def test_estado_y_listar(self):
        self.etapa_0()
        codigo, salida, _ = ejecutar("estado", "--carpeta", self.carpeta)
        self.assertEqual(codigo, 0)
        self.assertIn("- 1 · Dirección visual: abierta", salida)
        self.assertIn("Siguiente paso: sesión 1. (el texto de cada paso: `diseno.py siguiente`)", salida)
        codigo, salida, _ = ejecutar("listar", "supuestos", "--carpeta", self.carpeta)
        self.assertIn("tono = claro, confiable y sobrio; no debe parecer", salida)

    def test_error_en_json(self):
        write(self.carpeta / "diseno.json", "{roto")
        codigo, salida, errores = ejecutar("siguiente", "--json", "--carpeta", self.carpeta)
        self.assertEqual(codigo, 1)
        self.assertEqual(json.loads(salida)["tipo"], "error")
        self.assertIn("no es JSON válido", errores)


class SegundaRondaTest(Base):
    """Las correcciones de la prueba real (ronda 1, modo autónomo)."""

    def hasta_3(self, extra=()):
        self.etapa_0(extra=extra)
        self.etapa_1()
        self.puerta_1()
        self.etapa_2()
        self.etapa_3()

    # 1 · las tareas de la auditoría se aplican y la 5 vuelve una vez a reverificar
    def test_reverificacion_tras_las_tareas_de_la_auditoria(self):
        self.hasta_3(extra=("--aplicar", "tareas"))
        self.etapa_4()
        self.etapa_5(cerrar=False)
        self.correr("tarea", "--texto", "Quitar el color fijo del carrito y usar color.text.default", "--pantalla",
                    "carrito", "--archivos", "app/carrito/page.tsx")
        paso = self.siguiente("sesion")
        self.assertEqual([p["tipo"] for p in paso["pasos"]], ["sesion"])  # mientras audita, la tarea espera
        self.correr("cerrar", "--sesion", "5")
        paso = self.siguiente("implementacion")
        self.assertEqual(paso["pasos"][0]["tarea"], "T-4")
        self.assertIn("no espera un juicio", self.correr("juicio", "--puerta", "2", "--rubrica", RUBRICA_2,
                                                         "--veredicto", "seguir", "--texto", TEXTO_JUEZ, codigo=1))
        write(self.proyecto / "app" / "carrito" / "page.tsx", "export default function Carrito() {\n  return <main "
              "style={{color: 'var(--color-text-default)'}}>Carrito</main>;\n}\n")
        self.correr("tarea", "--hecha", "T-4", "--nota", "Color del carrito desde los tokens")
        paso = self.siguiente("sesion")
        texto = paso["pasos"][0]["texto"]
        self.assertEqual(paso["pasos"][0]["sesion"], "5")
        self.assertIn("Reverificación (la 5 vuelve una sola vez): se aplicaron T-4", texto)
        self.assertIn("archivos: app/carrito/page.tsx", texto)
        self.assertIn("auditar --codigo`", texto)  # el escaneo completo: es la cifra que ve el juez
        self.assertNotIn("auditar --codigo --archivos", texto)
        self.assertIn("ids", self.datos()["sesiones"]["5"]["usos_compartidos"])  # se calcula una vez
        self.assertIn("hallazgo --id A-… --resuelto", texto)
        self.assertIn("abierta para reverificar T-4", (self.carpeta / "estado.md").read_text(encoding="utf-8"))
        salida = self.correr("cerrar", "--sesion", "5")
        self.assertIn("(reverificada: T-4)", salida)
        self.assertTrue(self.datos()["tareas"]["T-4"]["reverificada"])
        self.siguiente("juicio")
        # una sola vez: una tarea nueva de la auditoría se aplica, pero la 5 no vuelve
        self.correr("tarea", "--texto", "Separar el total del botón con space.4 en el carrito", "--pantalla",
                    "carrito")
        self.siguiente("implementacion")
        self.correr("tarea", "--hecha", "T-5", "--nota", "Total separado del botón")
        self.siguiente("juicio")

    def test_sin_aplicar_las_hace_el_duenio_antes_del_juez(self):
        self.hasta_3()
        self.etapa_4()
        self.etapa_5(cerrar=False)
        self.correr("tarea", "--texto", "Quitar el color fijo del carrito y usar color.text.default", "--pantalla",
                    "carrito")
        self.correr("cerrar", "--sesion", "5")
        paso = self.siguiente("tareas")
        self.assertEqual((paso["quien"], paso["pasos"][0]["tareas"]), ("usuario", ["T-4"]))
        self.correr("tarea", "--no-aplicada", "T-4", "--nota", "El dueño lo deja para la próxima versión")
        self.siguiente("juicio")  # sin tareas hechas no hay nada que reverificar

    # 2 · un solo conteo, y cada exclusión con su motivo
    def test_escaneo_compartido_y_exclusiones(self):
        self.hasta_3()
        self.etapa_4()
        archivos = "app/tokens.css,app/page.tsx,app/carrito/page.tsx"
        codigo, salida, _ = ejecutar("auditar", "--codigo", "--archivos", archivos, "--carpeta", self.carpeta)
        self.assertEqual(codigo, 0)
        self.assertIn("· app/tokens.css: generado por hb-design (la traducción de los tokens), excluido", salida)
        self.assertIn("Archivos revisados: 2 · colores fijos: 0 · referencias a tokens: 2", salida)
        self.correr("tarea", "--texto", "Revisar los colores de las dos pantallas", "--pantalla", "inicio")
        salida = self.correr("tarea", "--hecha", "T-4", "--nota", "Revisadas las dos pantallas", "--archivos", archivos)
        self.assertIn("· app/tokens.css: generado por hb-design (la traducción de los tokens), excluido", salida)
        self.assertIn("Archivos revisados: 2 · colores fijos: 0 · referencias a tokens: 2", salida)
        self.assertEqual(self.datos()["auditoria"]["codigo_parcial"]["archivos"], 2)  # con --archivos, aparte

    # 8 · la carpeta de reportes no se escanea, y se dice
    def test_sin_la_carpeta_de_reportes(self):
        write(self.proyecto / "reports" / "informe.html", "<p style=\"color:#ff0000\">x</p>\n")
        codigo, salida, _ = ejecutar("auditar", "--codigo", "--proyecto", self.proyecto)
        self.assertIn("· reports/: carpeta de reportes de hb-implement, excluido", salida)
        self.assertNotIn("#ff0000", salida)
        write(self.proyecto / "AGENTS.md", "# Feria\n\n## Arquitectura\n\n- Carpeta de reportes: `docs/informes`\n")
        write(self.proyecto / "docs" / "informes" / "a.html", "<p style=\"color:#00ff00\">x</p>\n")
        codigo, salida, _ = ejecutar("auditar", "--codigo", "--proyecto", self.proyecto)
        self.assertIn("· docs/informes/: carpeta de reportes de hb-implement, excluido", salida)
        self.assertNotIn("#00ff00", salida)
        self.assertIn("#ff0000", salida)  # reports/ ya no es la de reportes: se escanea

    # 3 · el supuesto de herramientas sale de la detección; lo explícito manda
    def test_herramientas_de_la_deteccion(self):
        self.assertIn("Corre `detectar` antes", self.correr("brief", "--modo", "autonomo", "--supuestos", codigo=1))
        diseno.buscar_herramientas = lambda: collections.OrderedDict([
            ("navegador", None), ("lighthouse", None), ("node", "node"), ("npx", "npx")])
        self.correr("detectar", "--proyecto", self.proyecto)
        self.correr("brief", "--modo", "autonomo", "--supuestos")
        self.assertEqual(self.datos()["brief"]["herramientas"], {"navegador": "no", "lighthouse": "no"})
        otro = self.temporal / "otra"
        self.carpeta = otro
        self.correr("detectar", "--proyecto", self.proyecto)
        self.correr("brief", "--modo", "autonomo", "--supuestos", "--herramientas", "navegador=si")
        datos = self.datos()
        self.assertEqual(datos["brief"]["herramientas"], {"navegador": "si", "lighthouse": "no"})
        supuesto = [x for x in datos["supuestos"] if x["clave"] == "herramientas"][0]
        self.assertEqual(supuesto["valor"], "lighthouse=no")
        self.assertIn("lighthouse: no encontrada", supuesto["motivo"])

    # 4 · las sesiones 2 y 3 registran o citan sus fuentes
    def test_fuentes_de_la_2_y_la_3(self):
        self.etapa_0()
        self.etapa_1()
        self.puerta_1()
        texto = self.siguiente("sesion")["pasos"][0]["texto"]
        self.assertIn("fuente --sesion 2", texto)
        self.correr("tokens", "--semilla")
        self.correr("tokens", "--traducir", "css")
        rellenar(self.carpeta / "tokens" / "2-tokens.md")
        self.assertIn("ninguna fuente de esta sesión", self.correr("cerrar", "--sesion", "2", codigo=1))
        ruta = self.carpeta / "tokens" / "2-tokens.md"
        ruta.write_text(ruta.read_text(encoding="utf-8") + "\nLos estados siguen S-1.\n", encoding="utf-8")
        self.correr("cerrar", "--sesion", "2")
        codigo, salida, _ = ejecutar("listar", "fuentes", "--sesion", "2", "--carpeta", self.carpeta)
        self.assertIn("S-1 · sesión 1 · citada en la 2 · principios", salida)
        codigo, salida, _ = ejecutar("listar", "fuentes", "--sesion", "2", "--json", "--carpeta", self.carpeta)
        self.assertTrue(json.loads(salida)[0]["citada"])
        self.correr("revision", "--sesion", "2", "--resultado", "aprobada")
        self.assertIn("fuente --sesion 3", self.siguiente("sesion")["pasos"][0]["texto"])

    # 5 · lo que cambia el diseño después de cerrar avisa en tarea --hecha; --unidad rem
    def test_cambios_en_el_diseno_despues_de_cerrar(self):
        self.hasta_3()
        base = self.carpeta / "tokens" / "base.tokens.json"
        base.write_text(base.read_text(encoding="utf-8"), encoding="utf-8")
        futuro = diseno.time.time() + 5
        os.utime(str(base), (futuro, futuro))
        salida = self.correr("tarea", "--hecha", "T-1", "--nota", "Tokens copiados en el proyecto")
        self.assertIn("⚠ tokens/base.tokens.json cambió después de cerrar la sesión 2", salida)
        self.assertIn("decide el juez (reciclar la 2)", salida)
        self.assertNotIn("reabrir", salida)
        self.assertIn("hallazgo --sesion-afectada 2|3", diseno.INSTRUCCIONES["5"])
        self.assertNotIn("reabrir --sesion", diseno.INSTRUCCIONES["5"])

    def test_semilla_en_rem(self):
        self.etapa_0()
        self.etapa_1()
        self.puerta_1()
        self.correr("tokens", "--semilla", "--unidad", "rem")
        base = json.loads((self.carpeta / "tokens" / "base.tokens.json").read_text(encoding="utf-8"))
        self.assertEqual(base["font"]["size"]["md"]["$value"], {"value": 1, "unit": "rem"})
        self.assertEqual(base["space"]["4"]["$value"], {"value": 1, "unit": "rem"})
        self.assertEqual(base["border"]["width"]["default"]["$value"], {"value": 1, "unit": "px"})
        self.correr("tokens")
        self.assertIn("--unidad va con --semilla", self.correr("tokens", "--unidad", "rem", codigo=1))

    # 6 · las notas de una revisión aprobada pasan a la sesión siguiente
    def test_notas_del_revisor_pasan_a_la_siguiente(self):
        self.etapa_0()
        self.etapa_1()
        self.puerta_1()
        self.etapa_2(aprobar=False)
        self.correr("revision", "--sesion", "2", "--resultado", "aprobada", "--observaciones",
                    "1) Falta decir qué token usa el borde de los campos.")
        texto = self.siguiente("sesion")["pasos"][0]["texto"]
        self.assertIn("Notas del revisor de la 2 (aprobada con notas): 1) Falta decir qué token usa el borde", texto)
        self.assertIn("las que piden cambiar tokens/ o 2-tokens.md no las edites: pasan al juez (R4)", texto)

    # 7 · heurística que no aplica
    def test_heuristica_no_aplica(self):
        self.etapa_0()
        self.assertIn("por qué no aplica", self.correr("heuristica", "--n", "N7", "--estado", "no-aplica", "--nota",
                                                       "corto", codigo=1))
        salida = self.correr("heuristica", "--n", "N7", "--estado", "no-aplica", "--nota",
                             "No hay usuarios expertos ni atajos que ofrecer en una compra única")
        self.assertIn("N7", salida)
        self.assertEqual(self.datos()["heuristicas"]["N7"]["estado"], "no-aplica")

    # 9 · contraste de cada par, --json y la lista plana de tokens
    def test_pares_json_y_lista_plana(self):
        self.etapa_0()
        self.etapa_1()
        codigo, salida, _ = ejecutar("direcciones", "--detalle", "--carpeta", self.carpeta)
        self.assertIn("✔ a · claro · texto sobre fondo:", salida)
        self.assertIn("✔ b · oscuro · texto sobre fondo:", salida)
        codigo, salida, _ = ejecutar("direcciones", "--json", "--carpeta", self.carpeta)
        direcciones = json.loads(salida)["direcciones"]
        self.assertEqual([d["id"] for d in direcciones], ["a", "b"])
        self.assertTrue(direcciones[0]["pasa_aa"])
        juez = self.siguiente("juicio")["pasos"][0]["texto"]
        self.assertIn("para D1 abre también directions/*.json", juez)
        self.assertIn("listar juez --puerta 1", juez)
        self.assertIn("el tablero (directions/tablero.html) es opcional", juez)
        self.puerta_1()
        self.correr("tokens", "--semilla")
        codigo, salida, _ = ejecutar("tokens", "--carpeta", self.carpeta)
        self.assertIn("light: 10 de 10 pares pasan", salida)
        self.assertNotIn("sobre color.background.default:", salida)
        codigo, salida, _ = ejecutar("tokens", "--detalle", "--carpeta", self.carpeta)
        self.assertIn("✔ light · color.text.default sobre color.background.default:", salida)
        self.assertIn("✔ dark · color.text.default sobre color.background.default:", salida)
        codigo, salida, _ = ejecutar("tokens", "--json", "--carpeta", self.carpeta)
        validacion = json.loads(salida)
        self.assertEqual(validacion["errores"], [])
        self.assertEqual(validacion["tokens"]["light"]["color.text.default"], "#1d1f1a")
        codigo, salida, _ = ejecutar("listar", "tokens", "--tema", "oscuro", "--carpeta", self.carpeta)
        self.assertIn("color.text.default=#eef0ea", salida.splitlines())
        self.assertIn("font.size.md=16px", salida.splitlines())
        codigo, salida, _ = ejecutar("listar", "tokens", "--carpeta", self.carpeta)
        self.assertIn("color.text.default=#1d1f1a · oscuro: #eef0ea", salida.splitlines())

    # 13 · tareas del dueño y textos sin la ruta repetida
    def test_tareas_del_duenio_no_bloquean(self):
        self.hasta_3(extra=("--aplicar", "tareas"))
        salida = self.correr("tarea", "--texto", "Fotos reales de los productores para la pantalla de inicio",
                             "--pantalla", "inicio", "--duenio")
        self.assertIn("para el dueño (no va a hb-implement ni bloquea)", salida)
        enviadas = []
        for _ in range(3):
            paso = self.siguiente("implementacion")
            enviadas.append(paso["pasos"][0]["tarea"])
            self.correr("tarea", "--hecha", paso["pasos"][0]["tarea"], "--nota", "Hecha por hb-implement")
        self.assertEqual(enviadas, ["T-1", "T-2", "T-3"])
        paso = self.siguiente("sesion")
        self.assertEqual(paso["pasos"][0]["sesion"], "5")
        self.assertEqual(paso["pasos"][0]["texto"].count(diseno.GUION), 1)
        self.assertIn("## Para el dueño", (self.carpeta / "tareas.md").read_text(encoding="utf-8"))
        self.etapa_5()
        self.correr("juicio", "--puerta", "2", "--rubrica", RUBRICA_2, "--veredicto", "seguir", "--texto",
                    "Lo implementado cumple los tokens, los estados y el contraste medido en los dos temas.")
        self.correr("decidir", "--puerta", "2", "--juez")
        codigo, salida, _ = ejecutar("siguiente", "--carpeta", self.carpeta)
        self.assertIn("Quedan para el dueño (no bloquean): T-4", salida)

    def test_listar_juez_sin_devoluciones_resueltas(self):
        self.hasta_3()
        datos = diseno.cargar(self.carpeta)
        datos["sesiones"]["2"]["revision"]["rondas"].insert(0, {"fecha": "2026-12-01T10:00", "resultado": "devuelta",
                                                                "observaciones": "1) Algo ya corregido"})
        contexto = diseno.contexto_juez(self.carpeta, datos, 2)
        self.assertEqual(contexto["revisiones"]["2"]["rondas"], [])

    # 11 · el tono se completa y las pantallas se comparan con las detectadas
    def test_tono_completo_y_correspondencia(self):
        self.correr("detectar", "--proyecto", self.proyecto)
        self.correr("brief", "--modo", "autonomo", "--supuestos", "--tono", "cálido y cercano", "--pantallas",
                    "inicio,perfil")
        datos = self.datos()
        self.assertEqual(datos["brief"]["tono"], "cálido y cercano, claro; no debe parecer recargado ni genérico")
        self.assertIn("tono", {x["clave"] for x in datos["supuestos"]})
        texto = (self.carpeta / "proyecto.md").read_text(encoding="utf-8")
        self.assertIn("- inicio → inicio (`app/page.tsx`)", texto)
        self.assertIn("- perfil → sin correspondencia", texto)


class TerceraRondaTest(Base):
    """Las correcciones de la prueba real (ronda 2)."""

    # 1 · notas del revisor de la 3 en cada tarea y en la 5; los avisos de cambios quedan para el juez
    def test_notas_de_la_3_y_avisos_para_el_juez(self):
        self.etapa_0(extra=("--aplicar", "tareas"))
        self.etapa_1()
        self.puerta_1()
        self.etapa_2()
        self.etapa_3(aprobar=False)
        self.correr("revision", "--sesion", "3", "--resultado", "aprobada", "--observaciones",
                    "1) El botón principal debería llamarse acción principal.")
        texto = self.siguiente("implementacion")["pasos"][0]["texto"]
        self.assertNotIn("El botón principal debería", texto)  # la integración de los tokens no las recibe
        base = self.carpeta / "tokens" / "base.tokens.json"
        futuro = diseno.time.time() + 5
        os.utime(str(base), (futuro, futuro))
        self.correr("tarea", "--hecha", "T-1", "--nota", "Tokens copiados en el proyecto")
        paso = self.siguiente("implementacion")
        self.assertIn("el revisor de la 3 aprobó la especificación con estas notas: 1) El botón principal debería "
                      "llamarse acción principal.", paso["pasos"][0]["texto"])
        self.assertEqual([(a["sesion"], a["archivo"], a["tarea"]) for a in paso["avisos"]],
                         [("2", "tokens/base.tokens.json", "T-1")])
        self.assertIn("hallazgo --sesion-afectada 2", paso["avisos"][0]["comando"])
        self.correr("tarea", "--hecha", "T-2", "--nota", "Pantalla de inicio")
        self.correr("tarea", "--hecha", "T-3", "--nota", "Pantalla del carrito")
        self.assertEqual(len(self.datos()["avisos"]), 1)  # el mismo archivo no se repite
        texto = self.siguiente("sesion")["pasos"][0]["texto"]
        self.assertIn("Compruébalas en lo implementado. Si alguna pide cambiar components/ o screens/, no los edites",
                      texto)
        self.assertIn("tokens/base.tokens.json cambió después de cerrar la sesión 2 (al hacer T-1)", texto)
        self.etapa_5()
        codigo, salida, _ = ejecutar("listar", "juez", "--puerta", "2", "--carpeta", self.carpeta)
        self.assertIn("⚠ tokens/base.tokens.json cambió después de cerrar la sesión 2", salida)

    # 2 · emparejar pantallas por <title>, id y h1
    def test_correspondencia_por_titulo_id_y_h1(self):
        write(self.proyecto / "app" / "pedidos" / "page.tsx", "export default function P() {\n  return <main "
              "id=\"historial\"><h1>Mis compras</h1></main>;\n}\n")
        write(self.proyecto / "public" / "faq.html", "<html><head><title>Preguntas frecuentes</title></head></html>\n")
        self.correr("detectar", "--proyecto", self.proyecto)
        self.correr("brief", "--pantallas", "compras,historial,preguntas-frecuentes,perfil")
        texto = (self.carpeta / "proyecto.md").read_text(encoding="utf-8")
        self.assertIn("- compras → pedidos (`app/pedidos/page.tsx`) · por el h1 «Mis compras»", texto)
        self.assertIn("- historial → pedidos (`app/pedidos/page.tsx`) · por el id «historial»", texto)
        self.assertIn("- preguntas-frecuentes → faq (`public/faq.html`) · por el <title> «Preguntas frecuentes»",
                      texto)
        self.assertIn("- perfil → sin correspondencia", texto)

    # 3 · el nombre de un componente es un slug; las plantillas intactas que nadie cita se borran al cerrar la 3
    def test_nombres_de_componente_y_plantillas_sobrantes(self):
        self.etapa_0()
        self.etapa_1()
        self.puerta_1()
        self.etapa_2()
        write(self.carpeta / "screens" / "x.md", "Lista (componente: Botón principal del carrito) y "
              "(componente: `tarjeta-producto` con su foto).\n")
        self.assertEqual(list(diseno.componentes_nombrados(self.carpeta)), ["boton", "tarjeta-producto"])
        (self.carpeta / "screens" / "x.md").unlink()
        write(self.carpeta / "components" / "sobrante.md", diseno.plantilla("componente.md", {"nombre": "sobrante"}))
        self.etapa_3(aprobar=False)
        self.assertFalse((self.carpeta / "components" / "sobrante.md").exists())
        self.assertFalse((self.carpeta / "components" / "boton.md").exists())

    def test_cerrar_3_dice_que_borro(self):
        self.etapa_0()
        self.etapa_1()
        self.puerta_1()
        self.etapa_2()
        write(self.carpeta / "components" / "sobrante.md", diseno.plantilla("componente.md", {"nombre": "sobrante"}))
        for pantalla in ("inicio", "carrito"):
            rellenar(self.carpeta / "screens" / ("%s.md" % pantalla), {
                "Celular": "La acción principal (componente: `boton-principal`), con S-1."})
        self.correr("estado")
        rellenar(self.carpeta / "components" / "boton-principal.md", {
            "Tokens": "`color.primary.default` y `color.primary.on`.",
            "Vacío": "No aplica: un botón no tiene contenido propio que pueda faltar."})
        for pantalla in ("inicio", "carrito"):
            self.correr("tarea", "--texto", "Construir la pantalla %s con sus estados" % pantalla, "--pantalla",
                        pantalla)
        salida = self.correr("cerrar", "--sesion", "3")
        self.assertIn("· Borrada components/sobrante.md: plantilla sin completar que ninguna pantalla cita", salida)

    # 4 · la semilla trae color.accent.on
    def test_semilla_con_texto_sobre_el_acento(self):
        self.etapa_0()
        self.etapa_1()
        self.puerta_1()
        self.correr("tokens", "--semilla")
        _, _, resueltos = diseno.validar_tokens(self.carpeta, self.datos())
        self.assertEqual(resueltos["light"]["color.accent.on"]["valor"]["hex"], "#ffffff")  # acento oscuro
        self.assertEqual(resueltos["dark"]["color.accent.on"]["valor"]["hex"], "#000000")  # acento claro

    # 5 · medida con una traza del navegador
    def test_medida_de_traza(self):
        self.etapa_0()
        salida = self.correr("auditar", "--medida", "lcp=1.8", "--origen", "traza", "--pantalla", "inicio")
        self.assertIn("✔ Medidas · inicio · traza: LCP 1.8 s (≤ 2.5 s ✔)", salida)

    # 6 · la sesión 0 sin registro trae el script y la ruta de la skill
    def test_sesion_0_sin_registro(self):
        paso = self.siguiente("sesion")["pasos"][0]
        for texto in (paso["texto"], paso["texto_autonomo"]):
            self.assertIn("Script: `python3 -I %s --carpeta" % diseno.GUION, texto)
            self.assertIn(str(diseno.CARPETA_SKILL / "SKILL.md"), texto)
            self.assertIn("Escribe cada comando completo: en zsh", texto)
            self.assertIn("No leas estado.md", texto)

    # 10 · brief con faltantes dice el comando siguiente
    def test_brief_dice_el_siguiente(self):
        self.correr("detectar", "--proyecto", self.proyecto)
        salida = self.correr("brief", "--modo", "autonomo", "--producto", "Una feria del barrio")
        self.assertIn("siguiente: `cd ", salida)
        self.assertIn("brief --modo autonomo --supuestos", salida)
        self.carpeta = self.temporal / "guiada"
        self.correr("detectar", "--proyecto", self.proyecto)
        salida = self.correr("brief", "--modo", "guiado", "--producto", "Una feria del barrio")
        self.assertIn("siguiente: pregunta al dueño", salida)

    # 11 · el alcance del escaneo y la cifra de referencia para el juez
    def test_alcance_del_escaneo(self):
        self.hasta_puerta_2()
        codigo, salida, _ = ejecutar("auditar", "--codigo", "--carpeta", self.carpeta)
        self.assertIn("Alcance: todo el proyecto", salida)
        codigo, salida, _ = ejecutar("auditar", "--codigo", "--archivos", "app/page.tsx", "--carpeta", self.carpeta)
        self.assertIn("Alcance: 1 archivo dado", salida)
        codigo, salida, _ = ejecutar("listar", "juez", "--puerta", "2", "--carpeta", self.carpeta)
        self.assertIn("Escaneo del código: todo el proyecto · ", salida)  # la parcial no la pisa
        self.assertIn("Último escaneo parcial (1 archivo dado, ", salida)


class CuartaRondaTest(Base):
    def hasta_3(self, extra=()):
        self.etapa_0(extra=extra)
        self.etapa_1()
        self.puerta_1()
        self.etapa_2()
        self.etapa_3()

    # 1 · lo que cambia la especificación es un hallazgo; la 4 y la 5 no reabren
    def test_hallazgo_de_especificacion(self):
        self.hasta_puerta_2()
        self.assertIn("--heuristica N1 a N10 o", self.correr(
            "hallazgo", "--severidad", "2", "--pantalla", "carrito", "--texto", "Falta un token de borde",
            "--correccion", "Agregar color.border.input", codigo=1))
        salida = self.correr("hallazgo", "--sesion-afectada", "2", "--severidad", "2", "--pantalla", "todas",
                             "--texto", "Falta un token para el borde de los campos", "--correccion",
                             "Agregar color.border.input en la sesión 2")
        self.assertIn("especificación", salida)
        self.assertIn("decide el juez (reciclar la 2)", salida)
        hallazgo = self.datos()["hallazgos"]["A-2"]
        self.assertIsNone(hallazgo["heuristica"])
        self.assertEqual(hallazgo["sesion_afectada"], "2")
        codigo, salida, _ = ejecutar("listar", "juez", "--puerta", "2", "--carpeta", self.carpeta)
        self.assertIn("A-2 · especificación · afecta a la sesión 2", salida)
        for sesion in ("4", "5"):
            self.assertNotIn("reabrir --sesion", diseno.INSTRUCCIONES.get(sesion, ""))
        self.assertNotIn("corrígela", diseno.INSTRUCCIONES["5"])

    # 3 · el orden de aplicar y las tareas sin solapes
    def test_orden_de_aplicacion(self):
        tareas = [{"id": "T-4", "pantalla": "inicio", "urgencia": "alta"},
                  {"id": "T-3", "urgencia": "baja"},
                  {"id": "T-2", "pantalla": "carrito", "urgencia": "media"},
                  {"id": "T-1", "integracion": True, "urgencia": "media"}]
        self.assertEqual([t["id"] for t in sorted(tareas, key=diseno.clave_aplicacion)], ["T-1", "T-3", "T-4", "T-2"])
        self.etapa_0()
        self.etapa_1()
        self.puerta_1()
        self.etapa_2()
        self.etapa_3(aprobar=False)
        texto = self.siguiente("sesion")["pasos"][0]["texto"]
        self.assertIn("no se solapen", texto)
        self.assertIn("diseño objetivo, no el código actual", texto)
        self.assertIn("no se reimplementa", diseno.INSTRUCCIONES["3"])

    # 8 · brief sin --modo ofrece las dos vías
    def test_brief_sin_modo(self):
        self.correr("detectar", "--proyecto", self.proyecto)
        salida = self.correr("brief", "--producto", "Una feria del barrio")
        self.assertIn("brief --modo guiado --", salida)
        self.assertIn("brief --modo autonomo --supuestos", salida)

    # 9 · temas en inglés y un solo redondeo
    def test_temas_y_redondeo(self):
        self.etapa_0()
        self.etapa_1()
        self.puerta_1()
        self.correr("tokens", "--semilla")
        _, oscuro, _ = ejecutar("listar", "tokens", "--tema", "oscuro", "--carpeta", self.carpeta)
        _, dark, _ = ejecutar("listar", "tokens", "--tema", "dark", "--carpeta", self.carpeta)
        self.assertEqual(oscuro, dark)
        self.assertEqual(diseno.cifra(4.4999), "4.49")
        _, salida, _ = ejecutar("tokens", "--json", "--carpeta", self.carpeta)
        for par in json.loads(salida)["pares"]:
            self.assertEqual("%.2f" % par["relacion"], diseno.cifra(par["relacion"]))

    # 10 · la línea de una fuente de código
    def test_fuente_con_linea(self):
        self.correr("detectar", "--proyecto", self.proyecto)
        self.correr("brief", "--modo", "autonomo", "--supuestos")
        self.correr("fuente", "--sesion", "1", "--tipo", "codigo", "--archivo", "app/carrito/page.tsx", "--linea",
                    "1", "--titulo", "Color del carrito", "--resumen", "El carrito usa un color fijo")
        self.assertEqual(self.datos()["fuentes"]["S-1"]["archivo"], "app/carrito/page.tsx:1")
        self.assertIn("--linea va con --tipo codigo", self.correr(
            "fuente", "--sesion", "1", "--tipo", "oficial", "--url", "https://example.org/a", "--titulo", "A",
            "--fecha", "2024", "--linea", "3", codigo=1))

    # 11 · un hallazgo cuya corrección decide el dueño sale de los abiertos
    def test_hallazgo_para_el_duenio(self):
        self.hasta_puerta_2()
        self.assertIn("va con --id", self.correr("hallazgo", "--heuristica", "N4", "--severidad", "1", "--pantalla",
                                                 "inicio", "--texto", "Los íconos no tienen texto",
                                                 "--correccion", "Sumar texto", "--para-duenio",
                                                 "Lo decide la marca", codigo=1))
        self.correr("hallazgo", "--id", "A-1", "--para-duenio", "Cambiar la distancia es una decisión de marca")
        self.assertIn("hallazgos abiertos: 0", self.correr("estado"))
        self.correr("reporte")
        self.assertIn("para el dueño: Cambiar la distancia", (self.carpeta / "reporte.html").read_text(
            encoding="utf-8"))
        datos = self.datos()
        self.assertEqual([h["id"] for h in diseno.hallazgos_del_duenio(datos)], ["A-1"])
        self.assertFalse(diseno.hallazgo_abierto(datos["hallazgos"]["A-1"]))

    # 12 · salidas cortas
    def test_salidas_cortas(self):
        self.etapa_0()
        self.etapa_1()
        _, salida, _ = ejecutar("direcciones", "--carpeta", self.carpeta)
        self.assertIn("claro 10/10 AA", salida)
        self.assertNotIn("texto sobre fondo", salida)
        errores = io.StringIO()
        with contextlib.redirect_stderr(errores), self.assertRaises(SystemExit) as salida_:
            diseno.main(["tokens", "--no-existe"])
        self.assertEqual(salida_.exception.code, 2)
        self.assertEqual(errores.getvalue().count("\n"), 1)
        self.assertIn("usa --help", errores.getvalue())
        self.assertNotIn("usage:", errores.getvalue())
        estado = self.correr("estado")
        self.assertEqual(sum(1 for linea in estado.splitlines() if linea.startswith("- Brief:")), 1)
        self.assertNotIn("## Brief", estado)
        self.correr("fuente", "--sesion", "1", "--tipo", "oficial", "--url", "https://example.org/una-guia-larga",
                    "--titulo", "Una guía oficial con un título bastante largo para recortarlo", "--fecha", "2025",
                    "--resumen", "Un resumen que no va en el contexto del juez")
        _, salida, _ = ejecutar("listar", "juez", "--puerta", "1", "--carpeta", self.carpeta)
        self.assertNotIn("Un resumen que no va", salida)
        self.assertIn("S-2 · oficial · Una guía oficial con un título bastante largo p… · 2025", salida)
        self.assertIn("Supuestos sin confirmar (sus valores, en el brief): publico,", salida)

    # 12 · una sesión reabierta no repite las notas del revisor
    def test_reabierta_sin_notas_repetidas(self):
        self.etapa_0()
        self.etapa_1()
        self.puerta_1()
        self.etapa_2(aprobar=False)
        self.correr("revision", "--sesion", "2", "--resultado", "aprobada", "--observaciones",
                    "1) Falta decir qué token usa el borde de los campos.")
        self.assertIn("Notas del revisor de la 2", self.siguiente("sesion")["pasos"][0]["texto"])
        self.etapa_3()
        self.correr("reabrir", "--sesion", "3", "--motivo", "La pantalla del carrito no tiene su estado vacío")
        texto = self.siguiente("sesion")["pasos"][0]["texto"]
        self.assertNotIn("Notas del revisor de la 2", texto)


class CarpetaSeguraTest(Base):
    """La carpeta del diseño nunca pisa archivos del usuario."""

    def test_carpeta_del_proyecto_en_agents(self):
        write(self.proyecto / "AGENTS.md", "# Feria\n\n## Diseño\n\n- Carpeta: `.`\n")
        write(self.proyecto / "tareas.md", "Mis tareas\n")
        antes = instantanea(self.proyecto, self.temporal / "nada")
        codigo, _, errores = ejecutar("detectar", "--proyecto", self.proyecto)
        self.assertEqual(codigo, 1)
        self.assertIn("no puede ser la del proyecto ni una que lo contiene", errores)
        self.assertEqual(instantanea(self.proyecto, self.temporal / "nada"), antes)

    def test_carpeta_que_contiene_al_proyecto(self):
        codigo, _, errores = ejecutar("detectar", "--proyecto", self.proyecto, "--carpeta", self.temporal)
        self.assertEqual(codigo, 1)
        self.assertIn("no puede ser la del proyecto", errores)
        self.assertFalse((self.temporal / "diseno.json").exists())

    def test_carpeta_con_contenido_ajeno(self):
        write(self.carpeta / "proyecto.md", "Notas mías\n")
        codigo, _, errores = ejecutar("detectar", "--proyecto", self.proyecto)
        self.assertEqual(codigo, 1)
        self.assertIn("elige otra carpeta", errores)
        self.assertEqual(sorted(p.name for p in self.carpeta.iterdir()), ["proyecto.md"])
        self.assertEqual((self.carpeta / "proyecto.md").read_text(encoding="utf-8"), "Notas mías\n")

    def test_proyecto_que_no_existe(self):
        falta = self.temporal / "otra" / "app"
        codigo, _, errores = ejecutar("detectar", "--proyecto", falta)
        self.assertEqual(codigo, 1)
        self.assertIn("No existe el proyecto", errores)
        self.assertFalse((self.temporal / "otra").exists())

    def test_tablero_sin_direcciones_no_crea_la_carpeta(self):
        codigo, _, errores = ejecutar("tablero", "--proyecto", self.proyecto)
        self.assertEqual(codigo, 1)
        self.assertIn("No hay direcciones", errores)
        self.assertFalse(self.carpeta.exists())

    def test_gitignore_nunca_en_la_raiz_de_un_repo(self):
        (self.proyecto / ".git").mkdir()
        datos = {"brief": {"versionar": "no"}}
        diseno.aplicar_versionado(self.proyecto, datos)
        self.assertFalse((self.proyecto / ".gitignore").exists())
        self.carpeta.mkdir()
        diseno.aplicar_versionado(self.carpeta, datos)
        self.assertEqual((self.carpeta / ".gitignore").read_text(encoding="utf-8"), diseno.GITIGNORE)


if __name__ == "__main__":
    unittest.main()
