#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""diseno.py — herramienta de hb-design (Python 3.8+, solo librería estándar).

Lleva el sistema de diseño de una app: las direcciones visuales y su tablero comparable, el contraste WCAG 2.2, las
escalas, los tokens en formato DTCG 2025.10 (validarlos, sembrarlos desde la dirección elegida y traducirlos a CSS,
Compose, SwiftUI y Flutter) y el escaneo de colores fijos en el código. Todo lo que es una cuenta, una comparación o
una validación lo calcula este script; el agente diseña, escribe y juzga.

Ejemplos:
  python3 -I diseno.py contraste --colores "#55524d" "#ffffff"
  python3 -I diseno.py escala --tipo --base 16 --razon 1.25
  python3 -I diseno.py tablero --proyecto ~/ruta/de/la/app
  python3 -I diseno.py tokens --semilla --direccion a
  python3 -I diseno.py tokens --traducir css,compose
  python3 -I diseno.py auditar --codigo
Cada comando tiene `--help`. El proyecto es `--proyecto` (por defecto, la raíz git de la carpeta actual) y la carpeta
del diseño, `--carpeta`, la línea `Carpeta:` de la sección `## Diseño` de AGENTS.md o <proyecto>/design.
"""
import argparse
import contextlib
import copy
import json
import math
import os
import re
import sys
import time
from collections import OrderedDict
from datetime import date, datetime
from html import escape
from pathlib import Path

VERSION = "0.1.0"
FORMATO = 1
CARPETA_DEFECTO = "design"
REGISTRO = "diseno.json"
CANDADO = ".diseno.lock"
GUION = os.path.abspath(__file__)

# Carpetas que crea el script: en inglés y sin abreviar (los archivos de texto van en español)
DIR_DIRECCIONES = "directions"
DIR_TOKENS = "tokens"
DIR_GENERADOS = "tokens/generated"
DIR_COMPONENTES = "components"
DIR_PANTALLAS = "screens"
DIR_AUDITORIA = "audit"
DIR_CAPTURAS = "audit/screenshots"
TABLERO = "tablero.html"
TOKENS_BASE = "base.tokens.json"
TOKENS_CLARO = "light.tokens.json"
TOKENS_OSCURO = "dark.tokens.json"
RESOLVER = "design.resolver.json"
DTCG_VERSION = "2025.10"
EXTENSION = "hb-design"  # clave de `$extensions` donde la semilla anota la dirección de origen

# ---------------------------------------------------------------------------------------------------------------
# Dominio: direcciones, roles de color y tokens semánticos (el anexo del plan)

IDS_DIRECCION = ("a", "b", "c")
TEMAS = ("light", "dark")  # contextos del modifier `theme` del resolver
TEMA_PALETA = {"light": "claro", "dark": "oscuro"}  # el tema DTCG → la clave de la paleta de la dirección
ROLES = ("fondo", "superficie", "texto", "texto-suave", "primario", "sobre-primario", "acento", "borde", "error",
         "exito", "foco")
SEMANTICO_DE_ROL = OrderedDict([
    ("fondo", "color.background.default"), ("superficie", "color.surface.default"), ("texto", "color.text.default"),
    ("texto-suave", "color.text.muted"), ("primario", "color.primary.default"), ("sobre-primario", "color.primary.on"),
    ("acento", "color.accent.default"), ("borde", "color.border.control"), ("error", "color.feedback.error"),
    ("exito", "color.feedback.success"), ("foco", "color.focus.ring")])
SEMANTICOS = tuple(SEMANTICO_DE_ROL.values())
# (frente, fondo, mínimo): 4.5 texto normal (WCAG 1.4.3), 3 contraste no textual (1.4.11)
PARES_DIRECCION = (("texto", "fondo", 4.5), ("texto", "superficie", 4.5), ("texto-suave", "fondo", 4.5),
                   ("sobre-primario", "primario", 4.5), ("error", "fondo", 4.5), ("primario", "fondo", 3.0),
                   ("borde", "fondo", 3.0), ("foco", "fondo", 3.0), ("acento", "fondo", 3.0))
PARES_TOKENS = tuple((SEMANTICO_DE_ROL[f], SEMANTICO_DE_ROL[b], m) for f, b, m in PARES_DIRECCION)
MINIMO_TEXTO, MINIMO_GRANDE = 4.5, 3.0

NOMBRES_TIPO = OrderedDict([(-2, "xs"), (-1, "sm"), (0, "md"), (1, "lg"), (2, "xl"), (3, "2xl"), (4, "3xl")])
ORDEN_TALLAS = ("3xs", "2xs", "xs", "sm", "md", "lg", "xl", "2xl", "3xl", "4xl", "5xl", "6xl", "7xl")
PASOS_ESPACIO = (0, 1, 2, 3, 4, 6, 8, 12)
PASOS_TIPO_DEFECTO, PASOS_ESPACIO_DEFECTO = "-2:6", "0:12"
NOMBRES_PESO = {100: "thin", 200: "extra-light", 300: "light", 400: "regular", 500: "medium", 600: "semi-bold",
                700: "bold", 800: "extra-bold", 900: "black", 950: "extra-black"}
NOMBRES_RADIO = ("sm", "md", "lg", "xl", "2xl", "3xl")
NOMBRES_DURACION = {1: ("normal",), 2: ("fast", "slow"), 3: ("fast", "normal", "slow"),
                    4: ("fast", "normal", "slow", "slower"), 5: ("fastest", "fast", "normal", "slow", "slower"),
                    6: ("fastest", "fast", "normal", "slow", "slower", "slowest")}
BASE_MINIMA = ("font.family.heading", "font.family.body", "font.weight.", "font.size.", "font.line-height.body",
               "space.", "radius.", "border.width.default", "motion.duration.", "motion.easing.standard")

# DTCG 2025.10 (Format y Color)
TIPOS_BASICOS = ("color", "dimension", "fontFamily", "fontWeight", "duration", "cubicBezier", "number")
TIPOS_COMPUESTOS = ("strokeStyle", "border", "transition", "shadow", "gradient", "typography")
ESPACIOS_COLOR = ("srgb", "srgb-linear", "hsl", "hwb", "lab", "lch", "oklab", "oklch", "display-p3", "a98-rgb",
                  "prophoto-rgb", "rec2020", "xyz-d65", "xyz-d50")
ALIAS_PESO = {"thin": 100, "hairline": 100, "extra-light": 200, "ultra-light": 200, "light": 300, "normal": 400,
              "regular": 400, "book": 400, "medium": 500, "semi-bold": 600, "demi-bold": 600, "bold": 700,
              "extra-bold": 800, "ultra-bold": 800, "black": 900, "heavy": 900, "extra-black": 950,
              "ultra-black": 950}
PROPIEDADES_TOKEN = ("$value", "$type", "$description", "$extensions", "$deprecated")
PROPIEDADES_GRUPO = ("$type", "$description", "$extensions", "$deprecated", "$extends", "$schema")
NOMBRE_INVALIDO = re.compile(r"[{}.]")
ALIAS = re.compile(r"^\{([^{}]+)\}$")
HEX = re.compile(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
HEX6 = re.compile(r"^#[0-9a-fA-F]{6}$")

# Traducción al stack
DESTINOS = OrderedDict([("css", "tokens.css"), ("compose", "DesignTokens.kt"), ("swiftui", "DesignTokens.swift"),
                        ("flutter", "design_tokens.dart")])
FAMILIAS_GENERICAS = {"serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui", "ui-serif",
                      "ui-sans-serif", "ui-monospace", "ui-rounded", "emoji", "math", "fangsong", "-apple-system",
                      "BlinkMacSystemFont"}
RESERVADAS = {"as", "async", "await", "break", "case", "catch", "class", "const", "continue", "default", "do", "else",
              "enum", "extension", "false", "final", "for", "fun", "func", "get", "if", "import", "in", "interface",
              "is", "let", "new", "null", "object", "operator", "package", "protocol", "return", "set", "static",
              "struct", "super", "switch", "this", "throw", "true", "try", "val", "var", "void", "when", "while",
              "yield"}

# Escaneo de código (auditar --codigo)
EXTENSIONES_UI = (".css", ".scss", ".sass", ".less", ".html", ".htm", ".jsx", ".tsx", ".js", ".mjs", ".ts", ".vue",
                  ".svelte", ".astro", ".kt", ".swift", ".dart", ".xml")
CARPETAS_OMITIDAS = {"node_modules", "build", "dist", ".git", ".gradle", ".idea", ".vscode", "out", ".next", ".nuxt",
                     ".svelte-kit", ".astro", "Pods", "DerivedData", ".dart_tool", "vendor", "coverage", ".venv",
                     "venv", "__pycache__", "test", "tests", "__tests__", "androidTest", "testDebug", "testRelease",
                     "UITests", "Tests", "spec", "e2e", "cypress", "playwright"}
ARCHIVO_PRUEBA = re.compile(r"(\.(test|spec|stories)\.[^.]+$|(Test|Tests|Spec)\.(kt|swift)$|_test\.dart$)")
MARCA_GENERADO = "Generado por hb-design"
COLOR_FIJO = re.compile(
    r"(?:(?<=[:=(,\[\s'\"`>])#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})(?![0-9a-zA-Z_-])"
    r"|\b(?:rgba?|hsla?)\((?![^)]*var\()[^)]*\)"
    r"|\bColor\(\s*0x[0-9a-fA-F]{6,8}"
    r"|\b(?:UI|NS)?Color\(\s*(?:red|srgbRed|displayP3Red|hue|white)\s*:"
    r"|\bColor\(\s*red\s*="
    r"|\bColor\.from(?:ARGB|RGBO)\()")
REFERENCIA_TOKEN = re.compile(
    r"var\(--(?:color|space|font|radius|motion|border)-|\b(?:LightColors|DarkColors|DesignTokens)\.")
MAX_LINEAS_ESCANEO = 30
COMENTARIOS = ("//", "/*", "* ", "<!--", "#!")


class Fallo(Exception):
    """Un error que se le explica al usuario, sin traza."""


# ---------------------------------------------------------------------------------------------------------------
# Utilidades

def hoy():
    """La fecha de hoy; `HB_DESIGN_HOY=AAAA-MM-DD` la fija (para los tests y para reproducir un resultado)."""
    texto = os.environ.get("HB_DESIGN_HOY")
    if texto:
        try:
            return datetime.strptime(texto, "%Y-%m-%d").date()
        except ValueError:
            raise Fallo("HB_DESIGN_HOY debe ser AAAA-MM-DD, no '%s'" % texto)
    return date.today()


def ahora():
    return "%sT%s" % (hoy().isoformat(), datetime.now().strftime("%H:%M"))


def lista(texto):
    return [parte.strip() for parte in str(texto or "").split(",") if parte.strip()]


def es_numero(valor):
    return isinstance(valor, (int, float)) and not isinstance(valor, bool)


def num(valor):
    """16 → '16'; 1.25 → '1.25'; 0.12000 → '0.12'."""
    if float(valor).is_integer():
        return str(int(valor))
    return ("%.4f" % valor).rstrip("0").rstrip(".")


def leer_json(ruta, defecto=None):
    try:
        with open(str(ruta), encoding="utf-8") as archivo:
            return json.load(archivo)
    except FileNotFoundError:
        return defecto
    except ValueError as error:
        raise Fallo("%s no es JSON válido (%s). Corrígelo o recupéralo antes de seguir." % (ruta, error))


def leer_texto(ruta):
    try:
        return Path(ruta).read_text(encoding="utf-8", errors="replace")
    except (OSError, ValueError):
        return ""


def escribir(ruta, texto):
    """Escritura atómica: nunca deja un archivo a medias si el proceso se corta."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_name(ruta.name + ".tmp%d" % os.getpid())
    temporal.write_text(texto, encoding="utf-8")
    os.replace(str(temporal), str(ruta))


def escribir_json(ruta, datos):
    escribir(ruta, json.dumps(datos, ensure_ascii=False, indent=2) + "\n")


@contextlib.contextmanager
def bloqueo(carpeta):
    """Un candado por carpeta: varias sesiones en paralelo nunca escriben a la vez."""
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / CANDADO
    limite = time.time() + 20
    while True:
        try:
            os.close(os.open(str(ruta), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except FileExistsError:
            try:
                if time.time() - ruta.stat().st_mtime > 60:  # lo dejó un proceso que se cortó
                    ruta.unlink()
                    continue
            except OSError:
                continue
            if time.time() > limite:
                raise Fallo("Otra sesión está escribiendo en %s. Vuelve a intentar en unos segundos; si nadie más "
                            "está trabajando, borra %s." % (carpeta, ruta))
            time.sleep(0.05)
    try:
        yield
    finally:
        with contextlib.suppress(OSError):
            ruta.unlink()


def raiz_git(inicio):
    for base in [inicio] + list(inicio.parents):
        if (base / ".git").exists():
            return base
    return None


def carpeta_de_agents(proyecto):
    """La carpeta que diga `Carpeta:` en la sección `## Diseño` del AGENTS.md del proyecto, o None."""
    agents = proyecto / "AGENTS.md"
    if not agents.is_file():
        return None
    seccion = re.search(r"^## Dise[ñn]o[^\n]*\n(.*?)(?=^## |\Z)", leer_texto(agents), re.M | re.S)
    linea = seccion and re.search(r"^[\s*-]*\**Carpeta:?\**:?\s*`?([^`\n]+?)`?\s*$", seccion.group(1), re.M)
    return (proyecto / os.path.expanduser(linea.group(1).strip())) if linea else None


def resolver(args):
    """(proyecto, carpeta) de un comando: --proyecto y --carpeta, o los de la carpeta, o los de la carpeta actual."""
    if getattr(args, "carpeta", None):
        carpeta = Path(os.path.abspath(os.path.expanduser(args.carpeta)))
        datos = leer_json(carpeta / REGISTRO) or {}
        if getattr(args, "proyecto", None):
            proyecto = Path(os.path.abspath(os.path.expanduser(args.proyecto)))
        elif datos.get("proyecto"):
            proyecto = Path(os.path.normpath(str(carpeta / datos["proyecto"])))
        else:
            proyecto = carpeta.parent
        return proyecto, carpeta
    if getattr(args, "proyecto", None):
        proyecto = Path(os.path.abspath(os.path.expanduser(args.proyecto)))
    else:
        actual = Path.cwd()
        if (actual / REGISTRO).is_file():  # se corre desde la carpeta del diseño
            datos = leer_json(actual / REGISTRO) or {}
            return Path(os.path.normpath(str(actual / datos.get("proyecto", "..")))), actual
        proyecto = raiz_git(actual) or actual
    carpeta = carpeta_de_agents(proyecto) or proyecto / CARPETA_DEFECTO
    return proyecto, Path(os.path.abspath(str(carpeta)))


def nuevo_registro(proyecto, carpeta):
    """El esqueleto mínimo del registro (el flujo agrega sus claves con setdefault al cargar)."""
    return {"formato": FORMATO, "version": VERSION, "creado": ahora(),
            "proyecto": os.path.relpath(str(proyecto), str(carpeta)), "brief": {}, "sesiones": {}, "fuentes": {},
            "tareas": {}, "decisiones": [], "juicios": [], "pares": [], "auditoria": {}}


def cargar(carpeta, crear_en=None):
    datos = leer_json(carpeta / REGISTRO)
    if datos is None:
        if crear_en is not None:
            return nuevo_registro(crear_en, carpeta)
        raise Fallo("No hay ningún diseño en %s. Empieza con `diseno.py detectar --proyecto <ruta de la app>`."
                    % carpeta)
    if datos.get("formato", 1) > FORMATO:
        raise Fallo("Esta carpeta la escribió una versión más nueva de hb-design: actualiza la skill.")
    for clave, valor in nuevo_registro(Path(carpeta.parent), carpeta).items():
        datos.setdefault(clave, valor)
    return datos


def registro_o_vacio(carpeta):
    """El registro si existe; si no, un diccionario vacío (para los comandos de solo lectura)."""
    return leer_json(carpeta / REGISTRO) or {}


def guardar(carpeta, datos):
    escribir_json(carpeta / REGISTRO, datos)


def direccion_elegida(datos):
    """El id de la dirección elegida en la decisión vigente de la puerta 1, o None.

    Una decisión de la puerta 1 es {"puerta": 1, "decision": "elegir", "direccion": "a", "vigente": true, …}."""
    for decision in reversed((datos or {}).get("decisiones") or []):
        if (decision.get("puerta") == 1 and decision.get("vigente") and decision.get("decision") == "elegir"
                and decision.get("direccion")):
            return decision["direccion"]
    return None


def relativa(ruta, base):
    try:
        return os.path.relpath(str(ruta), str(base))
    except ValueError:
        return str(ruta)


class Hallazgos(object):
    """Errores y avisos sin repetir, en el orden en que aparecen."""

    def __init__(self):
        self.errores, self.avisos = [], []

    def error(self, texto):
        if texto not in self.errores:
            self.errores.append(texto)

    def aviso(self, texto):
        if texto not in self.avisos:
            self.avisos.append(texto)


# ---------------------------------------------------------------------------------------------------------------
# Color y contraste (WCAG 2.2)

def color_rgba(valor):
    """(r, g, b, a) de 0 a 1 desde `#rgb`, `#rgba`, `#rrggbb`, `#rrggbbaa` o un color DTCG (usa `hex` si viene)."""
    if isinstance(valor, str):
        coincide = HEX.match(valor.strip())
        if not coincide:
            raise Fallo("«%s» no es un color: usa #rgb, #rrggbb o #rrggbbaa." % valor)
        cifras = coincide.group(1)
        if len(cifras) in (3, 4):
            cifras = "".join(c * 2 for c in cifras)
        rojo, verde, azul = (int(cifras[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
        alfa = int(cifras[6:8], 16) / 255.0 if len(cifras) == 8 else 1.0
        return (rojo, verde, azul, alfa)
    if isinstance(valor, dict):
        alfa = valor.get("alpha", 1)
        if not es_numero(alfa) or not 0 <= alfa <= 1:
            raise Fallo("El `alpha` de un color va de 0 a 1 (es %r)." % (alfa,))
        respaldo = valor.get("hex")
        if isinstance(respaldo, str) and HEX6.match(respaldo):
            rojo, verde, azul, _ = color_rgba(respaldo)
            return (rojo, verde, azul, float(alfa))
        espacio = valor.get("colorSpace")
        if espacio != "srgb":
            raise Fallo("Un color en colorSpace «%s» sin `hex` no se puede medir ni traducir: agrega el respaldo "
                        "\"hex\": \"#rrggbb\" o exprésalo en srgb." % espacio)
        componentes = valor.get("components")
        if not isinstance(componentes, list) or len(componentes) != 3:
            raise Fallo("Un color srgb lleva `components` con 3 valores de 0 a 1.")
        canales = []
        for componente in componentes:
            if componente == "none":
                componente = 0
            if not es_numero(componente) or not 0 <= componente <= 1:
                raise Fallo("En srgb cada componente va de 0 a 1 (es %r)." % (componente,))
            canales.append(float(componente))
        return (canales[0], canales[1], canales[2], float(alfa))
    raise Fallo("Color no reconocido: %r" % (valor,))


def canal_lineal(canal):
    return canal / 12.92 if canal <= 0.04045 else ((canal + 0.055) / 1.055) ** 2.4


def luminancia(rgba):
    rojo, verde, azul = rgba[:3]
    return 0.2126 * canal_lineal(rojo) + 0.7152 * canal_lineal(verde) + 0.0722 * canal_lineal(azul)


def componer(frente, fondo):
    """El color `frente` (con su alfa) sobre un `fondo` opaco."""
    alfa = frente[3]
    return tuple(frente[i] * alfa + fondo[i] * (1 - alfa) for i in range(3)) + (1.0,)


BLANCO = (1.0, 1.0, 1.0, 1.0)


def relacion_contraste(frente, fondo):
    """Relación de contraste WCAG 2.2 de `frente` sobre `fondo` (colores como texto, objeto DTCG o tupla rgba).

    Un fondo translúcido se compone sobre blanco y un frente translúcido, sobre el fondo."""
    fondo = fondo if isinstance(fondo, tuple) else color_rgba(fondo)
    frente = frente if isinstance(frente, tuple) else color_rgba(frente)
    if fondo[3] < 1:
        fondo = componer(fondo, BLANCO)
    if frente[3] < 1:
        frente = componer(frente, fondo)
    claro, oscuro = sorted((luminancia(frente), luminancia(fondo)), reverse=True)
    return (claro + 0.05) / (oscuro + 0.05)


def cifra(relacion):
    """La relación con 2 decimales, truncada (4.4999 → '4.49'): nunca muestra que pasa algo que no pasa."""
    return "%.2f" % (math.floor(relacion * 100 + 1e-9) / 100)


def a_hex(rgba):
    texto = "#" + "".join("%02x" % int(round(c * 255)) for c in rgba[:3])
    if len(rgba) > 3 and rgba[3] < 1:
        texto += "%02x" % int(round(rgba[3] * 255))
    return texto


def css_color(rgba):
    if rgba[3] >= 1:
        return a_hex(rgba)
    return "rgba(%d, %d, %d, %s)" % (round(rgba[0] * 255), round(rgba[1] * 255), round(rgba[2] * 255), num(rgba[3]))


def argb(rgba):
    """0xAARRGGBB en mayúsculas (Compose, Flutter y el inicializador de SwiftUI)."""
    return "0x%02X%02X%02X%02X" % tuple(int(round(c * 255)) for c in (rgba[3], rgba[0], rgba[1], rgba[2]))


def color_dtcg(valor):
    """Un color de la dirección (texto hex) como objeto DTCG 2025.10 en srgb, con su respaldo `hex`."""
    rgba = color_rgba(valor)
    return OrderedDict([("colorSpace", "srgb"), ("components", [round(c, 4) for c in rgba[:3]]),
                        ("alpha", round(rgba[3], 4)), ("hex", a_hex(rgba[:3] + (1.0,)))])


# ---------------------------------------------------------------------------------------------------------------
# Escalas

def redondear(valor):
    """Redondeo comercial (12.5 → 13), no el del banquero de round()."""
    return int(math.floor(valor + 0.5))


def escala_tipo(base, razon, desde=-2, hasta=6):
    """[(paso, px)]: escala modular round(base * razon ** paso)."""
    return [(paso, redondear(base * razon ** paso)) for paso in range(desde, hasta + 1)]


def escala_espacio(base, desde=0, hasta=12):
    """[(paso, px)]: múltiplos de la base."""
    return [(paso, base * paso) for paso in range(desde, hasta + 1)]


def tallas_de(base, razon):
    """{"xs": px, …, "3xl": px}: los nombres de font.size.* de la escala."""
    return OrderedDict((NOMBRES_TIPO[paso], px) for paso, px in escala_tipo(base, razon, -2, 4))


def leer_pasos(texto):
    coincide = re.match(r"^\s*(-?\d+)\s*:\s*(-?\d+)\s*$", texto or "")
    if not coincide:
        raise Fallo("--pasos va como desde:hasta, por ejemplo -2:6.")
    desde, hasta = int(coincide.group(1)), int(coincide.group(2))
    if desde > hasta or hasta - desde > 40:
        raise Fallo("--pasos: «desde» no puede ser mayor que «hasta» y el rango tiene 40 pasos como máximo.")
    return desde, hasta


# ---------------------------------------------------------------------------------------------------------------
# Direcciones

def obtener(datos, ruta):
    for parte in ruta.split("."):
        if not isinstance(datos, dict) or parte not in datos:
            return None
        datos = datos[parte]
    return datos


def validar_direccion(datos, id_archivo):
    """(errores, avisos) de una dirección contra el formato del anexo."""
    errores, avisos = [], []
    if not isinstance(datos, dict):
        return ["no es un objeto JSON"], avisos

    def texto(ruta):
        valor = obtener(datos, ruta)
        if not isinstance(valor, str) or not valor.strip():
            errores.append("falta `%s` (texto)" % ruta)

    def numero(ruta, minimo=None, mayor_que=None):
        valor = obtener(datos, ruta)
        if not es_numero(valor):
            errores.append("falta `%s` (número)" % ruta)
        elif minimo is not None and valor < minimo:
            errores.append("`%s` debe ser %s o más (es %s)" % (ruta, num(minimo), num(valor)))
        elif mayor_que is not None and valor <= mayor_que:
            errores.append("`%s` debe ser mayor que %s (es %s)" % (ruta, num(mayor_que), num(valor)))

    def numeros(ruta, largo=None, minimo=None, maximo=None):
        valor = obtener(datos, ruta)
        if not isinstance(valor, list) or not valor or not all(es_numero(v) for v in valor):
            errores.append("falta `%s` (lista de números)" % ruta)
            return None
        if largo is not None and len(valor) != largo:
            errores.append("`%s` lleva %d números" % (ruta, largo))
        if minimo is not None and any(v < minimo for v in valor):
            errores.append("`%s`: los valores van desde %s" % (ruta, num(minimo)))
        if maximo is not None and any(v > maximo for v in valor):
            errores.append("`%s`: los valores van hasta %s" % (ruta, num(maximo)))
        return valor

    def textos(ruta):
        valor = obtener(datos, ruta)
        if not isinstance(valor, list) or not valor or not all(isinstance(v, str) and v.strip() for v in valor):
            errores.append("falta `%s` (lista de textos)" % ruta)

    identificador = datos.get("id")
    if identificador not in IDS_DIRECCION:
        errores.append("`id` debe ser a, b o c (es %r)" % (identificador,))
    elif identificador != id_archivo:
        errores.append("`id` es «%s» pero el archivo se llama %s.json" % (identificador, id_archivo))
    texto("nombre")
    texto("idea")
    textos("principios")
    for tema in ("claro", "oscuro"):
        paleta = obtener(datos, "paleta." + tema)
        if not isinstance(paleta, dict):
            errores.append("falta `paleta.%s` con los %d roles" % (tema, len(ROLES)))
            continue
        for rol in ROLES:
            if rol not in paleta:
                errores.append("falta el rol `paleta.%s.%s`" % (tema, rol))
                continue
            try:
                color_rgba(paleta[rol])
            except Fallo as fallo:
                errores.append("`paleta.%s.%s`: %s" % (tema, rol, fallo))
        extra = sorted(set(paleta) - set(ROLES))
        if extra:
            avisos.append("`paleta.%s` tiene roles que no se usan: %s" % (tema, ", ".join(extra)))
    texto("tipografia.titulos")
    texto("tipografia.texto")
    numero("tipografia.base", mayor_que=0)
    numero("tipografia.razon", mayor_que=1)
    numeros("tipografia.pesos", minimo=1, maximo=1000)
    numero("tipografia.interlineado", mayor_que=0)
    numero("espaciado.base", mayor_que=0)
    numeros("bordes.radios", minimo=0)
    numero("bordes.grosor", minimo=0)
    numeros("movimiento.duraciones", minimo=0)
    curva = numeros("movimiento.curva", largo=4)
    if curva and len(curva) == 4 and not (0 <= curva[0] <= 1 and 0 <= curva[2] <= 1):
        errores.append("`movimiento.curva`: x1 y x2 van de 0 a 1")
    texto("movimiento.reducido")
    texto("componente.nombre")
    texto("componente.texto")
    for clave in ("titulo", "texto", "accion"):
        texto("pantalla." + clave)
    textos("pantalla.elementos")
    razon = obtener(datos, "tipografia.razon")
    if es_numero(razon) and razon > 2:
        avisos.append("`tipografia.razon` %s es muy alta: los títulos crecen muy rápido" % num(razon))
    return errores, avisos


def pares_direccion(datos):
    """{"claro": [par], "oscuro": [par]} con par = {texto, fondo, minimo, relacion, pasa} (la paleta ya validada)."""
    resultado = OrderedDict()
    for tema in ("claro", "oscuro"):
        paleta = datos["paleta"][tema]
        resultado[tema] = [{"texto": frente, "fondo": fondo, "minimo": minimo,
                            "relacion": relacion_contraste(paleta[frente], paleta[fondo]),
                            "pasa": relacion_contraste(paleta[frente], paleta[fondo]) >= minimo}
                           for frente, fondo, minimo in PARES_DIRECCION]
    return resultado


def revisar_direcciones(carpeta):
    """Lee y valida `directions/*.json`.

    Devuelve {"direcciones": {id: {id, archivo, datos, errores, avisos, pares, pasa_aa}}, "errores": [globales],
    "avisos": [globales]}; una dirección es válida si no tiene errores (el contraste AA va en `pasa_aa`)."""
    carpeta_dir = Path(carpeta) / DIR_DIRECCIONES
    resultado = {"direcciones": OrderedDict(), "errores": [], "avisos": []}
    archivos = sorted(carpeta_dir.glob("*.json")) if carpeta_dir.is_dir() else []
    for ruta in archivos:
        entrada = {"id": ruta.stem, "archivo": ruta.name, "datos": None, "errores": [], "avisos": [], "pares": {},
                   "pasa_aa": False}
        try:
            entrada["datos"] = json.loads(ruta.read_text(encoding="utf-8"))
        except ValueError as error:
            entrada["errores"].append("no es JSON válido (%s)" % error)
        else:
            entrada["errores"], entrada["avisos"] = validar_direccion(entrada["datos"], ruta.stem)
            if not entrada["errores"]:
                entrada["pares"] = pares_direccion(entrada["datos"])
                entrada["pasa_aa"] = all(par["pasa"] for pares in entrada["pares"].values() for par in pares)
        resultado["direcciones"][ruta.stem] = entrada
    cantidad = len(archivos)
    if not 2 <= cantidad <= 3:
        resultado["errores"].append("Hay %d direcci%s en %s/: deben ser 2 o 3 (a.json, b.json y c.json)." % (
            cantidad, "ón" if cantidad == 1 else "ones", DIR_DIRECCIONES))
    return resultado


def direccion_valida(carpeta, identificador):
    """Los datos de una dirección sin errores, o Fallo con el motivo."""
    ruta = Path(carpeta) / DIR_DIRECCIONES / ("%s.json" % identificador)
    if identificador not in IDS_DIRECCION:
        raise Fallo("La dirección es a, b o c (no «%s»)." % identificador)
    datos = leer_json(ruta)
    if datos is None:
        raise Fallo("No existe %s." % ruta)
    errores, _ = validar_direccion(datos, identificador)
    if errores:
        raise Fallo("La dirección %s tiene errores: %s. Corrígela con `direcciones`." % (identificador,
                                                                                      "; ".join(errores)))
    return datos


# ---------------------------------------------------------------------------------------------------------------
# Tablero de direcciones (HTML autónomo)

ESTILO = """
:root{color-scheme:light dark;--fondo:#f4f3ef;--tarjeta:#fcfcfb;--borde:#dcdad3;--texto:#0b0b0b;--texto-2:#52514e;
--suave:#ecebe6;--serie:#2a78d6;--pista:#e3e1da;--bien:#0a7d0a;--bien-f:#e3f4e3;--aviso:#8a5a00;--aviso-f:#fdf1d6;
--mal:#b42b2b;--mal-f:#fbe5e5;--neutro:#52514e;--neutro-f:#ecebe6;--enlace:#1f5fae}
@media (prefers-color-scheme:dark){:root{--fondo:#121211;--tarjeta:#1a1a19;--borde:#383835;--texto:#f0efec;
--texto-2:#c3c2b7;--suave:#242422;--serie:#3987e5;--pista:#383835;--bien:#5fd35f;--bien-f:#16301a;--aviso:#fab219;
--aviso-f:#33280f;--mal:#f08080;--mal-f:#3a1a1a;--neutro:#c3c2b7;--neutro-f:#2a2a28;--enlace:#7fb2f0}}
*{box-sizing:border-box}
body{margin:0;background:var(--fondo);color:var(--texto);font:16px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,
sans-serif}
main{max-width:980px;margin:0 auto;padding:24px 16px 48px;overflow-wrap:break-word}
h1{font-size:1.7rem;line-height:1.2;margin:0 0 4px}
h2{font-size:1.15rem;margin:0 0 12px}
h3{font-size:1rem;margin:16px 0 8px}
p{margin:0 0 8px}
a{color:var(--enlace)}
.sub{color:var(--texto-2);margin:0 0 20px}
.tarjeta{background:var(--tarjeta);border:1px solid var(--borde);border-radius:12px;padding:18px 20px;margin:0 0 16px}
.chip{display:inline-block;max-width:100%;border-radius:999px;padding:2px 10px;font-size:.85rem;font-weight:600;
white-space:normal;overflow-wrap:anywhere}
.bien{color:var(--bien);background:var(--bien-f)}.aviso{color:var(--aviso);background:var(--aviso-f)}
.mal{color:var(--mal);background:var(--mal-f)}.neutro{color:var(--neutro);background:var(--neutro-f)}
.nota{color:var(--texto-2);font-size:.9rem}
.tabla{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:.92rem}
th,td{text-align:left;padding:8px 10px;border-top:1px solid var(--borde);vertical-align:top}
th{color:var(--texto-2);font-weight:600;border-top:0}
code{font:13px ui-monospace,SFMono-Regular,Menlo,monospace;overflow-wrap:anywhere}
ul{margin:4px 0 8px;padding-left:20px}
footer{color:var(--texto-2);font-size:.85rem;margin-top:24px}
@media (max-width:640px){h1{font-size:1.4rem}.tarjeta{padding:14px}}
"""

ESTILO_TABLERO = """
main.ancho{max-width:1440px}
.columnas{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,380px),1fr));gap:16px;align-items:start}
.columna{min-width:0}
.columna.elegida{border:3px solid var(--bien)}
.muestras{display:grid;grid-template-columns:repeat(auto-fill,minmax(92px,1fr));gap:8px;margin-bottom:8px}
.muestra{border:1px solid var(--borde);border-radius:8px;overflow:hidden;font-size:.78rem;line-height:1.3}
.muestra i{display:block;height:36px;border-bottom:1px solid var(--borde)}
.muestra span{display:block;padding:4px 6px;overflow-wrap:anywhere}
.paso{display:flex;gap:10px;align-items:baseline;min-width:0;margin:2px 0}
.paso code{flex:none;width:92px;color:var(--texto-2)}
.paso span{min-width:0;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;line-height:1.2}
.espacio{display:flex;gap:10px;align-items:center;margin:4px 0}
.espacio code{flex:none;width:92px;color:var(--texto-2)}
.espacio i{display:block;height:12px;max-width:calc(100% - 102px);background:var(--serie);border-radius:2px}
.radios{display:flex;flex-wrap:wrap;gap:10px}
.radio{display:flex;flex-direction:column;align-items:center;gap:4px;font-size:.78rem;color:var(--texto-2)}
.radio i{display:block;width:48px;height:48px;border:2px solid var(--texto-2)}
.pista{position:relative;height:32px;background:var(--suave);border-radius:999px;margin:6px 0 2px;cursor:pointer}
.pista:focus{outline:2px solid var(--enlace);outline-offset:2px}
.punto{position:absolute;left:4px;top:4px;width:24px;height:24px;border-radius:50%;background:var(--serie);
transition:left var(--dur) var(--curva)}
.pista:hover .punto,.pista:focus .punto{left:calc(100% - 28px)}
.panel{background:var(--f);color:var(--t);border:1px solid var(--b);border-radius:12px;padding:16px;margin:0 0 10px}
.panel .titulo-panel{font-size:.8rem;color:var(--ts);margin:0 0 10px}
.estados{display:flex;flex-wrap:wrap;gap:16px;align-items:flex-start}
.estado{display:flex;flex-direction:column;gap:6px;font-size:.78rem;color:var(--ts)}
.boton{font:inherit;font-family:var(--ff-x);font-weight:600;font-size:15px;border:0;border-radius:var(--r);
padding:10px 18px;min-height:44px;min-width:44px;background:var(--p);color:var(--sp);cursor:pointer}
.boton.con-foco{outline:2px solid var(--foco);outline-offset:2px}
.boton:focus-visible{outline:2px solid var(--foco);outline-offset:2px}
.boton[disabled]{opacity:.45;cursor:not-allowed}
.girando{display:inline-block;width:14px;height:14px;border:2px solid currentColor;border-right-color:transparent;
border-radius:50%;margin-right:8px;vertical-align:-2px;animation:hb-girar .8s linear infinite}
@keyframes hb-girar{to{transform:rotate(360deg)}}
.marcos{display:flex;flex-wrap:wrap;gap:12px}
.marco{flex:1 1 280px;width:100%;max-width:360px;border:6px solid #2b2b2b;border-radius:28px;overflow:hidden}
.pantalla{background:var(--f);color:var(--t);font-family:var(--ff-x);padding:20px 16px 24px;min-height:420px}
.pantalla h4{font-family:var(--ff-t);margin:0 0 4px;line-height:1.2}
.pantalla .bajada{color:var(--ts);margin:0 0 16px}
.pantalla ul{list-style:none;margin:0 0 16px;padding:0;display:grid;gap:8px}
.pantalla li{background:var(--s);border:var(--g) solid var(--b);border-radius:var(--r);padding:12px;
overflow-wrap:anywhere}
.pantalla .acento{color:var(--a);font-weight:600}
.pantalla .avisos{display:flex;flex-wrap:wrap;gap:12px;font-size:.85rem;margin:0 0 16px}
.pantalla .boton{width:100%}
@media (prefers-reduced-motion:reduce){.punto{transition:opacity var(--dur) linear}
.pista:hover .punto,.pista:focus .punto{left:4px;opacity:.35}.girando{animation:none}}
"""


def familia_css(texto):
    """Una familia tipográfica de la dirección, apta para un estilo en línea (sin `;`, llaves ni url())."""
    limpio = re.sub(r"[^\w\s,\"'-]", "", str(texto or ""), flags=re.U).strip()
    return limpio or "system-ui, sans-serif"


def chip(texto, tono):
    return '<span class="chip %s">%s</span>' % (tono, escape(texto))


def tabla_html(cabeceras, filas):
    return '<div class="tabla"><table><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>' % (
        "".join("<th>%s</th>" % escape(c) for c in cabeceras),
        "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % c for c in fila) for fila in filas))


def variables_tema(direccion, tema):
    """Las variables CSS de la paleta de un tema (claro u oscuro) y la forma de la dirección, para `style=`."""
    paleta = direccion["paleta"][tema]
    color = {rol: css_color(color_rgba(paleta[rol])) for rol in ROLES}
    radios = sorted(r for r in direccion["bordes"]["radios"] if r < 999) or [0]
    radio = radios[len(radios) // 2]
    pares = [("--f", color["fondo"]), ("--s", color["superficie"]), ("--t", color["texto"]),
             ("--ts", color["texto-suave"]), ("--p", color["primario"]), ("--sp", color["sobre-primario"]),
             ("--a", color["acento"]), ("--b", color["borde"]), ("--e", color["error"]), ("--x", color["exito"]),
             ("--foco", color["foco"]), ("--r", "%spx" % num(radio)),
             ("--g", "%spx" % num(direccion["bordes"]["grosor"])),
             ("--ff-t", familia_css(direccion["tipografia"]["titulos"])),
             ("--ff-x", familia_css(direccion["tipografia"]["texto"]))]
    return escape(";".join("%s:%s" % par for par in pares))


def html_paleta(direccion, pares):
    partes = []
    for tema in ("claro", "oscuro"):
        paleta = direccion["paleta"][tema]
        muestras = "".join(
            '<div class="muestra"><i style="background:%s"></i><span><b>%s</b><br><code>%s</code></span></div>' % (
                escape(css_color(color_rgba(paleta[rol]))), escape(rol), escape(str(paleta[rol]))) for rol in ROLES)
        filas = [["%s / %s" % (escape(par["texto"]), escape(par["fondo"])), escape(cifra(par["relacion"]) + ":1"),
                  escape(num(par["minimo"])),
                  chip("pasa" if par["pasa"] else "no pasa", "bien" if par["pasa"] else "mal")]
                 for par in pares[tema]]
        partes.append('<h3>Paleta · %s</h3><div class="muestras">%s</div>%s' % (
            tema, muestras, tabla_html(["Par", "Contraste", "Mínimo", "AA"], filas)))
    return "".join(partes)


def html_tipografia(direccion):
    tipo = direccion["tipografia"]
    nombres = {paso: nombre for paso, nombre in NOMBRES_TIPO.items()}
    filas = []
    for paso, px in reversed(escala_tipo(tipo["base"], tipo["razon"], -2, 4)):
        familia = familia_css(tipo["titulos"] if paso >= 1 else tipo["texto"])
        filas.append('<div class="paso"><code>%s · %d px</code><span style="font-size:%dpx;font-family:%s">%s</span>'
                     '</div>' % (escape(nombres[paso]), px, px, escape(familia),
                                 escape(direccion["pantalla"]["titulo"] if paso >= 1 else direccion["idea"])))
    return ('<h3>Tipografía</h3><p class="nota">Títulos: <code>%s</code> · texto: <code>%s</code> · base %s px × '
            '%s · pesos %s · interlineado %s</p>%s' % (
                escape(tipo["titulos"]), escape(tipo["texto"]), escape(num(tipo["base"])), escape(num(tipo["razon"])),
                escape(", ".join(num(p) for p in tipo["pesos"])), escape(num(tipo["interlineado"])), "".join(filas)))


def html_espaciado(direccion):
    base = direccion["espaciado"]["base"]
    barras = "".join('<div class="espacio"><code>space.%d · %s px</code><i style="width:%spx"></i></div>' % (
        paso, escape(num(base * paso)), escape(num(base * paso))) for paso in PASOS_ESPACIO)
    return '<h3>Espaciado (base %s px)</h3>%s' % (escape(num(base)), barras)


def html_bordes(direccion):
    bordes = direccion["bordes"]
    radios = "".join('<div class="radio"><i style="border-radius:%spx;border-width:%spx"></i>%s px</div>' % (
        escape(num(r)), escape(num(max(bordes["grosor"], 1))), escape(num(r))) for r in bordes["radios"])
    return '<h3>Bordes</h3><p class="nota">Grosor %s px</p><div class="radios">%s</div>' % (
        escape(num(bordes["grosor"])), radios)


def html_movimiento(direccion):
    movimiento = direccion["movimiento"]
    curva = "cubic-bezier(%s)" % ", ".join(num(v) for v in movimiento["curva"])
    pistas = "".join(
        '<p class="nota">%s ms</p><div class="pista" tabindex="0" role="img" aria-label="Demostración de %s ms" '
        'style="%s"><i class="punto"></i></div>' % (
            escape(num(d)), escape(num(d)), escape("--dur:%sms;--curva:%s" % (num(d), curva)))
        for d in movimiento["duraciones"])
    return ('<h3>Movimiento</h3><p class="nota">Curva <code>%s</code>. Pasa el puntero o enfoca cada pista para '
            'verla. Movimiento reducido: %s</p>%s' % (escape(curva), escape(movimiento["reducido"]), pistas))


def html_componente(direccion):
    componente = direccion["componente"]
    paneles = []
    for tema in ("claro", "oscuro"):
        nombre = escape(componente["texto"])
        estados = [("Normal", '<button class="boton" type="button">%s</button>' % nombre),
                   ("Foco", '<button class="boton con-foco" type="button">%s</button>' % nombre),
                   ("Deshabilitado", '<button class="boton" type="button" disabled>%s</button>' % nombre),
                   ("Cargando", '<button class="boton" type="button" aria-busy="true"><span class="girando" '
                                'aria-hidden="true"></span>%s</button>' % nombre)]
        paneles.append('<div class="panel" style="%s"><p class="titulo-panel">%s · %s</p><div class="estados">%s'
                       '</div></div>' % (variables_tema(direccion, tema), escape(componente["nombre"]), tema,
                                         "".join('<div class="estado">%s%s</div>' % (boton, escape(etiqueta))
                                                 for etiqueta, boton in estados)))
    return "<h3>Componente: %s</h3>%s" % (escape(componente["nombre"]), "".join(paneles))


def html_pantalla(direccion):
    pantalla = direccion["pantalla"]
    tipo = direccion["tipografia"]
    tallas = tallas_de(tipo["base"], tipo["razon"])
    marcos = []
    for tema in ("claro", "oscuro"):
        elementos = "".join("<li>%s</li>" % escape(e) for e in pantalla["elementos"])
        marcos.append(
            '<figure class="marco" style="%s" aria-label="Pantalla de ejemplo, tema %s"><div class="pantalla">'
            '<h4 style="font-size:%dpx">%s</h4><p class="bajada" style="font-size:%dpx">%s</p><ul>%s</ul>'
            '<p class="avisos"><span class="acento">Acento</span><span style="color:var(--e)">Error</span>'
            '<span style="color:var(--x)">Éxito</span></p><button class="boton" type="button">%s</button></div>'
            '</figure>' % (variables_tema(direccion, tema), tema, tallas["2xl"], escape(pantalla["titulo"]),
                           tallas["md"], escape(pantalla["texto"]), elementos, escape(pantalla["accion"])))
    return '<h3>Pantalla de ejemplo (360 px)</h3><p class="nota">Claro y oscuro.</p><div class="marcos">%s</div>' % (
        "".join(marcos))


def html_tablero(revision, elegida=None):
    """El tablero comparable de las direcciones válidas (cada una en una columna)."""
    columnas, resumen = [], []
    for identificador, entrada in revision["direcciones"].items():
        if entrada["errores"]:
            continue
        direccion = entrada["datos"]
        es_elegida = identificador == elegida
        aa = {tema: sum(1 for par in pares if par["pasa"]) for tema, pares in entrada["pares"].items()}
        total = len(PARES_DIRECCION)
        resumen.append([escape(identificador), escape(direccion["nombre"]),
                        chip("%d/%d" % (aa["claro"], total), "bien" if aa["claro"] == total else "mal"),
                        chip("%d/%d" % (aa["oscuro"], total), "bien" if aa["oscuro"] == total else "mal"),
                        chip("elegida", "bien") if es_elegida else ""])
        principios = "".join("<li>%s</li>" % escape(p) for p in direccion["principios"])
        columnas.append(
            '<section class="tarjeta columna%s" aria-label="Dirección %s"><h2>%s · %s %s</h2><p>%s</p>'
            '<h3>Principios</h3><ul>%s</ul>%s%s%s%s%s%s%s</section>' % (
                " elegida" if es_elegida else "", escape(identificador), escape(identificador.upper()),
                escape(direccion["nombre"]), chip("Elegida en la puerta 1", "bien") if es_elegida else "",
                escape(direccion["idea"]), principios, html_paleta(direccion, entrada["pares"]),
                html_tipografia(direccion), html_espaciado(direccion), html_bordes(direccion),
                html_movimiento(direccion), html_componente(direccion), html_pantalla(direccion)))
    resumen_html = tabla_html(["Id", "Nombre", "AA claro", "AA oscuro", ""], resumen)
    return ("<!DOCTYPE html>\n<html lang=\"es\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" "
            "content=\"width=device-width,initial-scale=1\"><title>Direcciones visuales · hb-design</title>"
            "<style>%s%s</style></head><body><main class=\"ancho\"><h1>Direcciones visuales</h1><p class=\"sub\">"
            "Cada dirección en una columna: la paleta con su contraste WCAG 2.2 (AA) en claro y en oscuro, la "
            "tipografía, el espaciado, los bordes, el movimiento, el componente en sus estados y una pantalla de "
            "ejemplo.</p><section class=\"tarjeta\"><h2>Resumen</h2>%s</section><div class=\"columnas\">%s</div>"
            "<footer>Generado por hb-design %s el %s. Las familias tipográficas se ven con las fuentes instaladas en "
            "este equipo: el tablero no usa la red.</footer></main></body></html>\n" % (
                ESTILO, ESTILO_TABLERO, resumen_html, "".join(columnas), escape(VERSION), escape(hoy().isoformat())))


def escribir_tablero(carpeta, datos=None):
    """Escribe directions/tablero.html y devuelve (ruta, revisión). Falla si alguna dirección tiene errores."""
    revision = revisar_direcciones(carpeta)
    rotas = [e for e in revision["direcciones"].values() if e["errores"]]
    if rotas:
        raise Fallo("Corrige las direcciones antes del tablero: %s." % "; ".join(
            "%s: %s" % (e["archivo"], ", ".join(e["errores"])) for e in rotas))
    if not revision["direcciones"]:
        raise Fallo("No hay direcciones en %s: escribe a.json y b.json (y c.json) con el formato de la skill." % (
            Path(carpeta) / DIR_DIRECCIONES))
    ruta = Path(carpeta) / DIR_DIRECCIONES / TABLERO
    escribir(ruta, html_tablero(revision, direccion_elegida(datos)))
    return ruta, revision


# ---------------------------------------------------------------------------------------------------------------
# Tokens DTCG: semilla

def familias(texto):
    """'"Familia", system-ui, sans-serif' → ["Familia", "system-ui", "sans-serif"]."""
    return [p.strip().strip("\"'").strip() for p in str(texto).split(",") if p.strip().strip("\"'").strip()]


def dimension(valor, unidad="px"):
    return OrderedDict([("value", int(valor) if float(valor).is_integer() else valor), ("unit", unidad)])


def nombres_radios(radios):
    nombres, siguiente = OrderedDict(), 0
    for radio in sorted(set(radios)):
        if radio == 0:
            nombre = "none"
        elif radio >= 999:
            nombre = "full"
        elif siguiente < len(NOMBRES_RADIO):
            nombre, siguiente = NOMBRES_RADIO[siguiente], siguiente + 1
        else:
            nombre = "r%s" % num(radio)
        nombres[nombre] = radio
    return nombres


def nombres_duraciones(duraciones):
    valores = sorted(set(duraciones))
    nombres = NOMBRES_DURACION.get(len(valores)) or tuple("d%s" % num(v) for v in valores)
    return OrderedDict(zip(nombres, valores))


def tokens_semilla(direccion):
    """{archivo: documento} con los tokens DTCG 2025.10 de una dirección: base, claro, oscuro y el resolver."""
    tipo, paleta = direccion["tipografia"], OrderedDict([("$type", "color")])
    for tema in TEMAS:
        colores = direccion["paleta"][TEMA_PALETA[tema]]
        paleta[tema] = OrderedDict((rol, {"$value": color_dtcg(colores[rol])}) for rol in ROLES)
    tamanos = OrderedDict([("$type", "dimension")])
    for nombre, px in tallas_de(tipo["base"], tipo["razon"]).items():
        tamanos[nombre] = {"$value": dimension(px)}
    pesos = OrderedDict([("$type", "fontWeight")])
    for peso in sorted(set(int(p) for p in tipo["pesos"])):
        pesos[NOMBRES_PESO.get(peso, "w%d" % peso)] = {"$value": peso}
    espacio = OrderedDict([("$type", "dimension")])
    for paso in PASOS_ESPACIO:
        espacio[str(paso)] = {"$value": dimension(direccion["espaciado"]["base"] * paso)}
    radios = OrderedDict([("$type", "dimension")])
    for nombre, radio in nombres_radios(direccion["bordes"]["radios"]).items():
        radios[nombre] = {"$value": dimension(radio)}
    duraciones = OrderedDict([("$type", "duration")])
    for nombre, duracion in nombres_duraciones(direccion["movimiento"]["duraciones"]).items():
        duraciones[nombre] = {"$value": dimension(duracion, "ms")}
    base = OrderedDict([
        ("$description", "Tokens base de la dirección %s (%s), sembrados por hb-design. Los semánticos de cada tema "
                         "están en light.tokens.json y dark.tokens.json." % (direccion["id"], direccion["nombre"])),
        ("$extensions", {EXTENSION: {"direccion": direccion["id"], "version": VERSION}}),
        ("palette", paleta),
        ("font", OrderedDict([
            ("family", OrderedDict([("$type", "fontFamily"), ("heading", {"$value": familias(tipo["titulos"])}),
                                    ("body", {"$value": familias(tipo["texto"])})])),
            ("weight", pesos), ("size", tamanos),
            ("line-height", OrderedDict([("$type", "number"), ("body", {"$value": tipo["interlineado"]})]))])),
        ("space", espacio),
        ("radius", radios),
        ("border", {"width": OrderedDict([("$type", "dimension"),
                                          ("default", {"$value": dimension(direccion["bordes"]["grosor"])})])}),
        ("motion", OrderedDict([("duration", duraciones),
                                ("easing", OrderedDict([("$type", "cubicBezier"),
                                                        ("standard", {"$value": list(direccion["movimiento"]["curva"])})
                                                        ]))])),
    ])
    documentos = OrderedDict([(TOKENS_BASE, base)])
    for tema, archivo in ((TEMAS[0], TOKENS_CLARO), (TEMAS[1], TOKENS_OSCURO)):
        color = OrderedDict([("$type", "color")])
        for rol, ruta in SEMANTICO_DE_ROL.items():
            _, grupo, nombre = ruta.split(".")
            color.setdefault(grupo, OrderedDict())[nombre] = {"$value": "{palette.%s.%s}" % (tema, rol)}
        documentos[archivo] = OrderedDict([
            ("$description", "Tokens semánticos del tema %s (mismos nombres que el otro tema)." % (
                "claro" if tema == "light" else "oscuro")), ("color", color)])
    documentos[RESOLVER] = resolver_dtcg()
    return documentos


def resolver_dtcg():
    return OrderedDict([
        ("version", DTCG_VERSION),
        ("name", "design"),
        ("description", "Tokens base y un modifier de tema (claro u oscuro), generado por hb-design."),
        ("sets", {"base": {"sources": [{"$ref": TOKENS_BASE}]}}),
        ("modifiers", {"theme": OrderedDict([
            ("contexts", OrderedDict([("light", [{"$ref": TOKENS_CLARO}]), ("dark", [{"$ref": TOKENS_OSCURO}])])),
            ("default", "light")])}),
        ("resolutionOrder", [{"$ref": "#/sets/base"}, {"$ref": "#/modifiers/theme"}]),
    ])


def sembrar_tokens(carpeta, direccion, forzar=False):
    """Escribe los 4 archivos de tokens de la dirección; sin `forzar`, no pisa ninguno. Devuelve las rutas."""
    destino = Path(carpeta) / DIR_TOKENS
    documentos = tokens_semilla(direccion)
    existentes = [n for n in documentos if (destino / n).exists()]
    if existentes and not forzar:
        raise Fallo("Ya existen %s en %s: no los piso. Agrega --forzar para reemplazarlos." % (
            ", ".join(existentes), destino))
    rutas = []
    for nombre, documento in documentos.items():
        escribir_json(destino / nombre, documento)
        rutas.append(destino / nombre)
    return rutas


# ---------------------------------------------------------------------------------------------------------------
# Tokens DTCG: validación

def revisar_estructura(documento, archivo, hallazgos):
    """Nombres, propiedades y la forma token/grupo de un archivo de tokens."""
    if not isinstance(documento, dict):
        hallazgos.error("%s: la raíz debe ser un objeto (un grupo)" % archivo)
        return
    if "$value" in documento:
        hallazgos.error("%s: la raíz no puede ser un token (tiene `$value`)" % archivo)
        return

    def visitar(nodo, ruta):
        nombre = ".".join(ruta)
        if not isinstance(nodo, dict):
            hallazgos.error("%s · %s: no es un token ni un grupo (un token lleva `$value`)" % (archivo, nombre))
            return
        es_token = "$value" in nodo
        for clave, valor in nodo.items():
            if clave.startswith("$"):
                if clave == "$root" and not es_token:
                    visitar(valor, ruta + [clave])
                    continue
                permitidas = PROPIEDADES_TOKEN if es_token else PROPIEDADES_GRUPO
                donde = "%s · %s" % (archivo, nombre) if ruta else archivo
                if clave not in permitidas:
                    hallazgos.aviso("%s: propiedad desconocida `%s` (se ignora)" % (donde, clave))
                elif clave == "$type" and valor not in TIPOS_BASICOS + TIPOS_COMPUESTOS:
                    hallazgos.error("%s: `$type` «%s» no es un tipo DTCG" % (donde, valor))
                elif clave == "$description" and not isinstance(valor, str):
                    hallazgos.error("%s: `$description` es un texto" % donde)
                elif clave == "$deprecated" and not isinstance(valor, (bool, str)):
                    hallazgos.error("%s: `$deprecated` es true, false o un texto" % donde)
                elif clave == "$extensions" and not isinstance(valor, dict):
                    hallazgos.error("%s: `$extensions` es un objeto" % donde)
                elif clave == "$extends":
                    hallazgos.aviso("%s: hb-design no resuelve `$extends`; el grupo se valida tal cual" % donde)
                continue
            hijo = ".".join(ruta + [clave])
            if es_token:
                hallazgos.error("%s · %s: un token no puede tener hijos (`%s`)" % (archivo, nombre, clave))
            elif not clave.strip() or NOMBRE_INVALIDO.search(clave):
                hallazgos.error("%s · %s: nombre inválido «%s» (no puede tener {, } ni .)" % (
                    archivo, hijo, clave))
            else:
                visitar(valor, ruta + [clave])

    visitar(documento, [])


def fusionar(destino, fuente):
    """Une `fuente` sobre `destino`: los grupos se mezclan y un token posterior reemplaza al anterior."""
    for clave, valor in fuente.items():
        previo = destino.get(clave)
        if (isinstance(valor, dict) and "$value" not in valor and isinstance(previo, dict)
                and "$value" not in previo):
            fusionar(previo, valor)
        else:
            destino[clave] = copy.deepcopy(valor)


def aplanar(documento):
    """{ruta: {"valor", "tipo"}} de los tokens de un documento, con el `$type` heredado del grupo."""
    tokens = OrderedDict()

    def visitar(nodo, ruta, tipo):
        if not isinstance(nodo, dict):
            return
        if "$value" in nodo:
            if ruta:
                tokens[".".join(ruta)] = {"valor": nodo["$value"], "tipo": nodo.get("$type") or tipo}
            return
        tipo = nodo.get("$type", tipo)
        for clave, valor in nodo.items():
            if (clave.startswith("$") and clave != "$root") or NOMBRE_INVALIDO.search(clave):
                continue
            visitar(valor, ruta + [clave], tipo)

    visitar(documento, [], None)
    return tokens


def leer_fuente(ruta, cache, hallazgos):
    if ruta not in cache:
        try:
            cache[ruta] = leer_json(ruta)
        except Fallo as fallo:
            hallazgos.error(str(fallo))
            cache[ruta] = None
        else:
            if cache[ruta] is None:
                hallazgos.error("Falta %s." % ruta.name)
    return cache[ruta]


def fuentes_de(lista_fuentes, dir_tokens, cache, hallazgos, donde):
    """[(archivo, documento)] de las `sources` de un set o de un contexto del resolver."""
    resultado = []
    if not isinstance(lista_fuentes, list):
        hallazgos.error("%s: `sources` debe ser una lista" % donde)
        return resultado
    for fuente in lista_fuentes:
        if isinstance(fuente, dict) and set(fuente) == {"$ref"}:
            referencia = fuente["$ref"]
            if not isinstance(referencia, str) or "#" in referencia or not referencia.strip():
                hallazgos.error("%s: `$ref` «%s» no se admite (usa la ruta de un archivo de tokens)" % (
                    donde, referencia))
                continue
            ruta = (dir_tokens / referencia).resolve()
            documento = leer_fuente(ruta, cache, hallazgos)
            if documento is not None:
                resultado.append((relativa(ruta, dir_tokens), documento))
        elif isinstance(fuente, dict):
            resultado.append(("%s (en línea)" % donde, fuente))
        else:
            hallazgos.error("%s: cada fuente es {\"$ref\": \"archivo\"} o un grupo de tokens en línea" % donde)
    return resultado


def capas_por_tema(dir_tokens, hallazgos):
    """({tema: [(archivo, documento, es_tema)]}, descripción del origen) desde el resolver o los tres archivos."""
    cache = {}
    ruta_resolver = dir_tokens / RESOLVER
    if not ruta_resolver.is_file():
        base = leer_fuente((dir_tokens / TOKENS_BASE).resolve(), cache, hallazgos)
        capas = {}
        for tema, archivo in ((TEMAS[0], TOKENS_CLARO), (TEMAS[1], TOKENS_OSCURO)):
            documento = leer_fuente((dir_tokens / archivo).resolve(), cache, hallazgos)
            capas[tema] = ([(TOKENS_BASE, base, False)] if base is not None else []) + (
                [(archivo, documento, True)] if documento is not None else [])
        return capas, "%s/{%s,%s,%s}" % (DIR_TOKENS, TOKENS_BASE, TOKENS_CLARO, TOKENS_OSCURO)
    origen = "%s/%s" % (DIR_TOKENS, RESOLVER)
    try:
        resolver_ = leer_json(ruta_resolver)
    except Fallo as fallo:
        hallazgos.error(str(fallo))
        return {}, origen
    if not isinstance(resolver_, dict):
        hallazgos.error("%s: la raíz debe ser un objeto" % RESOLVER)
        return {}, origen
    if resolver_.get("version") != DTCG_VERSION:
        hallazgos.error("%s: `version` debe ser \"%s\" (es %r)" % (RESOLVER, DTCG_VERSION, resolver_.get("version")))
    orden_ = resolver_.get("resolutionOrder")
    if not isinstance(orden_, list) or not orden_:
        hallazgos.error("%s: falta `resolutionOrder` (lista con los sets y el modifier de tema)" % RESOLVER)
        return {}, origen
    sets = resolver_.get("sets") or {}
    modifiers = resolver_.get("modifiers") or {}
    entradas, hay_tema = [], False
    for entrada in orden_:
        if isinstance(entrada, dict) and set(entrada) == {"$ref"}:
            coincide = re.match(r"^#/(sets|modifiers)/([^/]+)$", str(entrada["$ref"]))
            if not coincide:
                hallazgos.error("%s: `resolutionOrder` admite #/sets/<nombre> o #/modifiers/<nombre>, no «%s»" % (
                    RESOLVER, entrada["$ref"]))
                continue
            clase, nombre = coincide.groups()
            objeto = (sets if clase == "sets" else modifiers).get(nombre)
            if not isinstance(objeto, dict):
                hallazgos.error("%s: `resolutionOrder` apunta a %s, que no existe" % (RESOLVER, entrada["$ref"]))
                continue
        elif isinstance(entrada, dict) and entrada.get("type") in ("set", "modifier"):
            clase, nombre, objeto = entrada["type"] + "s", entrada.get("name") or "(en línea)", entrada
        else:
            hallazgos.error("%s: cada elemento de `resolutionOrder` es {\"$ref\": \"#/sets/…\"} o un set o modifier "
                            "en línea" % RESOLVER)
            continue
        donde = "%s · %s/%s" % (RESOLVER, clase, nombre)
        if clase == "sets":
            entradas.append(("set", fuentes_de(objeto.get("sources"), dir_tokens, cache, hallazgos, donde)))
            continue
        contextos = objeto.get("contexts")
        if not isinstance(contextos, dict) or not contextos:
            hallazgos.error("%s: falta `contexts`" % donde)
            continue
        defecto = objeto.get("default")
        if defecto is not None and defecto not in contextos:
            hallazgos.error("%s: `default` «%s» no es uno de sus contextos" % (donde, defecto))
        if not hay_tema and all(t in contextos for t in TEMAS):
            hay_tema = True
            if defecto is None:
                hallazgos.aviso("%s: sin `default` (se recomienda \"light\")" % donde)
            entradas.append(("tema", {t: fuentes_de(contextos[t], dir_tokens, cache, hallazgos, "%s/%s" % (donde, t))
                                      for t in TEMAS}))
        elif defecto in contextos:
            hallazgos.aviso("%s: no es el tema; se usa su contexto «%s»" % (donde, defecto))
            entradas.append(("set", fuentes_de(contextos[defecto], dir_tokens, cache, hallazgos, donde)))
        else:
            hallazgos.error("%s: no tiene los contextos light y dark ni un `default`" % donde)
    if not hay_tema:
        hallazgos.error("%s: falta un modifier con los contextos light y dark (el tema)" % RESOLVER)
    capas = {tema: [] for tema in TEMAS}
    for clase, contenido in entradas:
        for tema in TEMAS:
            fuentes = contenido if clase == "set" else contenido[tema]
            capas[tema].extend((archivo, documento, clase == "tema") for archivo, documento in fuentes)
    return capas, origen


def problema_forma(tipo, valor):
    """Qué le falta a un valor para ser del tipo DTCG `tipo` (None si está bien)."""
    if tipo == "color":
        if not isinstance(valor, dict):
            return "un color es un objeto {colorSpace, components, alpha, hex}"
        if valor.get("colorSpace") not in ESPACIOS_COLOR:
            return "colorSpace «%s» no es válido" % valor.get("colorSpace")
        componentes = valor.get("components")
        if not isinstance(componentes, list) or len(componentes) != 3:
            return "`components` lleva 3 valores"
        if not all(es_numero(c) or c == "none" for c in componentes):
            return "cada componente es un número o \"none\""
        if valor["colorSpace"] == "srgb" and not all(c == "none" or 0 <= c <= 1 for c in componentes):
            return "en srgb cada componente va de 0 a 1"
        if "alpha" in valor and (not es_numero(valor["alpha"]) or not 0 <= valor["alpha"] <= 1):
            return "`alpha` va de 0 a 1"
        if "hex" in valor and not (isinstance(valor["hex"], str) and HEX6.match(valor["hex"])):
            return "`hex` va como #rrggbb (6 dígitos)"
        return None
    if tipo in ("dimension", "duration"):
        unidades = ("px", "rem") if tipo == "dimension" else ("ms", "s")
        if es_numero(valor) or isinstance(valor, str):
            return "%s sin unidad: va como {\"value\": n, \"unit\": \"%s\"}" % (
                "dimensión" if tipo == "dimension" else "duración", unidades[0])
        if not isinstance(valor, dict) or not es_numero(valor.get("value")):
            return "va como {\"value\": n, \"unit\": \"%s\"}" % unidades[0]
        if "unit" not in valor:
            return "%s sin unidad (`unit` es obligatoria, también en 0: %s)" % (
                "dimensión" if tipo == "dimension" else "duración", " o ".join(unidades))
        if valor["unit"] not in unidades:
            return "`unit` es %s (no «%s»)" % (" o ".join(unidades), valor["unit"])
        if tipo == "duration" and valor["value"] < 0:
            return "una duración no es negativa"
        return None
    if tipo == "fontFamily":
        if isinstance(valor, str) and valor.strip():
            return None
        if isinstance(valor, list) and valor and all(isinstance(v, str) and v.strip() for v in valor):
            return None
        return "una familia es un texto o una lista de textos"
    if tipo == "fontWeight":
        if es_numero(valor) and 1 <= valor <= 1000:
            return None
        if isinstance(valor, str) and valor in ALIAS_PESO:
            return None
        return "un peso es un número de 1 a 1000 o un alias como \"bold\" (en minúsculas)"
    if tipo == "cubicBezier":
        if not (isinstance(valor, list) and len(valor) == 4 and all(es_numero(v) for v in valor)):
            return "una curva es [x1, y1, x2, y2]"
        if not (0 <= valor[0] <= 1 and 0 <= valor[2] <= 1):
            return "en una curva, x1 y x2 van de 0 a 1"
        return None
    if tipo == "number":
        return None if es_numero(valor) else "va un número"
    return None


def a_px(valor):
    """Una dimensión DTCG en px (1 rem = 16 px)."""
    return valor["value"] * (16 if valor.get("unit") == "rem" else 1)


def resolver_tema(tema, capas, hallazgos):
    """Une las capas de un tema y resuelve sus alias. Devuelve ({ruta: info}, nombres del tema)."""
    unido, origen, nombres_tema = OrderedDict(), {}, set()
    for archivo, documento, es_tema in capas:
        if not isinstance(documento, dict):
            continue
        fusionar(unido, documento)
        for ruta in aplanar(documento):
            origen[ruta] = ("tema" if es_tema else "base", archivo)
            if es_tema:
                nombres_tema.add(ruta)
    tokens = aplanar(unido)
    resueltos, estado, ciclos = OrderedDict(), {}, set()

    def donde(ruta):
        return ("%s · %s" % (tema, ruta)) if origen.get(ruta, ("base",))[0] == "tema" else ruta

    def fallar(ruta, texto):
        hallazgos.error("%s: %s" % (donde(ruta), texto))
        return (False, None, None)

    def resolver_token(ruta, cadena):
        if estado.get(ruta) == "listo":
            return True
        if estado.get(ruta) == "roto":
            return False
        if estado.get(ruta) == "visitando":
            ciclo = cadena[cadena.index(ruta):] + [ruta]
            clave = frozenset(ciclo)
            if clave not in ciclos:
                ciclos.add(clave)
                hallazgos.error("%s: ciclo de alias %s" % (donde(ciclo[0]), " → ".join(ciclo)))
            return False
        estado[ruta] = "visitando"
        info = tokens[ruta]
        bien, valor, tipo_destino = resolver_valor(info["valor"], ruta, cadena + [ruta])
        if not bien:
            estado[ruta] = "roto"
            return False
        tipo = info["tipo"] or tipo_destino
        if tipo is None:
            estado[ruta] = "roto"
            fallar(ruta, "no tiene `$type` (ni propio, ni de su grupo, ni del token al que apunta)")
            return False
        if info["tipo"] and tipo_destino and info["tipo"] != tipo_destino:
            estado[ruta] = "roto"
            fallar(ruta, "es de tipo %s pero apunta a un token de tipo %s" % (info["tipo"], tipo_destino))
            return False
        alias_puro = tipo_destino is not None
        if tipo not in TIPOS_BASICOS + TIPOS_COMPUESTOS:
            estado[ruta] = "roto"
            fallar(ruta, "`$type` «%s» no es un tipo DTCG" % tipo)
            return False
        if tipo in TIPOS_COMPUESTOS:
            hallazgos.aviso("%s: tipo compuesto %s, no se valida su forma ni se traduce" % (donde(ruta), tipo))
        elif not alias_puro:
            problema = problema_forma(tipo, valor)
            if problema:
                estado[ruta] = "roto"
                fallar(ruta, problema)
                return False
        if tipo == "color" and isinstance(valor, dict):
            try:
                color_rgba(valor)
            except Fallo as fallo:
                hallazgos.aviso("%s: %s" % (donde(ruta), fallo))
            if valor.get("colorSpace") == "srgb" and isinstance(valor.get("hex"), str) and HEX6.match(valor["hex"]):
                componentes = [0 if c == "none" else c for c in valor["components"]]
                if any(abs(a - b) > 1.5 / 255 for a, b in zip(componentes, color_rgba(valor["hex"])[:3])):
                    hallazgos.aviso("%s: `hex` %s no coincide con `components`" % (donde(ruta), valor["hex"]))
        resueltos[ruta] = {"tipo": tipo, "valor": valor, "origen": origen.get(ruta, ("base", ""))[0],
                           "archivo": origen.get(ruta, ("", ""))[1]}
        estado[ruta] = "listo"
        return True

    def resolver_valor(valor, ruta, cadena):
        """(bien, valor resuelto, tipo del destino si el valor entero es un alias)."""
        if isinstance(valor, str):
            coincide = ALIAS.match(valor.strip())
            if not coincide:
                return (True, valor, None)
            destino = coincide.group(1)
            if destino not in tokens:
                return fallar(ruta, "alias a {%s}, que no existe" % destino)
            if not resolver_token(destino, cadena):
                return (False, None, None)
            return (True, copy.deepcopy(resueltos[destino]["valor"]), resueltos[destino]["tipo"])
        if isinstance(valor, dict) and set(valor) == {"$ref"}:
            return resolver_puntero(valor["$ref"], ruta, cadena)
        if isinstance(valor, dict):
            salida = OrderedDict()
            for clave, interno in valor.items():
                bien, resuelto, _ = resolver_valor(interno, ruta, cadena) if isinstance(interno, (dict, list)) else (
                    True, interno, None)
                if not bien:
                    return (False, None, None)
                salida[clave] = resuelto
            return (True, salida, None)
        if isinstance(valor, list):
            salida = []
            for interno in valor:
                bien, resuelto, _ = resolver_valor(interno, ruta, cadena) if isinstance(interno, (dict, list)) else (
                    True, interno, None)
                if not bien:
                    return (False, None, None)
                salida.append(resuelto)
            return (True, salida, None)
        return (True, valor, None)

    def resolver_puntero(referencia, ruta, cadena):
        if not isinstance(referencia, str) or not referencia.startswith("#/"):
            return fallar(ruta, "`$ref` «%s» no se admite: usa un puntero #/… dentro de los tokens" % referencia)
        partes = [p.replace("~1", "/").replace("~0", "~") for p in referencia[2:].split("/")]
        for corte in range(len(partes), 0, -1):
            candidato = ".".join(partes[:corte])
            if candidato not in tokens:
                continue
            resto = partes[corte:]
            if resto and resto[0] == "$value":
                resto = resto[1:]
            elif resto:
                return fallar(ruta, "`$ref` %s entra a un token sin pasar por $value" % referencia)
            if not resolver_token(candidato, cadena):
                return (False, None, None)
            valor = copy.deepcopy(resueltos[candidato]["valor"])
            for parte in resto:
                if isinstance(valor, list) and parte.isdigit() and int(parte) < len(valor):
                    valor = valor[int(parte)]
                elif isinstance(valor, dict) and parte in valor:
                    valor = valor[parte]
                else:
                    return fallar(ruta, "`$ref` %s no existe dentro del valor" % referencia)
            return (True, valor, None if resto else resueltos[candidato]["tipo"])
        return fallar(ruta, "`$ref` %s no apunta a ningún token" % referencia)

    for ruta in tokens:
        resolver_token(ruta, [])
    return resueltos, nombres_tema


def direccion_de_tokens(carpeta, datos, hallazgos):
    """La dirección con la que se comparan las escalas: la elegida en el registro o la que anotó la semilla."""
    identificador = direccion_elegida(datos)
    if not identificador:
        base = leer_json(Path(carpeta) / DIR_TOKENS / TOKENS_BASE) if (
            Path(carpeta) / DIR_TOKENS / TOKENS_BASE).is_file() else None
        extension = obtener(base, "$extensions") if isinstance(base, dict) else None
        identificador = obtener(extension, EXTENSION + ".direccion") if isinstance(extension, dict) else None
    if not identificador:
        return None
    try:
        return direccion_valida(carpeta, identificador)
    except Fallo as fallo:
        hallazgos.aviso("No uso la dirección %s para las escalas (%s): reviso solo que crezcan." % (
            identificador, fallo))
        return None


def validar_tokens(carpeta, datos=None):
    """Valida los tokens de `<carpeta>/tokens`. Devuelve (errores, avisos, resueltos_por_tema).

    resueltos_por_tema = {"light": {ruta: {"tipo", "valor", "origen": "base"|"tema", "archivo"}}, "dark": {…}}, con
    los alias ya resueltos. `datos` es el registro (para los pares de `tokens --par` y la dirección elegida)."""
    carpeta, datos = Path(carpeta), datos or {}
    dir_tokens = carpeta / DIR_TOKENS
    hallazgos = Hallazgos()
    if not dir_tokens.is_dir():
        hallazgos.error("No hay tokens en %s: siémbralos con `tokens --semilla` o escríbelos a mano." % dir_tokens)
        return hallazgos.errores, hallazgos.avisos, {}
    capas, _ = capas_por_tema(dir_tokens, hallazgos)
    vistos = set()
    for tema in TEMAS:
        for archivo, documento, _ in capas.get(tema, []):
            if archivo not in vistos:
                vistos.add(archivo)
                revisar_estructura(documento, archivo, hallazgos)
    if not capas:
        return hallazgos.errores, hallazgos.avisos, {}
    resueltos, nombres = {}, {}
    for tema in TEMAS:
        resueltos[tema], nombres[tema] = resolver_tema(tema, capas[tema], hallazgos)
    solo_claro = sorted(nombres["light"] - nombres["dark"])
    solo_oscuro = sorted(nombres["dark"] - nombres["light"])
    if solo_claro or solo_oscuro:
        hallazgos.error("light y dark deben tener los mismos nombres: %s" % "; ".join(
            texto for texto in ("solo en light: %s" % ", ".join(solo_claro) if solo_claro else "",
                                "solo en dark: %s" % ", ".join(solo_oscuro) if solo_oscuro else "") if texto))
    for tema in TEMAS:
        for ruta in SEMANTICOS:
            info = resueltos[tema].get(ruta)
            if ruta not in aplanar_nombres(capas[tema]):
                hallazgos.error("%s · falta el token semántico %s" % (tema, ruta))
            elif info is not None and info["tipo"] != "color":
                hallazgos.error("%s · %s: debe ser un color (es %s)" % (tema, ruta, info["tipo"]))
    for requisito in BASE_MINIMA:
        presentes = resueltos["light"]
        if not any(r == requisito or (requisito.endswith(".") and r.startswith(requisito)) for r in presentes):
            hallazgos.aviso("falta %s en los tokens base" % (requisito + "*" if requisito.endswith(".") else requisito))
    pares = [(f, b, m, False) for f, b, m in PARES_TOKENS] + [
        (p.get("fg"), p.get("bg"), p.get("minimo", MINIMO_TEXTO), True) for p in (datos.get("pares") or [])
        if isinstance(p, dict)]
    medidos = 0
    for tema in TEMAS:
        for frente, fondo, minimo, registrado in pares:
            info_f, info_b = resueltos[tema].get(frente), resueltos[tema].get(fondo)
            if info_f is None or info_b is None:
                if registrado:
                    faltan = [r for r, i in ((frente, info_f), (fondo, info_b)) if i is None]
                    hallazgos.error("%s · par %s sobre %s: no existe %s" % (tema, frente, fondo, ", ".join(faltan)))
                continue
            if info_f["tipo"] != "color" or info_b["tipo"] != "color":
                hallazgos.error("%s · par %s sobre %s: los dos tokens deben ser colores" % (tema, frente, fondo))
                continue
            try:
                relacion = relacion_contraste(info_f["valor"], info_b["valor"])
            except Fallo as fallo:
                hallazgos.error("%s · par %s sobre %s: %s" % (tema, frente, fondo, fallo))
                continue
            medidos += 1
            if relacion < minimo:
                hallazgos.error("%s · %s sobre %s: contraste %s:1, mínimo %s" % (
                    tema, frente, fondo, cifra(relacion), num(minimo)))
    direccion = direccion_de_tokens(carpeta, datos, hallazgos)
    for tema in TEMAS:
        revisar_escalas(tema, resueltos[tema], direccion, hallazgos)
    return hallazgos.errores, hallazgos.avisos, resueltos


def aplanar_nombres(capas):
    nombres = set()
    for _, documento, _ in capas:
        if isinstance(documento, dict):
            nombres.update(aplanar(documento))
    return nombres


def revisar_escalas(tema, resueltos, direccion, hallazgos):
    """font.size.* en la escala de la dirección (±1 px) o creciendo con el nombre; space.* múltiplos de la base."""
    def donde(ruta):
        return ("%s · %s" % (tema, ruta)) if resueltos[ruta]["origen"] == "tema" else ruta

    tamanos = OrderedDict((ruta[len("font.size."):], ruta) for ruta, info in resueltos.items()
                          if ruta.startswith("font.size.") and info["tipo"] == "dimension")
    if direccion:
        tipo = direccion["tipografia"]
        escala = tallas_de(tipo["base"], tipo["razon"])
        todos = [px for _, px in escala_tipo(tipo["base"], tipo["razon"], -6, 14)]
        for nombre, ruta in tamanos.items():
            px = a_px(resueltos[ruta]["valor"])
            if nombre in escala:
                if abs(px - escala[nombre]) > 1:
                    hallazgos.error("%s: %s px, la escala de la dirección %s da %d px (±1)" % (
                        donde(ruta), num(px), direccion["id"], escala[nombre]))
            elif min(abs(px - t) for t in todos) > 1:
                hallazgos.error("%s: %s px no está en la escala de la dirección %s (base %s, razón %s)" % (
                    donde(ruta), num(px), direccion["id"], num(tipo["base"]), num(tipo["razon"])))
    else:
        conocidos = sorted((ORDEN_TALLAS.index(n), n) for n in tamanos if n in ORDEN_TALLAS)
        for (_, menor), (_, mayor) in zip(conocidos, conocidos[1:]):
            px_menor, px_mayor = (a_px(resueltos[tamanos[n]]["valor"]) for n in (menor, mayor))
            if px_mayor <= px_menor:
                hallazgos.error("%s: %s px no crece respecto de font.size.%s (%s px)" % (
                    donde(tamanos[mayor]), num(px_mayor), menor, num(px_menor)))
    base = direccion["espaciado"]["base"] if direccion else None
    if base is None and resueltos.get("space.1", {}).get("tipo") == "dimension":
        base = a_px(resueltos["space.1"]["valor"])
    espacios = [ruta for ruta, info in resueltos.items() if ruta.startswith("space.") and info["tipo"] == "dimension"]
    if espacios and not base:
        hallazgos.aviso("sin dirección ni space.1 no puedo comprobar que space.* sean múltiplos de la base")
        return
    for ruta in espacios:
        px = a_px(resueltos[ruta]["valor"])
        if abs(px / base - round(px / base)) > 1e-6:
            hallazgos.error("%s: %s px no es múltiplo de la base %s px" % (donde(ruta), num(px), num(base)))


def imprimir_validacion(errores, avisos, resueltos):
    for error in errores:
        print("✖ %s" % error)
    for aviso in avisos:
        print("⚠ %s" % aviso)
    if not errores and resueltos:
        base = sum(1 for info in resueltos["light"].values() if info["origen"] == "base")
        tema = sum(1 for info in resueltos["light"].values() if info["origen"] == "tema")
        print("✔ Tokens válidos: %d en base y %d por tema (light y dark), con los pares AA en cada tema." % (
            base, tema))


# ---------------------------------------------------------------------------------------------------------------
# Tokens DTCG: traducción al stack

def segmentos(ruta):
    return [s for s in re.split(r"[^A-Za-z0-9]+", ruta.replace("$root", "root")) if s]


def pascal(ruta):
    return "".join(s[:1].upper() + s[1:] for s in segmentos(ruta))


def camel(ruta):
    nombre = pascal(ruta)
    return nombre[:1].lower() + nombre[1:]


def nombre_color(ruta, estilo):
    """El identificador de un color de tema sin el prefijo `color.` (textDefault), salvo que choque."""
    corto = ruta[len("color."):] if ruta.startswith("color.") else ruta
    nombre = estilo(corto)
    if not nombre or nombre[0].isdigit() or nombre.lower() in RESERVADAS:
        nombre = estilo(ruta)
    return nombre


def peso_numero(valor):
    return int(valor) if es_numero(valor) else ALIAS_PESO[valor]


def lista_familias(valor):
    return [valor] if isinstance(valor, str) else list(valor)


def css_valor(tipo, valor):
    if tipo == "color":
        return css_color(color_rgba(valor))
    if tipo in ("dimension", "duration"):
        return "%s%s" % (num(valor["value"]), valor["unit"])
    if tipo == "cubicBezier":
        return "cubic-bezier(%s)" % ", ".join(num(v) for v in valor)
    if tipo == "fontFamily":
        return ", ".join(f if f in FAMILIAS_GENERICAS else '"%s"' % f.replace("\\", "\\\\").replace('"', '\\"')
                         for f in lista_familias(valor))
    if tipo == "fontWeight":
        return str(peso_numero(valor))
    if tipo == "number":
        return num(valor)
    return None


def separar(resueltos):
    """(compartidos, claro, oscuro): los tokens sin tema (sin los primitivos palette.*) y los de cada tema."""
    compartidos = [(r, i) for r, i in resueltos["light"].items() if i["origen"] == "base"
                   and not r.startswith("palette.")]
    claro = [(r, i) for r, i in resueltos["light"].items() if i["origen"] == "tema"]
    oscuro = [(r, resueltos["dark"][r]) for r, _ in claro if r in resueltos["dark"]]
    return compartidos, claro, oscuro


def unicos(nombres, lenguaje):
    vistos = {}
    for ruta, nombre in nombres:
        if nombre in vistos and vistos[nombre] != ruta:
            raise Fallo("En %s, %s y %s dan el mismo nombre «%s»: renombra uno de los dos tokens." % (
                lenguaje, vistos[nombre], ruta, nombre))
        vistos[nombre] = ruta


def generar_css(resueltos, fuente):
    compartidos, claro, oscuro = separar(resueltos)

    def bloque(selector, tokens, sangria="  "):
        lineas = []
        for ruta, info in tokens:
            valor = css_valor(info["tipo"], info["valor"])
            nombre = "--" + "-".join(segmentos(ruta))
            lineas.append("%s%s: %s;" % (sangria, nombre, valor) if valor is not None else
                          "%s/* %s: tipo %s, no se traduce */" % (sangria, nombre, info["tipo"]))
        return "%s {\n%s\n%s}" % (selector, "\n".join(lineas), sangria[:-2])

    unicos([(r, "-".join(segmentos(r))) for r, _ in compartidos + claro], "CSS")
    partes = [
        "/* %s desde %s: no lo edites a mano. Vuelve a generarlo con `diseno.py tokens --traducir css`. */" % (
            MARCA_GENERADO, fuente),
        "/* Tema: claro por defecto; oscuro con prefers-color-scheme o con data-theme=\"dark\" en un ancestro. */",
        bloque(":root", compartidos + claro).replace("{\n", "{\n  color-scheme: light dark;\n", 1),
        bloque('[data-theme="light"]', claro).replace("{\n", "{\n  color-scheme: light;\n", 1),
        "@media (prefers-color-scheme: dark) {\n%s\n}" % bloque(':root:not([data-theme="light"])', oscuro, "    "),
        bloque('[data-theme="dark"]', oscuro).replace("{\n", "{\n  color-scheme: dark;\n", 1),
    ]
    return "\n\n".join(partes) + "\n"


def texto_kotlin(texto):
    return '"%s"' % texto.replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$")


def texto_swift(texto):
    return '"%s"' % texto.replace("\\", "\\\\").replace('"', '\\"')


def texto_dart(texto):
    return "'%s'" % texto.replace("\\", "\\\\").replace("'", "\\'").replace("$", "\\$")


def flotante(valor, sufijo=""):
    texto = num(valor)
    return texto + sufijo if sufijo else (texto if "." in texto else texto + ".0")


def generar_compose(resueltos, fuente):
    compartidos, claro, oscuro = separar(resueltos)
    imports, cuerpo = set(), []

    def colores(objeto, tokens):
        lineas = []
        for ruta, info in tokens:
            nombre = nombre_color(ruta, pascal)
            if info["tipo"] == "color":
                imports.add("androidx.compose.ui.graphics.Color")
                lineas.append("    val %s = Color(%s)" % (nombre, argb(color_rgba(info["valor"]))))
            else:
                lineas.append("    // %s: tipo %s, no se traduce" % (ruta, info["tipo"]))
        return "object %s {\n%s\n}" % (objeto, "\n".join(lineas))

    unicos([(r, nombre_color(r, pascal)) for r, _ in claro], "Compose")
    unicos([(r, pascal(r)) for r, _ in compartidos], "Compose")
    cuerpo.append(colores("LightColors", claro))
    cuerpo.append(colores("DarkColors", oscuro))
    lineas = []
    for ruta, info in compartidos:
        nombre, tipo, valor = pascal(ruta), info["tipo"], info["valor"]
        if tipo == "color":
            imports.add("androidx.compose.ui.graphics.Color")
            lineas.append("    val %s = Color(%s)" % (nombre, argb(color_rgba(valor))))
        elif tipo == "dimension":
            unidad = "sp" if ruta.startswith("font.") else "dp"
            imports.add("androidx.compose.ui.unit.%s" % unidad)
            lineas.append("    val %s = %s.%s" % (nombre, num(a_px(valor)), unidad))
        elif tipo == "duration":
            ms = valor["value"] * (1000 if valor["unit"] == "s" else 1)
            lineas.append("    const val %s = %d // ms" % (nombre, redondear(ms)))
        elif tipo == "cubicBezier":
            imports.add("androidx.compose.animation.core.CubicBezierEasing")
            lineas.append("    val %s = CubicBezierEasing(%s)" % (nombre, ", ".join(flotante(v, "f") for v in valor)))
        elif tipo == "fontWeight":
            imports.add("androidx.compose.ui.text.font.FontWeight")
            lineas.append("    val %s = FontWeight(%d)" % (nombre, peso_numero(valor)))
        elif tipo == "fontFamily":
            lineas.append("    // Familias en orden de preferencia: cárgalas como FontFamily en el tema")
            lineas.append("    val %s = listOf(%s)" % (nombre, ", ".join(texto_kotlin(f)
                                                                    for f in lista_familias(valor))))
        elif tipo == "number":
            lineas.append("    const val %s = %s" % (nombre, flotante(valor, "f")))
        else:
            lineas.append("    // %s: tipo %s, no se traduce" % (ruta, tipo))
    cuerpo.append("object DesignTokens {\n%s\n}" % "\n".join(lineas))
    cabecera = ("// %s desde %s: no lo edites a mano.\n// Vuelve a generarlo con `diseno.py tokens --traducir compose`."
                "\n// Colores: LightColors y DarkColors (elige con isSystemInDarkTheme()); el resto, en DesignTokens."
                % (MARCA_GENERADO, fuente))
    return "%s\npackage design.tokens\n\n%s\n\n%s\n" % (
        cabecera, "\n".join("import %s" % i for i in sorted(imports)), "\n\n".join(cuerpo))


SWIFT_DINAMICO = """    /// Un color que cambia con el modo claro u oscuro sin un catálogo de assets.
    static func dinamico(_ claro: UInt32, _ oscuro: UInt32) -> Color {
        #if os(watchOS)
        return color(oscuro)
        #elseif canImport(UIKit)
        return Color(UIColor { rasgos in
            let c = componentes(rasgos.userInterfaceStyle == .dark ? oscuro : claro)
            return UIColor(red: c.r, green: c.g, blue: c.b, alpha: c.a)
        })
        #elseif canImport(AppKit)
        return Color(NSColor(name: nil) { apariencia in
            let esOscuro = apariencia.bestMatch(from: [.aqua, .darkAqua]) == .darkAqua
            let c = componentes(esOscuro ? oscuro : claro)
            return NSColor(srgbRed: c.r, green: c.g, blue: c.b, alpha: c.a)
        })
        #else
        return color(claro)
        #endif
    }

    /// Un color fijo desde 0xAARRGGBB.
    static func color(_ argb: UInt32) -> Color {
        let c = componentes(argb)
        return Color(.sRGB, red: Double(c.r), green: Double(c.g), blue: Double(c.b), opacity: Double(c.a))
    }

    private static func componentes(_ argb: UInt32) -> (r: CGFloat, g: CGFloat, b: CGFloat, a: CGFloat) {
        (CGFloat((argb >> 16) & 0xFF) / 255, CGFloat((argb >> 8) & 0xFF) / 255, CGFloat(argb & 0xFF) / 255,
         CGFloat((argb >> 24) & 0xFF) / 255)
    }"""


def generar_swiftui(resueltos, fuente):
    compartidos, claro, oscuro = separar(resueltos)
    unicos([(r, nombre_color(r, camel)) for r, _ in claro], "SwiftUI")
    unicos([(r, camel(r)) for r, _ in compartidos], "SwiftUI")
    oscuros = dict(oscuro)
    colores, fijos_claro, fijos_oscuro, lineas = [], [], [], []
    for ruta, info in claro:
        nombre = nombre_color(ruta, camel)
        if info["tipo"] != "color" or ruta not in oscuros:
            colores.append("        // %s: tipo %s, no se traduce" % (ruta, info["tipo"]))
            continue
        valor_claro, valor_oscuro = argb(color_rgba(info["valor"])), argb(color_rgba(oscuros[ruta]["valor"]))
        colores.append("        static let %s = dinamico(%s, %s)" % (nombre, valor_claro, valor_oscuro))
        fijos_claro.append("        static let %s = color(%s)" % (nombre, valor_claro))
        fijos_oscuro.append("        static let %s = color(%s)" % (nombre, valor_oscuro))
    for ruta, info in compartidos:
        nombre, tipo, valor = camel(ruta), info["tipo"], info["valor"]
        if tipo == "color":
            lineas.append("    static let %s = color(%s)" % (nombre, argb(color_rgba(valor))))
        elif tipo == "dimension":
            lineas.append("    static let %s: CGFloat = %s" % (nombre, num(a_px(valor))))
        elif tipo == "duration":
            segundos = valor["value"] / (1 if valor["unit"] == "s" else 1000.0)
            lineas.append("    static let %s: Double = %s // segundos" % (nombre, flotante(segundos)))
        elif tipo == "cubicBezier":
            lineas.append("    /// Úsala con Animation.timingCurve(c.0, c.1, c.2, c.3, duration: …)")
            lineas.append("    static let %s: (Double, Double, Double, Double) = (%s)" % (
                nombre, ", ".join(flotante(v) for v in valor)))
        elif tipo == "fontWeight":
            lineas.append("    static let %s: Int = %d" % (nombre, peso_numero(valor)))
        elif tipo == "fontFamily":
            lineas.append("    static let %s: [String] = [%s]" % (nombre, ", ".join(
                texto_swift(f) for f in lista_familias(valor))))
        elif tipo == "number":
            lineas.append("    static let %s: Double = %s" % (nombre, flotante(valor)))
        else:
            lineas.append("    // %s: tipo %s, no se traduce" % (ruta, tipo))
    return """// %s desde %s: no lo edites a mano.
// Vuelve a generarlo con `diseno.py tokens --traducir swiftui`.
// Requisitos: iOS 13, tvOS 13 o macOS 10.15 (o más recientes). Los colores de DesignTokens.Colors cambian con el
// modo claro u oscuro con UIColor o NSColor dinámicos, sin catálogo de assets; en watchOS se usa el tema oscuro.
import SwiftUI
#if canImport(UIKit)
import UIKit
#elseif canImport(AppKit)
import AppKit
#endif

enum DesignTokens {
%s

    /// Colores que siguen el modo claro u oscuro del sistema.
    enum Colors {
%s
    }

    /// Los colores del tema claro, fijos.
    enum LightColors {
%s
    }

    /// Los colores del tema oscuro, fijos.
    enum DarkColors {
%s
    }

%s
}
""" % (MARCA_GENERADO, fuente, SWIFT_DINAMICO, "\n".join(colores), "\n".join(fijos_claro),
       "\n".join(fijos_oscuro), "\n".join(lineas))


def generar_flutter(resueltos, fuente):
    compartidos, claro, oscuro = separar(resueltos)
    unicos([(r, nombre_color(r, camel)) for r, _ in claro], "Flutter")
    unicos([(r, camel(r)) for r, _ in compartidos], "Flutter")

    def colores(clase, tokens):
        lineas = []
        for ruta, info in tokens:
            if info["tipo"] == "color":
                lineas.append("  static const Color %s = Color(%s);" % (nombre_color(ruta, camel),
                                                                       argb(color_rgba(info["valor"]))))
            else:
                lineas.append("  // %s: tipo %s, no se traduce" % (ruta, info["tipo"]))
        return "class %s {\n  %s._();\n\n%s\n}" % (clase, clase, "\n".join(lineas))

    lineas = []
    for ruta, info in compartidos:
        nombre, tipo, valor = camel(ruta), info["tipo"], info["valor"]
        if tipo == "color":
            lineas.append("  static const Color %s = Color(%s);" % (nombre, argb(color_rgba(valor))))
        elif tipo == "dimension":
            lineas.append("  static const double %s = %s;" % (nombre, flotante(a_px(valor))))
        elif tipo == "duration":
            ms = valor["value"] * (1000 if valor["unit"] == "s" else 1)
            lineas.append("  static const Duration %s = Duration(milliseconds: %d);" % (nombre, redondear(ms)))
        elif tipo == "cubicBezier":
            lineas.append("  static const Cubic %s = Cubic(%s);" % (nombre, ", ".join(flotante(v) for v in valor)))
        elif tipo == "fontWeight":
            peso = min(900, max(100, int(round(peso_numero(valor) / 100.0)) * 100))
            lineas.append("  static const FontWeight %s = FontWeight.w%d;" % (nombre, peso))
        elif tipo == "fontFamily":
            lineas.append("  static const List<String> %s = <String>[%s];" % (nombre, ", ".join(
                texto_dart(f) for f in lista_familias(valor))))
        elif tipo == "number":
            lineas.append("  static const double %s = %s;" % (nombre, flotante(valor)))
        else:
            lineas.append("  // %s: tipo %s, no se traduce" % (ruta, tipo))
    return ("// %s desde %s: no lo edites a mano.\n// Vuelve a generarlo con `diseno.py tokens --traducir flutter`.\n"
            "// Colores: LightColors y DarkColors (elige con Theme.of(context).brightness); el resto, en DesignTokens."
            "\nimport 'package:flutter/widgets.dart';\n\n%s\n\n%s\n\nclass DesignTokens {\n  DesignTokens._();\n\n%s\n}\n"
            % (MARCA_GENERADO, fuente, colores("LightColors", claro), colores("DarkColors", oscuro),
               "\n".join(lineas)))


GENERADORES = {"css": generar_css, "compose": generar_compose, "swiftui": generar_swiftui,
               "flutter": generar_flutter}


def leer_destinos(texto):
    destinos = [d.lower() for d in lista(texto)]
    desconocidos = [d for d in destinos if d not in DESTINOS]
    if not destinos or desconocidos:
        raise Fallo("--traducir lleva %s, separados por comas%s." % (
            ", ".join(DESTINOS), " (no «%s»)" % ", ".join(desconocidos) if desconocidos else ""))
    return list(OrderedDict.fromkeys(destinos))


def traducir(carpeta, datos, destinos, resultado=None):
    """Valida y escribe la traducción de cada destino en tokens/generated/. Devuelve las rutas escritas.

    Si los tokens tienen errores, no escribe nada y lanza Fallo. `resultado` reutiliza un validar_tokens ya hecho."""
    carpeta = Path(carpeta)
    errores, _, resueltos = resultado or validar_tokens(carpeta, datos)
    if errores:
        raise Fallo("Los tokens tienen %d error%s: corrígelos (`tokens`) antes de traducir." % (
            len(errores), "" if len(errores) == 1 else "es"))
    fuente = "%s/%s" % (DIR_TOKENS, RESOLVER) if (carpeta / DIR_TOKENS / RESOLVER).is_file() else (
        "%s/{%s,%s,%s}" % (DIR_TOKENS, TOKENS_BASE, TOKENS_CLARO, TOKENS_OSCURO))
    textos = OrderedDict((destino, GENERADORES[destino](resueltos, fuente)) for destino in destinos)
    rutas = []
    for destino, texto in textos.items():
        ruta = carpeta / DIR_GENERADOS / DESTINOS[destino]
        escribir(ruta, texto)
        rutas.append(ruta)
    return rutas


# ---------------------------------------------------------------------------------------------------------------
# Escaneo de código

def es_archivo_ui(relativa_, nombre):
    if not nombre.endswith(EXTENSIONES_UI) or ARCHIVO_PRUEBA.search(nombre):
        return False
    if nombre.endswith(".xml"):
        # Solo los recursos de Android, sin res/values*/colors.xml: ahí se definen los colores con nombre (el
        # equivalente de los tokens); se cuentan los colores fijos de layouts y drawables
        partes = relativa_.replace(os.sep, "/").split("/")
        if "res" not in partes:
            return False
        return not (nombre == "colors.xml" and len(partes) >= 2 and partes[-2].startswith("values"))
    return not nombre.endswith((".min.js", ".min.css", ".d.ts"))


def archivos_ui(proyecto, carpeta):
    """Los archivos de UI del proyecto, sin dependencias, compilados, pruebas ni la carpeta del diseño."""
    proyecto, carpeta = Path(proyecto).resolve(), Path(carpeta).resolve()
    for actual, carpetas, archivos in os.walk(str(proyecto)):
        actual_ = Path(actual)
        carpetas[:] = sorted(c for c in carpetas if c not in CARPETAS_OMITIDAS and not c.startswith(".")
                             and (actual_ / c).resolve() != carpeta)
        for nombre in sorted(archivos):
            ruta = actual_ / nombre
            if es_archivo_ui(relativa(ruta, proyecto), nombre):
                yield ruta


def escanear_codigo(proyecto, carpeta, archivos=None):
    """Busca colores fijos y referencias a tokens en el código de UI (solo lectura).

    Devuelve {"archivos": n revisados, "colores": [{"archivo", "linea", "texto", "fragmento"}], "total_colores": n,
    "referencias": n, "referencias_por_archivo": {archivo: n}, "faltan": [archivos de --archivos que no existen]}.
    Con `archivos` (rutas relativas al proyecto) revisa solo esos. Omite lo que lleva «Generado por hb-design»."""
    proyecto = Path(proyecto).resolve()
    faltan = []
    if archivos:
        rutas = []
        for archivo in archivos:
            ruta = (proyecto / archivo).resolve()
            (rutas if ruta.is_file() else faltan).append(ruta if ruta.is_file() else archivo)
    else:
        rutas = list(archivos_ui(proyecto, carpeta))
    resultado = {"archivos": 0, "colores": [], "total_colores": 0, "referencias": 0,
                 "referencias_por_archivo": OrderedDict(), "faltan": faltan}
    generados = (Path(carpeta).resolve() / DIR_GENERADOS)
    for ruta in rutas:
        try:
            if ruta.stat().st_size > 2000000 or generados in ruta.parents:
                continue
        except OSError:
            continue
        texto = leer_texto(ruta)
        if MARCA_GENERADO in texto[:400]:
            continue
        resultado["archivos"] += 1
        nombre = relativa(ruta, proyecto).replace(os.sep, "/")
        for numero, linea in enumerate(texto.splitlines(), 1):
            if linea.lstrip().startswith(COMENTARIOS):  # «issue #123» en un comentario no es un color
                continue
            for coincide in COLOR_FIJO.finditer(linea):
                resultado["colores"].append({"archivo": nombre, "linea": numero, "texto": coincide.group(0),
                                             "fragmento": linea.strip()[:120]})
            referencias = len(REFERENCIA_TOKEN.findall(linea))
            if referencias:
                resultado["referencias"] += referencias
                resultado["referencias_por_archivo"][nombre] = resultado["referencias_por_archivo"].get(
                    nombre, 0) + referencias
    resultado["total_colores"] = len(resultado["colores"])
    return resultado


def imprimir_escaneo(resultado):
    for archivo in resultado["faltan"]:
        print("⚠ No existe %s" % archivo)
    for color in resultado["colores"][:MAX_LINEAS_ESCANEO]:
        print("  %s:%d  %s" % (color["archivo"], color["linea"], color["texto"]))
    resto = resultado["total_colores"] - MAX_LINEAS_ESCANEO
    if resto > 0:
        print("  … y %d más" % resto)
    marca = "✔" if not resultado["total_colores"] else "⚠"
    print("%s Archivos revisados: %d · colores fijos: %d · referencias a tokens: %d" % (
        marca, resultado["archivos"], resultado["total_colores"], resultado["referencias"]))


# ---------------------------------------------------------------------------------------------------------------
# Comandos

def cmd_contraste(args):
    frente, fondo = args.colores
    relacion = relacion_contraste(frente, fondo)
    print("Contraste: %s:1 (%s sobre %s)" % (cifra(relacion), frente, fondo))
    for minimo, que in ((MINIMO_TEXTO, "Texto normal (AA, 4.5)"),
                        (MINIMO_GRANDE, "Texto grande y contraste no textual (AA, 3)")):
        print("%s %s: %s" % ("✔" if relacion >= minimo else "✖", que, "pasa" if relacion >= minimo else "no pasa"))


def cmd_escala(args):
    if args.tipo == args.espacio:
        raise Fallo("Elige --tipo (escala tipográfica) o --espacio (espaciado).")
    if args.tipo:
        base = args.base if args.base is not None else 16
        razon = args.razon if args.razon is not None else 1.25
        if base <= 0 or razon <= 1:
            raise Fallo("--base es mayor que 0 y --razon, mayor que 1.")
        desde, hasta = leer_pasos(args.pasos or PASOS_TIPO_DEFECTO)
        print("Escala tipográfica: base %s px × %s" % (num(base), num(razon)))
        for paso, px in escala_tipo(base, razon, desde, hasta):
            nombre = NOMBRES_TIPO.get(paso)
            print("  %+3d  %4d px%s" % (paso, px, "  font.size.%s" % nombre if nombre else ""))
    else:
        base = args.base if args.base is not None else 4
        if base <= 0:
            raise Fallo("--base es mayor que 0.")
        desde, hasta = leer_pasos(args.pasos or PASOS_ESPACIO_DEFECTO)
        print("Espaciado: múltiplos de %s px" % num(base))
        for paso, px in escala_espacio(base, max(desde, 0), hasta):
            print("  %3d  %4s px%s" % (paso, num(px), "  space.%d" % paso if paso in PASOS_ESPACIO else ""))


def imprimir_direcciones(revision, carpeta):
    direcciones = revision["direcciones"]
    print("Direcciones en %s (%d):" % (Path(carpeta) / DIR_DIRECCIONES, len(direcciones)))
    total = len(PARES_DIRECCION)
    for identificador, entrada in direcciones.items():
        if entrada["errores"]:
            print("  %s · %s · con errores" % (identificador, entrada["archivo"]))
            continue
        datos = entrada["datos"]
        aa = ["%s %d/%d AA" % (tema, sum(1 for p in pares if p["pasa"]), total)
              for tema, pares in entrada["pares"].items()]
        print("  %s · %s · %s · tipo %s px × %s · espacio %s px" % (
            identificador, datos["nombre"], " · ".join(aa), num(datos["tipografia"]["base"]),
            num(datos["tipografia"]["razon"]), num(datos["espaciado"]["base"])))
    for identificador, entrada in direcciones.items():
        for error in entrada["errores"]:
            print("✖ %s · %s" % (entrada["archivo"], error))
        for aviso in entrada["avisos"]:
            print("⚠ %s · %s" % (entrada["archivo"], aviso))
        for tema, pares in entrada["pares"].items():
            for par in pares:
                if not par["pasa"]:
                    print("⚠ %s · %s · %s sobre %s: %s:1, mínimo %s (no pasa AA)" % (
                        identificador, tema, par["texto"], par["fondo"], cifra(par["relacion"]), num(par["minimo"])))
    for error in revision["errores"]:
        print("✖ %s" % error)


def cmd_direcciones(args):
    proyecto, carpeta = resolver(args)
    revision = revisar_direcciones(carpeta)
    imprimir_direcciones(revision, carpeta)
    errores = len(revision["errores"]) + sum(len(e["errores"]) for e in revision["direcciones"].values())
    if errores:
        raise Fallo("Las direcciones tienen %d error%s." % (errores, "" if errores == 1 else "es"))
    validas = len(revision["direcciones"])
    con_aa = sum(1 for e in revision["direcciones"].values() if e["pasa_aa"])
    print("✔ %d direcciones válidas; %d pasan todos sus pares AA en claro y en oscuro." % (validas, con_aa))


def cmd_tablero(args):
    proyecto, carpeta = resolver(args)
    ruta, revision = escribir_tablero(carpeta, registro_o_vacio(carpeta))
    for error in revision["errores"]:
        print("⚠ %s" % error)
    print("✔ Tablero: %s" % ruta)
    print("Siguiente paso: ábrelo en el navegador (un solo archivo, sin red) y compara las direcciones.")


def cmd_tokens(args):
    proyecto, carpeta = resolver(args)
    if args.direccion and not args.semilla:
        raise Fallo("--direccion va con --semilla.")
    if args.forzar and not args.semilla:
        raise Fallo("--forzar va con --semilla.")
    if args.semilla:
        datos = registro_o_vacio(carpeta)
        identificador = args.direccion or direccion_elegida(datos)
        if not identificador:
            raise Fallo("No hay una dirección elegida en la puerta 1: decide la puerta o pasa --direccion <id>.")
        rutas = sembrar_tokens(carpeta, direccion_valida(carpeta, identificador), args.forzar)
        print("✔ Tokens sembrados desde la dirección %s: %s" % (identificador, ", ".join(r.name for r in rutas)))
        errores, avisos, resueltos = validar_tokens(carpeta, datos)
        imprimir_validacion(errores, avisos, resueltos)
        if errores:
            raise Fallo("Los tokens sembrados tienen %d error%s: ajusta la dirección o los tokens." % (
                len(errores), "" if len(errores) == 1 else "es"))
        return
    if args.par:
        partes = lista(args.par)
        if len(partes) not in (2, 3):
            raise Fallo("--par va como <frente>,<fondo>[,<mínimo>], por ejemplo color.text.muted,"
                        "color.surface.default,4.5")
        try:
            minimo = float(partes[2]) if len(partes) == 3 else MINIMO_TEXTO
        except ValueError:
            raise Fallo("El mínimo de --par es un número (4.5 o 3).")
        if not 1 <= minimo <= 21:
            raise Fallo("El mínimo de --par va de 1 a 21.")
        datos = cargar(carpeta, crear_en=proyecto)
        par = {"fg": partes[0], "bg": partes[1], "minimo": minimo}
        datos["pares"] = [p for p in datos["pares"] if (p.get("fg"), p.get("bg")) != (par["fg"], par["bg"])]
        datos["pares"].append(par)
        guardar(carpeta, datos)
        print("✔ Par registrado: %s sobre %s, mínimo %s (se comprueba en cada tema)." % (
            par["fg"], par["bg"], num(minimo)))
        if (carpeta / DIR_TOKENS).is_dir():
            errores, avisos, resueltos = validar_tokens(carpeta, datos)
            imprimir_validacion(errores, avisos, resueltos)
        return
    datos = registro_o_vacio(carpeta)
    resultado = validar_tokens(carpeta, datos)
    imprimir_validacion(*resultado)
    if args.traducir:
        destinos = leer_destinos(args.traducir)
        rutas = traducir(carpeta, datos, destinos, resultado)
        for ruta in rutas:
            print("✔ %s" % relativa(ruta, carpeta))
        return
    if resultado[0]:
        raise Fallo("Los tokens tienen %d error%s." % (len(resultado[0]), "" if len(resultado[0]) == 1 else "es"))


def cmd_auditar(args):
    if not args.codigo:
        raise Fallo("Indica qué auditar: --codigo escanea los colores fijos y las referencias a tokens.")
    proyecto, carpeta = resolver(args)
    resultado = escanear_codigo(proyecto, carpeta, lista(args.archivos) or None)
    imprimir_escaneo(resultado)


# ---------------------------------------------------------------------------------------------------------------
# La línea de comandos

def parser():
    principal = argparse.ArgumentParser(prog="diseno.py", description=__doc__.split("\n\n")[0],
                                        formatter_class=argparse.RawDescriptionHelpFormatter)
    principal.add_argument("--version", action="version", version="hb-design %s" % VERSION)
    principal.add_argument("--carpeta", dest="carpeta_global", help="también vale antes del comando")
    principal.add_argument("--proyecto", dest="proyecto_global", help="también vale antes del comando")
    subs = principal.add_subparsers(dest="comando", required=True)

    def comando(nombre, funcion, ayuda, escribe=False):
        """Un subcomando. `escribe` es un booleano o una función de args: si escribe, corre con el candado."""
        sub = subs.add_parser(nombre, help=ayuda, description=ayuda)
        sub.add_argument("--carpeta", help="la carpeta del diseño (por defecto, <proyecto>/design o la línea "
                                           "`Carpeta:` de `## Diseño` en AGENTS.md)")
        sub.add_argument("--proyecto", help="la raíz del proyecto de la app (por defecto, la raíz git de la carpeta "
                                            "actual)")
        sub.set_defaults(funcion=funcion, escribe=escribe)
        return sub

    sub = comando("contraste", cmd_contraste, "Relación de contraste WCAG 2.2 entre dos colores y si pasa AA")
    sub.add_argument("--colores", nargs=2, required=True, metavar=("FRENTE", "FONDO"),
                     help="#rgb, #rrggbb o #rrggbbaa (el alfa del frente se compone sobre el fondo)")

    sub = comando("escala", cmd_escala, "Escala tipográfica modular o escala de espaciado")
    sub.add_argument("--tipo", action="store_true", help="escala tipográfica: round(base × razón^paso)")
    sub.add_argument("--espacio", action="store_true", help="espaciado: base × paso")
    sub.add_argument("--base", type=float, help="px (por defecto, 16 en --tipo y 4 en --espacio)")
    sub.add_argument("--razon", type=float, help="con --tipo (por defecto, 1.25)")
    sub.add_argument("--pasos", help="desde:hasta (por defecto, -2:6 en --tipo y 0:12 en --espacio)")

    comando("direcciones", cmd_direcciones, "Valida directions/*.json (campos, colores y pares AA) y lista el resumen")
    comando("tablero", cmd_tablero, "Escribe directions/tablero.html con las direcciones comparables", escribe=True)

    sub = comando("tokens", cmd_tokens, "Valida los tokens DTCG; con opciones, los siembra, registra un par o los "
                                        "traduce", escribe=lambda a: bool(a.semilla or a.par or a.traducir))
    accion = sub.add_mutually_exclusive_group()
    accion.add_argument("--semilla", action="store_true", help="escribe los tokens desde la dirección elegida")
    accion.add_argument("--par", help="<frente>,<fondo>[,<mínimo>]: registra un par de contraste (rutas de tokens)")
    accion.add_argument("--traducir", help="css, compose, swiftui o flutter (varios separados por comas)")
    sub.add_argument("--direccion", choices=IDS_DIRECCION, help="con --semilla: la dirección (por defecto, la elegida)")
    sub.add_argument("--forzar", action="store_true", help="con --semilla: reemplaza los tokens que ya existen")

    sub = comando("auditar", cmd_auditar, "Audita el código: colores fijos y referencias a tokens (solo lectura)")
    sub.add_argument("--codigo", action="store_true", help="escanea el código de UI del proyecto")
    sub.add_argument("--archivos", help="con --codigo: solo estos archivos (rutas relativas al proyecto, con comas)")
    return principal


def normalizar_argv(argv):
    """`--pasos -2:6` → `--pasos=-2:6` (argparse lee -2:6 como una opción)."""
    salida, saltar = [], False
    for i, actual in enumerate(argv):
        if saltar:
            saltar = False
            continue
        siguiente = argv[i + 1] if i + 1 < len(argv) else None
        if actual == "--pasos" and siguiente is not None and re.match(r"^-\d+\s*:", siguiente):
            salida.append("--pasos=" + siguiente)
            saltar = True
        else:
            salida.append(actual)
    return salida


def main(argv=None):
    argv = normalizar_argv(list(sys.argv[1:] if argv is None else argv))
    args = parser().parse_args(argv)
    for clave in ("carpeta", "proyecto"):  # --carpeta y --proyecto valen antes o después del comando
        if getattr(args, clave, None) is None and getattr(args, clave + "_global", None):
            setattr(args, clave, getattr(args, clave + "_global"))
    try:
        escribe = args.escribe(args) if callable(args.escribe) else args.escribe
        if escribe:
            _, carpeta = resolver(args)
            with bloqueo(carpeta):
                args.funcion(args)
        else:
            args.funcion(args)
    except Fallo as fallo:
        sys.stdout.flush()
        print("✖ %s" % fallo, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
