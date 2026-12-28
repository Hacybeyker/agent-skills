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
import fnmatch
import json
import math
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
import unicodedata
import urllib.parse
from collections import OrderedDict
from datetime import date, datetime
from html import escape
from pathlib import Path

VERSION = "0.1.1"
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
                   ("borde", "fondo", 3.0), ("foco", "fondo", 3.0), ("foco", "superficie", 3.0),
                   ("acento", "fondo", 3.0))
PARES_TOKENS = tuple((SEMANTICO_DE_ROL[f], SEMANTICO_DE_ROL[b], m) for f, b, m in PARES_DIRECCION)
# Roles que deben distinguirse a la vista (no es un par de contraste WCAG): avisa si quedan casi iguales
DISTINCION = (("primario", "error"), ("exito", "error"), ("exito", "primario"))
DISTANCIA_MINIMA = 20  # ΔE (CIE76): por debajo, dos colores de estado se confunden
# Roles del ColorScheme de Compose Material 3 (developer.android.com/reference/kotlin/androidx/compose/material3/
# ColorScheme): 29 desde material3 1.0.0 y los 7 surface* desde 1.2.0. Los 12 *Fixed* (1.4.0) se piden aparte.
ROLES_COLORSCHEME = (
    "primary", "onPrimary", "primaryContainer", "onPrimaryContainer", "inversePrimary", "secondary", "onSecondary",
    "secondaryContainer", "onSecondaryContainer", "tertiary", "onTertiary", "tertiaryContainer",
    "onTertiaryContainer", "background", "onBackground", "surface", "onSurface", "surfaceVariant", "onSurfaceVariant",
    "surfaceTint", "inverseSurface", "inverseOnSurface", "error", "onError", "errorContainer", "onErrorContainer",
    "outline", "outlineVariant", "scrim", "surfaceBright", "surfaceDim", "surfaceContainer", "surfaceContainerHigh",
    "surfaceContainerHighest", "surfaceContainerLow", "surfaceContainerLowest")
ROLES_COLORSCHEME_FIJOS = tuple(
    nombre for rol in ("primary", "secondary", "tertiary")
    for nombre in (rol + "Fixed", rol + "FixedDim", "on%sFixed" % rol.capitalize(),
                   "on%sFixedVariant" % rol.capitalize()))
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
    """Un candado por carpeta: varias sesiones en paralelo nunca escriben a la vez. Si el comando no deja nada, borra
    las carpetas que creó el candado: un comando que falla no deja una carpeta vacía."""
    nueva = carpeta
    while not nueva.parent.exists():
        nueva = nueva.parent
    nueva = None if carpeta.exists() else nueva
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
        if nueva is not None:
            vacia = carpeta
            while True:
                try:
                    vacia.rmdir()  # solo si quedó vacía
                except OSError:
                    break
                if vacia == nueva:
                    break
                vacia = vacia.parent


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
        carpeta = absoluta(args.carpeta)
        datos = leer_json(carpeta / REGISTRO) or {}
        if getattr(args, "proyecto", None):
            proyecto = absoluta(args.proyecto)
        elif datos.get("proyecto"):
            proyecto = absoluta(carpeta / datos["proyecto"])
        else:
            proyecto = carpeta.parent
        return proyecto, validar_carpeta(proyecto, carpeta)
    if getattr(args, "proyecto", None):
        proyecto = absoluta(args.proyecto)
    else:
        actual = Path.cwd().resolve()
        if (actual / REGISTRO).is_file():  # se corre desde la carpeta del diseño
            datos = leer_json(actual / REGISTRO) or {}
            proyecto = absoluta(actual / datos.get("proyecto", ".."))
            return proyecto, validar_carpeta(proyecto, actual)
        proyecto = raiz_git(actual) or actual
    carpeta = carpeta_de_agents(proyecto) or proyecto / CARPETA_DEFECTO
    return proyecto, validar_carpeta(proyecto, absoluta(carpeta))


def validar_carpeta(proyecto, carpeta):
    """La carpeta del diseño nunca es la del proyecto ni una que la contiene: ahí pisaría archivos del usuario."""
    if carpeta == proyecto or carpeta in proyecto.parents:
        raise Fallo("La carpeta del diseño (%s) no puede ser la del proyecto ni una que lo contiene: elige una "
                    "carpeta propia, por ejemplo %s (con --carpeta o con `Carpeta:` en la sección `## Diseño` de "
                    "AGENTS.md)." % (carpeta, proyecto / CARPETA_DEFECTO))
    return carpeta


# Lo que puede haber antes del registro: el candado, lo que deja el sistema y las carpetas de la skill (los comandos de
# dominio, como `tokens --par` o `direcciones`, se usan también sin registro).
IGNORADOS_AL_CREAR = (CANDADO, ".DS_Store", DIR_DIRECCIONES, DIR_TOKENS, DIR_COMPONENTES, DIR_PANTALLAS, DIR_AUDITORIA)


def carpeta_ajena(carpeta):
    """Lo que ya hay en una carpeta sin diseno.json y no es de la skill: si hay algo, no se crea el registro ahí."""
    if not carpeta.is_dir():
        return []
    return sorted(e.name for e in carpeta.iterdir() if not (e.name in IGNORADOS_AL_CREAR and (
        e.is_dir() or e.name in (CANDADO, ".DS_Store"))))


def absoluta(ruta):
    """La ruta absoluta y sin enlaces (en macOS, /var es /private/var): la misma desde el primer comando."""
    return Path(os.path.expanduser(str(ruta))).resolve()


def nuevo_registro(proyecto, carpeta):
    """El esqueleto mínimo del registro (el flujo agrega sus claves con setdefault al cargar)."""
    return {"formato": FORMATO, "version": VERSION, "creado": ahora(),
            "proyecto": os.path.relpath(str(proyecto), str(carpeta)), "brief": {}, "sesiones": {}, "fuentes": {},
            "tareas": {}, "decisiones": [], "juicios": [], "pares": [], "auditoria": {}, "deteccion": None,
            "supuestos": [], "hallazgos": {}, "heuristicas": {}, "modelos": {}, "cambios_brief": [], "avisos": []}


def cargar(carpeta, crear_en=None):
    datos = leer_json(carpeta / REGISTRO)
    if datos is None:
        if crear_en is not None:
            ajenos = carpeta_ajena(carpeta)
            if ajenos:
                raise Fallo("%s ya tiene contenido (%s) y no es un diseño de hb-design (no tiene %s): elige otra "
                            "carpeta, con --carpeta o con `Carpeta:` en la sección `## Diseño` de AGENTS.md. No se "
                            "escribió nada." % (carpeta, ", ".join(ajenos[:5]) + ("…" if len(ajenos) > 5 else ""),
                                                REGISTRO))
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


def lab(rgba):
    """CIELAB (D65) de un color sRGB opaco."""
    r, g, b = (canal_lineal(c) for c in rgba[:3])
    xyz = ((0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047, 0.2126 * r + 0.7152 * g + 0.0722 * b,
           (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883)
    f = [t ** (1 / 3.0) if t > 0.008856 else 7.787 * t + 16 / 116.0 for t in xyz]
    return 116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])


def distancia_color(uno, otro):
    """ΔE CIE76 entre dos colores (texto, objeto DTCG o tupla rgba; con alfa, compuestos sobre blanco)."""
    colores = []
    for color in (uno, otro):
        rgba = color if isinstance(color, tuple) else color_rgba(color)
        colores.append(componer(rgba, BLANCO) if rgba[3] < 1 else rgba)
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(lab(colores[0]), lab(colores[1]))))


def parecidos(colores):
    """[(rol, rol, ΔE, contraste)] de los pares de DISTINCION casi iguales; `colores` = {rol: color}."""
    resultado = []
    for uno, otro in DISTINCION:
        if colores.get(uno) is None or colores.get(otro) is None:
            continue
        try:
            delta = distancia_color(colores[uno], colores[otro])
            if delta < DISTANCIA_MINIMA:
                resultado.append((uno, otro, delta, relacion_contraste(colores[uno], colores[otro])))
        except Fallo:
            continue
    return resultado


def texto_parecido(uno, otro, delta, relacion):
    return ("%s y %s casi iguales (ΔE %.0f, %s:1): deben distinguirse a la vista, y no solo por el color (WCAG "
            "1.4.1)" % (uno, otro, delta, cifra(relacion)))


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
    """{"xs": px, …, "3xl": px}: los nombres de font.size.* de la escala. Los pasos pequeños que quedan por debajo de
    12 px no se siembran (con la escala por defecto, xs): un texto tan chico no se propone por omisión."""
    return OrderedDict((NOMBRES_TIPO[paso], px) for paso, px in escala_tipo(base, razon, -2, 4)
                       if paso >= 0 or px >= 12)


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
        for parecido in parecidos(paleta):
            avisos.append("`paleta.%s`: %s" % (tema, texto_parecido(*parecido)))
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
    if es_numero(obtener(datos, "tipografia.base")) and obtener(datos, "tipografia.base") < MINIMO_LEGIBLE:
        avisos.append("`tipografia.base` %s px está por debajo de %d px" % (num(obtener(datos, "tipografia.base")),
                                                                            MINIMO_LEGIBLE))
    if "objetivo_tactil" in datos:
        objetivo = leer_objetivo_tactil(datos["objetivo_tactil"])
        if objetivo is None:
            errores.append("`objetivo_tactil` va como número con unidad: \"48dp\", \"44pt\" o \"24px\"")
        elif objetivo[0] < 24:
            avisos.append("`objetivo_tactil` %s%s está por debajo de 24 (WCAG 2.5.8 pide 24×24 CSS px)" % (
                num(objetivo[0]), objetivo[1]))
    return errores, avisos


MINIMO_LEGIBLE = 12  # px: por debajo, un tamaño de texto solo sirve para lo no esencial


def leer_objetivo_tactil(valor):
    """«48dp», «44 pt», «24px» o un número (px) → (número, unidad); None si no se entiende."""
    if es_numero(valor):
        return (valor, "px") if valor > 0 else None
    coincide = re.match(r"^\s*(\d+(?:\.\d+)?)\s*(px|pt|dp)\s*$", str(valor), re.I)
    return (float(coincide.group(1)), coincide.group(2).lower()) if coincide else None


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
    objetivo = leer_objetivo_tactil(direccion.get("objetivo_tactil")) if "objetivo_tactil" in direccion else None
    tactil = ('<p class="nota">Objetivo táctil: %s%s × %s%s</p>' % (escape(num(objetivo[0])), objetivo[1],
                                                                    escape(num(objetivo[0])), objetivo[1])
              if objetivo else "")
    return "<h3>Componente: %s</h3>%s%s" % (escape(componente["nombre"]), "".join(paneles), tactil)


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


def tokens_semilla(direccion, unidad="px"):
    """{archivo: documento} con los tokens DTCG 2025.10 de una dirección: base, claro, oscuro y el resolver. Con
    `unidad="rem"`, los tamaños, espacios y radios van en rem (16 px = 1 rem); el grosor del borde queda en px."""
    def medida(px):
        return dimension(px) if unidad == "px" or not px else dimension(round(px / 16.0, 4), "rem")

    tipo, paleta = direccion["tipografia"], OrderedDict([("$type", "color")])
    for tema in TEMAS:
        colores = direccion["paleta"][TEMA_PALETA[tema]]
        paleta[tema] = OrderedDict((rol, {"$value": color_dtcg(colores[rol])}) for rol in ROLES)
        # el texto sobre el acento: blanco o negro, el de más contraste (primitivo, para que el semántico sea alias)
        paleta[tema]["sobre-acento"] = {"$value": color_dtcg(max(
            ("#ffffff", "#000000"), key=lambda c: relacion_contraste(c, colores["acento"])))}
    tamanos = OrderedDict([("$type", "dimension")])
    for nombre, px in tallas_de(tipo["base"], tipo["razon"]).items():
        tamanos[nombre] = {"$value": medida(px)}
    pesos = OrderedDict([("$type", "fontWeight")])
    for peso in sorted(set(int(p) for p in tipo["pesos"])):
        pesos[NOMBRES_PESO.get(peso, "w%d" % peso)] = {"$value": peso}
    espacio = OrderedDict([("$type", "dimension")])
    for paso in PASOS_ESPACIO:
        espacio[str(paso)] = {"$value": medida(direccion["espaciado"]["base"] * paso)}
    radios = OrderedDict([("$type", "dimension")])
    for nombre, radio in nombres_radios(direccion["bordes"]["radios"]).items():
        radios[nombre] = {"$value": medida(radio)}
    duraciones = OrderedDict([("$type", "duration")])
    for nombre, duracion in nombres_duraciones(direccion["movimiento"]["duraciones"]).items():
        duraciones[nombre] = {"$value": dimension(duracion, "ms")}
    base = OrderedDict([
        ("$description", "Tokens base de la dirección %s (%s), sembrados por hb-design. Los semánticos de cada tema "
                         "están en light.tokens.json y dark.tokens.json." % (direccion["id"], direccion["nombre"])),
        ("$extensions", {EXTENSION: {"direccion": direccion["id"], "version": VERSION,
                                     "escala": {"base": tipo["base"], "razon": tipo["razon"]}}}),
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
        color["accent"]["on"] = {"$value": "{palette.%s.sobre-acento}" % tema,
                                 "$description": "Texto sobre el acento: el de más contraste entre blanco y negro."}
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


def sembrar_tokens(carpeta, direccion, forzar=False, unidad="px"):
    """Escribe los 4 archivos de tokens de la dirección; sin `forzar`, no pisa ninguno. Devuelve las rutas."""
    destino = Path(carpeta) / DIR_TOKENS
    documentos = tokens_semilla(direccion, unidad)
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
    literales = OrderedDict()  # los colores de un tema con valor propio, no alias de un primitivo palette.*
    for tema in TEMAS:
        for archivo, documento, es_tema in capas[tema]:
            if not es_tema or not isinstance(documento, dict):
                continue
            for ruta, info in aplanar(documento).items():
                valor = info["valor"]
                if ruta.startswith("color.") and not (isinstance(valor, str) and ALIAS.match(valor)) and not (
                        isinstance(valor, dict) and "$ref" in valor):
                    literales.setdefault(Path(archivo).name, []).append(ruta)
    for archivo, rutas in literales.items():
        hallazgos.aviso("%s: %s con un valor propio; los semánticos son alias de palette.* (agrega el primitivo en "
                        "%s y apunta a él)" % (archivo, ", ".join(rutas[:6]) + (" y %d más" % (len(rutas) - 6)
                                                                                 if len(rutas) > 6 else ""),
                                               TOKENS_BASE))
    for tema in TEMAS:
        colores = {rol: (resueltos[tema].get(ruta) or {}).get("valor") for rol, ruta in SEMANTICO_DE_ROL.items()
                   if (resueltos[tema].get(ruta) or {}).get("tipo") == "color"}
        for parecido in parecidos(colores):
            hallazgos.aviso("%s · %s" % (tema, texto_parecido(*(
                (SEMANTICO_DE_ROL[parecido[0]], SEMANTICO_DE_ROL[parecido[1]]) + parecido[2:]))))
        foco = resueltos[tema].get(SEMANTICO_DE_ROL["foco"])
        registrados = set((p.get("fg"), p.get("bg")) for p in (datos.get("pares") or []) if isinstance(p, dict))
        for ruta, info in resueltos[tema].items():  # el foco contra las demás superficies (WCAG 1.4.11, 3:1)
            if (not foco or foco["tipo"] != "color" or info["tipo"] != "color" or ruta in SEMANTICOS
                    or not ruta.startswith(("color.surface.", "color.background."))
                    or (SEMANTICO_DE_ROL["foco"], ruta) in registrados):
                continue
            try:
                relacion = relacion_contraste(foco["valor"], info["valor"])
            except Fallo:
                continue
            if relacion < MINIMO_GRANDE:
                hallazgos.aviso("%s · %s sobre %s: %s:1 (mínimo 3 donde el foco aparece sobre ella, WCAG 1.4.11): "
                                "si aparece, ajusta el foco y registra el par con `tokens --par`" % (
                                    tema, SEMANTICO_DE_ROL["foco"], ruta, cifra(relacion)))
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
        revisar_escalas(tema, resueltos[tema], direccion, hallazgos, escala_declarada(capas, hallazgos))
    for ruta, info in sorted(resueltos["light"].items()):
        if ruta.startswith("font.size.") and info["tipo"] == "dimension":
            try:
                px = a_px(info["valor"])
            except (Fallo, KeyError, TypeError, ValueError):
                continue
            if px < MINIMO_LEGIBLE:
                hallazgos.aviso("%s: %s px, por debajo de %d px (solo para texto no esencial)" % (
                    ruta, num(px), MINIMO_LEGIBLE))
    return hallazgos.errores, hallazgos.avisos, resueltos


def pares_de_tokens(resueltos, datos):
    """El contraste de cada par (los de la skill y los de `tokens --par`) en cada tema que se puede medir."""
    pares = [(f, b, m) for f, b, m in PARES_TOKENS] + [
        (p.get("fg"), p.get("bg"), p.get("minimo", MINIMO_TEXTO)) for p in (datos.get("pares") or [])
        if isinstance(p, dict)]
    medidos = []
    for tema in TEMAS:
        for frente, fondo, minimo in pares:
            info_f, info_b = resueltos.get(tema, {}).get(frente), resueltos.get(tema, {}).get(fondo)
            if not info_f or not info_b or info_f["tipo"] != "color" or info_b["tipo"] != "color":
                continue
            try:
                relacion = relacion_contraste(info_f["valor"], info_b["valor"])
            except Fallo:
                continue
            medidos.append({"tema": tema, "fg": frente, "bg": fondo, "relacion": float(cifra(relacion)),
                            "minimo": minimo, "pasa": relacion >= minimo})
    return medidos


def imprimir_pares(medidos, detalle=False):
    for tema in TEMAS:
        del_tema = [p for p in medidos if p["tema"] == tema]
        if del_tema:
            print("%s: %d de %d pares pasan" % (tema, sum(1 for p in del_tema if p["pasa"]), len(del_tema)))
    for par in [p for p in medidos if detalle or not p["pasa"]]:
        print("  %s %s · %s sobre %s: %s:1 (mínimo %s)" % ("✔" if par["pasa"] else "✖", par["tema"], par["fg"],
                                                          par["bg"], cifra(par["relacion"]), num(par["minimo"])))


def aplanar_nombres(capas):
    nombres = set()
    for _, documento, _ in capas:
        if isinstance(documento, dict):
            nombres.update(aplanar(documento))
    return nombres


PASO_DE_TALLA = {nombre: indice - ORDEN_TALLAS.index("md") for indice, nombre in enumerate(ORDEN_TALLAS)}


def escala_declarada(capas, hallazgos):
    """(base, razón, origen) de `$extensions.hb-design.escala` en un archivo de tokens (la semilla la escribe)."""
    for archivo, documento, _ in capas.get(TEMAS[0], []):
        escala = obtener(documento, "$extensions.%s.escala" % EXTENSION) if isinstance(documento, dict) else None
        if escala is None:
            continue
        base, razon = (escala.get("base"), escala.get("razon")) if isinstance(escala, dict) else (None, None)
        if es_numero(base) and es_numero(razon) and base > 0 and razon > 1:
            return base, razon, "declarada en %s" % Path(archivo).name
        hallazgos.aviso("%s: `$extensions.%s.escala` va como {\"base\": px, \"razon\": número mayor que 1}; deduzco "
                        "la escala de font.size.*" % (Path(archivo).name, EXTENSION))
    return None


def escala_deducida(tamanos_px, razon_preferida):
    """(base, razón, origen) desde font.size.md y los demás pasos con nombre; None sin md."""
    if "md" not in tamanos_px or tamanos_px["md"] <= 0:
        return None
    base = tamanos_px["md"]
    pasos = [(PASO_DE_TALLA[n], px) for n, px in tamanos_px.items() if n in PASO_DE_TALLA and n != "md" and px > 0]

    def encaja(razon):
        return all(abs(px - redondear(base * razon ** paso)) <= 1 for paso, px in pasos)

    if not pasos or (razon_preferida and encaja(razon_preferida)):
        razon = razon_preferida
    else:  # mínimos cuadrados de log(px / base) = paso · log(razón)
        razon = round(math.exp(sum(p * math.log(px / base) for p, px in pasos) / sum(p * p for p, _ in pasos)), 3)
    return (base, razon, "deducida de font.size.*") if razon and razon > 1 else None


def revisar_escalas(tema, resueltos, direccion, hallazgos, declarada=None):
    """font.size.* en la escala de los tokens (±1 px): la declarada en `$extensions.hb-design.escala` o, con una
    dirección, la deducida de font.size.*; avisa si difiere de la de la dirección. Sin ninguna, que crezcan con el
    nombre. space.* múltiplos de la base."""
    def donde(ruta):
        return ("%s · %s" % (tema, ruta)) if resueltos[ruta]["origen"] == "tema" else ruta

    tamanos = OrderedDict((ruta[len("font.size."):], ruta) for ruta, info in resueltos.items()
                          if ruta.startswith("font.size.") and info["tipo"] == "dimension")
    tipo = direccion["tipografia"] if direccion else None
    propia = declarada or (direccion and escala_deducida(
        OrderedDict((n, a_px(resueltos[r]["valor"])) for n, r in tamanos.items()), tipo["razon"]))
    if propia:
        base_t, razon_t, origen = propia
        cual = "la escala de los tokens (base %s, razón %s, %s)" % (num(base_t), num(razon_t), origen)
        todos = [px for _, px in escala_tipo(base_t, razon_t, -6, 14)]
        for nombre, ruta in tamanos.items():
            px = a_px(resueltos[ruta]["valor"])
            if nombre in PASO_DE_TALLA:
                esperado = redondear(base_t * razon_t ** PASO_DE_TALLA[nombre])
                if abs(px - esperado) > 1:
                    hallazgos.error("%s: %s px, %s da %d px (±1)" % (donde(ruta), num(px), cual, esperado))
            elif min(abs(px - t) for t in todos) > 1:
                hallazgos.error("%s: %s px no está en %s" % (donde(ruta), num(px), cual))
        if tipo and (abs(base_t - tipo["base"]) > 0.01 or abs(razon_t - tipo["razon"]) > 0.005):
            hallazgos.aviso("%s difiere de la de la dirección %s (base %s, razón %s): anota el motivo en "
                            "2-tokens.md" % (cual[0].upper() + cual[1:], direccion["id"], num(tipo["base"]),
                                             num(tipo["razon"])))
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


def generar_css(resueltos, fuente, **_):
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


# La familia genérica de CSS → la de Compose. Las propias se cargan como recurso de fuente en el tema.
FAMILIA_COMPOSE = OrderedDict([("serif", "Serif"), ("ui-serif", "Serif"), ("sans-serif", "SansSerif"),
                               ("ui-sans-serif", "SansSerif"), ("ui-rounded", "SansSerif"),
                               ("monospace", "Monospace"), ("ui-monospace", "Monospace"), ("cursive", "Cursive"),
                               ("system-ui", "Default"), ("-apple-system", "Default"),
                               ("BlinkMacSystemFont", "Default")])


def constante_kotlin(ruta):
    """Nombre de una `const val` según la convención de Kotlin (y ktlint): SCREAMING_SNAKE_CASE."""
    return re.sub(r"[^A-Za-z0-9]+", "_", ruta).strip("_").upper()


def generar_compose(resueltos, fuente, paquete=None, **_):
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
            lineas.append("    const val %s = %d // ms" % (constante_kotlin(ruta), redondear(ms)))
        elif tipo == "cubicBezier":
            imports.add("androidx.compose.animation.core.CubicBezierEasing")
            lineas.append("    val %s = CubicBezierEasing(%s)" % (nombre, ", ".join(flotante(v, "f") for v in valor)))
        elif tipo == "fontWeight":
            imports.add("androidx.compose.ui.text.font.FontWeight")
            lineas.append("    val %s = FontWeight(%d)" % (nombre, peso_numero(valor)))
        elif tipo == "fontFamily":
            imports.add("androidx.compose.ui.text.font.FontFamily")
            familias = lista_familias(valor)
            propias = [f for f in familias if f not in FAMILIAS_GENERICAS]
            generica = next((FAMILIA_COMPOSE[f] for f in familias if f in FAMILIA_COMPOSE), "Default")
            if propias:
                if lineas and lineas[-1]:
                    lineas.append("")  # ktlint: una declaración con comentario va separada por una línea en blanco
                lineas.append("    // Fuente propia %s: agrégala como recurso y úsala en la tipografía del tema."
                              % texto_kotlin(propias[0]))
            lineas.append("    val %s = FontFamily.%s" % (nombre, generica))
            if propias:
                lineas.append("")
        elif tipo == "number":
            lineas.append("    const val %s = %s" % (constante_kotlin(ruta), flotante(valor, "f")))
        else:
            lineas.append("    // %s: tipo %s, no se traduce" % (ruta, tipo))
    while lineas and not lineas[-1]:
        lineas.pop()
    cuerpo.append("object DesignTokens {\n%s\n}" % "\n".join(lineas))
    paquete = paquete or PAQUETE_KOTLIN
    # Líneas de 100 caracteres como máximo: el archivo pasa por el ktlint y el detekt del proyecto.
    cabecera = ("// %s desde %s: no lo edites a mano.\n// Vuelve a generarlo con `diseno.py tokens --traducir compose`."
                "\n// LightColors y DarkColors se eligen con isSystemInDarkTheme(); lo demás va en DesignTokens."
                % (MARCA_GENERADO, fuente))
    return "%s\npackage %s\n\n%s\n\n%s\n" % (
        cabecera, paquete, "\n".join("import %s" % i for i in sorted(imports)), "\n\n".join(cuerpo))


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


def generar_swiftui(resueltos, fuente, **_):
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


def generar_flutter(resueltos, fuente, **_):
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


PAQUETE_KOTLIN = "design.tokens"


def paquete_kotlin(texto):
    """El paquete de Kotlin para DesignTokens.kt (por ejemplo, com.example.app.core.designsystem)."""
    if not re.match(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*$", texto or ""):
        raise Fallo("--paquete es un paquete de Kotlin en minúsculas, como com.ejemplo.app.core.designsystem.")
    return texto


def traducir(carpeta, datos, destinos, resultado=None, paquete=None):
    """Valida y escribe la traducción de cada destino en tokens/generated/. Devuelve las rutas escritas.

    Si los tokens tienen errores, no escribe nada y lanza Fallo. `resultado` reutiliza un validar_tokens ya hecho."""
    carpeta = Path(carpeta)
    errores, _, resueltos = resultado or validar_tokens(carpeta, datos)
    if errores:
        raise Fallo("Los tokens tienen %d error%s: corrígelos (`tokens`) antes de traducir." % (
            len(errores), "" if len(errores) == 1 else "es"))
    fuente = "%s/%s" % (DIR_TOKENS, RESOLVER) if (carpeta / DIR_TOKENS / RESOLVER).is_file() else (
        "%s/{%s,%s,%s}" % (DIR_TOKENS, TOKENS_BASE, TOKENS_CLARO, TOKENS_OSCURO))
    paquete = paquete or (datos.get("traduccion") or {}).get("paquete")
    textos = OrderedDict((destino, GENERADORES[destino](resueltos, fuente, paquete=paquete)) for destino in destinos)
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


def carpeta_reportes(proyecto):
    """La carpeta de reportes de hb-implement: la `Carpeta de reportes:` del AGENTS.md del proyecto, o reports/."""
    proyecto = Path(proyecto)
    linea = re.search(r"^[\s*-]*\**Carpeta de reportes:?\**:?\s*`?([^`\n]+?)`?\s*$",
                      leer_texto(proyecto / "AGENTS.md"), re.M | re.I)
    return (proyecto / os.path.expanduser(linea.group(1).strip())).resolve() if linea else proyecto / "reports"


def archivos_ui(proyecto, carpeta, excluidos=None, raiz_=None):
    """Los archivos de UI del proyecto, sin dependencias, compilados, pruebas, la carpeta del diseño ni la de reportes.
    En `excluidos` anota las carpetas propias que salta (la del diseño y la de reportes), con su motivo. Con `raiz_`,
    recorre solo `proyecto` (una carpeta de `--archivos`) y las rutas siguen relativas a `raiz_`."""
    inicio, carpeta = Path(proyecto).resolve(), Path(carpeta).resolve()
    proyecto = Path(raiz_).resolve() if raiz_ else inicio
    propias = {carpeta: "carpeta del diseño", carpeta_reportes(proyecto).resolve(): "carpeta de reportes de hb-implement"}
    for actual, carpetas, archivos in os.walk(str(inicio)):
        actual_ = Path(actual)
        siguen = []
        for c in sorted(carpetas):
            if c in CARPETAS_OMITIDAS or c.startswith("."):
                continue
            motivo = propias.get((actual_ / c).resolve())
            if motivo:
                if excluidos is not None:
                    excluidos.append({"archivo": relativa(actual_ / c, proyecto).replace(os.sep, "/") + "/",
                                      "motivo": motivo})
                continue
            siguen.append(c)
        carpetas[:] = siguen
        for nombre in sorted(archivos):
            ruta = actual_ / nombre
            if es_archivo_ui(relativa(ruta, proyecto), nombre):
                yield ruta


def escanear_codigo(proyecto, carpeta, archivos=None):
    """Busca colores fijos y referencias a tokens en el código de UI (solo lectura).

    Devuelve {"archivos": n revisados, "colores": [{"archivo", "linea", "texto", "fragmento"}], "total_colores": n,
    "referencias": n, "referencias_por_archivo": {archivo: n}, "faltan": [archivos de --archivos que no existen],
    "excluidos": [{"archivo", "motivo"}]}. Con `archivos` (rutas relativas al proyecto) revisa solo esos. Es el único
    conteo: lo usan `auditar --codigo` y `tarea --hecha`, y nada se omite en silencio."""
    proyecto = Path(proyecto).resolve()
    faltan, excluidos = [], []
    alcance = "todo el proyecto"
    if archivos:
        rutas, dadas = [], [0, 0, 0]  # archivos, carpetas, archivos de UI en las carpetas
        for archivo in archivos:
            ruta = (proyecto / archivo).resolve()
            if ruta.is_dir():  # una carpeta: sus archivos de UI, con las mismas omisiones que el proyecto completo
                propios = [r for r in archivos_ui(ruta, carpeta, excluidos, raiz_=proyecto)]
                rutas += propios
                dadas[1] += 1
                dadas[2] += len(propios)
            elif ruta.is_file():
                rutas.append(ruta)
                dadas[0] += 1
            else:
                faltan.append(archivo)
        alcance = " y ".join(([plural(dadas[0], "archivo dado", "archivos dados")] if dadas[0] else []) + (
            ["%s (%s de UI)" % (plural(dadas[1], "carpeta dada", "carpetas dadas"), plural(dadas[2], "archivo"))]
            if dadas[1] else [])) or plural(len(archivos), "archivo dado", "archivos dados")
    else:
        rutas = list(archivos_ui(proyecto, carpeta, excluidos))
    resultado = {"archivos": 0, "colores": [], "total_colores": 0, "referencias": 0, "transparentes": 0,
                 "referencias_por_archivo": OrderedDict(), "faltan": faltan, "excluidos": excluidos,
                 "alcance": alcance}
    generados = (Path(carpeta).resolve() / DIR_GENERADOS)
    reglas = exclusiones_de(carpeta)
    agrupados = OrderedDict()  # (patrón, motivo) → archivos: una línea por regla, no una por archivo
    for ruta in rutas:
        nombre = relativa(ruta, proyecto).replace(os.sep, "/")
        regla = regla_de_exclusion(nombre, reglas)
        if regla:
            agrupados.setdefault(regla, []).append(nombre)
            continue
        try:
            grande = ruta.stat().st_size > 2000000
        except OSError:
            excluidos.append({"archivo": nombre, "motivo": "no se puede leer"})
            continue
        if grande:
            excluidos.append({"archivo": nombre, "motivo": "más de 2 MB"})
            continue
        texto = leer_texto(ruta)
        if generados in ruta.parents or MARCA_GENERADO in texto[:400]:
            excluidos.append({"archivo": nombre, "motivo": "generado por hb-design (la traducción de los tokens)"})
            continue
        resultado["archivos"] += 1
        for numero, linea in enumerate(texto.splitlines(), 1):
            if linea.lstrip().startswith(COMENTARIOS):  # «issue #123» en un comentario no es un color
                continue
            for coincide in COLOR_FIJO.finditer(linea):
                if alfa_de(coincide.group(0), nombre) == 0:  # totalmente transparente: no pinta ningún color
                    resultado["transparentes"] += 1
                    continue
                resultado["colores"].append({"archivo": nombre, "linea": numero, "texto": coincide.group(0),
                                             "fragmento": linea.strip()[:120]})
            referencias = len(REFERENCIA_TOKEN.findall(linea))
            if referencias:
                resultado["referencias"] += referencias
                resultado["referencias_por_archivo"][nombre] = resultado["referencias_por_archivo"].get(
                    nombre, 0) + referencias
    for (patron, motivo), nombres in agrupados.items():
        excluidos.append({"archivo": nombres[0] if len(nombres) == 1 else "%s (%d archivos: %s…)" % (
            patron, len(nombres), nombres[0]), "motivo": motivo})
    resultado["total_colores"] = len(resultado["colores"])
    return resultado


ICONO_LANZADOR = "res/{mipmap,drawable}*/ic_launcher*"  # cómo se muestra la regla automática


def exclusiones_de(carpeta):
    """Las reglas de exclusión del escaneo: la de los íconos del lanzador y las registradas con `auditar --excluir`."""
    registro = leer_json(Path(carpeta) / REGISTRO) or {}
    return [(e["patron"], e["motivo"]) for e in registro.get("exclusiones") or []]


def regla_de_exclusion(nombre, reglas):
    """(patrón, motivo) si el archivo (relativo al proyecto) queda fuera del escaneo, o None."""
    partes = nombre.split("/")
    if (len(partes) >= 3 and partes[-3] == "res" and partes[-2].startswith(("mipmap", "drawable"))
            and partes[-1].startswith("ic_launcher")):
        return (ICONO_LANZADOR, "ícono del lanzador (no es UI de la app)")
    for patron, motivo in reglas:
        limpio = patron.rstrip("/")
        if nombre == limpio or nombre.startswith(limpio + "/") or fnmatch.fnmatchcase(nombre, patron):
            return (patron, motivo)
    return None


def alfa_de(texto, archivo):
    """El alfa (0 a 1) de un color fijo escrito en hex o rgba(), o None si no se sabe. En Android (XML, Kotlin y Java)
    el hex de 4 u 8 cifras es #AARRGGBB; en CSS y en los demás, #RRGGBBAA."""
    argb = archivo.endswith((".xml", ".kt", ".java"))
    cifras = re.match(r"^#([0-9a-fA-F]+)$", texto) or re.match(r"^Color\(\s*0x([0-9a-fA-F]{8})$", texto)
    if cifras:
        h = cifras.group(1)
        if len(h) in (3, 6):
            return 1.0
        if len(h) in (4, 8):
            ancho = len(h) // 4
            alfa = h[:ancho] if argb or texto.startswith("Color") else h[-ancho:]
            return int(alfa, 16) / (15.0 if ancho == 1 else 255.0)
        return None
    funcion = re.match(r"^(?:rgba?|hsla?)\(([^)]*)\)$", texto)
    if funcion:
        valores = [v for v in re.split(r"[\s,/]+", funcion.group(1).strip()) if v]
        if len(valores) == 4:
            try:
                return float(valores[3].rstrip("%")) / (100.0 if valores[3].endswith("%") else 1.0)
            except ValueError:
                return None
        return 1.0
    return None


def hex_opaco(texto, archivo):
    """El color en «#rrggbb» (o «#rgb») si es un hex opaco; None con alfa o si no es hex (para los más usados)."""
    if not texto.startswith("#") or alfa_de(texto, archivo) != 1.0:
        return None
    h = texto[1:].lower()
    if len(h) == 8:
        h = h[2:] if archivo.endswith((".xml", ".kt", ".java")) else h[:6]
    elif len(h) == 4:
        h = h[1:] if archivo.endswith((".xml", ".kt", ".java")) else h[:3]
    return "#" + h


def imprimir_escaneo(resultado, borrados=False):
    """`borrados`: en `tarea --hecha`, un archivo de --archivos que ya no existe se toma como borrado a propósito."""
    print("Alcance: %s" % resultado.get("alcance", "todo el proyecto"))
    for archivo in resultado["faltan"]:
        print("· %s ya no existe: se toma como borrado (si no lo borraste, revisa la ruta)" % archivo if borrados
              else "⚠ No existe %s" % archivo)
    for excluido in resultado.get("excluidos") or []:
        print("· %s: %s, excluido" % (excluido["archivo"], excluido["motivo"]))
    if resultado.get("transparentes"):
        print("· %s totalmente transparentes: no pintan ningún color, no cuentan" % plural(
            resultado["transparentes"], "color", "colores"))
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
            print("  %+3d  %4d px%s%s" % (paso, px, "  font.size.%s" % nombre if nombre else "",
                                         "  ⚠ menos de %d px: solo para texto no esencial" % MINIMO_LEGIBLE
                                         if px < MINIMO_LEGIBLE else ""))
    else:
        base = args.base if args.base is not None else 4
        if base <= 0:
            raise Fallo("--base es mayor que 0.")
        desde, hasta = leer_pasos(args.pasos or PASOS_ESPACIO_DEFECTO)
        print("Espaciado: múltiplos de %s px" % num(base))
        for paso, px in escala_espacio(base, max(desde, 0), hasta):
            print("  %3d  %4s px%s" % (paso, num(px), "  space.%d" % paso if paso in PASOS_ESPACIO else ""))


def imprimir_direcciones(revision, carpeta, detalle=False):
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
            for par in [p for p in pares if detalle or not p["pasa"]]:
                print("  %s %s · %s · %s sobre %s: %s:1 (mínimo %s)" % (
                    "✔" if par["pasa"] else "✖", identificador, tema, par["texto"], par["fondo"],
                    cifra(par["relacion"]), num(par["minimo"])))
    for error in revision["errores"]:
        print("✖ %s" % error)
    for aviso in revision["avisos"]:
        print("⚠ %s" % aviso)


def colores_sin_respaldo(carpeta, datos):
    """Los colores de 1-direcciones.md atribuidos (en la misma línea) a una lectura del código `S-…` cuyo archivo no
    los contiene (como #rrggbb, #aarrggbb o 0x…). [(color, ids, archivos)]."""
    texto = leer_texto(Path(carpeta) / DIR_DIRECCIONES / "1-direcciones.md")
    fuentes, proyecto, resultado = (datos or {}).get("fuentes") or {}, None, []
    for linea in texto.splitlines():
        codigo = [fuentes[i] for i in re.findall(r"\bS-\d+\b", linea) if (fuentes.get(i) or {}).get("tipo") ==
                  "codigo" and fuentes[i].get("archivo")]
        if not codigo:
            continue
        proyecto = proyecto or Path(raiz(carpeta, datos))
        contenidos = [leer_texto(proyecto / re.sub(r":\d+(-\d+)?$", "", f["archivo"])).lower() for f in codigo]
        for color in re.findall(r"#([0-9a-fA-F]{8}|[0-9a-fA-F]{6})\b", linea):
            if not any(color.lower() in contenido for contenido in contenidos):
                resultado.append(("#" + color, [f["id"] for f in codigo], [f["archivo"] for f in codigo]))
    return resultado


def cmd_direcciones(args):
    proyecto, carpeta = resolver(args)
    revision = revisar_direcciones(carpeta)
    if (carpeta / REGISTRO).is_file():
        for color, ids, archivos in colores_sin_respaldo(carpeta, registro_o_vacio(carpeta)):
            revision["avisos"].append("1-direcciones.md atribuye %s a %s, pero no aparece en %s: cita la lectura "
                                      "que lo contiene o quita la atribución" % (color, ", ".join(ids),
                                                                                 ", ".join(archivos)))
    if args.json:
        print(json.dumps({"direcciones": [{
            "id": i, "archivo": e["archivo"], "nombre": (e.get("datos") or {}).get("nombre"), "errores": e["errores"],
            "avisos": e["avisos"], "pasa_aa": e["pasa_aa"],
            "pares": {t: [dict(p, relacion=float(cifra(p["relacion"]))) for p in pares]
                      for t, pares in e["pares"].items()}}
            for i, e in revision["direcciones"].items()], "errores": revision["errores"],
            "avisos": revision["avisos"]}, ensure_ascii=False))
        errores = len(revision["errores"]) + sum(len(e["errores"]) for e in revision["direcciones"].values())
        if errores:
            raise Fallo("Las direcciones tienen %d error%s." % (errores, "" if errores == 1 else "es"))
        return
    imprimir_direcciones(revision, carpeta, args.detalle)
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
    if args.unidad and not args.semilla:
        raise Fallo("--unidad va con --semilla.")
    if args.paquete and not args.traducir:
        raise Fallo("--paquete va con --traducir compose.")
    if args.semilla:
        datos = registro_o_vacio(carpeta)
        identificador = args.direccion or direccion_elegida(datos)
        if not identificador:
            raise Fallo("No hay una dirección elegida en la puerta 1: decide la puerta o pasa --direccion <id>.")
        rutas = sembrar_tokens(carpeta, direccion_valida(carpeta, identificador), args.forzar, args.unidad or "px")
        print("✔ Tokens sembrados desde la dirección %s: %s" % (identificador, ", ".join(r.name for r in rutas)))
        errores, avisos, resueltos = validar_tokens(carpeta, datos)
        imprimir_validacion(errores, avisos, resueltos)
        if errores:
            raise Fallo("Los tokens sembrados tienen %d error%s: ajusta la dirección o los tokens." % (
                len(errores), "" if len(errores) == 1 else "es"))
        return
    if args.quitar_par:
        partes = lista(args.quitar_par)
        if len(partes) != 2:
            raise Fallo("--quitar-par va como <frente>,<fondo>, igual que se registró con --par.")
        datos = cargar(carpeta)
        quedan = [p for p in datos.get("pares") or [] if (p.get("fg"), p.get("bg")) != tuple(partes)]
        if len(quedan) == len(datos.get("pares") or []):
            raise Fallo("No hay un par registrado %s sobre %s. Los registrados: %s." % (
                partes[0], partes[1], "; ".join("%s,%s" % (p.get("fg"), p.get("bg")) for p in datos.get("pares") or [])
                or "ninguno"))
        datos["pares"] = quedan
        guardar(carpeta, datos)
        print("✔ Par quitado: %s sobre %s." % tuple(partes))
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
    if args.json:
        print(json.dumps({"errores": resultado[0], "avisos": resultado[1],
                          "pares": pares_de_tokens(resultado[2], datos),
                          "tokens": OrderedDict((t, lista_plana(resultado[2][t])) for t in resultado[2])},
                         ensure_ascii=False))
        if resultado[0]:
            raise Fallo("Los tokens tienen %d error%s." % (len(resultado[0]), "" if len(resultado[0]) == 1 else "es"))
        return
    imprimir_validacion(*resultado)
    if resultado[2] and not args.traducir:
        imprimir_pares(pares_de_tokens(resultado[2], datos), args.detalle)
    if args.traducir:
        destinos = leer_destinos(args.traducir)
        paquete = paquete_kotlin(args.paquete) if args.paquete else None
        if paquete and "compose" not in destinos:
            raise Fallo("--paquete va con --traducir compose.")
        rutas = traducir(carpeta, datos, destinos, resultado, paquete)
        if paquete and (carpeta / REGISTRO).is_file():  # se recuerda para las traducciones siguientes
            datos.setdefault("traduccion", {})["paquete"] = paquete
            guardar(carpeta, datos)
        for ruta in rutas:
            print("✔ %s" % relativa(ruta, carpeta))
        return
    if resultado[0]:
        raise Fallo("Los tokens tienen %d error%s." % (len(resultado[0]), "" if len(resultado[0]) == 1 else "es"))



# ---------------------------------------------------------------------------------------------------------------
# Flujo: sesiones, roles, puertas y el registro

REPORTE = "reporte.html"
ESTADO_MD = "estado.md"
PROYECTO_MD = "proyecto.md"
TAREAS_MD = "tareas.md"
CARPETA_SKILL = Path(GUION).parent.parent
PLANTILLAS = CARPETA_SKILL / "assets" / "plantillas"
MARCA_PENDIENTE = re.compile(r"<por completar\b", re.I)
MODOS = ("guiado", "autonomo")
APLICAR = ("no", "tareas")
GITIGNORE = "# Generado por hb-design: la carpeta del diseño no se versiona (brief --versionar no).\n*\n"

EQUIPO = {"dueno": "Dueño", "jefe-producto": "Jefe de producto (y diseñador líder)", "director-arte": "Director de arte",
          "disenador-sistemas": "Diseñador de sistemas", "disenador-producto": "Diseñador de producto",
          "lider-tecnico": "Líder técnico", "auditor": "Auditor de UX y accesibilidad", "revisor": "Revisor",
          "juez": "Juez", "orquestador": "Orquestador"}
MODELOS = OrderedDict([("alto", "Opus 5.5"), ("intermedio", "Sonnet 5.5"), ("economico", "Haiku 5.5")])
ESFUERZO = {"alto": "alto", "intermedio": "medio", "economico": "bajo"}
ESFUERZO_CLI = {"alto": "high", "medio": "medium", "bajo": "low"}
FAMILIAS_CLAUDE = ("haiku", "sonnet", "opus", "fable")
NIVEL_REVISOR, NIVEL_JUEZ, NIVEL_ORQUESTADOR = "intermedio", "alto", "economico"

SESIONES = OrderedDict([
    ("0", {"nombre": "Brief", "rol": "jefe-producto", "nivel": "alto", "referencia": "references/brief.md",
           "lee": "SKILL.md y references/brief.md"}),
    ("1", {"nombre": "Dirección visual", "rol": "director-arte", "nivel": "alto", "referencia": "references/direccion.md",
           "lee": "references/direccion.md y references/fuentes.md"}),
    ("2", {"nombre": "Tokens", "rol": "disenador-sistemas", "nivel": "intermedio", "referencia": "references/tokens.md",
           "lee": "references/tokens.md"}),
    ("3", {"nombre": "Componentes y pantallas", "rol": "disenador-producto", "nivel": "alto",
           "referencia": "references/componentes.md", "lee": "references/componentes.md"}),
    ("4", {"nombre": "Aplicación", "rol": "lider-tecnico", "nivel": "intermedio", "referencia": "references/aplicacion.md",
           "lee": "references/aplicacion.md"}),
    ("5", {"nombre": "Auditoría", "rol": "auditor", "nivel": "intermedio", "referencia": "references/auditoria.md",
           "lee": "references/auditoria.md"}),
])
CON_REVISOR = ("2", "3")
CERRABLES = ("0", "1", "2", "3", "5")
DEPENDE = OrderedDict([("0", []), ("1", ["0"]), ("P1", ["1"]), ("2", ["P1"]), ("3", ["2"]), ("4", ["3"]), ("5", ["4"]),
                       ("P2", ["5"])])
PUERTAS = {1: "Dirección", 2: "Auditoría"}
PREGUNTA_PUERTA = {1: "¿Cuál dirección sirve mejor al brief y por qué?",
                   2: "¿Lo implementado cumple el sistema y la calidad pedida?"}
ETAPA_PUERTA = {1: ("1",), 2: ("2", "3", "5")}
RUBRICA_COMUN = (("R1", "fuentes con fecha"), ("R2", "nada inventado sobre el proyecto"), ("R3", "el brief"),
                 ("R4", "revisiones resueltas"))
RUBRICA_PUERTA = {
    1: (("D1", "cada dirección completa (paleta claro y oscuro, tipografía, espaciado, bordes, movimiento, componente, "
               "pantalla)"),
        ("D2", "la elegida pasa el contraste AA en sus pares (lo calcula el script)"),
        ("D3", "coherente con el tono, el público y las restricciones"),
        ("D4", "direcciones distintas entre sí"),
        ("D5", "principios extraídos, sin copiar ninguna marca")),
    2: (("A1", "contraste AA medido en claro y oscuro"), ("A2", "jerarquía y legibilidad"),
        ("A3", "estados implementados (vacío, cargando, error, deshabilitado)"),
        ("A4", "consistencia con los tokens (escaneo de código)"),
        ("A5", "heurísticas de Nielsen sin problemas de severidad 3 o 4 abiertos"),
        ("A6", "presupuesto de rendimiento (sin dato no cuenta en contra)"),
        ("A7", "celular y escritorio (capturas, sin scroll horizontal)"))}
VALORES_RUBRICA = ("cumple", "reservas", "no")
VEREDICTOS = {1: ("elegir", "reciclar", "pausar"), 2: ("seguir", "reciclar", "pausar")}
NOMBRE_VEREDICTO = {"elegir": ("Elegir", "bien"), "seguir": ("Seguir", "bien"), "reciclar": ("Reciclar", "aviso"),
                    "pausar": ("Pausar", "neutro")}
TIPOS_FUENTE = OrderedDict([("oficial", "oficial (estándar o guía)"), ("principios", "fuente de principios"),
                            ("referencia", "referencia del dueño o del proyecto"), ("codigo", "lectura del código")])
URGENCIAS = ("alta", "media", "baja")
# la urgencia de una tarea en el vocabulario de `risk` y `severity` del reporte de hb-implement (critico|alto|medio|bajo)
NIVEL_REPORTE = {"alta": "alto", "media": "medio", "baja": "bajo"}
TEMAS_AUDITORIA = ("claro", "oscuro")
ANCHOS = (375, 1280)  # px, en la web
ANCHO_MINIMO, ANCHO_MAXIMO = 240, 3840  # --ancho: px en la web, dp o pt en una app nativa
ANCHO_GRANDE = 600  # dp: desde aquí, ventana mediana o grande (tablet, plegable abierto, escritorio)
ESTADOS_HEURISTICA = ("cumple", "problemas", "no-aplica")
HEURISTICAS = OrderedDict([
    ("N1", "Visibilidad del estado del sistema"), ("N2", "Relación entre el sistema y el mundo real"),
    ("N3", "Control y libertad del usuario"), ("N4", "Consistencia y estándares"), ("N5", "Prevención de errores"),
    ("N6", "Reconocer antes que recordar"), ("N7", "Flexibilidad y eficiencia de uso"),
    ("N8", "Diseño estético y minimalista"),
    ("N9", "Ayudar a reconocer, diagnosticar y recuperarse de errores"), ("N10", "Ayuda y documentación")])
SEVERIDADES = {0: "no es un problema", 1: "cosmético", 2: "menor", 3: "mayor", 4: "catástrofe"}
METRICAS = OrderedDict([("lcp", ("LCP", "s")), ("inp", ("INP", "ms")), ("cls", ("CLS", "")), ("tbt", ("TBT", "ms")),
                        ("fcp", ("FCP", "s")), ("ttfb", ("TTFB", "ms")), ("ttid", ("TTID", "ms")),
                        ("ttfd", ("TTFD", "ms"))])  # ttid y ttfd: el arranque de una app nativa
SIN_PRESUPUESTO = "no aplica"  # brief --presupuesto no-aplica (una app nativa sin presupuesto del dueño)
PRESUPUESTO_DEFECTO = OrderedDict([("lcp", 2.5), ("inp", 200), ("cls", 0.1)])
ORIGENES_MEDIDA = OrderedDict([("lighthouse", "laboratorio (Lighthouse)"),
                               ("traza", "laboratorio (traza de rendimiento del navegador)"),
                               ("campo", "datos de campo"), ("manual", "medida a mano")])
AUSENTES = ("navegador", "lighthouse", "emulador", "medidas")  # medidas: las del presupuesto de una app nativa
ESTADOS_COMPONENTE = ("Normal", "Foco", "Deshabilitado", "Cargando", "Vacío", "Error")
ESTADOS_OBLIGATORIOS = ("Vacío", "Cargando", "Error", "Deshabilitado")
TRADUCCION_DE_STACK = {"web": "css", "compose": "compose", "swiftui": "swiftui", "flutter": "flutter"}
TRADUCCION_DE_PLATAFORMA = {"web": "css", "android": "compose", "ios": "swiftui"}
PIERDE = OrderedDict([
    ("navegador", "Las capturas y la prueba de ancho; el contraste se mide con los colores del código"),
    ("lighthouse", "Las medidas de laboratorio (LCP, CLS y TBT); quedan los datos de campo, si el dueño los tiene"),
    ("node", "Correr Lighthouse desde la terminal; queda Lighthouse desde las herramientas del navegador"),
    ("npx", "Correr Lighthouse con npx sin instalarlo (npx lo descarga al correrlo: pídeselo al dueño)"),
    ("emulador", "Las capturas del celular y de la ventana grande en la app nativa; el contraste se mide con los "
                 "colores del código")])
RUTAS_NAVEGADOR = (("Google Chrome", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
                   ("Chromium", "/Applications/Chromium.app/Contents/MacOS/Chromium"),
                   ("Microsoft Edge", "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"),
                   ("Google Chrome", "~/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
                   ("Chromium", "~/Applications/Chromium.app/Contents/MacOS/Chromium"),
                   ("Microsoft Edge", "~/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"))
COMANDOS_NAVEGADOR = (("Google Chrome", "google-chrome"), ("Google Chrome", "google-chrome-stable"),
                      ("Chromium", "chromium"), ("Chromium", "chromium-browser"), ("Microsoft Edge", "microsoft-edge"),
                      ("Microsoft Edge", "microsoft-edge-stable"))
FRAMEWORKS_WEB = (("next", "Next.js"), ("nuxt", "Nuxt"), ("@sveltejs/kit", "SvelteKit"), ("astro", "Astro"),
                  ("@remix-run/react", "Remix"), ("gatsby", "Gatsby"), ("@angular/core", "Angular"),
                  ("svelte", "Svelte"), ("solid-js", "Solid"), ("vue", "Vue"), ("preact", "Preact"),
                  ("react", "React"), ("lit", "Lit"))
MAX_PANTALLAS_SUPUESTAS = 5
CAMPOS_BRIEF = OrderedDict([
    ("producto", "Producto"), ("publico", "Público"), ("tono", "Tono"), ("referencias", "Referencias"),
    ("plataformas", "Plataformas"), ("pantallas", "Pantallas"), ("restricciones", "Restricciones"),
    ("presupuesto", "Presupuesto de rendimiento"), ("accesibilidad", "Accesibilidad"),
    ("traducir", "Traducción de los tokens"), ("herramientas", "Herramientas que tiene el dueño"), ("modo", "Modo"),
    ("aplicar", "Aplicar las tareas"), ("versionar", "Versionar la carpeta del diseño")])
OBLIGATORIOS_BRIEF = ("producto", "publico", "tono", "plataformas", "pantallas", "modo")


def plural(cantidad, singular, plural_=None):
    return "%d %s" % (cantidad, singular if cantidad == 1 else (plural_ or singular + "s"))


def y_lista(elementos, conector="y"):
    elementos = [str(e) for e in elementos]
    if len(elementos) <= 1:
        return "".join(elementos)
    return "%s %s %s" % (", ".join(elementos[:-1]), conector, elementos[-1])


def slug(texto):
    """'Botón principal' → 'boton-principal' (nombres de archivo de componentes y pantallas)."""
    texto = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", texto.lower()).strip("-")


def kebab(nombre):
    """'ProductDetail' → 'product-detail'."""
    return slug(re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "-", str(nombre)))


def siguiente_id(diccionario, prefijo):
    usados = [int(m.group(1)) for clave in diccionario for m in [re.match(r"%s-(\d+)$" % prefijo, clave)] if m]
    return "%s-%d" % (prefijo, max(usados or [0]) + 1)


def numero_id(ident):
    coincide = re.search(r"(\d+)$", str(ident))
    return int(coincide.group(1)) if coincide else 0


def raiz(carpeta, datos=None):
    """La raíz del proyecto de un diseño (la que anota el registro, o la carpeta de arriba)."""
    datos = registro_o_vacio(carpeta) if datos is None else datos
    if datos.get("proyecto"):
        return absoluta(Path(carpeta) / datos["proyecto"])
    return Path(carpeta).parent


def orden(resto, carpeta, datos=None):
    """El comando completo para el usuario: empieza con `cd <raíz> &&` y sirve en cualquier terminal."""
    return "cd %s && python3 -I %s %s --carpeta %s" % (shlex.quote(str(raiz(carpeta, datos))), shlex.quote(GUION),
                                                      resto, shlex.quote(str(carpeta)))


def con_rutas(texto):
    """Las referencias de la skill con su ruta absoluta: un subagente no sabe dónde está la carpeta de la skill."""
    texto = re.sub(r"(?<![\w/])references/([\w-]+\.md)", lambda m: str(CARPETA_SKILL / "references" / m.group(1)),
                   texto)
    texto = re.sub(r"(?<![\w/])assets/plantillas/([\w.-]+)", lambda m: str(PLANTILLAS / m.group(1)), texto)
    return re.sub(r"(?<![\w/.])SKILL\.md", str(CARPETA_SKILL / "SKILL.md"), texto)


def plantilla(nombre, reemplazos=None):
    texto = leer_texto(PLANTILLAS / nombre)
    for clave, valor in (reemplazos or {}).items():
        texto = texto.replace("{{%s}}" % clave, valor)
    return texto


def copiar_plantilla(carpeta, nombre, destino, reemplazos=None):
    """Copia una plantilla si el archivo todavía no existe; devuelve True si la copió."""
    ruta = Path(carpeta) / destino
    if ruta.exists():
        return False
    escribir(ruta, plantilla(nombre, reemplazos))
    return True


def pendientes_en(ruta):
    """Las líneas con `<por completar…>` que quedan en un archivo: [(archivo, número de línea)]."""
    return [(Path(ruta), n) for n, linea in enumerate(leer_texto(ruta).splitlines(), 1) if MARCA_PENDIENTE.search(linea)]


def secciones(texto, nivel=2):
    """OrderedDict título → contenido de las secciones `## …` (o `### …`) de un Markdown."""
    marca = "#" * nivel
    resultado = OrderedDict()
    partes = re.split(r"^%s (?!#)(.+?)\s*$" % re.escape(marca), texto, flags=re.M)
    for i in range(1, len(partes) - 1, 2):
        resultado[partes[i].strip()] = partes[i + 1]
    return resultado


def contenido_util(texto):
    """El texto de una sección sin comentarios HTML, sin subtítulos y sin espacios sobrantes."""
    texto = re.sub(r"<!--.*?-->", "", texto or "", flags=re.S)
    return "\n".join(l for l in texto.splitlines() if l.strip() and not l.lstrip().startswith("#")).strip()


def auditoria_de(datos):
    auditoria = datos.setdefault("auditoria", {})
    for clave, valor in (("capturas", []), ("contrastes", []), ("medidas", []), ("sin_herramienta", {}),
                         ("codigo", None), ("codigo_parcial", None)):
        auditoria.setdefault(clave, copy.deepcopy(valor))
    for contraste in auditoria["contrastes"]:  # cada medida con su id C-…, para corregirla o quitarla
        if not contraste.get("id"):
            contraste["id"] = "C-%d" % (max([numero_id(c["id"]) for c in auditoria["contrastes"] if c.get("id")] or
                                            [0]) + 1)
    return auditoria


def abrir(args, crear=False):
    proyecto, carpeta = resolver(args)
    datos = cargar(carpeta, crear_en=proyecto if crear else None)
    auditoria_de(datos)
    return proyecto, carpeta, datos


def modo_autonomo(datos):
    return datos["brief"].get("modo") == "autonomo"


def nombre_proyecto(carpeta, datos):
    return (datos.get("deteccion") or {}).get("nombre") or raiz(carpeta, datos).name


def pantallas_brief(datos):
    return list(datos["brief"].get("pantallas") or [])


def presupuesto_de(datos):
    """Las métricas del presupuesto; vacío si no hay o si es «no aplica» (una app nativa sin presupuesto)."""
    presupuesto = datos["brief"].get("presupuesto")
    return OrderedDict(presupuesto) if isinstance(presupuesto, dict) else OrderedDict()


def minimo_texto(datos):
    return 7.0 if str(datos["brief"].get("accesibilidad") or "AA").upper() == "AAA" else MINIMO_TEXTO


def destinos_de(datos):
    """Los stacks a los que se traducen los tokens: los del brief o, sin ellos, los del stack detectado."""
    if datos["brief"].get("traducir"):
        return list(datos["brief"]["traducir"])
    return destinos_detectados(datos.get("deteccion") or {}, datos["brief"].get("plataformas") or [])


def destinos_detectados(deteccion, plataformas=()):
    destinos = [TRADUCCION_DE_STACK[s["stack"]] for s in deteccion.get("stacks") or [] if s["stack"] in
                TRADUCCION_DE_STACK and not s.get("contenedor")]
    if not destinos:
        destinos = [TRADUCCION_DE_PLATAFORMA[p] for p in plataformas if p in TRADUCCION_DE_PLATAFORMA]
    return list(OrderedDict.fromkeys(destinos))


# ---------------------------------------------------------------------------------------------------------------
# Detección (lee el proyecto sin modificarlo)

def recorrer(proyecto, carpeta, extensiones=None, nombres=None, profundidad=8, limite=5000):
    """Los archivos del proyecto (sin dependencias, compilados, carpetas ocultas ni la carpeta del diseño)."""
    proyecto, propia = Path(proyecto), Path(carpeta).resolve()
    vistos = 0
    for actual, carpetas, archivos in os.walk(str(proyecto)):
        actual_ = Path(actual)
        nivel = len(actual_.relative_to(proyecto).parts)
        carpetas[:] = sorted(c for c in carpetas if c not in CARPETAS_OMITIDAS and not c.startswith(".")
                             and nivel < profundidad and (actual_ / c).resolve() != propia)
        for nombre in sorted(archivos):
            if (extensiones and nombre.endswith(extensiones)) or (nombres and nombre in nombres):
                yield actual_ / nombre
                vistos += 1
                if vistos >= limite:
                    return


def leer_paquete(ruta):
    try:
        paquete = json.loads(leer_texto(ruta) or "{}")
    except ValueError:
        return None
    return paquete if isinstance(paquete, dict) else None


def detectar_web(proyecto, carpeta):
    stacks = []
    for ruta in recorrer(proyecto, carpeta, nombres=("package.json",), profundidad=3):
        paquete = leer_paquete(ruta)
        if paquete is None:
            continue
        dependencias = {}
        for clave in ("dependencies", "devDependencies", "peerDependencies"):
            if isinstance(paquete.get(clave), dict):
                dependencias.update(paquete[clave])
        base = ruta.parent
        donde = relativa(base, proyecto).replace(os.sep, "/")
        if "react-native" in dependencias or "expo" in dependencias:
            stacks.append({"stack": "react-native", "framework": "React Native", "donde": donde,
                           "plataformas": ["android", "ios"], "nombre": paquete.get("name"),
                           "descripcion": paquete.get("description")})
            continue
        framework = next((nombre for dependencia, nombre in FRAMEWORKS_WEB if dependencia in dependencias), None)
        if not framework and any((base / d / "index.html").is_file() for d in ("", "public", "src")):
            framework = "HTML, CSS y JavaScript"
        if framework:
            stacks.append({"stack": "web", "framework": framework, "donde": donde, "plataformas": ["web"],
                           "nombre": paquete.get("name"), "descripcion": paquete.get("description")})
    if not stacks and any((Path(proyecto) / d / "index.html").is_file() for d in ("", "public", "src", "www")):
        stacks.append({"stack": "web", "framework": "HTML estático", "donde": ".", "plataformas": ["web"]})
    return stacks


def detectar_android(proyecto, carpeta):
    textos = [leer_texto(r) for r in recorrer(proyecto, carpeta, nombres=(
        "build.gradle", "build.gradle.kts", "libs.versions.toml", "settings.gradle", "settings.gradle.kts"),
        profundidad=4)]
    if not textos:
        return []
    todo = "\n".join(textos)
    android = re.search(r"com\.android\.(application|library)|androidApplication|androidLibrary|^\s*android\s*\{",
                        todo, re.M)
    multiplataforma = re.search(r"org\.jetbrains\.compose|compose-multiplatform|composeMultiplatform", todo)
    kmp = re.search(r"kotlin\(\"multiplatform\"\)|kotlin-multiplatform|kotlinMultiplatform", todo)
    compose = multiplataforma or re.search(r"androidx\.compose|compose\s*=\s*true|compose-bom|composeBom|"
                                           r"plugin\.compose|kotlin-compose", todo)
    nombre = re.search(r"rootProject\.name\s*=\s*[\"']([^\"']+)", todo)
    if compose:
        plataformas = ["android"] if android or not (multiplataforma or kmp) else []
        if multiplataforma or kmp:
            if re.search(r"ios(Arm64|X64|SimulatorArm64)", todo):
                plataformas.append("ios")
            if re.search(r"jvm\(\s*\"desktop\"|jvm\(\)", todo):
                plataformas.append("escritorio")
            if re.search(r"wasmJs|\bjs\(", todo):
                plataformas.append("web")
        return [{"stack": "compose", "framework": "Compose Multiplatform" if multiplataforma else "Jetpack Compose",
                 "donde": ".", "plataformas": plataformas or ["android"],
                 "nombre": nombre.group(1) if nombre else None}]
    if android:
        return [{"stack": "android-views", "framework": "Android con Views (XML)", "donde": ".",
                 "plataformas": ["android"], "nombre": nombre.group(1) if nombre else None}]
    return []


def detectar_ios(proyecto, carpeta):
    uikit = False
    for ruta in recorrer(proyecto, carpeta, extensiones=(".swift",), profundidad=8, limite=3000):
        texto = leer_texto(ruta)[:6000]
        if re.search(r"^import SwiftUI\b", texto, re.M):
            return [{"stack": "swiftui", "framework": "SwiftUI", "donde": ".", "plataformas": ["ios"]}]
        if re.search(r"^import UIKit\b", texto, re.M):
            uikit = True
    if uikit:
        return [{"stack": "uikit", "framework": "UIKit", "donde": ".", "plataformas": ["ios"]}]
    return []


def detectar_flutter(proyecto, carpeta):
    for ruta in recorrer(proyecto, carpeta, nombres=("pubspec.yaml",), profundidad=2):
        texto = leer_texto(ruta)
        if re.search(r"sdk:\s*flutter", texto):
            base = ruta.parent
            plataformas = [p for p, d in (("android", "android"), ("ios", "ios"), ("web", "web"),
                                          ("escritorio", "macos")) if (base / d).is_dir()]
            nombre = re.search(r"^name:\s*([\w-]+)", texto, re.M)
            return [{"stack": "flutter", "framework": "Flutter", "donde": relativa(base, proyecto).replace(os.sep, "/"),
                     "plataformas": plataformas or ["android", "ios"], "nombre": nombre.group(1) if nombre else None}]
    return []


def detectar_pantallas(proyecto, carpeta, stacks):
    """Las pantallas o rutas que ya existen, de forma ligera: [{"nombre", "origen"}] y el total."""
    encontradas = OrderedDict()

    def agregar(nombre, ruta):
        nombre = kebab(nombre) or "inicio"
        if nombre not in encontradas:
            encontradas[nombre] = dict(origen=relativa(ruta, proyecto).replace(os.sep, "/"),
                                       **senales_de_pantalla(ruta))

    tipos = {s["stack"] for s in stacks}
    if tipos & {"web", "react-native"}:
        for ruta in recorrer(proyecto, carpeta, extensiones=(".tsx", ".jsx", ".ts", ".js", ".vue", ".svelte",
                                                              ".astro", ".mdx", ".html"), profundidad=8, limite=4000):
            partes = relativa(ruta, proyecto).replace(os.sep, "/").split("/")
            archivo = partes[-1]
            base = archivo.split(".")[0]
            if archivo.endswith(".d.ts") or ARCHIVO_PRUEBA.search(archivo):
                continue
            if base in ("page", "+page") and ("app" in partes[:-1] or "routes" in partes[:-1]):
                inicio = max(i for i, p in enumerate(partes[:-1]) if p in ("app", "routes"))
                segmentos = [p for p in partes[inicio + 1:-1] if not p.startswith(("(", "[", "@", "_"))]
                agregar(segmentos[-1] if segmentos else "inicio", ruta)
            elif "pages" in partes[:-1] and not base.startswith(("_", "[")) and "api" not in partes:
                agregar("inicio" if base == "index" else base, ruta)
            elif any(p in ("screens", "views") for p in partes[:-1]) and archivo.endswith((".tsx", ".jsx", ".vue",
                                                                                            ".svelte")):
                agregar(re.sub(r"(Screen|View|Page)$", "", base) or base, ruta)
            elif archivo.endswith(".html") and (len(partes) == 1 or (len(partes) == 2 and partes[0] in (
                    "public", "src", "www"))):
                agregar("inicio" if base == "index" else base, ruta)
    if "compose" in tipos or "android-views" in tipos:
        for ruta in recorrer(proyecto, carpeta, extensiones=(".kt",), profundidad=12, limite=4000):
            texto = leer_texto(ruta)
            if "@Composable" in texto:
                for coincide in re.finditer(r"fun\s+([A-Z]\w*?)Screen\s*\(", texto):
                    agregar(coincide.group(1), ruta)
    if "swiftui" in tipos:
        for ruta in recorrer(proyecto, carpeta, extensiones=(".swift",), profundidad=10, limite=3000):
            for coincide in re.finditer(r"struct\s+([A-Z]\w*?)(?:Screen|View)\s*:\s*View\b", leer_texto(ruta)):
                if coincide.group(1) != "Content":
                    agregar(coincide.group(1), ruta)
    if "flutter" in tipos:
        for ruta in recorrer(proyecto, carpeta, extensiones=(".dart",), profundidad=10, limite=3000):
            for coincide in re.finditer(r"class\s+([A-Z]\w*?)(?:Screen|Page)\s+extends\s+State(?:less|ful)Widget",
                                        leer_texto(ruta)):
                agregar(coincide.group(1), ruta)
    lista_ = [dict(nombre=n, **info) for n, info in encontradas.items()]
    return lista_[:40], len(lista_)


def texto_plano(html):
    texto = re.sub(r"<[^>]+>|\{[^{}]*\}", " ", html)
    return re.sub(r"\s+", " ", texto).strip()


def senales_de_pantalla(ruta):
    """El <title>, los id de main y de las secciones y el primer h1 de un archivo de UI (para emparejar pantallas)."""
    if Path(ruta).suffix not in (".tsx", ".jsx", ".vue", ".svelte", ".astro", ".mdx", ".html"):
        return {}
    texto = leer_texto(ruta)[:200000]
    senales = {}
    titulo = re.search(r"<title[^>]*>(.*?)</title>", texto, re.S | re.I)
    if titulo and texto_plano(titulo.group(1)):
        senales["titulo"] = texto_plano(titulo.group(1))[:80]
    ids = [m.group(2) for m in re.finditer(r"<(main|section)\b[^>]*?\bid=[\"']([\w-]+)[\"']", texto, re.I)]
    if ids:
        senales["ids"] = ids[:10]
    h1 = re.search(r"<h1\b[^>]*>(.*?)</h1>", texto, re.S | re.I)
    if h1 and texto_plano(h1.group(1)):
        senales["h1"] = texto_plano(h1.group(1))[:80]
    return senales


def buscar_herramientas():
    """Las herramientas de la auditoría que hay en esta máquina (solo el nombre, nunca la ruta)."""
    navegador = None
    for nombre, ruta in RUTAS_NAVEGADOR:
        if os.path.isfile(os.path.expanduser(ruta)):
            navegador = nombre
            break
    if not navegador:
        for nombre, comando in COMANDOS_NAVEGADOR:
            if shutil.which(comando):
                navegador = nombre
                break
    return OrderedDict([("navegador", navegador), ("lighthouse", "lighthouse" if shutil.which("lighthouse") else None),
                        ("node", "node" if shutil.which("node") else None),
                        ("npx", "npx" if shutil.which("npx") else None)])


def correr_lista(comando, segundos=20):
    """La salida de un comando que solo lista (sin instalar nada), o None si falla o no está."""
    try:
        hecho = subprocess.run(comando, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                               timeout=segundos, universal_newlines=True)
    except (OSError, subprocess.SubprocessError):
        return None
    return hecho.stdout if hecho.returncode == 0 else None


def sdk_android():
    """La carpeta del SDK de Android (ANDROID_HOME, ANDROID_SDK_ROOT o la de por defecto), si existe."""
    candidatas = [os.environ.get("ANDROID_HOME"), os.environ.get("ANDROID_SDK_ROOT"), "~/Library/Android/sdk",
                  "~/Android/Sdk", os.path.join(os.environ.get("LOCALAPPDATA") or "~", "Android", "Sdk")]
    for candidata in candidatas:
        if candidata and Path(os.path.expanduser(candidata)).is_dir():
            return Path(os.path.expanduser(candidata))
    return None


def buscar_emulador(plataformas):
    """El emulador de Android (sus AVD) y el simulador de iOS (en macOS), solo si la app es de esas plataformas.
    Solo lista lo instalado: no instala ni arranca nada, y guarda el nombre, nunca la ruta."""
    encontrados = []
    if "android" in plataformas:
        sdk = sdk_android()
        binario = sdk and next((sdk / "emulator" / n for n in ("emulator", "emulator.exe")
                                if (sdk / "emulator" / n).is_file()), None)
        salida = correr_lista([str(binario), "-list-avds"]) if binario else None
        avds = [l for l in (salida or "").splitlines() if l.strip() and not l.startswith(("INFO", "WARNING", "ERROR"))]
        if avds:
            encontrados.append("emulador de Android (%s)" % plural(len(avds), "AVD", "AVD"))
    if "ios" in plataformas and sys.platform == "darwin":
        # simctl directo desde la carpeta de Xcode: `xcrun` sin las herramientas instaladas abre su instalador
        xcode = (correr_lista(["xcode-select", "-p"], 5) or "").strip()
        simctl = Path(xcode) / "usr" / "bin" / "simctl" if xcode else None
        salida = correr_lista([str(simctl), "list", "devices", "available"]) if simctl and simctl.is_file() else None
        dispositivos = re.findall(r"\([0-9A-F]{8}-[0-9A-F-]{27}\)", salida or "")
        if dispositivos:
            encontrados.append("simulador de iOS (%s)" % plural(len(dispositivos), "dispositivo"))
    return ", ".join(encontrados) or None


def es_nativa(plataformas):
    """Una app sin web: las capturas salen del emulador o del simulador y los anchos van en dp."""
    return bool(plataformas) and "web" not in plataformas


def herramientas_relevantes(plataformas):
    """Las herramientas de la auditoría que importan para estas plataformas (las de AUSENTES)."""
    relevantes = []
    if not plataformas or "web" in plataformas:
        relevantes += ["navegador", "lighthouse"]
    if "android" in plataformas or "ios" in plataformas:
        relevantes.append("emulador")
    return relevantes


def detectar_producto(proyecto):
    """La carpeta de hb-product, si existe (su PRD da el producto, el público y las pantallas)."""
    agents = Path(proyecto) / "AGENTS.md"
    candidatas = []
    if agents.is_file():
        seccion = re.search(r"^## Producto[^\n]*\n(.*?)(?=^## |\Z)", leer_texto(agents), re.M | re.S)
        linea = seccion and re.search(r"^[\s*-]*\**Carpeta:?\**:?\s*`?([^`\n]+?)`?\s*$", seccion.group(1), re.M)
        if linea:
            candidatas.append(Path(proyecto) / linea.group(1).strip())
    candidatas.append(Path(proyecto) / "product")
    for ruta in candidatas:
        if (ruta / "producto.json").is_file():
            prd = next((r for r in sorted(ruta.glob("*prd*.md"))), None)
            return {"carpeta": relativa(ruta, proyecto).replace(os.sep, "/"),
                    "prd": relativa(prd, proyecto).replace(os.sep, "/") if prd else None}
    return None


def primer_parrafo(texto):
    """El primer párrafo de texto de un Markdown (sin títulos, listas, tablas ni citas)."""
    for bloque in re.split(r"\n\s*\n", texto or ""):
        bloque = bloque.strip()
        if bloque and not bloque.startswith(("#", ">", "|", "-", "*", "!", "[", "<", "`", "@")):
            limpio = re.sub(r"\s+", " ", re.sub(r"[*_`]", "", bloque))
            return limpio[:240].rstrip() + ("…" if len(limpio) > 240 else "")
    return None


def marcar_contenedor_ios(proyecto, carpeta, stacks):
    """En Compose Multiplatform con iOS, la app de SwiftUI que solo aloja la UI de Compose (iosApp, sin vistas propias)
    no es otro stack: queda como contenedor, sin traducción de tokens ni plataforma propia."""
    if not any(s["stack"] == "compose" and s.get("framework") == "Compose Multiplatform" and "ios" in (
            s.get("plataformas") or []) for s in stacks):
        return
    for s in stacks:
        if s["stack"] == "swiftui" and not detectar_pantallas(proyecto, carpeta, [{"stack": "swiftui"}])[1]:
            s.update(contenedor=True, plataformas=[],
                     framework="SwiftUI (solo el contenedor de la app de iOS; la UI es de Compose Multiplatform)")


def detectar_proyecto(proyecto, carpeta):
    proyecto = Path(proyecto)
    stacks = detectar_flutter(proyecto, carpeta)
    web = detectar_web(proyecto, carpeta)
    stacks += web
    if not any(s["stack"] in ("flutter", "react-native") for s in stacks):
        stacks += detectar_android(proyecto, carpeta) + detectar_ios(proyecto, carpeta)
    marcar_contenedor_ios(proyecto, carpeta, stacks)
    plataformas = list(OrderedDict.fromkeys(p for s in stacks for p in s.get("plataformas") or []))
    agents = proyecto / "AGENTS.md"
    texto_agents = leer_texto(agents) if agents.is_file() else ""
    # La línea `Perfil:` manda: otra (como `Instalador:`) puede nombrar un perfil que no es el de la UI
    linea_perfil = re.search(r"^[\s*-]*Perfil:\s*(.+)$", texto_agents, re.M)
    perfil = re.search(r"hb-stack-[a-z0-9-]+", linea_perfil.group(1) if linea_perfil else texto_agents)
    seccion = re.search(r"^## Dise[ñn]o[^\n]*\n(.*?)(?=^## |\Z)", texto_agents, re.M | re.S)
    linea = seccion and re.search(r"^[\s*-]*\**Carpeta:?\**:?\s*`?([^`\n]+?)`?\s*$", seccion.group(1), re.M)
    pantallas, total = detectar_pantallas(proyecto, carpeta, stacks)
    escaneo = escanear_codigo(proyecto, carpeta)
    frecuencia = OrderedDict()
    for color in escaneo["colores"]:
        clave = hex_opaco(color["texto"], color["archivo"])  # un velo con alfa no es un color de la identidad
        if clave:
            frecuencia[clave] = frecuencia.get(clave, 0) + 1
    frecuentes = sorted(frecuencia.items(), key=lambda par: (-par[1], par[0]))[:8]
    herramientas = buscar_herramientas()
    if "emulador" not in herramientas and (set(plataformas) & {"android", "ios"}):
        herramientas["emulador"] = buscar_emulador(plataformas)
    nombre = next((s.get("nombre") for s in stacks if s.get("nombre")), None) or proyecto.name
    return {"fecha": ahora(), "nombre": nombre, "stacks": stacks, "plataformas": plataformas,
            "perfil": perfil.group(0) if perfil else None, "agents": agents.is_file(),
            "seccion_diseno": bool(seccion), "carpeta_agents": linea.group(1).strip() if linea else None,
            "pantallas": pantallas, "pantallas_total": total, "herramientas": herramientas,
            "colores": {"total": escaneo["total_colores"], "archivos": len({c["archivo"] for c in escaneo["colores"]}),
                        "frecuentes": [[c, n] for c, n in frecuentes], "referencias": escaneo["referencias"]},
            "producto": detectar_producto(proyecto), "git": raiz_git(proyecto) is not None,
            "descripcion": next((s.get("descripcion") for s in stacks if s.get("descripcion")), None)}


def producto_de_documentos(proyecto, deteccion):
    """(texto, de dónde) para el supuesto del producto: el PRD de hb-product, el AGENTS.md o el README."""
    producto = deteccion.get("producto") or {}
    candidatos = []
    if producto.get("prd"):
        candidatos.append((Path(proyecto) / producto["prd"], "el PRD de hb-product (%s)" % producto["prd"]))
    candidatos += [(Path(proyecto) / "AGENTS.md", "el AGENTS.md del proyecto"),
                   (Path(proyecto) / "README.md", "el README del proyecto")]
    for ruta, origen_ in candidatos:
        if ruta.is_file():
            texto = leer_texto(ruta)
            texto = re.sub(r"^---\n.*?\n---\n", "", texto, flags=re.S)
            parrafo = primer_parrafo(re.sub(r"^#[^\n]*\n", "", texto, count=1))
            if parrafo:
                return parrafo, "lo dice %s" % origen_
    if deteccion.get("descripcion"):
        return deteccion["descripcion"], "lo dice el package.json"
    return None, None


# ---------------------------------------------------------------------------------------------------------------
# El estado del flujo

def sesion_datos(datos, sesion):
    return datos["sesiones"].get(sesion) or {}


def cerrada(datos, sesion):
    return bool(sesion_datos(datos, sesion).get("cerrada"))


def estado_revision(datos, sesion):
    if sesion not in CON_REVISOR:
        return "sin revisión"
    revision = sesion_datos(datos, sesion).get("revision") or {}
    if not cerrada(datos, sesion):
        return "devuelta" if revision.get("estado") == "devuelta" else "abierta"
    return revision.get("estado") if revision.get("estado") in ("aprobada", "observada") else "pendiente"


def revisada(datos, sesion):
    return sesion not in CON_REVISOR or estado_revision(datos, sesion) in ("aprobada", "observada")


def ordenar_tareas(tareas):
    return sorted(tareas, key=lambda t: numero_id(t["id"]))


def tareas_abiertas(datos, bloqueantes=False):
    """Las tareas por aplicar (ni hechas ni marcadas como no aplicadas). Con `bloqueantes`, las que detienen la sesión
    4: sin las de la auditoría (esas se aplican después de cerrar la 5) ni las del dueño (`--duenio`)."""
    abiertas = [t for t in ordenar_tareas(datos["tareas"].values()) if not t.get("hecha") and not t.get("no_aplicada")]
    if bloqueantes:
        return [t for t in abiertas if t.get("sesion") != "5" and not t.get("duenio")]
    return abiertas


def tareas_de_auditoria(datos, abiertas=True):
    """Las tareas que dejó la auditoría (sesión 5), sin las del dueño: abiertas o, con `abiertas=False`, hechas."""
    return [t for t in ordenar_tareas(datos["tareas"].values()) if t.get("sesion") == "5" and not t.get("duenio")
            and not t.get("no_aplicada") and bool(t.get("hecha")) != abiertas]


def tareas_del_duenio(datos):
    """Las tareas que solo puede hacer el dueño (contenido, fotos…): no van a hb-implement ni bloquean."""
    return [t for t in tareas_abiertas(datos) if t.get("duenio")]


def estado_tarea(tarea):
    if tarea.get("hecha"):
        return "hecha"
    if tarea.get("no_aplicada"):
        return "no aplicada: %s" % tarea["no_aplicada"]["nota"]
    return "para el dueño" if tarea.get("duenio") else "por aplicar"


def revisar_reverificacion(datos):
    """Con la 5 cerrada y aplicadas las tareas que dejó, la 5 se reabre una vez para volver a medir lo que tocaron;
    después va al juez. Devuelve los T-… que hay que reverificar, o []."""
    sesion = sesion_datos(datos, "5")
    if not sesion.get("cerrada") or sesion.get("reverificada") or tareas_de_auditoria(datos):
        return []
    hechas = [t["id"] for t in tareas_de_auditoria(datos, abiertas=False) if not t.get("reverificada")]
    if not hechas:
        return []
    sesion.pop("cerrada", None)
    sesion.pop("cerrada_ts", None)
    sesion["reverificacion"] = hechas
    invalidar_juicios(datos, "5")
    return hechas


def decision_vigente(datos, puerta):
    for decision in reversed(datos["decisiones"]):
        if decision.get("puerta") == puerta and decision.get("vigente"):
            return decision
    return None


def cumplido(datos, nodo):
    if nodo == "P1":
        decision = decision_vigente(datos, 1)
        return bool(decision and decision["decision"] == "elegir")
    if nodo == "P2":
        decision = decision_vigente(datos, 2)
        return bool(decision and decision["decision"] == "seguir")
    if nodo == "4":
        return cumplido(datos, "3") and not tareas_abiertas(datos, bloqueantes=True)
    if nodo == "5" and tareas_de_auditoria(datos):
        return False  # las tareas de la auditoría se aplican (y se reverifican) antes del juez
    return cerrada(datos, nodo) and revisada(datos, nodo)


def disponible(datos, nodo):
    return all(cumplido(datos, previo) for previo in DEPENDE[nodo])


def pausada(datos):
    for puerta in (1, 2):
        decision = decision_vigente(datos, puerta)
        if decision and decision["decision"] == "pausar":
            return decision
    return None


def sesiones_abiertas(datos):
    if pausada(datos):
        return []
    return [s for s in CERRABLES if not cerrada(datos, s) and disponible(datos, s)]


def revisiones_pendientes(datos):
    return [s for s in CON_REVISOR if estado_revision(datos, s) == "pendiente"]


def observadas(datos, sesiones):
    return [s for s in sesiones if estado_revision(datos, s) == "observada"]


def juicio_vigente(datos, puerta):
    for juicio in reversed(datos["juicios"]):
        if juicio["puerta"] == puerta and juicio.get("vigente"):
            return juicio
    return None


def invalidar_juicios(datos, sesion):
    for puerta, etapa in ETAPA_PUERTA.items():
        if sesion in etapa:
            for juicio in datos["juicios"]:
                if juicio["puerta"] == puerta:
                    juicio["vigente"] = False


def puerta_pendiente(datos):
    """La puerta que espera al juez o la decisión, o None."""
    if pausada(datos):
        return None
    for puerta in (1, 2):
        if disponible(datos, "P%d" % puerta) and not decision_vigente(datos, puerta):
            return puerta
    return None


def reciclajes(datos, puerta):
    return [s for d in datos["decisiones"] if d["puerta"] == puerta and d["decision"] == "reciclar"
            for s in d.get("sesiones", [])]


def dependientes(sesion):
    """Las sesiones que dependen de esta (para reabrirlas en un reciclaje)."""
    resultado = []
    for nodo, previos in DEPENDE.items():
        if sesion in previos and not nodo.startswith("P"):
            resultado.append(nodo)
            resultado += dependientes(nodo)
    return resultado


def marcar_reapertura(datos, sesion):
    """Lo que cambia al reabrir una sesión: si es la 2 y los tokens ya se integraron, hay que volver a integrarlos."""
    if sesion == "2" and any(t.get("integracion") and t.get("hecha") for t in datos["tareas"].values()):
        datos["sesiones"][sesion]["reintegrar"] = True


def reabrir_sesiones(datos, sesiones):
    reabiertas = []
    for sesion in list(sesiones) + [d for s in sesiones for d in dependientes(s)]:
        if sesion in reabiertas or sesion not in CERRABLES or not cerrada(datos, sesion):
            continue
        anterior = sesion_datos(datos, sesion)
        nuevo = {"reabierta": ahora(), "reaperturas": int(anterior.get("reaperturas") or 0) + 1}
        if anterior.get("revision"):
            nuevo["revisiones_anteriores"] = list(anterior.get("revisiones_anteriores") or []) + [anterior["revision"]]
        datos["sesiones"][sesion] = nuevo
        marcar_reapertura(datos, sesion)
        invalidar_juicios(datos, sesion)
        reabiertas.append(sesion)
    return sorted(reabiertas, key=list(SESIONES).index)


def nombre_nodo(nodo):
    if nodo.startswith("P"):
        return "la puerta %s (%s)" % (nodo[1], PUERTAS[int(nodo[1])])
    if nodo == "4":
        return "la sesión 4 (quedan tareas por aplicar)"
    return "la sesión %s · %s" % (nodo, SESIONES[nodo]["nombre"])


def nombre_rol(rol):
    return EQUIPO.get(rol, rol)


def modelo_de(datos, nivel):
    return (datos.get("modelos") or {}).get(nivel) or MODELOS[nivel]


def alias_subagente(datos, nivel):
    for palabra in re.split(r"[\s_.-]+", modelo_de(datos, nivel).lower()):
        if palabra in FAMILIAS_CLAUDE:
            return palabra
    return None


def direccion_elegida_datos(carpeta, datos):
    """(id, datos de la dirección) de la elegida, o (None, None)."""
    identificador = direccion_elegida(datos)
    if not identificador:
        return None, None
    try:
        return identificador, direccion_valida(carpeta, identificador)
    except Fallo:
        return identificador, None


# ---------------------------------------------------------------------------------------------------------------
# Componentes y pantallas (lo que lee `cerrar --sesion 3` y el reporte)

# El nombre de un componente es un slug: lo primero tras `componente:` (también entre acentos graves); lo demás se
# ignora. Se busca en la línea sin tildes y en minúsculas
NOMBRADO = re.compile(r"componente:\s*`?([a-z0-9][a-z0-9-]*)")
RUTA_TOKEN = re.compile(r"`([a-z][\w-]*(?:\.[\w-]+)+)`")


def componentes_nombrados(carpeta):
    """OrderedDict slug → slug de los componentes que nombran las pantallas (`componente: <slug>`)."""
    nombrados = OrderedDict()
    for ruta in sorted((Path(carpeta) / DIR_PANTALLAS).glob("*.md")):
        for linea in leer_texto(ruta).splitlines():
            if MARCA_PENDIENTE.search(linea):
                continue
            plana = "".join(c for c in unicodedata.normalize("NFKD", linea) if not unicodedata.combining(c)).lower()
            for coincide in NOMBRADO.finditer(plana):
                nombre = coincide.group(1).strip("-")
                if nombre:
                    nombrados.setdefault(nombre, nombre)
    return nombrados


def plantillas_sin_usar(carpeta):
    """Las plantillas de components/ que ninguna pantalla cita y siguen intactas (como las dejó el script)."""
    nombrados = componentes_nombrados(carpeta)
    sobrantes = []
    for ruta in sorted((Path(carpeta) / DIR_COMPONENTES).glob("*.md")):
        if ruta.stem in nombrados:
            continue
        texto = leer_texto(ruta)
        titulo = re.match(r"# Componente · (.+)\n", texto)
        if titulo and texto == plantilla("componente.md", {"nombre": titulo.group(1)}):
            sobrantes.append(ruta)
    return sobrantes


def estados_componente(texto):
    """{estado: "definido" | "no aplica" | "sin motivo" | "vacío" | "por completar" | "falta"} de un componente."""
    estados = secciones(secciones(texto).get("Estados", ""), nivel=3)
    resultado = OrderedDict()
    for estado in ESTADOS_COMPONENTE:
        if estado not in estados:
            resultado[estado] = "falta"
            continue
        cuerpo = contenido_util(estados[estado])
        if MARCA_PENDIENTE.search(cuerpo):
            resultado[estado] = "por completar"
        elif not cuerpo:
            resultado[estado] = "vacío"
        elif re.match(r"^\W*No aplica\b", cuerpo, re.I):
            motivo = re.sub(r"^\W*No aplica\W*", "", cuerpo, flags=re.I).strip()
            resultado[estado] = "no aplica" if len(motivo) >= 3 else "sin motivo"
        else:
            resultado[estado] = "definido"
    return resultado


def tokens_citados(texto):
    return list(OrderedDict.fromkeys(RUTA_TOKEN.findall(secciones(texto).get("Tokens", ""))))


def orden_celular(texto):
    """(posición de «Celular», posición de «Tablet y escritorio» o «Escritorio») en una pantalla, o None."""
    titulos = list(secciones(texto).keys())
    celular = next((i for i, t in enumerate(titulos) if re.search(r"celular|m[oó]vil", t, re.I)), None)
    escritorio = next((i for i, t in enumerate(titulos) if re.search(r"escritorio|tablet", t, re.I)), None)
    return celular, escritorio


def nombres_de_tokens(carpeta, datos):
    """Los nombres de los tokens (los del tema claro y los de base) o None si no hay tokens válidos."""
    try:
        errores, _, resueltos = validar_tokens(carpeta, datos)
    except Fallo:
        return None
    if not resueltos:
        return None
    return set(resueltos.get("light", {})) | set(resueltos.get("dark", {}))


# ---------------------------------------------------------------------------------------------------------------
# Lo que le falta a cada sesión para cerrar

def faltas_brief(datos):
    return [c for c in OBLIGATORIOS_BRIEF if datos["brief"].get(c) in (None, "", [], {})]


def problemas_archivo(carpeta, relativa_):
    ruta = Path(carpeta) / relativa_
    if not ruta.is_file():
        return ["falta %s" % relativa_]
    pendientes = pendientes_en(ruta)
    if pendientes:
        return ["%s tiene %s (línea %s)" % (relativa_, plural(len(pendientes), "marca <por completar>",
                                                               "marcas <por completar>"),
                                            ", ".join(str(n) for _, n in pendientes[:6]))]
    return []


def problemas_componente(ruta, nombres):
    texto = leer_texto(ruta)
    problemas = []
    nombre = "%s/%s" % (DIR_COMPONENTES, ruta.name)
    pendientes = pendientes_en(ruta)
    if pendientes:
        problemas.append("%s tiene marcas <por completar> (línea %s)" % (nombre, ", ".join(
            str(n) for _, n in pendientes[:6])))
    titulos = secciones(texto)
    for seccion in ("Uso", "Tokens", "Estados", "Accesibilidad"):
        if seccion not in titulos:
            problemas.append("%s no tiene la sección «## %s»" % (nombre, seccion))
    estados = estados_componente(texto)
    for estado in ESTADOS_OBLIGATORIOS:
        valor = estados[estado]
        if valor in ("falta", "vacío"):
            problemas.append("%s: falta el estado «%s» (su texto o «No aplica: <motivo>»)" % (nombre, estado))
        elif valor == "sin motivo":
            problemas.append("%s: «No aplica» del estado «%s» va con su motivo" % (nombre, estado))
    if nombres is not None:
        inexistentes = [t for t in tokens_citados(texto) if t not in nombres]
        if inexistentes:
            problemas.append("%s cita tokens que no existen: %s" % (nombre, ", ".join(inexistentes)))
    return problemas


CITA_FUENTE = re.compile(r"\bS-\d+\b")


def entregables_sesion(carpeta, sesion):
    """Los Markdown que escribe cada sesión (donde se citan las fuentes S-…)."""
    carpeta = Path(carpeta)
    if sesion == "1":
        return [carpeta / DIR_DIRECCIONES / "1-direcciones.md"]
    if sesion == "2":
        return [carpeta / DIR_TOKENS / "2-tokens.md"]
    if sesion == "3":
        return sorted((carpeta / DIR_PANTALLAS).glob("*.md")) + sorted((carpeta / DIR_COMPONENTES).glob("*.md"))
    if sesion == "5":
        return [carpeta / DIR_AUDITORIA / "5-auditoria.md"]
    return []


def fuentes_citadas(carpeta, datos, sesion):
    """Las S-… registradas que citan los entregables de la sesión (aunque se registraran en otra)."""
    citas = set()
    for ruta in entregables_sesion(carpeta, sesion):
        citas.update(i.upper() for i in CITA_FUENTE.findall(leer_texto(ruta)))
    return sorted((i for i in citas if i in datos["fuentes"]), key=numero_id)


def roles_sin_nombrar(carpeta, datos):
    """Con Compose en el brief: los roles de ROLES_COLORSCHEME que 2-tokens.md no nombra (como palabra suelta, no
    como parte de una ruta de token: `color.primary.default` no nombra el rol `primary`)."""
    ruta = Path(carpeta) / DIR_TOKENS / "2-tokens.md"
    if "compose" not in destinos_de(datos) or not ruta.is_file():
        return []
    texto = leer_texto(ruta)
    return [rol for rol in ROLES_COLORSCHEME if not re.search(r"(?<![A-Za-z0-9_.])%s(?![A-Za-z0-9_.])" % rol, texto)]


def pendientes_sesion(carpeta, datos, sesion):
    carpeta = Path(carpeta)
    faltas = []
    if sesion in ("2", "3") and not any(f["sesion"] == sesion for f in datos["fuentes"].values()) and not \
            fuentes_citadas(carpeta, datos, sesion):
        faltas.append("ninguna fuente de esta sesión: registra con `fuente --sesion %s` cada estándar que citas "
                      "(--tipo oficial) y cada lectura del código (--tipo codigo), o cita en los entregables una S-… "
                      "ya registrada" % sesion)
    if sesion == "0":
        if not datos.get("deteccion"):
            faltas.append("correr `detectar` (proyecto.md es la base de «nada inventado»)")
        faltan = faltas_brief(datos)
        if faltan:
            faltas.append("el brief no tiene %s (`brief --%s …`%s)" % (
                y_lista(faltan), faltan[0], "; en el modo autónomo, `brief --supuestos`" if modo_autonomo(datos)
                else ""))
    elif sesion == "1":
        revision = revisar_direcciones(carpeta)
        faltas += revision["errores"]
        for entrada in revision["direcciones"].values():
            for error in entrada["errores"]:
                faltas.append("%s/%s: %s" % (DIR_DIRECCIONES, entrada["archivo"], error))
        faltas += problemas_archivo(carpeta, "%s/1-direcciones.md" % DIR_DIRECCIONES)
        if not any(f["tipo"] == "principios" for f in datos["fuentes"].values()):
            faltas.append("registrar al menos una fuente de principios (`fuente --sesion 1 --tipo principios …`)")
        if not (carpeta / DIR_DIRECCIONES / TABLERO).is_file():
            faltas.append("el tablero (`tablero`)")
    elif sesion == "2":
        errores, _, resueltos = validar_tokens(carpeta, datos)
        if errores:
            faltas.append("los tokens tienen %s (`tokens`): %s" % (plural(len(errores), "error", "errores"),
                                                                   "; ".join(errores[:3])))
        fuentes_tokens = [r for r in (carpeta / DIR_TOKENS).glob("*.json")] if (carpeta / DIR_TOKENS).is_dir() else []
        ultima = max([r.stat().st_mtime for r in fuentes_tokens] or [0])
        for destino in destinos_de(datos):
            generado = carpeta / DIR_GENERADOS / DESTINOS[destino]
            if not generado.is_file():
                faltas.append("la traducción a %s (`tokens --traducir %s`)" % (destino, destino))
            elif generado.stat().st_mtime < ultima:
                faltas.append("%s es anterior a los tokens: vuelve a traducir (`tokens --traducir %s`)" % (
                    relativa(generado, carpeta), destino))
        faltas += problemas_archivo(carpeta, "%s/2-tokens.md" % DIR_TOKENS)
        sin_rol = roles_sin_nombrar(carpeta, datos)
        if sin_rol:
            faltas.append("tokens/2-tokens.md no nombra %d rol%s del ColorScheme de Material 3 (la tabla rol → "
                          "token, tokens.md · Compose): %s" % (len(sin_rol), "" if len(sin_rol) == 1 else "es",
                                                               ", ".join(sin_rol)))
    elif sesion == "3":
        nombres = nombres_de_tokens(carpeta, datos)
        for pantalla in pantallas_brief(datos):
            relativa_ = "%s/%s.md" % (DIR_PANTALLAS, pantalla)
            problemas = problemas_archivo(carpeta, relativa_)
            faltas += problemas
            if (carpeta / relativa_).is_file():
                celular, escritorio = orden_celular(leer_texto(carpeta / relativa_))
                if celular is None:
                    faltas.append("%s no tiene la sección «## Celular»" % relativa_)
                if escritorio is None:
                    faltas.append("%s no tiene la sección «## Tablet y escritorio»" % relativa_)
                if celular is not None and escritorio is not None and celular > escritorio:
                    faltas.append("%s: «Celular» va antes que «Tablet y escritorio» (celular primero)" % relativa_)
            if not any(t.get("pantalla") == pantalla for t in datos["tareas"].values()):
                faltas.append("ninguna tarea para la pantalla %s (`tarea --texto \"…\" --pantalla %s`)" % (
                    pantalla, pantalla))
        nombrados = componentes_nombrados(carpeta)
        for clave, nombre in nombrados.items():
            if not (carpeta / DIR_COMPONENTES / ("%s.md" % clave)).is_file():
                faltas.append("falta %s/%s.md (las pantallas nombran «componente: %s»)" % (DIR_COMPONENTES, clave,
                                                                                           nombre))
        for ruta in sorted((carpeta / DIR_COMPONENTES).glob("*.md")):
            faltas += problemas_componente(ruta, nombres)
        if not nombrados and not list((carpeta / DIR_COMPONENTES).glob("*.md")):
            faltas.append("ningún componente: las pantallas nombran cada uno como «componente: <nombre>»")
    elif sesion == "5":
        auditoria = auditoria_de(datos)
        sin = auditoria["sin_herramienta"]
        faltan_n = [n for n in HEURISTICAS if n not in datos["heuristicas"]]
        if faltan_n:
            faltas.append("las heurísticas %s sin estado (`heuristica --n … --estado …`)" % ", ".join(faltan_n))
        for pantalla in pantallas_brief(datos):
            herramienta = "emulador" if unidad_ancho(datos) == "dp" else "navegador"
            if herramienta not in sin:
                faltan_c = ["%s %s" % (a, t) for t in TEMAS_AUDITORIA for a in anchos_faltantes(datos, {
                    c["ancho"] for c in auditoria["capturas"] if c["pantalla"] == pantalla and c["tema"] == t
                    and not c.get("caso")})]
                if faltan_c:
                    faltas.append("capturas de %s: %s (`auditar --captura …` o `auditar --sin-herramienta %s`)" % (
                        pantalla, ", ".join(faltan_c), herramienta))
            for tema in TEMAS_AUDITORIA:
                if not any(c["pantalla"] == pantalla and c["tema"] == tema for c in auditoria["contrastes"]):
                    faltas.append("ningún contraste medido en %s, tema %s (`auditar --contraste …`)" % (pantalla, tema))
        if "lighthouse" not in sin and "medidas" not in sin:
            metricas = {m["metrica"] for m in auditoria["medidas"]}
            faltan_m = [k for k in presupuesto_de(datos) if k not in metricas and not (k == "inp" and "tbt" in
                                                                                         metricas)]
            if faltan_m and unidad_ancho(datos) == "dp":  # app nativa: el arranque no lo mide Lighthouse
                faltas.append("las medidas de %s (`auditar --medida … --origen manual|campo`; sin forma de medirlas, "
                              "`auditar --sin-herramienta medidas --motivo \"…\"`)" % ", ".join(faltan_m))
            elif faltan_m:
                faltas.append("las medidas de %s (`auditar --medida …` o `auditar --sin-herramienta lighthouse`)" %
                              ", ".join(faltan_m))
        if not auditoria.get("codigo"):
            faltas.append("el escaneo del código (`auditar --codigo`)")
        faltas += problemas_archivo(carpeta, "%s/5-auditoria.md" % DIR_AUDITORIA)
    return faltas


def plantillas_de_sesion(carpeta, datos):
    """Al abrirse cada sesión, deja sus entregables con la plantilla (sin pisar lo que ya existe)."""
    nombre = nombre_proyecto(carpeta, datos)
    for sesion in sesiones_abiertas(datos):
        if sesion == "1":
            copiar_plantilla(carpeta, "1-direcciones.md", "%s/1-direcciones.md" % DIR_DIRECCIONES, {"nombre": nombre})
        elif sesion == "2":
            copiar_plantilla(carpeta, "2-tokens.md", "%s/2-tokens.md" % DIR_TOKENS, {"nombre": nombre})
        elif sesion == "3":
            for pantalla in pantallas_brief(datos):
                copiar_plantilla(carpeta, "pantalla.md", "%s/%s.md" % (DIR_PANTALLAS, pantalla), {"nombre": pantalla})
            for clave, nombre_c in componentes_nombrados(carpeta).items():
                copiar_plantilla(carpeta, "componente.md", "%s/%s.md" % (DIR_COMPONENTES, clave), {"nombre": nombre_c})
        elif sesion == "5":
            copiar_plantilla(carpeta, "5-auditoria.md", "%s/5-auditoria.md" % DIR_AUDITORIA, {"nombre": nombre})
            (Path(carpeta) / DIR_CAPTURAS).mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------------------------------------------
# Auditoría: lo vigente

def contrastes_bajo_minimo(datos):
    return [c for c in auditoria_de(datos)["contrastes"] if not c["pasa"]]


def estado_medida(datos, medida):
    limite = presupuesto_de(datos).get(medida["metrica"])
    if limite is None:
        return "sin presupuesto"
    return "cumple" if medida["valor"] <= limite else "sobre"


def medidas_sobre_presupuesto(datos):
    return [m for m in auditoria_de(datos)["medidas"] if estado_medida(datos, m) == "sobre"]


def hallazgos_graves(datos):
    return [h for h in datos["hallazgos"].values() if h["severidad"] >= 3 and hallazgo_abierto(h)]


def etiqueta_hallazgo(hallazgo):
    """La heurística del hallazgo y, si es de la especificación, la sesión que afecta."""
    partes = [hallazgo.get("heuristica") or "especificación"]
    if hallazgo.get("sesion_afectada"):
        partes.append("afecta a la sesión %s" % hallazgo["sesion_afectada"])
    return " · ".join(partes)


def hallazgo_abierto(hallazgo):
    """Ni resuelto ni dejado como decisión del dueño (`--para-duenio`)."""
    return not hallazgo.get("resuelto") and not hallazgo.get("para_duenio")


def hallazgos_del_duenio(datos):
    return [h for h in ordenar_tareas(datos["hallazgos"].values()) if h.get("para_duenio") and not h.get("resuelto")]


def texto_valor(metrica, valor):
    unidad = METRICAS[metrica][1]
    return "%s%s" % (num(valor), (" " + unidad) if unidad else "")


# ---------------------------------------------------------------------------------------------------------------
# Tareas para hb-implement

def tarea_para_aplicar(datos):
    """Con `brief --aplicar tareas`, la próxima tarea que el orquestador manda a hb-implement (la integración de los
    tokens primero, después los componentes compartidos y luego las pantallas, por urgencia); None si no hay o si el
    dueño no lo autorizó."""
    if datos["brief"].get("aplicar") != "tareas" or pausada(datos) or not cumplido(datos, "3") or cumplido(datos,
                                                                                                          "P2"):
        return None
    # las del dueño no van a hb-implement; las de la auditoría, cuando la 5 terminó de auditar
    candidatas = [t for t in tareas_abiertas(datos) if not t.get("duenio") and (t.get("sesion") != "5" or cerrada(
        datos, "5"))]
    candidatas.sort(key=clave_aplicacion)
    return candidatas[0] if candidatas else None


def clave_aplicacion(tarea):
    """El orden de aplicar: la integración de los tokens, los componentes (sin pantalla) y las pantallas, cada grupo
    por urgencia."""
    return (not tarea.get("integracion"), bool(tarea.get("pantalla")), URGENCIAS.index(tarea.get("urgencia") or
                                                                                       "media"), numero_id(tarea["id"]))


def esperando_tareas(datos):
    """Sin `--aplicar tareas`: las tareas que el dueño tiene que hacer antes de la auditoría o, con la 5 cerrada, las
    que dejó la auditoría (antes del juez)."""
    if pausada(datos) or not cumplido(datos, "3") or cumplido(datos, "P2"):
        return []
    if not cumplido(datos, "4"):
        return sorted(tareas_abiertas(datos, bloqueantes=True), key=clave_aplicacion)
    return sorted(tareas_de_auditoria(datos), key=clave_aplicacion) if cerrada(datos, "5") else []


def sesion_de_tarea(datos):
    abiertas = sesiones_abiertas(datos)
    for sesion in ("5", "3", "2", "1", "0"):
        if sesion in abiertas:
            return sesion
    return "5" if cerrada(datos, "5") else "4"


def crear_tarea(datos, texto, pantalla=None, archivos=None, urgencia="media", integracion=False, sesion=None,
                duenio=False):
    ident = siguiente_id(datos["tareas"], "T")
    datos["tareas"][ident] = {"id": ident, "texto": texto.strip(), "pantalla": pantalla, "archivos": archivos or [],
                              "urgencia": urgencia, "sesion": sesion or sesion_de_tarea(datos), "creada": ahora(),
                              "creada_ts": time.time()}
    if integracion:
        datos["tareas"][ident]["integracion"] = True
    if duenio:
        datos["tareas"][ident]["duenio"] = True
    return datos["tareas"][ident]


RUTA_CODIGO = re.compile(r"`([\w@.-]+(?:/[\w@.-]+)*\.(?:kt|kts|swift|dart|css|scss|ts|tsx|js|jsx|vue|svelte|xml))`")


def archivos_integracion(carpeta):
    """Las rutas del proyecto que nombra 2-tokens.md · Integración en el stack (entre acentos graves): las que toca la
    tarea de integración. Se omiten las de la carpeta del diseño (tokens/…)."""
    texto = secciones(leer_texto(Path(carpeta) / DIR_TOKENS / "2-tokens.md")).get("Integración en el stack", "")
    rutas = []
    for ruta in RUTA_CODIGO.findall(texto):
        if "/" in ruta and not ruta.startswith((DIR_TOKENS + "/", DIR_GENERADOS + "/")) and ruta not in rutas:
            rutas.append(ruta)
    return rutas


def tarea_de_integracion(carpeta, datos):
    """Al cerrar la 2: la tarea de integrar los tokens, si no existe (o si se reabrió después de integrarlos)."""
    integraciones = [t for t in datos["tareas"].values() if t.get("integracion")]
    abierta = any(not t.get("hecha") and not t.get("no_aplicada") for t in integraciones)
    reintegrar = datos["sesiones"].get("2", {}).pop("reintegrar", False)
    anteriores, actuales = datos.get("tokens_cerrados"), planos_de_tokens(carpeta, datos)
    datos["tokens_cerrados"] = actuales  # lo que copia la integración vigente: la base del próximo «Vuelve a integrar»
    if integraciones and (abierta or not reintegrar):
        return None
    archivos = ", ".join("%s/%s" % (DIR_GENERADOS, DESTINOS[d]) for d in destinos_de(datos)) or DIR_GENERADOS
    if not integraciones:
        texto = ("Integra los tokens en el proyecto: copia %s (desde %s) adonde dice tokens/2-tokens.md · Integración "
                 "en el stack, conecta el tema claro y el oscuro (el del sistema) y reemplaza lo que esa sección dice "
                 "que reemplazan. Las demás tareas usan esta." % (archivos, carpeta))
        return crear_tarea(datos, texto, urgencia="alta", integracion=True, sesion="2",
                           archivos=archivos_integracion(carpeta))
    previa = ordenar_tareas(integraciones)[-1]["id"]
    cambios = cambios_de_tokens(anteriores, actuales) if anteriores else None
    if cambios is None:
        que = "compara tokens/generated/ con lo que integró %s (no hay registro de sus valores)" % previa
    elif not cambios:
        que = "ningún valor cambió (cambió la documentación o la traducción)"
    else:
        que = "%s: %s%s" % (plural(len(cambios), "token cambió", "tokens cambiaron"), "; ".join(cambios[:25]),
                            "; y %d más (`diseno.py listar tokens`)" % (len(cambios) - 25) if len(cambios) > 25 else "")
    texto = ("Vuelve a integrar los tokens: la sesión 2 se reabrió después de %s y %s. Copia de nuevo %s (desde %s) "
             "sobre lo que integró %s (el tema claro y el oscuro ya están conectados) y revisa los usos de los tokens "
             "cambiados o quitados." % (previa, que, archivos, carpeta, previa))
    return crear_tarea(datos, texto, urgencia="alta", integracion=True, sesion="2")


def planos_de_tokens(carpeta, datos):
    """{tema: {ruta: valor}} de los tokens válidos (para comparar una integración con la anterior), o None."""
    try:
        _, _, resueltos = validar_tokens(carpeta, datos)
    except Fallo:
        return None
    if not resueltos:
        return None
    return {t: dict(lista_plana(resueltos[t])) for t in TEMAS if resueltos.get(t)}


def cambios_de_tokens(antes, despues):
    """Los tokens que cambiaron entre dos `planos_de_tokens`: «ruta (claro a → b)», «+ruta» (nuevo), «−ruta» (quitado)."""
    rutas = sorted(set(r for planos in (antes, despues) for t in planos.values() for r in t))
    cambios = []
    for ruta in rutas:
        en_antes = any(ruta in antes.get(t, {}) for t in TEMAS)
        en_despues = any(ruta in despues.get(t, {}) for t in TEMAS)
        if not en_antes:
            cambios.append("+%s" % ruta)
        elif not en_despues:
            cambios.append("−%s" % ruta)
        else:
            temas = ["%s %s → %s" % (TEMA_PALETA[t], antes.get(t, {}).get(ruta, "—"), despues.get(t, {}).get(ruta, "—"))
                     for t in TEMAS if antes.get(t, {}).get(ruta) != despues.get(t, {}).get(ruta)]
            if temas:
                cambios.append("%s (%s)" % (ruta, ", ".join(temas)))
    return cambios


# ---------------------------------------------------------------------------------------------------------------
# Los textos de cada paso (autor, revisor, juez, implementación)

INSTRUCCIONES = {
    "0": "Corre `diseno.py detectar` y lee proyecto.md: el stack, el perfil hb-stack-*, la sección `## Diseño` de "
         "AGENTS.md, las pantallas que existen y las herramientas. Haz al dueño todas las preguntas del brief en una "
         "sola tanda (references/brief.md · 2), sin repetir lo que el pedido o la detección ya dicen, y regístralas con "
         "`diseno.py brief`. Si existe la carpeta de hb-product, el producto, el público y las pantallas salen de su "
         "PRD: regístralo con `diseno.py fuente --sesion 0 --tipo referencia`.",
    "1": "Abre las fuentes de references/fuentes.md que sirven a este producto y registra cada página que citas con "
         "`diseno.py fuente --sesion 1 --tipo principios` (y su vigencia). Extrae principios con palabras y valores "
         "propios y escribe 2 o 3 direcciones distintas en directions/a.json, b.json (y c.json), con el formato de "
         "assets/plantillas/direccion.json, cada una completa y con sus pares AA (`diseno.py direcciones` los mide). "
         "Completa directions/1-direcciones.md (ya tiene su plantilla); `cerrar` genera el tablero. Ningún entregable "
         "nombra una marca (los nombres técnicos de plataformas, APIs y estándares, como Material 3 o WCAG, sí).",
    "2": "Parte de la dirección elegida con `diseno.py tokens --semilla` (`--unidad rem` si el stack lo pide); ajusta "
         "los tokens (tokens/*.tokens.json, DTCG 2025.10) y valídalos con `diseno.py tokens` hasta que no haya errores "
         "(imprime el contraste de cada par en cada tema; `diseno.py listar tokens` da la lista plana); suma con "
         "`diseno.py tokens --par` los pares que piden los componentes previstos. Traduce con `diseno.py tokens "
         "--traducir %(destinos)s` y completa tokens/2-tokens.md (ya tiene su plantilla), con cómo se integra en el "
         "stack según el AGENTS.md del proyecto y su perfil. Registra con `diseno.py fuente --sesion 2` cada estándar "
         "que citas (--tipo oficial, con su fecha) y cada lectura del código en la que te apoyas (--tipo codigo "
         "--archivo <ruta>), y cita su S-… en 2-tokens.md: sin al menos una fuente, la 2 no cierra.",
    "3": "Especifica cada pantalla del brief (%(pantallas)s) en screens/<pantalla>.md (ya tienen su plantilla), "
         "celular primero, con cada componente como `componente: <nombre>`. Al nombrarlos, el script deja la "
         "plantilla de cada uno en components/ en su siguiente comando (`diseno.py estado` basta). Completa cada "
         "componente con sus estados y su accesibilidad, usando solo tokens que existen (`diseno.py listar tokens`). "
         "Registra al menos una tarea por pantalla con `diseno.py tarea --texto \"…\" --pantalla <pantalla>` (tareas.md "
         "las muestra; `cerrar` las busca en el registro) y la de integrar los tokens ya existe; lo que solo puede dar "
         "el dueño (fotos, textos legales) va con `--duenio`. Las tareas no se solapan: lo que tiene su propia tarea de "
         "componente (sin --pantalla) no se reimplementa en la de una pantalla. La especificación describe el diseño "
         "objetivo, no el código actual: lo que hoy hace el código («Hoy el código…») va en el texto de la tarea. Si "
         "falta un token, no lo agregues a tokens/: regístralo con `diseno.py hallazgo --sesion-afectada 2 …` y decide "
         "el juez. Registra con `diseno.py fuente --sesion 3` cada guía que "
         "citas (--tipo oficial o principios) y cada lectura del código (--tipo codigo --archivo <ruta>); cita la S-… "
         "de una guía en la especificación y la de una lectura del código en la tarea, junto a «Hoy el código…»: sin "
         "al menos una fuente, la 3 no cierra.",
    "5": "Registra la herramienta que falte con `diseno.py auditar --sin-herramienta %(herramientas)s --motivo "
         "\"…\"`. Por cada pantalla (%(pantallas)s): capturas %(capturas)s en claro y oscuro (`diseno.py auditar "
         "--captura`), al menos un contraste medido por tema (`diseno.py auditar --contraste`) y las medidas del "
         "presupuesto, si hay (`diseno.py auditar --medida`). Corre `diseno.py auditar --codigo`, califica las 10 heurísticas "
         "(`diseno.py heuristica`, con `--estado no-aplica` y su nota si no aplica) y registra cada problema como "
         "hallazgo (`diseno.py hallazgo`, con su severidad). Lo que hay que corregir en el código va como `diseno.py "
         "tarea`: se aplica después de cerrar y la 5 vuelve una vez para reverificar lo que tocó. Lo que exige cambiar "
         "los tokens, los componentes o las pantallas no es una tarea ni se edita: regístralo como hallazgo con "
         "`diseno.py hallazgo --sesion-afectada 2|3 …` y decide el juez (reciclar). No edites la carpeta del diseño "
         "(salvo audit/) ni corras `reabrir`. Completa audit/5-auditoria.md (ya tiene su plantilla). "
         "Solo lees el código: no lo modificas.",
}


def corta(resto):
    """Un comando en el texto de un paso: `diseno.py <resto>` (el texto define una vez el script y la carpeta)."""
    return "diseno.py %s" % resto


def linea_script(carpeta):
    return ("Reglas de hb-design: " + str(CARPETA_SKILL / "SKILL.md") + "\n"
            "Script: `python3 -I %s --carpeta %s` · Carpeta: %s · En este texto, `diseno.py <comando>` es ese script "
            "con esa carpeta (sirve desde cualquier lugar).\nEscribe cada comando completo: en zsh, un comando o una lista "
            "guardados en una variable no se separan en palabras (`$cmd`, `set -- $par` en un bucle dan un solo "
            "argumento o ninguno): escribe los valores a mano o usa `${=var}`. No leas estado.md ni diseno.json." % (shlex.quote(GUION), shlex.quote(str(carpeta)),
                                                                          carpeta))


def notas_revisor(datos, sesion):
    """Las notas de la revisión aprobada de la sesión anterior: (sesión revisada, notas) o None."""
    previa = {"3": "2", "5": "3"}.get(sesion)
    if not previa:
        return None
    revision = sesion_datos(datos, previa).get("revision") or {}
    ronda = (revision.get("rondas") or [{}])[-1]
    if revision.get("estado") == "aprobada" and ronda.get("resultado") == "aprobada" and ronda.get("observaciones"):
        return previa, ronda["observaciones"]
    return None


def decision_que_reabrio(datos, sesion):
    for decision in reversed(datos["decisiones"]):
        if decision["decision"] == "reciclar":
            sesiones = decision.get("sesiones", [])
            if sesion in sesiones or any(sesion in dependientes(s) for s in sesiones):
                return decision
    return None


def alcance_de_tareas(tareas):
    """(pantallas, archivos) que tocaron unas tareas: los archivos de su `--hecha` o, si no, los de la tarea."""
    archivos = sorted(set(a for t in tareas for a in ((t.get("hecha") or {}).get("archivos") or t.get("archivos")
                                                      or [])))
    return sorted(set(t["pantalla"] for t in tareas if t.get("pantalla"))), archivos


NOMBRES_GENERICOS = {"index", "page", "layout", "main", "app", "theme", "color", "colors", "type", "styles", "style",
                     "tokens", "designtokens", "strings"}


def texto_usos_compartidos(proyecto, carpeta, datos, ids):
    """La reverificación sigue a los componentes compartidos: los archivos de UI que usan lo que tocaron las tareas
    (por el nombre del archivo, p. ej. BotonFavorito) fuera de sus pantallas. None si no hay."""
    _, archivos = alcance_de_tareas([datos["tareas"][i] for i in ids if i in datos["tareas"]])
    simbolos = OrderedDict()
    for archivo in archivos:
        nombre = Path(archivo).name.split(".")[0]
        if len(nombre) >= 4 and nombre.lower() not in NOMBRES_GENERICOS and Path(archivo).suffix in (
                ".kt", ".swift", ".dart", ".tsx", ".jsx", ".vue", ".svelte", ".ts", ".js"):
            simbolos[nombre] = re.compile(r"\b%s\b" % re.escape(nombre))
    if not simbolos:
        return None
    usos = OrderedDict((s, []) for s in simbolos)
    propios = set(archivos)
    for leidos, ruta in enumerate(archivos_ui(proyecto, carpeta)):
        if leidos >= 3000:
            break
        relativa_ = relativa(ruta, Path(proyecto).resolve()).replace(os.sep, "/")
        if relativa_ in propios or ruta.suffix == ".xml":
            continue
        texto = leer_texto(ruta)[:200000]
        for simbolo, patron in simbolos.items():
            if len(usos[simbolo]) < 5 and patron.search(texto):
                usos[simbolo].append(relativa_)
    partes = ["%s también lo usan %s" % (s, ", ".join(otros)) for s, otros in usos.items() if otros]
    if not partes:
        return None
    return ("Componentes compartidos: %s. Mira también esas pantallas (captura y contraste del componente), aunque "
            "no sean las de las tareas." % "; ".join(partes))


def recortar(texto, largo=90):
    texto = " ".join(str(texto or "").split())
    return texto if len(texto) <= largo else texto[:largo - 1] + "…"


def texto_reapertura(datos, sesion, decision):
    """Lo que recibe una sesión reabierta por un reciclaje (la reciclada y las que dependen de ella): el texto del juez,
    qué cambió, sus hallazgos de especificación y qué hacer si un pedido no se puede cumplir."""
    propia = sesion in decision.get("sesiones", [])
    origen = "recicló la %s" % y_lista(decision.get("sesiones", [])) + ("" if propia else " y esta depende de ella")
    partes = ["Reapertura: el juez de la puerta %d %s. Lo que pidió el juez (para todas las sesiones reabiertas; haz "
              "lo que toca a la tuya): «%s» (las notas del revisor que cite: `%s`)" % (
                  decision["puerta"], origen, decision.get("resolver", ""), corta("listar revisiones"))]
    if sesion == "5":
        hechas = [t for t in ordenar_tareas(datos["tareas"].values()) if t.get("hecha") and t["id"] not in
                  (decision.get("hechas_antes") or [])]
        pantallas, archivos = alcance_de_tareas(hechas)
        if hechas:
            partes.append("Lo que cambió es el código: desde la puerta se aplicaron %s (%s; %s)." % (
                y_lista(t["id"] for t in hechas), "pantallas: %s" % ", ".join(pantallas) if pantallas else
                "sin pantalla propia", "archivos: %s" % ", ".join(archivos) if archivos else "sin archivos anotados"))
        partes.append("Tu auditoría ya existe: vuelve a medir lo que tocaron esas tareas y lo que pide el juez "
                      "(reemplaza las capturas y los contrastes afectados con la misma pantalla, ancho, tema y lugar; "
                      "`diseno.py auditar --codigo`), marca resueltos los hallazgos corregidos (`diseno.py hallazgo "
                      "--id A-… --resuelto \"<cómo>\"`) y actualiza solo las secciones afectadas de "
                      "audit/5-auditoria.md; lo demás queda como estaba.")
    elif propia:
        partes.append("Tus entregables ya existen: actualízalos con lo que pide el juez; lo demás queda como estaba.")
    else:
        partes.append("Tus entregables ya existen: actualiza lo que cambió en la %s (%s) y lo que el juez pide a esta "
                      "sesión; lo demás queda como estaba." % (y_lista(decision.get("sesiones", [])), "tokens/ y "
                      "`diseno.py listar tokens`" if "2" in decision.get("sesiones", []) else "sus entregables"))
    if sesion in ("2", "3"):
        abiertos = [h for h in sorted(datos["hallazgos"].values(), key=lambda x: numero_id(x["id"]))
                    if h.get("sesion_afectada") == sesion and hallazgo_abierto(h)]
        if abiertos:
            partes.append("Hallazgos de la auditoría sobre esta sesión: %s. Cuando tu entregable corrija uno, márcalo "
                          "con `diseno.py hallazgo --id A-… --resuelto \"<qué cambiaste>\"`%s; los que no corrijas "
                          "quedan abiertos para el juez." % ("; ".join("%s (%s)" % (h["id"], recortar(h["texto"], 80))
                                                                      for h in abiertos),
                                                            " y, si el cambio pide tocar el código, crea su tarea "
                                                            "(`diseno.py tarea`)" if sesion == "3" else
                                                            " (si ya se integraron, `cerrar` crea la tarea de volver "
                                                            "a integrarlos)"))
    partes.append("Si algo de lo que pide el juez no se puede cumplir, no lo fuerces: escribe en tu entregable el "
                  "motivo y lo que haces en su lugar, y dilo en tu resumen (lo ve el juez).")
    return " ".join(partes)


def usos_compartidos(carpeta, datos):
    """texto_usos_compartidos de la reverificación abierta, calculado una sola vez y guardado en el registro (recorre
    los archivos de UI: sin esto, cada comando de la 5 lo repetiría). None si no hay reverificación."""
    sesion_d = datos["sesiones"].get("5") or {}
    if not sesion_d.get("reverificacion"):
        return None
    ids = list(sesion_d["reverificacion"])
    cache = sesion_d.get("usos_compartidos") or {}
    if cache.get("ids") != ids:
        cache = {"ids": ids, "texto": texto_usos_compartidos(raiz(carpeta, datos), carpeta, datos, ids)}
        sesion_d["usos_compartidos"] = cache
    return cache["texto"]


def texto_reverificacion(datos, ids):
    tareas = [datos["tareas"][i] for i in ids if i in datos["tareas"]]
    pantallas, archivos = alcance_de_tareas(tareas)
    return ("Reverificación (la 5 vuelve una sola vez): se aplicaron %s, que dejó la auditoría. Vuelve a medir solo lo "
            "que tocaron esas tareas (%s; %s): reemplaza las capturas y los contrastes afectados (`diseno.py auditar "
            "--captura` o `--contraste` con la misma pantalla, ancho, tema y lugar), corre `%s`, marca resueltos los "
            "hallazgos corregidos (`diseno.py hallazgo --id A-… --resuelto \"<cómo>\"`) y actualiza solo las "
            "secciones afectadas de audit/5-auditoria.md (el escaneo es del proyecto completo: es la cifra que ve el juez). "
            "Lo demás queda como estaba; una tarea nueva solo por un problema nuevo de severidad 3 o 4." % (
                y_lista(t["id"] for t in tareas), "pantallas: %s" % ", ".join(pantallas) if pantallas else
                "sin pantalla propia", "archivos: %s" % ", ".join(archivos) if archivos else "sin archivos anotados",
                corta("auditar --codigo")))


def texto_sesion(carpeta, datos, sesion):
    info = SESIONES[sesion]
    sesion_d = sesion_datos(datos, sesion)
    proyecto = raiz(carpeta, datos)
    cabecera = ("Usa hb-design (de sus reglas bastan las generales y las de tu sesión). Eres %s en la sesión %s · %s (diseño de "
                "«%s», proyecto %s). Lee %s.\n%s" % (nombre_rol(info["rol"]), sesion, info["nombre"],
                                                     nombre_proyecto(carpeta, datos), proyecto,
                                                     con_rutas(info["lee"]), linea_script(carpeta)))
    cierre = ("Al terminar: `%s`. Devuelve un resumen corto (lo que dejaste, sus IDs y lo que no se pudo); no pegues "
              "`siguiente`. No hagas commit ni push y no modifiques el código de la app." % corta(
                  "cerrar --sesion %s" % sesion))
    autonomo = ("Modo autónomo: no preguntes nada al dueño; lo que falte va como supuesto (`%s`) o, en la auditoría, "
                "como herramienta ausente." % corta("supuesto --clave <nombre-corto> --valor \"…\" --motivo \"…\""))\
        if modo_autonomo(datos) else None
    if sesion_d.get("correccion"):
        ronda = ((sesion_d.get("revision") or {}).get("rondas") or [{}])[-1]
        if ronda.get("resultado") == "reabierta":
            pedido = "Reabierta después de cerrada: %s" % ronda.get("observaciones", "")
        else:
            pedido = "Corrección pedida por el revisor (una sola vuelta): %s" % ronda.get("observaciones", "")
        return "\n".join([cabecera, pedido, "Corrige solo esos puntos, sin rehacer la sesión. Lo registrado se corrige "
                          "con su comando (`diseno.py tarea --id T-… --texto \"…\"`, `diseno.py fuente --id S-… "
                          "--resumen \"…\"`).", cierre])
    if sesion == "5" and sesion_d.get("reverificacion"):
        ids = list(sesion_d["reverificacion"])
        return "\n".join([l for l in (cabecera, texto_reverificacion(datos, ids), usos_compartidos(carpeta, datos),
                                      autonomo, cierre) if l])
    reemplazos = {"destinos": ",".join(destinos_de(datos)) or "<css|compose|swiftui|flutter>",
                  "pantallas": ", ".join(pantallas_brief(datos)) or "las del brief",
                  "herramientas": "|".join(herramientas_relevantes(datos["brief"].get("plataformas") or [])),
                  "capturas": "a 375 y 1280 px" if unidad_ancho(datos) == "px" else (
                      "en dp desde el emulador o el simulador, una de celular (menos de %d dp, por ejemplo 360) y una "
                      "de ventana grande (600 u 840 dp, la que pida la especificación)" % ANCHO_GRANDE)}
    if sesion == "0" and modo_autonomo(datos):
        instruccion = ("Modo autónomo, sin preguntas: corre `diseno.py detectar`, registra lo que diga el pedido con "
                       "`diseno.py brief` y completa el resto con `diseno.py brief --modo autonomo --supuestos` "
                       "(references/brief.md · Modo autónomo).")
    else:
        instruccion = INSTRUCCIONES[sesion] % reemplazos if "%(" in INSTRUCCIONES[sesion] else INSTRUCCIONES[sesion]
    reabierta = bool(sesion_d.get("reaperturas") or sesion_d.get("motivo_reapertura"))
    lineas = [cabecera]
    # una sesión reabierta recibe primero lo que tiene que resolver; las reglas de la sesión quedan de referencia
    if sesion_d.get("motivo_reapertura"):
        lineas.append("Reabierta: %s. Corrige eso y lo que dependa de eso; lo demás queda como estaba." %
                      sesion_d["motivo_reapertura"])
    elif sesion_d.get("reaperturas") and decision_que_reabrio(datos, sesion):
        lineas.append(texto_reapertura(datos, sesion, decision_que_reabrio(datos, sesion)))
    if reabierta:
        instruccion = "Las reglas de tu sesión siguen valiendo (sin partir de cero): " + re.sub(
            r"Parte de la dirección elegida con `diseno\.py tokens --semilla`[^;]*; a", "a", instruccion)
    lineas.append(con_rutas(instruccion))
    if sesion == "2" and "compose" in destinos_de(datos):
        paquete = (datos.get("traduccion") or {}).get("paquete")
        lineas.append(con_rutas(
            "Compose: traduce con `%s`%s, y en 2-tokens.md escribe la tabla de cada rol del ColorScheme de Material 3 "
            "→ su token, en claro y oscuro: los %d roles de references/tokens.md · Compose (`cerrar` dice cuáles "
            "faltan), ninguno con el valor por defecto; y cómo se conectan la tipografía, el espaciado y las formas." % (
                corta("tokens --traducir compose --paquete %s" % (paquete or "<paquete del proyecto>")),
                " (ya recordado)" if paquete else " (el del proyecto o su perfil; se recuerda)",
                len(ROLES_COLORSCHEME))))
    if sesion == "2" and not reabierta:
        decision = decision_vigente(datos, 1)
        if decision and decision.get("direccion"):
            juicio = decision.get("juicio") or {}
            lineas.append("La puerta 1 eligió la dirección %s (decide %s%s). Lo que dijo el juez: %s" % (
                decision["direccion"], quien_decide(decision), ", contra el juez: %s" % decision.get(
                    "motivo_decision", "") if decision.get("contra_juez") else "", juicio.get("texto") or "—"))
    notas = None if reabierta else notas_revisor(datos, sesion)
    if notas and sesion == "5":
        lineas.append("Notas del revisor de la 3 (aprobada con notas): %s · Compruébalas en lo implementado. Si alguna "
                      "pide cambiar components/ o screens/, no los edites: regístrala con `diseno.py hallazgo "
                      "--sesion-afectada 3 …` y decide el juez (reciclar la 3)." % notas[1])
    elif notas:
        lineas.append("Notas del revisor de la %s (aprobada con notas): %s · Resuélvelas en tu entregable si tocan esta "
                      "sesión; las que piden cambiar tokens/ o 2-tokens.md no las edites: pasan al juez (R4)." % notas)
    if sesion == "5" and datos.get("avisos"):
        lineas.append("Cambios en la carpeta del diseño después de cerrar su sesión (no los deshagas ni los edites; "
                      "si importan, regístralos como hallazgo con --sesion-afectada y decide el juez): %s." % "; ".join(
                          texto_aviso(a) for a in datos["avisos"]))
    if autonomo:
        lineas.append(autonomo)
    lineas.append(cierre)
    return "\n".join(lineas)


ENTREGABLES_REVISOR = {"2": "tokens/ (los .tokens.json, design.resolver.json, 2-tokens.md y generated/)",
                       "3": "components/, screens/ y tareas.md"}


def comandos_revisor(sesion):
    base = ["listar fuentes --sesion %s" % sesion, "listar decisiones", "tokens"]
    return base + (["listar tareas", "listar tokens"] if sesion == "3" else ["direcciones"])


def texto_revision(carpeta, datos, sesion):
    previas = [r for r in ((sesion_datos(datos, sesion).get("revision") or {}).get("rondas") or [])
               if r["resultado"] in ("devuelta", "reabierta")]
    devolver = corta("revision --sesion %s --resultado devuelta --observaciones \"1) … 2) …\"" % sesion)
    aprobar = corta("revision --sesion %s --resultado aprobada" % sesion)
    if previas:
        # segunda vuelta: solo lo que pidió la ronda anterior
        return ("Usa hb-design. Eres el revisor de la sesión %s · %s, segunda vuelta.\n%s\nComprueba solo que se "
                "corrigió lo que pidió la ronda anterior, punto por punto, en los entregables (%s): «%s». Si está "
                "corregido: `%s` (lo menor, como nota: `--observaciones \"1) …\"`). Si algo sigue mal: `%s`; la deja "
                "observada y las observaciones pasan al juez. No edites los entregables." % (
                    sesion, SESIONES[sesion]["nombre"], linea_script(carpeta), ENTREGABLES_REVISOR[sesion],
                    previas[-1]["observaciones"], aprobar, devolver))
    texto = ("Usa hb-design. Eres el revisor de la sesión %s · %s. Lee %s · Revisor.\n%s\nComprueba lo de esa sesión, "
             "más: (1) cada estándar o guía citada tiene su fuente con su fecha o su vigencia; (2) nada se inventa "
             "sobre el proyecto: sale de proyecto.md o de una lectura registrada; (3) ninguna marca copiada; (4) "
             "respeta el brief. Lee los entregables (%s) y compáralos con el registro: %s (también puedes leer "
             "proyecto.md). Devuelve por un error de fondo: `%s`. Lo menor pasa a la sesión siguiente como nota: `%s`. "
             "Si todo está bien: `%s`. No edites los entregables ni leas estado.md ni diseno.json." % (
                 sesion, SESIONES[sesion]["nombre"], CARPETA_SKILL / "references" / "revision.md",
                 linea_script(carpeta), ENTREGABLES_REVISOR[sesion],
                 ", ".join("`%s`" % corta(c) for c in comandos_revisor(sesion)), devolver,
                 corta("revision --sesion %s --resultado aprobada --observaciones \"1) …\"" % sesion), aprobar))
    if sesion == "3":
        texto += (" Comprueba también que las tareas no se solapen (una pantalla no reimplementa un componente que tiene "
                  "su propia tarea) y que la especificación describa el diseño objetivo, no el código actual.")
    decision = decision_que_reabrio(datos, sesion)
    if decision and sesion_datos(datos, sesion).get("reaperturas"):
        texto += (" Vuelve reciclada por el juez de la puerta %d: comprueba primero que se resolvió lo que pidió "
                  "(«%s»)." % (decision["puerta"], decision.get("resolver", "")))
    return texto


def texto_criterio(clave):
    return dict(RUBRICA_COMUN + sum(RUBRICA_PUERTA.values(), ())).get(clave, clave)


def claves_rubrica(puerta):
    return [c for c, _ in RUBRICA_COMUN] + [c for c, _ in RUBRICA_PUERTA[puerta]]


def texto_juez(carpeta, datos, puerta):
    extra = {1: "Esa salida trae el contraste de cada par de cada dirección; para D1 abre también directions/*.json (la "
                "paleta completa, el componente y la pantalla de cada una) y directions/1-direcciones.md; el tablero (directions/tablero.html) es opcional, para mirar. Elegir "
                "lleva --direccion <id>: la dirección que mejor sirve al brief, con sus pares AA.",
             2: "Abre también audit/5-auditoria.md y las capturas de audit/screenshots/. Seguir pide ningún «no», ningún "
                "contraste medido bajo el mínimo, ningún hallazgo de severidad 3 o 4 abierto y ninguna medida sobre "
                "el presupuesto; sin dato nunca cuenta en contra."}[puerta]
    veredictos = "|".join(VEREDICTOS[puerta])
    rubrica = "; ".join("%s %s" % (c, texto_criterio(c)) for c in claves_rubrica(puerta))
    return ("Usa hb-design. Eres el juez de la puerta %d · %s: %s Lee %s · Juez.\n%s\nEl contexto, de una vez: `%s`. %s "
            "Califica cada criterio con cumple, reservas o no (%s) y da un veredicto (%s) con su fundamento: `%s`. Si "
            "escribes en el fundamento un problema sin resolver, ese criterio no es «cumple» (salvo lo que su regla "
            "excluye: A5 mide solo los hallazgos de severidad 3 o 4). Si reciclas, tu texto llega a cada sesión que se "
            "reabre (también a las que dependen de ella): di qué le toca a cada una. No corras `decidir`." % (
                puerta, PUERTAS[puerta], PREGUNTA_PUERTA[puerta], CARPETA_SKILL / "references" / "revision.md",
                linea_script(carpeta), corta("listar juez --puerta %d" % puerta), extra, rubrica,
                ", ".join(VEREDICTOS[puerta]),
                corta("juicio --puerta %d --rubrica \"R1=cumple,…\" --veredicto <%s>%s --texto \"…\"" % (
                    puerta, veredictos, " [--direccion <id>] [--sesion 1]" if puerta == 1 else " [--sesion 2|3|5]"))))


def texto_aviso(aviso):
    return "%s cambió después de cerrar la sesión %s (al hacer %s); si importa: `%s`" % (
        aviso["archivo"], aviso["sesion"], aviso.get("tarea") or "—", aviso["comando"])


def comando_aviso(sesion):
    return corta("hallazgo --sesion-afectada %s --severidad <0-4> --pantalla todas --texto \"<qué cambió>\" "
                 "--correccion \"<qué decidir>\"" % sesion)


def texto_aplicar(carpeta, datos, tarea):
    # las notas de la revisión aprobada de la 3, solo para las tareas de componentes y pantallas (no la de los tokens)
    notas = notas_revisor(datos, "5") if tarea.get("sesion") == "3" and not tarea.get("integracion") else None
    nota = ("\nContexto, no encargo: el revisor de la 3 aprobó la especificación con estas notas: %s · Son sobre la "
            "especificación, que la 4 no edita: implementa lo que dice la especificación y, si una nota toca lo que "
            "implementas, anótalo en tu nota de `tarea --hecha`." % notas[1]) if notas else ""
    especificacion = ("la especificación de screens/%s.md (y los componentes que nombra, en components/)" % tarea[
        "pantalla"]) if tarea.get("pantalla") else "la especificación que nombra el texto"
    return ("Usa la skill hb-implement: implementa %s de %s («%s»), con %s. Proyecto: %s.\n%s\nSigue el AGENTS.md del "
            "proyecto y su perfil hb-stack-*, con sus tests y su DoD. Los colores, tamaños, espacios, radios y "
            "duraciones salen de la traducción de los tokens (%s), nunca fijos en el código; implementa todos los "
            "estados de la especificación, el foco visible, el objetivo táctil de la plataforma y el movimiento "
            "reducido. No edites la carpeta del diseño ni corras `reabrir`: si la especificación o los tokens están mal, "
            "dilo en la nota de `tarea --hecha`. "
            "En el reporte de hb-implement, el riesgo o la severidad de esta tarea es «%s» (urgencia %s). "
            "No hagas commit ni push. Al terminar: `%s` (lo revisa con el escaneo del código). Si no se pudo: `%s`."
            % (tarea["id"], Path(carpeta) / TAREAS_MD, tarea["texto"], especificacion, raiz(carpeta, datos),
               linea_script(carpeta), Path(carpeta) / DIR_GENERADOS,
               NIVEL_REPORTE.get(tarea.get("urgencia") or "media", "medio"), tarea.get("urgencia") or "media",
               corta("tarea --hecha %s --nota \"<qué cambió>\" --archivos <rutas que tocaste, separadas por comas>" %
                     tarea["id"]), corta("tarea --no-aplicada %s --nota \"<por qué>\"" % tarea["id"]))) + nota


def texto_tareas_dueno(carpeta, datos, tareas):
    return ("Las tareas están en %s. Hazlas con la skill hb-implement, una por chat, primero %s: «Implementa <T-…> de "
            "%s, con la especificación que nombra. Al terminar, márcala con diseno.py tarea --hecha <T-…> --nota \"<qué "
            "hiciste>\". No hagas commit ni push.» Al terminar cada una: `%s` (la revisa con el escaneo); si no se "
            "puede hacer: `%s`. Para que el orquestador las aplique: `%s`." % (
                Path(carpeta) / TAREAS_MD, y_lista(t["id"] for t in tareas), Path(carpeta) / TAREAS_MD,
                orden("tarea --hecha <T-…> --nota \"…\" --archivos <rutas>", carpeta, datos),
                orden("tarea --no-aplicada <T-…> --nota \"<motivo>\"", carpeta, datos),
                orden("brief --aplicar tareas --motivo \"<por qué>\"", carpeta, datos)))


def texto_juicio(juicio):
    nombre = NOMBRE_VEREDICTO[juicio["veredicto"]][0]
    if juicio.get("direccion"):
        nombre += " " + juicio["direccion"]
    if juicio.get("sesiones"):
        nombre += " " + ", ".join(juicio["sesiones"])
    return nombre


def lineas_juicio(juicio):
    raya = "━" * 72
    lineas = [raya, "PUERTA %d · %s  →  el juez: %s" % (juicio["puerta"], PUERTAS[juicio["puerta"]].upper(),
                                                       texto_juicio(juicio).upper()), raya]
    for clave in claves_rubrica(juicio["puerta"]):
        valor = juicio["rubrica"][clave]
        lineas.append("  %s %s · %s" % ({"cumple": "✔", "reservas": "◐", "no": "✖"}[valor], clave,
                                        texto_criterio(clave)))
    lineas += ["Fundamento: %s" % juicio["texto"], raya]
    return lineas


# ---------------------------------------------------------------------------------------------------------------
# El paso siguiente

def lineas_siguiente(carpeta, datos):
    decision = pausada(datos)
    if decision:
        return ["Pausado en la puerta %d: %s" % (decision["puerta"], decision.get("motivo") or ""),
                "Cuando se resuelva, retoma con `%s`." % orden("decidir --puerta %d --reabrir" % decision["puerta"],
                                                               carpeta, datos)]
    abiertas, revisiones, aplicar = sesiones_abiertas(datos), revisiones_pendientes(datos), tarea_para_aplicar(datos)
    if abiertas or revisiones:
        lineas = ["Siguiente paso: %s%s." % (
            "%s %s" % ("sesiones" if len(abiertas) > 1 else "sesión", ", ".join(abiertas)) if abiertas else "",
            "%srevisión de la %s" % (" y " if abiertas else "", ", ".join(revisiones)) if revisiones else "")]
        if len(abiertas) + len(revisiones) + (1 if aplicar else 0) > 1:
            lineas.append("Van en paralelo: un chat (o subagente) por paso.")
        for sesion in abiertas:
            info = SESIONES[sesion]
            lineas += ["", "── Sesión %s · %s (%s, modelo %s)" % (sesion, info["nombre"], nombre_rol(info["rol"]),
                                                               modelo_de(datos, info["nivel"])),
                       texto_sesion(carpeta, datos, sesion)]
        for sesion in revisiones:
            lineas += ["", "── Revisión de la %s (revisor, modelo %s)" % (sesion, modelo_de(datos, NIVEL_REVISOR)),
                       texto_revision(carpeta, datos, sesion)]
        if aplicar:
            lineas += ["", "── Aplicar %s con hb-implement (líder técnico, modelo %s)" % (
                aplicar["id"], modelo_de(datos, SESIONES["4"]["nivel"])), texto_aplicar(carpeta, datos, aplicar)]
        return lineas
    if aplicar:
        return ["Siguiente paso: aplicar %s con hb-implement (líder técnico, modelo %s)." % (
            aplicar["id"], modelo_de(datos, SESIONES["4"]["nivel"])), texto_aplicar(carpeta, datos, aplicar)]
    puerta = puerta_pendiente(datos)
    if puerta:
        juicio = juicio_vigente(datos, puerta)
        if not juicio:
            return ["Siguiente paso: el juez de la puerta %d (modelo %s)." % (puerta, modelo_de(datos, NIVEL_JUEZ)),
                    texto_juez(carpeta, datos, puerta)]
        lineas = lineas_juicio(juicio)
        if modo_autonomo(datos):
            return lineas + ["Modo autónomo: `%s`." % orden("decidir --puerta %d --juez" % puerta, carpeta, datos)]
        opciones = {"elegir": "--elegir <id>", "seguir": "--seguir", "reciclar": "--reciclar <sesión>",
                    "pausar": "--pausar"}
        return lineas + ["Decide el dueño en su terminal: `%s` aplica el veredicto del juez; para decidir distinto: "
                         "%s, con --motivo \"…\"." % (orden("decidir --puerta %d --juez" % puerta, carpeta, datos),
                                                      ", ".join(opciones[v] for v in VEREDICTOS[puerta]))]
    tareas = esperando_tareas(datos)
    if tareas:
        return ["Siguiente paso: el dueño hace las tareas con hb-implement (%s)." % ", ".join(t["id"] for t in tareas),
                texto_tareas_dueno(carpeta, datos, tareas)]
    if cumplido(datos, "P2"):
        lineas = ["No queda ningún paso: el diseño está aplicado y auditado (reporte: %s)." % (Path(carpeta) / REPORTE)]
        duenio = tareas_del_duenio(datos)
        if duenio:
            lineas.append("Quedan para el dueño (no bloquean): %s, en %s." % (", ".join(t["id"] for t in duenio),
                                                                           Path(carpeta) / TAREAS_MD))
        hallazgos = hallazgos_del_duenio(datos)
        if hallazgos:
            lineas.append("Hallazgos cuya corrección decide el dueño: %s (en el reporte)." % "; ".join(
                "%s: %s" % (h["id"], h["para_duenio"]["motivo"]) for h in hallazgos))
        return lineas
    return ["Sin pasos pendientes: revisa `estado`."]


def paso(datos, tipo, rol, nivel, texto, **extra):
    return dict({"tipo": tipo, "quien": "subagente", "requiere_persona": False, "rol": rol,
                 "rol_nombre": nombre_rol(rol), "nivel": nivel, "modelo": modelo_de(datos, nivel),
                 "esfuerzo": ESFUERZO[nivel], "subagente": {"modelo": alias_subagente(datos, nivel),
                                                            "esfuerzo": ESFUERZO_CLI[ESFUERZO[nivel]]},
                 "texto": texto}, **extra)


def base_json(carpeta, proyecto):
    return {"formato": 1, "skill": VERSION, "carpeta_skill": str(CARPETA_SKILL), "carpeta": str(carpeta),
            "proyecto": str(proyecto), "estado": str(Path(carpeta) / ESTADO_MD),
            "reporte": str(Path(carpeta) / REPORTE)}


def siguiente_json(carpeta, proyecto, datos):
    base = base_json(carpeta, proyecto)
    base.update(titulo=nombre_proyecto(carpeta, datos), modo=datos["brief"].get("modo", "guiado"),
                avisos=list(datos.get("avisos") or []),
                orquestador={"modelo": modelo_de(datos, NIVEL_ORQUESTADOR), "esfuerzo": ESFUERZO[NIVEL_ORQUESTADOR],
                             "subagente": {"modelo": alias_subagente(datos, NIVEL_ORQUESTADOR),
                                           "esfuerzo": ESFUERZO_CLI[ESFUERZO[NIVEL_ORQUESTADOR]]}})
    decision = pausada(datos)
    if decision:
        return dict(base, tipo="fin", quien="nadie", requiere_persona=True, pasos=[], en_paralelo=False,
                    estado_final="pausado", motivo="pausado en la puerta %d: %s. Lo retoma el dueño con decidir "
                                                   "--puerta %d --reabrir" % (decision["puerta"],
                                                                             decision.get("motivo") or "",
                                                                             decision["puerta"]))
    abiertas, revisiones, aplicar = sesiones_abiertas(datos), revisiones_pendientes(datos), tarea_para_aplicar(datos)
    paso_aplicar = paso(datos, "implementacion", "lider-tecnico", SESIONES["4"]["nivel"], texto_aplicar(
        carpeta, datos, aplicar), tarea=aplicar["id"], sesion="4", nombre="Aplicar %s con hb-implement" % aplicar["id"],
        referencia=str(CARPETA_SKILL / "references" / "aplicacion.md")) if aplicar else None
    if abiertas or revisiones:
        pasos = [paso(datos, "sesion", SESIONES[s]["rol"], SESIONES[s]["nivel"], texto_sesion(carpeta, datos, s),
                      sesion=s, nombre=SESIONES[s]["nombre"], referencia=str(CARPETA_SKILL / SESIONES[s]["referencia"]),
                      requiere_persona=s == "0" and not modo_autonomo(datos)) for s in abiertas]
        pasos += [paso(datos, "revision", "revisor", NIVEL_REVISOR, texto_revision(carpeta, datos, s), sesion=s,
                       nombre=SESIONES[s]["nombre"]) for s in revisiones]
        if paso_aplicar:
            pasos.append(paso_aplicar)
        return dict(base, tipo="sesion", quien="subagente", requiere_persona=any(p["requiere_persona"] for p in pasos),
                    pasos=pasos, en_paralelo=len(pasos) > 1,
                    motivo="lanza un subagente por paso, todos en un solo mensaje; espera a que terminen y vuelve a "
                           "pedir el paso")
    if paso_aplicar:
        return dict(base, tipo="implementacion", quien="subagente", requiere_persona=False, pasos=[paso_aplicar],
                    en_paralelo=False, motivo="el dueño autorizó aplicar las tareas (brief --aplicar tareas): lanza "
                                              "hb-implement con pasos[0].texto, espera y vuelve a pedir el paso")
    puerta = puerta_pendiente(datos)
    if puerta:
        juicio = juicio_vigente(datos, puerta)
        if not juicio:
            paso_juez = paso(datos, "juicio", "juez", NIVEL_JUEZ, texto_juez(carpeta, datos, puerta), puerta=puerta,
                             nombre=PUERTAS[puerta], rubrica=[{"id": c, "texto": texto_criterio(c)}
                                                              for c in claves_rubrica(puerta)])
            return dict(base, tipo="juicio", quien="subagente", requiere_persona=False, pasos=[paso_juez],
                        en_paralelo=False, motivo="puerta %d: lanza al juez con el modelo alto" % puerta)
        texto = "\n".join(lineas_juicio(juicio))
        comando = orden("decidir --puerta %d --juez" % puerta, carpeta, datos)
        if modo_autonomo(datos):
            return dict(base, tipo="decision", quien="orquestador", requiere_persona=False, en_paralelo=False, pasos=[{
                "tipo": "decision", "quien": "orquestador", "requiere_persona": False, "puerta": puerta,
                "veredicto": juicio["veredicto"], "comando": comando, "texto": texto}],
                motivo="modo autónomo: corre pasos[0].comando (aplica el veredicto del juez) y vuelve a pedir el paso")
        return dict(base, tipo="puerta", quien="usuario", requiere_persona=True, donde="terminal", en_paralelo=False,
                    pasos=[{"tipo": "puerta", "quien": "usuario", "requiere_persona": True, "puerta": puerta,
                            "nombre": PUERTAS[puerta], "veredicto": juicio["veredicto"], "comando": comando,
                            "texto": texto}],
                    motivo="puerta %d: la decisión es del dueño en su terminal; el orquestador nunca corre decidir en "
                           "el modo guiado" % puerta)
    tareas = esperando_tareas(datos)
    if tareas:
        return dict(base, tipo="tareas", quien="usuario", requiere_persona=True, en_paralelo=False, pasos=[{
            "tipo": "tareas", "quien": "usuario", "requiere_persona": True, "tareas": [t["id"] for t in tareas],
            "archivo": str(Path(carpeta) / TAREAS_MD), "texto": texto_tareas_dueno(carpeta, datos, tareas)}],
            motivo="sin --aplicar tareas: el dueño hace las tareas con hb-implement y las marca con tarea --hecha; "
                   "después sigue la auditoría (o, si son de la auditoría, su reverificación)")
    if cumplido(datos, "P2"):
        return dict(base, tipo="fin", quien="nadie", requiere_persona=False, pasos=[], en_paralelo=False,
                    estado_final="terminado", motivo="\n".join(lineas_siguiente(carpeta, datos)))
    return dict(base, tipo="fin", quien="nadie", requiere_persona=True, pasos=[], en_paralelo=False,
                estado_final="sin-pasos", motivo="\n".join(lineas_siguiente(carpeta, datos)))


def siguiente_sin_registro(carpeta, proyecto, modo=None):
    datos = nuevo_registro(proyecto, carpeta)
    auditoria_de(datos)
    lee = "Lee las reglas y la sesión 0 de %s y %s." % (CARPETA_SKILL / "SKILL.md", CARPETA_SKILL / "references" / "brief.md")
    paso_0 = paso(datos, "sesion", "jefe-producto", "alto", (
        "Usa hb-design: <pedido del usuario, tal cual>. Proyecto: %s. %s\n%s\nCorre `diseno.py detectar --proyecto %s`, "
        "lee proyecto.md y haz todas las preguntas del brief en una sola tanda; regístralas con `diseno.py brief` y "
        "cierra con `diseno.py cerrar --sesion 0`. No hagas commit ni push." % (
            proyecto, lee, linea_script(carpeta), shlex.quote(str(proyecto)))), sesion="0", nombre="Brief",
        referencia=str(CARPETA_SKILL / "references" / "brief.md"), requiere_persona=True)
    paso_0["texto_autonomo"] = (
        "Usa hb-design en modo autónomo, sin preguntas: <pedido del usuario, tal cual>. Proyecto: %s. %s\n%s\nCorre "
        "`diseno.py detectar --proyecto %s`, registra lo que diga el pedido con `diseno.py brief` y completa el resto "
        "con `diseno.py brief --modo autonomo --supuestos`; cierra con `diseno.py cerrar --sesion 0`. No hagas commit "
        "ni push." % (proyecto, lee, linea_script(carpeta), shlex.quote(str(proyecto))))
    base = base_json(carpeta, proyecto)
    base.update(titulo=Path(proyecto).name, modo=modo,
                orquestador={"modelo": MODELOS[NIVEL_ORQUESTADOR], "esfuerzo": ESFUERZO[NIVEL_ORQUESTADOR]})
    if modo == "autonomo":  # `siguiente --json --modo autonomo`: el texto ya es el autónomo y nadie se detiene
        paso_0.update(texto=paso_0["texto_autonomo"], requiere_persona=False)
        return dict(base, tipo="sesion", quien="subagente", requiere_persona=False, pasos=[paso_0], en_paralelo=False,
                    motivo="modo autónomo: la sesión 0 detecta el proyecto y completa el brief con supuestos, sin "
                           "preguntas; lanza pasos[0].texto")
    return dict(base, tipo="sesion", quien="subagente", requiere_persona=True, pasos=[paso_0], en_paralelo=False,
                motivo="la sesión 0 detecta el proyecto y hace las preguntas del brief en una sola tanda (en el modo "
                       "autónomo, usa texto_autonomo o pide `siguiente --json --modo autonomo`)")


# ---------------------------------------------------------------------------------------------------------------
# Los archivos que genera el script: proyecto.md, tareas.md y estado.md

def texto_campo(clave, valor):
    if valor in (None, "", [], {}):
        return "—"
    if clave == "presupuesto":
        if not isinstance(valor, dict):
            return "no aplica (sin presupuesto de rendimiento: las medidas no cuentan en contra)"
        return ", ".join("%s=%s" % (k, num(v)) for k, v in valor.items())
    if isinstance(valor, dict):
        return ", ".join("%s=%s" % par for par in valor.items())
    if isinstance(valor, list):
        return ", ".join(str(v) for v in valor)
    return str(valor)


def linea_brief(carpeta, datos):
    """El brief en una línea (el detalle está en proyecto.md)."""
    b = datos["brief"]
    producto = texto_campo("producto", b.get("producto"))
    faltan = faltas_brief(datos)
    return "- Brief: %s · pantallas: %s · plataformas: %s%s · detalle en %s" % (
        producto if len(producto) <= 60 else producto[:59] + "…", texto_campo("pantallas", pantallas_brief(datos)),
        texto_campo("plataformas", b.get("plataformas")), " · falta: %s" % ", ".join(faltan) if faltan else "",
        Path(carpeta) / PROYECTO_MD)


def quien_decide(decision):
    return "el juez" if decision.get("por") == "juez" else "el dueño"


def versionado(carpeta, datos):
    """(dentro de un repo git, texto) sobre si la carpeta del diseño se versiona."""
    repo = raiz_git(Path(os.path.abspath(str(carpeta))))
    versionar = datos["brief"].get("versionar")
    if not repo:
        return False, "fuera de un repo git: no hay nada que ignorar"
    if versionar == "no":
        return True, ("no se versiona: `%s/.gitignore` con `*` (brief --versionar no)%s" % (
            Path(carpeta).name, " — supuesto del modo autónomo" if any(
                s["clave"] == "versionar" for s in datos.get("supuestos") or []) else ""))
    if versionar == "si":
        return True, "se versiona con el repo (brief --versionar si)"
    return True, "sin decidir: se versiona como cualquier archivo del repo (`brief --versionar no` la deja fuera)"


def aplicar_versionado(carpeta, datos):
    """Con `--versionar no` dentro de un repo git, `<carpeta>/.gitignore` con `*`; con `si`, quita el que dejó."""
    ruta = Path(carpeta) / ".gitignore"
    dentro, _ = versionado(carpeta, datos)
    versionar = datos["brief"].get("versionar")
    if dentro and versionar == "no" and not ruta.exists() and not (Path(carpeta) / ".git").exists():
        escribir(ruta, GITIGNORE)  # nunca en la raíz de un repo: el `*` dejaría fuera todo el repo
    elif versionar == "si" and ruta.is_file() and leer_texto(ruta) == GITIGNORE:
        ruta.unlink()


def coincide_nombre(clave, valor):
    """La pantalla del brief está en el valor (sin tildes): igual o como palabras seguidas («Tu carrito»)."""
    valor = slug(valor or "")
    return bool(valor) and (valor == clave or ("-%s-" % clave) in ("-%s-" % valor))


def correspondencia(pantalla, detectadas):
    """(pantalla detectada, por qué) de una pantalla del brief: por el nombre del archivo, por el <title>, por el id de
    main o de una sección, por el primer h1 o porque un nombre contiene al otro; (None, None) si no hay."""
    clave = slug(pantalla)
    for detectada in detectadas:
        if slug(detectada["nombre"]) == clave:
            return detectada, "por el nombre del archivo"
    for detectada in detectadas:
        if coincide_nombre(clave, detectada.get("titulo")):
            return detectada, "por el <title> «%s»" % detectada["titulo"]
        ids = [i for i in detectada.get("ids") or [] if coincide_nombre(clave, i)]
        if ids:
            return detectada, "por el id «%s»" % ids[0]
        if coincide_nombre(clave, detectada.get("h1")):
            return detectada, "por el h1 «%s»" % detectada["h1"]
    for detectada in detectadas:
        otra = slug(detectada["nombre"])
        if otra and (otra in clave or clave in otra):
            return detectada, "porque un nombre contiene al otro"
    return None, None


def texto_proyecto(carpeta, datos):
    d = datos.get("deteccion") or {}
    lineas = ["# Proyecto · %s" % nombre_proyecto(carpeta, datos), "",
              "> Lo genera `diseno.py` (no lo edites): la detección, las herramientas, el brief y los supuestos. Es la "
              "base de «nada inventado»: lo que no está aquí se lee en el código y se registra con `fuente --tipo "
              "codigo`.", ""]
    if d:
        stacks = d.get("stacks") or []
        lineas += ["## Detección (%s)" % d.get("fecha", "")[:10], "",
                   "- Stack: %s" % ("; ".join("%s (%s) en `%s`" % (s["framework"], s["stack"], s.get("donde") or ".")
                                              for s in stacks) or "ninguno detectado (proyecto nuevo o sin UI)"),
                   "- Plataformas: %s" % (", ".join(d.get("plataformas") or []) or "ninguna detectada"),
                   "- Traducción de los tokens según el stack: %s" % (", ".join(destinos_detectados(d)) or
                                                                      "ninguna automática")]
        sin_traduccion = [s["framework"] for s in stacks if s["stack"] not in TRADUCCION_DE_STACK]
        if sin_traduccion:
            lineas.append("- Sin traducción automática: %s (los tokens se integran a mano, siguiendo 2-tokens.md)" %
                          ", ".join(sin_traduccion))
        lineas.append("- Perfil del proyecto: %s" % ("`%s` (lo nombra AGENTS.md)" % d["perfil"] if d.get("perfil") else
                                                     "ninguno: manda el stack real"))
        if not d.get("agents"):
            lineas.append("- AGENTS.md: no existe (la carpeta del diseño es la de por defecto)")
        elif d.get("seccion_diseno"):
            lineas.append("- AGENTS.md: con sección `## Diseño`%s" % (" (Carpeta: `%s`)" % d["carpeta_agents"]
                                                                     if d.get("carpeta_agents") else ""))
        else:
            lineas.append("- AGENTS.md: sin sección `## Diseño` (la carpeta del diseño es la de por defecto)")
        producto = d.get("producto")
        if producto:
            lineas.append("- hb-product: carpeta `%s`%s" % (producto["carpeta"], ", PRD en `%s`" % producto["prd"]
                                                            if producto.get("prd") else " (sin PRD todavía)"))
        pantallas = d.get("pantallas") or []
        lineas.append("- Pantallas o rutas que existen (%d): %s" % (d.get("pantallas_total", len(pantallas)), "; ".join(
            "%s (`%s`)" % (p["nombre"], p["origen"]) for p in pantallas) or "ninguna detectada"))
        colores = d.get("colores") or {}
        lineas.append("- Colores fijos en el código: %d en %s%s; referencias a tokens: %d" % (
            colores.get("total", 0), plural(colores.get("archivos", 0), "archivo"),
            " (los más usados: %s)" % ", ".join("%s ×%d" % (c, n) for c, n in colores.get("frecuentes") or [])
            if colores.get("frecuentes") else "", colores.get("referencias", 0)))
        herramientas = d.get("herramientas") or {}
        lineas += ["", "## Herramientas", "", "La skill no instala nada: si el dueño quiere una herramienta, la instala "
                   "él. Lo que falta se registra con `auditar --sin-herramienta` y sin dato nunca cuenta en contra.", "",
                   "| Herramienta | En esta máquina | Sin ella se pierde |", "| --- | --- | --- |"]
        relevantes = herramientas_relevantes(d.get("plataformas") or [])
        for clave, pierde in PIERDE.items():
            if clave not in relevantes and (clave not in ("node", "npx") or "lighthouse" not in relevantes):
                continue
            valor = herramientas.get(clave)
            lineas.append("| %s | %s | %s |" % (clave, "✔ %s" % valor if valor else "✖ no encontrada",
                                                "—" if valor else pierde))
        if es_nativa(d.get("plataformas") or []):
            lineas.append("")
            lineas.append("En una app nativa, las capturas salen del emulador o del simulador y el ancho va en dp: "
                          "una de celular (menos de %d dp, por ejemplo 360) y una de ventana grande (600 u 840 dp), "
                          "en claro y oscuro. Core Web Vitals no aplican: el presupuesto, si hay, lo fija el dueño." %
                          ANCHO_GRANDE)
        lineas.append("")
    else:
        lineas += ["## Detección", "", "Todavía no: `%s`." % orden("detectar", carpeta, datos), ""]
    _, texto_version = versionado(carpeta, datos)
    lineas += ["## Carpeta del diseño", "", "- Ruta: `%s`" % carpeta, "- Versionado: %s" % texto_version, "",
               "## Brief", ""]
    b = datos["brief"]
    for clave, nombre in CAMPOS_BRIEF.items():
        lineas.append("- %s: %s" % (nombre, texto_campo(clave, b.get(clave))))
    detectadas = d.get("pantallas") or []
    if pantallas_brief(datos) and d:
        lineas += ["", "## Pantallas del brief y las que existen", ""]
        for pantalla in pantallas_brief(datos):
            igual, motivo = correspondencia(pantalla, detectadas)
            lineas.append("- %s → %s" % (pantalla, "%s (`%s`) · %s" % (igual["nombre"], igual["origen"], motivo)
                                         if igual else "sin correspondencia (pantalla nueva o con otro nombre)"))
    if datos.get("cambios_brief"):
        lineas += ["", "## Cambios del brief", ""]
        for cambio in datos["cambios_brief"]:
            lineas.append("- %s · %s: %s" % (cambio["fecha"][:10], ", ".join(cambio["campos"]), cambio["motivo"]))
    lineas += ["", "## Supuestos sin confirmar", ""]
    if datos.get("supuestos"):
        lineas.append("El dueño los confirma o corrige: los del brief, con `brief --<campo> \"…\"` (después de la "
                      "sesión 0, con `--motivo`); los de una sesión, con `supuesto --clave <clave> --valor \"…\" "
                      "--motivo \"…\"` (la misma clave lo reemplaza).")
        lineas.append("")
        for supuesto in datos["supuestos"]:
            lineas.append("- %s = %s: %s" % (CAMPOS_BRIEF.get(supuesto["clave"], supuesto["clave"]), supuesto["valor"],
                                             supuesto["motivo"]))
    else:
        lineas.append("Ninguno.")
    lineas += ["", "## Modelos", ""]
    for nivel in MODELOS:
        lineas.append("- %s: %s (esfuerzo %s)" % (nivel, modelo_de(datos, nivel), ESFUERZO[nivel]))
    return "\n".join(lineas) + "\n"


def linea_verificacion(tarea):
    verificacion = (tarea.get("hecha") or {}).get("verificacion") or {}
    if not verificacion:
        return ""
    if verificacion.get("colores"):
        return "⚠ %s fuera de la traducción de los tokens (%s)" % (
            plural(verificacion["colores"], "color fijo", "colores fijos"), plural(verificacion.get("referencias", 0),
                                                                                  "referencia a tokens",
                                                                                  "referencias a tokens"))
    return "✔ sin colores fijos (%s en %s)" % (plural(verificacion.get("referencias", 0), "referencia a tokens",
                                                     "referencias a tokens"),
                                              plural(verificacion.get("archivos", 0), "archivo"))


def texto_tareas(carpeta, datos):
    tareas = ordenar_tareas(datos["tareas"].values())
    lineas = ["# Tareas para hb-implement · %s" % nombre_proyecto(carpeta, datos), "",
              "> Lo genera `diseno.py` (no lo edites). Cada tarea la hace hb-implement, citando su ID, con la "
              "especificación que nombra; al terminar: `diseno.py tarea --hecha T-… --nota \"…\"` (la revisa con el "
              "escaneo) o `diseno.py tarea --no-aplicada T-… --nota \"<motivo>\"`. Primero la integración de los "
              "tokens; después los componentes compartidos y las pantallas, por urgencia.", ""]
    grupos = (("Por aplicar (en este orden)", sorted([t for t in tareas if not t.get("hecha") and not
                                                      t.get("no_aplicada") and not t.get("duenio")],
                                                     key=clave_aplicacion)),
              ("Para el dueño (no van a hb-implement ni bloquean)", [t for t in tareas if t.get("duenio") and not
                                                                     t.get("hecha") and not t.get("no_aplicada")]),
              ("Hechas", [t for t in tareas if t.get("hecha")]),
              ("No aplicadas", [t for t in tareas if t.get("no_aplicada") and not t.get("hecha")]))
    for titulo, grupo in grupos:
        lineas += ["## %s" % titulo, ""]
        if not grupo:
            lineas += ["Ninguna.", ""]
            continue
        for tarea in grupo:
            etiquetas = [tarea.get("urgencia") or "media"]
            if tarea.get("integracion"):
                etiquetas.append("integración de los tokens")
            if tarea.get("pantalla"):
                etiquetas.append("pantalla %s (screens/%s.md)" % (tarea["pantalla"], tarea["pantalla"]))
            if tarea.get("sesion") == "5":
                etiquetas.append("de la auditoría" + (" · reverificada" if tarea.get("reverificada") else ""))
            lineas.append("- **%s** · %s · %s" % (tarea["id"], " · ".join(etiquetas), tarea["texto"]))
            if tarea.get("archivos"):
                lineas.append("  - Archivos: %s" % ", ".join("`%s`" % a for a in tarea["archivos"]))
            if tarea.get("hecha"):
                lineas.append("  - Hecha el %s: %s · %s" % (tarea["hecha"]["fecha"][:10], tarea["hecha"]["nota"],
                                                            linea_verificacion(tarea)))
            elif tarea.get("no_aplicada"):
                lineas.append("  - No aplicada el %s: %s" % (tarea["no_aplicada"]["fecha"][:10],
                                                             tarea["no_aplicada"]["nota"]))
        lineas.append("")
    return "\n".join(lineas)


def estado_sesion(datos, sesion):
    if sesion == "4":
        if not cumplido(datos, "3"):
            return "esperando"
        abiertas = tareas_abiertas(datos, bloqueantes=True)
        if abiertas:
            return "%s por aplicar (%s)" % (plural(len(abiertas), "tarea"), ", ".join(t["id"] for t in abiertas))
        return "sin tareas por aplicar"
    if sesion == "5" and cerrada(datos, "5") and tareas_de_auditoria(datos):
        return "cerrada · %s de la auditoría por aplicar (%s), después vuelve a reverificar" % (
            plural(len(tareas_de_auditoria(datos)), "tarea"), ", ".join(t["id"] for t in tareas_de_auditoria(datos)))
    if sesion == "5" and sesion_datos(datos, "5").get("reverificacion"):
        return "abierta para reverificar %s" % ", ".join(sesion_datos(datos, "5")["reverificacion"])
    if cerrada(datos, sesion):
        return "cerrada · revisión %s" % estado_revision(datos, sesion) if sesion in CON_REVISOR else "cerrada"
    if sesion_datos(datos, sesion).get("correccion"):
        return "abierta para corregir"
    if disponible(datos, sesion) and not pausada(datos):
        return "abierta"
    return "esperando"


def estado_puerta(datos, puerta):
    decision = decision_vigente(datos, puerta)
    juicio = juicio_vigente(datos, puerta)
    if decision:
        return "%s%s (decide %s%s)" % (decision["decision"], " " + decision["direccion"] if decision.get(
            "direccion") else "", quien_decide(decision), ", contra el juez" if decision.get("contra_juez") else "")
    if juicio:
        return "juicio: %s · falta la decisión" % texto_juicio(juicio)
    return "pendiente" if disponible(datos, "P%d" % puerta) else "esperando"


def bloque_estado(datos):
    lineas = []
    for sesion in SESIONES:
        lineas.append("- %s · %s: %s" % (sesion, SESIONES[sesion]["nombre"], estado_sesion(datos, sesion)))
        if sesion in ("1", "5"):
            puerta = 1 if sesion == "1" else 2
            lineas.append("- Puerta %d · %s: %s" % (puerta, PUERTAS[puerta], estado_puerta(datos, puerta)))
    return lineas


def actualizar(carpeta, datos):
    """Guarda el registro, deja las plantillas de las sesiones abiertas y regenera proyecto.md, tareas.md y estado.md.
    Devuelve el texto del paso siguiente."""
    carpeta = Path(carpeta)
    revisar_reverificacion(datos)
    usos_compartidos(carpeta, datos)  # se guarda con el registro
    guardar(carpeta, datos)
    plantillas_de_sesion(carpeta, datos)
    aplicar_versionado(carpeta, datos)
    escribir(carpeta / PROYECTO_MD, texto_proyecto(carpeta, datos))
    escribir(carpeta / TAREAS_MD, texto_tareas(carpeta, datos))
    siguiente = "\n".join(lineas_siguiente(carpeta, datos))
    elegida, direccion = direccion_elegida_datos(carpeta, datos)
    abiertas = tareas_abiertas(datos)
    graves = hallazgos_graves(datos)
    resumen = ["# Estado · %s" % nombre_proyecto(carpeta, datos), "",
               "> Lo genera `diseno.py` (no lo edites). Traspaso entre sesiones: un chat nuevo empieza con «sigue "
               "hb-design con %s»." % (carpeta / ESTADO_MD), "",
               "- Modo: %s · aplicar las tareas: %s" % (datos["brief"].get("modo") or "sin definir",
                                                        datos["brief"].get("aplicar") or "no"),
               "- Dirección elegida: %s" % ("%s · %s" % (elegida, direccion["nombre"]) if direccion else elegida or
                                            "todavía no"),
               linea_brief(carpeta, datos),
               "- Tareas: %d por aplicar · %d para el dueño · %d hechas · %d no aplicadas · hallazgos abiertos: %d (%d de "
               "severidad 3 o 4)"
               % (len([t for t in abiertas if not t.get("duenio")]), len([t for t in abiertas if t.get("duenio")]),
                  sum(1 for t in datos["tareas"].values() if t.get("hecha")),
                  sum(1 for t in datos["tareas"].values() if t.get("no_aplicada") and not t.get("hecha")),
                  sum(1 for h in datos["hallazgos"].values() if hallazgo_abierto(h)), len(graves)),
               "", "## Sesiones y puertas", ""]
    resumen += bloque_estado(datos) + ["", "## Siguiente paso", "", siguiente]
    escribir(carpeta / ESTADO_MD, "\n".join(resumen) + "\n")
    return siguiente


def pie(datos, siguiente, avanza=False):
    """El final de un comando que mueve el flujo: en el modo guiado, el paso siguiente completo; en el autónomo, lo pide
    el orquestador. Los que solo registran imprimen su línea y nada más."""
    if not avanza:
        return
    if modo_autonomo(datos):
        print("· El orquestador sigue con `siguiente --json`.")
    else:
        print("\n" + siguiente)


# ---------------------------------------------------------------------------------------------------------------
# El reporte HTML (un solo archivo, sin red, claro y oscuro)

ESTILO_REPORTE = """
.cifras{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,140px),1fr));gap:10px;margin-top:14px}
.cifra{background:var(--suave);border-radius:10px;padding:10px 12px;min-width:0}
.cifra b{display:block;font-size:1.35rem;line-height:1.2}
.cifra span{color:var(--texto-2);font-size:.85rem}
.veredicto{border:2px solid var(--borde);border-left-width:12px;border-radius:12px;padding:18px 20px;margin:0 0 16px}
.veredicto.mal{border-color:var(--mal);background:var(--mal-f)}
.veredicto.aviso{border-color:var(--aviso);background:var(--aviso-f)}
.veredicto.bien{border-color:var(--bien);background:var(--bien-f)}
.veredicto.neutro{background:var(--suave)}
.veredicto .titulo{font-size:1.4rem;font-weight:800;line-height:1.2;margin:0 0 6px}
.muestras{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,120px),1fr));gap:8px;margin:0 0 10px}
.muestra{border:1px solid var(--borde);border-radius:8px;overflow:hidden;font-size:.78rem;line-height:1.3;min-width:0}
.muestra i{display:block;height:34px;border-bottom:1px solid var(--borde)}
.muestra span{display:block;padding:4px 6px;overflow-wrap:anywhere}
.capturas{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,180px),1fr));gap:12px;margin:0 0 12px}
.capturas figure{margin:0;min-width:0}
.capturas img{display:block;width:100%;height:auto;max-height:420px;object-fit:contain;object-position:top;
border:1px solid var(--borde);border-radius:8px;background:var(--suave)}
.capturas figcaption{font-size:.8rem;color:var(--texto-2);margin-top:4px}
.falta{display:flex;align-items:center;justify-content:center;min-height:120px;border:1px dashed var(--borde);
border-radius:8px;color:var(--texto-2);font-size:.85rem;padding:8px;text-align:center}
details{margin-top:6px}
summary{cursor:pointer;color:var(--texto-2);font-size:.9rem}
img{max-width:100%}
"""


def tarjeta(titulo, cuerpo):
    return '<section class="tarjeta"><h2>%s</h2>%s</section>' % (escape(titulo), cuerpo)


def tabla_reporte(cabeceras, filas, vacio="Nada por ahora."):
    if not filas:
        return '<p class="nota">%s</p>' % escape(vacio)
    return tabla_html(cabeceras, filas)


def estado_general(carpeta, datos):
    decision = pausada(datos)
    if decision:
        return "Pausado en la puerta %d" % decision["puerta"], "neutro", decision.get("motivo") or ""
    if cumplido(datos, "P2"):
        return ("Aplicado y auditado", "bien", "El juez de la puerta 2 dio por cumplido el sistema y la calidad "
                                               "pedida.")
    puerta = puerta_pendiente(datos)
    if puerta:
        return "En la puerta %d · %s" % (puerta, PUERTAS[puerta]), "aviso", PREGUNTA_PUERTA[puerta]
    abiertas = sesiones_abiertas(datos)
    if abiertas:
        return "En curso: sesión %s · %s" % (abiertas[0], SESIONES[abiertas[0]]["nombre"]), "neutro", ""
    if tareas_abiertas(datos, bloqueantes=True):
        return "Aplicando las tareas", "neutro", "La auditoría empieza cuando no queda ninguna tarea por aplicar."
    return "En curso", "neutro", ""


def html_brief(datos):
    b = datos["brief"]
    supuestos = {s["clave"] for s in datos.get("supuestos") or []}
    filas = [[escape(nombre), escape(texto_campo(clave, b.get(clave))) + (" " + chip("supuesto", "aviso")
                                                                          if clave in supuestos else "")]
             for clave, nombre in CAMPOS_BRIEF.items()]
    cuerpo = tabla_reporte(("Campo", "Valor"), filas)
    if datos.get("cambios_brief"):
        cuerpo += "<h3>Cambios después de la sesión 0</h3><ul>%s</ul>" % "".join(
            "<li>%s · %s: %s</li>" % (escape(c["fecha"][:10]), escape(", ".join(c["campos"])), escape(c["motivo"]))
            for c in datos["cambios_brief"])
    return tarjeta("Brief", cuerpo)


def html_direccion(carpeta, datos):
    decision = decision_vigente(datos, 1)
    elegida, direccion = direccion_elegida_datos(carpeta, datos)
    if not elegida:
        revision = revisar_direcciones(carpeta)
        filas = [[escape(i), escape((e.get("datos") or {}).get("nombre") or "—"),
                  chip("pasa AA", "bien") if e["pasa_aa"] else chip("con errores" if e["errores"] else "no pasa AA",
                                                                    "mal")]
                 for i, e in revision["direcciones"].items()]
        return tarjeta("Dirección visual", '<p class="nota">Todavía no hay una dirección elegida.</p>' + tabla_reporte(
            ("Id", "Nombre", "Contraste"), filas, "Sin direcciones todavía."))
    juicio = (decision or {}).get("juicio") or {}
    motivo = (decision or {}).get("motivo_decision") or juicio.get("texto") or ""
    partes = ["<p><b>%s · %s</b>%s</p>" % (escape(elegida.upper()), escape((direccion or {}).get("nombre") or ""),
                                           " " + chip("contra el juez", "aviso") if (decision or {}).get(
                                               "contra_juez") else ""),
              "<p>%s</p>" % escape((direccion or {}).get("idea") or ""),
              "<p><b>Decide:</b> %s · <b>Motivo:</b> %s</p>" % (escape(quien_decide(decision or {})), escape(motivo))]
    if (decision or {}).get("contra_juez"):
        partes.append('<p class="nota">El juez había dicho: %s</p>' % escape(juicio.get("texto") or ""))
    partes.append('<p class="nota">El tablero comparable está en <code>%s/%s</code>.</p>' % (
        escape(DIR_DIRECCIONES), escape(TABLERO)))
    return tarjeta("Dirección elegida", "".join(partes))


def html_tokens(carpeta, datos):
    if not (Path(carpeta) / DIR_TOKENS).is_dir():
        return tarjeta("Tokens", '<p class="nota">Todavía no hay tokens.</p>')
    try:
        errores, avisos, resueltos = validar_tokens(carpeta, datos)
    except Fallo as fallo:
        return tarjeta("Tokens", '<p class="nota">%s</p>' % escape(str(fallo)))
    partes = []
    if errores:
        partes.append('<p>%s</p><ul>%s</ul>' % (chip(plural(len(errores), "error", "errores"), "mal"), "".join(
            "<li>%s</li>" % escape(e) for e in errores[:20])))
    pares = list(PARES_TOKENS) + [(p.get("fg"), p.get("bg"), p.get("minimo", MINIMO_TEXTO))
                                  for p in datos.get("pares") or [] if isinstance(p, dict)]
    for tema in TEMAS:
        colores = resueltos.get(tema) or {}
        muestras = []
        for ruta in SEMANTICOS:
            info = colores.get(ruta)
            if not info or info["tipo"] != "color":
                continue
            try:
                css = css_color(color_rgba(info["valor"]))
            except Fallo:
                continue
            muestras.append('<div class="muestra"><i style="background:%s"></i><span><b>%s</b><br><code>%s</code>'
                            '</span></div>' % (escape(css, quote=True), escape(ruta), escape(css)))
        filas = []
        for frente, fondo, minimo in pares:
            info_f, info_b = colores.get(frente), colores.get(fondo)
            if not info_f or not info_b or info_f["tipo"] != "color" or info_b["tipo"] != "color":
                continue
            try:
                relacion = relacion_contraste(info_f["valor"], info_b["valor"])
            except Fallo:
                continue
            pasa = relacion >= minimo
            filas.append(["<code>%s</code> / <code>%s</code>" % (escape(frente), escape(fondo)),
                          escape(cifra(relacion) + ":1"), escape(num(minimo)),
                          chip("pasa", "bien") if pasa else chip("no pasa", "mal")])
        partes.append("<h3>Tema %s</h3>%s%s" % ("claro" if tema == "light" else "oscuro",
                                                '<div class="muestras">%s</div>' % "".join(muestras) if muestras
                                                else "", tabla_reporte(("Par", "Contraste", "Mínimo", "AA"), filas)))
    generados = [d for d in DESTINOS if (Path(carpeta) / DIR_GENERADOS / DESTINOS[d]).is_file()]
    partes.append('<p class="nota">Traducción: %s.</p>' % escape(", ".join(
        "%s (%s/%s)" % (d, DIR_GENERADOS, DESTINOS[d]) for d in generados) or "todavía no"))
    return tarjeta("Tokens: paleta y contraste por tema", "".join(partes))


def html_especificaciones(carpeta, datos):
    carpeta = Path(carpeta)
    filas_c = []
    tonos = {"definido": "bien", "no aplica": "neutro", "sin motivo": "mal", "vacío": "mal", "por completar": "aviso",
             "falta": "mal"}
    for ruta in sorted((carpeta / DIR_COMPONENTES).glob("*.md")):
        estados = estados_componente(leer_texto(ruta))
        filas_c.append(["<code>%s/%s</code>" % (escape(DIR_COMPONENTES), escape(ruta.name)), " ".join(
            chip("%s: %s" % (e, v), tonos[v]) for e, v in estados.items())])
    filas_p = []
    pantallas = list(OrderedDict.fromkeys(pantallas_brief(datos) + [r.stem for r in sorted(
        (carpeta / DIR_PANTALLAS).glob("*.md"))]))
    for pantalla in pantallas:
        ruta = carpeta / DIR_PANTALLAS / ("%s.md" % pantalla)
        if not ruta.is_file():
            filas_p.append([escape(pantalla), chip("sin especificar", "mal"), "", ""])
            continue
        texto = leer_texto(ruta)
        celular, escritorio = orden_celular(texto)
        orden_ok = celular is not None and escritorio is not None and celular < escritorio
        estados = contenido_util(secciones(texto).get("Estados", ""))
        tareas = [t["id"] for t in ordenar_tareas(datos["tareas"].values()) if t.get("pantalla") == pantalla]
        filas_p.append([escape(pantalla), chip("celular primero", "bien") if orden_ok else chip(
            "sin celular primero", "mal"), chip("estados escritos", "bien") if estados and not MARCA_PENDIENTE.search(
                estados) else chip("estados por completar", "aviso"), escape(", ".join(tareas) or "—")])
    return tarjeta("Componentes y pantallas", "<h3>Componentes</h3>" + tabla_reporte(("Componente", "Estados"), filas_c)
                   + "<h3>Pantallas</h3>" + tabla_reporte(("Pantalla", "Orden", "Estados", "Tareas"), filas_p))


def html_tareas(datos):
    filas = []
    for tarea in ordenar_tareas(datos["tareas"].values()):
        if tarea.get("hecha"):
            estado = chip("hecha", "bien")
            verificacion = linea_verificacion(tarea)
            verificacion = chip(verificacion, "aviso" if verificacion.startswith("⚠") else "bien") if verificacion \
                else ""
        elif tarea.get("no_aplicada"):
            estado, verificacion = chip("no aplicada", "neutro"), escape(tarea["no_aplicada"]["nota"])
        else:
            estado, verificacion = chip("por aplicar", "aviso"), ""
        filas.append([escape(tarea["id"]), escape(tarea["texto"]), escape(tarea.get("pantalla") or (
            "integración" if tarea.get("integracion") else "—")), escape(tarea.get("urgencia") or "media"), estado,
            verificacion])
    return tarjeta("Tareas para hb-implement", tabla_reporte(("ID", "Tarea", "Pantalla", "Urgencia", "Estado",
                                                              "Verificación"), filas))


def html_auditoria(carpeta, datos):
    auditoria = auditoria_de(datos)
    partes = []
    sin = auditoria["sin_herramienta"]
    if sin:
        partes.append("<p>%s</p>" % " ".join(chip("sin %s: %s" % (h, v["motivo"]), "neutro") for h, v in sin.items()))
    pantallas = list(OrderedDict.fromkeys(pantallas_brief(datos) + [c["pantalla"] for c in auditoria["capturas"]]))
    for pantalla in pantallas:
        unidad = unidad_ancho(datos)
        herramienta = "emulador" if unidad == "dp" else "navegador"
        propias = {(c["ancho"], c["tema"]): c for c in auditoria["capturas"] if c["pantalla"] == pantalla
                   and not c.get("caso")}
        anchos = sorted((set(ANCHOS) if unidad == "px" else set()) | {a for a, _ in propias}) or [None]
        figuras = []
        apoyo = [c for c in auditoria["capturas"] if c["pantalla"] == pantalla and c.get("caso")]
        for ancho, tema, captura in [(a, t, propias.get((a, t))) for a in anchos for t in TEMAS_AUDITORIA] + [
                (c["ancho"], c["tema"], c) for c in apoyo]:
            pie_ = "%s · %s · %s%s" % (pantalla, "%d %s" % (ancho, unidad) if ancho else "celular y ventana grande",
                                       tema, " · %s" % captura["caso"] if captura and captura.get("caso") else "")
            if captura:
                figuras.append('<figure><img src="%s" alt="%s" loading="lazy"><figcaption>%s</figcaption></figure>'
                               % (escape(urllib.parse.quote(captura["archivo"]), quote=True),
                                  escape(pie_, quote=True), escape(pie_)))
            else:
                figuras.append('<figure><div class="falta">%s</div><figcaption>%s</figcaption></figure>' % (
                    escape("sin captura" + (" (sin %s)" % herramienta if herramienta in sin else "")), escape(pie_)))
        partes.append("<h3>Capturas · %s</h3><div class=\"capturas\">%s</div>" % (escape(pantalla), "".join(figuras)))
    filas = [[escape(c["pantalla"]), escape(c["tema"]), escape(c["donde"]),
              "<code>%s</code> / <code>%s</code>" % (escape(c["fg"]), escape(c["bg"])),
              escape(cifra(c["relacion"]) + ":1"), escape(num(c["minimo"])),
              chip("pasa", "bien") if c["pasa"] else chip("no pasa", "mal")] for c in auditoria["contrastes"]]
    partes.append("<h3>Contraste medido</h3>" + tabla_reporte(("Pantalla", "Tema", "Dónde", "Colores", "Contraste",
                                                               "Mínimo", "Resultado"), filas))
    filas = []
    for ident, nombre in HEURISTICAS.items():
        h = datos["heuristicas"].get(ident)
        filas.append([escape(ident), escape(nombre), chip(h["estado"], {"cumple": "bien", "no-aplica": "neutro"}.get(h["estado"], "aviso"))
                      if h else chip("sin calificar", "neutro"), escape((h or {}).get("nota") or "")])
    partes.append("<h3>Heurísticas de Nielsen</h3>" + tabla_reporte(("ID", "Heurística", "Estado", "Nota"), filas))
    filas = [[escape(h["id"]), escape(etiqueta_hallazgo(h)), chip("%d · %s" % (h["severidad"], SEVERIDADES[h["severidad"]]),
                                                             "mal" if h["severidad"] >= 3 else "aviso"
                                                             if h["severidad"] >= 1 else "neutro"),
              escape(h["pantalla"]), escape(h["texto"]), escape(h.get("correccion") or "—"),
              chip("resuelto", "bien") if h.get("resuelto") else chip("para el dueño: %s" % h["para_duenio"]["motivo"],
                                                                      "neutro") if h.get("para_duenio") else
              chip("abierto", "aviso")]
             for h in sorted(datos["hallazgos"].values(), key=lambda x: numero_id(x["id"]))]
    partes.append("<h3>Hallazgos</h3>" + tabla_reporte(("ID", "Heurística", "Severidad", "Pantalla", "Problema",
                                                        "Corrección", "Estado"), filas))
    filas = []
    for m in auditoria["medidas"]:
        estado = estado_medida(datos, m)
        limite = presupuesto_de(datos).get(m["metrica"])
        filas.append([escape(m.get("pantalla") or "—"), escape(METRICAS[m["metrica"]][0]),
                      escape(texto_valor(m["metrica"], m["valor"])),
                      escape("≤ " + texto_valor(m["metrica"], limite) if limite is not None else "—"),
                      escape(ORIGENES_MEDIDA[m["origen"]]),
                      chip({"cumple": "cumple", "sobre": "sobre el presupuesto", "sin presupuesto": "sin presupuesto"}[
                          estado], {"cumple": "bien", "sobre": "mal", "sin presupuesto": "neutro"}[estado])])
    partes.append("<h3>Rendimiento contra el presupuesto</h3>" + tabla_reporte(
        ("Pantalla", "Métrica", "Valor", "Presupuesto", "Origen", "Resultado"), filas,
        "Sin medidas%s: sin dato nunca cuenta en contra." % (" (sin Lighthouse)" if "lighthouse" in sin else "")))
    codigo = auditoria.get("codigo")
    if codigo:
        filas = [["<code>%s:%d</code>" % (escape(c["archivo"]), c["linea"]), "<code>%s</code>" % escape(c["texto"])]
                 for c in codigo.get("colores") or []]
        partes.append("<h3>Escaneo del código (%s)</h3><p>%s · %s · %s</p>%s" % (
            escape(codigo["fecha"][:10]), escape(plural(codigo["archivos"], "archivo revisado", "archivos revisados")),
            chip(plural(codigo["total_colores"], "color fijo", "colores fijos"), "aviso" if codigo["total_colores"]
                 else "bien"), escape(plural(codigo["referencias"], "referencia a tokens", "referencias a tokens")),
            tabla_reporte(("Dónde", "Color fijo"), filas, "Sin colores fijos fuera de la traducción de los tokens.")))
    else:
        partes.append('<h3>Escaneo del código</h3><p class="nota">Todavía no (auditar --codigo).</p>')
    parcial = auditoria.get("codigo_parcial")
    if parcial:
        partes.append('<p class="nota">%s</p>' % escape(linea_escaneo_parcial(parcial)))
    return tarjeta("Auditoría", "".join(partes))


def linea_escaneo_parcial(parcial):
    return "Último escaneo parcial (%s, %s): %s · %s · %s" % (
        parcial["alcance"], parcial["fecha"][:10], plural(parcial["archivos"], "archivo revisado", "archivos revisados"),
        plural(parcial["total_colores"], "color fijo", "colores fijos"),
        plural(parcial["referencias"], "referencia a tokens", "referencias a tokens"))


def html_juicios(datos):
    if not datos["juicios"]:
        return tarjeta("Puertas y juicios", '<p class="nota">Todavía no hay juicios.</p>')
    partes = []
    for juicio in reversed(datos["juicios"]):
        decidido = next((d for d in reversed(datos["decisiones"]) if d["puerta"] == juicio["puerta"] and (
            d.get("juicio") or {}).get("fecha") == juicio.get("fecha")), None)
        filas = [[escape(c), escape(texto_criterio(c)), chip(juicio["rubrica"][c], {
            "cumple": "bien", "reservas": "aviso", "no": "mal"}[juicio["rubrica"][c]])]
            for c in claves_rubrica(juicio["puerta"])]
        partes.append("<h3>Puerta %d · %s · %s</h3><p>%s %s%s</p><p>%s</p>%s" % (
            juicio["puerta"], escape(PUERTAS[juicio["puerta"]]), escape(juicio["fecha"][:10]),
            chip("el juez: " + texto_juicio(juicio), NOMBRE_VEREDICTO[juicio["veredicto"]][1]),
            chip("vigente", "bien") if juicio.get("vigente") else chip("reemplazado", "neutro"),
            " " + chip("decidido: %s (%s)" % (decidido["decision"], quien_decide(decidido)), "neutro")
            if decidido else "", escape(juicio["texto"]), tabla_reporte(("Criterio", "Qué mide", "Calificación"),
                                                                       filas)))
    return tarjeta("Puertas y juicios", "".join(partes))


def html_reporte(carpeta, datos):
    titulo, tono, explicacion = estado_general(carpeta, datos)
    auditoria = auditoria_de(datos)
    cifras = (("Sesiones cerradas", sum(1 for s in CERRABLES if cerrada(datos, s))),
              ("Tareas por aplicar", len(tareas_abiertas(datos))),
              ("Tareas hechas", sum(1 for t in datos["tareas"].values() if t.get("hecha"))),
              ("Hallazgos abiertos", sum(1 for h in datos["hallazgos"].values() if hallazgo_abierto(h))),
              ("Contrastes bajo el mínimo", len(contrastes_bajo_minimo(datos))),
              ("Capturas", len(auditoria["capturas"])), ("Fuentes", len(datos["fuentes"])))
    partes = ['<h1>%s</h1><p class="sub">Sistema de diseño · modo %s · reporte del %s</p>' % (
        escape(nombre_proyecto(carpeta, datos)), escape(datos["brief"].get("modo") or "sin definir"),
        escape(hoy().isoformat())),
        '<div class="veredicto %s"><p class="titulo">%s</p><p>%s</p></div>' % (tono, escape(titulo),
                                                                              escape(explicacion)),
        tarjeta("Resumen", '<div class="cifras">%s</div><h3>Sesiones y puertas</h3><ul>%s</ul>' % (
            "".join('<div class="cifra"><b>%d</b><span>%s</span></div>' % (n, escape(t)) for t, n in cifras),
            "".join("<li>%s</li>" % escape(linea[2:]) for linea in bloque_estado(datos)))),
        html_brief(datos), html_direccion(carpeta, datos), html_tokens(carpeta, datos),
        html_especificaciones(carpeta, datos), html_tareas(datos), html_auditoria(carpeta, datos), html_juicios(datos)]
    if datos.get("supuestos"):
        partes.append(tarjeta("Supuestos sin confirmar", "<ul>%s</ul>" % "".join(
            "<li><b>%s</b> = %s: %s</li>" % (escape(CAMPOS_BRIEF.get(s["clave"], s["clave"])), escape(str(s["valor"])),
                                             escape(s["motivo"])) for s in datos["supuestos"])))
    partes.append("<footer>Generado por hb-design %s. Se regenera en cada decisión de una puerta y con "
                  "<code>diseno.py reporte</code>. Un solo archivo, sin red: las capturas se leen de "
                  "<code>audit/screenshots/</code>.</footer>" % escape(VERSION))
    return ("<!DOCTYPE html>\n<html lang=\"es\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" "
            "content=\"width=device-width,initial-scale=1\"><title>%s · diseño</title><style>%s%s</style></head>"
            "<body><main>%s</main></body></html>\n" % (escape(nombre_proyecto(carpeta, datos)), ESTILO, ESTILO_REPORTE,
                                                       "\n".join(partes)))


def escribir_reporte(carpeta, datos):
    try:
        escribir(Path(carpeta) / REPORTE, html_reporte(carpeta, datos))
        print("· Reporte: %s" % (Path(carpeta) / REPORTE))
    except Exception as error:  # el reporte nunca deshace una decisión ya registrada
        print("⚠ No se pudo generar el reporte (%s: %s); `reporte` lo reintenta." % (type(error).__name__, error))


# ---------------------------------------------------------------------------------------------------------------
# Comandos del flujo: detectar, brief y fuente

def cmd_detectar(args):
    proyecto, carpeta, datos = abrir(args, crear=True)
    if not proyecto.is_dir():
        raise Fallo("No existe el proyecto %s." % proyecto)
    datos["deteccion"] = detectar_proyecto(proyecto, carpeta)
    datos["proyecto"] = os.path.relpath(str(proyecto), str(carpeta))
    siguiente = actualizar(carpeta, datos)
    d = datos["deteccion"]
    faltan = [h for h in herramientas_relevantes(d["plataformas"]) if not d["herramientas"].get(h)]
    print("✔ %s · stack: %s · pantallas: %d · herramientas que faltan: %s · %s" % (
        d["nombre"], ", ".join(s["framework"] for s in d["stacks"]) or "ninguno detectado", d["pantallas_total"],
        ", ".join(faltan) or "ninguna", carpeta / PROYECTO_MD))
    pie(datos, siguiente, avanza=False)


def leer_presupuesto(texto):
    if slug(texto) in ("no-aplica", "no", "ninguno"):
        return SIN_PRESUPUESTO
    presupuesto = OrderedDict()
    for parte in lista(texto):
        clave, _, valor = parte.partition("=")
        clave = clave.strip().lower()
        if clave not in METRICAS:
            raise Fallo("El presupuesto lleva %s (no «%s»), por ejemplo \"lcp=2.5,inp=200,cls=0.1\"." % (
                ", ".join(METRICAS), clave))
        presupuesto[clave] = leer_valor_metrica(clave, valor)
    if not presupuesto:
        raise Fallo("--presupuesto va como \"lcp=2.5,inp=200,cls=0.1\".")
    return presupuesto


def leer_valor_metrica(clave, valor):
    try:
        numero = float(str(valor).strip())
    except ValueError:
        raise Fallo("%s lleva un número (no «%s»)." % (clave, valor))
    if numero < 0:
        raise Fallo("%s no puede ser negativo." % clave)
    if METRICAS[clave][1] == "s" and numero > 60:
        raise Fallo("%s va en segundos (por ejemplo 2.5), no en milisegundos." % clave)
    if clave == "cls" and numero > 5:
        raise Fallo("cls es un número sin unidad, por ejemplo 0.1.")
    return int(numero) if numero.is_integer() and METRICAS[clave][1] == "ms" else numero


def leer_herramientas(texto):
    herramientas = OrderedDict()
    for parte in lista(texto):
        clave, _, valor = parte.partition("=")
        clave, valor = clave.strip().lower(), slug(valor)
        if clave not in AUSENTES or valor not in ("si", "no"):
            raise Fallo("--herramientas va como \"navegador=si|no,lighthouse=si|no,emulador=si|no\".")
        herramientas[clave] = valor
    return herramientas


TONO_DEFECTO = "claro, confiable y sobrio; no debe parecer recargado ni genérico"
ADJETIVOS_DEFECTO = ("claro", "confiable", "sobrio")
NO_DEBE_PARECER = re.compile(r"\bno (debe )?parece[rn]?\b", re.I)


def completar_tono(tono):
    """El tono con tres adjetivos y lo que no debe parecer (lo que falte sale de los de por defecto)."""
    partes = NO_DEBE_PARECER.split(tono, maxsplit=1)
    adjetivos = [a.strip(" .;:") for a in re.split(r",|;|\s+y\s+|\s+e\s+", partes[0]) if a.strip(" .;:")]
    agregados = [a for a in ADJETIVOS_DEFECTO if a not in [x.lower() for x in adjetivos]][:max(0, 3 - len(adjetivos))]
    texto = tono.strip().rstrip(".")
    if agregados:
        if NO_DEBE_PARECER.search(texto):
            cabeza, cola = texto[:NO_DEBE_PARECER.search(texto).start()].rstrip(" ;,"), \
                texto[NO_DEBE_PARECER.search(texto).start():]
            texto = "%s, %s; %s" % (cabeza, ", ".join(agregados), cola)
        else:
            texto = "%s, %s" % (texto, ", ".join(agregados))
    if not NO_DEBE_PARECER.search(texto):
        texto += "; no debe parecer recargado ni genérico"
    return texto


def supuestos_autonomos(carpeta, datos):
    """En el modo autónomo, lo que el brief no dice toma un valor razonable y queda como supuesto."""
    d = datos.get("deteccion") or {}
    if not d:
        raise Fallo("Corre `detectar` antes de `brief --supuestos`: los supuestos salen de lo que detecta.")
    b = datos["brief"]
    elegidos = []

    def fijar(clave, valor, motivo):
        if b.get(clave) in (None, "", [], {}):
            b[clave] = valor
            elegidos.append({"clave": clave, "valor": texto_campo(clave, valor), "motivo": motivo, "fecha": ahora()})

    producto, origen_ = producto_de_documentos(raiz(carpeta, datos), d)
    fijar("producto", producto or "sin definir", origen_ or "ni el PRD, ni el AGENTS.md, ni el README dicen qué es: "
                                                           "la dirección se mantiene neutra")
    fijar("publico", "sin definir", "nada en el proyecto dice quién lo usa: la dirección se mantiene neutra y legible "
                                    "para cualquiera")
    if b.get("tono"):
        completo = completar_tono(b["tono"])
        if completo != b["tono"]:
            elegidos.append({"clave": "tono", "valor": completo, "motivo": "completé el tono del dueño («%s»): lleva "
                             "tres adjetivos y lo que no debe parecer" % b["tono"], "fecha": ahora()})
            b["tono"] = completo
    fijar("tono", TONO_DEFECTO, "el tono por defecto del modo autónomo")
    fijar("referencias", "ninguna", "el dueño no dio referencias")
    plataformas = list(d.get("plataformas") or [])
    fijar("plataformas", plataformas or ["web"], "las detectadas" if plataformas else
          "no se detectó ninguna: web por defecto")
    existentes = [p["nombre"] for p in d.get("pantallas") or []]
    fijar("pantallas", existentes[:MAX_PANTALLAS_SUPUESTAS] or ["inicio"],
          ("las que existen en el proyecto" + (" (las %d primeras de %d; las demás están en proyecto.md)" % (
              MAX_PANTALLAS_SUPUESTAS, d.get("pantallas_total", len(existentes)))
              if d.get("pantallas_total", len(existentes)) > MAX_PANTALLAS_SUPUESTAS else ""))
          if existentes else "no existe ninguna: la de inicio")
    frecuentes = (d.get("colores") or {}).get("frecuentes") or []
    fijar("restricciones", "ninguna declarada; el código ya usa %s: se respetan o se justifica el cambio" % ", ".join(
        c for c, _ in frecuentes[:4]) if frecuentes else "ninguna", "los colores que el código ya usa (proyecto.md)"
          if frecuentes else "el código no usa colores fijos que respetar")
    if es_nativa(b.get("plataformas") or []):
        fijar("presupuesto", SIN_PRESUPUESTO, "app nativa: Core Web Vitals son de la web; sin un presupuesto del dueño "
                                              "(`brief --presupuesto \"ttid=<ms>,ttfd=<ms>\"`), las medidas no cuentan "
                                              "en contra")
    fijar("presupuesto", OrderedDict(PRESUPUESTO_DEFECTO), "Core Web Vitals «bueno» en el percentil 75")
    fijar("accesibilidad", "AA", "WCAG 2.2 AA, el mínimo de la skill")
    destinos = destinos_detectados(d, b.get("plataformas") or [])
    fijar("traducir", destinos or ["css"], "la de cada stack detectado" if destinos else "sin stack detectado: CSS")
    # Las herramientas salen de lo que vio `detectar`; lo que el agente sabe que tiene (un navegador propio por MCP)
    # lo dice con `--herramientas navegador=si`, que manda
    detectadas = d.get("herramientas") or {}
    elegidas = OrderedDict(b.get("herramientas") or {})
    faltan = [h for h in herramientas_relevantes(b.get("plataformas") or []) if h not in elegidas]
    for herramienta in faltan:
        elegidas[herramienta] = "si" if detectadas.get(herramienta) else "no"
    if faltan:
        b["herramientas"] = elegidas
        elegidos.append({"clave": "herramientas", "valor": ", ".join("%s=%s" % (h, elegidas[h]) for h in faltan),
                         "motivo": "lo que detectó `detectar` (%s); un navegador propio del agente (MCP) se declara con "
                                   "`brief --herramientas navegador=si`" % ", ".join(
                                       "%s: %s" % (h, detectadas.get(h) or "no encontrada") for h in faltan),
                         "fecha": ahora()})
    fijar("aplicar", "no", "hb-design propone y deja las tareas; aplicarlas lo autoriza el dueño (brief --aplicar "
                           "tareas)")
    fijar("versionar", "no", "el registro y las capturas son material de trabajo: no se versionan salvo que el dueño "
                             "lo pida (brief --versionar si)")
    datos["supuestos"] = list(datos.get("supuestos") or []) + elegidos
    return elegidos


def cmd_brief(args):
    proyecto, carpeta, datos = abrir(args, crear=True)
    b = datos["brief"]
    nuevos = OrderedDict()
    for clave in ("producto", "publico", "tono", "referencias", "restricciones"):
        valor = getattr(args, clave)
        if valor is not None:
            if not valor.strip():
                raise Fallo("--%s no puede ir vacío." % clave)
            nuevos[clave] = valor.strip()
    if args.plataformas is not None:
        nuevos["plataformas"] = [p.lower() for p in lista(args.plataformas)]
        if not nuevos["plataformas"]:
            raise Fallo("--plataformas lleva al menos una (web, android, ios…).")
    if args.pantallas is not None:
        pantallas = list(OrderedDict.fromkeys(slug(p) for p in lista(args.pantallas) if slug(p)))
        if not pantallas:
            raise Fallo("--pantallas lleva al menos una, separadas por comas (inicio,detalle,carrito).")
        nuevos["pantallas"] = pantallas
    if args.presupuesto is not None:
        nuevos["presupuesto"] = leer_presupuesto(args.presupuesto)
    if args.accesibilidad is not None:
        nuevos["accesibilidad"] = args.accesibilidad.upper()
    if args.traducir is not None:
        nuevos["traducir"] = leer_destinos(args.traducir)
    if args.herramientas is not None:
        nuevos["herramientas"] = leer_herramientas(args.herramientas)
    for clave in ("modo", "aplicar", "versionar"):
        if getattr(args, clave) is not None:
            nuevos[clave] = getattr(args, clave)
    cambios = [c for c, v in nuevos.items() if b.get(c) != v]
    motivo = (args.motivo or "").strip()
    if cerrada(datos, "0") and cambios and len(motivo) < 10:
        raise Fallo("La sesión 0 ya cerró: para cambiar %s agrega --motivo \"<por qué>\" (al menos 10 caracteres); "
                    "queda registrado y el juez lo ve." % y_lista(cambios))
    if args.supuestos and nuevos.get("modo", b.get("modo")) != "autonomo":
        raise Fallo("--supuestos es del modo autónomo: agrega --modo autonomo (en el guiado se pregunta al dueño).")
    if args.modelos:
        for parte in lista(args.modelos):
            nivel, _, modelo = parte.partition("=")
            nivel = slug(nivel).replace("-", "")
            if nivel not in MODELOS or not modelo.strip():
                raise Fallo("--modelos va como \"alto=…,intermedio=…,economico=…\".")
            datos["modelos"][nivel] = modelo.strip()
    if cerrada(datos, "0") and cambios:
        datos["cambios_brief"].append({"fecha": ahora(), "campos": cambios, "motivo": motivo,
                                       "antes": {c: texto_campo(c, b.get(c)) for c in cambios}})
    b.update(nuevos)
    datos["supuestos"] = [s for s in datos.get("supuestos") or [] if s["clave"] not in nuevos]
    elegidos = supuestos_autonomos(carpeta, datos) if args.supuestos else []
    actualizar(carpeta, datos)
    partes = ["✔ Brief: %s" % (", ".join(cambios) or ("modelos" if args.modelos else "sin cambios"))]
    if elegidos:
        partes.append("supuestos: %s (en proyecto.md)" % ", ".join(s["clave"] for s in elegidos))
    faltan = faltas_brief(datos)
    if faltan and not cerrada(datos, "0"):
        partes.append("falta: %s" % ", ".join(faltan))
        if not datos["brief"].get("modo"):
            partes.append("siguiente, según el modo: guiado, pregunta al dueño %s en una sola tanda y `%s`; autónomo, "
                          "`%s`" % (y_lista(faltan), orden("brief --modo guiado%s" % "".join(
                                        " --%s \"…\"" % c for c in faltan if c != "modo"), carpeta, datos),
                                    orden("brief --modo autonomo --supuestos", carpeta, datos)))
        elif modo_autonomo(datos):
            partes.append("siguiente: `%s`" % orden("brief --modo autonomo --supuestos", carpeta, datos))
        else:
            partes.append("siguiente: pregunta al dueño %s en una sola tanda y regístralo con `%s`" % (
                y_lista(faltan), orden("brief%s" % "".join(" --%s \"…\"" % c for c in faltan), carpeta, datos)))
    print(" · ".join(partes))


def cmd_fuente(args):
    proyecto, carpeta, datos = abrir(args)
    if args.id:
        fuente = datos["fuentes"].get(args.id.upper())
        if not fuente:
            raise Fallo("No existe la fuente %s." % args.id)
        cambios = []
        for clave in ("titulo", "resumen", "fecha", "vigencia", "url"):
            valor = getattr(args, clave)
            if valor is not None:
                fuente.setdefault("historial", []).append({"campo": clave, "antes": fuente.get(clave),
                                                           "fecha": ahora()})
                fuente[clave] = valor.strip()
                cambios.append(clave)
        if not cambios:
            raise Fallo("Con --id, lleva lo que cambia: --resumen, --titulo, --fecha, --vigencia o --url.")
        validar_fuente(datos, fuente, nueva=False)
        actualizar(carpeta, datos)
        print("✔ %s · %s" % (fuente["id"], ", ".join(cambios)))
        return
    sesion = args.sesion or next(iter(sesiones_abiertas(datos)), "0")
    archivo = (args.archivo or "").strip()
    if args.linea is not None:
        if args.tipo != "codigo":
            raise Fallo("--linea va con --tipo codigo.")
        if args.linea < 1:
            raise Fallo("--linea es un número de línea (1 o más).")
        archivo = "%s:%d" % (re.sub(r":\d+(-\d+)?$", "", archivo), args.linea)
    fuente = {"sesion": sesion, "tipo": args.tipo, "titulo": (args.titulo or "").strip(), "url": (args.url or "").strip(),
              "archivo": archivo, "fecha": (args.fecha or "").strip() or None,
              "vigencia": (args.vigencia or "").strip() or None, "resumen": (args.resumen or "").strip()}
    validar_fuente(datos, fuente, proyecto=proyecto)
    ident = siguiente_id(datos["fuentes"], "S")
    fuente.update(id=ident, registrada=ahora())
    if fuente["tipo"] == "codigo":
        fuente["url"] = fuente["archivo"]
    datos["fuentes"][ident] = fuente
    actualizar(carpeta, datos)
    print("✔ %s · %s (%s%s)" % (ident, fuente["titulo"], TIPOS_FUENTE[fuente["tipo"]], ", %s" % (
        fuente["fecha"] or fuente["vigencia"]) if fuente["fecha"] or fuente["vigencia"] else ""))


def cmd_supuesto(args):
    """Un supuesto que una sesión tuvo que hacer sin preguntar (después del brief): queda en «Supuestos sin confirmar»,
    en `listar supuestos` y para el juez. La misma clave lo reemplaza."""
    proyecto, carpeta, datos = abrir(args)
    clave = slug(args.clave)
    if not clave:
        raise Fallo("--clave lleva un nombre corto (ancho-tablet, texto-legal…).")
    if clave in CAMPOS_BRIEF:
        raise Fallo("«%s» es del brief: cámbialo con `brief --%s \"…\" --motivo \"…\"`." % (clave, clave))
    valor, motivo = args.valor.strip(), args.motivo.strip()
    if not valor or len(motivo) < 10:
        raise Fallo("Un supuesto lleva --valor (lo que supusiste) y --motivo (por qué, 10 caracteres o más).")
    sesion = args.sesion or next(iter(sesiones_abiertas(datos)), "0")
    previos = datos.get("supuestos") or []
    datos["supuestos"] = [s for s in previos if s["clave"] != clave] + [
        {"clave": clave, "valor": valor, "motivo": motivo, "sesion": sesion, "fecha": ahora()}]
    actualizar(carpeta, datos)
    print("✔ Supuesto %s = %s (sesión %s%s): queda sin confirmar en proyecto.md y lo ve el juez" % (
        clave, valor, sesion, ", reemplaza al anterior" if len(datos["supuestos"]) == len(previos) else ""))


def validar_fuente(datos, f, nueva=True, proyecto=None):
    if f.get("sesion") not in SESIONES:
        raise Fallo("--sesion lleva %s." % ", ".join(SESIONES))
    if f.get("tipo") not in TIPOS_FUENTE:
        raise Fallo("--tipo lleva %s." % ", ".join(TIPOS_FUENTE))
    if not f.get("titulo"):
        raise Fallo("Una fuente lleva --titulo.")
    resumen = f.get("resumen") or ""
    if len(resumen.splitlines()) > 3 or len(resumen) > 500:
        raise Fallo("--resumen va en 3 líneas como máximo (y 500 caracteres): no vuelques la página.")
    if f["tipo"] in ("oficial", "principios") and not (f.get("fecha") or f.get("vigencia")):
        raise Fallo("Una fuente %s lleva su fecha (--fecha, la que dice la página) o, si la página no tiene fecha, "
                    "--vigencia \"vigente al %s\"." % (f["tipo"], hoy().isoformat()))
    if f.get("fecha") and not re.match(r"^\d{4}(-\d{2}){0,2}$", f["fecha"]):
        raise Fallo("--fecha va como AAAA, AAAA-MM o AAAA-MM-DD.")
    if f.get("vigencia") and not re.search(r"\d{4}-\d{2}-\d{2}", f["vigencia"]):
        raise Fallo("--vigencia va como \"vigente al AAAA-MM-DD\".")
    if f["tipo"] == "codigo":
        archivo = f.get("archivo") or f.get("url") or ""
        if not archivo or archivo.startswith(("/", "~", "file:", "http")) or re.match(r"^[A-Za-z]:\\", archivo):
            raise Fallo("Una lectura del código va con --archivo y la ruta relativa a la raíz del proyecto "
                        "(src/…/Archivo.tsx[:línea]), sin URL ni ruta absoluta.")
        if nueva and proyecto is not None and not (Path(proyecto) / re.sub(r":\d+(-\d+)?$", "", archivo)).is_file():
            raise Fallo("No existe %s en el proyecto: una lectura del código cita un archivo que existe." % archivo)
        if len(resumen) < 15:
            raise Fallo("Una lectura del código lleva --resumen con lo que dice ese archivo (15 caracteres o más).")
    elif not (f.get("url") or "").startswith(("http://", "https://")):
        raise Fallo("--url lleva la dirección de la fuente (http o https); una lectura del código va con --tipo codigo "
                    "y --archivo.")
    if nueva:
        clave = f.get("archivo") if f["tipo"] == "codigo" else f.get("url")
        repetida = next((x for x in datos["fuentes"].values() if x.get("url") == clave and x["sesion"] == f["sesion"]
                         and (f["tipo"] != "codigo" or x.get("resumen") == resumen)), None)
        if repetida:
            raise Fallo("Esa fuente ya está registrada en la sesión %s como %s (para corregirla: `fuente --id %s`)." % (
                f["sesion"], repetida["id"], repetida["id"]))


# ---------------------------------------------------------------------------------------------------------------
# Comandos del flujo: cerrar, revision, juicio, decidir y reabrir

def cmd_cerrar(args):
    proyecto, carpeta, datos = abrir(args)
    sesion = args.sesion
    if sesion == "4":
        raise Fallo("La sesión 4 no se cierra con `cerrar`: se cumple cuando no queda ninguna tarea por aplicar "
                    "(`tarea --hecha` o `tarea --no-aplicada`), y entonces se abre la 5.")
    if sesion not in CERRABLES:
        raise Fallo("Se cierran las sesiones %s." % ", ".join(CERRABLES))
    if pausada(datos):
        raise Fallo("El diseño está pausado en la puerta %d: se retoma con `decidir --puerta %d --reabrir`." % (
            pausada(datos)["puerta"], pausada(datos)["puerta"]))
    if not disponible(datos, sesion):
        raise Fallo("La sesión %s todavía no se puede cerrar: antes va %s." % (sesion, y_lista(
            nombre_nodo(p) for p in DEPENDE[sesion] if not cumplido(datos, p))))
    if cerrada(datos, sesion):
        raise Fallo("La sesión %s ya está cerrada (para corregirla: `reabrir --sesion %s --motivo \"…\"`)." % (
            sesion, sesion))
    if sesion == "3":
        for ruta in plantillas_sin_usar(carpeta):
            ruta.unlink()
            print("· Borrada %s: plantilla sin completar que ninguna pantalla cita" % relativa(ruta, carpeta))
    faltas = pendientes_sesion(carpeta, datos, sesion)
    tablero = Path(carpeta) / DIR_DIRECCIONES / TABLERO
    if sesion == "1" and faltas in ([], ["el tablero (`tablero`)"]):
        recientes = max([r.stat().st_mtime for r in (Path(carpeta) / DIR_DIRECCIONES).glob("*.json")] or [0])
        if not tablero.is_file() or tablero.stat().st_mtime < recientes:  # el tablero lo genera cerrar si falta
            escribir_tablero(carpeta, datos)
            print("· Tablero: %s" % tablero)
        faltas = pendientes_sesion(carpeta, datos, sesion)
    if faltas:
        raise Fallo("La sesión %s no cierra todavía:\n  - %s" % (sesion, "\n  - ".join(faltas)))
    sesion_d = datos["sesiones"].setdefault(sesion, {})
    sesion_d["cerrada"] = ahora()
    sesion_d["cerrada_ts"] = time.time()  # para avisar si un entregable cambia después de cerrar
    datos["avisos"] = [a for a in datos.get("avisos") or [] if a["sesion"] != sesion]
    sesion_d.pop("motivo_reapertura", None)
    reverificadas = sesion_d.pop("reverificacion", None) if sesion == "5" else None
    if reverificadas:
        sesion_d["reverificada"] = ahora()
        for ident in reverificadas:
            if ident in datos["tareas"]:
                datos["tareas"][ident]["reverificada"] = True
    if sesion_d.pop("correccion", None):
        sesion_d.setdefault("revision", {})["estado"] = "pendiente"
    invalidar_juicios(datos, sesion)
    tarea = tarea_de_integracion(carpeta, datos) if sesion == "2" else None
    siguiente = actualizar(carpeta, datos)
    print("✔ Sesión %s · %s cerrada%s" % (sesion, SESIONES[sesion]["nombre"], ": la revisa el revisor"
                                          if sesion in CON_REVISOR else " (reverificada: %s)" % ", ".join(
                                              reverificadas) if reverificadas else ""))
    if tarea:
        print("· %s: %s" % (tarea["id"], tarea["texto"][:110] + ("…" if len(tarea["texto"]) > 110 else "")))
    if sesion == "5":
        por_aplicar = tareas_de_auditoria(datos)
        if por_aplicar:
            print("· Tareas de la auditoría por aplicar ahora: %s (después, la 5 vuelve una vez a reverificar)" %
                  ", ".join(t["id"] for t in por_aplicar))
        especificacion = [h for h in sorted(datos["hallazgos"].values(), key=lambda x: numero_id(x["id"]))
                          if h.get("sesion_afectada") and hallazgo_abierto(h)]
        if especificacion:
            print("· Hallazgos de la especificación abiertos (decide el juez si recicla): %s" % ", ".join(
                "%s (afecta a la %s)" % (h["id"], h["sesion_afectada"]) for h in especificacion))
    pie(datos, siguiente, avanza=True)


def cmd_revision(args):
    proyecto, carpeta, datos = abrir(args)
    sesion = args.sesion
    if sesion not in CON_REVISOR:
        raise Fallo("Pasan por el revisor las sesiones %s." % " y ".join(CON_REVISOR))
    if estado_revision(datos, sesion) != "pendiente":
        raise Fallo("La sesión %s no tiene una revisión pendiente (%s)." % (sesion, estado_revision(datos, sesion)))
    observaciones = (args.observaciones or "").strip()
    if args.resultado == "devuelta" and len(observaciones) < 10:
        raise Fallo("Una revisión devuelta lleva --observaciones: qué corregir, punto por punto.")
    sesion_d = datos["sesiones"].setdefault(sesion, {})
    revision = sesion_d.setdefault("revision", {})
    revision.setdefault("rondas", []).append({"fecha": ahora(), "resultado": args.resultado,
                                              "observaciones": observaciones})
    devueltas = sum(1 for r in revision["rondas"] if r["resultado"] == "devuelta")
    if args.resultado == "aprobada":
        revision["estado"] = "aprobada"
        mensaje = "aprobada"
    elif devueltas == 1:
        revision["estado"] = "devuelta"
        sesion_d.pop("cerrada", None)
        sesion_d["correccion"] = ahora()
        mensaje = "devuelta: el autor corrige una vez y vuelve a cerrar"
    else:
        revision["estado"] = "observada"
        mensaje = "devuelta por segunda vez: queda observada, cuenta como hecha y las observaciones pasan al juez"
    invalidar_juicios(datos, sesion)
    siguiente = actualizar(carpeta, datos)
    print("✔ Revisión de la sesión %s · %s: %s (ronda %d)" % (sesion, SESIONES[sesion]["nombre"], mensaje,
                                                             len(revision["rondas"])))
    pie(datos, siguiente, avanza=True)


def leer_rubrica(texto, puerta):
    rubrica = OrderedDict()
    for parte in lista(texto):
        clave, _, valor = parte.partition("=")
        clave, valor = clave.strip().upper(), slug(valor)
        if valor not in VALORES_RUBRICA:
            raise Fallo("--rubrica: %s lleva cumple, reservas o no." % clave)
        rubrica[clave] = valor
    esperadas = claves_rubrica(puerta)
    faltan = [c for c in esperadas if c not in rubrica]
    sobran = [c for c in rubrica if c not in esperadas]
    if faltan or sobran:
        raise Fallo("--rubrica de la puerta %d lleva %s%s%s." % (puerta, ", ".join(esperadas), "; faltan: %s" % ", ".join(
            faltan) if faltan else "", "; no son de esta puerta: %s" % ", ".join(sobran) if sobran else ""))
    return OrderedDict((c, rubrica[c]) for c in esperadas)


def problemas_eleccion(carpeta, identificador):
    """Por qué no se puede elegir una dirección (no existe, tiene errores o no pasa AA), o []."""
    entrada = revisar_direcciones(carpeta)["direcciones"].get(identificador)
    if not entrada:
        return ["la dirección «%s» no existe en %s/" % (identificador, DIR_DIRECCIONES)]
    if entrada["errores"]:
        return ["la dirección %s tiene errores (`direcciones`)" % identificador]
    if not entrada["pasa_aa"]:
        return ["la dirección %s no pasa todos sus pares AA en claro y oscuro (D2)" % identificador]
    return []


def validar_juicio(carpeta, datos, puerta, rubrica, veredicto, direccion, sesiones):
    problemas = []
    no_cumple = [c for c, v in rubrica.items() if v == "no"]
    sin_cumplir = [c for c, v in rubrica.items() if v != "cumple"]
    if veredicto not in VEREDICTOS[puerta]:
        return ["en la puerta %d el veredicto es %s" % (puerta, ", ".join(VEREDICTOS[puerta]))]
    revisadas = [s for p in range(1, puerta + 1) for s in ETAPA_PUERTA[p] if s in CON_REVISOR]
    if rubrica["R4"] == "cumple" and observadas(datos, revisadas):
        problemas.append("R4 «cumple» contradice las revisiones: %s quedó observada (va como reservas o no)" %
                         ", ".join(observadas(datos, revisadas)))
    if veredicto == "elegir":
        if not direccion:
            problemas.append("elegir lleva --direccion <id>")
        else:
            problemas += problemas_eleccion(carpeta, direccion)
        if no_cumple:
            problemas.append("elegir pide ningún criterio en «no»: %s no cumple" % y_lista(no_cumple))
    elif direccion:
        problemas.append("--direccion va solo con elegir")
    if veredicto == "seguir":
        if no_cumple:
            problemas.append("seguir pide ningún criterio en «no»: %s no cumple" % y_lista(no_cumple))
        bajos = contrastes_bajo_minimo(datos)
        if bajos:
            problemas.append("seguir con contrastes medidos bajo el mínimo: %s" % "; ".join(
                "%s · %s · %s (%s:1, mínimo %s)" % (c["pantalla"], c["tema"], c["donde"], cifra(c["relacion"]),
                                                    num(c["minimo"])) for c in bajos))
        graves = hallazgos_graves(datos)
        if graves:
            problemas.append("seguir con hallazgos de severidad 3 o 4 abiertos: %s" % ", ".join(
                h["id"] for h in sorted(graves, key=lambda x: numero_id(x["id"]))))
        sobre = medidas_sobre_presupuesto(datos)
        if sobre:
            problemas.append("seguir con medidas sobre el presupuesto: %s" % "; ".join(
                "%s %s en %s (presupuesto %s)" % (METRICAS[m["metrica"]][0], texto_valor(m["metrica"], m["valor"]),
                                                  m.get("pantalla") or "—", texto_valor(
                                                      m["metrica"], presupuesto_de(datos)[m["metrica"]]))
                for m in sobre))
    if veredicto == "reciclar":
        if not sesiones:
            problemas.append("reciclar lleva --sesion: %s" % " o ".join(ETAPA_PUERTA[puerta]))
        ajenas = [s for s in sesiones if s not in ETAPA_PUERTA[puerta]]
        if ajenas:
            problemas.append("en la puerta %d se recicla %s, no %s" % (puerta, " o ".join(ETAPA_PUERTA[puerta]),
                                                                       y_lista(ajenas)))
        repetidas = [s for s in sesiones if s in reciclajes(datos, puerta)]
        if repetidas:
            problemas.append("%s ya se recicló en esta puerta: ahora se decide con lo que hay" % y_lista(repetidas))
        if not sin_cumplir:
            problemas.append("reciclar pide algún criterio que no es «cumple»")
    elif sesiones:
        problemas.append("--sesion va solo con reciclar")
    if veredicto == "pausar" and not sin_cumplir:
        problemas.append("pausar pide algún criterio que no es «cumple»: con todo cumplido, el veredicto es %s" % (
            "elegir" if puerta == 1 else "seguir"))
    return problemas


def cmd_juicio(args):
    proyecto, carpeta, datos = abrir(args)
    puerta = args.puerta
    pendiente = puerta_pendiente(datos)
    if pendiente != puerta:
        raise Fallo("La puerta %d no espera un juicio ahora%s." % (puerta, " (la que espera es la %d)" % pendiente
                                                                   if pendiente else ""))
    texto = (args.texto or "").strip()
    if len(texto) < 20:
        raise Fallo("--texto lleva el fundamento (20 caracteres o más): qué pesa, qué riesgos quedan y, si recicla, "
                    "qué corregir.")
    rubrica = leer_rubrica(args.rubrica, puerta)
    sesiones = list(OrderedDict.fromkeys(s.strip() for v in args.sesion or [] for s in v.split(",") if s.strip()))
    direccion = (args.direccion or "").strip().lower() or None
    problemas = validar_juicio(carpeta, datos, puerta, rubrica, args.veredicto, direccion, sesiones)
    if problemas:
        raise Fallo("El juicio de la puerta %d no se registra:\n  - %s" % (puerta, "\n  - ".join(problemas)))
    for previo in datos["juicios"]:
        if previo["puerta"] == puerta:
            previo["vigente"] = False
    juicio = {"puerta": puerta, "fecha": ahora(), "vigente": True, "rubrica": rubrica, "veredicto": args.veredicto,
              "direccion": direccion, "sesiones": sesiones, "texto": texto, "version": VERSION}
    datos["juicios"].append(juicio)
    siguiente = actualizar(carpeta, datos)
    print("✔ Juicio de la puerta %d · %s: %s" % (puerta, PUERTAS[puerta], texto_juicio(juicio)))
    pie(datos, siguiente, avanza=True)


def cmd_decidir(args):
    proyecto, carpeta, datos = abrir(args)
    puerta = args.puerta
    elegidas = [args.juez, bool(args.elegir), args.seguir, bool(args.reciclar), args.pausar, args.reabrir]
    if sum(1 for e in elegidas if e) != 1:
        raise Fallo("Elige una decisión: --juez, --elegir <id> (puerta 1), --seguir (puerta 2), --reciclar <sesión>, "
                    "--pausar o --reabrir.")
    if args.reabrir:
        previa = decision_vigente(datos, puerta)
        if not previa:
            raise Fallo("La puerta %d no tiene ninguna decisión vigente que reabrir." % puerta)
        previa["vigente"] = False
        if puerta == 1:
            for posterior in datos["decisiones"]:
                if posterior["puerta"] == 2:
                    posterior["vigente"] = False
        if previa["decision"] == "pausar":
            for juicio in datos["juicios"]:
                if juicio["puerta"] == puerta:
                    juicio["vigente"] = False  # una pausa se retoma con un juicio nuevo, con lo que cambió
        siguiente = actualizar(carpeta, datos)
        print("✔ Puerta %d reabierta: se deshizo «%s»." % (puerta, previa["decision"]))
        escribir_reporte(carpeta, datos)
        pie(datos, siguiente, avanza=True)
        return
    if puerta_pendiente(datos) != puerta:
        raise Fallo("La puerta %d no espera una decisión ahora." % puerta)
    juicio = juicio_vigente(datos, puerta)
    if not juicio:
        raise Fallo("Falta el juicio de la puerta %d: nadie decide una puerta sin él." % puerta)
    if modo_autonomo(datos) and not args.juez:
        raise Fallo("Modo autónomo: las puertas las decide el juez (`decidir --puerta %d --juez`). Para decidir el "
                    "dueño, primero `brief --modo guiado --motivo \"…\"`." % puerta)
    motivo = (args.motivo or "").strip()
    direccion = None
    if args.juez:
        tomada, sesiones, direccion = juicio["veredicto"], list(juicio.get("sesiones") or []), juicio.get("direccion")
    else:
        sesiones = list(OrderedDict.fromkeys(s.strip() for v in args.reciclar or [] for s in v.split(",")
                                             if s.strip()))
        tomada = "elegir" if args.elegir else "seguir" if args.seguir else "reciclar" if sesiones else "pausar"
        if tomada not in VEREDICTOS[puerta]:
            raise Fallo("En la puerta %d se decide %s." % (puerta, ", ".join(VEREDICTOS[puerta])))
        ajenas = [s for s in sesiones if s not in ETAPA_PUERTA[puerta]]
        if ajenas:
            raise Fallo("--reciclar lleva %s en la puerta %d (no %s)." % (" o ".join(ETAPA_PUERTA[puerta]), puerta,
                                                                          y_lista(ajenas)))
        if args.elegir:
            direccion = args.elegir.strip().lower()
    if tomada == "elegir":
        problemas = problemas_eleccion(carpeta, direccion or "")
        if problemas:
            raise Fallo("No se puede elegir: %s." % "; ".join(problemas))
    contra = not args.juez and (tomada != juicio["veredicto"] or set(sesiones) != set(juicio.get("sesiones") or [])
                                or (tomada == "elegir" and direccion != juicio.get("direccion")))
    if contra and len(motivo) < 10:
        raise Fallo("El juez dice %s. Para decidir distinto, agrega --motivo \"<por qué>\" (al menos 10 caracteres)." %
                    texto_juicio(juicio).lower())
    decision = {"puerta": puerta, "fecha": ahora(), "vigente": True, "decision": tomada,
                "por": "juez" if args.juez else "dueño", "contra_juez": contra,
                "juicio": {k: juicio.get(k) for k in ("fecha", "veredicto", "direccion", "sesiones", "texto")},
                "version": VERSION}
    if direccion and tomada == "elegir":
        decision["direccion"] = direccion
    if motivo:
        decision["motivo_decision"] = motivo
    if tomada == "pausar":
        decision["motivo"] = motivo or juicio["texto"]
    for previa in datos["decisiones"]:
        if previa["puerta"] == puerta:
            previa["vigente"] = False
    datos["decisiones"].append(decision)
    reabiertas = []
    if tomada == "reciclar":
        # Se aplica al reabrir las sesiones: al cerrarlas otra vez, la puerta espera un juicio nuevo
        decision.update(sesiones=sesiones, resolver=juicio["texto"], vigente=False,
                        hechas_antes=[t["id"] for t in datos["tareas"].values() if t.get("hecha")])
        reabiertas = reabrir_sesiones(datos, sesiones)
    siguiente = actualizar(carpeta, datos)
    if tomada == "elegir":
        try:
            escribir_tablero(carpeta, datos)
        except Fallo:
            pass
    print("✔ Puerta %d · %s: %s%s (decide %s%s)" % (
        puerta, PUERTAS[puerta], tomada, " " + (direccion or ", ".join(sesiones)) if direccion or sesiones else "",
        quien_decide(decision), ", contra el juez" if contra else ""))
    if reabiertas:
        print("· Se reabren: %s" % ", ".join(reabiertas))
    escribir_reporte(carpeta, datos)
    pie(datos, siguiente, avanza=True)


def cmd_reabrir(args):
    proyecto, carpeta, datos = abrir(args)
    sesion = args.sesion
    if sesion not in ("1", "2", "3", "5"):
        raise Fallo("Se reabren las sesiones 1, 2, 3 y 5 (la 0 se corrige con `brief --<campo> \"…\" --motivo "
                    "\"…\"`; la 4, con `tarea`).")
    if not cerrada(datos, sesion):
        raise Fallo("La sesión %s no está cerrada: corrígela en su propio paso." % sesion)
    motivo = (args.motivo or "").strip()
    if len(motivo) < 15:
        raise Fallo("--motivo lleva qué está mal y dónde (15 caracteres o más), por ejemplo «color.text.muted en el "
                    "tema oscuro apunta a palette.light.texto-suave».")
    sesion_d = datos["sesiones"][sesion]
    sesion_d.pop("cerrada", None)
    if sesion in CON_REVISOR:
        sesion_d["correccion"] = ahora()
        revision = sesion_d.setdefault("revision", {})
        revision.setdefault("rondas", []).append({"fecha": ahora(), "resultado": "reabierta",
                                                  "observaciones": motivo})
        revision["estado"] = "devuelta"
    else:
        sesion_d["motivo_reapertura"] = motivo
        sesion_d["reaperturas"] = int(sesion_d.get("reaperturas") or 0) + 1
    marcar_reapertura(datos, sesion)
    invalidar_juicios(datos, sesion)
    siguiente = actualizar(carpeta, datos)
    print("✔ Sesión %s · %s reabierta para corregir: %s" % (sesion, SESIONES[sesion]["nombre"], motivo))
    pie(datos, siguiente, avanza=True)


# ---------------------------------------------------------------------------------------------------------------
# Comandos del flujo: tareas, auditoría, heurísticas y hallazgos

def validar_pantalla(datos, pantalla, requerida=False, extra=()):
    if not pantalla:
        if requerida:
            raise Fallo("Falta --pantalla (%s)." % (", ".join(pantallas_brief(datos)) or "la del brief"))
        return None
    valor = slug(pantalla)
    validas = pantallas_brief(datos)
    if validas and valor not in validas and valor not in extra:
        raise Fallo("La pantalla «%s» no está en el brief (%s)%s." % (pantalla, ", ".join(validas + list(extra)),
                                                                     "; para sumarla: `brief --pantallas …`"))
    return valor


def rutas_relativas(texto, proyecto=None):
    """Las rutas de --archivos, relativas a la raíz del proyecto; una absoluta dentro del proyecto se convierte."""
    archivos = []
    for archivo in lista(texto):
        absoluta_ = Path(os.path.expanduser(archivo))
        if proyecto and absoluta_.is_absolute():
            try:
                archivo = absoluta_.resolve().relative_to(Path(proyecto).resolve()).as_posix()
            except ValueError:
                pass
        if archivo.startswith(("/", "~")) or re.match(r"^[A-Za-z]:\\", archivo) or ".." in Path(archivo).parts:
            raise Fallo("--archivos lleva rutas relativas a la raíz del proyecto (no «%s»)." % archivo)
        archivos.append(archivo)
    return archivos


def buscar_tarea(datos, ident):
    tarea = datos["tareas"].get((ident or "").upper())
    if not tarea:
        raise Fallo("No existe la tarea %s (`listar tareas`)." % ident)
    return tarea


CARPETA_DE_SESION = (("1", DIR_DIRECCIONES), ("2", DIR_TOKENS), ("3", DIR_PANTALLAS), ("3", DIR_COMPONENTES))
NO_SON_ENTREGABLES = (TABLERO, DIR_GENERADOS)  # los genera el script (el tablero, la traducción de los tokens)


def cambios_en_el_diseno(carpeta, datos):
    """Los entregables de las sesiones 1, 2 y 3 que cambiaron después de cerrar su sesión: [(sesión, ruta relativa)].
    Lo que cambia tokens, componentes o pantallas va por `reabrir`, no por una tarea."""
    carpeta = Path(carpeta)
    cambios = []
    for sesion, directorio in CARPETA_DE_SESION:
        cerrada_ts = sesion_datos(datos, sesion).get("cerrada_ts")
        if not cerrada_ts or not (carpeta / directorio).is_dir():
            continue
        for ruta in sorted((carpeta / directorio).rglob("*")):
            relativa_ = relativa(ruta, carpeta).replace(os.sep, "/")
            if not ruta.is_file() or any(relativa_ == n or relativa_.startswith(n + "/") or ruta.name == n
                                         for n in NO_SON_ENTREGABLES):
                continue
            if ruta.stat().st_mtime > cerrada_ts + 0.5:
                cambios.append((sesion, relativa_))
    return cambios


def archivos_sin_cambios(proyecto, tarea, archivos):
    """Los archivos de `--archivos` que no cambiaron desde que se creó la tarea (o que no existen)."""
    desde = tarea.get("creada_ts")
    if not desde:
        return []
    quietos = []
    for archivo in archivos:
        ruta = Path(proyecto) / archivo
        if ruta.is_file() and ruta.stat().st_mtime <= desde:
            quietos.append(archivo)
    return quietos


def cmd_tarea(args):
    proyecto, carpeta, datos = abrir(args)
    acciones = [bool(args.hecha), bool(args.no_aplicada), bool(args.id)]
    if sum(acciones) > 1:
        raise Fallo("Una cosa por vez: crear (--texto), corregir (--id), --hecha o --no-aplicada.")
    nota = (args.nota or "").strip()
    if args.hecha:
        tarea = buscar_tarea(datos, args.hecha)
        if tarea.get("hecha"):
            raise Fallo("%s ya está hecha (el %s)." % (tarea["id"], tarea["hecha"]["fecha"][:10]))
        if len(nota) < 10:
            raise Fallo("--hecha lleva --nota con lo que cambió (10 caracteres o más).")
        archivos = rutas_relativas(args.archivos, proyecto) if args.archivos else list(tarea.get("archivos") or [])
        resultado = escanear_codigo(proyecto, carpeta, archivos or None)
        quietos = archivos_sin_cambios(proyecto, tarea, archivos)
        cambios = cambios_en_el_diseno(carpeta, datos)
        avisos = list(datos.get("avisos") or [])  # el primero que lo vio queda: el mismo cambio no se repite
        vistos = set((a["sesion"], a["archivo"]) for a in avisos)
        for sesion, relativa_ in [c for c in cambios if c not in vistos]:
            avisos.append({"sesion": sesion, "archivo": relativa_, "tarea": tarea["id"], "fecha": ahora(),
                           "comando": comando_aviso(sesion)})
        datos["avisos"] = avisos
        tarea["hecha"] = {"fecha": ahora(), "nota": nota, "archivos": archivos, "verificacion": {
            "archivos": resultado["archivos"], "colores": resultado["total_colores"],
            "referencias": resultado["referencias"], "faltan": [str(f) for f in resultado["faltan"]],
            "muestra": resultado["colores"][:10]}}
        tarea.pop("no_aplicada", None)
        if archivos:
            tarea["archivos"] = archivos
        siguiente = actualizar(carpeta, datos)
        imprimir_escaneo(resultado, borrados=True)
        for archivo in quietos:
            print("⚠ %s no cambió desde que se creó %s: ¿es el archivo que tocaste?" % (archivo, tarea["id"]))
        for sesion, relativa_ in cambios:
            print("⚠ %s cambió después de cerrar la sesión %s: la implementación no edita la carpeta del diseño. "
                  "Queda registrado: lo ve la auditoría y decide el juez (reciclar la %s)." % (relativa_, sesion,
                                                                                            sesion))
        if resultado["total_colores"]:
            print("⚠ %s hecha y revisada con el escaneo: %s fuera de la traducción de los tokens; corrígelos o explica "
                  "por qué quedan (por ejemplo, el color de un logotipo) con `%s`; un recurso de contenido (una imagen "
                  "de ejemplo) se saca del escaneo con `%s`." % (tarea["id"], plural(
                      resultado["total_colores"], "color fijo", "colores fijos"),
                      corta("tarea --id %s --nota \"<por qué quedan>\"" % tarea["id"]),
                      corta("auditar --excluir <ruta o patrón> --motivo \"<qué es>\"")))
        else:
            print("✔ %s hecha y revisada con el escaneo: sin colores fijos en %s (%s)." % (
                tarea["id"], "sus archivos" if archivos else "el proyecto", plural(
                    resultado["referencias"], "referencia a tokens", "referencias a tokens")))
        pie(datos, siguiente, avanza=True)
        return
    if args.no_aplicada:
        tarea = buscar_tarea(datos, args.no_aplicada)
        if tarea.get("hecha"):
            raise Fallo("%s ya está hecha." % tarea["id"])
        if len(nota) < 10:
            raise Fallo("--no-aplicada lleva --nota con el motivo (10 caracteres o más).")
        tarea["no_aplicada"] = {"fecha": ahora(), "nota": nota}
        siguiente = actualizar(carpeta, datos)
        print("✔ %s queda sin aplicar: %s (el orquestador no la vuelve a mandar; la ve la auditoría)." % (
            tarea["id"], nota))
        pie(datos, siguiente, avanza=True)
        return
    if args.id:
        tarea = buscar_tarea(datos, args.id)
        cambios = []
        if args.texto is not None:
            if len(args.texto.strip()) < 15:
                raise Fallo("--texto lleva la tarea completa (15 caracteres o más): hb-implement no lee este chat.")
            tarea.setdefault("historial", []).append({"campo": "texto", "antes": tarea["texto"], "fecha": ahora()})
            tarea["texto"] = args.texto.strip()
            cambios.append("texto")
        if args.pantalla is not None:
            tarea["pantalla"] = validar_pantalla(datos, args.pantalla)
            cambios.append("pantalla")
        if args.archivos is not None:
            tarea["archivos"] = rutas_relativas(args.archivos, proyecto)
            cambios.append("archivos")
        if args.nota is not None:  # después de --hecha: por qué quedan los colores fijos (se suma a la nota)
            if not tarea.get("hecha"):
                raise Fallo("--id con --nota completa la nota de una tarea hecha; %s no lo está." % tarea["id"])
            if len(nota) < 10:
                raise Fallo("--nota lleva la explicación (10 caracteres o más).")
            tarea.setdefault("historial", []).append({"campo": "nota", "antes": tarea["hecha"]["nota"],
                                                      "fecha": ahora()})
            tarea["hecha"]["nota"] = "%s · %s" % (tarea["hecha"]["nota"], nota)
            cambios.append("nota de lo hecho")
        if args.urgencia is not None:
            tarea["urgencia"] = args.urgencia
            cambios.append("urgencia")
        if args.duenio:
            tarea["duenio"] = True
            cambios.append("para el dueño")
        if not cambios:
            raise Fallo("Con --id, lleva lo que cambia: --texto, --pantalla, --archivos, --urgencia, --duenio o --nota "
                        "(si ya está hecha).")
        actualizar(carpeta, datos)
        print("✔ %s · %s" % (tarea["id"], ", ".join(cambios)))
        return
    texto = (args.texto or "").strip()
    if len(texto) < 15:
        raise Fallo("Una tarea lleva --texto completo (15 caracteres o más): qué hacer, la especificación que nombra "
                    "(screens/…, components/…) y sus criterios; hb-implement no lee este chat.")
    tarea = crear_tarea(datos, texto, validar_pantalla(datos, args.pantalla),
                        rutas_relativas(args.archivos, proyecto) if args.archivos else [], args.urgencia or "media",
                        duenio=args.duenio)
    actualizar(carpeta, datos)
    print("✔ %s · %s · %s%s: %s" % (tarea["id"], tarea.get("pantalla") or "general", tarea["urgencia"],
                                    " · para el dueño (no va a hb-implement ni bloquea)" if args.duenio else "",
                                    tarea["texto"]))


FIRMAS_IMAGEN = ((b"\x89PNG\r\n\x1a\n", (".png",)), (b"\xff\xd8\xff", (".jpg", ".jpeg")), (b"RIFF", (".webp",)))


def ubicar_archivo(texto, carpeta, proyecto):
    ruta = Path(os.path.expanduser(texto))
    candidatas = [ruta] if ruta.is_absolute() else [Path(carpeta) / ruta, Path.cwd() / ruta, Path(proyecto) / ruta]
    return next((c for c in candidatas if c.is_file()), None)


def registrar_captura(args, proyecto, carpeta, datos):
    pantalla = validar_pantalla(datos, args.pantalla, requerida=True)
    unidad = unidad_ancho(datos)
    if not args.ancho or not ANCHO_MINIMO <= args.ancho <= ANCHO_MAXIMO:
        raise Fallo("--captura lleva --ancho en %s, de %d a %d (%s)." % (
            unidad, ANCHO_MINIMO, ANCHO_MAXIMO, "por ejemplo 360 el celular, 600 o 840 la tablet o el plegable"
            if unidad == "dp" else "375 el celular, 1280 la tablet o el escritorio; 320 para la reflow"))
    if args.tema not in TEMAS_AUDITORIA:
        raise Fallo("--captura lleva --tema claro u oscuro.")
    caso = slug(args.caso) if args.caso else None
    if args.caso and not caso:
        raise Fallo("--caso lleva un nombre corto, por ejemplo foco, texto-200 o cargando.")
    ruta = ubicar_archivo(args.captura, carpeta, proyecto)
    if not ruta:
        raise Fallo("No existe la captura %s: guárdala primero (en %s/) y regístrala después." % (
            args.captura, Path(carpeta) / DIR_CAPTURAS))
    with open(str(ruta), "rb") as archivo:
        cabecera = archivo.read(12)
    tipo = next((ext for firma, ext in FIRMAS_IMAGEN if cabecera.startswith(firma)), None)
    if not tipo:
        raise Fallo("%s no es una imagen PNG, JPEG o WebP." % ruta.name)
    destino_dir = (Path(carpeta) / DIR_CAPTURAS).resolve()
    copiada = destino_dir not in ruta.resolve().parents
    destino = ruta
    if copiada:
        extension = ruta.suffix.lower() if ruta.suffix.lower() in tipo else tipo[0]
        destino = destino_dir / ("%s-%d-%s%s%s" % (pantalla, args.ancho, args.tema, "-" + caso if caso else "",
                                                   extension))
        destino_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(str(ruta), str(destino))
    archivo_rel = relativa(destino.resolve(), Path(carpeta).resolve()).replace(os.sep, "/")
    auditoria = auditoria_de(datos)
    auditoria["capturas"] = [c for c in auditoria["capturas"] if (
        c["pantalla"], c["ancho"], c["tema"], c.get("caso")) != (pantalla, args.ancho, args.tema, caso)]
    captura = {"pantalla": pantalla, "ancho": args.ancho, "tema": args.tema, "archivo": archivo_rel, "fecha": ahora()}
    if caso:  # de apoyo (foco, texto al 200 %, un estado): no cuenta como una de las capturas exigidas
        captura["caso"] = caso
    auditoria["capturas"].append(captura)
    actualizar(carpeta, datos)
    print("✔ Captura: %s · %d %s · %s%s → %s%s" % (pantalla, args.ancho, unidad, args.tema, " · " + caso if caso
                                                   else "", archivo_rel, " (copiada)" if copiada else ""))


def unidad_ancho(datos):
    """dp en una app nativa (las plataformas del brief o las detectadas no tienen web), px en la web."""
    plataformas = datos["brief"].get("plataformas") or (datos.get("deteccion") or {}).get("plataformas") or []
    return "dp" if es_nativa(plataformas) else "px"


def anchos_faltantes(datos, hechas):
    """Los anchos que faltan de una pantalla y tema. En la web, 375 y 1280 px; en una app nativa, uno de celular
    (menos de 600 dp) y uno de ventana grande (600 dp o más), al ancho que diga la especificación."""
    if unidad_ancho(datos) == "px":
        return ["%d px" % a for a in ANCHOS if a not in hechas]
    faltan = []
    if not any(a < ANCHO_GRANDE for a in hechas):
        faltan.append("celular (menos de %d dp)" % ANCHO_GRANDE)
    if not any(a >= ANCHO_GRANDE for a in hechas):
        faltan.append("ventana grande (%d dp o más)" % ANCHO_GRANDE)
    return faltan


def registrar_contraste(args, datos, carpeta):
    partes = lista(args.contraste)
    if len(partes) != 2:
        raise Fallo("--contraste va como \"<frente>,<fondo>\", por ejemplo \"#4f5449,#ffffff\".")
    pantalla = validar_pantalla(datos, args.pantalla, requerida=True)
    if args.tema not in TEMAS_AUDITORIA:
        raise Fallo("--contraste lleva --tema claro u oscuro.")
    donde = (args.donde or "").strip()
    if len(donde) < 3:
        raise Fallo("--contraste lleva --donde: qué elemento de la pantalla se midió.")
    minimo = args.minimo if args.minimo is not None else minimo_texto(datos)
    if not 1 <= minimo <= 21:
        raise Fallo("--minimo va de 1 a 21 (4.5 para el texto, 3 para el texto grande y lo no textual).")
    relacion = relacion_contraste(partes[0], partes[1])
    auditoria = auditoria_de(datos)
    anterior = next((c for c in auditoria["contrastes"] if (c["pantalla"], c["tema"], c["donde"]) == (
        pantalla, args.tema, donde)), None)
    mismo_par = [c for c in auditoria["contrastes"] if c is not anterior and (c["pantalla"], c["tema"]) == (
        pantalla, args.tema) and (c["fg"].lower(), c["bg"].lower()) == (partes[0].lower(), partes[1].lower())]
    auditoria["contrastes"] = [c for c in auditoria["contrastes"] if c is not anterior]
    medido = {"id": anterior["id"] if anterior else "C-%d" % (max(
                  [numero_id(c["id"]) for c in auditoria["contrastes"] + auditoria.get("contrastes_quitados", [])]
                  or [0]) + 1),
              "pantalla": pantalla, "tema": args.tema, "donde": donde, "fg": partes[0], "bg": partes[1],
              "relacion": relacion, "minimo": minimo, "pasa": relacion >= minimo, "fecha": ahora()}
    auditoria["contrastes"].append(medido)
    actualizar(carpeta, datos)
    print("%s Contraste %s:1 (%s sobre %s) · %s · %s · %s · %s · mínimo %s: %s" % (
        "✔" if medido["pasa"] else "✖", cifra(relacion), partes[0], partes[1], medido["id"], pantalla, args.tema,
        donde, num(minimo),
        "pasa" if medido["pasa"] else "no pasa (regístralo como hallazgo: bloquea seguir en la puerta 2)"))
    for otro in mismo_par:
        print("⚠ Duplicaría %s (el mismo par en %s · %s, «%s»): si es el mismo lugar, deja uno con `%s` o corrige el "
              "otro con `%s`." % (otro["id"], pantalla, args.tema, otro["donde"], corta(
                  "auditar --contraste-id %s --quitar" % otro["id"]), corta(
                  "auditar --contraste-id %s --donde \"…\"" % otro["id"])))


def corregir_contraste(args, datos, carpeta):
    """`--contraste-id C-…` (o el par "<frente>,<fondo>", que debe señalar una sola medida): la corrige con
    --contraste, --donde o --minimo, o la quita con --quitar."""
    auditoria = auditoria_de(datos)
    selector = args.contraste_id.strip()
    if re.match(r"^[Cc]-\d+$", selector):
        elegidas = [c for c in auditoria["contrastes"] if c["id"] == selector.upper()]
    else:
        par = [p.lower() for p in lista(selector)]
        if len(par) != 2:
            raise Fallo("--contraste-id lleva el id (C-…, en `listar auditoria`) o el par \"<frente>,<fondo>\".")
        elegidas = [c for c in auditoria["contrastes"] if [c["fg"].lower(), c["bg"].lower()] == par and (
            not args.pantalla or c["pantalla"] == args.pantalla) and (not args.tema or c["tema"] == args.tema)]
    if len(elegidas) != 1:
        raise Fallo("%s: %s." % (selector, "no hay ninguna medida (`listar auditoria`)" if not elegidas else
                                 "señala %s; usa el id" % y_lista(c["id"] for c in elegidas)))
    medida = elegidas[0]
    if args.quitar:
        motivo = (args.motivo or "").strip()
        if len(motivo) < 10:
            raise Fallo("--quitar lleva --motivo (10 caracteres o más): por qué sobra la medida.")
        auditoria["contrastes"].remove(medida)
        auditoria.setdefault("contrastes_quitados", []).append(dict(medida, quitado={"fecha": ahora(),
                                                                                       "motivo": motivo}))
        actualizar(carpeta, datos)
        print("✔ %s quitado (%s · %s · %s): %s" % (medida["id"], medida["pantalla"], medida["tema"], medida["donde"],
                                                   motivo))
        return
    cambios = []
    if args.contraste:
        partes = lista(args.contraste)
        if len(partes) != 2:
            raise Fallo("--contraste va como \"<frente>,<fondo>\", por ejemplo \"#4f5449,#ffffff\".")
        medida["fg"], medida["bg"] = partes
        cambios.append("colores")
    if args.donde is not None:
        if len(args.donde.strip()) < 3:
            raise Fallo("--donde lleva qué elemento de la pantalla se midió.")
        medida["donde"] = args.donde.strip()
        cambios.append("dónde")
    if args.minimo is not None:
        if not 1 <= args.minimo <= 21:
            raise Fallo("--minimo va de 1 a 21 (4.5 para el texto, 3 para el texto grande y lo no textual).")
        medida["minimo"] = args.minimo
        cambios.append("mínimo")
    if not cambios:
        raise Fallo("--contraste-id lleva lo que cambia (--contraste, --donde o --minimo) o --quitar --motivo \"…\".")
    medida["relacion"] = relacion_contraste(medida["fg"], medida["bg"])
    medida["pasa"] = medida["relacion"] >= medida["minimo"]
    medida["fecha"] = ahora()
    actualizar(carpeta, datos)
    print("%s %s corregido (%s): %s:1 · %s · %s · %s · mínimo %s" % (
        "✔" if medida["pasa"] else "✖", medida["id"], ", ".join(cambios), cifra(medida["relacion"]),
        medida["pantalla"], medida["tema"], medida["donde"], num(medida["minimo"])))


def registrar_exclusion(args, proyecto, carpeta, datos):
    """`auditar --excluir <ruta o patrón> --motivo "…"`: un recurso de contenido (imágenes de ejemplo) sale del
    escaneo. El escaneo lo imprime cada vez con su motivo, así que nada se omite en silencio."""
    patron = args.excluir.strip().replace(os.sep, "/")
    motivo = (args.motivo or "").strip()
    if len(motivo) < 10:
        raise Fallo("--excluir lleva --motivo (10 caracteres o más): qué es y por qué no es UI de la app.")
    if not patron or patron.startswith(("/", "~")) or ".." in patron.split("/") or patron.strip("*/") == "":
        raise Fallo("--excluir lleva una ruta o un patrón relativo al proyecto, por ejemplo "
                    "\"app/src/main/res/drawable/foto_*.xml\" (no «%s»)." % args.excluir)
    exclusiones = [e for e in datos.get("exclusiones") or [] if e["patron"] != patron]
    exclusiones.append({"patron": patron, "motivo": motivo, "fecha": ahora()})
    datos["exclusiones"] = exclusiones
    actualizar(carpeta, datos)
    print("✔ Fuera del escaneo: %s · %s (`auditar --codigo` y `tarea --hecha` lo imprimen con su motivo)." % (
        patron, motivo))


def registrar_medidas(args, datos, carpeta):
    if args.origen not in ORIGENES_MEDIDA:
        raise Fallo("--medida lleva --origen %s." % ", ".join(ORIGENES_MEDIDA))
    pantalla = validar_pantalla(datos, args.pantalla, requerida=bool(pantallas_brief(datos)), extra=("todas",))
    auditoria = auditoria_de(datos)
    textos = []
    for texto in args.medida:
        clave, _, valor = texto.partition("=")
        clave = clave.strip().lower()
        if clave not in METRICAS:
            raise Fallo("--medida lleva %s=<valor> (no «%s»)." % ("|".join(METRICAS), clave))
        medida = {"pantalla": pantalla, "metrica": clave, "valor": leer_valor_metrica(clave, valor),
                  "origen": args.origen, "fecha": ahora()}
        auditoria["medidas"] = [m for m in auditoria["medidas"] if (m.get("pantalla"), m["metrica"], m["origen"]) != (
            pantalla, clave, args.origen)]
        auditoria["medidas"].append(medida)
        estado = estado_medida(datos, medida)
        limite = presupuesto_de(datos).get(clave)
        textos.append("%s %s%s" % (METRICAS[clave][0], texto_valor(clave, medida["valor"]), "" if limite is None else
                                   " (≤ %s %s)" % (texto_valor(clave, limite), "✔" if estado == "cumple" else "✖")))
    actualizar(carpeta, datos)
    print("✔ Medidas · %s · %s: %s" % (pantalla or "—", args.origen, ", ".join(textos)))


def cmd_auditar(args):
    acciones = [bool(args.codigo), bool(args.captura), bool(args.contraste or args.contraste_id), bool(args.medida),
                bool(args.sin_herramienta), bool(args.excluir)]
    if sum(acciones) != 1:
        raise Fallo("Indica una sola cosa que auditar: --captura, --contraste (o --contraste-id), --medida, "
                    "--sin-herramienta, --excluir o --codigo (escanea los colores fijos y las referencias a tokens).")
    if args.codigo:
        proyecto, carpeta = resolver(args)
        solo = rutas_relativas(args.archivos, proyecto) if args.archivos else []
        resultado = escanear_codigo(proyecto, carpeta, solo or None)
        imprimir_escaneo(resultado)
        if (carpeta / REGISTRO).is_file():
            datos = cargar(carpeta)
            registro = {
                "fecha": ahora(), "archivos": resultado["archivos"], "total_colores": resultado["total_colores"],
                "referencias": resultado["referencias"], "colores": resultado["colores"][:MAX_LINEAS_ESCANEO],
                "solo": solo, "faltan": [str(f) for f in resultado["faltan"]], "alcance": resultado["alcance"],
                "excluidos": resultado["excluidos"][:MAX_LINEAS_ESCANEO]}
            # Una corrida con --archivos no pisa la de todo el proyecto: va aparte (`codigo_parcial`)
            auditoria_de(datos)["codigo_parcial" if solo else "codigo"] = registro
            actualizar(carpeta, datos)
            print("· Registrado para la auditoría%s." % (" como escaneo parcial (el de todo el proyecto queda)"
                                                         if solo else ""))
        return
    proyecto, carpeta, datos = abrir(args)
    if args.excluir:
        registrar_exclusion(args, proyecto, carpeta, datos)
    elif args.captura:
        registrar_captura(args, proyecto, carpeta, datos)
    elif args.contraste_id:
        corregir_contraste(args, datos, carpeta)
    elif args.contraste:
        registrar_contraste(args, datos, carpeta)
    elif args.medida:
        registrar_medidas(args, datos, carpeta)
    else:
        motivo = (args.motivo or "").strip()
        if len(motivo) < 10:
            raise Fallo("--sin-herramienta lleva --motivo (10 caracteres o más): por qué no está.")
        auditoria_de(datos)["sin_herramienta"][args.sin_herramienta] = {"motivo": motivo, "fecha": ahora()}
        actualizar(carpeta, datos)
        print("✔ Sin %s: %s · se pierde: %s; sin dato nunca cuenta en contra." % (
            args.sin_herramienta, motivo, PIERDE[args.sin_herramienta].lower()))


def cmd_heuristica(args):
    proyecto, carpeta, datos = abrir(args)
    ident = (args.n or "").strip().upper()
    if ident not in HEURISTICAS:
        raise Fallo("--n va de N1 a N10.")
    nota = (args.nota or "").strip()
    if args.estado == "no-aplica" and len(nota) < 10:
        raise Fallo("--estado no-aplica lleva --nota con por qué no aplica a este producto (10 caracteres o más).")
    if len(nota) < 5:
        raise Fallo("--nota lleva lo que viste (5 caracteres o más).")
    datos["heuristicas"][ident] = {"estado": args.estado, "nota": nota, "fecha": ahora()}
    actualizar(carpeta, datos)
    print("✔ %s · %s: %s" % (ident, HEURISTICAS[ident], args.estado))


def cmd_hallazgo(args):
    proyecto, carpeta, datos = abrir(args)
    if args.id:
        hallazgo = datos["hallazgos"].get(args.id.upper())
        if not hallazgo:
            raise Fallo("No existe el hallazgo %s (`listar hallazgos`)." % args.id)
        cambios = []
        if args.resuelto is not None:
            if len(args.resuelto.strip()) < 10:
                raise Fallo("--resuelto lleva cómo se resolvió (10 caracteres o más).")
            hallazgo["resuelto"] = {"fecha": ahora(), "como": args.resuelto.strip()}
            cambios.append("resuelto")
        if args.para_duenio is not None:
            if len(args.para_duenio.strip()) < 10:
                raise Fallo("--para-duenio lleva por qué la corrección es una decisión del dueño (10 caracteres o "
                            "más).")
            hallazgo["para_duenio"] = {"fecha": ahora(), "motivo": args.para_duenio.strip()}
            cambios.append("para el dueño (fuera de los abiertos)")
        if args.sesion_afectada == "no":  # pasa de la especificación al código: lleva su heurística
            if not hallazgo.get("heuristica") and not args.heuristica:
                raise Fallo("Sin sesión afectada, el hallazgo lleva --heuristica N1 a N10.")
            hallazgo.pop("sesion_afectada", None)
            cambios.append("sin sesión afectada (del código)")
        elif args.sesion_afectada is not None:
            hallazgo["sesion_afectada"] = args.sesion_afectada
            cambios.append("sesión afectada %s" % args.sesion_afectada)
        for clave in ("texto", "correccion"):
            if getattr(args, clave) is not None:
                hallazgo[clave] = getattr(args, clave).strip()
                cambios.append(clave)
        if args.severidad is not None:
            hallazgo["severidad"] = args.severidad
            cambios.append("severidad")
        if args.pantalla is not None:
            hallazgo["pantalla"] = validar_pantalla(datos, args.pantalla, extra=("todas",))
            cambios.append("pantalla")
        if args.heuristica is not None:
            if args.heuristica.upper() not in HEURISTICAS:
                raise Fallo("--heuristica va de N1 a N10.")
            hallazgo["heuristica"] = args.heuristica.upper()
            cambios.append("heurística")
        if not cambios:
            raise Fallo("Con --id, lleva --resuelto \"<cómo>\", --para-duenio \"<motivo>\" o lo que cambia (--texto, "
                        "--severidad, --correccion…).")
        actualizar(carpeta, datos)
        print("✔ %s · %s" % (hallazgo["id"], ", ".join(cambios)))
        return
    if args.para_duenio is not None:
        raise Fallo("--para-duenio va con --id A-… (un hallazgo ya registrado).")
    heuristica = (args.heuristica or "").upper()
    if heuristica and heuristica not in HEURISTICAS:
        raise Fallo("--heuristica va de N1 a N10.")
    if args.sesion_afectada == "no":
        args.sesion_afectada = None
    if not heuristica and not args.sesion_afectada:
        raise Fallo("Un hallazgo lleva --heuristica N1 a N10 o, si es de la especificación (tokens, componentes o "
                    "pantallas), --sesion-afectada 2|3.")
    if args.severidad is None:
        raise Fallo("Un hallazgo lleva --severidad 0 a 4 (escala de Nielsen).")
    texto, correccion = (args.texto or "").strip(), (args.correccion or "").strip()
    if len(texto) < 10:
        raise Fallo("Un hallazgo lleva --texto con el problema (10 caracteres o más).")
    if args.severidad >= 1 and len(correccion) < 10:
        raise Fallo("Un hallazgo de severidad 1 o más lleva --correccion (10 caracteres o más).")
    ident = siguiente_id(datos["hallazgos"], "A")
    datos["hallazgos"][ident] = {"id": ident, "heuristica": heuristica or None, "severidad": args.severidad,
                                 "pantalla": validar_pantalla(datos, args.pantalla, requerida=True, extra=("todas",)),
                                 "texto": texto, "correccion": correccion, "fecha": ahora()}
    if args.sesion_afectada:
        datos["hallazgos"][ident]["sesion_afectada"] = args.sesion_afectada
    actualizar(carpeta, datos)
    print("✔ %s · %s · severidad %d (%s) · %s: %s%s" % (
        ident, heuristica or "especificación", args.severidad, SEVERIDADES[args.severidad],
        datos["hallazgos"][ident]["pantalla"], texto, " · afecta a la sesión %s: decide el juez (reciclar la %s)" % (
            args.sesion_afectada, args.sesion_afectada) if args.sesion_afectada else ""))


# ---------------------------------------------------------------------------------------------------------------
# Comandos de lectura: listar, siguiente, estado y reporte

TEMA_DE_AUDITORIA = {"claro": "light", "oscuro": "dark"}


def valor_plano(info):
    """El valor resuelto de un token en una línea: el color en hex, la dimensión con su unidad."""
    try:
        if info["tipo"] == "color":
            return a_hex(color_rgba(info["valor"]))
        return css_valor(info["tipo"], info["valor"])
    except Exception:  # un tipo raro no rompe la lista: se muestra como JSON
        return json.dumps(info["valor"], ensure_ascii=False)


def lista_plana(resueltos):
    return OrderedDict((ruta, valor_plano(resueltos[ruta])) for ruta in sorted(resueltos))


def imprimir_json(valor):
    print(json.dumps(valor, ensure_ascii=False))


def rondas_vigentes(datos, sesion):
    """Las rondas del revisor que el juez necesita: en una revisión aprobada, solo sus notas (las devoluciones ya se
    corrigieron); en una observada, las devoluciones (siguen abiertas)."""
    revision = sesion_datos(datos, sesion).get("revision") or {}
    rondas = revision.get("rondas") or []
    if revision.get("estado") == "observada":
        return [r for r in rondas if r["resultado"] == "devuelta"]
    return [r for r in rondas[-1:] if r["resultado"] == "aprobada" and r.get("observaciones")]


def contexto_juez(carpeta, datos, puerta):
    """Todo lo que el juez necesita de una vez, como datos (lo imprime `listar juez`)."""
    contexto = OrderedDict()
    contexto["puerta"] = {"numero": puerta, "nombre": PUERTAS[puerta], "pregunta": PREGUNTA_PUERTA[puerta],
                          "veredictos": list(VEREDICTOS[puerta]),
                          "rubrica": [{"id": c, "texto": texto_criterio(c)} for c in claves_rubrica(puerta)]}
    contexto["brief"] = {c: texto_campo(c, datos["brief"].get(c)) for c in CAMPOS_BRIEF}
    contexto["cambios_brief"] = datos.get("cambios_brief") or []
    contexto["supuestos"] = datos.get("supuestos") or []
    contexto["juicios_anteriores"] = [j for j in datos["juicios"] if j["puerta"] == puerta]
    contexto["decisiones_anteriores"] = [d for d in datos["decisiones"] if d["puerta"] == puerta]
    contexto["revisiones"] = {s: {"estado": estado_revision(datos, s), "rondas": rondas_vigentes(datos, s)}
                              for s in CON_REVISOR if puerta == 2}
    contexto["fuentes"] = [datos["fuentes"][i] for i in sorted(datos["fuentes"], key=numero_id)]
    if puerta == 1:
        revision = revisar_direcciones(carpeta)
        contexto["direcciones"] = [{"id": i, "nombre": (e.get("datos") or {}).get("nombre"),
                                    "errores": e["errores"], "avisos": e["avisos"], "pasa_aa": e["pasa_aa"],
                                    "pares": {t: [{"par": "%s/%s" % (p["texto"], p["fondo"]),
                                                   "contraste": cifra(p["relacion"]), "minimo": p["minimo"],
                                                   "pasa": p["pasa"]} for p in pares]
                                              for t, pares in e["pares"].items()}}
                                   for i, e in revision["direcciones"].items()]
        contexto["errores_direcciones"] = revision["errores"]
        contexto["archivos"] = [str(Path(carpeta) / DIR_DIRECCIONES / TABLERO),
                                str(Path(carpeta) / DIR_DIRECCIONES / "1-direcciones.md")]
    else:
        auditoria = auditoria_de(datos)
        elegida, _ = direccion_elegida_datos(carpeta, datos)
        errores, avisos, _ = validar_tokens(carpeta, datos)
        contexto["direccion_elegida"] = elegida
        contexto["tokens"] = {"errores": errores, "avisos": avisos}
        contexto["tareas"] = [dict(t) for t in ordenar_tareas(datos["tareas"].values())]
        contexto["capturas"] = auditoria["capturas"]
        contexto["contrastes"] = [dict(c, contraste=cifra(c["relacion"])) for c in auditoria["contrastes"]]
        contexto["heuristicas"] = OrderedDict((n, datos["heuristicas"].get(n)) for n in HEURISTICAS)
        contexto["hallazgos"] = [datos["hallazgos"][i] for i in sorted(datos["hallazgos"], key=numero_id)]
        contexto["presupuesto"] = presupuesto_de(datos) if presupuesto_de(datos) else (
            datos["brief"].get("presupuesto") or {})  # «no aplica» se muestra tal cual
        contexto["medidas"] = [dict(m, estado=estado_medida(datos, m)) for m in auditoria["medidas"]]
        contexto["sin_herramienta"] = auditoria["sin_herramienta"]
        contexto["codigo"] = auditoria.get("codigo")
        contexto["codigo_parcial"] = auditoria.get("codigo_parcial")
        contexto["exclusiones"] = datos.get("exclusiones") or []
        contexto["unidad_ancho"] = unidad_ancho(datos)
        contexto["avisos"] = list(datos.get("avisos") or [])
        contexto["bloquean_seguir"] = {"contrastes_bajo_minimo": len(contrastes_bajo_minimo(datos)),
                                       "hallazgos_graves": [h["id"] for h in hallazgos_graves(datos)],
                                       "medidas_sobre_presupuesto": len(medidas_sobre_presupuesto(datos))}
        contexto["archivos"] = [str(Path(carpeta) / DIR_AUDITORIA / "5-auditoria.md"),
                                str(Path(carpeta) / DIR_CAPTURAS)]
    contexto["observadas"] = observadas(datos, CON_REVISOR) if puerta == 2 else []
    return contexto


def imprimir_contexto_juez(contexto, detalle=False):
    """Un resumen acotado (los textos largos, recortados); `detalle` los imprime completos."""
    p = contexto["puerta"]

    def acotar(texto, largo):
        return str(texto or "") if detalle else recortar(texto, largo)

    print("Puerta %d · %s · rúbrica %s (los criterios están en tu texto)%s" % (
        p["numero"], p["nombre"], ", ".join(c["id"] for c in p["rubrica"]), "" if detalle else
        " · textos recortados: el detalle, con `diseno.py listar juez --puerta %d --detalle`" % p["numero"]))
    print("\nBrief: %s" % " · ".join("%s: %s" % (CAMPOS_BRIEF[c], v) for c, v in contexto["brief"].items()))
    for cambio in contexto["cambios_brief"]:
        print("  cambio %s · %s: %s" % (cambio["fecha"][:10], ", ".join(cambio["campos"]), cambio["motivo"]))
    del_brief = [s for s in contexto["supuestos"] if not s.get("sesion")]
    if del_brief:
        print("Supuestos sin confirmar (sus valores, en el brief): %s" % ", ".join(s["clave"] for s in del_brief))
    for s in contexto["supuestos"]:
        if s.get("sesion"):
            print("Supuesto de la sesión %s: %s = %s (%s)" % (s["sesion"], s["clave"], acotar(s["valor"], 80),
                                                             acotar(s["motivo"], 80)))
    print("\nJuicios anteriores de esta puerta: %s" % ("ninguno" if not contexto["juicios_anteriores"] else ""))
    for j in contexto["juicios_anteriores"]:
        ultimo = j is contexto["juicios_anteriores"][-1]
        print("  %s · %s%s: %s" % (j["fecha"][:16], texto_juicio(j), " (vigente)" if j.get("vigente") else "",
                                   j["texto"] if ultimo else acotar(j["texto"], 200)))
    for d in contexto["decisiones_anteriores"]:
        print("  decisión %s · %s (%s)" % (d["fecha"][:16], d["decision"], quien_decide(d)))
    if contexto["revisiones"]:
        print("\nRevisiones (con sus observaciones):")
        for s, r in contexto["revisiones"].items():
            print("  %s · %s: %s" % (s, SESIONES[s]["nombre"], r["estado"]))
            for ronda in r["rondas"]:
                print("    %s%s" % (ronda["resultado"], ": %s" % acotar(ronda["observaciones"], 600)
                                    if ronda.get("observaciones") else ""))
    print("\nFuentes (una vigencia «vigente al …» cuenta como su fecha; el detalle, con `listar fuentes --ids`):")
    for f in contexto["fuentes"]:
        titulo = f["titulo"] if len(f["titulo"]) <= 48 else f["titulo"][:47] + "…"
        # Una de código se ubica por su archivo y línea, no por su fecha
        print("  %s · %s · %s · %s" % (f["id"], f["tipo"], titulo, f.get("archivo") or "SIN ARCHIVO"
                                       if f["tipo"] == "codigo" else f.get("fecha") or f.get("vigencia") or (
                                           "—" if f["tipo"] == "referencia" else "SIN FECHA")))
    if not contexto["fuentes"]:
        print("  (ninguna)")
    if p["numero"] == 1:
        print("\nDirecciones:")
        for d in contexto["direcciones"]:
            print("  %s · %s · %s" % (d["id"], d["nombre"] or "—", "con errores: %s" % "; ".join(d["errores"])
                                      if d["errores"] else "pasa AA en claro y oscuro" if d["pasa_aa"] else
                                      "NO pasa AA"))
            for tema, pares in d["pares"].items():
                print("    %s: %s" % (tema, ", ".join("%s %s:1%s" % (x["par"], x["contraste"], "" if x["pasa"] else
                                                                     " ✖") for x in pares)))
        for error in contexto["errores_direcciones"]:
            print("  ✖ %s" % error)
    else:
        print("\nDirección elegida: %s · tokens: %s" % (contexto["direccion_elegida"] or "—", "%s" % plural(
            len(contexto["tokens"]["errores"]), "error", "errores") if contexto["tokens"]["errores"] else "válidos"))
        print("\nTareas:")
        for t in contexto["tareas"]:
            print("  %s · %s · %s · %s%s" % (t["id"], t.get("pantalla") or ("integración" if t.get("integracion")
                                                                            else "general"),
                                             acotar(estado_tarea(t), 120), acotar(t["texto"], 100),
                                             " · %s" % linea_verificacion(t) if t.get("hecha") else ""))
        print("\nCapturas (las de apoyo llevan su caso):")
        for c in contexto["capturas"]:
            print("  %s · %d %s · %s%s · %s" % (c["pantalla"], c["ancho"], contexto["unidad_ancho"], c["tema"],
                                               " · " + c["caso"] if c.get("caso") else "", c["archivo"]))
        print("\nContraste medido:")
        for c in contexto["contrastes"]:
            print("  %s %s · %s · %s · %s%s:1 (mínimo %s)" % (
                "✔" if c["pasa"] else "✖", c["pantalla"], c["tema"], acotar(c["donde"], 60), "%s sobre %s: " % (
                    c["fg"], c["bg"]) if detalle or not c["pasa"] else "", c["contraste"], num(c["minimo"])))
        print("\nHeurísticas:")
        for n, h in contexto["heuristicas"].items():
            print("  %s · %s: %s" % (n, HEURISTICAS[n], "%s · %s" % (h["estado"], acotar(h["nota"], 120)) if h else
                                     "sin calificar"))
        print("\nHallazgos:")
        for h in contexto["hallazgos"]:
            print("  %s · %s · severidad %d · %s · %s%s" % (h["id"], etiqueta_hallazgo(h), h["severidad"], h["pantalla"],
                                                           acotar(h["texto"], 120), " · resuelto: %s" % acotar(
                                                               h["resuelto"]["como"], 80)
                                                           if h.get("resuelto") else " · para el dueño: %s" %
                                                           acotar(h["para_duenio"]["motivo"], 80) if h.get("para_duenio")
                                                           else " · ABIERTO"))
        print("\nRendimiento (presupuesto %s):" % texto_campo("presupuesto", contexto["presupuesto"]))
        for m in contexto["medidas"]:
            print("  %s · %s %s · %s · %s" % (m.get("pantalla") or "—", METRICAS[m["metrica"]][0],
                                             texto_valor(m["metrica"], m["valor"]), m["origen"], m["estado"]))
        for h, v in contexto["sin_herramienta"].items():
            print("  sin %s: %s" % (h, v["motivo"]))
        codigo = contexto["codigo"]
        print("\nEscaneo del código: %s" % ("%s · %d archivos · %d colores fijos · %d referencias a tokens (%s)" % (
            codigo.get("alcance", "todo el proyecto"), codigo["archivos"], codigo["total_colores"],
            codigo["referencias"], codigo["fecha"][:10]) if codigo else "sin correr"))
        if contexto["codigo_parcial"]:
            print("  %s" % linea_escaneo_parcial(contexto["codigo_parcial"]))
        for e in contexto["exclusiones"]:
            print("  Fuera del escaneo: %s · %s" % (e["patron"], e["motivo"]))
        if contexto["avisos"]:
            print("\nCambios en la carpeta del diseño después de cerrar su sesión (decide si se recicla):")
            for aviso in contexto["avisos"]:
                print("  ⚠ %s" % texto_aviso(aviso))
        b = contexto["bloquean_seguir"]
        print("\nLo que bloquea seguir: %d contrastes bajo el mínimo · hallazgos 3-4 abiertos: %s · %d medidas sobre "
              "el presupuesto" % (b["contrastes_bajo_minimo"], ", ".join(b["hallazgos_graves"]) or "ninguno",
                                  b["medidas_sobre_presupuesto"]))
        if contexto["observadas"]:
            print("Sesiones observadas (R4 no puede ser «cumple»): %s" % ", ".join(contexto["observadas"]))
    print("\nLee también: %s" % " · ".join(contexto["archivos"]))


def cmd_listar(args):
    proyecto, carpeta, datos = abrir(args)
    que = args.que
    if que == "fuentes":
        ids = set(i.upper() for i in lista(args.ids))
        citadas = set(fuentes_citadas(carpeta, datos, args.sesion)) if args.sesion else set()
        filas = [dict(datos["fuentes"][i], citada=True) if args.sesion and datos["fuentes"][i]["sesion"] !=
                 args.sesion else datos["fuentes"][i] for i in sorted(datos["fuentes"], key=numero_id)
                 if (not args.sesion or datos["fuentes"][i]["sesion"] == args.sesion or i in citadas)
                 and (not ids or i in ids) and (not args.tipo or datos["fuentes"][i]["tipo"] == args.tipo)]
        if args.json:
            return imprimir_json(filas)
        for f in filas:
            print("%s · sesión %s%s · %s%s · %s · %s%s" % (
                f["id"], f["sesion"], " · citada en la %s" % args.sesion if f.get("citada") else "", f["tipo"],
                " · %s" % (f.get("fecha") or f.get("vigencia")) if (f.get("fecha") or f.get("vigencia")) and
                f["tipo"] != "codigo" else "", f["titulo"], f.get("archivo") if f["tipo"] == "codigo" else f.get("url"),
                " · %s" % f["resumen"] if f.get("resumen") else ""))
        if not filas:
            print("(sin fuentes)")
    elif que == "tareas":
        filas = [t for t in ordenar_tareas(datos["tareas"].values()) if not args.sesion or t.get("sesion") ==
                 args.sesion]
        if args.json:
            return imprimir_json(filas)
        duenio = [t for t in filas if t.get("duenio")]
        for t in [t for t in filas if not t.get("duenio")] + duenio:
            if duenio and t is duenio[0]:
                print("Para el dueño (no van a hb-implement ni bloquean):")
            print("%s · %s · %s · %s · %s%s" % (
                t["id"], t.get("urgencia") or "media", t.get("pantalla") or ("integración" if t.get("integracion")
                                                                            else "general"), estado_tarea(t),
                t["texto"], " · %s" % linea_verificacion(t) if t.get("hecha") else ""))
        if not filas:
            print("(sin tareas)")
    elif que == "hallazgos":
        filas = [datos["hallazgos"][i] for i in sorted(datos["hallazgos"], key=numero_id)]
        if args.json:
            return imprimir_json(filas)
        for h in filas:
            print("%s · %s · severidad %d · %s · %s · corrección: %s%s" % (
                h["id"], etiqueta_hallazgo(h), h["severidad"], h["pantalla"], h["texto"], h.get("correccion") or "—",
                " · resuelto: %s" % h["resuelto"]["como"] if h.get("resuelto") else " · para el dueño: %s" %
                h["para_duenio"]["motivo"] if h.get("para_duenio") else " · abierto"))
        if not filas:
            print("(sin hallazgos)")
    elif que == "revisiones":
        sesiones = [args.sesion] if args.sesion else list(CON_REVISOR)
        # con las rondas de antes de cada reciclaje: el juez y la sesión reabierta las citan
        salida = OrderedDict((s, {"estado": estado_revision(datos, s), "rondas": (sesion_datos(datos, s).get(
            "revision") or {}).get("rondas") or [], "anteriores": [r.get("rondas") or [] for r in sesion_datos(
                datos, s).get("revisiones_anteriores") or []]}) for s in sesiones if s in CON_REVISOR)
        if args.json:
            return imprimir_json(salida)
        for s, revision in salida.items():
            print("%s · %s: %s" % (s, SESIONES[s]["nombre"], revision["estado"]))
            vueltas = [("antes de la reapertura %d" % (i + 1), r) for i, r in enumerate(revision["anteriores"])]
            for titulo, rondas in vueltas + [("vigente" if vueltas else None, revision["rondas"])]:
                if titulo:
                    print("  · %s:" % titulo)
                for ronda in rondas:
                    print("  %s · %s%s" % (ronda["fecha"][:16], ronda["resultado"], ": %s" % ronda["observaciones"]
                                           if ronda.get("observaciones") else ""))
    elif que == "decisiones":
        # lo que decidió cada puerta con el texto del juez (la dirección elegida, lo que pidió un reciclaje), para
        # el autor y el revisor que no leen estado.md
        filas = [d for d in datos["decisiones"] if not args.puerta or d["puerta"] == args.puerta]
        if args.json:
            return imprimir_json(filas)
        for d in filas:
            vigente = d.get("vigente") or (d["decision"] == "reciclar" and d is next(
                (x for x in reversed(datos["decisiones"]) if x["puerta"] == d["puerta"]), None))
            print("Puerta %d · %s · %s%s (decide %s%s)%s" % (
                d["puerta"], d["fecha"][:16], d["decision"], " " + (d.get("direccion") or ", ".join(
                    d.get("sesiones") or [])) if d.get("direccion") or d.get("sesiones") else "", quien_decide(d),
                ", contra el juez: %s" % d.get("motivo_decision", "") if d.get("contra_juez") else "",
                "" if vigente else " · ya no vigente"))
            print("  Lo que dijo el juez: %s" % ((d.get("juicio") or {}).get("texto") or "—"))
        if not filas:
            print("(sin decisiones)")
    elif que == "supuestos":
        if args.json:
            return imprimir_json(datos.get("supuestos") or [])
        for s in datos.get("supuestos") or []:
            print("%s = %s: %s%s" % (s["clave"], s["valor"], s["motivo"], " (sesión %s)" % s["sesion"]
                                     if s.get("sesion") else ""))
        if not datos.get("supuestos"):
            print("(sin supuestos)")
    elif que == "auditoria":
        auditoria = auditoria_de(datos)
        salida = OrderedDict([("capturas", auditoria["capturas"]), ("contrastes", auditoria["contrastes"]),
                              ("medidas", [dict(m, estado=estado_medida(datos, m)) for m in auditoria["medidas"]]),
                              ("sin_herramienta", auditoria["sin_herramienta"]), ("codigo", auditoria.get("codigo")),
                              ("codigo_parcial", auditoria.get("codigo_parcial")),
                              ("exclusiones", datos.get("exclusiones") or []), ("heuristicas", datos["heuristicas"])])
        if args.json:
            return imprimir_json(salida)
        contexto = contexto_juez(carpeta, datos, 2)
        for c in contexto["capturas"]:
            print("Captura · %s · %d %s · %s%s · %s" % (c["pantalla"], c["ancho"], contexto["unidad_ancho"], c["tema"],
                                                        " · " + c["caso"] if c.get("caso") else "", c["archivo"]))
        for c in contexto["contrastes"]:
            print("Contraste %s %s · %s · %s · %s · %s sobre %s: %s:1 (mínimo %s)" % (
                "✔" if c["pasa"] else "✖", c["id"], c["pantalla"], c["tema"], c["donde"], c["fg"], c["bg"],
                c["contraste"], num(c["minimo"])))
        for m in contexto["medidas"]:
            print("Medida · %s · %s %s · %s · %s" % (m.get("pantalla") or "—", METRICAS[m["metrica"]][0],
                                                    texto_valor(m["metrica"], m["valor"]), m["origen"], m["estado"]))
        for h, v in auditoria["sin_herramienta"].items():
            print("Sin %s: %s" % (h, v["motivo"]))
        faltan = [n for n in HEURISTICAS if n not in datos["heuristicas"]]
        print("Heurísticas: %d de 10 con estado%s" % (10 - len(faltan), " (faltan %s)" % ", ".join(faltan)
                                                       if faltan else ""))
        for n, h in datos["heuristicas"].items():
            print("  %s · %s: %s" % (n, h["estado"], h["nota"]))
        codigo = auditoria.get("codigo")
        print("Escaneo del código: %s" % ("%d colores fijos · %d referencias a tokens (%s)" % (
            codigo["total_colores"], codigo["referencias"], codigo["fecha"][:10]) if codigo else "sin correr"))
        if auditoria.get("codigo_parcial"):
            print(linea_escaneo_parcial(auditoria["codigo_parcial"]))
        for e in datos.get("exclusiones") or []:
            print("Fuera del escaneo: %s · %s" % (e["patron"], e["motivo"]))
    elif que == "tokens":
        errores, _, resueltos = validar_tokens(carpeta, datos)
        if not resueltos:
            raise Fallo("No hay tokens que listar: %s" % "; ".join(errores[:2]))
        temas = [TEMA_DE_AUDITORIA.get(args.tema, args.tema)] if args.tema else list(TEMAS)
        planos = OrderedDict((t, lista_plana(resueltos[t])) for t in temas)
        if args.json:
            return imprimir_json(planos)
        if len(temas) == 1:
            for ruta, valor in planos[temas[0]].items():
                print("%s=%s" % (ruta, valor))
            return
        for ruta, valor in planos["light"].items():
            oscuro = planos["dark"].get(ruta)
            print("%s=%s" % (ruta, valor) if oscuro == valor else "%s=%s · oscuro: %s" % (ruta, valor, oscuro))
    elif que == "juez":
        puerta = args.puerta or puerta_pendiente(datos)
        if puerta not in PUERTAS:
            raise Fallo("listar juez lleva --puerta 1 o 2.")
        contexto = contexto_juez(carpeta, datos, puerta)
        if args.json:
            return imprimir_json(contexto)
        imprimir_contexto_juez(contexto, detalle=args.detalle)


def cmd_siguiente(args):
    proyecto, carpeta = resolver(args)
    if not (carpeta / REGISTRO).is_file():
        if args.json:
            return imprimir_json(siguiente_sin_registro(carpeta, proyecto, args.modo))
        print("No hay ningún diseño en %s.\nSiguiente paso: la sesión 0 (brief) empieza con `%s`." % (carpeta, orden(
            "detectar --proyecto %s" % shlex.quote(str(proyecto)), carpeta, {"proyecto": os.path.relpath(
                str(proyecto), str(carpeta))})))
        return
    datos = cargar(carpeta)
    auditoria_de(datos)
    texto = actualizar(carpeta, datos)
    if args.modo and not datos["brief"].get("modo"):
        # antes del brief, el modo que pidió el usuario decide el texto de la sesión 0 (no se guarda: lo registra brief)
        datos = dict(datos, brief=dict(datos["brief"], modo=args.modo))
        texto = "\n".join(lineas_siguiente(carpeta, datos))
    if args.json:
        return imprimir_json(siguiente_json(carpeta, proyecto, datos))
    print(texto)


def cmd_estado(args):
    proyecto, carpeta, datos = abrir(args)
    siguiente = actualizar(carpeta, datos)
    # el resumen sin los textos de cada paso (son para el chat o el subagente de ese paso: `siguiente`)
    resumen = leer_texto(carpeta / ESTADO_MD).split("\n## Siguiente paso")[0].rstrip()
    if "── " in siguiente or siguiente.startswith(("Siguiente paso: aplicar", "Siguiente paso: el juez")):
        siguiente = "%s (el texto de cada paso: `diseno.py siguiente`)" % siguiente.split("\n")[0]
    print("%s\n\n%s" % (resumen, siguiente))


def cmd_reporte(args):
    proyecto, carpeta, datos = abrir(args)
    actualizar(carpeta, datos)
    escribir(carpeta / REPORTE, html_reporte(carpeta, datos))
    print("✔ Reporte: %s (ábrelo en el navegador: un solo archivo, sin red)." % (carpeta / REPORTE))


# ---------------------------------------------------------------------------------------------------------------
# La línea de comandos

class Analizador(argparse.ArgumentParser):
    """Un error de la línea de comandos imprime solo el mensaje (sin el uso completo, que gasta tokens)."""

    def error(self, message):
        self.exit(2, "✖ %s · usa --help\n" % message)


def parser():
    principal = Analizador(prog="diseno.py", description=__doc__.split("\n\n")[0],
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

    sub = comando("direcciones", cmd_direcciones, "Valida directions/*.json (campos, colores y pares AA) y lista el "
                                                  "resumen con los pares que no pasan")
    sub.add_argument("--json", action="store_true")
    sub.add_argument("--detalle", action="store_true", help="el contraste de todos los pares")
    comando("tablero", cmd_tablero, "Escribe directions/tablero.html con las direcciones comparables", escribe=True)

    sub = comando("tokens", cmd_tokens, "Valida los tokens DTCG; con opciones, los siembra, registra un par o los "
                                        "traduce", escribe=lambda a: bool(a.semilla or a.par or a.quitar_par or
                                                                          a.traducir))
    accion = sub.add_mutually_exclusive_group()
    accion.add_argument("--semilla", action="store_true", help="escribe los tokens desde la dirección elegida")
    accion.add_argument("--par", help="<frente>,<fondo>[,<mínimo>]: registra un par de contraste (rutas de tokens; "
                                      "el mismo frente y fondo reemplaza el mínimo)")
    accion.add_argument("--quitar-par", help="<frente>,<fondo>: quita un par registrado con --par")
    accion.add_argument("--traducir", help="css, compose, swiftui o flutter (varios separados por comas)")
    sub.add_argument("--direccion", choices=IDS_DIRECCION, help="con --semilla: la dirección (por defecto, la elegida)")
    sub.add_argument("--forzar", action="store_true", help="con --semilla: reemplaza los tokens que ya existen")
    sub.add_argument("--unidad", choices=("px", "rem"), help="con --semilla: px (por defecto) o rem")
    sub.add_argument("--paquete", help="con --traducir compose: el paquete de DesignTokens.kt (por defecto, "
                                       "design.tokens; se recuerda en el registro)")
    sub.add_argument("--detalle", action="store_true", help="el contraste de todos los pares (sin él, solo los que no "
                                                            "pasan)")
    sub.add_argument("--json", action="store_true", help="la validación, los pares y la lista plana, en JSON")

    def hay_registro(args):
        return (resolver(args)[1] / REGISTRO).is_file()

    sub = comando("auditar", cmd_auditar, "Registra una captura, un contraste medido, una medida de rendimiento o una "
                                          "herramienta ausente; --codigo escanea el código (solo lee el proyecto)",
                  escribe=lambda a: not a.codigo or hay_registro(a))
    sub.add_argument("--codigo", action="store_true", help="escanea el código de UI del proyecto (y lo registra si "
                                                           "hay un diseño)")
    sub.add_argument("--archivos", help="con --codigo: solo estos archivos o carpetas (relativos al proyecto, con "
                                        "comas); va aparte y no pisa el escaneo de todo el proyecto")
    sub.add_argument("--excluir", help="una ruta o un patrón (relativo al proyecto) que sale del escaneo, con --motivo: "
                                       "un recurso de contenido, como las imágenes de ejemplo")
    sub.add_argument("--contraste-id", dest="contraste_id", help="C-… (o el par \"<frente>,<fondo>\"): corrige esa "
                     "medida (--contraste, --donde, --minimo) o la quita (--quitar --motivo)")
    sub.add_argument("--quitar", action="store_true", help="con --contraste-id: quita la medida")
    sub.add_argument("--caso", help="con --captura: una captura de apoyo (foco, texto-200, cargando…), aparte de las "
                                    "exigidas")
    sub.add_argument("--captura", help="una captura PNG, JPEG o WebP (relativa a la carpeta del diseño, a la actual o "
                                       "al proyecto); si está fuera de audit/screenshots/, se copia ahí")
    sub.add_argument("--contraste", help="\"<frente>,<fondo>\": los colores que se pintan de verdad (#rrggbb)")
    sub.add_argument("--medida", action="append", help="métrica=valor (lcp en s, inp y tbt en ms, cls sin unidad); "
                                                       "se repite")
    sub.add_argument("--sin-herramienta", dest="sin_herramienta", choices=AUSENTES,
                     help="registra que falta el navegador, Lighthouse o el emulador (apps nativas)")
    sub.add_argument("--pantalla", help="la pantalla del brief")
    sub.add_argument("--ancho", type=int, help="con --captura: en la web, px (375 celular, 1280 escritorio, 320 la "
                                                "reflow); en una app nativa, dp (360 celular, 600 u 840 ventana grande)")
    sub.add_argument("--tema", choices=TEMAS_AUDITORIA, help="con --captura y --contraste: claro u oscuro")
    sub.add_argument("--donde", help="con --contraste: qué elemento se midió")
    sub.add_argument("--minimo", type=float, help="con --contraste: 4.5 (texto, por defecto; 7 con AAA) o 3 (texto "
                                                  "grande y no textual)")
    sub.add_argument("--origen", choices=list(ORIGENES_MEDIDA), help="con --medida: lighthouse, traza (traza de "
                     "rendimiento del navegador), campo o manual")
    sub.add_argument("--motivo", help="con --sin-herramienta (por qué no está), --excluir o --quitar")

    sub = comando("detectar", cmd_detectar, "Lee el proyecto sin modificarlo (stack, perfil, ## Diseño, pantallas y "
                                            "herramientas) y escribe proyecto.md", escribe=True)

    sub = comando("brief", cmd_brief, "Registra el brief del dueño (o los supuestos del modo autónomo)", escribe=True)
    for opcion, ayuda in (("producto", "qué es"), ("publico", "quién lo usa"),
                          ("tono", "tres adjetivos y lo que no debe parecer"),
                          ("referencias", "qué le gusta y de dónde (se extraen principios, nunca se copia)"),
                          ("plataformas", "web, android, ios… (con comas)"),
                          ("pantallas", "las pantallas a diseñar, con comas (inicio,detalle,carrito)"),
                          ("restricciones", "colores o logotipo que ya existen, tipografías con licencia…"),
                          ("presupuesto", "\"lcp=2.5,inp=200,cls=0.1\" (lcp en s, inp y tbt en ms; ttid y ttfd, el "
                                          "arranque de una app nativa, en ms) o no-aplica"),
                          ("traducir", "css, compose, swiftui o flutter (con comas)"),
                          ("herramientas", "\"navegador=si|no,lighthouse=si|no,emulador=si|no\""),
                          ("modelos", "\"alto=…,intermedio=…,economico=…\""),
                          ("motivo", "por qué cambia un campo después de cerrar la sesión 0")):
        sub.add_argument("--" + opcion, help=ayuda)
    sub.add_argument("--accesibilidad", type=str.upper, choices=("AA", "AAA"), help="AA (por defecto) o AAA")
    sub.add_argument("--modo", choices=MODOS, help="guiado (decide el dueño) o autonomo (decide el juez)")
    sub.add_argument("--aplicar", choices=APLICAR, help="no (el dueño hace las tareas) o tareas (las aplica el "
                                                        "orquestador con hb-implement)")
    sub.add_argument("--versionar", choices=("si", "no"), help="si la carpeta del diseño se versiona en el repo")
    sub.add_argument("--supuestos", action="store_true", help="modo autónomo: completa lo que falta y lo deja como "
                                                              "supuesto")

    sub = comando("fuente", cmd_fuente, "Registra una fuente S-… (oficial, principios, referencia o código)",
                  escribe=True)
    sub.add_argument("--sesion", choices=list(SESIONES), help="la sesión que la cita (por defecto, la abierta)")
    sub.add_argument("--tipo", choices=list(TIPOS_FUENTE))
    sub.add_argument("--url", help="la página (http o https)")
    sub.add_argument("--archivo", help="con --tipo codigo: la ruta relativa a la raíz del proyecto[:línea]")
    sub.add_argument("--linea", type=int, help="con --tipo codigo: la línea que se leyó (si aplica)")
    sub.add_argument("--titulo")
    sub.add_argument("--fecha", help="AAAA, AAAA-MM o AAAA-MM-DD: la que dice la página")
    sub.add_argument("--vigencia", help="\"vigente al AAAA-MM-DD\" si la página no tiene fecha")
    sub.add_argument("--resumen", help="3 líneas como máximo")
    sub.add_argument("--id", help="S-…: corrige una fuente ya registrada")

    sub = comando("supuesto", cmd_supuesto, "Registra un supuesto hecho después del brief (sin confirmar; la misma "
                                            "clave lo reemplaza)", escribe=True)
    sub.add_argument("--clave", required=True, help="un nombre corto: ancho-tablet, texto-legal…")
    sub.add_argument("--valor", required=True, help="lo que se supuso")
    sub.add_argument("--motivo", required=True, help="por qué (10 caracteres o más)")
    sub.add_argument("--sesion", choices=list(SESIONES), help="la sesión que lo supone (por defecto, la abierta)")

    sub = comando("cerrar", cmd_cerrar, "Comprueba el entregable de una sesión y la cierra", escribe=True)
    sub.add_argument("--sesion", required=True, choices=list(SESIONES))

    sub = comando("revision", cmd_revision, "El revisor aprueba o devuelve la sesión 2 o la 3", escribe=True)
    sub.add_argument("--sesion", required=True, choices=list(CON_REVISOR))
    sub.add_argument("--resultado", required=True, choices=("aprobada", "devuelta"))
    sub.add_argument("--observaciones", help="punto por punto: 1) … 2) …")

    sub = comando("juicio", cmd_juicio, "El juez califica una puerta con su rúbrica y da un veredicto", escribe=True)
    sub.add_argument("--puerta", required=True, type=int, choices=(1, 2))
    sub.add_argument("--rubrica", required=True, help="\"R1=cumple,R2=reservas,…\" (cumple, reservas o no)")
    sub.add_argument("--veredicto", required=True, choices=("elegir", "seguir", "reciclar", "pausar"))
    sub.add_argument("--direccion", help="con elegir: a, b o c")
    sub.add_argument("--sesion", action="append", help="con reciclar: la sesión que se reabre (puerta 1: 1; puerta "
                                                       "2: 2, 3 o 5)")
    sub.add_argument("--texto", required=True, help="el fundamento (20 caracteres o más)")

    sub = comando("decidir", cmd_decidir, "La decisión de una puerta (el dueño, o --juez)", escribe=True)
    sub.add_argument("--puerta", required=True, type=int, choices=(1, 2))
    sub.add_argument("--juez", action="store_true", help="aplica el veredicto del juez")
    sub.add_argument("--elegir", help="puerta 1: la dirección (contra el juez, con --motivo)")
    sub.add_argument("--seguir", action="store_true", help="puerta 2")
    sub.add_argument("--reciclar", action="append", help="la sesión que se reabre")
    sub.add_argument("--pausar", action="store_true")
    sub.add_argument("--reabrir", action="store_true", help="deshace la decisión vigente")
    sub.add_argument("--motivo", help="por qué, si decides distinto del juez")

    sub = comando("reabrir", cmd_reabrir, "Reabre una sesión cerrada por un error descubierto después", escribe=True)
    sub.add_argument("--sesion", required=True, choices=("1", "2", "3", "5"))
    sub.add_argument("--motivo", required=True, help="qué está mal y dónde")

    sub = comando("tarea", cmd_tarea, "Una tarea T-… para hb-implement: crearla, corregirla (--id), marcarla hecha "
                                      "(verifica con el escaneo) o no aplicada", escribe=True)
    sub.add_argument("--texto", help="qué hacer, con la especificación que nombra (screens/…, components/…)")
    sub.add_argument("--pantalla", help="la pantalla del brief (sin ella, una tarea general)")
    sub.add_argument("--archivos", help="rutas relativas a la raíz del proyecto (una absoluta dentro de él se "
                                        "convierte), con comas; con --hecha, uno borrado a propósito no es un error")
    sub.add_argument("--urgencia", choices=URGENCIAS)
    sub.add_argument("--id", help="T-…: corrige una tarea")
    sub.add_argument("--hecha", help="T-…: la marca hecha y la verifica con el escaneo del código")
    sub.add_argument("--no-aplicada", dest="no_aplicada", help="T-…: no se pudo aplicar (con --nota)")
    sub.add_argument("--nota", help="con --hecha o --no-aplicada; con --id de una hecha, se suma a su nota (por qué "
                                    "quedan colores fijos)")
    sub.add_argument("--duenio", action="store_true", help="contenido que solo da el dueño (fotos, textos legales): "
                                                           "no va a hb-implement ni bloquea")

    sub = comando("heuristica", cmd_heuristica, "El estado de una heurística de Nielsen (N1 a N10)", escribe=True)
    sub.add_argument("--n", required=True, help="N1 a N10")
    sub.add_argument("--estado", required=True, choices=ESTADOS_HEURISTICA,
                     help="cumple, problemas o no-aplica (con --nota: por qué no aplica)")
    sub.add_argument("--nota", required=True)

    sub = comando("hallazgo", cmd_hallazgo, "Un hallazgo A-… con su severidad (0 a 4), o su resolución (--id)",
                  escribe=True)
    sub.add_argument("--heuristica", help="N1 a N10")
    sub.add_argument("--severidad", type=int, choices=range(0, 5), help="0 a 4 (escala de Nielsen)")
    sub.add_argument("--pantalla", help="la pantalla del brief, o todas")
    sub.add_argument("--texto", help="el problema")
    sub.add_argument("--correccion", help="cómo se corrige")
    sub.add_argument("--id", help="A-…: corrige o resuelve un hallazgo")
    sub.add_argument("--resuelto", help="con --id: cómo se resolvió")
    sub.add_argument("--sesion-afectada", dest="sesion_afectada", choices=("2", "3", "no"),
                     help="la sesión cuya especificación habría que cambiar (tokens: 2; componentes o pantallas: 3); "
                          "no se edita: decide el juez (reciclar). Con ella, --heuristica es opcional. Con --id, «no» "
                          "la quita (el hallazgo pasa a ser del código)")
    sub.add_argument("--para-duenio", dest="para_duenio", help="con --id: la corrección es una decisión del dueño "
                                                               "(con el motivo); sale de los abiertos")

    sub = comando("listar", cmd_listar, "Lo registrado, sin cambiar nada")
    sub.add_argument("que", choices=("fuentes", "tareas", "hallazgos", "revisiones", "decisiones", "supuestos",
                                     "auditoria", "juez", "tokens"))
    sub.add_argument("--detalle", action="store_true", help="con juez: los textos completos (sin él, un resumen)")
    sub.add_argument("--tema", choices=TEMAS_AUDITORIA + TEMAS, help="con tokens: claro u oscuro (o light, dark; "
                                                                      "sin él, los dos)")
    sub.add_argument("--sesion", choices=list(SESIONES))
    sub.add_argument("--tipo", choices=list(TIPOS_FUENTE), help="con fuentes")
    sub.add_argument("--ids", help="con fuentes: S-1,S-4")
    sub.add_argument("--puerta", type=int, choices=(1, 2), help="con juez")
    sub.add_argument("--json", action="store_true")

    sub = comando("siguiente", cmd_siguiente, "El paso siguiente (--json para el orquestador)", escribe=hay_registro)
    sub.add_argument("--json", action="store_true")
    sub.add_argument("--modo", choices=MODOS, help="antes del brief: el modo que pidió el usuario (autonomo: la sesión "
                                                   "0 sin preguntas ni parada)")
    comando("estado", cmd_estado, "El resumen del diseño (regenera estado.md)", escribe=hay_registro)
    comando("reporte", cmd_reporte, "Escribe reporte.html (claro y oscuro)", escribe=hay_registro)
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
            proyecto, carpeta = resolver(args)
            if args.comando == "detectar" and not proyecto.is_dir():
                raise Fallo("No existe el proyecto %s: revisa la ruta de --proyecto (no se creó nada)." % proyecto)
            with bloqueo(carpeta):
                args.funcion(args)
                if args.comando in ("tablero", "tokens") and (carpeta / REGISTRO).is_file():
                    actualizar(carpeta, cargar(carpeta))  # estado.md, proyecto.md y tareas.md al día
        else:
            args.funcion(args)
    except Fallo as fallo:
        if args.comando == "siguiente" and args.json:  # el orquestador lee una línea JSON también cuando falla
            print(json.dumps({"formato": 1, "skill": VERSION, "tipo": "error", "quien": "usuario",
                              "requiere_persona": True, "motivo": str(fallo), "pasos": []}, ensure_ascii=False))
        sys.stdout.flush()
        print("✖ %s" % fallo, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
