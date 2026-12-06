#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""producto.py — herramienta de hb-product (Python 3.8+, solo librería estándar).

Lleva el registro de una idea de app: fuentes, hallazgos, matriz de competidores, diferenciadores, puntaje,
escenarios de ingresos, puertas y decisiones. Todo lo que es una cuenta o un veredicto lo calcula este script;
el agente investiga, escribe los entregables e interpreta.

Ejemplos:
  python3 -I producto.py nuevo --nombre "Riego en turnos" --meta 300 --semanas 6
  python3 -I producto.py fuente --linea demanda --url https://ejemplo.com/a --publicada 2026-05 --tipo medido \
      --peldano 4 --resumen "Qué dice, en 3 líneas como máximo"
  python3 -I producto.py hallazgo --linea demanda --texto "…" --fuentes S-DEM-1,S-DEM-2,S-DEM-3 --critico
  python3 -I producto.py siguiente
Cada comando tiene `--help`. La carpeta del producto es `--carpeta`, la línea `Carpeta:` de la sección
`## Producto` de AGENTS.md o, si no hay ninguna, ./product.
"""
import argparse
import contextlib
import csv
import io
import json
import math
import os
import re
import shlex
import shutil
import sys
import time
import unicodedata
from datetime import date, datetime
from html import escape
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

VERSION = "0.3.1"
FORMATO = 2  # 2: el equipo de 0.3.0 (revisor y juez); una idea de formato 1 pasa con `migrar`
CARPETA_DEFECTO = "product"
GUION = os.path.abspath(__file__)
PLANTILLAS = Path(GUION).parent.parent / "assets" / "plantillas"
PENDIENTE = "<por completar"
CANDADO = ".producto.lock"
REPORTE = "reporte.html"
TABLERO = "index.html"

# línea de investigación → (código de sus IDs, sesión que la escribe). Las claves y los códigos de 0.2.0 se conservan
# para no cambiar ningún ID: `monetizacion` es la línea de ingresos y `politicas`, la de legal y cumplimiento.
LINEAS = {
    "competencia": ("COM", "1a"),
    "voz-del-usuario": ("VOZ", "1b"),
    "demanda": ("DEM", "1c"),
    "monetizacion": ("MON", "1d"),
    "politicas": ("POL", "1e"),
    "factibilidad": ("FAC", "1h"),
    "diferenciacion": ("DIF", "2a"),
    "estrategia": ("EST", "2b"),
    "cumplimiento": ("CUM", "2c"),
    "validacion": ("VAL", "3"),
}
EXIGEN_MEDIDO = ("demanda", "monetizacion")
# `oficial`: el texto primario de una norma (política de una tienda, ley, reglamento). Una sola basta para un hallazgo
# de la línea políticas, y cuenta como vigente si se consultó dentro de la ventana: rige mientras no la reemplacen.
TIPOS_FUENTE = ("medido", "usuario", "terceros", "opinion", "oficial")
BASTA_OFICIAL = ("politicas", "cumplimiento", "factibilidad")
# Las líneas con reglas propias de triangulación: un hallazgo de otra línea con la mitad o más de sus fuentes de una de
# ellas sigue también sus reglas (feedback #67)
LINEAS_CON_REGLAS = EXIGEN_MEDIDO + BASTA_OFICIAL
REGLAS_LINEA = {"demanda": "una fuente de tipo medido, y los datos acumulados no cuentan",
                "monetizacion": "una fuente de tipo medido",
                "politicas": "una fuente oficial y vigente basta sola",
                "cumplimiento": "una fuente oficial y vigente basta sola",
                "factibilidad": "una fuente oficial y vigente (la documentación de la API o del servicio) basta sola"}
SIN_FECHA = ("desconocida", "sin-fecha")  # `sin-fecha` es el nombre anterior de `desconocida`
# Vigencia por tipo de fuente (feedback #31): la estadística oficial (censos, encuestas nacionales) rige hasta que sale una
# edición más nueva, con un máximo de `vigencia_larga_meses`; un estudio académico, ese mismo máximo; todo lo demás
# (reseñas, tiendas, prensa, tráfico, precios), `vigencia_meses`. Un hallazgo clave necesita, además, una fuente reciente.
CLASES_VIGENCIA = {"estadistica": "estadística oficial", "academica": "estudio académico"}
# Sustitutos (peldaño 4): cómo se resuelve hoy la necesidad sin una app de este tipo
SUSTITUTOS = {"nativo": "viene con el sistema", "gratuito": "gratuito", "pago": "de pago"}
RESUELVE = {"si": "resuelve la necesidad", "parcial": "la resuelve en parte", "no": "no la resuelve"}
TIPOS_IDEA = ("existente", "variante", "nueva")
NIVELES = ("sin evidencia", "baja", "media", "alta")
# peldaño de la escalera de analogía → (nombre, confianza máxima)
PELDANOS = {1: ("directo", 3), 2: ("variante", 3), 3: ("análogo", 2), 4: ("sustituto", 2),
            5: ("necesidad de fondo", 2), 6: ("hipótesis general", 1)}
VECTORES = ("usabilidad", "rendimiento", "precio", "anuncios", "funcionalidades", "idioma", "privacidad",
            "sin-conexion", "accesibilidad", "diseno", "segmento", "plataforma")
COLUMNAS_MATRIZ = ("descargas", "nota", "actualizada", "precio", "modelo", "anuncios", "tamano_mb", "idiomas",
                   "permisos", "sin_conexion", "accesibilidad", "plataformas", "funciones", "traccion")
# El puntaje de la puerta 1 (references/puntaje.md): la diferenciación sale de él (se diseña en la 2a y la juzga la P2)
# y entra el acceso al mercado para este dueño. La factibilidad la calcula el script con la estimación de la 1h.
CRITERIOS_PUNTAJE = ("demanda", "ingresos", "factibilidad", "riesgo", "acceso")
# las líneas cuyos hallazgos pueden bajar cada criterio de 3 (`puntaje --bajo`): solo la evidencia en contra baja la nota
LINEAS_CRITERIO = {"demanda": ("demanda", "competencia", "voz-del-usuario"), "ingresos": ("monetizacion",),
                   "riesgo": ("politicas",), "acceso": ("competencia", "demanda", "voz-del-usuario"),
                   "factibilidad": ("factibilidad",)}
CRITERIOS_DEFECTO = {
    "prioridad_baja": 12,          # total de la puerta 1 (de 25) por debajo del cual el juez puede pausar; nunca descarta
    "vigencia_meses": 18,          # ventana en la que una fuente cuenta para triangular
    "vigencia_larga_meses": 60,    # estadística oficial y estudios académicos (`fuente --clase`)
    "fuentes_minimas": 3,          # fuentes independientes de un hallazgo clave
    "traccion_descargas": 100000,  # descargas desde las que un competidor o un análogo tiene tracción (o `--respaldo`)
    "traccion_valoraciones": 2000,  # sin descargas publicadas (App Store): valoraciones desde las que se estima tracción
    "meta_ingresos_mes": 0,        # ingreso neto al mes desde el que vale la pena para el dueño (referencial)
    "moneda": "USD",
    "presupuesto_semanas": 0,      # semanas para construir el MVP (sesión 0)
    "modo": "guiado",              # guiado: el dueño decide cada puerta; autonomo: aplica el veredicto del juez
    "confirmar_descartes": "no",   # si: en el modo autónomo, un descarte del juez deja la idea pausada para el dueño
}
VALORES_CRITERIO = {"modo": ("guiado", "autonomo"), "confirmar_descartes": ("si", "no")}
PRESUPUESTO = {"busquedas": 15, "lecturas": 10}
MAXIMO_RESUMEN = 400  # caracteres del resumen de una fuente (3 líneas como máximo)
PRESUPUESTO_NUEVA = {"busquedas": 20, "lecturas": 12}
PRESUPUESTO_TRIAJE = {"busquedas": 3}  # sesión 0: el triaje del tipo de idea, sin tope propio de lecturas (#72 i)
REAPERTURA = 0.5  # cada reapertura de una línea tiene su propio presupuesto: la mitad del original (feedback #34)
AMPLITUD_ANALOGIA = 0.5  # un escenario por analogía abre el rango: pesimista × 0,5 y optimista × 1,5
RICE_CONFIANZA = {3: 100, 2: 80, 1: 50, 0: 0}  # confianza del hallazgo → porcentaje de RICE
# Compras de los escenarios: un pago único se cobra una vez, a las instalaciones nuevas del mes; una suscripción se
# cobra cada mes a la base de pagadores (los usuarios del mes que pagan). Los anuncios van sobre los usuarios activos.
TIPOS_COMPRA = {"pago-unico": "Pago único", "suscripcion": "Suscripción"}
# las familias de formas de ingreso (references/ingresos.md): la 2b combina varias en el recorrido
FAMILIAS_INGRESO = {"anuncios": "Anuncios", "atencion": "Valor a cambio de atención", "pagos": "Pagos en la app",
                    "aportes": "Aportes voluntarios", "terceros": "Terceros", "empresas": "Empresas"}
# el estado legal de cada elemento del diseño en la matriz de la 2c (references/legal.md)
ESTADOS_LEGALES = {"permitida": "permitida", "condiciones": "con condiciones", "no": "no permitida"}
PERIODOS = {"mes": 1, "anio": 12}  # precio de una suscripción → meses que cubre
CALCULO_ESCENARIOS = 2  # 2: el pago único sobre las instalaciones nuevas del mes (antes, sobre los usuarios del mes)

# Modelo y esfuerzo de cada nivel (references/modelos.md). Los nombres se cambian con `modelos`.
MODELOS = {"intermedio": "Sonnet 5.5", "alto": "Opus 5.5", "economico": "Haiku 5.5"}
ESFUERZO = {"intermedio": "medio", "alto": "alto", "economico": "bajo"}  # económico: el chat orquestador
# Herramientas que `siguiente` sabe abrir desde la terminal: (clave, nombre, comando). {modelo} es el id del modelo en
# esa herramienta y {esfuerzo}, el nivel en inglés (flags --model y --effort de cada CLI).
HERRAMIENTAS_CHAT = (("claude", "Claude Code", "claude --model {modelo} --effort {esfuerzo}"),
                     ("copilot", "GitHub Copilot CLI", "copilot --model {modelo} --effort {esfuerzo}"))
ESFUERZO_CLI = {"bajo": "low", "medio": "medium", "alto": "high"}
FAMILIAS_CLAUDE = ("haiku", "sonnet", "opus", "fable")
USD_POR_CREDITO = 0.01  # un AI Credit de GitHub Copilot (documentación de facturación de GitHub)

# Cobertura: qué dimensiones del objetivo (00-idea.md) necesita cada línea de investigación
DIMENSIONES = {"mercados": "mercado", "idiomas": "idioma", "tiendas": "tienda"}
COBERTURA_LINEAS = {
    "competencia": ("mercados", "tiendas"), "voz-del-usuario": ("idiomas", "tiendas"), "demanda": ("mercados",),
    "monetizacion": ("mercados",), "politicas": ("mercados", "tiendas"),
}
MOTIVOS_VACIO = {"herramienta": "límite de las herramientas", "sin-resultados": "se buscó y no hay",
                 "presupuesto": "sin presupuesto de búsquedas"}
# Encabezados de un CSV de reseñas (normalizados): fecha, estrellas, texto e idioma. Las columnas de autor nunca se leen.
COLUMNAS_CSV = {
    "fecha": ("fecha", "date", "reviewdate", "reviewsubmitdateandtime", "submitdate", "at", "createdat", "updated",
              "updatedat", "timestamp", "time", "fechadelaresena"),
    "estrellas": ("estrellas", "rating", "stars", "starrating", "score", "nota", "puntuacion", "valoracion"),
    "texto": ("texto", "text", "review", "reviewtext", "content", "body", "comentario", "resena", "opinion",
              "comment"),
    "idioma": ("idioma", "language", "lang", "reviewerlanguage", "locale"),
}

# El equipo (references/equipo.md): cada sesión tiene un autor con su rol; las de las etapas B, C y D que no terminan en
# una puerta las comprueba el revisor, y cada puerta la califica el juez. El orquestador nunca decide.
ROLES = {
    "dueno": "Dueño", "jefe-producto": "Jefe de producto", "analista-mercado": "Analista de mercado",
    "investigador-usuarios": "Investigador de usuarios", "analista-negocio": "Analista de negocio",
    "legal": "Legal y cumplimiento", "lider-tecnico": "Líder técnico", "disenador": "Diseñador de producto",
    "marketing": "Marketing de producto", "abogado-diablo": "Abogado del diablo", "revisor": "Revisor",
    "juez": "Juez", "orquestador": "Orquestador",
}
NIVEL_REVISOR, NIVEL_JUEZ = "intermedio", "alto"
SESIONES = [
    {"id": "0", "nombre": "Encargo", "roles": ("jefe-producto",), "modelo": "alto", "archivo": "00-idea.md",
     "lee": "SKILL.md · Sesión 0 y references/equipo.md"},
    {"id": "1a", "nombre": "Competencia y mercado", "roles": ("analista-mercado",), "modelo": "intermedio",
     "archivo": "01-investigacion/competencia.md", "lee": "references/investigacion.md"},
    {"id": "1b", "nombre": "Usuarios", "roles": ("investigador-usuarios",), "modelo": "intermedio",
     "archivo": "01-investigacion/voz-del-usuario.md", "lee": "references/investigacion.md"},
    {"id": "1c", "nombre": "Demanda", "roles": ("analista-mercado",), "modelo": "intermedio",
     "archivo": "01-investigacion/demanda.md", "lee": "references/investigacion.md"},
    {"id": "1d", "nombre": "Ingresos", "roles": ("analista-negocio",), "modelo": "intermedio",
     "archivo": "01-investigacion/ingresos.md", "lee": "references/investigacion.md y references/ingresos.md"},
    {"id": "1e", "nombre": "Legal y cumplimiento", "roles": ("legal",), "modelo": "alto",
     "archivo": "01-investigacion/legal.md", "lee": "references/investigacion.md y references/legal.md"},
    {"id": "1h", "nombre": "Factibilidad", "roles": ("lider-tecnico",), "modelo": "intermedio",
     "archivo": "01-investigacion/factibilidad.md", "lee": "references/investigacion.md · Factibilidad"},
    {"id": "1f", "nombre": "El caso de la oportunidad", "roles": ("jefe-producto",), "modelo": "alto",
     "archivo": "01-sintesis.md", "lee": "references/puntaje.md"},
    {"id": "2a", "nombre": "Valor agregado", "roles": ("disenador", "jefe-producto"), "modelo": "alto",
     "archivo": "02-valor.md", "lee": "references/diferenciacion.md"},
    {"id": "2b", "nombre": "Ingresos y posicionamiento", "roles": ("analista-negocio", "marketing"), "modelo": "alto",
     "archivo": "02-estrategia.md", "lee": "references/estrategia.md y references/ingresos.md"},
    {"id": "2c", "nombre": "Revisión legal del diseño", "roles": ("legal",), "modelo": "alto",
     "archivo": "02-cumplimiento.md", "lee": "references/legal.md"},
    {"id": "3", "nombre": "Pre-mortem", "roles": ("abogado-diablo",), "modelo": "alto", "archivo": "03-validacion.md",
     "lee": "references/validacion.md"},
    {"id": "4", "nombre": "PRD", "roles": ("jefe-producto", "lider-tecnico"), "modelo": "alto", "archivo": "04-prd.md",
     "lee": "references/prd.md"},
    {"id": "4b", "nombre": "Documentos legales", "roles": ("legal",), "modelo": "alto",
     "archivo": "04-legal/terminos.md", "otros": ("04-legal/privacidad.md", "04-legal/declaraciones.md"),
     "lee": "references/legal.md · Documentos"},
]
SESION = {s["id"]: s for s in SESIONES}
INVESTIGACION = ("1a", "1b", "1c", "1d", "1e", "1h")  # la etapa B: en paralelo, cada una con su presupuesto
# las sesiones que anotan sus búsquedas y lecturas al cerrar: las de investigación y las de diseño que buscan
CON_PRESUPUESTO = INVESTIGACION + ("2a", "2b", "2c", "3")
# de qué depende cada sesión y cada puerta (P1, P2, P3). La 4b escribe los documentos legales con el PRD ya cerrado:
# la política de privacidad tiene que nombrar cada dato y cada SDK que el PRD usa.
DEPENDE = {
    "0": [], "1a": ["0"], "1b": ["0"], "1c": ["0"], "1d": ["0"], "1e": ["0"], "1h": ["0"],
    "1f": ["1a", "1b", "1c", "1d", "1e", "1h"], "P1": ["1f"],
    "2a": ["P1"], "2b": ["P1"], "2c": ["2a", "2b"], "3": ["2c"], "P2": ["3"],
    "4": ["P2"], "4b": ["4"], "P3": ["4b"],
}
# Las sesiones que terminan en una puerta no pasan por el revisor: las califica el juez. La 0 es la entrevista.
SIN_REVISION = ("0", "1f", "3", "4b")
PUERTAS = {1: "Oportunidad", 2: "Producto y negocio", 3: "Alcance"}
ETAPA_PUERTA = {1: ("1a", "1b", "1c", "1d", "1e", "1h", "1f"), 2: ("2a", "2b", "2c", "3"), 3: ("4", "4b")}
# La rúbrica del juez (references/equipo.md · Juez): la común y la de cada puerta, criterio por criterio
RUBRICA_COMUN = (
    ("R1", "Cobertura: cada línea cubrió su objetivo o registró el vacío con su supuesto"),
    ("R2", "Uso de la data: `uso` no lista hallazgos sin implicación ni sin citar"),
    ("R3", "Fidelidad: las conclusiones se siguen de los hallazgos y las estimaciones dicen cómo se calcularon"),
    ("R4", "Dirección y confianza: nada se juzga en contra por falta de datos"),
    ("R5", "El encargo: respeta el objetivo, el presupuesto y las restricciones del dueño"),
    ("R6", "Revisiones: las observaciones del revisor quedaron resueltas o explicadas"),
)
RUBRICA_PUERTA = {
    1: (("P1-1", "El problema existe"), ("P1-2", "La demanda, con su nota y su confianza"),
        ("P1-3", "El dueño tiene cómo llegar a los usuarios"), ("P1-4", "Cabe en el presupuesto"),
        ("P1-5", "Ningún bloqueo legal sin mitigación")),
    2: (("P2-1", "El valor agregado está diseñado sobre el recorrido completo"),
        ("P2-2", "La mezcla de ingresos tiene escenarios y deja ingreso neto en el caso base"),
        ("P2-3", "La matriz legal no tiene ningún «no permitida» dentro del MVP"),
        ("P2-4", "El pre-mortem dejó cada riesgo con su corrección o su métrica"),
        ("P2-5", "Las hipótesis críticas son medibles después del lanzamiento")),
    3: (("P3-1", "El PRD es trazable"), ("P3-2", "El MVP cabe en el presupuesto"),
        ("P3-3", "Tiene un plan de medición con umbrales"), ("P3-4", "Los documentos legales están listos"),
        ("P3-5", "Los avisos de «revisar con un abogado» están listados")),
}
VALORES_RUBRICA = {"cumple": "cumple", "reservas": "cumple con reservas", "no": "no cumple"}
VEREDICTOS_JUEZ = {"seguir": ("Seguir", "bien", "🟢"), "reciclar": ("Reciclar", "aviso", "🟡"),
                   "pausar": ("Pausar", "neutro", "⏸"), "descartar": ("Descartar", "mal", "🔴")}
# Los únicos motivos de descarte (references/puertas.md): ID → (nombre, puertas en las que vale)
MOTIVOS_DESCARTE = {
    "K1": ("Prohibido: las tiendas o la ley del objetivo prohíben la categoría o el modelo, sin mitigación", (1, 2, 3)),
    "K2": ("Sin demanda: evidencia medida de que no hay demanda, o intentos que fracasaron por demanda", (1,)),
    "K3": ("No se puede construir: no cabe en el presupuesto ni con el MVP mínimo, o depende de algo inaccesible",
           (1, 3)),
    "K4": ("Los números no dan: el caso optimista no cubre los costos fijos del dueño", (2,)),
    "K5": ("Hipótesis crítica refutada, sin una corrección en el pre-mortem", (2,)),
    "K6": ("Ninguna forma de ingreso permitida en las tiendas y los países del objetivo", (2,)),
}
# El encargo del dueño (sesión 0): lo que cada rol respeta y lo que el juez revisa en R5
OBJETIVOS_DUENO = {"ingreso-pequeno": "un ingreso pasivo pequeño", "negocio": "un negocio",
                   "servicio-clientes": "un servicio a clientes propios"}
PERSONAS = {"natural": "persona natural", "empresa": "empresa"}
ARCHIVOS_PLANTILLA = [
    ("estado.md", "estado.md"), ("criterios.md", "criterios.md"), ("00-idea.md", "00-idea.md"),
    ("competencia.md", "01-investigacion/competencia.md"),
    ("voz-del-usuario.md", "01-investigacion/voz-del-usuario.md"),
    ("demanda.md", "01-investigacion/demanda.md"), ("ingresos.md", "01-investigacion/ingresos.md"),
    ("legal.md", "01-investigacion/legal.md"), ("factibilidad.md", "01-investigacion/factibilidad.md"),
    ("01-sintesis.md", "01-sintesis.md"), ("02-valor.md", "02-valor.md"), ("02-estrategia.md", "02-estrategia.md"),
    ("02-cumplimiento.md", "02-cumplimiento.md"), ("03-validacion.md", "03-validacion.md"),
    ("04-prd.md", "04-prd.md"), ("terminos.md", "04-legal/terminos.md"), ("privacidad.md", "04-legal/privacidad.md"),
    ("declaraciones.md", "04-legal/declaraciones.md"), ("escenarios.json", "escenarios.json"),
]
# Tipo de idea (feedback #28): qué peldaños muestran que una línea ya trabajó por analogía (idea nueva) o con
# competencia (existente o variante). Una línea que cerró con otro tipo y sin fuentes de esos peldaños queda "a revisar
# por cambio de tipo".
PELDANOS_POR_TIPO = {"1b": (4, 5), "1c": (4, 5), "1d": (2, 3)}
PELDANOS_CON_COMPETENCIA = (1, 2)

HEART = ("felicidad", "satisfaccion", "happiness", "interaccion", "compromiso", "engagement", "adopcion",
         "adoption", "retencion", "retention", "tarea", "task")


class Fallo(Exception):
    """Un error que se le explica al usuario, sin traza."""


# ---------------------------------------------------------------------------------------------------------------
# Utilidades

def hoy():
    """La fecha de hoy; `HB_PRODUCT_HOY=AAAA-MM-DD` la fija (para los tests y para reproducir un veredicto)."""
    texto = os.environ.get("HB_PRODUCT_HOY")
    if texto:
        try:
            return datetime.strptime(texto, "%Y-%m-%d").date()
        except ValueError:
            raise Fallo("HB_PRODUCT_HOY debe ser AAAA-MM-DD, no '%s'" % texto)
    return date.today()


def ahora():
    return "%sT%s" % (hoy().isoformat(), datetime.now().strftime("%H:%M"))


def instante():
    """La fecha y la hora con microsegundos: ordena lo que pasa en el mismo minuto (el rival y los sustitutos)."""
    return "%sT%s" % (hoy().isoformat(), datetime.now().strftime("%H:%M:%S.%f"))


def origen():
    """Desde dónde se corrió el comando, solo si consta: Claude Code y otros agentes marcan los shells que abren."""
    if os.environ.get("CLAUDECODE") == "1":
        return "chat de Claude Code"
    agente = re.sub(r"[^\w.-]+", " ", os.environ.get("AI_AGENT") or "").strip()[:40]
    return "chat (%s)" % agente if agente else ""


def normal(texto):
    """Minúsculas, sin acentos y solo letras y números: para comparar encabezados y nombres."""
    plano = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "", plano.lower())


def slug(texto):
    plano = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", plano.lower()).strip("-") or "idea"


def numero(valor):
    """1234.5 → '1 234,50'; un entero, sin decimales."""
    if abs(valor - round(valor)) < 0.005:
        return "{:,.0f}".format(valor).replace(",", " ")
    return "{:,.2f}".format(valor).replace(",", " ").replace(".", ",")


def plural(cantidad, singular, plural_=None):
    """'1 hallazgo', '3 hallazgos', '0 semanas': la cantidad con la palabra en singular o en plural."""
    if plural_ is None:
        plural_ = singular + ("s" if singular[-1] in "aeiouáéíóú" else "es")
    valor = numero(cantidad) if isinstance(cantidad, float) else str(cantidad)
    return "%s %s" % (valor, singular if cantidad == 1 else plural_)


def lista(texto):
    return [parte.strip() for parte in str(texto or "").split(",") if parte.strip()]


def leer_json(ruta, defecto=None):
    try:
        with open(str(ruta), encoding="utf-8") as archivo:
            return json.load(archivo)
    except FileNotFoundError:
        return defecto
    except ValueError as error:
        raise Fallo("%s no es JSON válido (%s). Corrígelo o recupéralo antes de seguir." % (ruta, error))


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
    ruta = Path(carpeta) / CANDADO
    limite = time.time() + 20
    while True:
        try:
            descriptor = os.open(str(ruta), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(descriptor)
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


def carpeta_de_agents(inicio):
    """La carpeta que diga `Carpeta:` en la sección `## Producto` del AGENTS.md más cercano, o None."""
    for base in [inicio] + list(inicio.parents)[:5]:
        agents = base / "AGENTS.md"
        if agents.is_file():
            seccion = re.search(r"^## Producto[^\n]*\n(.*?)(?=^## |\Z)", agents.read_text(encoding="utf-8"),
                                re.M | re.S)
            linea = seccion and re.search(r"^[\s*-]*\**Carpeta:?\**:?\s*`?([^`\n]+?)`?\s*$", seccion.group(1), re.M)
            return (base / linea.group(1).strip()) if linea else None
        if (base / ".git").exists():
            break
    return None


def resolver_carpeta(args):
    if getattr(args, "carpeta", None):
        return Path(os.path.abspath(os.path.expanduser(args.carpeta)))
    return Path(os.path.abspath(str(carpeta_de_agents(Path.cwd()) or Path.cwd() / CARPETA_DEFECTO)))


def orden(resto, carpeta):
    """El comando completo para el usuario: empieza con `cd <ruta absoluta> &&` y sirve en cualquier terminal."""
    return "cd %s && python3 -I %s %s --carpeta %s" % (shlex.quote(str(carpeta.parent)), shlex.quote(GUION), resto,
                                                    shlex.quote(carpeta.name))


# ---------------------------------------------------------------------------------------------------------------
# El producto y su registro

def cargar(carpeta):
    producto = leer_json(carpeta / "producto.json")
    if producto is None:
        archivadas = ideas_archivadas(carpeta)
        pista = (" Hay %s en archivo/: `reabrir` recupera una." % plural(len(archivadas), "idea")) if archivadas \
            else ""
        raise Fallo("No hay ninguna idea activa en %s.%s Para empezar: `producto.py nuevo --nombre \"<nombre>\"`."
                    % (carpeta, pista))
    if producto.get("formato", 1) > FORMATO:
        raise Fallo("Esta carpeta la escribió una versión más nueva de hb-product: actualiza la skill.")
    if producto.get("formato", 1) < FORMATO:
        raise Fallo("La idea \"%s\" es de hb-product %s: pásala al formato nuevo con `producto.py migrar` (conserva "
                    "toda la investigación y el historial; se reevalúa desde la puerta 1)." % (
                        producto.get("nombre", carpeta.name), producto.get("version") or "0.2.0"))
    for clave, valor in CRITERIOS_DEFECTO.items():  # un criterio nuevo toma su valor por defecto
        producto["criterios"].setdefault(clave, valor)
    return producto


def guardar(carpeta, producto):
    escribir_json(carpeta / "producto.json", producto)


def ruta_linea(carpeta, linea):
    return carpeta / "01-investigacion" / (linea + ".json")


def linea_vacia(linea):
    datos = {"linea": linea, "fuentes": [], "hallazgos": []}
    if linea == "competencia":
        datos["matriz"] = []
    if linea == "diferenciacion":
        datos["diferenciadores"] = []
    datos["vacios"] = []  # cualquier línea puede registrar un vacío de cobertura (`vacio`)
    return datos


def cargar_linea(carpeta, linea):
    datos = leer_json(ruta_linea(carpeta, linea)) or linea_vacia(linea)
    for clave, valor in linea_vacia(linea).items():
        datos.setdefault(clave, valor)
    return datos


class Registro:
    """Las fuentes, los hallazgos, la matriz y los diferenciadores de todas las líneas, ya consolidados."""

    def __init__(self, carpeta, criterios):
        self.criterios = criterios
        self.lineas = {linea: cargar_linea(carpeta, linea) for linea in LINEAS}
        self.fuentes, self.hallazgos, self.competidores, self.diferenciadores = {}, {}, {}, {}
        self.vacios = {}
        # la sesión 1a dijo que no hay una alternativa gratis que resuelva la necesidad (`competidor --sin-rival`)
        self.sin_rival = self.lineas["competencia"].get("sin_rival")
        # y, por tienda del objetivo, las que no tienen una alternativa gratis (`competidor --sin-rival --tienda`, #80)
        self.sin_rival_tiendas = self.lineas["competencia"].get("sin_rival_tiendas") or {}
        self.objetivo = objetivo_de(leer_json(Path(str(carpeta)) / "producto.json") or {})
        for linea, datos in self.lineas.items():
            for campo, destino in (("fuentes", self.fuentes), ("hallazgos", self.hallazgos),
                                   ("matriz", self.competidores), ("diferenciadores", self.diferenciadores),
                                   ("vacios", self.vacios)):
                for item in datos.get(campo, []):
                    if not item.get("anulado"):
                        destino[item["id"]] = item
        self._editores = None  # los grupos de fuentes de un mismo editor (feedback #74), al primer uso

    @staticmethod
    def dentro(fecha, meses):
        """True si la fecha (AAAA-MM-DD) cae dentro de los últimos `meses` meses."""
        referencia = hoy()
        limite = referencia.year * 12 + referencia.month - 1 - int(meses)
        anio, mes, dia = (int(parte) for parte in fecha.split("-"))
        indice = anio * 12 + mes - 1
        return indice > limite or (indice == limite and dia >= referencia.day)

    def reemplazada(self, fuente):
        """La fuente de estadística oficial que reemplaza a esta (una edición más nueva, `fuente --reemplaza`), o None."""
        return next((f for f in self.fuentes.values() if f.get("reemplaza") == fuente["id"]), None)

    def ventana(self, fuente):
        """Los meses de vigencia de una fuente según su clase (feedback #31): 60 para la estadística oficial y los
        estudios académicos (`--clase`), 18 para todo lo demás."""
        return int(self.criterios["vigencia_larga_meses" if fuente.get("clase") in CLASES_VIGENCIA
                                  else "vigencia_meses"])

    def vigente(self, fuente):
        """La regla de vigencia, la misma para la confianza y para la triangulación: una fuente sin fecha o publicada
        fuera de su ventana no es vigente y no cuenta en ninguna de las dos. Una fuente oficial (una política, una ley)
        rige mientras no la reemplacen: cuenta la fecha en que se consultó. La estadística oficial rige hasta que sale
        una edición más nueva, con el máximo de su ventana; un estudio académico, ese mismo máximo. Una fecha con solo
        el año cuenta desde el 1 de enero (la más antigua posible)."""
        fecha = fuente.get("publicada")
        if fuente.get("tipo") == "oficial":
            fecha = fuente.get("consultada") or fecha
        if not fecha or (fuente.get("clase") == "estadistica" and self.reemplazada(fuente)):
            return False
        return self.dentro(fecha, self.ventana(fuente))

    def reciente(self, fuente):
        """Vigente y de los últimos `vigencia_meses` meses: un hallazgo clave necesita al menos una así, aunque las
        demás sean estadística oficial o estudios académicos de vigencia larga."""
        fecha = fuente.get("publicada")
        if fuente.get("tipo") == "oficial":
            fecha = fuente.get("consultada") or fecha
        return bool(fecha) and self.vigente(fuente) and self.dentro(fecha, self.criterios["vigencia_meses"])

    def fuentes_de(self, ids):
        return [self.fuentes[i] for i in ids if i in self.fuentes]

    def grupos_editor(self):
        """Los grupos de independencia (feedback #74): {"raiz": {clave: raíz}, "nombres": {clave: texto}}. Parten de
        la regla de siempre (el autor o, sin él, el dominio) y solo juntan: las fuentes que describen un producto desde
        su editor (su ficha en cualquier tienda o país, su etiqueta de privacidad, su web, su nota de prensa) son un
        solo autor. Se juntan por la app en la URL de la tienda (`id=` de Google Play, `/id<n>` de App Store), por
        `fuente --editor` y por la fila de la matriz cuyas fichas son de una sola app por tienda. Las reseñas de
        usuarios (`--tipo usuario`) no se juntan con su ficha: son voces de usuarios, no del editor."""
        if self._editores is not None:
            return self._editores
        padre, nombres = {}, {}

        def raiz(clave):
            padre.setdefault(clave, clave)
            while padre[clave] != clave:
                padre[clave] = padre[padre[clave]]
                clave = padre[clave]
            return clave

        def unir(una, otra):
            primera, segunda = raiz(una), raiz(otra)
            if primera != segunda:
                padre[max(primera, segunda)] = min(primera, segunda)

        for fila in self.competidores.values():  # una fila con una sola app por tienda es un solo producto
            apps = {app_de_tienda(f.get("url", "")) for f in self.fuentes_de(fila.get("fuentes", []))} - {None}
            nombres["competidor:%s" % fila["id"]] = nombre_fila(fila)
            if len({tienda for tienda, _ in apps}) == len(apps):
                for app in apps:
                    unir(clave_app(app), "competidor:%s" % fila["id"])
        por_nombre = {normal(f.get("nombre", "")): f["id"] for f in self.competidores.values()}
        for fuente in self.fuentes.values():
            base = independencia(fuente)
            raiz(base)
            for clave, nombre in claves_editor(fuente):
                nombres.setdefault(clave, nombre)
                unir(base, clave)
                if clave.startswith("editor:") and clave[7:] in por_nombre:  # --editor con el nombre de una fila
                    unir(clave, "competidor:%s" % por_nombre[clave[7:]])
        self._editores = {"raiz": {clave: raiz(clave) for clave in list(padre)}, "nombres": nombres}
        return self._editores

    def independencia(self, fuente):
        """La clave de independencia de una fuente: la de siempre (`independencia`, el autor o el dominio), juntada
        con las demás fuentes de su mismo editor (feedback #74). Dos fuentes con la misma clave cuentan como una."""
        base = independencia(fuente)
        return self.grupos_editor()["raiz"].get(base, base)

    def editor_de(self, fuente):
        """El editor que junta a una fuente con otras ('C-1 (BebéNombres)', '«Ejemplo Apps»', 'la app com.ejemplo
        en Google Play'), o None si su grupo no tiene editor."""
        grupos = self.grupos_editor()
        clave = self.independencia(fuente)
        claves = [c for c, r in grupos["raiz"].items() if r == clave and c in grupos["nombres"]]
        for prefijo in ("competidor:", "editor:", "app:"):
            elegidas = sorted(c for c in claves if c.startswith(prefijo))
            if elegidas:
                return grupos["nombres"][elegidas[0]]
        return None

    def juntas_por_editor(self, ids):
        """Las fuentes vigentes de esos IDs que cuentan como un solo autor por su editor y no por la regla de siempre
        (feedback #74): [(IDs, editor)], para que `hallazgo` y `triangulacion` lo digan."""
        grupos = {}
        for fuente in self.fuentes_de(ids):
            if self.vigente(fuente):
                grupos.setdefault(self.independencia(fuente), []).append(fuente)
        return [([f["id"] for f in grupo], self.editor_de(grupo[0])) for grupo in grupos.values()
                if len({independencia(f) for f in grupo}) > 1]

    def reglas(self, hallazgo):
        """Las líneas cuyas reglas de triangulación sigue un hallazgo: la suya, las de los hallazgos que reúne
        (`hallazgo --reune`, feedback #66) y las de las líneas con reglas propias de las que vienen al menos la mitad de
        sus fuentes a favor (feedback #67), para que citar a mano las fuentes de otra línea no esquive ninguna."""
        return list(dict.fromkeys([hallazgo.get("linea")] + list(hallazgo.get("reglas") or [])
                                  + self.reglas_por_fuentes(hallazgo)))

    def reglas_por_fuentes(self, hallazgo):
        """Las líneas con reglas propias de triangulación (demanda, monetización, políticas) de las que vienen al menos
        la mitad de las fuentes a favor de un hallazgo de otra línea (feedback #67): un hallazgo de validación con las
        fuentes de la demanda sigue la regla de la demanda (una fuente medida, sin datos acumulados), igual que si las
        reuniera con `--reune`."""
        fuentes = self.fuentes_de(hallazgo.get("fuentes", []))
        return [linea for linea in LINEAS_CON_REGLAS if linea != hallazgo.get("linea") and fuentes
                and 2 * sum(1 for f in fuentes if f.get("linea") == linea) >= len(fuentes)]

    def contenidos(self, hallazgo):
        """Los hallazgos vigentes de otra línea cuyas fuentes a favor cita todas un hallazgo nuevo y que son al menos la
        mitad de las suyas (feedback #67): sus fuentes son las de ese hallazgo, así que lo reúne aunque no lo diga con
        `--reune`. No incluye los que ya reúne."""
        suyas = set(hallazgo.get("fuentes", []))
        ya = set(hallazgo.get("reune") or [])
        resultado = []
        for otro in self.hallazgos.values():
            de_otro = set(otro.get("fuentes", []))
            if otro["id"] != hallazgo.get("id") and otro.get("linea") != hallazgo.get("linea") \
                    and otro["id"] not in ya and de_otro and de_otro <= suyas and 2 * len(de_otro) >= len(suyas):
                resultado.append(otro)
        return resultado

    def acumulada(self, hallazgo, fuente):
        """En la demanda, un dato acumulado (descargas o valoraciones desde el lanzamiento) es contexto, no una señal
        actual: no cuenta para la confianza ni para triangular un hallazgo que sigue las reglas de esa línea (el suyo,
        uno que reúna uno suyo o uno con la mayoría de sus fuentes de la demanda)."""
        return bool(fuente.get("acumulado")) and "demanda" in self.reglas(hallazgo)

    def hasta_peldano(self, hallazgo, peldano, reglas=None):
        """La triangulación y la confianza de un hallazgo contando solo sus fuentes a favor vigentes (sin datos
        acumulados) de ese peldaño o de uno más cercano, o None si no tiene ninguna: la base de `evaluar`, que se queda
        con el mejor peldaño, y de `para_subir`, que mira el peldaño que permite el nivel buscado. `reglas`: las líneas
        cuyas reglas sigue, si ya se calcularon."""
        reglas = self.reglas(hallazgo) if reglas is None else reglas
        minimo = int(self.criterios["fuentes_minimas"])
        exige = next((linea for linea in reglas if linea in EXIGEN_MEDIDO), None)
        basta_oficial = any(linea in BASTA_OFICIAL for linea in reglas)
        grupos = {}
        for fuente in self.fuentes_de(hallazgo.get("fuentes", [])):
            if fuente["peldano"] <= peldano and self.vigente(fuente) and not self.acumulada(hallazgo, fuente):
                grupos.setdefault(self.independencia(fuente), []).append(fuente)
        if not grupos:
            return None
        cantidad = len(grupos)
        fuertes = sum(1 for grupo in grupos.values() if any(f["tipo"] != "opinion" for f in grupo))
        medido = any(f["tipo"] == "medido" for grupo in grupos.values() for f in grupo)
        reciente = any(self.reciente(f) for grupo in grupos.values() for f in grupo)
        # una norma vista solo en el extracto de un buscador cuenta como cualquier fuente, pero no basta sola: la
        # norma se lee en su página (feedback #82 b)
        oficiales = [f["id"] for grupo in grupos.values() for f in grupo if f["tipo"] == "oficial"
                     and not f.get("extracto")]
        por_oficial = basta_oficial and bool(oficiales)
        triangulado = (cantidad >= minimo and (medido or not exige) and reciente) or por_oficial
        if (triangulado and fuertes >= 2) or por_oficial:
            nivel = 3
        elif cantidad >= 2 and (fuertes >= 1 or cantidad >= minimo):
            nivel = 2
        else:
            nivel = 1
        return {"nivel": min(nivel, PELDANOS[peldano][1]), "triangulado": triangulado, "peldano": peldano,
                "independientes": cantidad, "fuertes": fuertes, "medido": medido, "reciente": reciente,
                "oficial": oficiales if por_oficial else [], "exige": exige}

    def evaluar(self, hallazgo):
        """La confianza de un hallazgo y su triangulación (reglas 2 y 3), con una sola regla de vigencia: las fuentes
        sin fecha o fuera de la ventana no cuentan para ninguna de las dos. Un hallazgo que solo tiene fuentes así queda
        en baja (su peso menor declarado), y la confianza alta exige estar triangulado. En la línea políticas, una
        fuente oficial y vigente basta sola: es la norma misma."""
        favor = self.fuentes_de(hallazgo.get("fuentes", []))
        minimo = int(self.criterios["fuentes_minimas"])
        reglas = self.reglas(hallazgo)
        exige = next((linea for linea in reglas if linea in EXIGEN_MEDIDO), None)
        basta_oficial = any(linea in BASTA_OFICIAL for linea in reglas)
        mejor = None
        for peldano in range(1, 7):
            hasta = self.hasta_peldano(hallazgo, peldano, reglas)
            if hasta is None:
                continue
            nivel, triangulado = hasta["nivel"], hasta["triangulado"]
            if mejor is None or (nivel, triangulado) > (mejor["nivel"], mejor["triangulado"]):
                mejor = {clave: hasta[clave] for clave in ("nivel", "triangulado", "peldano", "independientes",
                                                           "medido", "reciente", "oficial")}
        no_vigentes = [f["id"] for f in favor if not self.vigente(f)]
        acumuladas = [f["id"] for f in favor if self.vigente(f) and self.acumulada(hallazgo, f)]
        if mejor is None:
            mejor = {"nivel": 1 if favor else 0, "triangulado": False, "independientes": 0, "medido": False,
                     "reciente": False, "peldano": min([f["peldano"] for f in favor] or [6]), "oficial": []}
        contra = {self.independencia(f) for f in self.fuentes_de(hallazgo.get("en_contra", []))
                  if self.vigente(f)}
        calculada = mejor["nivel"]
        if contra and calculada:
            calculada = 1 if len(contra) >= mejor["independientes"] else max(1, calculada - 1)
        manual = hallazgo.get("confianza_manual")
        nivel = min(calculada, NIVELES.index(manual["nivel"])) if manual else calculada
        faltan = []  # lo que le falta para triangular (regla 2)
        if not mejor["triangulado"]:
            if mejor["independientes"] < minimo:
                faltante = minimo - mejor["independientes"]
                faltan.append("%s %s (tiene %d de %d)" % (
                    "falta" if faltante == 1 else "faltan", plural(faltante, "fuente independiente y vigente",
                                                                  "fuentes independientes y vigentes"),
                    mejor["independientes"], minimo))
            if exige and not mejor["medido"]:
                faltan.append("falta una fuente de tipo medido (línea %s)" % exige)
            if mejor["independientes"] and not mejor["reciente"]:
                faltan.append("falta una fuente de los últimos %s meses: las de vigencia larga (estadística oficial o "
                              "estudio académico) cuentan, pero una tiene que ser reciente" % self.criterios[
                                  "vigencia_meses"])
            if no_vigentes:
                faltan.append("%s sin fecha o fuera de su ventana de vigencia: no %s" % (
                    ", ".join(no_vigentes), "cuenta" if len(no_vigentes) == 1 else "cuentan"))
            if acumuladas:
                faltan.append("%s: %s (descargas o valoraciones desde el lanzamiento), contexto y no señal actual de "
                              "demanda: no %s" % (", ".join(acumuladas), "dato acumulado" if len(acumuladas) == 1
                                                  else "datos acumulados",
                                                  "cuenta" if len(acumuladas) == 1 else "cuentan"))
            if basta_oficial:
                extractos = [f["id"] for f in favor if f["tipo"] == "oficial" and f.get("extracto")]
                faltan.append("o una sola fuente oficial y vigente (la política o la ley misma, `--tipo oficial`)%s" % (
                    ": %s %s de un buscador, que no basta solo; abre la página y repite `fuente` con la misma URL "
                    "y sin --extracto" % (", ".join(extractos), "es un extracto" if len(extractos) == 1
                                          else "son extractos") if extractos else ""))
        sin_busqueda = not hallazgo.get("en_contra") and not hallazgo.get("sin_contra")
        mejor.update(nivel=nivel, calculada=calculada, exige_medido=bool(exige), contra=len(contra),
                     vencidas=len(no_vigentes),
                     no_vigentes=no_vigentes, acumuladas=acumuladas, faltan=faltan, sin_busqueda=sin_busqueda,
                     confianza=NIVELES[nivel])
        return mejor

    def para_subir(self, hallazgo, objetivo=None):
        """Lo que le falta a un hallazgo para llegar a una confianza (por defecto, la siguiente), con la regla de
        `evaluar` (feedback #70): [(clase, texto)], donde clase es 'manual', 'contra' o 'peldano' (lo que triangular no
        resuelve) o 'fuentes' (las que faltan en el peldaño que permite ese nivel). [] si ya llega. Los extractos de
        búsqueda cuentan para la confianza como cualquier fuente, así que no aparecen aquí."""
        evaluacion = self.evaluar(hallazgo)
        objetivo = min(3, evaluacion["nivel"] + 1) if objetivo is None else objetivo
        if evaluacion["nivel"] >= objetivo:
            return []
        faltan = []
        manual = hallazgo.get("confianza_manual")
        if manual and NIVELES.index(manual["nivel"]) < objetivo:
            faltan.append(("manual", "la confianza está bajada a mano a %s" % manual["nivel"]))
        contra = evaluacion["contra"]
        base = objetivo + (1 if contra else 0)  # la evidencia en contra le baja un nivel a la que dan las fuentes
        if contra:
            faltan.append(("contra", "%s en contra le baja un nivel%s" % (
                plural(contra, "fuente independiente", "fuentes independientes"),
                ": no llega a alta mientras pese" if base > 3 else ", así que para %s necesita confianza %s en las "
                "fuentes a favor" % (NIVELES[objetivo], NIVELES[base]))))
            base = min(base, 3)
        peldano = max(p for p in PELDANOS if PELDANOS[p][1] >= base)  # el más lejano que permite ese nivel
        cercanos = "1 o 2" if peldano == 2 else "1 a %d" % peldano
        if PELDANOS[evaluacion["peldano"]][1] < base:
            faltan.append(("peldano", "el peldaño %d, %s, llega como mucho a confianza %s: %s pide fuentes de peldaño "
                                      "%s" % (evaluacion["peldano"], PELDANOS[evaluacion["peldano"]][0],
                                              NIVELES[PELDANOS[evaluacion["peldano"]][1]], NIVELES[base], cercanos)))
        hasta = self.hasta_peldano(hallazgo, peldano) or {"independientes": 0, "fuertes": 0, "medido": False,
                                                          "reciente": False, "triangulado": False, "oficial": []}
        exige = next((linea for linea in self.reglas(hallazgo) if linea in EXIGEN_MEDIDO), None)
        lejanas = any(f["peldano"] > peldano and self.vigente(f) for f in self.fuentes_de(hallazgo.get("fuentes", [])))
        de_peldano = " de peldaño %s" % cercanos if lejanas else ""
        minimo = int(self.criterios["fuentes_minimas"])
        cantidad, fuertes = hasta["independientes"], hasta["fuertes"]
        meses = self.criterios["vigencia_meses"]
        if base == 3 and not hasta["oficial"]:  # alta: triangulado y con 2 fuentes que no son solo opinión
            medido = exige and not hasta["medido"] and not hasta["triangulado"]
            reciente = cantidad and not hasta["reciente"] and not hasta["triangulado"]
            if cantidad < minimo:
                con = (["una de tipo medido"] if medido else []) + (["una de los últimos %s meses" % meses]
                                                                    if reciente else []) + (
                    ["al menos 2 en total que no sean solo opinión (tiene %d)" % fuertes] if fuertes < 2 else [])
                faltan.append(("fuentes", "%s %s%s (tiene %d de %d)%s" % (
                    "falta" if minimo - cantidad == 1 else "faltan", plural(
                        minimo - cantidad, "fuente independiente y vigente", "fuentes independientes y vigentes"),
                    de_peldano, cantidad, minimo, ", con %s" % y_lista(con) if con else "")))
            else:
                if medido:
                    faltan.append(("fuentes", "falta una fuente de tipo medido%s (línea %s)" % (de_peldano, exige)))
                if reciente:
                    faltan.append(("fuentes", "falta una fuente%s de los últimos %s meses" % (de_peldano, meses)))
                if fuertes < 2:
                    faltan.append(("fuentes", "falta%s %s que no %s solo opinión (tiene %d de 2)" % (
                        "" if fuertes == 1 else "n", plural(2 - fuertes, "fuente independiente",
                                                            "fuentes independientes"),
                        "sea" if fuertes == 1 else "sean", fuertes)))
        elif base == 2 and cantidad < 2:
            faltan.append(("fuentes", "%s %s%s (tiene %d de 2)" % (
                "falta" if cantidad == 1 else "faltan", plural(2 - cantidad, "fuente independiente y vigente",
                                                               "fuentes independientes y vigentes"), de_peldano,
                cantidad)))
        elif base == 2 and fuertes < 1 and cantidad < minimo:
            faltan.append(("fuentes", "falta una fuente que no sea solo opinión, o llegar a %d fuentes independientes"
                           % minimo))
        elif base == 1 and not cantidad:
            faltan.append(("fuentes", "falta una fuente vigente a favor"))
        if contra and contra >= max(cantidad, minimo):  # con tantas en contra como a favor, queda en baja
            faltan.append(("contra", "más fuentes independientes a favor que en contra (tiene %d a favor y %d en "
                                     "contra)" % (cantidad, contra)))
        return faltan

    def etiqueta(self, hallazgo):
        """'confianza media · sin triangular': la confianza siempre con su triangulación, para que nunca se lean por
        separado."""
        evaluacion = self.evaluar(hallazgo)
        return "confianza %s · %s" % (evaluacion["confianza"], "triangulado" if evaluacion["triangulado"]
                                      else "sin triangular")

    def confianza_minima(self, ids):
        """La menor confianza de un grupo de hallazgos (0 = sin evidencia, si no hay ninguno)."""
        niveles = [self.evaluar(self.hallazgos[i])["nivel"] for i in ids if i in self.hallazgos]
        return min(niveles) if niveles else 0

    def fichas(self):
        """{URL normalizada: {C-…}}: las URL de las fuentes de cada fila de la matriz (la ficha de la tienda, casi
        siempre). Una URL que es de una sola fila la identifica (feedback #39)."""
        if getattr(self, "_fichas", None) is None:
            self._fichas = {}
            for fila in self.competidores.values():
                for fuente in self.fuentes_de(fila.get("fuentes", [])):
                    if fuente.get("url"):
                        self._fichas.setdefault(url_comparable(fuente["url"]), set()).add(fila["id"])
        return self._fichas

    def competidor(self, referencia):
        """Un competidor por su ID, por la URL de su ficha (si es de una sola fila) o por su nombre exacto; None si no
        tiene fila en la matriz."""
        referencia = str(referencia).strip()
        if referencia in self.competidores:
            return self.competidores[referencia]
        if referencia.startswith(("http://", "https://")):
            filas = self.fichas().get(url_comparable(referencia), set())
            return self.competidores[next(iter(filas))] if len(filas) == 1 else None
        buscado = normal(referencia)
        for item in self.competidores.values():
            if normal(item["nombre"]) == buscado:
                return item
        return None

    def referencias(self, hallazgo):
        """Las filas de la matriz que nombra un hallazgo y las referencias que no se pudieron enlazar: ([C-…], [texto]).
        Se enlaza por ID, por la URL de la ficha o por el nombre exacto; una referencia por un nombre que no coincide
        (la app citada con otro nombre) se enlaza por la URL de la ficha si una fuente del hallazgo es la ficha de una
        sola fila que el hallazgo no nombra ya (feedback #39)."""
        ids, sueltas = [], []
        for referencia in hallazgo.get("competidores", []):
            fila = self.competidor(referencia)
            if fila:
                ids.append(fila["id"])
            else:
                sueltas.append(referencia)
        if sueltas:
            por_url = []
            for fuente in self.fuentes_de(hallazgo.get("fuentes", [])):
                filas = self.fichas().get(url_comparable(fuente.get("url") or ""), set())
                if len(filas) == 1 and next(iter(filas)) not in ids + por_url:
                    por_url.append(next(iter(filas)))
            if len(por_url) == len(sueltas):  # una ficha por cada nombre que no coincide: se enlazan por la URL
                ids += por_url
                sueltas = []
        return list(dict.fromkeys(ids)), sueltas

    def con_traccion(self, competidor):
        """Tracción (feedback #30 y #37): descargas desde `traccion_descargas`, con la fuente de la fila, un respaldo
        institucional marcado (`competidor --respaldo`) o, si la fuente da valoraciones y no descargas (en App Store es
        la única señal pública), valoraciones desde `traccion_valoraciones`: tracción estimada. La nota de `--traccion`
        es contexto y no cuenta."""
        return bool(competidor.get("respaldo")) or (competidor.get("descargas") or 0) >= int(
            self.criterios["traccion_descargas"]) or self.por_valoraciones(competidor)

    def por_valoraciones(self, competidor):
        """True si la tracción se estima por valoraciones: la fila no tiene descargas y sus valoraciones llegan al
        umbral."""
        return not competidor.get("descargas") and (competidor.get("valoraciones") or 0) >= int(
            self.criterios["traccion_valoraciones"])

    def motivo_traccion(self, competidor):
        """Por qué una fila tiene tracción o no, en pocas palabras."""
        umbral = int(self.criterios["traccion_descargas"])
        descargas = competidor.get("descargas")
        if descargas and descargas >= umbral:
            return "%s descargas" % numero(descargas)
        if competidor.get("respaldo"):
            return "respaldo institucional: %s" % competidor["respaldo"]
        valoraciones, minimo = competidor.get("valoraciones"), int(self.criterios["traccion_valoraciones"])
        if self.por_valoraciones(competidor):
            return "tracción estimada por valoraciones: %s, sin descargas publicadas (umbral %s)" % (
                numero(valoraciones), numero(minimo))
        if descargas:
            return "%s descargas, bajo el umbral de %s" % (numero(descargas), numero(umbral))
        if valoraciones:
            return "%s valoraciones, bajo el umbral de %s" % (numero(valoraciones), numero(minimo))
        return "sin descargas, valoraciones ni respaldo registrados"

    def sustitutos(self):
        """Las filas de la matriz que dicen cómo se resuelve hoy la necesidad sin una app de este tipo (peldaño 4)."""
        return [c for c in self.competidores.values() if c.get("peldano") == 4]

    def sustitutos_fuertes(self):
        """Los sustitutos gratuitos o nativos que ya resuelven la necesidad: cada diferenciador tiene que superarlos."""
        return [c for c in self.sustitutos() if c.get("sustituto") in ("nativo", "gratuito") and c.get("resuelve") == "si"]

    def rivales(self):
        """Lo que cada diferenciador tiene que superar: la alternativa gratis más fuerte que marcó la sesión 1a
        (`competidor --rival`, sea sustituto o competidor directo) y los sustitutos gratuitos o nativos que ya
        resuelven la necesidad. Con tiendas en el objetivo, solo los que son rivales de alguna de ellas (feedback
        #83): el rival de una tienda que se quitó del objetivo ya no cuenta. Si ninguno lo es, todos, y la puerta dice
        qué tienda se quedó sin rival."""
        marcados = [c for c in self.competidores.values() if c.get("rival")]
        todos = marcados + [c for c in self.sustitutos_fuertes() if c not in marcados]
        tiendas = (self.objetivo or {}).get("tiendas") or []
        de_tiendas = [c for c in todos if any(c in self.rivales_de_tienda(t) for t in tiendas)]
        return de_tiendas if tiendas and de_tiendas else todos


    def rival_pendiente(self):
        """True si nadie marcó la alternativa gratis más fuerte ni dijo que no la hay (`competidor --sin-rival`, para
        todas las tiendas o para alguna)."""
        return not self.rivales() and not self.sin_rival and not self.sin_rival_tiendas

    @staticmethod
    def en_tienda(fila, tienda):
        return fila_en_tienda(fila, tienda)

    def rivales_de_tienda(self, tienda):
        """Los rivales de una tienda del objetivo (feedback #80): la alternativa gratis más fuerte que la 1a marcó para
        esa tienda (`competidor --rival --tienda`) o, si no marcó ninguna, la marcada para todas (`--rival`) si está
        en ella; y los sustitutos gratuitos o nativos que ya resuelven la necesidad y están en ella."""
        clave = normal(tienda)
        marcados = [c for c in self.competidores.values() if c.get("rival")]
        propios = [c for c in marcados if clave in [normal(t) for t in c.get("rival_tiendas") or []]]
        if not propios:
            propios = [c for c in marcados if not c.get("rival_tiendas") and self.en_tienda(c, tienda)]
        return propios + [c for c in self.sustitutos_fuertes() if c not in propios and self.en_tienda(c, tienda)]

    def tiendas_sin_rival(self):
        """Las tiendas del objetivo que se quedaron sin rival (feedback #80): ni una alternativa gratis marcada que
        esté en ella, ni un sustituto fuerte que esté en ella, ni `competidor --sin-rival --tienda`. Vacío sin
        objetivo, sin ningún rival marcado (lo dice `rival_pendiente`) o con `--sin-rival` para todas."""
        if not self.objetivo or self.rival_pendiente() or self.sin_rival:
            return []
        sin = {normal(t) for t in self.sin_rival_tiendas}
        return [t for t in self.objetivo["tiendas"] if normal(t) not in sin and not self.rivales_de_tienda(t)]


    def texto_tiendas_sin_rival(self, tiendas, con_tienda=None):
        """'C-1 (…), el rival marcado, no está en Google Play (plataformas: ios)': por qué cada tienda se quedó sin
        rival; con varias, cada una con su nombre delante ('Google Play: …')."""
        con_tienda = len(tiendas) > 1 if con_tienda is None else con_tienda
        marcados = [c for c in self.competidores.values() if c.get("rival")]
        partes = []
        for tienda in tiendas:
            fuera = [c for c in marcados if not self.en_tienda(c, tienda)]
            partes.append("%s%s" % (nombre_tienda(tienda) + ": " if con_tienda else "", "; ".join(
                "%s, el rival marcado, no está en %s (plataformas: %s)" % (
                    nombre_fila(c), nombre_tienda(tienda), ", ".join(c.get("plataformas") or [])) for c in fuera)
                if fuera else "ninguna alternativa gratis marcada para esa tienda"))
        return "; ".join(partes)


    def hallazgos_de(self, diferenciador):
        """Los hallazgos de un diferenciador y los de sus comparaciones con el rival, sin repetir."""
        ids = list(diferenciador.get("hallazgos", []))
        for comparacion in (diferenciador.get("frente") or {}).values():
            ids += [i for i in comparacion.get("hallazgos", []) if i not in ids]
        return ids


    def bloqueos(self, objetivo=None):
        """{tienda: [hallazgos]}: las tiendas del objetivo que nombran la categoría o la rechazan (`hallazgo --bloquea`).
        En esa tienda el riesgo de políticas es 1, salvo una mitigación escrita."""
        tiendas = [normal(t) for t in (objetivo or {}).get("tiendas") or []]
        resultado = {}
        for hallazgo in self.hallazgos.values():
            for tienda in hallazgo.get("bloquea", []):
                if objetivo is None or normal(tienda) in tiendas:
                    resultado.setdefault(tienda, []).append(hallazgo["id"])
        return resultado

    def estado(self, diferenciador):
        """'evidencia' (sus hallazgos en confianza media o alta), 'baja' (con hallazgos en confianza baja) o 'apuesta'
        (apuesta de diseño: sin evidencia todavía, con su métrica y su umbral para medirla después del lanzamiento)."""
        if diferenciador.get("apuesta"):
            return "apuesta"
        return "evidencia" if self.confianza_minima(diferenciador.get("hallazgos", [])) >= 2 else "baja"


    def principal(self):
        return next((d for d in self.diferenciadores.values() if d.get("principal")), None)


def independencia(fuente):
    """Dos fuentes son independientes si son de autor distinto; sin autor, cuenta el dominio. Es la regla de siempre:
    `Registro.independencia` la junta además por editor (feedback #74)."""
    return normal(fuente.get("autor") or "") or fuente["dominio"]


TIENDAS_APP = {"google-play": "Google Play", "app-store": "App Store"}
# La tienda del objetivo de cada plataforma de la matriz (`competidor --plataformas`), para saber si el rival está en
# cada tienda (feedback #80). Una tienda que no está aquí (otra tienda de Android, por ejemplo) no se puede juzgar.
TIENDA_DE_PLATAFORMA = {"android": "googleplay", "ios": "appstore", "web": "web"}


def fila_en_tienda(fila, tienda):
    """True si una fila de la matriz está en esa tienda del objetivo según sus plataformas (`competidor --plataformas`:
    android es Google Play, ios App Store), o si no se puede saber: una fila sin plataformas (un sustituto como el grupo
    de chat, por ejemplo) o una tienda que ninguna plataforma nombra cuentan como presentes (feedback #80)."""
    tiendas = {TIENDA_DE_PLATAFORMA[normal(p)] for p in fila.get("plataformas") or []
               if normal(p) in TIENDA_DE_PLATAFORMA}
    return not tiendas or normal(tienda) not in TIENDA_DE_PLATAFORMA.values() or normal(tienda) in tiendas


def nombre_tienda(tienda):
    """'google-play' → 'Google Play'; una tienda sin nombre conocido, tal cual."""
    return next((nombre for clave, nombre in TIENDAS_APP.items() if normal(clave) == normal(tienda)), tienda)


def app_de_tienda(url):
    """La app de una ficha de tienda, ('google-play', 'com.ejemplo.app') o ('app-store', '123456'), o None: el `id=`
    de una ficha de Google Play (también su seguridad de los datos, `datasafety`), el `/id<n>` de una de App Store o
    el `id=` de una sola app en su API pública (`itunes.apple.com/lookup`), en cualquier país. La página de un
    desarrollador o una consulta de varias apps no es la de una app."""
    try:
        partes = urlsplit(str(url or ""))
    except ValueError:
        return None
    dominio = partes.netloc.lower()
    dominio = dominio[4:] if dominio.startswith("www.") else dominio
    if dominio == "play.google.com" and re.search(r"/store/apps/(details|datasafety)\b", partes.path):
        paquete = (parse_qs(partes.query).get("id") or [""])[0].strip()
        if re.match(r"^[A-Za-z][\w]*(\.[\w]+)+$", paquete):
            return "google-play", paquete.lower()
    if dominio in ("apps.apple.com", "itunes.apple.com") and "/app/" in partes.path:
        numero_app = re.search(r"/id(\d+)", partes.path)
        if numero_app:
            return "app-store", numero_app.group(1)
    if dominio == "itunes.apple.com" and partes.path.rstrip("/").endswith("/lookup"):  # la API pública, de una app
        consulta = (parse_qs(partes.query).get("id") or [""])[0].strip()
        if consulta.isdigit():
            return "app-store", consulta
    return None


def clave_app(app):
    return "app:%s:%s" % app


def claves_editor(fuente):
    """Las claves de editor de una fuente, [(clave, nombre)] (feedback #74): `--editor` (un nombre o una fila de la
    matriz, C-…) y la app de su URL de tienda. Una reseña de usuarios (`--tipo usuario`) no tiene: es la voz de sus
    usuarios, no la del editor, aunque se lea en la ficha."""
    if fuente.get("tipo") == "usuario":
        return []
    claves = []
    editor = (fuente.get("editor") or "").strip()
    if re.match(r"^C-\d+$", editor):
        claves.append(("competidor:%s" % editor, editor))
    elif editor and normal(editor):
        claves.append(("editor:%s" % normal(editor), "«%s»" % editor))
    app = app_de_tienda(fuente.get("url"))
    if app:
        claves.append((clave_app(app), "la app %s en %s" % (app[1], TIENDAS_APP[app[0]])))
    return claves


def nombre_fila(fila):
    """'C-4 (Linterna del sistema)': una fila de la matriz con su nombre."""
    return "%s (%s)" % (fila["id"], fila.get("nombre", ""))


def texto_sustituto(fila):
    """'C-4 (Linterna del sistema), viene con el sistema y resuelve la necesidad'."""
    return "%s, %s y %s" % (nombre_fila(fila), SUSTITUTOS.get(fila.get("sustituto"), "sin evaluar"),
                            RESUELVE.get(fila.get("resuelve"), "sin evaluar si resuelve la necesidad"))


def texto_rivales(rivales):
    """'C-2 (PlantaPlus)': los rivales a superar, por nombre."""
    return "; ".join(nombre_fila(c) for c in rivales)


def unir(textos, conector):
    textos = list(textos)
    return textos[0] if len(textos) == 1 else "%s %s %s" % (", ".join(textos[:-1]), conector, textos[-1])


def texto_bloqueos(bloqueos):
    """'App Store nombra o rechaza la categoría (H-POL-2)'."""
    return "; ".join("%s nombra o rechaza la categoría (%s)" % (nombre_tienda(tienda), ", ".join(ids))
                     for tienda, ids in sorted(bloqueos.items()))


def abrir(args):
    carpeta = resolver_carpeta(args)
    producto = cargar(carpeta)
    return carpeta, producto, Registro(carpeta, producto["criterios"])


def tipo_de(producto):
    return (producto.get("tipo") or {}).get("valor")


def tipo_provisional(producto):
    """True si el tipo es el provisional de la sesión 0, que la sesión 1a todavía no confirmó."""
    return bool((producto.get("tipo") or {}).get("provisional"))


def texto_tipo(producto):
    """'nueva', 'nueva (provisional: la confirma 1a)' o 'sin registrar'."""
    tipo = tipo_de(producto)
    if not tipo:
        return "sin registrar"
    return "%s (provisional: la confirma 1a)" % tipo if tipo_provisional(producto) else tipo


def presupuesto_de(producto):
    return PRESUPUESTO_NUEVA if tipo_de(producto) == "nueva" else PRESUPUESTO


def presupuesto_reapertura(producto):
    """El presupuesto propio de cada reapertura de una línea: la mitad del original, redondeada hacia arriba (#34)."""
    return {clave: int(math.ceil(valor * REAPERTURA)) for clave, valor in presupuesto_de(producto).items()}


def tipo_al_cerrar(producto, sesion):
    """El tipo de idea con el que trabajó una sesión cerrada: el que anotó `cerrar` o, en un registro anterior, el que
    estaba registrado antes de su cierre (None si no había ninguno)."""
    datos = producto["sesiones"].get(sesion) or {}
    if "tipo" in datos:
        return datos["tipo"]
    cierre = datos.get("cerrada") or ""
    vigente_ = None
    for tipo in list(producto.get("tipo_historial") or []) + [producto.get("tipo")]:
        if tipo and tipo.get("fecha", "") < cierre:
            vigente_ = tipo["valor"]
    return vigente_


def a_revisar_por_tipo(producto, registro):
    """Las líneas cerradas que trabajaron con otro tipo de idea (o sin ninguno) y no tienen fuentes de los peldaños
    que pide el tipo de hoy (feedback #28): [(sesión, tipo con el que trabajó, peldaños que faltan)]. Una que ya subió
    por la escalera (o que ya trabajó con competencia) no se marca: no hace falta repetirla."""
    tipo = tipo_de(producto)
    if not tipo:
        return []
    resultado = []
    for sesion, por_analogia in PELDANOS_POR_TIPO.items():
        if not cerrada(producto, sesion):
            continue
        antes = tipo_al_cerrar(producto, sesion)
        if (antes == "nueva") == (tipo == "nueva") and antes is not None:
            continue
        if antes is None and tipo != "nueva":
            continue  # sin tipo se investigaba como si hubiera competencia: es lo que pide una idea existente
        peldanos = por_analogia if tipo == "nueva" else PELDANOS_CON_COMPETENCIA
        linea = next(nombre for nombre, (_, de_sesion) in LINEAS.items() if de_sesion == sesion)
        if not any(f["linea"] == linea and f["peldano"] in peldanos for f in registro.fuentes.values()):
            resultado.append((sesion, antes, peldanos))
    return resultado


def texto_revisar(revisar):
    """'1c (cerró sin tipo registrado; le faltan los peldaños 4 y 5)'."""
    return "; ".join("%s (cerró %s y no tiene fuentes de los peldaños %s)" % (
        sesion, "como idea %s" % antes if antes else "sin tipo registrado", y_lista(str(n) for n in peldanos))
        for sesion, antes, peldanos in revisar)


# Los estados de un diferenciador (references/diferenciacion.md): con evidencia (hallazgos en confianza media o alta),
# con evidencia en confianza baja, o apuesta de diseño (sin evidencia todavía, con su métrica y su umbral).
ESTADOS_DIFERENCIADOR = {"evidencia": "con evidencia", "baja": "con evidencia en confianza baja",
                         "apuesta": "apuesta de diseño"}
# De dónde sale el valor agregado (la 2a): no solo de las quejas
ORIGENES_VALOR = {"recorrido": "el recorrido del usuario", "momento": "un momento emocional",
                  "sin-competencia": "una función que ninguna app tiene", "queja": "quejas y pedidos",
                  "otra-categoria": "una idea de otra categoría", "segmento": "un segmento desatendido",
                  "ventaja": "una ventaja del dueño"}


def y_lista(elementos, conector="y"):
    """['D-1', 'D-5', 'D-6'] → 'D-1, D-5 y D-6' (o 'D-1, D-5 o D-6')."""
    elementos = list(elementos)
    if len(elementos) <= 1:
        return "".join(elementos)
    return "%s %s %s" % (", ".join(elementos[:-1]), conector, elementos[-1])


def texto_meta(producto):
    """'ingreso neto de 300 USD al mes (referencial)' o 'sin meta de ingresos (opcional)'. Nunca decide una puerta."""
    criterios = producto["criterios"]
    meta = float(criterios.get("meta_ingresos_mes") or 0)
    if not meta:
        return "sin meta de ingresos (opcional)"
    return "meta de %s %s al mes (referencial)" % (numero(meta), criterios["moneda"])


# ---------------------------------------------------------------------------------------------------------------
# Cobertura por mercado, idioma y tienda

def objetivo_de(producto):
    """{"mercados": [...], "idiomas": [...], "tiendas": [...]} de la sesión 0, o None si no está registrado."""
    objetivo = producto.get("objetivo")
    if not objetivo or any(objetivo.get(d) is None for d in DIMENSIONES):
        return None
    return objetivo


def cobertura(producto, registro, solo=None):
    """{línea: [(dimensión, valor, estado, detalle)]}, con estado 'fuentes' (ids), 'vacio' (el registro) o 'falta'.
    Una fuente cubre un valor si es de esa línea y lo lleva en sus etiquetas; un vacío registrado lo deja explicado."""
    objetivo = objetivo_de(producto)
    if objetivo is None:
        return None
    resultado = {}
    for linea, dimensiones in COBERTURA_LINEAS.items():
        if solo and linea != solo:
            continue
        filas = []
        for dimension in dimensiones:
            for valor in objetivo[dimension]:
                buscado = normal(valor)
                fuentes = [f["id"] for f in registro.fuentes.values() if f["linea"] == linea
                           and buscado in [normal(v) for v in f.get(dimension, [])]]
                vacio = next((v for v in registro.vacios.values() if v["linea"] == linea
                              and v["dimension"] == dimension and normal(v["valor"]) == buscado), None)
                if fuentes:
                    filas.append((dimension, valor, "fuentes", fuentes))
                elif vacio:
                    filas.append((dimension, valor, "vacio", vacio))
                else:
                    filas.append((dimension, valor, "falta", None))
        resultado[linea] = filas
    # Un vacío también se registra en una línea o una dimensión que no lo pide (la tienda en monetización, por ejemplo):
    # queda a la vista junto con la cobertura que sí se pide, salvo que una fuente de esa línea ya lo cubra.
    for vacio in registro.vacios.values():
        linea, dimension = vacio["linea"], vacio["dimension"]
        if (solo and linea != solo) or dimension in COBERTURA_LINEAS.get(linea, ()) or dimension not in DIMENSIONES:
            continue  # un vacío por peldaño no es de cobertura: lo cuenta `conteo_peldanos`
        cubierto = any(f["linea"] == linea and normal(vacio["valor"]) in [normal(v) for v in f.get(dimension, [])]
                       for f in registro.fuentes.values())
        if not cubierto:
            resultado.setdefault(linea, []).append((dimension, vacio["valor"], "vacio", vacio))
    return resultado


def fuentes_que_cubren(registro, linea, dimension, valor):
    """Los IDs de las fuentes de la línea que llevan ese mercado, idioma o tienda en sus etiquetas."""
    buscado = normal(valor)
    return [f["id"] for f in registro.fuentes.values() if f["linea"] == linea
            and buscado in [normal(v) for v in f.get(dimension, [])]]


def vacios_parciales(registro, lineas=None, motivo=None):
    """Los vacíos de un mercado, idioma o tienda que ya tiene fuentes en su línea (feedback #51): [(vacío, [S-…])].
    La cobertura los da por cubiertos (no son huecos ni cambian ningún veredicto), pero lo que dice el vacío (no se
    pudo leer Reddit en español, por ejemplo) sigue sin fuentes: se muestran junto a la cobertura para que no se
    pierdan. Con `lineas` o `motivo`, solo los de esas líneas o ese motivo."""
    parciales = []
    for vacio in registro.vacios.values():
        linea, dimension = vacio["linea"], vacio["dimension"]
        if dimension not in DIMENSIONES or (lineas is not None and linea not in lineas) or (
                motivo and vacio["motivo"] != motivo):
            continue  # un vacío por peldaño no es de cobertura
        fuentes = fuentes_que_cubren(registro, linea, dimension, vacio["valor"])
        if fuentes:
            parciales.append((vacio, fuentes))
    return parciales


def texto_corto(texto, maximo=80):
    """El texto en una línea y, si pasa de `maximo` caracteres, cortado en un límite de palabra con «…» (feedback #79
    b): nunca a mitad de palabra. Una sola palabra más larga que el máximo se corta igual."""
    texto = " ".join(str(texto).split())
    if len(texto) <= maximo:
        return texto
    corte = texto[:maximo]  # con el carácter siguiente, para saber si el corte cae justo entre dos palabras
    espacio = corte.rfind(" ")
    corte = corte[:espacio] if espacio > 0 else texto[:maximo - 1]
    return corte.rstrip(" ,;:.(—–-") + "…"


def texto_parcial(vacio):
    """'⚠ vacío parcial V-VOZ-1 (límite de las herramientas): no se pudo leer Reddit en español'."""
    return "⚠ vacío parcial %s (%s): %s" % (vacio["id"], motivo_vacio(vacio), texto_corto(vacio["texto"]))


def lineas_de(sesiones):
    """Las líneas de investigación que escriben esas sesiones (la 1d escribe monetizacion); [] si ninguna lo es."""
    return [linea for linea, (_, sesion) in LINEAS.items() if sesion in sesiones]


# ---------------------------------------------------------------------------------------------------------------


def motivo_vacio(vacio):
    """'se buscó y no hay', o 'se buscó en tiendas y foros y no hay' con `vacio --buscadas` (feedback #82 c): un
    peldaño sin resultados dice dónde se buscó, para no decir «se buscó» de lo que no se buscó."""
    if vacio.get("motivo") == "sin-resultados" and vacio.get("buscadas"):
        return "se buscó en %s y no hay" % vacio["buscadas"]
    return MOTIVOS_VACIO[vacio["motivo"]]


def texto_vacio(vacio):
    return "%s · %s %s (%s, %s): %s" % (vacio["linea"], DIMENSIONES.get(vacio["dimension"], "peldaño"),
                                        vacio["valor"], motivo_vacio(vacio), vacio["id"], vacio["texto"])


# Los vacíos por peldaño (`vacio --peldano`) según su motivo (feedback #56): solo `sin-resultados` es lo buscado sin
# resultado; un peldaño que las herramientas no pudieron leer, o que quedó sin buscar por el presupuesto, se dice tal cual.
VACIOS_PELDANO = (("sin_resultado", "sin-resultados", "buscado sin resultado"),
                  ("sin_leer", "herramienta", "sin leer por límite de las herramientas"),
                  ("sin_buscar", "presupuesto", "sin buscar por falta de presupuesto"))


def conteo_peldanos(registro):
    """Los hallazgos por peldaño de la escalera (feedback #32), vigentes (con al menos una fuente vigente) y vencidos,
    y los vacíos por peldaño (`vacio --peldano`) según su motivo (feedback #56): {peldaño: {"vigentes", "vencidos",
    "sin_resultado", "sin_leer", "sin_buscar", "no_buscado"}}. Un peldaño sin hallazgos ni vacíos registrados no se
    buscó (feedback #28)."""
    claves = {motivo: clave for clave, motivo, _ in VACIOS_PELDANO}
    conteo = {n: dict({"vigentes": 0, "vencidos": 0, "no_buscado": False}, **{c: [] for c, _, _ in VACIOS_PELDANO})
              for n in PELDANOS}
    for hallazgo in registro.hallazgos.values():
        evaluacion = registro.evaluar(hallazgo)
        conteo[evaluacion["peldano"]]["vigentes" if evaluacion["independientes"] else "vencidos"] += 1
    for vacio in registro.vacios.values():
        if vacio["dimension"] == "peldano":
            conteo[int(vacio["valor"])][claves.get(vacio["motivo"], "sin_resultado")].append(vacio["id"])
    for datos in conteo.values():
        datos["no_buscado"] = not (datos["vigentes"] or datos["vencidos"] or any(
            datos[c] for c, _, _ in VACIOS_PELDANO))
    return conteo


def texto_vacios_peldano(datos, separador=", "):
    """'buscado sin resultado (V-DEM-2), sin leer por límite de las herramientas (V-DEM-3)': cada vacío del peldaño
    con lo que de verdad pasó (feedback #56)."""
    return separador.join("%s (%s)" % (texto, ", ".join(datos[clave])) for clave, _, texto in VACIOS_PELDANO
                          if datos[clave])


def texto_peldanos(conteo):
    """'1 · directo: 14 (12 vigentes, 2 vencidos) · 4 · sustituto: no buscado · …'."""
    partes = []
    for peldano, datos in sorted(conteo.items()):
        nombre = "%d · %s" % (peldano, PELDANOS[peldano][0])
        if datos["no_buscado"]:
            partes.append("%s: no buscado" % nombre)
            continue
        total = datos["vigentes"] + datos["vencidos"]
        texto = "%s: %d (%s, %s)" % (nombre, total, plural(datos["vigentes"], "vigente"),
                                     plural(datos["vencidos"], "vencido"))
        vacios = texto_vacios_peldano(datos)
        if vacios:
            texto += ", " + vacios
        partes.append(texto)
    return " · ".join(partes)


# ---------------------------------------------------------------------------------------------------------------
# Modelos: el nombre concreto de cada nivel y el comando que abre el chat (references/modelos.md)

def modelo_de(producto, nivel):
    return str((producto.get("modelos") or {}).get(nivel) or MODELOS[nivel])


def id_modelo(nombre, herramienta):
    """El id de un modelo en una herramienta: "Sonnet 5.5" → claude-sonnet-5-5 en Claude Code y claude-sonnet-5.5 en
    GitHub Copilot CLI. Un nombre que ya es un id (sin espacios ni mayúsculas) va tal cual."""
    nombre = nombre.strip()
    if re.match(r"^[a-z0-9][\w.:\[\]-]*$", nombre):
        return nombre
    palabras = nombre.lower().split()
    if palabras and palabras[0] in FAMILIAS_CLAUDE:
        palabras = ["claude"] + palabras
    texto = "-".join(palabras)
    return texto.replace(".", "-") if herramienta == "claude" else texto


def abrir_chat(producto, carpeta, nivel):
    """El comando que abre un chat nuevo con el modelo y el esfuerzo del nivel, según la herramienta anotada con
    `modelos --herramienta`; None si no hay ninguna anotada."""
    herramienta = producto.get("herramienta") or {}
    clave, propio = herramienta.get("clave"), herramienta.get("comando")
    if not clave:
        return None
    esfuerzo = ESFUERZO_CLI[ESFUERZO[nivel]]
    if clave == "otra":
        if not propio:
            return None
        comando = propio.replace("{modelo}", shlex.quote(modelo_de(producto, nivel)))
    else:
        plantilla_cli = propio or dict((c, t) for c, _, t in HERRAMIENTAS_CHAT)[clave]
        comando = plantilla_cli.replace("{modelo}", shlex.quote(id_modelo(modelo_de(producto, nivel), clave)))
    return "cd %s && %s" % (shlex.quote(str(carpeta.parent)), comando.replace("{esfuerzo}", esfuerzo))


def texto_modelo(producto, nivel):
    return "Modelo: %s · Esfuerzo: %s" % (modelo_de(producto, nivel), ESFUERZO[nivel])


# ---------------------------------------------------------------------------------------------------------------
# Tablas de Markdown (03-validacion.md y 04-prd.md)

def tablas(texto):
    """Las tablas de un Markdown, fuera de los bloques de código y de los comentarios: [(encabezados, filas)]."""
    texto = re.sub(r"```.*?```", "", texto, flags=re.S)
    texto = re.sub(r"<!--.*?-->", "", texto, flags=re.S)
    resultado, actual = [], None
    for linea in texto.splitlines() + [""]:
        linea = linea.strip()
        if linea.startswith("|"):
            celdas = [celda.strip() for celda in linea.strip("|").split("|")]
            if actual is None:
                actual = [celdas, []]
            elif not all(re.match(r"^:?-{2,}:?$", celda) for celda in celdas):
                actual[1].append(celdas)
        elif actual is not None:
            resultado.append(actual)
            actual = None
    return resultado


def tabla(texto, *columnas):
    """Las filas de la primera tabla que tiene esas columnas, como diccionarios por encabezado normalizado."""
    for encabezados, filas in tablas(texto):
        claves = [normal(e) for e in encabezados]
        if all(any(clave.startswith(normal(col)) for clave in claves) for col in columnas):
            return [dict(zip(claves, fila + [""] * (len(claves) - len(fila)))) for fila in filas]
    return None


def celda(fila, columna):
    """El valor de una columna por el comienzo de su encabezado; '' si está vacía o es un guion."""
    buscada = normal(columna)
    valor = next((v for clave, v in fila.items() if clave.startswith(buscada)), "")
    return "" if valor.strip() in ("", "-", "—", "–") or PENDIENTE in valor else valor.strip()


def afirmativo(valor):
    return normal(valor) in ("si", "s", "x", "yes", "mvp")


def leer_md(carpeta, relativo):
    ruta = carpeta / relativo
    return ruta.read_text(encoding="utf-8") if ruta.is_file() else ""


def hipotesis(carpeta, registro):
    """La tabla de hipótesis críticas de 03-validacion.md, con la confianza que calcula el script: la menor de sus
    hallazgos clave o, si no cita ninguno, de todos."""
    filas = tabla(leer_md(carpeta, "03-validacion.md"), "id", "hipotesis", "hallazgos", "veredicto")
    if filas is None:
        return None
    resultado = []
    for fila in filas:
        identificador = (re.findall(r"HIP-\d+", celda(fila, "id")) or [""])[0]
        if not identificador:
            continue
        hallazgos = re.findall(r"H-[A-Z]{3}-\d+", celda(fila, "hallazgos"))
        # la confianza de la fila es la de sus hallazgos clave (`--critico`; feedback #66): un hallazgo que solo
        # complementa no la baja. Sin ninguno clave, la menor de todos.
        claves = [h for h in hallazgos if (registro.hallazgos.get(h) or {}).get("critico")]
        veredicto = normal(celda(fila, "veredicto"))
        resultado.append({
            "id": identificador, "texto": celda(fila, "hipotesis"), "hallazgos": hallazgos,
            "desconocidos": [h for h in hallazgos if h not in registro.hallazgos],
            "nivel": registro.confianza_minima(claves or hallazgos), "claves": claves,
            "contra": celda(fila, "encontra"),
            "diferenciador": (re.findall(r"D-\d+", celda(fila, "diferenciador")) or [""])[0],
            "veredicto": {"sostenida": "sostenida", "debil": "débil", "refutada": "refutada"}.get(veredicto, ""),
            "riesgosa": afirmativo(celda(fila, "masriesgosa")), "metrica": celda(fila, "metrica"),
            # la corrección del pre-mortem: qué cambia si la hipótesis falla. Una refutada sin ella es el motivo K5
            "correccion": celda(fila, "correccion"),
        })
    return resultado


def sostenida(fila):
    """Una hipótesis sostenida con confianza media o alta: lo que piden «sobrevive» y el 🟢 de las puertas 2 y 3."""
    return fila["veredicto"] == "sostenida" and fila["nivel"] >= 2


def problemas_validacion(filas, principal=None):
    """Lo que le falta a la tabla de hipótesis para poder cerrar la sesión 3. Con un diferenciador principal, una
    hipótesis lo pone a prueba (feedback #63): sin ella, la puerta 2 no sabría si sobrevive."""
    if not filas:
        return ["03-validacion.md no tiene filas en la tabla de hipótesis (ID, Hipótesis, Hallazgos, En contra, "
                "Diferenciador, Veredicto, Más riesgosa, Métrica y umbral)"]
    problemas = []
    for fila in filas:
        if not fila["veredicto"]:
            problemas.append("%s: el veredicto debe ser sostenida, débil o refutada" % fila["id"])
        if not fila["hallazgos"]:
            problemas.append("%s: no cita ningún hallazgo (H-…)" % fila["id"])
        if fila["desconocidos"]:
            problemas.append("%s: cita hallazgos que no existen: %s" % (fila["id"], ", ".join(fila["desconocidos"])))
        if not fila["contra"]:
            problemas.append("%s: falta la evidencia en contra (o qué se buscó, si no apareció nada)" % fila["id"])
        if fila["veredicto"] == "sostenida" and fila["nivel"] < 2:
            problemas.append("%s: figura como sostenida, pero su confianza es %s: va como débil"
                             % (fila["id"], NIVELES[fila["nivel"]]))
    riesgosas = [fila["id"] for fila in filas if fila["riesgosa"]]
    if len(riesgosas) != 1:
        problemas.append("marca exactamente una hipótesis como la más riesgosa (hay %d)" % len(riesgosas))
    elif not next(f for f in filas if f["riesgosa"])["metrica"]:
        problemas.append("%s, la más riesgosa, lleva su métrica y su umbral: el PRD la pone a prueba después del "
                         "lanzamiento" % riesgosas[0])
    if principal and not any(fila["diferenciador"] == principal["id"] for fila in filas):
        problemas.append("ninguna hipótesis pone a prueba el diferenciador principal (%s): agrega la suya, con %s en "
                         "la columna Diferenciador (siempre va la del principal)" % (principal["id"], principal["id"]))
    return problemas


def criterios_aceptacion(texto):
    """Los criterios de aceptación de cada historia de 04-prd.md (feedback #44): {F-…: cantidad}. Una historia empieza
    en un título con su ID (`### F-01`); sus criterios son las viñetas que siguen a «Criterios de aceptación» hasta el
    campo siguiente (`- **…**`) o el título siguiente. El texto de plantilla no cuenta."""
    conteo, actual, dentro = {}, None, False
    for linea in (texto or "").splitlines():
        if re.match(r"^\s*#{1,6}\s", linea):
            encontrado = re.findall(r"F-\d+", linea)
            actual, dentro = (encontrado[0] if encontrado else None), False
            if actual:
                conteo.setdefault(actual, 0)
            continue
        if not actual:
            continue
        marca = re.match(r"^\s*[-*]?\s*\*{0,2}criterios de aceptaci[oó]n\*{0,2}\s*:?\s*\*{0,2}\s*(.*)$", linea, re.I)
        if marca:
            dentro = True
            resto = marca.group(1).strip()
            if resto and PENDIENTE not in resto:
                conteo[actual] += 1
            continue
        if dentro and re.match(r"^[-*]\s+\*\*", linea):  # el campo siguiente de la historia
            dentro = False
            continue
        vineta = re.match(r"^\s*(?:[-*]|\d+[.)])\s+(.+)$", linea)
        if dentro and vineta and PENDIENTE not in vineta.group(1):
            conteo[actual] += 1
    return conteo


def prd(carpeta, registro):
    """Las tablas de 04-prd.md: funcionalidades (con su RICE y sus criterios de aceptación), métricas HEART y checklist
    de políticas."""
    texto = leer_md(carpeta, "04-prd.md")
    filas = tabla(texto, "id", "funcionalidad", "mvp", "hallazgos", "metrica")
    metricas, detalle_metricas = {}, []
    for fila in tabla(texto, "id", "dimension", "metrica", "meta") or []:
        for identificador in re.findall(r"M-\d+", celda(fila, "id")):
            completa = bool(celda(fila, "metrica") and celda(fila, "meta")) and any(
                palabra in normal(celda(fila, "dimension")) for palabra in HEART)
            metricas[identificador] = completa
            detalle_metricas.append({"id": identificador, "dimension": celda(fila, "dimension"),
                                     "metrica": celda(fila, "metrica"), "meta": celda(fila, "meta"),
                                     "completa": completa})
    politicas = [(celda(fila, "requisito"), normal(celda(fila, "estado")))
                 for fila in tabla(texto, "requisito", "estado") or [] if celda(fila, "requisito")]
    notas = {celda(fila, "requisito"): celda(fila, "nota") for fila in tabla(texto, "requisito", "estado") or []}
    aceptacion = criterios_aceptacion(texto)
    funciones = []
    for fila in filas or []:
        identificador = (re.findall(r"F-\d+", celda(fila, "id")) or [""])[0]
        if not identificador:
            continue
        hallazgos = re.findall(r"H-[A-Z]{3}-\d+", celda(fila, "hallazgos"))
        usadas = re.findall(r"M-\d+", celda(fila, "metrica"))
        faltas = []
        if not hallazgos:
            faltas.append("sin hallazgo")
        desconocidos = [h for h in hallazgos if h not in registro.hallazgos]
        if desconocidos:
            faltas.append("hallazgos que no existen: %s" % ", ".join(desconocidos))
        if not usadas:
            faltas.append("sin métrica HEART (M-…)")
        sin_definir = [m for m in usadas if not metricas.get(m)]
        if sin_definir:
            faltas.append("métricas sin definir en la tabla HEART: %s" % ", ".join(sin_definir))
        alcance, impacto, semanas = (a_numero(celda(fila, c)) for c in ("alcance", "impacto", "semanas"))
        confianza = RICE_CONFIANZA[registro.confianza_minima(hallazgos)]
        rice = alcance * impacto * confianza / 100.0 / semanas if alcance and impacto and semanas else None
        funciones.append({
            "id": identificador, "nombre": celda(fila, "funcionalidad"), "mvp": afirmativo(celda(fila, "mvp")),
            "hallazgos": hallazgos, "diferenciadores": re.findall(r"D-\d+", celda(fila, "diferenciador")),
            "metricas": usadas, "semanas": semanas, "rice": rice, "faltas": faltas,
            "hipotesis": re.findall(r"HIP-\d+", celda(fila, "hipotesis")),
            "ingresos": re.findall(r"I-\d+", celda(fila, "ingreso")),
            "aceptacion": aceptacion.get(identificador, 0),
        })
    datos = tabla(texto, "dato", "para")
    return {"existe": filas is not None, "funciones": funciones, "metricas": metricas, "politicas": politicas,
            "detalle_metricas": detalle_metricas, "notas": notas,
            "datos": None if datos is None else [celda(f, "dato") for f in datos if celda(f, "dato")]}


def a_numero(texto):
    """'1 500', '2,5', '100k' o '1M' → número; 0 si no se entiende."""
    limpio = str(texto or "").strip().lower().replace(" ", "")
    factor = 1
    if limpio.endswith("k"):
        factor, limpio = 1000, limpio[:-1]
    elif limpio.endswith("m"):
        factor, limpio = 1000000, limpio[:-1]
    limpio = re.sub(r"[^0-9.,]", "", limpio)
    if "," in limpio and "." in limpio:
        limpio = limpio.replace(".", "").replace(",", ".")
    elif "," in limpio:
        limpio = limpio.replace(",", ".")
    try:
        return float(limpio) * factor
    except ValueError:
        return 0.0


# ---------------------------------------------------------------------------------------------------------------
# Puntaje y puertas

def motivo_modelo(modelo):
    """Por qué un modelo de monetización de los escenarios no es viable con evidencia."""
    if modelo["base"] <= 0:
        return "no genera ingresos en el caso base"
    return "estimación: sin fuente en %s" % ", ".join(modelo["sin_fuente"])

def supuestos_escenarios(mercados):
    """Las instalaciones nuevas del mes (la suma de los mercados) y la retención (la menor del pesimista y la mayor del
    base entre los mercados) de los casos pesimista y base: {instalaciones_mes: {pesimista, base} o None, retencion:
    {d1|d7|d30: {pesimista, base}}}. Lo que falta en algún mercado no se compara."""
    casos = ("pesimista", "base")

    def leer(valor):
        if isinstance(valor, (int, float)) and not isinstance(valor, bool):
            return {c: float(valor) for c in casos}
        if isinstance(valor, dict) and all(isinstance(valor.get(c), (int, float)) for c in casos):
            return {c: float(valor[c]) for c in casos}
        return None

    def citadas(valor):  # las fuentes de cada caso (feedback #79 f); nada si no se leen
        try:
            return fuentes_por_caso(valor) if isinstance(valor, dict) else {c: [] for c in casos}
        except Fallo:
            return {c: [] for c in casos}

    mercados = [m for m in mercados or [] if isinstance(m, dict)]
    instalaciones = [leer(m.get("instalaciones_mes")) for m in mercados]
    resultado = {"instalaciones_mes": {c: sum(i[c] for i in instalaciones) for c in casos}
                 if instalaciones and all(instalaciones) else None, "retencion": {}, "fuentes": {}}
    if resultado["instalaciones_mes"]:  # la suma de los mercados: las fuentes de todos
        resultado["fuentes"]["instalaciones_mes"] = {c: list(dict.fromkeys(
            f for m in mercados for f in citadas(m.get("instalaciones_mes"))[c])) for c in casos}
    for dia in RETENCION:
        de_dia = [m["retencion"].get(dia) if isinstance(m.get("retencion"), dict) else None for m in mercados]
        valores = [leer(v) for v in de_dia]
        if valores and all(valores):
            pesimista = min(range(len(valores)), key=lambda i: valores[i]["pesimista"])
            base = max(range(len(valores)), key=lambda i: valores[i]["base"])
            resultado["retencion"][dia] = {"pesimista": valores[pesimista]["pesimista"],
                                           "base": valores[base]["base"]}
            resultado["fuentes"][dia] = {"pesimista": citadas(de_dia[pesimista])["pesimista"],
                                         "base": citadas(de_dia[base])["base"]}
    return resultado

def texto_alcance(propuesta, formato="; %s"):
    """'resuelve H-1 y H-2' (con --ajustar) o 'sobre H-1, informativa: no cuenta como ajuste' (sin --ajustar,
    feedback #72 e); '' si no nombra hallazgos."""
    if not propuesta.get("hallazgos"):
        return ""
    if propuesta.get("ajustar"):
        return formato % ("resuelve %s" % y_lista(propuesta["hallazgos"]))
    return formato % ("sobre %s, informativa: no cuenta como ajuste" % y_lista(propuesta["hallazgos"]))


def detalle_confianza(registro, hallazgo, objetivo=None):
    """Lo que le falta a un hallazgo para llegar a una confianza (por defecto, la siguiente), la misma lógica en
    `triangulacion` y en «Qué cambiaría» (feedback #70): a uno sin triangular, lo que le falta para triangular (regla 2)
    más lo que triangular no resuelve (la evidencia en contra, un peldaño lejano, una confianza bajada a mano); a uno ya
    triangulado, todo lo que le falta para subir. [] si ya llega."""
    evaluacion = registro.evaluar(hallazgo)
    faltan = registro.para_subir(hallazgo, objetivo)
    if evaluacion["triangulado"]:
        return [texto for _, texto in faltan]
    return [f for f in evaluacion["faltan"] if not f.startswith("o una sola fuente oficial")] + [
        texto for clase, texto in faltan if clase != "fuentes"]

def criterios_sin_aceptacion(mvp):
    """Las funcionalidades del MVP sin criterios de aceptación en sus historias (feedback #44)."""
    return [f["id"] for f in mvp if not f.get("aceptacion")]


# ---------------------------------------------------------------------------------------------------------------
# El equipo: sesiones, revisiones, juicios y decisiones (references/equipo.md)

def nombre_rol(rol):
    return ROLES.get(rol, rol)


def texto_roles(sesion):
    """'Diseñador de producto con el jefe de producto': el autor de una sesión."""
    roles = [nombre_rol(r) for r in SESION[sesion]["roles"]]
    return y_lista([roles[0]] + [r[:1].lower() + r[1:] for r in roles[1:]])


def con_revision(sesion):
    return sesion not in SIN_REVISION


def datos_revision(producto, sesion):
    return (producto["sesiones"].get(sesion) or {}).get("revision") or {}


def estado_revision(producto, sesion):
    """None si la sesión no pasa por el revisor o no cerró; si no, 'pendiente', 'aprobada' u 'observada' (devuelta
    dos veces: cerró igual y sus observaciones pasan al juez)."""
    if not con_revision(sesion) or not cerrada(producto, sesion):
        return None
    return datos_revision(producto, sesion).get("estado") or "pendiente"


def revisada(producto, sesion):
    """Cerrada y, si pasa por el revisor, revisada: lo que piden las sesiones y las puertas que dependen de ella."""
    return cerrada(producto, sesion) and (not con_revision(sesion) or estado_revision(producto, sesion) in (
        "aprobada", "observada"))


def cumplido(producto, lista_decisiones, nodo):
    if nodo.startswith("P"):
        decision = vigente(lista_decisiones, int(nodo[1]))
        return bool(decision and decision["decision"] == "seguir")
    return revisada(producto, nodo)


def disponible(producto, lista_decisiones, nodo):
    return all(cumplido(producto, lista_decisiones, previo) for previo in DEPENDE[nodo])


def sesiones_abiertas(carpeta, producto):
    lista_decisiones = decisiones(carpeta)
    return [s["id"] for s in SESIONES if not cerrada(producto, s["id"])
            and disponible(producto, lista_decisiones, s["id"])]


def revisiones_pendientes(producto):
    return [s["id"] for s in SESIONES if estado_revision(producto, s["id"]) == "pendiente"]


def puerta_pendiente(carpeta, producto):
    """El número de la puerta que toca (lista y sin la decisión de seguir), o None."""
    lista_decisiones = decisiones(carpeta)
    for numero_puerta in PUERTAS:
        nodo = "P%d" % numero_puerta
        if disponible(producto, lista_decisiones, nodo) and not cumplido(producto, lista_decisiones, nodo):
            return numero_puerta
    return None


def linea_de_sesion(sesion):
    return next((linea for linea, (_, de_sesion) in LINEAS.items() if de_sesion == sesion), None)


def observadas(producto, sesiones=None):
    """Las sesiones que cerraron con observaciones del revisor sin resolver (devueltas dos veces): {sesión: texto}."""
    return {s["id"]: datos_revision(producto, s["id"])["rondas"][-1]["observaciones"] for s in SESIONES
            if (sesiones is None or s["id"] in sesiones) and estado_revision(producto, s["id"]) == "observada"}


def invalidar_juicios(producto, nodo):
    """Un cambio en una sesión deja sin efecto el juicio de las puertas que dependen de ella: el juez juzga lo que hay."""
    afectadas = {int(otro[1]) for otro in dependientes(nodo) if otro.startswith("P")}
    for juicio in producto.get("juicios") or []:
        if juicio["puerta"] in afectadas:
            juicio["vigente"] = False


def juicio_vigente(producto, numero_puerta):
    for juicio in reversed(producto.get("juicios") or []):
        if juicio["puerta"] == numero_puerta and juicio.get("vigente"):
            return juicio
    return None


def texto_juicio(juicio):
    """'Seguir', 'Reciclar las sesiones 1c y 1d' o 'Descartar (K2)'."""
    texto = VEREDICTOS_JUEZ[juicio["veredicto"]][0]
    if juicio["veredicto"] == "reciclar":
        texto += " " + texto_sesiones(juicio["sesiones"])
    if juicio["veredicto"] == "descartar":
        texto += " (%s)" % juicio["motivo_descarte"]
    return texto


def con_color(texto, activo=None):
    """El texto con el veredicto del juez en color (ANSI) si la salida es una terminal y no hay NO_COLOR."""
    if activo is None:
        activo = sys.stdout.isatty() and "NO_COLOR" not in os.environ
    if not activo:
        return texto
    colores = {"🟢": "32", "🟡": "33", "🔴": "31", "⏸": "36"}
    return "\n".join("\033[1;%sm%s\033[0m" % (colores[linea[:1]], linea) if linea[:1] in colores else linea
                     for linea in texto.split("\n"))


# ---------------------------------------------------------------------------------------------------------------
# Lo que le falta a una sesión para cerrar

def archivos_de(sesion):
    datos = SESION[sesion]
    return [datos["archivo"]] + list(datos.get("otros") or ())


def pendientes_de(carpeta, producto, registro, sesion):
    """Lo que le falta a una sesión para cerrarse."""
    faltan = []
    for archivo in archivos_de(sesion):
        texto = leer_md(carpeta, archivo)
        if not texto:
            faltan.append("falta %s" % archivo)
        elif PENDIENTE in texto:
            faltan.append("%s todavía tiene %s de plantilla (`%s…>`)" % (
                archivo, plural(texto.count(PENDIENTE), "texto"), PENDIENTE))
    lista_decisiones = decisiones(carpeta)
    for previo in DEPENDE[sesion]:
        if not cumplido(producto, lista_decisiones, previo):
            faltan.append("antes va %s" % ("la puerta %s, con la decisión de seguir" % previo[1]
                                           if previo.startswith("P") else "la sesión %s, cerrada y revisada" % previo))
    criterios = producto["criterios"]
    linea = linea_de_sesion(sesion)
    if sesion == "0":
        if PENDIENTE in leer_md(carpeta, "criterios.md"):
            faltan.append("criterios.md todavía tiene texto de plantilla")
        if not float(criterios.get("presupuesto_semanas") or 0):
            faltan.append("falta el presupuesto de semanas (`criterio --clave presupuesto_semanas --valor <n>`)")
        if not tipo_de(producto):
            faltan.append("falta el tipo de idea provisional, para que cada línea sepa desde el inicio si trabaja por "
                          "analogía: `tipo --existente|--variante|--nueva --provisional --motivo \"<lo que dice el "
                          "triaje>\"` (la sesión 1a lo confirma)")
        faltan.extend(faltas_encargo(producto))
    if sesion in ("0",) + INVESTIGACION and objetivo_de(producto) is None:
        faltan.append("falta el objetivo de la sesión 0: `objetivo --mercados <…> --idiomas <…> --tiendas <…|ninguna>`")
    elif linea in COBERTURA_LINEAS:
        huecos = ["%s %s" % (DIMENSIONES[d], v) for d, v, estado, _ in cobertura(producto, registro, linea)[linea]
                  if estado == "falta"]
        if huecos:
            faltan.append("cobertura de la línea %s sin fuentes ni vacío registrado: %s (`fuente … --%s <valor>` o "
                          "`vacio`; `cobertura` muestra el detalle)" % (linea, ", ".join(huecos), "|--".join(
                              COBERTURA_LINEAS[linea])))
    if sesion == "1a":
        if not tipo_de(producto) or tipo_provisional(producto):
            faltan.append("falta confirmar el tipo de idea (`tipo --existente|--variante|--nueva --motivo …`, sin "
                          "--provisional)%s" % (": el provisional de la sesión 0 es %s" % tipo_de(producto)
                                                if tipo_de(producto) else ""))
        if not registro.competidores:
            faltan.append("la matriz no tiene ninguna fila (`competidor`): si no hay directos, van los análogos "
                          "y los sustitutos")
        if not registro.sustitutos():
            faltan.append("la matriz no tiene ningún sustituto (peldaño 4): registra cómo se resuelve hoy la necesidad "
                          "sin una app así (una función del sistema, una hoja de cálculo, un grupo de chat, papel) con "
                          "`competidor --peldano 4 --sustituto nativo|gratuito|pago --resuelve si|parcial|no`")
        for fila in registro.sustitutos():
            if fila.get("sustituto") not in SUSTITUTOS or fila.get("resuelve") not in RESUELVE:
                faltan.append("%s es un sustituto: le falta `--sustituto nativo|gratuito|pago` o `--resuelve "
                              "si|parcial|no`" % nombre_fila(fila))
    if linea and sesion in INVESTIGACION and not any(h["linea"] == linea for h in registro.hallazgos.values()):
        faltan.append("la línea %s no tiene ningún hallazgo registrado" % linea)
    if sesion == "1h" and not producto.get("factibilidad"):
        faltan.append("falta la estimación del líder técnico (`factibilidad --semanas <n> --supuestos \"…\"`)")
    if sesion == "1f":
        if not producto.get("puntaje"):
            faltan.append("falta el puntaje (`puntaje --valores d,i,f,r,a`)")
        sin_implicacion = [h["id"] for h in registro.hallazgos.values() if LINEAS[h["linea"]][1] in INVESTIGACION
                           and not (h.get("implica") or h.get("sin_implicacion"))]
        if sin_implicacion:
            faltan.append("el caso integra cada hallazgo con su implicación: %s sin `--implica` ni "
                          "`--sin-implicacion` (`hallazgo --id H-… --implica \"…\"`)" % y_lista(sin_implicacion))
    if sesion == "2a" and not registro.diferenciadores:
        faltan.append("no hay ningún diferenciador ni apuesta de diseño registrado (`diferenciador`)")
    if sesion == "2b":
        if not producto.get("escenarios"):
            faltan.append("faltan los escenarios de ingresos (`escenarios --entrada escenarios.json`)")
        if not formas_ingreso(producto):
            faltan.append("falta la mezcla de ingresos: cada forma con su momento del recorrido (`ingresos --forma …`)")
    if sesion == "2c":
        sin_estado = sin_revision_legal(producto, registro)
        if sin_estado:
            faltan.append("la matriz de cumplimiento no dice nada de %s (`cumplimiento --elemento … --estado "
                          "permitida|condiciones|no`)" % y_lista(sin_estado))
    if sesion == "3":
        faltan.extend(problemas_validacion(hipotesis(carpeta, registro), registro.principal()))
    if sesion == "4":
        datos_prd = prd(carpeta, registro)
        if not any(f["mvp"] for f in datos_prd["funciones"]):
            faltan.append("la tabla de funcionalidades de 04-prd.md no tiene ninguna fila marcada como MVP")
        prohibidas = no_permitidas_en_mvp(producto, datos_prd)
        if prohibidas:
            faltan.append("el MVP usa lo que legal marcó como no permitido: %s (nada «no permitida» entra al MVP)"
                          % "; ".join(prohibidas))
        if datos_prd["datos"] is None:
            faltan.append("04-prd.md no tiene la tabla «Datos y SDKs»: cada dato que se recoge y cada SDK, aunque sea "
                          "una fila «ninguno» (la política de privacidad de la 4b se comprueba contra ella)")
    if sesion == "4b":
        faltan.extend(faltas_privacidad(carpeta, registro))
    return faltan


def faltas_encargo(producto):
    encargo = producto.get("encargo") or {}
    faltan = []
    if encargo.get("objetivo") not in OBJETIVOS_DUENO:
        faltan.append("falta el objetivo del dueño (`encargo --objetivo %s`)" % "|".join(OBJETIVOS_DUENO))
    if encargo.get("persona") not in PERSONAS or not encargo.get("residencia"):
        faltan.append("falta la situación legal del dueño (`encargo --persona natural|empresa --residencia <país>`): "
                      "decide qué formas de cobro y de donación puede usar")
    if encargo.get("costos_fijos_mes") is None:
        faltan.append("faltan los costos fijos del dueño al mes, aunque sean 0 (`encargo --costos-fijos <monto>`)")
    return faltan


# ---------------------------------------------------------------------------------------------------------------
# Uso de la data (principio 9): cada hallazgo dice qué implica para el producto, y un entregable posterior lo cita

def citados_en(carpeta, sesiones):
    """Los IDs de hallazgo que citan los entregables de esas sesiones."""
    ids = set()
    for sesion in sesiones:
        for archivo in archivos_de(sesion):
            ids.update(re.findall(r"\bH-[A-Z]{3}-\d+\b", leer_md(carpeta, archivo)))
    return ids


def sin_uso(carpeta, producto, registro, lineas=None):
    """Los hallazgos que no se usan: [(id, motivo)]. Uno de una sesión cerrada sin `--implica` ni `--sin-implicacion`,
    o que ningún entregable posterior ya cerrado cita (salvo que diga por qué no implica nada)."""
    resultado = []
    for hallazgo in registro.hallazgos.values():
        sesion = LINEAS[hallazgo["linea"]][1]
        if (lineas is not None and hallazgo["linea"] not in lineas) or not cerrada(producto, sesion):
            continue
        if not (hallazgo.get("implica") or hallazgo.get("sin_implicacion")):
            resultado.append((hallazgo["id"], "sin implicación: `hallazgo --id %s --implica \"<qué hacemos con esto>\"` "
                                              "o `--sin-implicacion \"<por qué>\"`" % hallazgo["id"]))
            continue
        posteriores = [s for s in dependientes(sesion) if not s.startswith("P") and cerrada(producto, s)]
        if hallazgo.get("implica") and posteriores and hallazgo["id"] not in citados_en(carpeta, posteriores):
            resultado.append((hallazgo["id"], "ningún entregable posterior lo cita (%s)" % texto_sesiones(posteriores)))
    return sorted(resultado, key=lambda par: par[0])


def cmd_uso(args):
    carpeta, producto, registro = abrir(args)
    lineas = [args.linea] if args.linea else None
    if args.linea:
        linea_valida(args.linea)
    faltan = sin_uso(carpeta, producto, registro, lineas)
    if not faltan:
        print("✔ Toda la data se usa: cada hallazgo de las sesiones cerradas tiene su implicación y un entregable "
              "posterior lo cita, o dice por qué no implica nada.")
        return
    print("Hallazgos sin usar (%d):" % len(faltan))
    for identificador, motivo in faltan:
        print("  - %s: %s" % (identificador, motivo))
    print("Siguiente paso: dale a cada uno su implicación o el motivo por el que no implica nada, y cítalo en el "
          "entregable que lo usa. El juez marca R2 «cumple» solo con esta lista vacía.")


# ---------------------------------------------------------------------------------------------------------------
# El puntaje de la puerta 1 (references/puntaje.md): sin datos, la nota se estima; solo la evidencia en contra la baja

def sustento(registro):
    """Los hallazgos clave que sostienen cada criterio del puntaje: {criterio: [ids] o None si no lleva fuentes}."""
    clave = lambda *lineas: [h["id"] for h in registro.hallazgos.values() if h["linea"] in lineas and h.get("critico")]
    return {"demanda": clave("demanda"), "ingresos": clave("monetizacion"), "factibilidad": clave("factibilidad"),
            "riesgo": clave("politicas"), "acceso": clave("competencia", "demanda")}


def confianzas(registro):
    """La confianza de cada criterio y la global (la menor de las que llevan hallazgos clave)."""
    resultado = {criterio: registro.confianza_minima(ids) if ids else None
                 for criterio, ids in sustento(registro).items()}
    con_fuentes = [nivel for nivel in resultado.values() if nivel is not None]
    return resultado, (min(con_fuentes) if con_fuentes else 0)


def factibilidad_calculada(producto):
    """La nota de factibilidad contra el presupuesto del dueño, con la estimación de la 1h: (nota, texto) o None."""
    datos = producto.get("factibilidad")
    presupuesto = float(producto["criterios"].get("presupuesto_semanas") or 0)
    if not datos:
        return None
    if datos.get("inaccesible"):
        return 1, "depende de algo inaccesible: %s" % datos["inaccesible"]
    if not presupuesto:
        return None
    proporcion = float(datos["semanas"]) / presupuesto
    nota = 5 if proporcion <= 0.5 else 4 if proporcion <= 0.75 else 3 if proporcion <= 1 else 2 \
        if proporcion <= 1.5 else 1
    return nota, "%s de las %s semanas del presupuesto (%d %%)" % (
        plural(float(datos["semanas"]), "semana"), numero(presupuesto), round(proporcion * 100))


def prioridad(producto):
    """'normal' o 'baja' según el total de la puerta 1 frente a `prioridad_baja`; None sin puntaje."""
    puntaje = producto.get("puntaje")
    if not puntaje:
        return None
    return "baja" if puntaje["total"] < int(producto["criterios"]["prioridad_baja"]) else "normal"


NOMBRES_PUNTAJE = {"demanda": "Demanda", "ingresos": "Ingresos", "factibilidad": "Factibilidad",
                   "riesgo": "Riesgo legal (5 = sin riesgo)", "acceso": "Acceso al mercado"}


def leer_valores(texto, opcion):
    partes = lista(texto)
    if len(partes) != 5 or not all(parte.isdigit() and 1 <= int(parte) <= 5 for parte in partes):
        raise Fallo("%s lleva cinco enteros de 1 a 5, en este orden: demanda, ingresos, factibilidad, riesgo legal "
                    "(5 = sin riesgo) y acceso al mercado. Por ejemplo: 3,3,4,3,3" % opcion)
    return dict(zip(CRITERIOS_PUNTAJE, (int(parte) for parte in partes)))


def leer_bajos(textos, registro):
    """`--bajo demanda=H-DEM-3,H-DEM-4` (se repite por criterio) → {criterio: [ids]}."""
    bajos = {}
    for texto in textos or []:
        criterio, _, ids = texto.partition("=")
        criterio = criterio.strip()
        if criterio not in LINEAS_CRITERIO or criterio == "factibilidad":
            raise Fallo("--bajo es \"<criterio>=H-…,H-…\", con un criterio de %s" % ", ".join(
                c for c in CRITERIOS_PUNTAJE if c != "factibilidad"))
        bajos[criterio] = ids_existentes(lista(ids), registro.hallazgos, "hallazgos")
    return bajos


def validar_puntaje(valores, bajos, producto, registro, mitigacion):
    """Las anclas atadas al registro (references/puntaje.md). Devuelve la lista de problemas."""
    problemas = []
    calculada = factibilidad_calculada(producto)
    if calculada and valores["factibilidad"] != calculada[0]:
        problemas.append("factibilidad = %d no corresponde: con la estimación de la 1h es %d (%s)" % (
            valores["factibilidad"], calculada[0], calculada[1]))
    for criterio in ("demanda", "ingresos", "riesgo", "acceso"):
        if valores[criterio] >= 3:
            continue
        citados = bajos.get(criterio) or []
        validos = [i for i in citados if registro.hallazgos[i]["linea"] in LINEAS_CRITERIO[criterio]
                   and registro.evaluar(registro.hallazgos[i])["nivel"] >= 2]
        if not validos:
            problemas.append("%s = %d pide evidencia en contra: `--bajo %s=H-…` con hallazgos de %s en confianza media "
                             "o alta. Sin datos, la nota se estima en 3 con confianza baja: la falta de datos nunca "
                             "baja la nota" % (NOMBRES_PUNTAJE[criterio].lower(), valores[criterio], criterio,
                                               y_lista(LINEAS_CRITERIO[criterio], "o")))
    for criterio, linea in (("demanda", "demanda"), ("ingresos", "monetizacion")):
        if valores[criterio] >= 4:
            apoyo = [h for h in registro.hallazgos.values() if h["linea"] == linea and h.get("critico")
                     and registro.evaluar(h)["nivel"] >= 2]
            if not apoyo:
                problemas.append("%s = %d pide un hallazgo clave de la línea %s en confianza media o alta" % (
                    NOMBRES_PUNTAJE[criterio].lower(), valores[criterio], linea))
            elif valores[criterio] == 5 and not any(registro.evaluar(h)["triangulado"] for h in apoyo):
                problemas.append("%s = 5 pide un hallazgo clave de la línea %s triangulado" % (
                    NOMBRES_PUNTAJE[criterio].lower(), linea))
    ventajas = (producto.get("encargo") or {}).get("ventajas")
    if valores["acceso"] == 5 and not ventajas:
        problemas.append("acceso = 5 es una ventaja propia del dueño (clientes, audiencia, marca o canal): regístrala "
                         "con `encargo --ventajas \"…\"`")
    if valores["acceso"] == 4 and not ventajas and not any(
            h["linea"] in ("competencia", "demanda") and h.get("critico") and registro.evaluar(h)["nivel"] >= 2
            for h in registro.hallazgos.values()):
        problemas.append("acceso = 4 pide una ventaja del dueño o un hallazgo clave del canal (competencia o demanda) "
                         "en confianza media o alta")
    objetivo = objetivo_de(producto) or {}
    bloqueos = registro.bloqueos(objetivo)
    tiendas = objetivo.get("tiendas") or []
    en_todas = bool(tiendas) and all(t in bloqueos for t in tiendas)
    if en_todas and not mitigacion and valores["riesgo"] > 1:
        problemas.append("riesgo = %d no corresponde: %s en todas las tiendas del objetivo y no hay mitigación escrita: "
                         "es 1 (y K1 en la puerta)" % (valores["riesgo"], texto_bloqueos(bloqueos)))
    elif bloqueos and not mitigacion and not en_todas:  # en todas, sin mitigación, el 1 ya lo dice
        problemas.append("%s: escribe la mitigación con --mitigacion (por ejemplo, no lanzar en esa tienda)" %
                         primera_mayuscula(texto_bloqueos(bloqueos)))
    return problemas


def cmd_puntaje(args):
    carpeta, producto, registro = abrir(args)
    if not tipo_de(producto):
        raise Fallo("Falta el tipo de idea: la sesión 1a lo registra con `tipo`.")
    valores = leer_valores(args.valores, "--valores")
    bajos = leer_bajos(args.bajo, registro)
    mitigacion = (args.mitigacion or "").strip()
    problemas = validar_puntaje(valores, bajos, producto, registro, mitigacion)
    if problemas:
        raise Fallo("El puntaje no se registra:\n  - %s" % "\n  - ".join(problemas))
    total = sum(valores.values())
    producto["puntaje"] = {"valores": valores, "total": total, "mitigacion": mitigacion, "bajos": bajos,
                           "estimacion": (args.estimacion or "").strip(), "fecha": ahora(), "version": VERSION}
    guardar(carpeta, producto)
    actualizar_estado(carpeta, producto)
    por_criterio, global_ = confianzas(registro)
    for criterio in CRITERIOS_PUNTAJE:
        nivel = por_criterio[criterio]
        if criterio == "factibilidad" and factibilidad_calculada(producto):
            detalle = "calculada: %s" % factibilidad_calculada(producto)[1]
        elif nivel is None:
            detalle = "estimación, confianza baja (sin hallazgos clave): la nota se estima, no baja"
        else:
            detalle = "confianza %s" % NIVELES[nivel]
        if bajos.get(criterio):
            detalle += " · en contra: %s" % ", ".join(bajos[criterio])
        print("%-32s %d · %s" % (NOMBRES_PUNTAJE[criterio], valores[criterio], detalle))
    print("\nTotal: %d/25 · confianza global: %s · prioridad %s (la prioridad baja es menos de %s/25)" % (
        total, NIVELES[global_], prioridad(producto), producto["criterios"]["prioridad_baja"]))
    print("· El total ordena la cartera: no descarta. El juez solo descarta con un motivo K1 a K6.")
    print("Siguiente paso: %s" % ("escribe el caso de la oportunidad y cierra la sesión con `cerrar --sesion 1f`."
                                  if not cerrada(producto, "1f") else "el juez de la puerta 1 lo lee con lo demás."))


def cmd_factibilidad(args):
    carpeta, producto, registro = abrir(args)
    if not (cerrada(producto, "0") and not cerrada(producto, "1h")):
        raise Fallo("La estimación la registra el líder técnico con la sesión 1h abierta.")
    semanas = positivo(args.semanas, "--semanas")
    if len((args.supuestos or "").strip()) < 10:
        raise Fallo("--supuestos lleva cómo se estimó: el stack, los servicios y lo que no cuenta por el encargo")
    costos = 0 if (args.costos or "0").strip() in ("0", "0.0") else positivo(args.costos, "--costos")
    producto["factibilidad"] = {"semanas": semanas, "supuestos": args.supuestos.strip(),
                                "inaccesible": (args.inaccesible or "").strip(), "costos": costos, "fecha": ahora()}
    guardar(carpeta, producto)
    actualizar_estado(carpeta, producto)
    nota = factibilidad_calculada(producto)
    print("✔ Factibilidad: %s · nota %s" % (plural(semanas, "semana"), "%d (%s)" % nota if nota else
                                             "sin presupuesto para compararla"))
    print("Siguiente paso: registra los hallazgos de la línea factibilidad con sus fuentes y cierra la sesión 1h.")


# ---------------------------------------------------------------------------------------------------------------
# Motivos de descarte: solo con su evidencia (references/puertas.md)

def evidencia_descarte(motivo, numero_puerta, carpeta, producto, registro, citados):
    """Lo que falta para que el motivo de descarte se sostenga: [] si se sostiene."""
    if motivo not in MOTIVOS_DESCARTE:
        return ["el motivo de descarte es uno de %s" % ", ".join(MOTIVOS_DESCARTE)]
    nombre, puertas = MOTIVOS_DESCARTE[motivo]
    if numero_puerta not in puertas:
        return ["%s no es motivo de descarte en la puerta %d (vale en %s)" % (
            motivo, numero_puerta, y_lista(["la %d" % p for p in puertas]))]
    hallazgos = [registro.hallazgos[i] for i in citados if i in registro.hallazgos]
    solidos = lambda lineas: [h for h in hallazgos if h["linea"] in lineas and registro.evaluar(h)["nivel"] >= 2]
    if motivo == "K1":
        objetivo = objetivo_de(producto) or {}
        tiendas = objetivo.get("tiendas") or []
        bloqueos = registro.bloqueos(objetivo)
        faltan = []
        if not solidos(("politicas", "cumplimiento")):
            faltan.append("K1 cita hallazgos de legal o cumplimiento en confianza media o alta (una fuente oficial "
                          "basta)")
        mitigacion = ((producto.get("puntaje") or {}).get("mitigacion") or "").strip()
        if mitigacion:
            faltan.append("K1 es una prohibición sin mitigación, y el puntaje tiene una escrita: «%s»" % mitigacion)
        libres = [t for t in tiendas if t not in bloqueos]
        if libres:
            faltan.append("K1 pide la prohibición en todas las tiendas del objetivo: %s no la tiene%s, y no lanzar "
                          "en las demás es la mitigación" % (y_lista(nombre_tienda(t) for t in libres),
                                                              "" if len(libres) == 1 else "n"))
        return faltan
    if motivo == "K2":
        # lo que dice un hallazgo, el script no lo lee: K2 se ata a la evidencia en contra que bajó la demanda en el
        # puntaje (`puntaje --bajo demanda=H-…`, que ya pide confianza media o alta) o a un intento fracasado
        puntaje = producto.get("puntaje") or {}
        en_contra = [i for i in (puntaje.get("bajos") or {}).get("demanda") or [] if i in citados]
        medidos = [i for i in en_contra if any(f.get("tipo") == "medido" for f in registro.fuentes_de(
            registro.hallazgos[i].get("fuentes", [])))] if (puntaje.get("valores") or {}).get("demanda", 3) < 3 else []
        fracasos = [i for i in producto.get("intentos") or [] if i.get("resultado") == "fracaso-demanda"]
        return [] if medidos or fracasos else [
            "K2 pide evidencia medida de que no hay demanda: la demanda bajo 3 en el puntaje con su evidencia en contra "
            "(`puntaje --bajo demanda=H-…`, con una fuente de tipo medido) citada en el juicio, o un intento que fracasó "
            "por demanda (`intento --resultado fracaso-demanda`). La falta de datos no es evidencia en contra"]
    if motivo == "K3":
        datos = producto.get("factibilidad") or {}
        presupuesto = float(producto["criterios"].get("presupuesto_semanas") or 0)
        mvp = sum(f["semanas"] or 0 for f in prd(carpeta, registro)["funciones"] if f["mvp"]) \
            if numero_puerta == 3 else 0
        if datos.get("inaccesible") or (presupuesto and float(datos.get("semanas") or 0) > presupuesto) or (
                presupuesto and mvp > presupuesto):
            return []
        return ["K3 pide que la estimación de la 1h (o el MVP del PRD, en la puerta 3) no quepa en el presupuesto de "
                "%s, o algo inaccesible registrado (`factibilidad --inaccesible`)" % plural(presupuesto, "semana")]
    if motivo == "K4":
        neto = ((producto.get("escenarios") or {}).get("neto") or {}).get("optimista")
        if neto is not None and neto < 0:
            return []
        return ["K4 pide que el caso optimista de los escenarios, con los costos fijos del dueño, deje un ingreso neto "
                "negativo%s" % (": hoy deja %s" % numero(neto) if neto is not None else "; los escenarios no tienen "
                                "el ingreso neto (`escenarios` con `costos_mes`, o `encargo --costos-fijos`)")]
    if motivo == "K5":
        filas = hipotesis(carpeta, registro) or []
        refutadas = [f for f in filas if f["veredicto"] == "refutada" and not f["correccion"]]
        triangulados = [h for h in hallazgos if registro.evaluar(h)["triangulado"]]
        faltan = []
        if not refutadas:
            faltan.append("K5 pide una hipótesis refutada en 03-validacion.md sin una corrección en su columna "
                          "Corrección")
        if not triangulados:
            faltan.append("K5 cita la evidencia en contra triangulada (--hallazgos)")
        return faltan
    formas = (producto.get("ingresos") or {}).get("formas") or []
    if formas and all(f.get("legal") == "no" for f in formas):
        return []
    return ["K6 pide la mezcla de ingresos registrada (`ingresos`) con cada forma «no permitida» por legal"]


# ---------------------------------------------------------------------------------------------------------------
# El juicio de una puerta (references/equipo.md · Juez)

def claves_rubrica(numero_puerta):
    return [c for c, _ in RUBRICA_COMUN] + [c for c, _ in RUBRICA_PUERTA[numero_puerta]]


def texto_criterio(clave):
    return dict(RUBRICA_COMUN + sum(RUBRICA_PUERTA.values(), ())).get(clave, clave)


def leer_rubrica(texto, numero_puerta, registro):
    """'R1=cumple,R2=reservas:H-VOZ-3 H-VOZ-5,…' → {clave: {valor, hallazgos}}."""
    rubrica = {}
    for parte in lista(texto):
        clave, _, resto = parte.partition("=")
        valor, _, ids = resto.partition(":")
        clave, valor = clave.strip().upper(), normal(valor)
        if valor not in VALORES_RUBRICA:
            raise Fallo("--rubrica: %s lleva cumple, reservas o no (no «%s»)" % (clave, resto.strip()))
        rubrica[clave] = {"valor": valor, "hallazgos": ids_existentes(ids.replace(";", " ").split(),
                                                                      registro.hallazgos, "hallazgos")}
    esperadas = claves_rubrica(numero_puerta)
    sobran = [c for c in rubrica if c not in esperadas]
    faltan = [c for c in esperadas if c not in rubrica]
    if sobran or faltan:
        raise Fallo("--rubrica de la puerta %d lleva %s, cada uno con cumple, reservas o no%s%s" % (
            numero_puerta, ", ".join(esperadas), "; faltan: %s" % ", ".join(faltan) if faltan else "",
            "; no son de esta puerta: %s" % ", ".join(sobran) if sobran else ""))
    return rubrica


def reciclajes(lista_decisiones, numero_puerta):
    """Las sesiones que ya se reciclaron en esa puerta (una vez cada una)."""
    return [s for d in lista_decisiones if d["puerta"] == numero_puerta and d.get("decision") == "reciclar"
            for s in sesiones_de(d)]


def huecos_cobertura(producto, registro, sesiones):
    lineas = [linea for linea in lineas_de(sesiones) if linea in COBERTURA_LINEAS]
    if not lineas or objetivo_de(producto) is None:
        return []
    mapa = cobertura(producto, registro)
    return ["%s: %s %s" % (linea, DIMENSIONES[d], v) for linea in lineas for d, v, estado, _ in mapa.get(linea, [])
            if estado == "falta"]


def validar_juicio(numero_puerta, carpeta, producto, registro, rubrica, veredicto, sesiones, motivo, citados):
    """Lo determinista del juicio: lo que contradice el registro. Devuelve la lista de problemas."""
    problemas = []
    lista_decisiones = decisiones(carpeta)
    hechas = [s for p in range(1, numero_puerta + 1) for s in ETAPA_PUERTA[p]]
    valores = {clave: datos["valor"] for clave, datos in rubrica.items()}
    if valores["R1"] == "cumple":
        huecos = huecos_cobertura(producto, registro, hechas)
        if huecos:
            problemas.append("R1 «cumple» contradice la cobertura: %s sin fuentes ni vacío" % "; ".join(huecos))
    if valores["R2"] == "cumple":
        faltan = sin_uso(carpeta, producto, registro)
        if faltan:
            problemas.append("R2 «cumple» contradice `uso`: %s" % ", ".join(i for i, _ in faltan))
    if valores["R6"] == "cumple" and observadas(producto, hechas):
        problemas.append("R6 «cumple» contradice las revisiones: %s cerr%s con observaciones del revisor sin resolver"
                         " (va como reservas, con lo que hiciste con ellas en --texto)" % (
                             texto_sesiones(sorted(observadas(producto, hechas))),
                             "ó" if len(observadas(producto, hechas)) == 1 else "aron"))
    no_cumple = [c for c, v in valores.items() if v == "no"]
    if veredicto == "seguir" and no_cumple:
        problemas.append("seguir pide la rúbrica cumplida, aunque sea con reservas: %s no cumple%s. Con lo que se "
                         "puede conseguir, recicla la sesión; si no, pausa o, con un motivo K, descarta" % (
                             y_lista(no_cumple), "" if len(no_cumple) == 1 else "n"))
    if veredicto == "reciclar":
        if not sesiones:
            problemas.append("reciclar lleva --sesion: las sesiones de esta etapa que hay que reabrir (%s)" %
                             ", ".join(ETAPA_PUERTA[numero_puerta]))
        ajenas = [s for s in sesiones if s not in ETAPA_PUERTA[numero_puerta]]
        if ajenas:
            problemas.append("solo se reciclan sesiones de esta etapa (%s): %s no" % (
                ", ".join(ETAPA_PUERTA[numero_puerta]), y_lista(ajenas)))
        repetidas = [s for s in sesiones if s in reciclajes(lista_decisiones, numero_puerta)]
        if repetidas:
            problemas.append("%s ya se recicl%s en esta puerta: un reciclaje se aplica una vez por sesión; ahora se "
                             "decide con lo que hay" % (texto_sesiones(repetidas),
                                                        "ó" if len(repetidas) == 1 else "aron"))
        if all(v == "cumple" for v in valores.values()):
            problemas.append("reciclar pide algún criterio con reservas o sin cumplir: con la rúbrica cumplida, el "
                             "veredicto es seguir")
    elif sesiones:
        problemas.append("--sesion va solo con el veredicto reciclar")
    if veredicto == "pausar":
        if prioridad(producto) != "baja" and not no_cumple:
            problemas.append("pausar es para una idea sin motivo de descarte con prioridad baja (total menor que %s/25) "
                             "o con un criterio que no cumple: hoy el total es %s y la rúbrica no tiene ningún «no»" % (
                                 producto["criterios"]["prioridad_baja"],
                                 (producto.get("puntaje") or {}).get("total", "—")))
    if veredicto == "descartar":
        if not motivo:
            problemas.append("descartar lleva --motivo-descarte K1 a K6 y --hallazgos con su evidencia: sin un motivo "
                             "de la lista no se descarta (la falta de datos, la confianza baja, el puntaje o la cantidad "
                             "de competidores nunca lo son)")
        else:
            problemas.extend(evidencia_descarte(motivo, numero_puerta, carpeta, producto, registro, citados))
    elif motivo:
        problemas.append("--motivo-descarte va solo con el veredicto descartar")
    return problemas


def cmd_juicio(args):
    carpeta, producto, registro = abrir(args)
    numero_puerta = args.puerta
    nodo = "P%d" % numero_puerta
    lista_decisiones = decisiones(carpeta)
    if not disponible(producto, lista_decisiones, nodo):
        faltan = [p for p in DEPENDE[nodo] if not cumplido(producto, lista_decisiones, p)]
        raise Fallo("La puerta %d todavía no se puede juzgar: antes va %s." % (numero_puerta, y_lista(
            "la puerta %s" % p[1] if p.startswith("P") else "la sesión %s, cerrada y revisada" % p for p in faltan)))
    if cumplido(producto, lista_decisiones, nodo):
        raise Fallo("La puerta %d ya está decidida (seguir). Para juzgarla de nuevo: `decidir --puerta %d --reabrir`." % (
            numero_puerta, numero_puerta))
    if len((args.texto or "").strip()) < 20:
        raise Fallo("--texto lleva el fundamento del juicio: qué pesa, qué riesgos pasan a medirse y, si recicla, qué "
                    "conseguir")
    rubrica = leer_rubrica(args.rubrica, numero_puerta, registro)
    sesiones = list(dict.fromkeys(s.strip() for valor in args.sesion or [] for s in valor.split(",") if s.strip()))
    citados = ids_existentes(lista(args.hallazgos), registro.hallazgos, "hallazgos") if args.hallazgos else []
    motivo = (args.motivo_descarte or "").strip().upper() or None
    problemas = validar_juicio(numero_puerta, carpeta, producto, registro, rubrica, args.veredicto, sesiones, motivo,
                               citados)
    if problemas:
        raise Fallo("El juicio de la puerta %d no se registra:\n  - %s" % (numero_puerta, "\n  - ".join(problemas)))
    for previo in producto.get("juicios") or []:
        if previo["puerta"] == numero_puerta:
            previo["vigente"] = False
    juicio = {"puerta": numero_puerta, "fecha": ahora(), "desde": origen(), "vigente": True, "rubrica": rubrica,
              "veredicto": args.veredicto, "sesiones": sesiones, "motivo_descarte": motivo, "hallazgos": citados,
              "texto": args.texto.strip(), "version": VERSION}
    producto.setdefault("juicios", []).append(juicio)
    guardar(carpeta, producto)
    siguiente = actualizar_estado(carpeta, producto)
    print("✔ Juicio de la puerta %d · %s: %s" % (numero_puerta, PUERTAS[numero_puerta], texto_juicio(juicio)))
    reservas = [c for c, d in rubrica.items() if d["valor"] == "reservas"]
    if reservas:
        print("· Con reservas: %s. Si la puerta sigue, pasan como riesgos a medir después del lanzamiento." % ", ".join(
            reservas))
    actualizar_tablero(carpeta, producto)
    print("\n" + con_color(siguiente))


def lineas_juicio(juicio):
    """El juicio para la terminal y estado.md: el veredicto, la rúbrica y el fundamento."""
    marca = VEREDICTOS_JUEZ[juicio["veredicto"]][2]
    raya = "━" * 72
    lineas = [raya, "%s  PUERTA %d · %s  →  el juez: %s" % (marca, juicio["puerta"], PUERTAS[juicio["puerta"]].upper(),
                                                           texto_juicio(juicio).upper()), raya]
    for clave in claves_rubrica(juicio["puerta"]):
        datos = juicio["rubrica"][clave]
        lineas.append("  %s %s · %s%s" % ({"cumple": "✔", "reservas": "◐", "no": "✖"}[datos["valor"]], clave,
                                          texto_criterio(clave), " (%s)" % ", ".join(datos["hallazgos"])
                                          if datos["hallazgos"] else ""))
    if juicio.get("motivo_descarte"):
        lineas.append("Motivo de descarte: %s · %s (%s)" % (juicio["motivo_descarte"], MOTIVOS_DESCARTE[
            juicio["motivo_descarte"]][0], ", ".join(juicio["hallazgos"]) or "con la cuenta de producto.py"))
    lineas += ["Fundamento: %s" % juicio["texto"], raya]
    return lineas


def riesgos_de(juicio):
    """Los criterios con reservas de un juicio de seguir: lo que se mide después del lanzamiento."""
    return [{"criterio": clave, "texto": texto_criterio(clave), "hallazgos": datos["hallazgos"]}
            for clave, datos in juicio["rubrica"].items() if datos["valor"] == "reservas"]


# ---------------------------------------------------------------------------------------------------------------
# La decisión de una puerta: en el modo guiado la toma el dueño con el juicio delante; en el autónomo se aplica el del
# juez (`decidir --juez`). El orquestador nunca decide.

def modo_autonomo(producto):
    return producto["criterios"].get("modo") == "autonomo"


def reabrir_sesiones(carpeta, producto, registro, sesiones, lista_decisiones):
    """Reabre las sesiones de un reciclaje y las que dependen de ellas, cada una con el presupuesto de una reapertura.
    Lo ya escrito se conserva. Devuelve las reabiertas."""
    reabiertas = [s for s in sesiones if cerrada(producto, s)]
    for sesion in sesiones:
        for otro in dependientes(sesion):
            if otro.startswith("P"):
                for decision in lista_decisiones:
                    if decision["puerta"] == int(otro[1]):
                        decision["vigente"] = False
            elif cerrada(producto, otro) and otro not in reabiertas:
                reabiertas.append(otro)
    for reabierta in reabiertas:
        anterior = producto["sesiones"].get(reabierta) or {}
        producto["sesiones"][reabierta] = {"reabierta": ahora(), "reaperturas": int(anterior.get(
            "reaperturas") or (1 if anterior.get("reabierta") else 0)) + 1}
        for clave in ("uso", "pasadas"):  # cada reapertura tiene su presupuesto: se conservan las anteriores
            if anterior.get(clave):
                producto["sesiones"][reabierta][clave] = anterior[clave]
        if anterior.get("revision"):
            producto["sesiones"][reabierta]["revisiones_anteriores"] = list(
                anterior.get("revisiones_anteriores") or []) + [anterior["revision"]]
        linea = linea_de_sesion(reabierta)
        if linea:  # las fuentes de antes no cuentan para las lecturas ni los extractos de esta pasada
            de_linea = [f for f in registro.fuentes.values() if f["linea"] == linea]
            producto["sesiones"][reabierta]["fuentes_base"] = lecturas(de_linea)
            producto["sesiones"][reabierta]["extractos_base"] = [f["id"] for f in de_linea if f.get("extracto")]
        invalidar_juicios(producto, reabierta)
    return sorted(reabiertas, key=lambda s: [x["id"] for x in SESIONES].index(s))


def cmd_decidir(args):
    carpeta, producto, registro = abrir(args)
    lista_decisiones = decisiones(carpeta)
    numero_puerta = args.puerta
    nodo = "P%d" % numero_puerta
    elegidas = [args.seguir, bool(args.reciclar), args.pausar, args.descartar is not None, args.reabrir, args.juez]
    if sum(1 for e in elegidas if e) != 1:
        raise Fallo("Elige una decisión: --juez (aplica el veredicto del juez), --seguir, --reciclar <sesión>, --pausar, "
                    "--descartar \"<motivo>\" o --reabrir.")
    if args.raiz:
        fijar_raiz(carpeta, producto, args.raiz)
        guardar(carpeta, producto)
    if args.reabrir:
        previa = vigente(lista_decisiones, numero_puerta)
        if not previa:
            raise Fallo("La puerta %d no tiene ninguna decisión vigente que reabrir." % numero_puerta)
        previa["vigente"] = False
        for otro in dependientes(nodo):
            if otro.startswith("P"):
                posterior = vigente(lista_decisiones, int(otro[1]))
                if posterior:
                    posterior["vigente"] = False
        lista_decisiones.append({"puerta": numero_puerta, "decision": "reabierta", "fecha": ahora(), "desde": origen(),
                                 "vigente": False})
        escribir_json(carpeta / "decisiones.json", lista_decisiones)
        siguiente = actualizar_estado(carpeta, producto)
        print("✔ Puerta %d reabierta: vuelve a quedar pendiente de decisión, con el juicio vigente." % numero_puerta)
        regenerar_reporte(carpeta)
        actualizar_tablero(carpeta, producto)
        print("\n" + siguiente)
        return
    sin_decidir = [p for p in ["P%d" % n for n in range(1, numero_puerta)]
                   if not cumplido(producto, lista_decisiones, p)]
    if sin_decidir:
        raise Fallo("Antes hay que decidir seguir en la puerta %s." % sin_decidir[0][1])
    if not disponible(producto, lista_decisiones, nodo):
        raise Fallo("La puerta %d todavía no está lista: `siguiente` dice qué falta." % numero_puerta)
    juicio = juicio_vigente(producto, numero_puerta)
    if not juicio:
        raise Fallo("Falta el juicio de la puerta %d: lo registra el juez con `juicio` (`siguiente` trae su texto). "
                    "Nadie decide una puerta sin él." % numero_puerta)
    motivo_dueno = (args.motivo or "").strip()
    if args.juez:
        if motivo_dueno:
            raise Fallo("--juez aplica el veredicto del juez tal cual: no lleva --motivo.")
        tomada, sesiones = juicio["veredicto"], list(juicio.get("sesiones") or [])
    else:
        confirma = args.descartar is not None and juicio["veredicto"] == "descartar"  # el dueño confirma un descarte
        if modo_autonomo(producto) and not confirma:
            raise Fallo("Modo autónomo: las puertas las decide el juez (`decidir --puerta %d --juez`). Si el dueño "
                        "quiere decidir esta, primero pasa al modo guiado: `criterio --clave modo --valor guiado "
                        "--motivo \"…\"`." % numero_puerta)
        sesiones = list(dict.fromkeys(s.strip() for v in args.reciclar or [] for s in v.split(",") if s.strip()))
        tomada = "seguir" if args.seguir else "reciclar" if sesiones else "pausar" if args.pausar else "descartar"
        ajenas = [s for s in sesiones if s not in ETAPA_PUERTA[numero_puerta]]
        if ajenas:
            raise Fallo("--reciclar lleva sesiones de esta etapa (%s): %s no." % (
                ", ".join(ETAPA_PUERTA[numero_puerta]), y_lista(ajenas)))
        repetidas = [x for x in sesiones if x in reciclajes(lista_decisiones, numero_puerta)]
        if repetidas:
            raise Fallo("%s ya se recicl%s en esta puerta: un reciclaje va una vez por sesión; ahora se decide con lo "
                        "que hay." % (texto_sesiones(repetidas), "ó" if len(repetidas) == 1 else "aron"))
    contra = not args.juez and (tomada != juicio["veredicto"] or set(sesiones) != set(juicio.get("sesiones") or []))
    if contra and len(motivo_dueno) < 10:
        raise Fallo("El juez dice %s. Para decidir distinto, agrega --motivo \"<por qué>\" (al menos 10 caracteres): "
                    "queda registrado como decisión del dueño contra el juez." % texto_juicio(juicio).lower())
    if tomada == "descartar" and not args.juez and len((args.descartar or juicio["texto"]).strip()) < 10:
        raise Fallo("--descartar lleva el motivo completo: es lo que queda como aprendizaje")
    a_confirmar = args.juez and tomada == "descartar" and producto["criterios"].get("confirmar_descartes") == "si"
    if a_confirmar:
        tomada = "pausar"
    registro_decision = {
        "puerta": numero_puerta, "fecha": ahora(), "desde": origen(), "vigente": True, "decision": tomada,
        "por": "juez" if args.juez else "dueño", "contra_juez": contra,
        "juicio": {clave: juicio.get(clave) for clave in ("fecha", "veredicto", "sesiones", "motivo_descarte",
                                                           "hallazgos", "texto", "rubrica")},
        "version": VERSION}
    if motivo_dueno:
        registro_decision["motivo_decision"] = motivo_dueno
    if sesiones and tomada == "reciclar":
        registro_decision.update(sesion=sesiones[0], sesiones=sesiones, resolver=juicio["texto"])
    if tomada == "seguir":
        registro_decision["riesgos"] = riesgos_de(juicio)
    for decision in lista_decisiones:
        if decision["puerta"] == numero_puerta:
            decision["vigente"] = False
    resolver_propuestas(producto, numero_puerta, tomada, sesiones)
    guardar(carpeta, producto)
    quien = "el juez" if args.juez else "el dueño"
    if tomada == "seguir":
        lista_decisiones.append(registro_decision)
        escribir_json(carpeta / "decisiones.json", lista_decisiones)
        siguiente = actualizar_estado(carpeta, producto)
        print("✔ Puerta %d · %s: seguir (decide %s%s)" % (numero_puerta, PUERTAS[numero_puerta], quien,
                                                          ", contra el juez" if contra else ""))
        if registro_decision["riesgos"]:
            print("· Riesgos a medir después del lanzamiento: %s. El PRD lleva la métrica y el umbral de cada uno." %
                  ", ".join(r["criterio"] for r in registro_decision["riesgos"]))
        regenerar_reporte(carpeta)
        actualizar_tablero(carpeta, producto)
        print("\n" + con_color(siguiente))
    elif tomada == "reciclar":
        reabiertas = reabrir_sesiones(carpeta, producto, registro, sesiones, lista_decisiones)
        lista_decisiones.append(registro_decision)
        escribir_json(carpeta / "decisiones.json", lista_decisiones)
        guardar(carpeta, producto)
        siguiente = actualizar_estado(carpeta, producto)
        print("✔ Puerta %d · %s: reciclar %s (decide %s)" % (numero_puerta, PUERTAS[numero_puerta],
                                                             texto_sesiones(sesiones), quien))
        print("· Se reabren: %s. Lo ya escrito se conserva; cada sesión tiene el presupuesto de una reapertura y una "
              "sola vez por puerta." % (", ".join(reabiertas) or "ninguna"))
        regenerar_reporte(carpeta)
        actualizar_tablero(carpeta, producto)
        print("\n" + con_color(siguiente))
    else:
        if tomada == "descartar":
            motivo = (args.descartar or "").strip() if not args.juez else "%s · %s. %s" % (
                juicio["motivo_descarte"], MOTIVOS_DESCARTE[juicio["motivo_descarte"]][0], juicio["texto"])
            por = "descarte en la puerta %d" % numero_puerta
        else:
            motivo = motivo_dueno or juicio["texto"]
            if a_confirmar:
                motivo = "Descarte del juez a confirmar por el dueño (%s · %s): %s" % (
                    juicio["motivo_descarte"], MOTIVOS_DESCARTE[juicio["motivo_descarte"]][0], juicio["texto"])
                registro_decision["a_confirmar"] = True
            por = "pausa en la puerta %d" % numero_puerta
        registro_decision["motivo"] = motivo
        lista_decisiones.append(registro_decision)
        escribir_json(carpeta / "decisiones.json", lista_decisiones)
        destino = mover_a_archivo(carpeta, producto, motivo, por)
        print("✔ Puerta %d · %s: %s (decide %s) · archivada en %s" % (
            numero_puerta, PUERTAS[numero_puerta], "descartada" if tomada == "descartar" else "pausada", quien,
            destino))
        print("· Motivo: %s" % motivo)
        regenerar_reporte(destino)
        actualizar_tablero(carpeta, producto)
        print("Siguiente paso: nada más con esta idea. Para recuperarla: `%s` (se reevalúa desde la puerta con lo ya "
              "investigado)." % orden("reabrir --idea %s" % destino.name, carpeta))


# ---------------------------------------------------------------------------------------------------------------
# Los textos de cada paso: el autor de una sesión, el revisor y el juez

def texto_sesion(carpeta, producto, sesion):
    """El texto para el chat (o el subagente) del autor de una sesión."""
    datos = SESION[sesion]
    sesion_datos = producto["sesiones"].get(sesion) or {}
    partes = ["Sigue hb-product con %s: sesión %s · %s. Tu rol: %s (references/equipo.md)." % (
        carpeta / "estado.md", sesion, datos["nombre"], texto_roles(sesion))]
    if sesion in INVESTIGACION and tipo_de(producto):
        partes.append("Idea %s%s." % (texto_tipo(producto), ": trabaja por analogía desde el inicio"
                                      if tipo_de(producto) == "nueva" else ""))
    if sesion_datos.get("correccion"):
        partes.append("Corrección que pidió el revisor: «%s». Corrige en esta misma pasada, sin búsquedas nuevas, y "
                      "vuelve a cerrar la sesión." % sin_punto(datos_revision(producto, sesion)["rondas"][-1][
                          "observaciones"]))
    reapertura = int(sesion_datos.get("reaperturas") or 0)
    if reapertura and not sesion_datos.get("correccion"):
        reciclada = [d for d in decisiones(carpeta) if d.get("decision") == "reciclar" and sesion in sesiones_de(d)]
        if reciclada:
            partes.append("El juez la recicló: «%s». Consigue eso y nada más; es la única vez en esta puerta." %
                          sin_punto(reciclada[-1].get("resolver") or ""))
        if sesion in CON_PRESUPUESTO:
            limites = presupuesto_reapertura(producto)
            partes.append("Reapertura %d: el presupuesto de esta pasada es de %d búsquedas y %d lecturas." % (
                reapertura, limites["busquedas"], limites["lecturas"]))
    if modo_autonomo(producto):
        partes.append("Modo autónomo: no preguntes nada; un dato que falta va como supuesto explícito y sigues.")
    return " ".join(partes + ["No hagas commit ni push."])


def texto_revision(carpeta, producto, sesion):
    ronda = len(datos_revision(producto, sesion).get("rondas") or []) + 1
    return ("Usa hb-product como revisor (references/equipo.md · Revisor) de la sesión %s · %s en %s. Lee su entregable "
            "(%s) y el registro (`uso`, `triangulacion`, `cobertura`), no el chat del autor, y comprueba la lista del "
            "revisor. Registra el resultado: `%s`.%s No corrijas nada tú mismo. No hagas commit ni push." % (
                sesion, SESION[sesion]["nombre"], carpeta, ", ".join(archivos_de(sesion)),
                orden("revision --sesion %s --resultado aprobada|devuelta --observaciones \"…\"" % sesion, carpeta),
                " Es la segunda revisión: si la devuelves, la sesión cierra igual y tus observaciones pasan al juez."
                if ronda > 1 else ""))


def texto_juez(carpeta, producto, numero_puerta):
    return ("Usa hb-product como juez de la puerta %d · %s (references/equipo.md · Juez) en %s. Lee los entregables, "
            "el registro, las revisiones (estado.md), `puerta --n %d` (con las propuestas) y `uso`, no los chats de los "
            "autores. Califica la rúbrica criterio por criterio, con los hallazgos que lo prueban, y registra: `%s`. "
            "Descartar solo con un motivo K1 a K6 y su evidencia (references/puertas.md). No hagas commit ni push." % (
                numero_puerta, PUERTAS[numero_puerta], carpeta, numero_puerta, orden(
                    "juicio --puerta %d --rubrica \"%s\" --veredicto seguir|reciclar|pausar|descartar --texto \"…\"" % (
                        numero_puerta, ",".join("%s=…" % c for c in claves_rubrica(numero_puerta))), carpeta)))


def opciones_decision(numero_puerta, carpeta, producto, juicio):
    """Los comandos de la decisión del dueño: primero el del juez; los demás llevan --motivo."""
    contra = ' --motivo "<por qué decides distinto del juez>"'
    opciones = [{"nombre": "Lo que dice el juez (%s)" % texto_juicio(juicio).lower(), "recomendado": True,
                 "comando": orden("decidir --puerta %d --juez" % numero_puerta, carpeta)}]
    for clave, nombre, resto in (("seguir", "Seguir", "--seguir"), ("reciclar", "Reciclar", "--reciclar <sesión>"),
                                 ("pausar", "Pausar", "--pausar"),
                                 ("descartar", "Descartar", "--descartar \"<motivo>\"")):
        if clave != juicio["veredicto"]:
            opciones.append({"nombre": nombre, "recomendado": False,
                             "comando": orden("decidir --puerta %d %s%s" % (numero_puerta, resto, contra), carpeta)})
    return opciones


def pasos(carpeta, producto, registro):
    """El paso siguiente: [líneas] según lo que hay en el disco."""
    abiertas = sesiones_abiertas(carpeta, producto)
    revisiones = revisiones_pendientes(producto)
    lineas = []
    if abiertas == ["0"]:
        semanas = producto["criterios"].get("presupuesto_semanas")
        lineas += ["1. Este chat · Sesión 0 · Encargo · %s · %s" % (texto_roles("0"), texto_modelo(producto, "alto")),
                   "   Haz todas las preguntas en una sola tanda (SKILL.md · Sesión 0) y completa %s y %s (%s). "
                   "Registra el objetivo (`objetivo --mercados … --idiomas … --tiendas …`), el encargo (`encargo "
                   "--objetivo … --persona … --residencia … --costos-fijos …`) y el tipo de idea provisional (`tipo "
                   "--existente|--variante|--nueva --provisional --motivo …`), y cierra la sesión con lo que usó el "
                   "triaje (3 búsquedas como máximo):" % (
                       carpeta / "00-idea.md", carpeta / "criterios.md",
                       "el presupuesto de semanas ya está registrado: %s" % plural(semanas, "semana") if semanas
                       else "el presupuesto de semanas va con `criterio`"),
                   "   " + orden("cerrar --sesion 0 --busquedas <n> --lecturas <n>", carpeta)]
        return lineas
    if abiertas or revisiones:
        if len(abiertas) + len(revisiones) > 1:
            lineas += ["Puedes abrir estos chats en paralelo (o un subagente por paso en el modo orquestado):", ""]
        sin_herramienta = False
        indice = 0
        for sesion in abiertas:
            indice += 1
            datos = SESION[sesion]
            lineas.append("%d. Chat nuevo · Sesión %s · %s · %s · %s" % (
                indice, sesion, datos["nombre"], texto_roles(sesion), texto_modelo(producto, datos["modelo"])))
            comando = abrir_chat(producto, carpeta, datos["modelo"])
            if comando:
                lineas.append("   Abrir: %s" % comando)
            sin_herramienta = sin_herramienta or not comando
            lineas += ["   Lee: %s" % datos["lee"], "   Texto para pegar:",
                       "     " + texto_sesion(carpeta, producto, sesion)]
        for sesion in revisiones:
            indice += 1
            lineas.append("%d. Chat nuevo · Revisión de la sesión %s · Revisor · %s" % (
                indice, sesion, texto_modelo(producto, NIVEL_REVISOR)))
            comando = abrir_chat(producto, carpeta, NIVEL_REVISOR)
            if comando:
                lineas.append("   Abrir: %s" % comando)
            sin_herramienta = sin_herramienta or not comando
            lineas += ["   Texto para pegar:", "     " + texto_revision(carpeta, producto, sesion)]
        if sin_herramienta:
            lineas += ["", "Para que cada chat traiga el comando que lo abre con su modelo y su esfuerzo: `%s` "
                       "(una vez; references/modelos.md)." % orden("modelos --herramienta <claude|copilot>", carpeta)]
        return lineas
    numero_puerta = puerta_pendiente(carpeta, producto)
    if numero_puerta:
        juicio = juicio_vigente(producto, numero_puerta)
        if not juicio:
            lineas += ["Puerta %d · %s: le toca al juez." % (numero_puerta, PUERTAS[numero_puerta]),
                       "1. Chat nuevo · Juez · %s" % texto_modelo(producto, NIVEL_JUEZ)]
            comando = abrir_chat(producto, carpeta, NIVEL_JUEZ)
            if comando:
                lineas.append("   Abrir: %s" % comando)
            lineas += ["   Texto para pegar:", "     " + texto_juez(carpeta, producto, numero_puerta)]
            return lineas
        lineas += lineas_juicio(juicio)
        if modo_autonomo(producto):
            lineas += ["", "Modo autónomo: se aplica el veredicto del juez (el orquestador corre este comando; nunca "
                           "otro):", "   " + orden("decidir --puerta %d --juez" % numero_puerta, carpeta)]
        else:
            lineas += ["", "Terminal · La decisión es tuya, con el juicio delante (el agente nunca corre este "
                           "comando). Elige una:"]
            for opcion in opciones_decision(numero_puerta, carpeta, producto, juicio):
                lineas.append("   %s%s: %s" % ("★ " if opcion["recomendado"] else "", opcion["nombre"],
                                                opcion["comando"]))
        return lineas
    lineas += ["Proceso cerrado: el PRD y los documentos legales están aprobados y no queda ningún paso de hb-product "
               "%s." % VERSION,
               "Para construir, pide una funcionalidad del PRD a la vez citando su ID (por ejemplo: \"Implementa F-01 "
               "de %s\"): eso lo hace hb-implement." % (carpeta / "04-prd.md")]
    return lineas


def cmd_revision(args):
    carpeta, producto, registro = abrir(args)
    sesion = args.sesion
    if sesion not in SESION:
        raise Fallo("No existe la sesión '%s'. Las que hay: %s" % (sesion, ", ".join(SESION)))
    if not con_revision(sesion):
        raise Fallo("La sesión %s no pasa por el revisor: %s." % (sesion, "es la entrevista del dueño" if sesion == "0"
                                                                  else "termina en una puerta y la califica el juez"))
    if estado_revision(producto, sesion) != "pendiente":
        raise Fallo("La sesión %s no tiene una revisión pendiente: %s." % (
            sesion, "todavía no cerró" if not cerrada(producto, sesion) else "ya está %s" % estado_revision(
                producto, sesion)))
    observaciones = (args.observaciones or "").strip()
    if args.resultado == "devuelta" and len(observaciones) < 10:
        raise Fallo("Una revisión devuelta lleva --observaciones: qué corregir, punto por punto")
    linea = linea_de_sesion(sesion)
    if args.resultado == "aprobada" and linea:
        sin_implicacion = [h["id"] for h in registro.hallazgos.values() if h["linea"] == linea
                           and not (h.get("implica") or h.get("sin_implicacion"))]
        if sin_implicacion:
            raise Fallo("No se puede aprobar: %s sin implicación de producto (punto 4 de la lista del revisor). "
                        "Devuélvela con esa observación." % y_lista(sin_implicacion))
    datos = producto["sesiones"].setdefault(sesion, {})
    revision = datos.setdefault("revision", {"rondas": []})
    revision["rondas"].append({"fecha": ahora(), "desde": origen(), "resultado": args.resultado,
                               "observaciones": observaciones})
    devueltas = sum(1 for r in revision["rondas"] if r["resultado"] == "devuelta")
    if args.resultado == "aprobada":
        revision["estado"] = "aprobada"
        mensaje = "aprobada"
    elif devueltas == 1:
        revision["estado"] = "devuelta"
        datos.pop("cerrada", None)
        datos["correccion"] = ahora()
        mensaje = "devuelta: el autor corrige una vez, en la misma pasada y sin búsquedas nuevas, y vuelve a cerrar"
    else:
        revision["estado"] = "observada"
        mensaje = "devuelta por segunda vez: la sesión cierra igual y las observaciones pasan al juez"
    invalidar_juicios(producto, sesion)
    guardar(carpeta, producto)
    siguiente = actualizar_estado(carpeta, producto)
    print("✔ Revisión de la sesión %s · %s: %s" % (sesion, SESION[sesion]["nombre"], mensaje))
    actualizar_tablero(carpeta, producto)
    print("\n" + siguiente)


def texto_pasada(pasada):
    """'13 de 8 búsquedas y 10 de 5 lecturas en la reapertura 1'. Sin tope de lecturas (el triaje de la sesión 0):
    '2 de 3 búsquedas y 4 lecturas'."""
    limites = pasada["presupuesto"]
    return "%d de %d búsquedas y %s %s" % (
        pasada.get("busquedas", 0), limites["busquedas"], "%d de %d lecturas" % (
            pasada.get("lecturas", 0), limites["lecturas"]) if limites.get("lecturas") is not None else plural(
            pasada.get("lecturas", 0), "lectura"),
        "en la reapertura %d" % pasada["reapertura"] if pasada["reapertura"] else "en la primera pasada")


def registrar_pasada(producto, sesion, uso, presupuesto=None):
    """Anota lo que usó una línea en esta pasada (`cerrar --busquedas --lecturas`) con el presupuesto de la pasada: el
    original la primera vez y la mitad en cada reapertura (feedback #34), o el que se pasa (el triaje de la sesión 0,
    feedback #72 i). `uso` queda como la suma de las pasadas."""
    datos = producto["sesiones"].setdefault(sesion, {})
    reapertura = pasada_vigente(producto, sesion)
    pasadas = datos.setdefault("pasadas", [])
    if not pasadas and datos.get("uso") and reapertura:  # un registro anterior: el uso de la primera pasada
        pasadas.append(dict(datos["uso"], reapertura=0, presupuesto=presupuesto_de(producto)))
    pasada = {"reapertura": reapertura, "busquedas": int(uso.get("busquedas") or 0),
              "lecturas": int(uso.get("lecturas") or 0), "fecha": ahora(),
              "presupuesto": presupuesto or (presupuesto_reapertura(producto) if reapertura
                                             else presupuesto_de(producto))}
    pasadas[:] = [p for p in pasadas if p["reapertura"] != reapertura] + [pasada]
    datos["uso"] = {clave: sum(int(p.get(clave) or 0) for p in pasadas) for clave in ("busquedas", "lecturas")}
    return pasada


def estado_pasada(pasada):
    """'primera pasada con 11 de 10 lecturas' (solo lo excedido) o 'reapertura 1 dentro del presupuesto'."""
    nombre = "reapertura %d" % pasada["reapertura"] if pasada["reapertura"] else "primera pasada"
    excedido = [(clave, pasada.get(clave, 0), pasada["presupuesto"][clave]) for clave in ("busquedas", "lecturas")
                if pasada["presupuesto"].get(clave) is not None and pasada.get(clave, 0) > pasada["presupuesto"][clave]]
    if not excedido:
        return "%s dentro del presupuesto" % nombre
    return "%s con %s" % (nombre, " y ".join("%d de %d %s" % (usado, limite, "búsquedas" if clave == "busquedas"
                                                            else "lecturas") for clave, usado, limite in excedido))


def excedida(pasada):
    return any(pasada.get(clave, 0) > pasada["presupuesto"][clave] for clave in ("busquedas", "lecturas"))


def pasadas_excedidas(producto, sesiones=CON_PRESUPUESTO, vigente=False):
    """Las sesiones con alguna pasada que se pasó de su presupuesto, con el estado de cada pasada (feedback #62):
    [(sesión, 'primera pasada con 11 de 10 lecturas; reapertura 1 dentro del presupuesto')]. Un registro anterior, sin
    pasadas, compara el total con el presupuesto original. Con vigente=True (el aviso de las puertas, feedback #76),
    solo las sesiones cuya última pasada se excedió: lo de una pasada anterior ya lo dijo la puerta que la siguió, y
    `estado` guarda la historia completa."""
    resultado = []
    for sesion in sesiones:
        datos = producto["sesiones"].get(sesion) or {}
        pasadas = sorted(datos.get("pasadas") or [], key=lambda p: p["reapertura"])
        if (excedida(pasadas[-1]) if vigente and pasadas else any(excedida(pasada) for pasada in pasadas)):
            resultado.append((sesion, "; ".join(estado_pasada(pasada) for pasada in pasadas)))
        uso, limites = datos.get("uso") or {}, presupuesto_de(producto)
        if not pasadas and any(int(uso.get(clave) or 0) > limites[clave] for clave in ("busquedas", "lecturas")):
            resultado.append((sesion, "%d de %d búsquedas y %d de %d lecturas en total" % (
                int(uso.get("busquedas") or 0), limites["busquedas"], int(uso.get("lecturas") or 0),
                limites["lecturas"])))
    return resultado


def texto_excedidas(excedidas):
    """'1d: primera pasada con 11 de 10 lecturas; reapertura 1 dentro del presupuesto · 3: …'."""
    return " · ".join("%s: %s" % par for par in excedidas)


def sin_punto(texto):
    """El texto sin su punto final, para los que se muestran con uno: «… con él.» no sale como «… con él..» (feedback
    #79 e). Los puntos suspensivos quedan."""
    texto = str(texto).rstrip()
    return texto[:-1].rstrip() if texto.endswith(".") and not texto.endswith("..") else texto


def primera_mayuscula(texto):
    return texto[:1].upper() + texto[1:]


def decisiones(carpeta):
    return leer_json(carpeta / "decisiones.json", []) or []


def sesiones_de(decision):
    """Las sesiones de un ajuste (o de una recomendación): `sesiones` si reabrió varias a la vez (feedback #65), si
    no `sesion`; [] si no ajusta ninguna."""
    return list(decision.get("sesiones") or ([decision["sesion"]] if decision.get("sesion") else []))


def texto_ajuste(decision):
    """' la sesión 2' o ' las sesiones 2 y 3' de un ajuste, o '' si no ajusta ninguna."""
    sesiones = sesiones_de(decision)
    return " " + texto_sesiones(sesiones) if sesiones else ""


def vigente(lista_decisiones, numero_puerta):
    """La última decisión vigente de una puerta, o None."""
    for decision in reversed(lista_decisiones):
        if decision["puerta"] == numero_puerta and decision.get("vigente"):
            return decision
    return None


def cerrada(producto, sesion):
    return bool(producto["sesiones"].get(sesion, {}).get("cerrada"))


def dependientes(nodo):
    """Todo lo que depende, directa o indirectamente, de una sesión o de una puerta."""
    encontrados, cola = [], [nodo]
    while cola:
        actual = cola.pop()
        for otro, previos in DEPENDE.items():
            if actual in previos and otro not in encontrados:
                encontrados.append(otro)
                cola.append(otro)
    return encontrados


def pasada_vigente(producto, sesion):
    """La pasada en curso o la última de una sesión: 0 la primera y n la reapertura n (feedback #34 y #59)."""
    datos = producto["sesiones"].get(sesion) or {}
    return int(datos.get("reaperturas") or (1 if datos.get("reabierta") else 0))


def pasada_de(fila):
    """La pasada de una fila de consumo: una fila anotada antes de #59, sin pasada, es la primera."""
    return int(fila.get("pasada") or 0)


def nombre_pasada(sesion, pasada):
    """'1c' para la primera pasada y '1c (reapertura 1)' para una reapertura."""
    return "%s (reapertura %d)" % (sesion, pasada) if pasada else sesion


def nombre_consumo(fila):
    if fila["sesion"] == "orquestador":
        return "orquestador (%s)" % fila["chat"] if fila.get("chat") else "orquestador"
    if fila.get("rol") == "juez":
        return "juez de la puerta %s" % fila["sesion"][1]
    return nombre_pasada(fila["sesion"], pasada_de(fila)) + (" · revisor" if fila.get("rol") == "revisor" else "")


def chats_orquestador(filas):
    """Las filas del chat orquestador por su chat, {chat: fila} (feedback #60). Una fila anotada antes de `--chat` es
    orq-<n>, por su orden entre las del orquestador: así se puede actualizar sin migrar el registro."""
    resultado, orden_ = {}, 0
    for fila in filas:
        if fila["sesion"] == "orquestador":
            orden_ += 1
            resultado.setdefault(fila.get("chat") or "orq-%d" % orden_, fila)
    return resultado


def chat_nuevo(filas):
    """El --chat de un chat orquestador que todavía no anotó: orq-<n> libre."""
    usados = chats_orquestador(filas)
    numero_ = len(usados) + 1
    while "orq-%d" % numero_ in usados:
        numero_ += 1
    return "orq-%d" % numero_


def chat_anterior(filas):
    """El --chat de la última fila del orquestador que se anotó (la del chat que sigue al leer «continúa»), o None."""
    chats = list(chats_orquestador(filas).items())  # con la misma fecha (al minuto), la que se anotó después
    return max(enumerate(chats), key=lambda par: (par[1][1].get("fecha") or "", par[0]))[1][0] if chats else None


def cubre(fila, solo_incluye=False):
    """Las pasadas que cubre una fila de consumo, {(sesión, pasada)}: la suya (si es de una sesión) y las de
    --incluye. Una sesión de --incluye sin pasadas anotadas (`pasadas_incluye`, antes de #59) es la primera."""
    if fila.get("rol") in ("revisor", "juez"):  # el revisor y el juez van en su fila: no cubren la pasada del autor
        return set()
    pares = set() if solo_incluye or fila["sesion"] == "orquestador" else {(fila["sesion"], pasada_de(fila))}
    extra = fila.get("pasadas_incluye") or {}
    for sesion in fila.get("incluye") or []:
        pares.update((sesion, int(p)) for p in extra.get(sesion) or [0])
    return pares


def pasadas_cerradas(producto):
    """Las pasadas cerradas de cada sesión, [(sesión, pasada)]: las anteriores a una reapertura (solo se reabre lo
    cerrado) y la vigente si volvió a cerrar (feedback #59)."""
    resultado = []
    for sesion in SESIONES:
        vigente_ = pasada_vigente(producto, sesion["id"])
        resultado += [(sesion["id"], p) for p in range(vigente_)]
        if cerrada(producto, sesion["id"]):
            resultado.append((sesion["id"], vigente_))
    return resultado


def sin_consumo(producto):
    """Las pasadas cerradas que no tienen su consumo anotado (ni las cubre una fila con --incluye): '1c' para la
    primera pasada y '1c (reapertura 1)' para una reapertura (feedback #59)."""
    anotadas = set()
    for fila in producto.get("consumo", []):
        anotadas |= cubre(fila)
    return [nombre_pasada(s, p) for s, p in pasadas_cerradas(producto) if (s, p) not in anotadas]


def texto_sesiones(sesiones):
    """'la sesión 0' o 'las sesiones 0, 1a y 1b': nunca un número suelto que se confunda con un costo."""
    if len(sesiones) == 1:
        return "la sesión %s" % sesiones[0]
    return "las sesiones %s y %s" % (", ".join(sesiones[:-1]), sesiones[-1])


def texto_siguiente(carpeta, producto, registro=None):
    registro = registro or Registro(carpeta, producto["criterios"])
    tipo = tipo_de(producto)
    titulo = "Siguiente paso · %s (%s)" % (producto["nombre"], "idea %s" % texto_tipo(producto) if tipo
                                           else "tipo de idea sin registrar")
    avisos = avisos_siguiente(carpeta, producto, registro)
    return "\n".join([titulo, ""] + pasos(carpeta, producto, registro) + ([""] + avisos if avisos else []))


def sin_orquestador(producto):
    """Las sesiones cerradas que ningún chat orquestador anotó todavía (`consumo --sesion orquestador --incluye`) y
    que no tienen su propio costo en USD: las que puede haber corrido el chat orquestador de ahora (feedback #46)."""
    filas = producto.get("consumo") or []
    cubiertas = set().union(*[cubre(f) for f in filas if f["sesion"] == "orquestador"])
    con_usd = {(f["sesion"], pasada_de(f)) for f in filas if f["sesion"] != "orquestador" and con_costo(f)}
    # en su pasada vigente: es la que --incluye anota (feedback #59)
    return [s["id"] for s in SESIONES if cerrada(producto, s["id"])
            and (s["id"], pasada_vigente(producto, s["id"])) not in cubiertas | con_usd]


def comando_orquestador(carpeta, producto, sesiones=None):
    """El `consumo` del chat orquestador, armado: el total de /cost (incluye a sus subagentes), sin tokens para no
    contarlos dos veces, con --incluye de las sesiones que corrió ese chat. Sin lista, las que ningún orquestador
    anotó todavía (`sin_orquestador`): el orquestador deja solo las que lanzó él. --chat identifica la fila del chat
    (feedback #60): la del último que anotó, que lo más común es que sea este mismo (/cost es acumulado y la
    actualiza); un chat que no anotó antes cambia a `chat_nuevo`."""
    filas = producto.get("consumo") or []
    hechas = sin_orquestador(producto) if sesiones is None else list(sesiones)
    return orden("consumo --sesion orquestador%s --costo '<USD que muestra /cost>' --chat %s" % (
        " --incluye %s" % ",".join(hechas) if hechas else "", chat_anterior(filas) or chat_nuevo(filas)), carpeta)


def recordatorio_costo(carpeta, producto):
    """El recordatorio de /cost que el orquestador pone arriba en cada parada y en el mensaje final (feedback #46), con
    la fila del chat (feedback #60)."""
    filas = producto.get("consumo") or []
    anterior = chat_anterior(filas)
    return ("Antes de decidir o de cerrar este chat: corre /cost aquí (el total incluye a los subagentes) y anótalo "
            "con este comando, con --incluye solo de las sesiones que lanzó este chat: %s%s" % (
                comando_orquestador(carpeta, producto),
                " (--chat %s es la fila del último chat que anotó: si fue este, /cost es acumulado y la actualiza; si "
                "este chat no anotó antes, usa --chat %s)" % (anterior, chat_nuevo(filas)) if anterior else ""))


def avisos_siguiente(carpeta, producto, registro):
    """Lo que `siguiente` dice debajo de los pasos: la puerta recién decidida, las líneas a revisar por cambio de tipo,
    los vacíos por límite de las herramientas (no detienen nada) y el consumo sin anotar."""
    avisos = []
    for numero_puerta in (3, 2, 1):  # solo la última puerta decidida: es la que abrió el paso que sigue
        decision = vigente(decisiones(carpeta), numero_puerta)
        if decision and decision["decision"] == "seguir" and not avisos:
            avisos.append("Puerta %d: seguir, decidida el %s por %s%s; para deshacerla: `%s`" % (
                numero_puerta, decision["fecha"].replace("T", " "), "el juez" if decision.get("por") == "juez"
                else "el dueño", " (%s)" % decision["desde"] if decision.get("desde") else "",
                orden("decidir --puerta %d --reabrir" % numero_puerta, carpeta)))
    if sesiones_abiertas(carpeta, producto) and cerrada(producto, "1a"):
        revisar = a_revisar_por_tipo(producto, registro)
        if revisar:
            avisos.append("⚠ A revisar por cambio de tipo (la idea es %s): %s." % (tipo_de(producto),
                                                                                  texto_revisar(revisar)))
    herramienta = [v for v in registro.vacios.values() if v.get("motivo") == "herramienta"]
    if herramienta:
        avisos.append("· %s por límite de las herramientas: no detiene%s nada; con un navegador o un CSV de reseñas se "
                      "puede completar después (references/investigacion.md · Fuentes difíciles)." % (
                          plural(len(herramienta), "vacío"), "" if len(herramienta) == 1 else "n"))
    pendientes = sin_consumo(producto) if producto.get("consumo") else []  # solo si ya se anotó alguno
    if pendientes:
        avisos.append("Consumo sin anotar (opcional) de %s: al cerrar cada chat, `%s`" % (
            texto_sesiones(pendientes), orden("consumo --sesion <id> --costo '<USD>'", carpeta)))
    lista_decisiones = decisiones(carpeta)
    sin_sesiones = not any(not cerrada(producto, s["id"]) and disponible(producto, lista_decisiones, s["id"])
                           for s in SESIONES)
    filas = producto.get("consumo") or []
    if filas and sin_sesiones and sin_orquestador(producto):
        avisos.append("Consumo del chat orquestador (si lo usaste): al terminar, anota lo que muestre /cost (en "
                      "Copilot, /usage, con --creditos en vez de --costo); ese total ya incluye a los subagentes. En "
                      "--incluye, solo las sesiones que corrió ese chat:")
        avisos.append("   " + comando_orquestador(carpeta, producto))
    return avisos


def texto_encargo(producto):
    """'ingreso pasivo pequeño · persona natural en PE · costos fijos 5 USD al mes · ventajas: …'."""
    encargo = producto.get("encargo") or {}
    partes = []
    if encargo.get("objetivo"):
        partes.append(OBJETIVOS_DUENO.get(encargo["objetivo"], encargo["objetivo"]))
    if encargo.get("persona"):
        partes.append("%s%s" % (PERSONAS.get(encargo["persona"], encargo["persona"]),
                                " en %s" % encargo["residencia"] if encargo.get("residencia") else ""))
    if encargo.get("costos_fijos_mes") is not None:
        partes.append("costos fijos de %s %s al mes" % (numero(float(encargo["costos_fijos_mes"])),
                                                        producto["criterios"]["moneda"]))
    for clave, nombre in (("ventajas", "ventajas"), ("no_cuenta", "no cuenta en contra"),
                          ("ingresos_aceptados", "ingresos aceptados"), ("ingresos_vetados", "ingresos vetados")):
        if encargo.get(clave):
            partes.append("%s: %s" % (nombre, encargo[clave]))
    return " · ".join(partes) or "sin registrar (`encargo`, en la sesión 0)"


def texto_estado_sesion(producto, lista_decisiones, sesion):
    datos = producto["sesiones"].get(sesion) or {}
    if datos.get("correccion") and not datos.get("cerrada"):
        return "en corrección (la devolvió el revisor)"
    if not datos.get("cerrada"):
        return "abierta" if disponible(producto, lista_decisiones, sesion) else "en espera"
    estado = "cerrada el %s" % datos["cerrada"][:10]
    revision = estado_revision(producto, sesion)
    if revision:
        estado += " · revisión %s" % {"pendiente": "pendiente", "aprobada": "aprobada",
                                      "observada": "con observaciones para el juez"}[revision]
    return estado


def texto_resumen(carpeta, producto, registro):
    criterios = producto["criterios"]
    tipo = producto.get("tipo")
    lista_decisiones = decisiones(carpeta)
    claves = [h for h in registro.hallazgos.values() if h.get("critico")]
    sin_triangular = [h["id"] for h in claves if not registro.evaluar(h)["triangulado"]]
    lineas = [
        "- **Idea:** %s · creada el %s · modo %s%s" % (
            producto["nombre"], producto["creado"], criterios.get("modo", "guiado"),
            " (los descartes del juez quedan pausados para el dueño)" if criterios.get("confirmar_descartes") == "si"
            else ""),
        "- **Encargo:** %s" % texto_encargo(producto),
        "- **Tipo de idea:** %s" % ("%s (%s)" % (texto_tipo(producto), tipo["motivo"]) if tipo else "sin registrar (la "
                                    "sesión 0 registra uno provisional y la 1a lo confirma)"),
        "- **Criterios:** prioridad baja bajo %s/25 · vigencia de %s meses (%s la estadística oficial y los estudios "
        "académicos) · %s fuentes independientes · %s · %s semanas" % (
            criterios["prioridad_baja"], criterios["vigencia_meses"], criterios["vigencia_larga_meses"],
            criterios["fuentes_minimas"], texto_meta(producto), numero(float(criterios["presupuesto_semanas"] or 0))),
        "- **Evidencia:** %d fuentes · %d hallazgos (%d clave, %d sin triangular%s) · %d competidores en la matriz "
        "· %d diferenciadores" % (
            len(registro.fuentes), len(registro.hallazgos), len(claves), len(sin_triangular),
            (": " + ", ".join(sin_triangular)) if sin_triangular else "", len(registro.competidores),
            len(registro.diferenciadores)),
    ]
    objetivo = objetivo_de(producto)
    if objetivo:
        mapa = cobertura(producto, registro)
        huecos = sum(1 for filas in mapa.values() for fila in filas if fila[2] == "falta")
        vacios = [fila[3] for filas in mapa.values() for fila in filas if fila[2] == "vacio"]
        parciales = [v for v, _ in vacios_parciales(registro)]
        lineas.append("- **Objetivo:** mercados %s · idiomas %s · tiendas %s · cobertura: %s sin registrar, %s%s%s" % (
                          ", ".join(objetivo["mercados"]) or "—", ", ".join(objetivo["idiomas"]) or "—",
                          ", ".join(objetivo["tiendas"]) or "ninguna", plural(huecos, "hueco"),
                          plural(len(vacios), "vacío"),
                          " (%d por límite de las herramientas)" % sum(1 for v in vacios if v["motivo"] == "herramienta")
                          if vacios else "",
                          ", %s (%s)" % (plural(len(parciales), "vacío parcial", "vacíos parciales"), ", ".join(
                              v["id"] for v in parciales)) if parciales else ""))
    else:
        lineas.append("- **Objetivo:** sin registrar (mercados, idiomas y tiendas: `objetivo`, en la sesión 0)")
    lineas.append("- **Hallazgos por peldaño:** %s" % texto_peldanos(conteo_peldanos(registro)))
    faltan_uso = sin_uso(carpeta, producto, registro)
    if faltan_uso:
        lineas.append("- **Data sin usar:** %s (`uso`)" % ", ".join(i for i, _ in faltan_uso))
    revisar = a_revisar_por_tipo(producto, registro)
    if revisar:
        lineas.append("- **A revisar por cambio de tipo:** %s" % texto_revisar(revisar))
    excedidas = pasadas_excedidas(producto)
    if excedidas:
        lineas.append("- **Presupuesto excedido:** %s" % texto_excedidas(excedidas))
    if producto.get("factibilidad"):
        nota = factibilidad_calculada(producto)
        lineas.append("- **Factibilidad (1h):** %s%s" % (plural(producto["factibilidad"]["semanas"], "semana"),
                                                          " · nota %d: %s" % nota if nota else ""))
    puntaje = producto.get("puntaje")
    if puntaje:
        lineas.append("- **Puntaje:** %d/25 (%s) · confianza global %s · prioridad %s" % (
            puntaje["total"], ", ".join("%s %d" % (c, v) for c, v in puntaje["valores"].items()),
            NIVELES[confianzas(registro)[1]], prioridad(producto)))
    escenarios = producto.get("escenarios")
    if escenarios:
        lineas.append("- **Escenario base:** %s %s al mes%s" % (
            numero(escenarios["base"]), escenarios["moneda"],
            " · " + " · ".join(escenarios["rotulos"]) if escenarios["rotulos"] else ""))
    consumo = producto.get("consumo", [])
    if consumo:
        lineas.append("- **Consumo anotado:** %s · total %s%s" % (
            " · ".join("%s: %s" % ("orquestador" if fila["sesion"] == "orquestador" else "sesión %s" % nombre_consumo(
                fila), texto_consumo(fila)) for fila in consumo),
            texto_total(consumo), " (sin anotar: %s)" % texto_sesiones(sin_consumo(producto))
            if sin_consumo(producto) else ""))
    cambios = producto.get("criterios_cambios", [])
    if cambios:
        lineas.append("- **Criterios cambiados después de la sesión 0:** %s" % "; ".join(
            "%s de %s a %s el %s (%s)" % (c["clave"], c["antes"], c["despues"], c["fecha"][:10], c["motivo"])
            for c in cambios))
    lineas += ["", "| Sesión | Autor | Estado |", "| --- | --- | --- |"]
    for sesion in SESIONES:
        estado = texto_estado_sesion(producto, lista_decisiones, sesion["id"])
        if any(s == sesion["id"] for s, _, _ in revisar):
            estado += " · a revisar por cambio de tipo"
        observacion = observadas(producto, [sesion["id"]]).get(sesion["id"])
        if observacion:
            estado += " · observaciones: %s" % observacion
        lineas.append("| %s · %s | %s | %s |" % (sesion["id"], sesion["nombre"], texto_roles(sesion["id"]), estado))
    lineas += ["", "| Puerta | Juicio | Decisión |", "| --- | --- | --- |"]
    for numero_puerta, nombre in PUERTAS.items():
        juicio = juicio_vigente(producto, numero_puerta)
        decision = vigente(lista_decisiones, numero_puerta)
        if decision:
            detalle = "%s el %s por %s%s" % (
                decision["decision"] + texto_ajuste(decision), decision["fecha"].replace("T", " "),
                "el juez" if decision.get("por") == "juez" else "el dueño",
                " · **contra el juez**: %s" % decision.get("motivo_decision", "") if decision.get("contra_juez") else "")
        else:
            detalle = "pendiente"
        lineas.append("| P%d · %s | %s | %s |" % (numero_puerta, nombre, texto_juicio(juicio) if juicio else "—",
                                                 detalle))
    return "\n".join(lineas)


def bloque(texto, nombre, contenido):
    """Reemplaza lo que hay entre <!-- producto:nombre --> y <!-- /producto:nombre -->."""
    patron = re.compile(r"(<!-- producto:%s -->\n).*?(<!-- /producto:%s -->)" % (nombre, nombre), re.S)
    if not patron.search(texto):
        return texto.rstrip("\n") + "\n\n<!-- producto:%s -->\n%s\n<!-- /producto:%s -->\n" % (
            nombre, contenido, nombre)
    return patron.sub(lambda m: m.group(1) + contenido + "\n" + m.group(2), texto)


def actualizar_estado(carpeta, producto):
    """Reescribe los bloques de estado.md que mantiene el script y devuelve el texto del paso siguiente."""
    registro = Registro(carpeta, producto["criterios"])  # siempre del disco: el comando pudo escribir después de abrir
    siguiente = texto_siguiente(carpeta, producto, registro)
    ruta = carpeta / "estado.md"
    if ruta.is_file():
        texto = ruta.read_text(encoding="utf-8")
    else:
        texto = plantilla("estado.md", producto)
    texto = bloque(texto, "siguiente", "```text\n%s\n```" % siguiente)
    texto = bloque(texto, "resumen", texto_resumen(carpeta, producto, registro))
    escribir(ruta, texto)
    return siguiente


def plantilla(nombre, producto):
    texto = (PLANTILLAS / nombre).read_text(encoding="utf-8")
    titulo = producto["nombre"]
    if nombre.endswith(".json"):
        titulo = json.dumps(titulo, ensure_ascii=False)[1:-1]  # un nombre con comillas no rompe el JSON
    return texto.replace("{{NOMBRE}}", titulo).replace("{{FECHA}}", producto["creado"])


def ideas_archivadas(carpeta):
    base = carpeta / "archivo"
    if not base.is_dir():
        return []
    return sorted(p for p in base.iterdir() if (p / "producto.json").is_file())


def mover_a_archivo(carpeta, producto, motivo, por):
    producto["archivo"] = {"fecha": ahora(), "motivo": motivo, "por": por}
    guardar(carpeta, producto)
    actualizar_estado(carpeta, producto)
    base = carpeta / "archivo"
    base.mkdir(exist_ok=True)
    destino, intento = base / producto["slug"], 2
    while destino.exists():
        destino = base / ("%s-%d" % (producto["slug"], intento))
        intento += 1
    destino.mkdir()
    for elemento in sorted(carpeta.iterdir()):
        if elemento.name not in ("archivo", CANDADO):
            shutil.move(str(elemento), str(destino / elemento.name))
    return destino


# ---------------------------------------------------------------------------------------------------------------
# Comandos

def cmd_nuevo(args):
    carpeta = resolver_carpeta(args)
    if args.raiz and not Path(os.path.abspath(os.path.expanduser(args.raiz))).is_dir():
        raise Fallo("--raiz: no existe la carpeta %s" % os.path.abspath(os.path.expanduser(args.raiz)))
    if (carpeta / "producto.json").exists():
        raise Fallo("Ya hay una idea activa en %s (%s). Para empezar otra, archívala antes: `archivar --motivo "
                    "\"<motivo>\"`." % (carpeta, cargar(carpeta)["nombre"]))
    carpeta.mkdir(parents=True, exist_ok=True)
    with bloqueo(carpeta):
        criterios = dict(CRITERIOS_DEFECTO)
        if args.meta is not None:
            criterios["meta_ingresos_mes"] = positivo(args.meta, "--meta")
        if args.semanas is not None:
            criterios["presupuesto_semanas"] = positivo(args.semanas, "--semanas")
        if args.moneda:
            criterios["moneda"] = args.moneda.upper()
        if args.autonomo:
            criterios["modo"] = "autonomo"
        if args.confirmar_descartes:
            criterios["confirmar_descartes"] = "si"
        encargo = leer_encargo(args, {})
        objetivo = {d: etiquetas(getattr(args, d), d) for d in DIMENSIONES}
        objetivo = {d: v for d, v in objetivo.items() if v is not None} or None  # se completa con `objetivo`
        producto = {"formato": FORMATO, "version": VERSION, "nombre": args.nombre.strip(), "slug": slug(args.nombre),
                    "creado": hoy().isoformat(), "tipo": None, "tipo_historial": [], "criterios": criterios,
                    "criterios_cambios": [], "sesiones": {}, "intentos": [], "puntaje": None, "escenarios": None,
                    "archivo": None, "objetivo": objetivo, "objetivo_cambios": [], "modelos": {}, "herramienta": None,
                    "propuestas": [], "consumo": [], "encargo": encargo, "juicios": []}
        if args.raiz:
            fijar_raiz(carpeta, producto, args.raiz)
        creados, existentes = [], []
        for origen_plantilla, destino in ARCHIVOS_PLANTILLA:
            ruta = carpeta / destino
            if ruta.exists():
                existentes.append(destino)  # nunca se pisa lo que ya está
                continue
            escribir(ruta, plantilla(origen_plantilla, producto))
            creados.append(destino)
        for linea in LINEAS:
            if not ruta_linea(carpeta, linea).exists():
                escribir_json(ruta_linea(carpeta, linea), linea_vacia(linea))
        if not (carpeta / "decisiones.json").exists():
            escribir_json(carpeta / "decisiones.json", [])
        guardar(carpeta, producto)
        escribir_criterios(carpeta, producto)
        siguiente = actualizar_estado(carpeta, producto)
    print("✔ Idea \"%s\" creada en %s (%d archivos)" % (producto["nombre"], carpeta, len(creados)))
    if existentes:
        print("· Ya existían y no se tocaron: %s" % ", ".join(existentes))
    actualizar_tablero(carpeta, producto, silencio=False)
    print("\n" + siguiente)


def etiquetas(texto, dimension):
    """'MX, es-419' → ['MX', 'es-419'] (sin repetir); 'ninguna' en tiendas → []; None si no se pasó."""
    if texto is None:
        return None
    valores = list(dict.fromkeys(lista(texto)))
    if dimension == "tiendas" and [normal(v) for v in valores] in (["ninguna"], ["ninguno"]):
        return []
    if not valores:
        raise Fallo("--%s no puede ir vacío%s" % (dimension, " (sin tiendas: --tiendas ninguna)"
                                                  if dimension == "tiendas" else ""))
    return valores


def positivo(valor, nombre):
    try:
        numero_valor = float(valor)
    except (TypeError, ValueError):
        raise Fallo("%s debe ser un número, no '%s'" % (nombre, valor))
    if numero_valor <= 0:
        raise Fallo("%s debe ser mayor que cero" % nombre)
    return int(numero_valor) if numero_valor == int(numero_valor) else numero_valor


def escribir_criterios(carpeta, producto):
    """Pone en criterios.md la tabla de los criterios vigentes y los cambios hechos después de la sesión 0."""
    ruta = carpeta / "criterios.md"
    if not ruta.is_file():
        return
    criterios = producto["criterios"]
    lineas = ["| Criterio | Valor |", "| --- | --- |"]
    lineas += ["| `%s` | %s |" % (clave, criterios[clave]) for clave in CRITERIOS_DEFECTO]
    cambios = producto.get("criterios_cambios", [])
    if cambios:
        lineas += ["", "**Criterios cambiados después de la sesión 0:**", ""]
        lineas += ["- `%s`: de %s a %s el %s. Motivo: %s" % (c["clave"], c["antes"], c["despues"], c["fecha"][:10],
                                                           c["motivo"]) for c in cambios]
    escribir(ruta, bloque(ruta.read_text(encoding="utf-8"), "criterios", "\n".join(lineas)))


def cmd_criterio(args):
    carpeta, producto, registro = abrir(args)
    criterios = producto["criterios"]
    if not args.clave:
        for clave in CRITERIOS_DEFECTO:
            print("%-22s %s" % (clave, criterios[clave]))
        print("\nSiguiente paso: para cambiar uno, `criterio --clave <clave> --valor <valor>`; después de cerrar la "
              "sesión 0 hace falta `--motivo`.")
        return
    if args.clave not in CRITERIOS_DEFECTO:
        raise Fallo("No existe el criterio '%s'. Los que hay: %s" % (args.clave, ", ".join(CRITERIOS_DEFECTO)))
    if args.valor is None:
        raise Fallo("Falta --valor")
    if args.clave == "moneda":
        valor = args.valor.upper()
    elif args.clave in VALORES_CRITERIO:
        valor = normal(args.valor)
        if valor not in VALORES_CRITERIO[args.clave]:
            raise Fallo("%s es %s" % (args.clave, " o ".join(VALORES_CRITERIO[args.clave])))
    elif args.clave == "meta_ingresos_mes" and args.valor.strip() in ("0", "0.0"):
        valor = 0  # la meta es opcional: 0 la quita
    else:
        valor = positivo(args.valor, "--valor")
    if args.clave == "prioridad_baja" and not 5 <= valor <= 25:
        raise Fallo("La prioridad baja va de 5 a 25")
    antes = criterios[args.clave]
    fijados = cerrada(producto, "0")
    if fijados and not args.motivo:
        raise Fallo("Los criterios se fijaron al cerrar la sesión 0. Cambiar `%s` exige --motivo \"<por qué>\": "
                    "queda registrado y el juez lo ve." % args.clave)
    criterios[args.clave] = valor
    if fijados and valor != antes:
        producto.setdefault("criterios_cambios", []).append(
            {"clave": args.clave, "antes": antes, "despues": valor, "motivo": args.motivo.strip(), "fecha": ahora(),
             "desde": origen()})
    guardar(carpeta, producto)
    escribir_criterios(carpeta, producto)
    actualizar_estado(carpeta, producto)
    print("✔ %s: %s → %s%s" % (args.clave, antes, valor, " (criterio cambiado, con su motivo)" if fijados else ""))
    if args.clave == "modo":
        print("· %s" % ("Modo autónomo: el juez decide cada puerta (`decidir --juez`) y nadie se detiene por un dato: "
                        "lo que falta va como supuesto." if valor == "autonomo" else
                        "Modo guiado: el dueño decide cada puerta con el juicio delante."))
    print("Siguiente paso: `siguiente` muestra por dónde seguir.")


def leer_encargo(args, encargo):
    """Las opciones del encargo del dueño (`nuevo` y `encargo`) sobre lo que ya había."""
    encargo = dict(encargo or {})
    if getattr(args, "objetivo_dueno", None):
        if args.objetivo_dueno not in OBJETIVOS_DUENO:
            raise Fallo("--objetivo es %s" % ", ".join(OBJETIVOS_DUENO))
        encargo["objetivo"] = args.objetivo_dueno
    if getattr(args, "persona", None):
        encargo["persona"] = args.persona
    if getattr(args, "costos_fijos", None) is not None:
        texto = args.costos_fijos.strip()
        encargo["costos_fijos_mes"] = 0 if texto in ("0", "0.0") else positivo(texto, "--costos-fijos")
    for clave in ("residencia", "ventajas", "no_cuenta", "ingresos_aceptados", "ingresos_vetados", "exito"):
        valor = getattr(args, clave, None)
        if valor is not None:
            encargo[clave] = valor.strip().upper() if clave == "residencia" else valor.strip()
    return encargo


def agregar_encargo(sub):
    sub.add_argument("--objetivo", dest="objetivo_dueno", choices=sorted(OBJETIVOS_DUENO),
                     help="qué es éxito para el dueño: un ingreso pasivo pequeño, un negocio o un servicio a clientes "
                          "propios (un ingreso pequeño también es éxito)")
    sub.add_argument("--exito", help="desde qué ingreso neto al mes vale la pena, o qué más cuenta como éxito")
    sub.add_argument("--ventajas", help="lo que el dueño tiene y otros no: clientes, audiencia, marca, canal, "
                                        "conocimiento local, otras apps")
    sub.add_argument("--costos-fijos", dest="costos_fijos",
                     help="costos fijos del dueño al mes, en la moneda de los criterios (cuenta de desarrollador, "
                          "servidor, dominio); 0 si no tiene")
    sub.add_argument("--persona", choices=sorted(PERSONAS), help="persona natural o empresa: decide cómo puede cobrar")
    sub.add_argument("--residencia", help="país de residencia del dueño (PE, MX…): pagos, donaciones e impuestos")
    sub.add_argument("--no-cuenta", dest="no_cuenta", help="lo que el dueño pidió que no cuente en contra (por "
                                                         "ejemplo, el backend o el mantenimiento)")
    sub.add_argument("--ingresos-aceptados", dest="ingresos_aceptados", help="formas de ingreso que el dueño acepta")
    sub.add_argument("--ingresos-vetados", dest="ingresos_vetados", help="formas de ingreso que el dueño no quiere")


def cmd_encargo(args):
    carpeta, producto, registro = abrir(args)
    encargo = leer_encargo(args, producto.get("encargo"))
    if encargo == (producto.get("encargo") or {}):
        print("Encargo: %s" % texto_encargo(producto))
        faltan = faltas_encargo(producto)
        if faltan:
            print("Falta: %s." % "; ".join(faltan))
        return
    if cerrada(producto, "0") and len((args.motivo or "").strip()) < 10:
        raise Fallo("El encargo se fijó al cerrar la sesión 0: cambiarlo exige --motivo \"<por qué>\" (queda registrado "
                    "y el juez lo ve en R5)")
    if cerrada(producto, "0"):
        producto.setdefault("encargo_cambios", []).append({"antes": producto.get("encargo") or {}, "despues": encargo,
                                                           "motivo": args.motivo.strip(), "fecha": ahora()})
    producto["encargo"] = encargo
    guardar(carpeta, producto)
    actualizar_estado(carpeta, producto)
    print("✔ Encargo: %s" % texto_encargo(producto))
    print("Siguiente paso: `siguiente` muestra por dónde seguir.")


def cmd_puerta(args):
    """Lo que la puerta tiene hoy para el juez, sin decidir nada: la rúbrica con lo que el registro dice de R1, R2 y R6,
    la prioridad, los motivos de descarte que se sostienen y el juicio vigente."""
    carpeta, producto, registro = abrir(args)
    numero_puerta = args.n
    hechas = [s for p in range(1, numero_puerta + 1) for s in ETAPA_PUERTA[p]]
    print("Puerta %d · %s · %s" % (numero_puerta, PUERTAS[numero_puerta], PUERTAS_LLANO[numero_puerta]))
    huecos = huecos_cobertura(producto, registro, hechas)
    faltan_uso = sin_uso(carpeta, producto, registro)
    observaciones = observadas(producto, hechas)
    pistas = {"R1": "%s sin fuentes ni vacío" % "; ".join(huecos) if huecos else "sin huecos de cobertura",
              "R2": "`uso` lista %s" % ", ".join(i for i, _ in faltan_uso) if faltan_uso else "`uso` está vacío",
              "R6": "con observaciones del revisor: %s" % ", ".join(sorted(observaciones)) if observaciones
              else "sin observaciones pendientes"}
    for clave in claves_rubrica(numero_puerta):
        print("  %s · %s%s" % (clave, texto_criterio(clave), " → %s" % pistas[clave] if clave in pistas else ""))
    if producto.get("puntaje"):
        print("Puntaje: %d/25 · prioridad %s (baja bajo %s)" % (producto["puntaje"]["total"], prioridad(producto),
                                                                producto["criterios"]["prioridad_baja"]))
    if numero_puerta == 2 and registro.diferenciadores:
        print("Valor agregado: %d de 5 (ordena; nunca descarta)" % nota_valor(registro))
    for propuesta in propuestas_pendientes(producto, numero_puerta):
        print("Propuesta %s (de la %s): %s%s" % (propuesta["id"], propuesta["sesion"] or "—", propuesta["texto"],
                                                 " → reciclar la %s" % propuesta["ajustar"]
                                                 if propuesta.get("ajustar") else " (informativa)"))
    print("Motivos de descarte de esta puerta (el juez cita su evidencia; sin ella, no hay descarte):")
    for motivo, (nombre, puertas) in MOTIVOS_DESCARTE.items():
        if numero_puerta in puertas:
            # con todos los hallazgos citados: lo que el registro ya impide, sea cual sea la evidencia que cite el juez
            faltan = evidencia_descarte(motivo, numero_puerta, carpeta, producto, registro, list(registro.hallazgos))
            print("  %s · %s → %s" % (motivo, nombre, "el registro lo permite si el juez cita la evidencia"
                                      if not faltan else "; ".join(faltan)))
    juicio = juicio_vigente(producto, numero_puerta)
    if juicio:
        print("\n" + con_color("\n".join(lineas_juicio(juicio))))
    print("Siguiente paso: %s" % ("el juez registra su juicio con `juicio --puerta %d …`." % numero_puerta
                                  if not juicio else "`siguiente` dice cómo se decide."))


def cmd_tipo(args):
    carpeta, producto, registro = abrir(args)
    elegido = next((t for t in TIPOS_IDEA if getattr(args, t)), None)
    if not elegido:
        tipo = producto.get("tipo")
        limites = presupuesto_de(producto)
        if tipo:
            print("Tipo de idea: %s (%s) · registrado el %s" % (texto_tipo(producto), tipo["motivo"],
                                                              tipo["fecha"][:10]))
        else:
            print("Tipo de idea: sin registrar. La sesión 0 registra uno provisional (`tipo --<tipo> --provisional`) y "
                  "la 1a lo confirma; mientras tanto, investiga como si hubiera competencia y vuelve a consultar antes "
                  "de cerrar tu línea.")
        reabrir = presupuesto_reapertura(producto)
        print("Presupuesto por línea: %d búsquedas y %d lecturas; cada reapertura, %d y %d." % (
            limites["busquedas"], limites["lecturas"], reabrir["busquedas"], reabrir["lecturas"]))
        if tipo and tipo["valor"] == "nueva":
            print("Idea nueva: trabaja por analogía desde el inicio (references/analogia.md) y registra el peldaño "
                  "de cada fuente.")
        print("Siguiente paso: sigue con tu línea; `siguiente` muestra los carriles.")
        return
    if not args.motivo:
        raise Fallo("Registrar el tipo exige --motivo \"<qué competidores directos hay, o por qué no hay>\"")
    if args.provisional and cerrada(producto, "1a"):
        raise Fallo("La sesión 1a ya confirmó el tipo: un tipo provisional es el de la sesión 0, antes de las líneas")
    anterior = producto.get("tipo")
    if anterior:
        producto.setdefault("tipo_historial", []).append(anterior)
    producto["tipo"] = {"valor": elegido, "motivo": args.motivo.strip(), "fecha": ahora()}
    if args.provisional:
        producto["tipo"]["provisional"] = True
    guardar(carpeta, producto)
    actualizar_estado(carpeta, producto)
    limites = presupuesto_de(producto)
    print("✔ Tipo de idea: %s%s%s" % (elegido, " (provisional: lo confirma la sesión 1a)" if args.provisional else "",
                                      " (antes: %s)" % anterior["valor"] if anterior else ""))
    print("Presupuesto por línea: %d búsquedas y %d lecturas." % (limites["busquedas"], limites["lecturas"]))
    revisar = a_revisar_por_tipo(producto, Registro(carpeta, producto["criterios"]))
    if revisar:
        print("⚠ A revisar por cambio de tipo: %s. Esas líneas no buscaron con el tipo nuevo: lo que no encontraron "
              "no cuenta en contra, y el juez de la puerta 1 puede reciclarlas." % texto_revisar(revisar))
    if elegido == "nueva":
        print("Siguiente paso: sube por la escalera de analogía (references/analogia.md), registra los análogos y "
              "los sustitutos en la matriz con su peldaño, y busca si alguien ya lo intentó (`intento`).")
    else:
        print("Siguiente paso: completa la matriz de competidores (`competidor`) y registra los hallazgos.")


def fecha_publicacion(texto, anio=False):
    """AAAA-MM-DD o AAAA-MM (día 1) → AAAA-MM-DD; 'desconocida' (o 'sin-fecha') → None (no cuenta como vigente). Con
    anio=True también acepta AAAA, que cuenta desde el 1 de enero: la fecha más antigua posible (feedback #33)."""
    if texto in SIN_FECHA:
        return None
    coincide = re.match(r"^(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?$", texto)
    if not coincide or (not anio and not coincide.group(2)):
        raise Fallo("--publicada debe ser AAAA-MM-DD, AAAA-MM, AAAA (solo el año) o desconocida, no '%s'" % texto)
    try:
        fecha = date(int(coincide.group(1)), int(coincide.group(2) or 1), int(coincide.group(3) or 1))
    except ValueError:
        raise Fallo("--publicada no es una fecha válida: '%s'" % texto)
    if fecha > hoy():
        raise Fallo("--publicada está en el futuro: '%s'" % texto)
    return fecha.isoformat()


def solo_anio(texto):
    return bool(re.match(r"^\d{4}$", str(texto or "")))


def texto_publicada(fuente):
    """'publicada el 2026-05-03', 'publicada en 2025 (fecha aproximada)' o 'fecha de publicación desconocida'."""
    if not fuente.get("publicada"):
        return "fecha de publicación desconocida"
    if fuente.get("aproximada"):
        return "publicada en %s (fecha aproximada: solo el año)" % fuente["publicada"][:4]
    return "publicada el %s" % fuente["publicada"]


def url_comparable(url):
    """La URL sin esquema, sin www y sin barra final, para comparar fichas; '' si no es una URL."""
    try:
        return url_normal(url)[1].split("://", 1)[1]
    except Fallo:
        return ""


def url_normal(url):
    partes = urlsplit(url.strip())
    if partes.scheme not in ("http", "https") or not partes.netloc:
        raise Fallo("--url debe empezar con http:// o https://, no '%s'" % url)
    dominio = partes.netloc.lower()
    dominio = dominio[4:] if dominio.startswith("www.") else dominio
    ruta = partes.path.rstrip("/")
    return dominio, "%s://%s%s%s" % (partes.scheme, dominio, ruta, ("?" + partes.query) if partes.query else "")


def linea_valida(nombre):
    if nombre not in LINEAS:
        raise Fallo("No existe la línea '%s'. Las que hay: %s" % (nombre, ", ".join(LINEAS)))
    return nombre


def columna_csv(encabezados, tipo):
    """El encabezado de un CSV que corresponde a fecha, estrellas, texto o idioma; None si no hay ninguno."""
    normales = [normal(e) for e in encabezados]
    for candidato in COLUMNAS_CSV[tipo]:
        if candidato in normales:
            return encabezados[normales.index(candidato)]
    return None


def fecha_csv(texto):
    """La fecha AAAA-MM-DD de una celda ('2026-05-03 10:12:00', '2026/05/03', '2026-05-03T10:12Z'); None si no hay."""
    coincide = re.search(r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})", texto or "")
    if not coincide:
        return None
    try:
        return date(int(coincide.group(1)), int(coincide.group(2)), int(coincide.group(3)))
    except ValueError:
        return None


def leer_csv(ruta):
    """Las reseñas de un CSV exportado: {"filas": [{fecha, estrellas, texto, idioma}], "columnas": {...}}. Nunca lee
    las columnas de autor: solo las cuatro que reconoce."""
    ruta = Path(ruta)
    if not ruta.is_file():
        raise Fallo("No existe el archivo %s" % ruta)
    try:
        contenido = ruta.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        contenido = ruta.read_text(encoding="latin-1")
    try:
        dialecto = csv.Sniffer().sniff(contenido[:4096], delimiters=",;\t")
    except csv.Error:
        dialecto = csv.excel
    lector = csv.DictReader(io.StringIO(contenido), dialect=dialecto)
    encabezados = [e for e in (lector.fieldnames or []) if e is not None]
    columnas = {tipo: columna_csv(encabezados, tipo) for tipo in COLUMNAS_CSV}
    if not columnas["texto"] and not columnas["estrellas"]:
        raise Fallo("%s no tiene una columna de texto ni de estrellas reconocible (por ejemplo: review, text, "
                    "rating, stars, texto, estrellas). Encabezados: %s" % (ruta.name, ", ".join(encabezados)))
    filas = []
    for fila in lector:
        estrellas = re.search(r"\d+", fila.get(columnas["estrellas"]) or "") if columnas["estrellas"] else None
        idioma = (fila.get(columnas["idioma"]) or "").strip().lower() if columnas["idioma"] else ""
        filas.append({
            "fecha": fecha_csv(fila.get(columnas["fecha"])) if columnas["fecha"] else None,
            "estrellas": int(estrellas.group(0)) if estrellas and 1 <= int(estrellas.group(0)) <= 5 else None,
            "texto": " ".join((fila.get(columnas["texto"]) or "").split()) if columnas["texto"] else "",
            "idioma": re.split(r"[-_]", idioma)[0] if idioma else "",
        })
    return {"filas": filas, "columnas": columnas}


def resumen_csv(datos):
    """'240 filas · del 2026-01-03 al 2026-11-10 · 1–3★: 85 · idiomas: es (200), pt (40)'."""
    filas = datos["filas"]
    fechas = sorted(f["fecha"] for f in filas if f["fecha"])
    bajas = sum(1 for f in filas if f["estrellas"] and f["estrellas"] <= 3)
    idiomas = {}
    for fila in filas:
        if fila["idioma"]:
            idiomas[fila["idioma"]] = idiomas.get(fila["idioma"], 0) + 1
    partes = [plural(len(filas), "fila")]
    if fechas:
        partes.append("del %s al %s" % (fechas[0].isoformat(), fechas[-1].isoformat()))
    if datos["columnas"]["estrellas"]:
        partes.append("1–3★: %d" % bajas)
    if idiomas:
        partes.append("idiomas: %s" % ", ".join("%s (%d)" % (i, n) for i, n in sorted(
            idiomas.items(), key=lambda par: -par[1])))
    return " · ".join(partes)


def cmd_fuente(args):
    carpeta, producto, registro = abrir(args)
    linea = linea_valida(args.linea)
    if bool(args.url) == bool(args.archivo):
        raise Fallo("Una fuente lleva --url (una página pública) o --archivo (un CSV de reseñas que aportó el "
                    "usuario), una de las dos")
    resumen = (args.resumen or "").strip()
    if len(resumen) > MAXIMO_RESUMEN:  # dice el límite que se pasó, no el que se cumple (feedback #62)
        raise Fallo("El resumen de una fuente tiene %d caracteres como máximo (y 3 líneas): este tiene %d, sobran %d. "
                    "Acórtalo a lo que dice la fuente" % (MAXIMO_RESUMEN, len(resumen), len(resumen) - MAXIMO_RESUMEN))
    if len(resumen.splitlines()) > 3:
        raise Fallo("El resumen de una fuente tiene 3 líneas como máximo: este tiene %d" % len(resumen.splitlines()))
    autor = (args.autor or "").strip()
    if re.match(r"^(@|u/|/u/)", autor):
        raise Fallo("--autor no puede ser un nombre de usuario: es la app, la empresa o el medio que publica")
    marcas = {d: etiquetas(getattr(args, d), d) or [] for d in DIMENSIONES}
    publicada, csv_datos = args.publicada, None
    if args.vivo:  # un dato vivo de una ficha o una búsqueda: su fecha es la de consulta (feedback #84 a)
        if args.archivo or args.tipo == "oficial" or args.clase:
            raise Fallo("--vivo es para un dato vivo de una ficha o de una búsqueda (instalaciones, precios, "
                        "valoraciones, orden de resultados), leído en su página: no va con --archivo, --tipo oficial "
                        "ni --clase")
        consultada_ = fecha_publicacion(args.consultada) if args.consultada else hoy().isoformat()
        if publicada and fecha_publicacion(publicada, anio=True) != consultada_:
            raise Fallo("Con --vivo la fecha es la de consulta (%s): no pases --publicada. La «última actualización» "
                        "de la ficha es otro dato: va en el resumen" % consultada_)
        publicada = consultada_
    if args.archivo:
        if not autor:
            raise Fallo("Un CSV necesita --autor: de qué app y de qué tienda son las reseñas (por ejemplo, \"App A · "
                        "Google Play\"). Dos CSV de la misma app cuentan como una sola fuente.")
        ruta_csv = Path(os.path.abspath(os.path.expanduser(args.archivo)))
        csv_datos = leer_csv(ruta_csv)
        if not csv_datos["filas"]:
            raise Fallo("%s no tiene filas" % ruta_csv)
        dominio, url = "archivo:%s" % slug(autor), "archivo:%s" % ruta_csv
        fechas = [f["fecha"] for f in csv_datos["filas"] if f["fecha"]]
        if publicada == "auto":
            if not fechas:
                raise Fallo("El CSV no tiene una columna de fecha reconocible: pasa --publicada AAAA-MM-DD (la de la "
                            "reseña más reciente)")
            pasadas = [f for f in fechas if f <= hoy()]
            if not pasadas:
                raise Fallo("Las fechas del CSV están en el futuro: pasa --publicada AAAA-MM-DD")
            publicada = max(pasadas).isoformat()
        if not marcas["idiomas"]:  # los idiomas que trae el CSV, si tiene esa columna
            marcas["idiomas"] = sorted({f["idioma"] for f in csv_datos["filas"] if f["idioma"]})
    else:
        if publicada == "auto":
            raise Fallo("--publicada auto solo sirve con --archivo (toma la fecha de la reseña más reciente)")
        dominio, url = url_normal(args.url)
    version = (args.version or "").strip()
    if args.tipo == "oficial":
        if args.archivo:
            raise Fallo("Una fuente oficial es la página pública de la norma (--url), no un archivo")
        if not version and publicada in SIN_FECHA:
            raise Fallo("Una fuente oficial lleva la versión o la fecha de la norma que leíste: --version \"<versión o "
                        "fecha de la última actualización>\" o --publicada AAAA-MM-DD")
    elif version:
        raise Fallo("--version es para una fuente oficial (--tipo oficial): la versión o la fecha de la norma")
    if args.extracto and args.archivo:
        raise Fallo("--extracto es lo visto en un resultado de búsqueda (--url) sin abrir la página; un CSV de reseñas "
                    "ya se lee entero")
    if args.acumulado and args.tipo != "medido":
        raise Fallo("--acumulado marca un dato medido (descargas o valoraciones desde el lanzamiento): va con "
                    "--tipo medido")
    if args.clase and args.tipo == "oficial":
        raise Fallo("--clase es la vigencia larga de una estadística oficial o un estudio académico; una norma "
                    "(--tipo oficial) ya rige mientras no la reemplacen")
    reemplaza = (args.reemplaza or "").strip()
    if reemplaza:
        if args.clase != "estadistica":
            raise Fallo("--reemplaza es de una estadística oficial (--clase estadistica): la edición más nueva "
                        "reemplaza a la anterior")
        anterior = registro.fuentes.get(reemplaza)
        if not anterior or anterior.get("clase") != "estadistica":
            raise Fallo("%s no es una fuente de estadística oficial registrada (--clase estadistica)" % reemplaza)
    consultada = fecha_publicacion(args.consultada) if args.consultada else hoy().isoformat()
    if args.consultada and consultada is None:
        raise Fallo("--consultada es la fecha en que leíste la fuente: AAAA-MM-DD")
    fecha = fecha_publicacion(publicada, anio=True) if publicada else None
    aproximada = solo_anio(publicada)
    if fecha and fecha > consultada:
        raise Fallo("--publicada (%s) es posterior a la fecha de consulta (%s): nada se lee antes de publicarse" % (
            fecha, consultada))
    datos = cargar_linea(carpeta, linea)
    existente = next((f for f in datos["fuentes"] if f["url"] == url and not f.get("anulado")), None)
    faltan = [opcion for opcion, valor in (("--publicada", publicada), ("--tipo", args.tipo),
                                           ("--peldano", args.peldano), ("--resumen", resumen)) if not valor]
    if faltan and not existente:  # con una URL ya registrada basta lo que se agrega (feedback #72 d)
        raise Fallo("Una fuente nueva lleva --publicada, --tipo, --peldano y --resumen: falta%s %s" % (
            "" if len(faltan) == 1 else "n", y_lista(faltan)))
    lectura = misma_lectura(registro, linea, args, existente)
    editor = editor_pedido(registro, args, existente)
    if existente:
        agregadas = []
        for dimension, valores in marcas.items():
            for valor in valores:
                if normal(valor) not in [normal(v) for v in existente.get(dimension, [])]:
                    existente.setdefault(dimension, []).append(valor)
                    agregadas.append(valor)
        completado = []  # una fuente sin fecha o sin clase se completa; lo que ya tiene no se pisa
        if fecha and not existente.get("publicada"):
            existente["publicada"] = fecha
            if aproximada:
                existente["aproximada"] = "anio"
            if args.vivo:
                existente["vivo"] = True
            completado.append(texto_publicada(existente) + (" (dato vivo: la fecha de consulta)" if args.vivo else ""))
        if args.clase and not existente.get("clase"):
            existente["clase"] = args.clase
            completado.append(CLASES_VIGENCIA[args.clase])
        if reemplaza and not existente.get("reemplaza"):
            existente["reemplaza"] = reemplaza
            completado.append("reemplaza a %s" % reemplaza)
        if editor and not existente.get("editor"):  # feedback #74
            existente["editor"] = editor
            completado.append("su editor es %s" % (editor if editor.startswith("C-") else "«%s»" % editor))
        leida = False  # el extracto pasa a ser una página leída: su resumen es el de la página (feedback #68)
        if lectura and not existente.get("lectura"):  # sale de una lectura ya contada (#68)
            leida = bool(existente.pop("extracto", None))
            existente["lectura"] = lectura
            completado.append("sale de la misma lectura que %s: no cuenta como otra lectura" % lectura)
        elif existente.get("extracto") and not args.extracto:  # se abrió la página: ahora es una lectura (#53)
            existente.pop("extracto")
            existente["leida"] = ahora()
            leida = True
            completado.append("se abrió la página: ahora cuenta como lectura")
        if leida and resumen and resumen != existente.get("resumen"):
            existente["resumen_extracto"] = existente.get("resumen", "")
            existente["resumen"] = resumen
            completado.append("el resumen pasa a ser el de la página")
        if agregadas or completado:
            escribir_json(ruta_linea(carpeta, linea), datos)
        print("· %s ya estaba registrada con %s: no se duplica%s%s." % (
            existente["id"], "ese archivo" if args.archivo else "esa URL",
            "; se le agregó la cobertura %s" % ", ".join(agregadas) if agregadas else "",
            "; se completó: %s" % ", ".join(completado) if completado else ""))
        if completado:
            registro = Registro(carpeta, producto["criterios"])
            print("· %s: %s." % (existente["id"], "vigente" if registro.vigente(existente) else
                                 "sin fecha o fuera de su ventana de vigencia: no cuenta"))
        identificador = existente["id"]
        suma_lectura = leida and not existente.get("lectura")  # un extracto que se abrió cuenta ahora (feedback #74)
    else:
        identificador = "S-%s-%d" % (LINEAS[linea][0], len(datos["fuentes"]) + 1)
        suma_lectura = not args.extracto and not lectura
        fuente = {"id": identificador, "linea": linea, "url": url, "dominio": dominio, "autor": autor,
                  "publicada": fecha, "consultada": consultada, "tipo": args.tipo, "peldano": args.peldano,
                  "resumen": resumen}
        fuente.update((d, v) for d, v in marcas.items() if v)
        if aproximada:
            fuente["aproximada"] = "anio"
        if args.clase:
            fuente["clase"] = args.clase
        if reemplaza:
            fuente["reemplaza"] = reemplaza
        if args.archivo:
            fuente["archivo"] = str(ruta_csv)
        if version:
            fuente["version"] = version
        if args.acumulado:
            fuente["acumulado"] = True
        if args.extracto:
            fuente["extracto"] = True
        if args.vivo:
            fuente["vivo"] = True
        if lectura:
            fuente["lectura"] = lectura
        if editor:
            fuente["editor"] = editor
        datos["fuentes"].append(fuente)
        escribir_json(ruta_linea(carpeta, linea), datos)
        registro = Registro(carpeta, producto["criterios"])
        print("✔ %s registrada (%s · peldaño %d, %s · %s%s · %s)" % (
            identificador, linea, args.peldano, PELDANOS[args.peldano][0], args.tipo,
            " · %s" % CLASES_VIGENCIA[args.clase] if args.clase else "",
            "vigente" if registro.vigente(fuente) else "sin fecha o fuera de su ventana de vigencia: no cuenta para "
            "la confianza ni para triangular"))
        if aproximada:
            print("· Solo el año: cuenta desde el 1 de enero de %s (la fecha más antigua posible) y queda como fecha "
                  "aproximada." % publicada)
        if args.clase:
            print("· %s: vigente %d meses desde su publicación%s; un hallazgo clave necesita además una fuente de "
                  "los últimos %s meses." % (
                      CLASES_VIGENCIA[args.clase].capitalize(), registro.ventana(fuente),
                      ", o hasta que una edición más nueva la reemplace (`fuente … --clase estadistica --reemplaza %s`)"
                      % identificador if args.clase == "estadistica" else "",
                      producto["criterios"]["vigencia_meses"]))
        if reemplaza:
            print("· %s reemplaza a %s: la edición anterior deja de ser vigente." % (identificador, reemplaza))
        if args.vivo:
            print("· Dato vivo de una ficha o una búsqueda: su fecha es la de consulta (%s) y es vigente. La «última "
                  "actualización» de la ficha es otro dato: va en el resumen." % fecha)
        elif fecha and fecha == consultada and not args.archivo:
            print("⚠ La fecha de publicación es la misma que la de consulta (%s). Si es un dato vivo de una ficha o "
                  "una búsqueda (instalaciones, precios, valoraciones, orden de resultados), regístralo con `--vivo`; "
                  "si es una reseña, un artículo, un hilo o una política, registra su fecha real o `--publicada "
                  "desconocida` (`anular --id %s` y otra vez `fuente`)." % (fecha, identificador))
        if args.tipo == "oficial" and linea in BASTA_OFICIAL and args.extracto:
            print("· Fuente oficial vista en un extracto (%s): cuenta como cualquier fuente, pero no basta sola para "
                  "un hallazgo de la línea %s; la norma se lee en su página. Cuando la abras, repite `fuente` con la "
                  "misma URL y sin --extracto." % (version or "publicada el %s" % fecha, linea))
        elif args.tipo == "oficial" and linea in BASTA_OFICIAL:
            print("· Fuente oficial (%s): basta sola para un hallazgo de la línea %s y cuenta como vigente mientras "
                  "la hayas consultado dentro de la ventana." % (version or "publicada el %s" % fecha, linea))
        if args.acumulado:
            print("· Dato acumulado: en la línea demanda es contexto, no una señal actual; no cuenta para la confianza "
                  "ni para triangular la demanda (references/puntaje.md).")
        if args.extracto:
            print("· Extracto de un resultado de búsqueda: no cuenta como lectura (ya cuenta la búsqueda que lo trajo) "
                  "y queda marcado en `triangulacion` y en el reporte. Para la confianza cuenta como cualquier fuente: "
                  "vale solo para un dato puntual y verificable en el extracto (una cifra con su fecha, el precio de "
                  "una ficha); si hace falta el contexto, abre la página y vuelve a registrar la URL sin --extracto "
                  "(references/investigacion.md).")
        if csv_datos:
            print("· CSV de %s: %s. Lee las reseñas con `resenas --archivo …`, sin abrir el archivo entero." % (
                autor, resumen_csv(csv_datos)))
        cubre = ["%s %s" % (DIMENSIONES[d], ", ".join(v)) for d, v in marcas.items() if v]
        if cubre:
            print("· Cobertura: %s" % " · ".join(cubre))
        elif linea in COBERTURA_LINEAS:
            print("· Sin etiquetas de cobertura: agrega --%s si la fuente es de un mercado, un idioma o una tienda "
                  "del objetivo (`cobertura` muestra lo que falta)." % " / --".join(COBERTURA_LINEAS[linea]))
        otra = next((f for f in registro.fuentes.values() if f["url"] == url and f["id"] != identificador), None)
        if otra:
            print("· La misma %s ya es %s en la línea %s: al triangular cuentan como una sola." % (
                "fuente" if args.archivo else "URL", otra["id"], otra["linea"]))
    aviso = aviso_editor(registro, registro.fuentes.get(identificador)) if not existente or (
        editor and registro.fuentes.get(identificador, {}).get("editor") == editor) else None
    if aviso:
        print(aviso)
    cantidad = lecturas(datos["fuentes"])
    extractos = sum(1 for f in datos["fuentes"] if not f.get("anulado") and f.get("extracto"))
    juntas = de_misma_lectura(datos["fuentes"])
    limite = presupuesto_de(producto)["lecturas"]
    sesion_linea = producto["sesiones"].get(LINEAS[linea][1]) or {}
    if sesion_linea.get("reaperturas") and not sesion_linea.get("cerrada"):  # una reapertura tiene su presupuesto
        cantidad -= int(sesion_linea.get("fuentes_base") or 0)
        if "extractos_base" in sesion_linea:  # los extractos de las pasadas anteriores no son de esta (feedback #66)
            extractos = sum(1 for f in datos["fuentes"] if not f.get("anulado") and f.get("extracto")
                            and f["id"] not in sesion_linea["extractos_base"])
        limite = presupuesto_reapertura(producto)["lecturas"]
        print("Fuentes de la línea %s en esta reapertura: %d (presupuesto de lecturas de la reapertura: %d)%s%s"
              % (linea, cantidad, limite, texto_extractos(extractos), texto_juntas(juntas)))
    else:
        print("Fuentes de la línea %s: %d (presupuesto de lecturas: %d)%s%s" % (
            linea, cantidad, limite, texto_extractos(extractos), texto_juntas(juntas)))
    if cantidad >= 0.8 * limite and suma_lectura:  # un extracto o una fuente de una lectura ya contada no gastan (#74)
        print("⚠ Llegaste al 80 % del presupuesto de lecturas de esta línea: dilo y cierra con lo que tienes.")
    print("Siguiente paso: cuando un hallazgo tenga sus fuentes, `hallazgo --linea %s --texto \"…\" --fuentes %s,…`"
          % (linea, identificador))


def lecturas(fuentes):
    """Las lecturas de un grupo de fuentes (el presupuesto de lecturas): cada fuente vigente que no es un extracto de
    búsqueda (#53) cuenta una vez, y las que salen de una misma lectura (`fuente --misma-lectura`: una API pública
    que devuelve las fichas de varios mercados, feedback #68) cuentan juntas como una."""
    return len({f.get("lectura") or f["id"] for f in fuentes if not f.get("anulado") and not f.get("extracto")})


def de_misma_lectura(fuentes):
    """Cuántas fuentes salen de una lectura ya contada (`fuente --misma-lectura`)."""
    return sum(1 for f in fuentes if not f.get("anulado") and not f.get("extracto") and f.get("lectura"))


def misma_lectura(registro, linea, args, existente=None):
    """La fuente leída de la que sale esta (`fuente --misma-lectura S-…`, feedback #68), o None. Tiene que ser de la
    misma línea (el presupuesto de lecturas es por línea), estar vigente en el registro y ser una lectura, no un
    extracto; si ella misma sale de otra, cuenta la de origen. No cambia la independencia ni la confianza: cada fuente
    sigue contando por su autor o su dominio."""
    pedida = (getattr(args, "misma_lectura", None) or "").strip()
    if not pedida:
        return None
    if args.archivo:
        raise Fallo("--misma-lectura es para las fuentes que salen de una sola lectura web (una API pública que "
                    "devuelve varias fichas); un CSV de reseñas no gasta lecturas")
    if args.extracto:
        raise Fallo("--extracto y --misma-lectura no van juntos: un extracto de búsqueda ya no cuenta como lectura")
    base = registro.fuentes.get(pedida)
    if not base:
        raise Fallo("--misma-lectura lleva una fuente registrada y vigente: %s no existe o está anulada" % pedida)
    if base["linea"] != linea:
        raise Fallo("%s es de la línea %s: el presupuesto de lecturas es de cada línea, así que --misma-lectura "
                    "apunta a una fuente de la línea %s" % (pedida, base["linea"], linea))
    if base.get("extracto"):
        raise Fallo("%s es un extracto de búsqueda, no una lectura: --misma-lectura apunta a la fuente de la página "
                    "que se leyó" % pedida)
    if existente and existente["id"] == pedida:
        raise Fallo("%s es esta misma fuente: --misma-lectura apunta a otra fuente de la misma lectura" % pedida)
    return base.get("lectura") or pedida


def editor_pedido(registro, args, existente=None):
    """El editor de `fuente --editor` (feedback #74): un nombre o una fila de la matriz (C-…), o None. Las fuentes de
    un mismo editor cuentan como un solo autor. No va con una reseña de usuarios (`--tipo usuario` o un CSV): son la
    voz de sus usuarios, no la del editor. Una fuente ya registrada con otro editor no se pisa."""
    pedido = (getattr(args, "editor", None) or "").strip()
    if not pedido:
        return None
    if re.match(r"^[cC]-\d+$", pedido):
        pedido = pedido.upper()
        if pedido not in registro.competidores:
            raise Fallo("--editor %s no es una fila vigente de la matriz: pasa el nombre del editor (la empresa o el "
                        "desarrollador) o el ID de una fila que exista" % pedido)
    elif not normal(pedido):
        raise Fallo("--editor lleva el nombre del editor (la empresa o el desarrollador de la app) o una fila de la "
                    "matriz (C-…)")
    tipo = existente.get("tipo") if existente else args.tipo
    if args.archivo or tipo == "usuario":
        raise Fallo("--editor es para lo que publica el editor de un producto (su ficha, su etiqueta de privacidad, "
                    "su web, su nota de prensa). Las reseñas de usuarios (--tipo usuario o un CSV) son la voz de sus "
                    "usuarios, no la del editor: cuentan por su --autor, como siempre")
    if existente and existente.get("editor") and normal(existente["editor"]) != normal(pedido):
        raise Fallo("%s ya tiene el editor %s: no se pisa. Si estaba mal, `anular --id %s` y regístrala otra vez" % (
            existente["id"], existente["editor"], existente["id"]))
    return pedido


def aviso_editor(registro, fuente):
    """La línea de `fuente` sobre su editor (feedback #74): con qué otras fuentes cuenta como un solo autor, o que una
    reseña leída en una ficha no se junta con ella; None si no aplica."""
    if not fuente:
        return None
    if fuente.get("tipo") == "usuario":
        app = app_de_tienda(fuente.get("url"))
        if not app:
            return None
        return ("· Reseñas de usuarios en la ficha de la app %s (%s): son la voz de sus usuarios, no la del editor, así "
                "que no se juntan con la ficha ni con lo que publica el editor; cuentan por su autor, como siempre."
                % (app[1], TIENDAS_APP[app[0]]))
    editor = registro.editor_de(fuente)
    if not editor:
        return None
    clave = registro.independencia(fuente)
    otras = [f["id"] for f in registro.fuentes.values() if f["id"] != fuente["id"]
             and registro.independencia(f) == clave and independencia(f) != independencia(fuente)]
    return ("· Editor: %s. Lo que publica el mismo editor (su ficha en otra tienda o país, su etiqueta de privacidad, "
            "su web, su nota de prensa) cuenta como un solo autor%s." % (
                editor, ": con %s" % y_lista(otras) if otras else ""))


def textos_editor(registro, hallazgo):
    """'S-DIF-2 y S-DIF-5 cuentan como un solo autor, su editor (C-1 (BebéNombres))…' por cada grupo de fuentes a
    favor que se juntó por su editor y no por la regla de siempre (feedback #74)."""
    return ["%s cuentan como un solo autor, su editor (%s): lo que publica un producto sobre sí mismo (su ficha en "
            "cada tienda o país, su etiqueta de privacidad, su web, su nota de prensa) no son voces independientes" % (
                y_lista(ids), editor) for ids, editor in registro.juntas_por_editor(hallazgo.get("fuentes", []))]


def texto_extractos(cantidad):
    """' · más 2 extractos de búsqueda, que no cuentan como lectura' (feedback #53)."""
    if not cantidad:
        return ""
    return " · más %s, que no %s como lectura" % (plural(cantidad, "extracto de búsqueda", "extractos de búsqueda"),
                                                  "cuenta" if cantidad == 1 else "cuentan")


def texto_juntas(cantidad):
    """' · 3 fuentes salen de una lectura ya contada (--misma-lectura)' (feedback #68)."""
    if not cantidad:
        return ""
    return " · %s de una lectura ya contada (--misma-lectura)" % plural(cantidad, "fuente sale", "fuentes salen")


def ids_existentes(ids, universo, que):
    faltan = [i for i in ids if i not in universo]
    if faltan:
        raise Fallo("%s %s: %s" % ("No existe" if len(faltan) == 1 else "No existen", que, ", ".join(faltan)))
    return ids


def competidores_anulados(carpeta):
    """Los IDs de las filas de la matriz que se anularon (no están en el Registro, que solo carga lo vigente)."""
    return {item["id"] for linea in LINEAS for item in cargar_linea(carpeta, linea).get("matriz", [])
            if item.get("anulado")}


def enlazar_hallazgo(carpeta, producto, registro, args):
    """`hallazgo --id H-… --competidor C-…` (feedback #52) y `hallazgo --id H-… --fuentes S-…` (feedback #53): completan
    un hallazgo ya registrado sin cambiar su ID, como `fuente` con una URL ya registrada completa la fecha. Solo
    agregan (nunca quitan), todo o nada.

    - Competidores: la 1b corre en paralelo con la 1a y puede registrar un hallazgo antes de que exista la fila de su
      competidor. Tienen que existir en la matriz y no estar anulados. Funciona con la sesión del hallazgo cerrada,
      porque no cambia su confianza ni lo que ya se investigó.
    - Fuentes: una fuente que llega después (la 2a que confirma H-DIF-1). La confianza se recalcula con la regla de
      siempre, así que pide la sesión dueña del hallazgo abierta: con ella cerrada, sumar evidencia cambiaría lo que la
      puerta evalúa sin pasar por ella (y fuera del presupuesto de la línea); va como propuesta para la puerta."""
    sobra = [opcion for opcion, valor in (("--linea", args.linea), ("--sin-contra", args.sin_contra),
                                         ("--critico", args.critico), ("--bloquea", args.bloquea),
                                         ("--reune", args.reune)) if valor]
    if sobra:
        raise Fallo("Con --id solo se agregan competidores (--competidor C-…), fuentes (--fuentes S-…) o evidencia en "
                    "contra (--en-contra S-…), o se corrige el texto (--texto): %s no va. Para cambiar lo demás de un "
                    "hallazgo, anúlalo y regístralo otra vez" % ", ".join(sobra))
    referencias, pedidas, contra_pedidas = lista(args.competidores), lista(args.fuentes), lista(args.en_contra)
    texto_nuevo = (args.texto or "").strip()
    if args.texto is not None and not texto_nuevo:
        raise Fallo("--texto va con el texto corregido del hallazgo")
    if not referencias and not pedidas and not contra_pedidas and not texto_nuevo:
        raise Fallo("Con --id, pasa los competidores a enlazar (--competidor C-1,C-3; `matriz` los lista), las fuentes "
                    "a sumar (--fuentes S-…), la evidencia en contra (--en-contra S-…) o el texto corregido (--texto)")
    hallazgo = registro.hallazgos.get(args.id)
    if not hallazgo:
        raise Fallo("No existe el hallazgo %s, o está anulado" % args.id)
    if texto_nuevo:  # feedback #82 d: corregir el texto sin anularlo, con la sesión dueña abierta
        sesion = LINEAS[hallazgo["linea"]][1]
        if cerrada(producto, sesion):
            raise Fallo("Corregir el texto de %s cambia lo que la puerta lee, y la sesión %s (%s), dueña del hallazgo, "
                        "ya cerró: regístralo como propuesta para la puerta (`propuesta --texto \"<qué corregir y por "
                        "qué>\" --ajustar %s`)" % (args.id, sesion, SESION[sesion]["nombre"], sesion))
        if texto_nuevo == hallazgo.get("texto"):
            texto_nuevo = ""
            if not referencias and not pedidas and not contra_pedidas:
                print("· %s ya tenía ese texto: nada que corregir." % args.id)
                return
    fuentes_nuevas, contra_nuevas = [], []
    if pedidas or contra_pedidas:
        ids_existentes(pedidas, registro.fuentes, "esta fuente")
        ids_existentes(contra_pedidas, registro.fuentes, "esta fuente en contra")
        sesion = LINEAS[hallazgo["linea"]][1]
        if cerrada(producto, sesion):
            que = y_lista((["fuentes"] if pedidas else []) + (["evidencia en contra"] if contra_pedidas else []))
            raise Fallo("Sumar %s a %s cambia su confianza, y la sesión %s (%s), dueña del hallazgo, ya cerró: no "
                        "se hace con un comando suelto. Regístralo como propuesta para la puerta (`propuesta --texto "
                        "\"<qué fuente y por qué>\" --ajustar %s`) o, si es tu propia evidencia, registra un hallazgo "
                        "nuevo en tu línea. Enlazar competidores (--competidor) sí vale con la sesión cerrada" % (
                            que, args.id, sesion, SESION[sesion]["nombre"], sesion))
        repetidas = sorted(set(pedidas) & set(hallazgo.get("en_contra", []) + contra_pedidas))
        if repetidas:
            raise Fallo("Una fuente no puede estar a favor y en contra a la vez: %s ya es evidencia en contra de %s" % (
                ", ".join(repetidas), args.id))
        a_favor = sorted(set(contra_pedidas) & set(hallazgo.get("fuentes", [])))
        if a_favor:
            raise Fallo("Una fuente no puede estar a favor y en contra a la vez: %s ya es evidencia a favor de %s" % (
                ", ".join(a_favor), args.id))
        fuentes_nuevas = [f for f in dict.fromkeys(pedidas) if f not in hallazgo.get("fuentes", [])]
        contra_nuevas = [f for f in dict.fromkeys(contra_pedidas) if f not in hallazgo.get("en_contra", [])]
    agregados, nuevos = [], []
    if referencias:
        anulados = competidores_anulados(carpeta)
        malos = []
        for referencia in referencias:
            fila = registro.competidor(referencia)
            if fila:
                nuevos.append(fila["id"])
            elif referencia in anulados:
                malos.append("%s está anulado" % referencia)
            else:
                malos.append("%s no está en la matriz" % referencia)
        if malos:
            raise Fallo("%s: el enlace es a una fila vigente de la matriz, por su ID (`matriz` las lista)" % "; ".join(
                malos))
        ya = {registro.competidor(r)["id"] for r in hallazgo.get("competidores", []) if registro.competidor(r)}
        agregados = [c for c in dict.fromkeys(nuevos) if c not in ya and c not in hallazgo.get("competidores", [])]
    if not agregados and not fuentes_nuevas and not contra_nuevas and not texto_nuevo:
        partes = (["estaba enlazado a %s" % ", ".join(dict.fromkeys(nuevos))] if nuevos else []) + (
            ["tenía %s" % ", ".join(dict.fromkeys(pedidas))] if pedidas else []) + (
            ["tenía en contra %s" % ", ".join(dict.fromkeys(contra_pedidas))] if contra_pedidas else [])
        print("· %s ya %s: nada que agregar." % (args.id, " y ".join(partes)))
        return
    antes = registro.etiqueta(hallazgo)
    datos = cargar_linea(carpeta, hallazgo["linea"])
    for item in datos["hallazgos"]:
        if item["id"] == args.id:
            traza = {"fecha": ahora()}
            if agregados:
                item["competidores"] = list(item.get("competidores", [])) + agregados
                traza["competidores"] = agregados
            if fuentes_nuevas:
                item["fuentes"] = list(item.get("fuentes", [])) + fuentes_nuevas
                traza["fuentes"] = fuentes_nuevas
            if contra_nuevas:  # feedback #72 g: la confianza se recalcula con la regla de siempre, como en #53
                item["en_contra"] = list(item.get("en_contra", [])) + contra_nuevas
                traza["en_contra"] = contra_nuevas
            if texto_nuevo:  # feedback #82 d: el texto anterior queda en la traza
                traza["texto_anterior"] = item.get("texto", "")
                item["texto"] = texto_nuevo
            item.setdefault("enlaces", []).append(traza)
            hallazgo = item
    escribir_json(ruta_linea(carpeta, hallazgo["linea"]), datos)
    registro = Registro(carpeta, producto["criterios"])
    hallazgo = registro.hallazgos[args.id]
    if texto_nuevo:
        print("✔ %s con el texto corregido · mismo ID, mismas fuentes y misma confianza (%s): «%s»" % (
            args.id, registro.etiqueta(hallazgo), texto_corto(texto_nuevo)))
        citan = [d["id"] for d in registro.diferenciadores.values() if args.id in registro.hallazgos_de(d)]
        if citan:
            print("· Lo citan %s: siguen citándolo por su ID; revisa que su texto siga diciendo lo mismo." % ", ".join(
                citan))
    if agregados:
        enlazados, sin_fila = registro.referencias(hallazgo)
        print("✔ %s enlazado a %s · mismo ID%s" % (args.id, ", ".join(agregados), "" if fuentes_nuevas or contra_nuevas
                                                   else ", mismas fuentes y misma confianza (%s)" % antes))
        print("· Cita a %s (por su ID en la matriz).%s" % (", ".join(enlazados), " Sin fila todavía: %s." % ", ".join(
            sin_fila) if sin_fila else ""))
    if fuentes_nuevas or contra_nuevas:
        evaluacion = registro.evaluar(hallazgo)
        despues = registro.etiqueta(hallazgo)
        print("✔ %s suma %s · mismo ID · %s%s (%s%s)" % (
            args.id, y_lista((["%s a favor" % ", ".join(fuentes_nuevas)] if fuentes_nuevas else []) + (
                ["%s en contra" % ", ".join(contra_nuevas)] if contra_nuevas else [])) if contra_nuevas
            else ", ".join(fuentes_nuevas), despues, "" if despues == antes else " (antes: %s)" % antes.replace(
                "confianza ", ""), plural(evaluacion["independientes"], "fuente independiente y vigente",
                                          "fuentes independientes y vigentes"),
            " · %d en contra" % evaluacion["contra"] if evaluacion["contra"] else ""))
        for texto in textos_editor(registro, hallazgo):
            print("· %s." % texto)
        refutado = evaluacion["contra"] and evaluacion["contra"] >= evaluacion["independientes"]
        if contra_nuevas and refutado:
            print("⚠ Tiene tantas fuentes independientes en contra como a favor: queda refutado y en confianza baja.")
        if hallazgo.get("critico") and evaluacion["faltan"]:
            print("⚠ Para cumplir la regla de triangulación: %s." % "; ".join(evaluacion["faltan"]))
        citan = [d["id"] for d in registro.diferenciadores.values() if args.id in registro.hallazgos_de(d)]
        if citan:
            print("· Lo citan %s: su estado se recalcula con esta confianza (`triangulacion`, y la puerta al "
                  "evaluarse)." % ", ".join(citan))
    print("Siguiente paso: %s; si una puerta ya se evaluó, vuelve a correrla." % (
        "`triangulacion` lista lo que les falta a los hallazgos clave" if fuentes_nuevas or contra_nuevas
        else "`matriz` muestra qué hallazgos tiene cada competidor" if agregados
        else "corrige también el texto en el archivo de tu línea, con el mismo ID"))


def reunir_hallazgos(registro, linea, texto):
    """Los hallazgos que un hallazgo nuevo reúne (`hallazgo --reune H-…`, feedback #66): fortalecer uno de una sesión
    cerrada desde la que se reabrió (por ejemplo, H-DEM-5 de la 1c desde la sesión 3). Tienen que existir y ser de otra
    línea: en la suya, las fuentes se suman con `--id H-… --fuentes`."""
    ids = list(dict.fromkeys(lista(texto)))
    faltan = [i for i in ids if i not in registro.hallazgos]
    if faltan:
        raise Fallo("--reune lleva hallazgos registrados y vigentes: %s no %s" % (
            ", ".join(faltan), "existe" if len(faltan) == 1 else "existen"))
    propios = [i for i in ids if registro.hallazgos[i]["linea"] == linea]
    if propios:
        raise Fallo("%s ya %s de la línea %s: súmale las fuentes con `hallazgo --id %s --fuentes S-…` (pide su sesión "
                    "abierta)" % (", ".join(propios), "es" if len(propios) == 1 else "son", linea, propios[0]))
    return [registro.hallazgos[i] for i in ids]


def leer_implicacion(args):
    """`--implica` o `--sin-implicacion` (principio 9: toda la data se usa): {clave: texto} o {}."""
    if args.implica and args.sin_implicacion:
        raise Fallo("Un hallazgo lleva --implica o --sin-implicacion, no los dos")
    for clave, valor in (("implica", args.implica), ("sin_implicacion", args.sin_implicacion)):
        if valor is not None:
            if len(valor.strip()) < 10:
                raise Fallo("--%s lleva una frase: %s" % (clave.replace("_", "-"), "qué hacemos con esto en el producto"
                                                          if clave == "implica" else "por qué no implica nada"))
            return {clave: valor.strip()}
    return {}


def implicar_hallazgo(carpeta, registro, args, implicacion):
    """`hallazgo --id H-… --implica "…"`: la implicación de producto de un hallazgo ya registrado. Sirve con su sesión
    cerrada: el caso de la oportunidad (1f) y las sesiones de diseño la escriben sobre lo investigado."""
    hallazgo = registro.hallazgos.get(args.id)
    if not hallazgo:
        raise Fallo("No existe el hallazgo %s (o está anulado)" % args.id)
    datos = cargar_linea(carpeta, hallazgo["linea"])
    item = next(h for h in datos["hallazgos"] if h["id"] == args.id)
    item.pop("implica", None)
    item.pop("sin_implicacion", None)
    item.update(implicacion)
    escribir_json(ruta_linea(carpeta, hallazgo["linea"]), datos)
    print("✔ %s: %s" % (args.id, "implica «%s»" % implicacion["implica"] if "implica" in implicacion
                        else "sin implicación, porque «%s»" % implicacion["sin_implicacion"]))
    print("Siguiente paso: cítalo como %s en el entregable que lo usa; `uso` lista lo que falta." % args.id)


def cmd_hallazgo(args):
    carpeta, producto, registro = abrir(args)
    implicacion = leer_implicacion(args)
    if args.id and implicacion and not any((args.linea, args.texto, args.fuentes, args.en_contra, args.competidores)):
        return implicar_hallazgo(carpeta, registro, args, implicacion)
    if args.id:
        return enlazar_hallazgo(carpeta, producto, registro, args)
    faltan = [opcion for opcion, valor in (("--linea", args.linea), ("--texto", args.texto),
                                           ("--fuentes", args.fuentes)) if not valor]
    if faltan:
        raise Fallo("Para registrar un hallazgo faltan %s (o --id H-… --competidor C-… / --fuentes S-… para completar "
                    "uno ya registrado)" % ", ".join(faltan))
    linea = linea_valida(args.linea)
    fuentes = ids_existentes(lista(args.fuentes), registro.fuentes, "esta fuente")
    if not fuentes:
        raise Fallo("Un hallazgo necesita al menos una fuente (--fuentes S-…): sin fuente va como ⚠ Sin evidencia "
                    "en el texto, no en el registro")
    contra = ids_existentes(lista(args.en_contra), registro.fuentes, "esta fuente en contra")
    reunidos = reunir_hallazgos(registro, linea, args.reune)
    # sin --reune, un hallazgo cuyas fuentes son las de uno de otra línea lo reúne igual (feedback #67): si no, citarlas
    # a mano esquivaría sus reglas de triangulación y lo que tiene en contra
    implicitos = registro.contenidos({"linea": linea, "fuentes": fuentes, "reune": [o["id"] for o in reunidos]})
    reunidos += implicitos
    for original in reunidos:  # lleva todo lo del original: sus fuentes a favor, en contra y su confianza bajada
        fuentes = list(dict.fromkeys(original.get("fuentes", []) + fuentes))
        contra = list(dict.fromkeys(original.get("en_contra", []) + contra))
    repetidas = sorted(set(fuentes) & set(contra))
    if repetidas:
        de_original = [o["id"] for o in reunidos if set(o.get("en_contra", [])) & set(repetidas)]
        raise Fallo("Una fuente no puede estar a favor y en contra a la vez: %s%s" % (", ".join(repetidas), (
            " (en contra de %s, que este hallazgo reúne)" % y_lista(de_original)) if de_original else ""))
    bloquea = list(dict.fromkeys(lista(args.bloquea)))
    if bloquea:
        if linea not in ("politicas", "cumplimiento"):
            raise Fallo("--bloquea es de las líneas politicas (1e) y cumplimiento (2c): la tienda que nombra la "
                        "categoría o la rechaza")
        objetivo = objetivo_de(producto)
        fuera = [t for t in bloquea if objetivo and normal(t) not in [normal(v) for v in objetivo["tiendas"]]]
        if fuera:
            raise Fallo("%s no está entre las tiendas del objetivo (%s)" % (
                ", ".join(fuera), ", ".join(objetivo["tiendas"]) or "ninguna"))
    datos = cargar_linea(carpeta, linea)
    identificador = "H-%s-%d" % (LINEAS[linea][0], len(datos["hallazgos"]) + 1)
    citados = []  # por su ID (feedback #39): un nombre o la URL de la ficha que ya tienen fila se guardan como C-…
    for referencia in lista(args.competidores):
        fila = registro.competidor(referencia)
        citados.append(fila["id"] if fila else referencia)
    citados += [c for original in reunidos for c in original.get("competidores", [])]
    hallazgo = {"id": identificador, "linea": linea, "texto": args.texto.strip(), "fuentes": fuentes,
                "en_contra": contra, "sin_contra": (args.sin_contra or "").strip() or next(
                    (o["sin_contra"] for o in reunidos if o.get("sin_contra")), ""),
                "critico": bool(args.critico) or any(o.get("critico") for o in reunidos),
                "competidores": list(dict.fromkeys(citados)), "fecha": ahora()}
    hallazgo.update(implicacion)
    if reunidos:
        hallazgo.update(reune=[o["id"] for o in reunidos], reglas=list(dict.fromkeys(
            linea_ for o in reunidos for linea_ in registro.reglas(o) if linea_ != linea)))
        if implicitos:
            hallazgo["reune_por_fuentes"] = [o["id"] for o in implicitos]
        manuales = [o["confianza_manual"] for o in reunidos if o.get("confianza_manual")]
        if manuales:
            hallazgo["confianza_manual"] = min(manuales, key=lambda m: NIVELES.index(m["nivel"]))
    if bloquea:
        hallazgo["bloquea"] = bloquea
    # todo lo que puede fallar va antes de escribir: un hallazgo que no se registra no gasta su ID (feedback #68)
    evaluacion = registro.evaluar(hallazgo)
    enlazados, sin_fila = registro.referencias(hallazgo)
    por_fuentes = registro.reglas_por_fuentes(hallazgo)
    datos["hallazgos"].append(hallazgo)
    escribir_json(ruta_linea(carpeta, linea), datos)
    print("✔ %s registrado%s · %s (peldaño %d, %s · %s%s)" % (
        identificador, " como hallazgo clave" if args.critico else "", registro.etiqueta(hallazgo),
        evaluacion["peldano"], PELDANOS[evaluacion["peldano"]][0], plural(
            evaluacion["independientes"], "fuente independiente y vigente", "fuentes independientes y vigentes"),
        " · %d en contra" % evaluacion["contra"] if evaluacion["contra"] else ""))
    if evaluacion["no_vigentes"]:
        print("· %s sin fecha o fuera de su ventana de vigencia: no %s para la confianza ni para triangular." % (
            ", ".join(evaluacion["no_vigentes"]), "cuenta" if len(evaluacion["no_vigentes"]) == 1 else "cuentan"))
    for texto in textos_editor(registro, hallazgo):
        print("· %s." % texto)
    if enlazados:
        print("· Cita a %s (por su ID en la matriz)." % ", ".join(enlazados))
    if sin_fila:
        print("· %s sin fila en la matriz todavía: %s. Cuando la 1a lo registre, enlázalo por su ID sin volver a "
              "registrar el hallazgo (`hallazgo --id %s --competidor C-…`); mientras, se enlaza por la URL de su "
              "ficha si una de tus fuentes es esa ficha." % (
                  "Competidor" if len(sin_fila) == 1 else "Competidores", ", ".join(sin_fila), identificador))
    if args.critico and evaluacion["faltan"]:
        print("⚠ Para cumplir la regla de triangulación: %s." % "; ".join(evaluacion["faltan"]))
    if args.critico and evaluacion["sin_busqueda"]:
        print("⚠ Falta registrar la búsqueda de evidencia en contra (regla 4): --en-contra S-… o --sin-contra "
              "\"<qué buscaste en contra>\".")
    if evaluacion["oficial"]:
        print("· Triangulado por la fuente oficial %s: en la línea %s, la norma misma basta." % (
            ", ".join(evaluacion["oficial"]), linea))
    if bloquea:
        print("⚠ Bloqueante en %s: esa tienda nombra o rechaza la categoría. Si la prohibición está en todas las tiendas "
              "del objetivo y no hay mitigación, es el motivo de descarte K1; si no, la mitigación (por ejemplo, no "
              "lanzar en esa tienda) va escrita en el puntaje (`--mitigacion`)." % ", ".join(bloquea))
    if not implicacion:
        print("· Sin implicación todavía: dale una con `hallazgo --id %s --implica \"<qué hacemos con esto>\"` (o "
              "`--sin-implicacion \"<por qué>\"`); el revisor no aprueba la sesión sin eso." % identificador)
    if implicitos:
        print("· Sus fuentes son las de %s, de otra línea: lo reúne aunque no pasaste --reune (sus fuentes en contra, "
              "su confianza bajada a mano, sus competidores y sus reglas de triangulación viajan con ellas). Si es "
              "otra afirmación, apóyala en fuentes propias (`anular --id %s --motivo …` y otra vez `hallazgo`)." % (
                  y_lista(o["id"] for o in implicitos), identificador))
    if reunidos:
        print("· Reúne %s: sus fuentes a favor y en contra%s, con las reglas de triangulación de %s. %s sigue "
              "registrado; donde lo citabas para esto (en la sesión 3, la columna Hallazgos de la hipótesis), cita "
              "ahora %s en su lugar: la confianza de una fila es la menor de sus hallazgos." % (
                  y_lista(o["id"] for o in reunidos), " y su confianza bajada a mano" if hallazgo.get(
                      "confianza_manual") else "", y_lista(["la línea %s" % de for de in registro.reglas(hallazgo)]),
                  y_lista(o["id"] for o in reunidos), identificador))
    elif por_fuentes:
        print("· La mitad o más de sus fuentes son de la línea %s: sigue también sus reglas de triangulación (%s), "
              "como si las reuniera. Si fortalece un hallazgo de esa línea, regístralo con `--reune H-…` para que "
              "lleve también lo que tiene en contra." % (y_lista(por_fuentes), "; ".join(
                  REGLAS_LINEA[de] for de in por_fuentes)))
    print("Siguiente paso: cítalo como %s en tu archivo; `triangulacion` lista lo que les falta a los hallazgos "
          "clave." % identificador)


def cmd_confianza(args):
    carpeta, producto, registro = abrir(args)
    hallazgo = registro.hallazgos.get(args.hallazgo)
    if not hallazgo:
        raise Fallo("No existe el hallazgo %s" % args.hallazgo)
    calculada = registro.evaluar(dict(hallazgo, confianza_manual=None))["calculada"]
    pedido = NIVELES.index(args.bajar)
    if pedido >= calculada:
        raise Fallo("La confianza calculada de %s es %s: solo se puede bajar, nunca subir ni dejar igual." % (
            args.hallazgo, NIVELES[calculada]))
    datos = cargar_linea(carpeta, hallazgo["linea"])
    for item in datos["hallazgos"]:
        if item["id"] == args.hallazgo:
            item["confianza_manual"] = {"nivel": args.bajar, "motivo": args.motivo.strip(), "fecha": ahora()}
    escribir_json(ruta_linea(carpeta, hallazgo["linea"]), datos)
    print("✔ %s: confianza %s → %s (%s)" % (args.hallazgo, NIVELES[calculada], args.bajar, args.motivo.strip()))
    print("Siguiente paso: si sostiene un criterio del puntaje o una puerta, vuelve a correr `puntaje` o `puerta`.")


ANUNCIOS = {"ninguno": "ninguno", "pocos": "pocos", "muchos": "muchos", "si": "sí", "no": "ninguno"}


def valor_anuncios(texto):
    """`competidor --anuncios` (feedback #72 c): los niveles, o si/no cuando la ficha solo dice «Contiene anuncios».
    «si» queda como «sí» (tiene anuncios, sin saber cuántos: un nivel posterior lo reemplaza) y «no», como ninguno."""
    valor = ANUNCIOS.get(normal(texto))
    if valor is None:
        raise argparse.ArgumentTypeError("'%s' no vale: ninguno, pocos, muchos, si o no" % texto)
    return valor


def marcar_rival_en_tienda(datos, fila, tienda, tiendas):
    """Marca la fila como el rival de una tienda del objetivo (feedback #80) y se lo quita al anterior de esa tienda:
    el que era rival de varias tiendas lo sigue siendo de las demás, y uno marcado para todas pasa a serlo de las otras
    tiendas del objetivo. Una tienda que tenía `--sin-rival` deja de tenerlo. Devuelve el ID del anterior o None."""
    clave, anterior = normal(tienda), None
    for otra in datos["matriz"]:
        if otra["id"] == fila["id"] or otra.get("anulado") or not otra.get("rival"):
            continue
        suyas = otra.get("rival_tiendas")
        if suyas is None:  # marcado para todas: sigue siéndolo de las demás tiendas en las que está
            suyas = [t for t in tiendas if fila_en_tienda(otra, t)]
        if clave in [normal(t) for t in suyas]:
            anterior = otra["id"]
        otra["rival_tiendas"] = [t for t in suyas if normal(t) != clave]
        if not otra["rival_tiendas"]:
            otra["rival"] = False
            otra.pop("rival_tiendas")
    if fila.get("rival") and fila.get("rival_tiendas") is None:
        pass  # ya era el rival de todas las tiendas: lo sigue siendo
    else:
        fila["rival_tiendas"] = [t for t in fila.get("rival_tiendas") or [] if normal(t) != clave] + [tienda]
    sin = datos.get("sin_rival_tiendas") or {}
    for clave_sin in [k for k in sin if normal(k) == clave]:
        sin.pop(clave_sin)
    if datos.get("sin_rival"):  # «no hay rival» valía para todas: sigue valiendo para las demás
        motivo = datos.pop("sin_rival")
        sin.update({t: motivo for t in tiendas if normal(t) != clave})
    if sin:
        datos["sin_rival_tiendas"] = sin
    else:
        datos.pop("sin_rival_tiendas", None)
    return anterior


def sin_rival_en_tienda(carpeta, producto, registro, tienda, motivo):
    """`competidor --sin-rival "<motivo>" --tienda <t>` (feedback #80): en esa tienda del objetivo ninguna alternativa
    gratis resuelve la necesidad. No convive con un sustituto fuerte que está en ella; un rival marcado solo para esa
    tienda deja de serlo, y uno marcado para todas pasa a serlo de las demás."""
    fuertes = [c for c in registro.sustitutos_fuertes() if registro.en_tienda(c, tienda)]
    if fuertes:
        raise Fallo("En %s ya hay un rival de referencia: %s, un sustituto gratuito o nativo que resuelve la necesidad" % (
            nombre_tienda(tienda), texto_rivales(fuertes)))
    datos = cargar_linea(carpeta, "competencia")
    tiendas = (objetivo_de(producto) or {}).get("tiendas") or []
    clave = normal(tienda)
    for otra in datos["matriz"]:
        if otra.get("anulado") or not otra.get("rival"):
            continue
        suyas = otra.get("rival_tiendas")
        if suyas is None:
            if not fila_en_tienda(otra, tienda):
                continue  # el marcado para todas no está en esa tienda: nada que quitarle
            suyas = [t for t in tiendas if fila_en_tienda(otra, t)]
        otra["rival_tiendas"] = [t for t in suyas if normal(t) != clave]
        if not otra["rival_tiendas"]:
            otra["rival"] = False
            otra.pop("rival_tiendas")
    sin = {k: v for k, v in (datos.get("sin_rival_tiendas") or {}).items() if normal(k) != clave}
    sin[tienda] = {"motivo": motivo, "fecha": ahora()}
    datos["sin_rival_tiendas"] = sin
    escribir_json(ruta_linea(carpeta, "competencia"), datos)
    registro = Registro(carpeta, producto["criterios"])
    print("✔ Sin rival gratis en %s: %s" % (nombre_tienda(tienda), motivo))
    imprimir_rivales_por_tienda(registro)
    print("Siguiente paso: la puerta 1 lo muestra; si después aparece una alternativa gratis en esa tienda, márcala "
          "con `competidor --nombre … --rival --tienda %s`." % tienda)


def imprimir_rivales_por_tienda(registro):
    """El rival de cada tienda del objetivo (feedback #80), solo si hay más de una tienda o alguna quedó sin rival."""
    tiendas = (registro.objetivo or {}).get("tiendas") or []
    sin_tienda = registro.tiendas_sin_rival()
    if len(tiendas) < 2 and not sin_tienda:
        return
    sin = {normal(k): v for k, v in registro.sin_rival_tiendas.items()}
    partes = []
    for tienda in tiendas:
        rivales = registro.rivales_de_tienda(tienda)
        if rivales:
            partes.append("%s: %s" % (nombre_tienda(tienda), texto_rivales(rivales)))
        elif registro.sin_rival or normal(tienda) in sin:
            partes.append("%s: sin rival gratis (%s)" % (nombre_tienda(tienda), (
                registro.sin_rival or sin[normal(tienda)])["motivo"]))
        else:
            partes.append("%s: falta (%s)" % (nombre_tienda(tienda), registro.texto_tiendas_sin_rival([tienda],
                                                                                                    False)))
    print("· Rival por tienda del objetivo: %s." % " · ".join(partes))
    if sin_tienda:
        print("⚠ Falta el rival de %s: márcalo con `competidor --nombre … --rival --tienda %s` (puede ser la misma "
              "alternativa si también está en esa tienda) o di que no lo hay con `competidor --sin-rival \"…\" "
              "--tienda %s`. Es la referencia del posicionamiento en esa tienda, no un requisito." % (y_lista(nombre_tienda(t) for t in sin_tienda), sin_tienda[0],
                                                     sin_tienda[0]))


def cmd_competidor(args):
    carpeta, producto, registro = abrir(args)
    tienda = None
    if args.tienda:  # el rival es por tienda del objetivo (feedback #80)
        if args.sin_rival is None and not args.rival:
            raise Fallo("--tienda va con --rival (la alternativa gratis más fuerte de esa tienda) o con --sin-rival "
                        "(no la hay en esa tienda)")
        tiendas = (objetivo_de(producto) or {}).get("tiendas") or []
        tienda = next((t for t in tiendas if normal(t) == normal(args.tienda)), None)
        if tienda is None:
            raise Fallo("%s no está entre las tiendas del objetivo (%s): `objetivo` las muestra" % (
                args.tienda, ", ".join(tiendas) or "ninguna"))
    if args.sin_rival is not None:
        if args.nombre or args.rival:
            raise Fallo("--sin-rival va solo: dice que ninguna alternativa gratis resuelve la necesidad")
        if len(args.sin_rival.strip()) < 10:
            raise Fallo("--sin-rival lleva el motivo: por qué ninguna alternativa gratis (app o sustituto) resuelve "
                        "la necesidad")
        if tienda:
            return sin_rival_en_tienda(carpeta, producto, registro, tienda, args.sin_rival.strip())
        if registro.rivales():
            raise Fallo("Ya hay un rival de referencia (%s): una alternativa gratis marcada o un sustituto gratuito o "
                        "nativo que resuelve la necesidad" % texto_rivales(registro.rivales()))
        datos = cargar_linea(carpeta, "competencia")
        datos["sin_rival"] = {"motivo": args.sin_rival.strip(), "fecha": ahora()}
        datos.pop("sin_rival_tiendas", None)  # vale para todas las tiendas
        escribir_json(ruta_linea(carpeta, "competencia"), datos)
        print("✔ Sin rival gratis: %s" % args.sin_rival.strip())
        print("Siguiente paso: la puerta 1 lo muestra; si después aparece una alternativa gratis, márcala con "
              "`competidor --nombre … --rival`.")
        return
    faltan = [opcion for opcion, valor in (("--nombre", args.nombre), ("--peldano", args.peldano),
                                           ("--fuentes", args.fuentes)) if not valor]
    if faltan:
        raise Fallo("Falta %s: cada fila de la matriz lleva nombre, peldaño y fuentes" % ", ".join(faltan))
    fuentes = ids_existentes(lista(args.fuentes), registro.fuentes, "esta fuente")
    if not fuentes:
        raise Fallo("Cada fila de la matriz necesita al menos una fuente (--fuentes S-…)")
    if (args.sustituto or args.resuelve) and args.peldano != 4:
        raise Fallo("--sustituto y --resuelve son de un sustituto (--peldano 4): cómo se resuelve hoy la necesidad "
                    "sin una app así")
    datos = cargar_linea(carpeta, "competencia")
    fila = registro.competidor(args.nombre)
    nueva = fila is None
    if nueva:
        fila = {"id": "C-%d" % (len(datos["matriz"]) + 1), "nombre": args.nombre.strip(), "fecha": instante()}
        datos["matriz"].append(fila)
    else:
        fila = next(item for item in datos["matriz"] if item["id"] == fila["id"])
    fila.update(peldano=args.peldano, fuentes=sorted(set(fila.get("fuentes", [])) | set(fuentes)))
    valores = {
        "descargas": int(a_numero(args.descargas)) if args.descargas else None,
        "valoraciones": int(a_numero(args.valoraciones)) if args.valoraciones else None,
        "nota": a_numero(args.nota) if args.nota else None, "actualizada": args.actualizada,
        "precio": args.precio, "modelo": args.modelo, "anuncios": args.anuncios,
        "tamano_mb": a_numero(args.tamano_mb) if args.tamano_mb else None, "idiomas": lista(args.idiomas),
        "permisos": lista(args.permisos), "sin_conexion": args.sin_conexion, "accesibilidad": args.accesibilidad,
        "plataformas": lista(args.plataformas),
        "funciones": [f.strip() for f in (args.funciones or "").split(";") if f.strip()], "traccion": args.traccion,
        "sustituto": args.sustituto, "resuelve": args.resuelve, "respaldo": (args.respaldo or "").strip() or None,
    }
    for clave, valor in valores.items():
        if valor not in (None, "", []):
            fila[clave] = valor  # una fila se completa por partes: lo que no se pasa queda como estaba
    anterior = None
    if args.rival:
        if fila.get("peldano") == 4 and fila.get("sustituto") == "pago":
            raise Fallo("El rival de referencia es la alternativa gratis más fuerte: %s es un sustituto de pago"
                        % nombre_fila(fila))
        if tienda:  # el rival de una tienda (feedback #80): reemplaza solo al de esa tienda
            anterior = marcar_rival_en_tienda(datos, fila, tienda, (objetivo_de(producto) or {}).get("tiendas") or [])
        else:
            for otra in datos["matriz"]:
                if otra.get("rival") and otra["id"] != fila["id"] and not otra.get("anulado"):
                    otra["rival"] = False
                    otra.pop("rival_tiendas", None)
                    anterior = otra["id"]
            fila.pop("rival_tiendas", None)
            datos.pop("sin_rival", None)
            datos.pop("sin_rival_tiendas", None)
        fila["rival"] = True
        fila["rival_fecha"] = instante()  # un sustituto con tracción que llegue después pide revisar el rival (#36)
    escribir_json(ruta_linea(carpeta, "competencia"), datos)
    registro = Registro(carpeta, producto["criterios"])
    vacias = [c for c in COLUMNAS_MATRIZ if c != "traccion" and fila.get(c) in (None, "", [])
              and not (c == "descargas" and fila.get("valoraciones"))]
    print("✔ %s %s: %s (peldaño %d, %s · %s)" % (fila["id"], "registrado" if nueva else "actualizado", fila["nombre"],
                                              args.peldano, PELDANOS[args.peldano][0], "con tracción: %s" %
                                              registro.motivo_traccion(fila) if registro.con_traccion(fila) else
                                              "sin tracción: %s" % registro.motivo_traccion(fila)))
    if fila.get("traccion") and not registro.con_traccion(fila):
        print("· La nota de tracción («%s») es contexto y no cuenta: cuenta --descargas desde %s (con su fuente), "
              "--valoraciones desde %s si la fuente no da descargas o --respaldo \"<institución que la respalda>\"." % (
                  fila["traccion"], numero(float(producto["criterios"]["traccion_descargas"])),
                  numero(float(producto["criterios"]["traccion_valoraciones"]))))
    if fila.get("valoraciones") and fila.get("descargas"):
        print("· Con descargas registradas, las valoraciones no cuentan para la tracción: solo se usan cuando la "
              "fuente no da descargas.")
    if vacias:
        print("· Columnas sin dato: %s" % ", ".join(vacias))
    if args.rival:
        print("· Rival de referencia: %s, la alternativa gratis más fuerte%s%s. La sesión 2a compara con él cada "
              "diferenciador (`frente`) para el posicionamiento: igualarlo no descarta nada." % (
                  nombre_fila(fila), " en %s" % nombre_tienda(tienda) if tienda else "",
                  " (antes: %s)" % anterior if anterior else ""))
        imprimir_rivales_por_tienda(registro)
    if args.peldano == 4:
        print("· Sustituto: %s" % texto_sustituto(fila))
        if fila.get("sustituto") in ("nativo", "gratuito") and fila.get("resuelve") == "si":
            print("· Es gratuito o nativo y ya resuelve la necesidad: la sesión 2a diseña el valor agregado frente a él "
                  "(references/diferenciacion.md). No descarta nada.")
        elif not (fila.get("sustituto") and fila.get("resuelve")):
            print("· Para cerrar 1a, completa `--sustituto nativo|gratuito|pago` y `--resuelve si|parcial|no`.")
    print("Siguiente paso: `matriz` muestra la tabla completa, con las quejas que la voz del usuario enlazó a cada "
          "competidor.")


def cmd_matriz(args):
    carpeta, producto, registro = abrir(args)
    if not registro.competidores:
        print("La matriz está vacía.\nSiguiente paso: la sesión 1a registra cada fila con `competidor`.")
        return
    quejas = {}
    for hallazgo in registro.hallazgos.values():
        ids, sueltas = registro.referencias(hallazgo)
        for clave in ids + ["sin fila: " + r for r in sueltas]:
            quejas.setdefault(clave, []).append(hallazgo["id"])
    encabezados = ["ID", "Competidor", "Peldaño", "Descargas", "Nota", "Actualizada", "Precio y modelo", "Anuncios",
                   "MB", "Idiomas", "Permisos", "Sin conexión", "Accesibilidad", "Plataformas", "Funcionalidades",
                   "Hallazgos"]
    print("| %s |" % " | ".join(encabezados))
    print("| %s |" % " | ".join("---" for _ in encabezados))

    def texto(valor):
        if valor in (None, "", []):
            return "—"
        if isinstance(valor, list):
            return ", ".join(str(v) for v in valor)
        return numero(valor) if isinstance(valor, (int, float)) else str(valor)

    for fila in registro.competidores.values():
        precio = " · ".join(str(v) for v in (fila.get("precio"), fila.get("modelo")) if v)
        peldano = str(fila["peldano"])
        if fila["peldano"] == 4:
            peldano += " · %s · %s" % (fila.get("sustituto") or "?", RESUELVE.get(fila.get("resuelve"), "?"))
        if fila in registro.rivales():
            peldano += " · rival"
        print("| %s |" % " | ".join([
            fila["id"], fila["nombre"] + (" ★" if registro.con_traccion(fila) else ""), peldano,
            texto(fila.get("descargas")), texto(fila.get("nota")), texto(fila.get("actualizada")), texto(precio),
            texto(fila.get("anuncios")), texto(fila.get("tamano_mb")), texto(fila.get("idiomas")),
            texto(fila.get("permisos")), texto(fila.get("sin_conexion")), texto(fila.get("accesibilidad")),
            texto(fila.get("plataformas")), texto(fila.get("funciones")), texto(quejas.get(fila["id"]))]))
    print("\n★ = con tracción (%s descargas o más; sin descargas publicadas, %s valoraciones o más, tracción estimada; "
          "o respaldo institucional con --respaldo; una nota de --traccion es contexto y no cuenta)." % (
              numero(float(producto["criterios"]["traccion_descargas"])),
              numero(float(producto["criterios"]["traccion_valoraciones"]))))
    rivales = registro.rivales()
    if rivales:
        print("· Rival de referencia (la alternativa gratis más fuerte o un sustituto gratuito o nativo que ya resuelve "
              "la necesidad): %s. Cada diferenciador registra frente a él si lo supera, lo iguala o no (`frente`): es "
              "información para el posicionamiento, no un requisito."
              % texto_rivales(rivales))
        imprimir_rivales_por_tienda(registro)
    elif registro.sin_rival:
        print("· Sin rival gratis: %s" % registro.sin_rival["motivo"])
    elif registro.sin_rival_tiendas:
        imprimir_rivales_por_tienda(registro)
    elif tipo_de(producto) in ("existente", "variante"):
        print("· Falta marcar la alternativa gratis más fuerte (`competidor --nombre … --rival`) o decir que no la "
              "hay (`competidor --sin-rival \"…\"`): es la referencia del posicionamiento en la 2a, no un requisito.")
    if not registro.sustitutos():
        print("· Sin sustitutos (peldaño 4): ¿cómo se resuelve hoy la necesidad sin una app así? La sesión 1a lo "
              "registra antes de cerrar.")
    for clave, ids in quejas.items():
        if clave.startswith("sin fila: "):
            print("⚠ Competidor %s: lo %s %s, pero no tiene fila en la matriz ni una ficha en común. Cuando tenga "
                  "fila, enlázalo por su ID sin volver a registrar el hallazgo (`hallazgo --id %s --competidor C-…`)."
                  % (clave[10:], "cita" if len(ids) == 1 else "citan", ", ".join(ids), ids[0] if len(ids) == 1 else "H-…"))
    print("Siguiente paso: con la matriz y las quejas, la sesión 2a diseña el valor agregado "
          "(references/diferenciacion.md).")


def cmd_intento(args):
    carpeta, producto, registro = abrir(args)
    fuentes = ids_existentes(lista(args.fuentes), registro.fuentes, "esta fuente")
    if args.resultado != "sin-rastro" and not fuentes:
        raise Fallo("Un intento fallido necesita su fuente (--fuentes S-…): un cierre, un post-mortem o un "
                    "lanzamiento abandonado")
    producto.setdefault("intentos", []).append(
        {"resultado": args.resultado, "texto": args.texto.strip(), "fuentes": fuentes, "fecha": ahora()})
    guardar(carpeta, producto)
    actualizar_estado(carpeta, producto)
    print("✔ Búsqueda de intentos anteriores registrada: %s" % args.resultado)
    if args.resultado == "fracaso-demanda":
        print("⚠ Alguien lo probó y fracasó por falta de demanda: es evidencia en contra y la puerta 1 lo muestra.")
    print("Siguiente paso: explica en tu archivo en qué se parece y en qué no ese intento a la idea.")


def exigir_2a_abierta(producto, carpeta, que):
    """Los diferenciadores y las apuestas son de la sesión 2a, después de la puerta 1: primero entender, después
    diseñar. Con la 2a cerrada, un cambio va como propuesta para la puerta 2."""
    if cerrada(producto, "2a"):
        raise Fallo("%s es trabajo de la sesión 2a, que ya cerró: regístralo como propuesta para la puerta 2 "
                    "(`propuesta --texto \"<qué cambiar y por qué>\" --ajustar 2a`): el juez la ve y decide si recicla "
                    "la 2a." % que)
    if not disponible(producto, decisiones(carpeta), "2a"):
        raise Fallo("%s es trabajo de la sesión 2a (valor agregado), que empieza con la puerta 1 decidida: primero se "
                    "entienden el problema y el mercado, después se diseña." % que)


CORRIGE_DIFERENCIADOR = (("motivo", "--motivo"), ("copiable", "--copiable"), ("se_ve", "--se-ve"),
                         ("semanas", "--semanas"), ("metrica", "--metrica"), ("umbral", "--umbral"),
                         ("vector", "--vector"))


def corregir_diferenciador(carpeta, producto, registro, args):
    """`diferenciador --id D-…` corrige uno registrado sin cambiar su ID, con la 2a abierta, y deja la traza."""
    exigir_2a_abierta(producto, carpeta, "Corregir un diferenciador")
    sobra = [opcion for opcion, valor in (("--texto", args.texto), ("--hallazgos", args.hallazgos),
                                         ("--origen", args.origen), ("--principal", args.principal)) if valor]
    if sobra:
        raise Fallo("Con --id solo se corrigen %s: %s no va. El texto, el origen y la evidencia son lo que el "
                    "diferenciador es: para cambiarlos, anúlalo y registra otro" % (
                        ", ".join(o for _, o in CORRIGE_DIFERENCIADOR), ", ".join(sobra)))
    if args.id not in registro.diferenciadores:
        raise Fallo("No existe el diferenciador %s, o está anulado" % args.id)
    nuevos = {}
    for clave, opcion in CORRIGE_DIFERENCIADOR:
        valor = getattr(args, clave)
        if valor is not None:
            valor = positivo(valor, "--semanas") if clave == "semanas" else valor.strip()
            if not valor:
                raise Fallo("%s no puede ir vacío" % opcion)
            if clave == "vector" and valor not in VECTORES:
                raise Fallo("--vector es uno de %s" % ", ".join(VECTORES))
            nuevos[clave] = valor
    if not nuevos:
        raise Fallo("Con --id, pasa lo que corriges: %s" % ", ".join(o for _, o in CORRIGE_DIFERENCIADOR))
    datos = cargar_linea(carpeta, "diferenciacion")
    item = next(d for d in datos["diferenciadores"] if d["id"] == args.id and not d.get("anulado"))
    cambios = {clave: valor for clave, valor in nuevos.items() if item.get(clave) != valor}
    if not cambios:
        print("· %s ya tenía esos valores: nada que corregir." % args.id)
        return
    item.setdefault("correcciones", []).append(dict(
        fecha=ahora(), antes={clave: item.get(clave) for clave in cambios}, despues=cambios))
    item.update(cambios)
    escribir_json(ruta_linea(carpeta, "diferenciacion"), datos)
    registro = Registro(carpeta, producto["criterios"])
    print("✔ %s corregido · mismo ID: %s" % (args.id, "; ".join(
        "%s %s → %s" % (opcion, texto_valor(item["correcciones"][-1]["antes"].get(clave)), texto_valor(cambios[clave]))
        for clave, opcion in CORRIGE_DIFERENCIADOR if clave in cambios)))
    imprimir_diferenciador(registro, registro.diferenciadores[args.id])


def texto_valor(valor):
    return "—" if valor in (None, "") else str(valor)


def cmd_diferenciador(args):
    carpeta, producto, registro = abrir(args)
    if args.id:
        return corregir_diferenciador(carpeta, producto, registro, args)
    if not any((args.vector, args.texto, args.hallazgos, args.se_ve, args.copiable, args.motivo, args.semanas,
                args.principal, args.apuesta, args.origen, args.metrica, args.umbral, args.basica)):
        return listar_diferenciadores(producto, registro)
    if args.vector and args.vector not in VECTORES:
        raise Fallo("--vector %s no existe: usa uno de %s (la distribución va en la 2b, como canal)" % (
            args.vector, ", ".join(VECTORES)))
    requeridas = [("--texto", args.texto), ("--origen", args.origen), ("--se-ve", args.se_ve),
                  ("--copiable", args.copiable), ("--motivo", args.motivo), ("--semanas", args.semanas)]
    requeridas += [("--metrica", args.metrica), ("--umbral", args.umbral)] if args.apuesta else [
        ("--hallazgos", args.hallazgos)]
    faltan = [opcion for opcion, valor in requeridas if not valor]
    if faltan:
        raise Fallo("Para registrar %s faltan %s (o --id D-… para corregir uno ya registrado)" % (
            "una apuesta de diseño" if args.apuesta else "un diferenciador con evidencia", ", ".join(faltan)))
    exigir_2a_abierta(producto, carpeta, "Registrar un diferenciador")
    hallazgos = ids_existentes(lista(args.hallazgos), registro.hallazgos, "este hallazgo") if args.hallazgos else []
    if not args.apuesta and not hallazgos:
        raise Fallo("Un diferenciador con evidencia cita sus hallazgos (--hallazgos H-…). Sin evidencia todavía, "
                    "regístralo como apuesta de diseño: `--apuesta --metrica \"…\" --umbral \"…\"`. Proponer se puede; "
                    "afirmar que los usuarios lo piden, no")
    datos = cargar_linea(carpeta, "diferenciacion")
    identificador = "D-%d" % (len(datos["diferenciadores"]) + 1)
    if args.principal:
        for item in datos["diferenciadores"]:
            if item.get("principal") and not item.get("anulado"):
                item["principal"] = False
                print("· %s deja de ser el diferenciador principal." % item["id"])
    diferenciador = {"id": identificador, "vector": args.vector, "origen": args.origen, "texto": args.texto.strip(),
                     "hallazgos": hallazgos, "se_ve": args.se_ve, "copiable": args.copiable,
                     "motivo": args.motivo.strip(), "semanas": positivo(args.semanas, "--semanas"),
                     "principal": bool(args.principal), "apuesta": bool(args.apuesta), "basica": bool(args.basica),
                     "fecha": ahora()}
    if args.apuesta:
        diferenciador.update(metrica=args.metrica.strip(), umbral=args.umbral.strip())
    datos["diferenciadores"].append(diferenciador)
    escribir_json(ruta_linea(carpeta, "diferenciacion"), datos)
    registro = Registro(carpeta, producto["criterios"])
    imprimir_diferenciador(registro, registro.diferenciadores[identificador],
                           " registrado" + (" como principal" if args.principal else ""))
    print("Siguiente paso: escríbelo en 02-valor.md con su ID, en el momento del recorrido donde aparece.")


def nota_valor(registro):
    """La nota del valor agregado (1 a 5), para ordenar la cartera en la puerta 2; nunca descarta."""
    propios = [d for d in registro.diferenciadores.values() if not d.get("basica")]
    if not propios:
        return 1
    if len(propios) >= 2 and any(d.get("se_ve") == "ficha" and d.get("copiable") == "baja" for d in propios):
        return 5
    if len(propios) >= 2 and any(registro.estado(d) in ("evidencia", "apuesta") for d in propios):
        return 4
    if any(registro.estado(d) in ("evidencia", "apuesta") for d in propios):
        return 3
    return 2


def listar_diferenciadores(producto, registro):
    """`diferenciador` sin opciones: cada uno con su estado. No escribe nada."""
    if not registro.diferenciadores:
        print("No hay diferenciadores registrados.\nSiguiente paso: la sesión 2a los diseña con `diferenciador "
              "--origen … --texto … --hallazgos …` o `--apuesta --metrica … --umbral …`.")
        return
    for diferenciador in registro.diferenciadores.values():
        print("")
        imprimir_diferenciador(registro, diferenciador, " (principal)" if diferenciador.get("principal") else "")
    print("\nNota del valor agregado: %d de 5 (ordena la cartera en la puerta 2; nunca descarta)." % nota_valor(registro))


COMPARACIONES = {"supera": "lo supera", "iguala": "lo iguala (paridad)", "no": "no lo supera"}


def cmd_frente(args):
    """La comparación con un competidor (supera, iguala o no): sirve para el posicionamiento de la 2b, no descarta."""
    carpeta, producto, registro = abrir(args)
    exigir_2a_abierta(producto, carpeta, "Comparar un diferenciador con un competidor")
    if args.id not in registro.diferenciadores:
        raise Fallo("No existe el diferenciador %s (o está anulado)" % args.id)
    rival = registro.competidor(args.rival) if args.rival else (registro.rivales() or [None])[0]
    if rival is None:
        raise Fallo("Nombra el competidor con --rival C-… (una fila de la matriz)")
    hallazgos = ids_existentes(lista(args.hallazgos), registro.hallazgos, "este hallazgo")
    if not hallazgos:
        raise Fallo("La comparación necesita sus hallazgos (--hallazgos H-…): sin evidencia es una opinión")
    datos = cargar_linea(carpeta, "diferenciacion")
    item = next(d for d in datos["diferenciadores"] if d["id"] == args.id and not d.get("anulado"))
    item.setdefault("frente", {})[rival["id"]] = {"resultado": args.resultado, "hallazgos": hallazgos,
                                                  "texto": args.texto.strip(), "fecha": ahora()}
    escribir_json(ruta_linea(carpeta, "diferenciacion"), datos)
    print("✔ %s frente a %s: %s" % (args.id, nombre_fila(rival), COMPARACIONES[args.resultado]))
    if args.resultado == "iguala":
        print("· Igualar es paridad: no descarta. Si es una falla básica de los competidores, entra al MVP "
              "(`--basica`); la posición la da el valor agregado y el canal.")


def imprimir_diferenciador(registro, diferenciador, como=""):
    estado = registro.estado(diferenciador)
    print("%s %s%s: %s · %s" % ({"evidencia": "✔", "baja": "⚠", "apuesta": "◇"}[estado], diferenciador["id"], como,
                                ESTADOS_DIFERENCIADOR[estado], diferenciador["texto"]))
    if diferenciador.get("origen"):
        print("  · Sale de %s" % ORIGENES_VALOR.get(diferenciador["origen"], diferenciador["origen"]))
    if diferenciador.get("hallazgos"):
        print("  · Evidencia: %s (confianza %s)" % (", ".join(diferenciador["hallazgos"]), NIVELES[
            registro.confianza_minima(diferenciador["hallazgos"])]))
    if estado == "apuesta":
        print("  · Se mide después del lanzamiento: %s · umbral: %s" % (diferenciador.get("metrica"),
                                                                       diferenciador.get("umbral")))
    print("  · Se ve en %s · copiable: %s (%s) · %s" % (
        "la ficha de la tienda" if diferenciador.get("se_ve") == "ficha" else "el uso", diferenciador.get("copiable"),
        diferenciador.get("motivo"), plural(float(diferenciador.get("semanas") or 0), "semana")))
    if diferenciador.get("basica"):
        print("  · Falla básica de los competidores: entra al MVP aunque sea fácil de copiar.")
    for rival_id, comparacion in (diferenciador.get("frente") or {}).items():
        fila = registro.competidores.get(rival_id)
        print("  · Frente a %s: %s" % (nombre_fila(fila) if fila else rival_id, COMPARACIONES[
            comparacion["resultado"]]))


def cmd_principal(args):
    carpeta, producto, registro = abrir(args)
    exigir_2a_abierta(producto, carpeta, "Cambiar el diferenciador principal")
    if args.id not in registro.diferenciadores:
        raise Fallo("No existe el diferenciador %s (o está anulado)" % args.id)
    datos = cargar_linea(carpeta, "diferenciacion")
    anterior = None
    for item in datos["diferenciadores"]:
        if item.get("principal") and item["id"] != args.id:
            anterior = item["id"]
        item["principal"] = item["id"] == args.id and not item.get("anulado")
    escribir_json(ruta_linea(carpeta, "diferenciacion"), datos)
    registro = Registro(carpeta, producto["criterios"])
    print("✔ %s es el diferenciador principal%s." % (args.id, " (antes: %s)" % anterior if anterior else ""))
    imprimir_diferenciador(registro, registro.diferenciadores[args.id], " (principal)")


def cmd_anular(args):
    carpeta, producto, registro = abrir(args)
    campo = {"S": "fuentes", "H": "hallazgos", "C": "matriz", "D": "diferenciadores", "V": "vacios"}.get(args.id[:1])
    if campo == "diferenciadores":
        exigir_2a_abierta(producto, carpeta, "Anular un diferenciador")
    for linea in LINEAS if campo else ():
        datos = cargar_linea(carpeta, linea)
        for item in datos.get(campo, []):
            if item["id"] == args.id and not item.get("anulado"):
                item["anulado"] = {"motivo": args.motivo.strip(), "fecha": ahora()}
                escribir_json(ruta_linea(carpeta, linea), datos)
                print("✔ %s anulado (%s). Queda en el registro, pero ya no cuenta." % (args.id, args.motivo.strip()))
                print("Siguiente paso: si sostenía un hallazgo, un puntaje o una puerta, vuelve a correr "
                      "`triangulacion`.")
                return
    raise Fallo("No existe %s, o ya estaba anulado" % args.id)


def cmd_objetivo(args):
    carpeta, producto, registro = abrir(args)
    nuevos = {d: etiquetas(getattr(args, d), d) for d in DIMENSIONES}
    actual = dict(producto.get("objetivo") or {})
    if all(v is None for v in nuevos.values()):
        if objetivo_de(producto):
            print("Objetivo: mercados %s · idiomas %s · tiendas %s" % (
                ", ".join(actual["mercados"]), ", ".join(actual["idiomas"]), ", ".join(actual["tiendas"]) or "ninguna"))
        else:
            print("Objetivo sin completar: %s" % ", ".join(d for d in DIMENSIONES if actual.get(d) is None))
        print("Siguiente paso: `cobertura` muestra qué línea tiene fuentes de cada uno.")
        return
    fijado = cerrada(producto, "0")
    if fijado and not args.motivo:
        raise Fallo("El objetivo se fijó al cerrar la sesión 0: cambiarlo exige --motivo \"<por qué>\" (queda "
                    "registrado y la puerta 1 lo muestra)")
    antes = dict(actual)
    actual.update((d, v) for d, v in nuevos.items() if v is not None)
    producto["objetivo"] = actual
    if fijado:
        producto.setdefault("objetivo_cambios", []).append(
            {"antes": antes, "despues": actual, "motivo": args.motivo.strip(), "fecha": ahora(), "desde": origen()})
        producto.setdefault("criterios_cambios", []).append(
            {"clave": "objetivo", "antes": "; ".join("%s %s" % (d, ", ".join(antes.get(d) or [])) for d in DIMENSIONES),
             "despues": "; ".join("%s %s" % (d, ", ".join(actual.get(d) or [])) for d in DIMENSIONES),
             "motivo": args.motivo.strip(), "fecha": ahora(), "desde": origen()})
    guardar(carpeta, producto)
    actualizar_estado(carpeta, producto)
    faltan = [d for d in DIMENSIONES if actual.get(d) is None]
    print("✔ Objetivo: %s" % " · ".join("%s %s" % (d, ", ".join(actual[d]) or "ninguna") for d in DIMENSIONES
                                         if actual.get(d) is not None))
    if faltan:
        print("· Falta: --%s" % ", --".join(faltan))
    print("Siguiente paso: cada línea de investigación necesita fuentes de cada mercado, idioma y tienda que le toca, "
          "o el vacío registrado (`vacio`). `cobertura` lo muestra.")


def cmd_vacio(args):
    carpeta, producto, registro = abrir(args)
    linea = linea_valida(args.linea)  # cualquier línea: también la que no pide esa dimensión (la tienda en 1d)
    elegidas = [(d, getattr(args, DIMENSIONES[d])) for d in DIMENSIONES if getattr(args, DIMENSIONES[d])]
    if args.peldano:
        elegidas.append(("peldano", str(args.peldano)))
    if len(elegidas) != 1:
        raise Fallo("Un vacío es de un solo valor: --mercado, --idioma, --tienda o --peldano, uno")
    dimension, valor = elegidas[0][0], elegidas[0][1].strip()
    objetivo = objetivo_de(producto)
    if dimension != "peldano" and objetivo and normal(valor) not in [normal(v) for v in objetivo[dimension]]:
        raise Fallo("%s no está en el objetivo (%s): `objetivo` lo muestra" % (valor, ", ".join(objetivo[dimension])))
    datos = cargar_linea(carpeta, linea)
    identificador = "V-%s-%d" % (LINEAS[linea][0], len(datos["vacios"]) + 1)
    buscadas = (args.buscadas or "").strip()
    if buscadas and args.motivo != "sin-resultados":
        raise Fallo("--buscadas dice dónde se buscó sin resultado: va con --motivo sin-resultados")
    if dimension == "peldano" and args.motivo == "sin-resultados" and not buscadas:
        raise Fallo("Un peldaño buscado sin resultado dice dónde se buscó: --buscadas \"<tiendas, foros, buscadores, "
                    "reportes…>\". Si alguna fuente del peldaño no se buscó, no es «se buscó y no hay»: nómbrala en "
                    "--texto como pendiente o registra su vacío con su motivo (herramienta o presupuesto)")
    vacio = {"id": identificador, "linea": linea, "dimension": dimension, "valor": valor, "motivo": args.motivo,
             "texto": args.texto.strip(), "fecha": ahora()}
    if buscadas:
        vacio["buscadas"] = buscadas
    datos["vacios"].append(vacio)
    escribir_json(ruta_linea(carpeta, linea), datos)
    print("✔ %s registrado: %s" % (identificador, texto_vacio(vacio)))
    if args.motivo == "herramienta":
        print("· Es un límite de las herramientas, no de la evidencia: no cuenta en contra, y reciclar la línea con "
              "las mismas herramientas no lo resuelve. Lo resuelven un navegador en el agente o un CSV de reseñas "
              "que aporte el usuario (references/investigacion.md · Fuentes difíciles).")
    print("Siguiente paso: nómbralo en \"⚠ Sin evidencia\" de tu archivo; `cobertura` muestra lo que queda.")


def cmd_cobertura(args):
    carpeta, producto, registro = abrir(args)
    if args.linea:
        linea_valida(args.linea)
    mapa = cobertura(producto, registro, args.linea)
    if mapa is None:
        print("No hay objetivo registrado: la sesión 0 lo registra con `objetivo --mercados … --idiomas … --tiendas "
              "…`.")
        return
    objetivo = objetivo_de(producto)
    print("Cobertura · objetivo: mercados %s · idiomas %s · tiendas %s" % (
        ", ".join(objetivo["mercados"]), ", ".join(objetivo["idiomas"]), ", ".join(objetivo["tiendas"]) or "ninguna"))
    huecos = vacios = 0
    # un vacío de algo que ya tiene fuentes va junto a su ✔ (feedback #51): si no, no aparecería en ninguna parte
    parciales = vacios_parciales(registro, [args.linea] if args.linea else None)
    for vacio, _ in parciales:
        mapa.setdefault(vacio["linea"], [])
    for linea, filas in mapa.items():
        print("\n%s (sesión %s)" % (linea, LINEAS[linea][1]))
        propios = [(v, f) for v, f in parciales if v["linea"] == linea]
        mostrados = set()
        for dimension, valor, estado, detalle in filas:
            if estado == "fuentes":
                suyos = [v for v, _ in propios if v["dimension"] == dimension and normal(v["valor"]) == normal(valor)]
                mostrados.update(v["id"] for v in suyos)
                print("  ✔ %s %s · %s%s" % (DIMENSIONES[dimension], valor, ", ".join(detalle),
                                           "".join(" · " + texto_parcial(v) for v in suyos)))
            elif estado == "vacio":
                vacios += 1
                print("  ⚠ %s %s · vacío, %s (%s): %s" % (DIMENSIONES[dimension], valor, motivo_vacio(detalle),
                                                          detalle["id"], detalle["texto"]))
            else:
                huecos += 1
                print("  ✖ %s %s · sin fuentes ni vacío registrado" % (DIMENSIONES[dimension], valor))
        for vacio, fuentes in propios:  # de una dimensión que la línea no pide (la tienda en monetización)
            if vacio["id"] not in mostrados:
                print("  ✔ %s %s · %s · %s" % (DIMENSIONES[vacio["dimension"]], vacio["valor"], ", ".join(fuentes),
                                              texto_parcial(vacio)))
        if not filas and not propios:
            print("  (sin nada que cubrir en el objetivo)")
    print("\n%s sin registrar · %s%s." % (plural(huecos, "hueco"), plural(vacios, "vacío registrado",
                                                                         "vacíos registrados"),
                                        " · %s (la cobertura tiene fuentes, pero lo que dice el vacío sigue sin "
                                        "leerse)" % plural(len(parciales), "vacío parcial", "vacíos parciales")
                                        if parciales else ""))
    print("Siguiente paso: %s" % (
        "por cada ✖, una fuente con su etiqueta (`fuente … --mercados/--idiomas/--tiendas`) o el vacío con su motivo "
        "(`vacio`). Una línea no cierra con huecos sin registrar." if huecos else
        "nada que registrar; los vacíos van en \"⚠ Sin evidencia\" de su línea y la puerta 1 los muestra."))


def cmd_resenas(args):
    datos = leer_csv(Path(os.path.abspath(os.path.expanduser(args.archivo))))
    rango = re.match(r"^([1-5])(?:-([1-5]))?$", args.estrellas or "1-3")
    if not rango:
        raise Fallo("--estrellas es un número o un rango de 1 a 5, como 1-3")
    minimo, maximo = int(rango.group(1)), int(rango.group(2) or rango.group(1))
    desde = fecha_publicacion(args.desde) if args.desde else None
    filas = [f for f in datos["filas"] if f["texto"] and (f["estrellas"] is None or minimo <= f["estrellas"] <= maximo)
             and (not args.idioma or f["idioma"] == args.idioma.lower())
             and (not desde or (f["fecha"] and f["fecha"].isoformat() >= desde))]
    filas.sort(key=lambda f: f["fecha"] or date.min, reverse=True)
    print("%s · %s" % (Path(args.archivo).name, resumen_csv(datos)))
    print("Columnas usadas: %s (las de autor nunca se leen)\n" % ", ".join(
        "%s = %s" % (tipo, columna) for tipo, columna in datos["columnas"].items() if columna))
    for fila in filas[:args.limite]:
        texto = texto_corto(fila["texto"], 200)
        print("- %s · %s · %s · %s" % (fila["fecha"].isoformat() if fila["fecha"] else "sin fecha",
                                       "%d★" % fila["estrellas"] if fila["estrellas"] else "—",
                                       fila["idioma"] or "—", texto))
    print("\n%d de %s con esos filtros%s." % (min(len(filas), args.limite), plural(len(filas), "reseña"),
                                                        " (sube --limite para ver más)" if len(filas) > args.limite
                                                        else ""))
    print("Siguiente paso: parafrasea, sin nombres ni datos de quien escribe, y registra el CSV como fuente con "
          "`fuente --archivo … --autor \"<app> · <tienda>\" --publicada auto`.")


def proxima_puerta(carpeta, producto):
    """La primera puerta que todavía no tiene la decisión de seguir, o None si están todas."""
    lista_decisiones = decisiones(carpeta)
    return next((n for n in PUERTAS if not cumplido(producto, lista_decisiones, "P%d" % n)), None)


def propuestas_pendientes(producto, numero_puerta):
    return [p for p in producto.get("propuestas") or [] if p.get("puerta") == numero_puerta
            and p.get("estado") == "pendiente"]


def resolver_propuestas(producto, numero_puerta, tomada, sesiones):
    """Al decidir la puerta, sus propuestas quedan resueltas: aplicadas si se recicló su sesión; si no, no aplicadas."""
    for propuesta in propuestas_pendientes(producto, numero_puerta):
        aplicada = tomada == "reciclar" and propuesta.get("ajustar") in sesiones
        propuesta.update(estado="aplicada" if aplicada else "no aplicada", resuelta=ahora())


def cmd_propuesta(args):
    carpeta, producto, registro = abrir(args)
    puerta = proxima_puerta(carpeta, producto)
    if puerta is None:
        raise Fallo("No queda ninguna puerta por decidir: el proceso cerró")
    if args.ajustar and (args.ajustar not in SESION or "P%d" % puerta not in dependientes(args.ajustar)):
        raise Fallo("--ajustar lleva una sesión anterior a la puerta %d: %s" % (puerta, ", ".join(
            s["id"] for s in SESIONES if "P%d" % puerta in dependientes(s["id"]))))
    ids = list(dict.fromkeys(lista(args.hallazgos)))  # sin --ajustar, solo informativa (feedback #72 e)
    desconocidos = [i for i in ids if i not in registro.hallazgos]
    if desconocidos:
        raise Fallo("--hallazgos lleva hallazgos registrados: %s no %s" % (", ".join(desconocidos), "existe" if len(
            desconocidos) == 1 else "existen"))
    if args.sesion and args.sesion not in SESION:
        raise Fallo("--sesion lleva una sesión: %s" % ", ".join(s["id"] for s in SESIONES))
    abierta = next((s["id"] for s in reversed(SESIONES) if not cerrada(producto, s["id"])
                    and disponible(producto, decisiones(carpeta), s["id"])), "")
    # en la puerta, con todas cerradas, la última que cerró antes de ella (feedback #73 a), no una sesión vacía
    orden = [s["id"] for s in SESIONES]  # con el mismo instante, la que va después
    ultima = max((s for s in orden if cerrada(producto, s) and "P%d" % puerta in dependientes(s)),
                 key=lambda x: (producto["sesiones"][x]["cerrada"], orden.index(x)), default="")
    sesion = args.sesion or abierta or ultima
    propuesta = {"id": "PR-%d" % (len(producto.get("propuestas", [])) + 1), "puerta": puerta, "sesion": sesion,
                 "texto": args.texto.strip(), "ajustar": args.ajustar or "", "fecha": ahora(), "estado": "pendiente"}
    if ids:  # lo que resuelve (feedback #58): en la puerta se le aplica la regla de los vacíos de herramienta de #57
        propuesta["hallazgos"] = ids  # sin --ajustar, los hallazgos de los que habla: no cuenta como ajuste (#72 e)
    producto.setdefault("propuestas", []).append(propuesta)
    guardar(carpeta, producto)
    actualizar_estado(carpeta, producto)
    print("✔ %s registrada para la puerta %d: %s%s%s" % (propuesta["id"], puerta, propuesta["texto"],
                                                         " (se aplica reciclando la %s)" % args.ajustar
                                                         if args.ajustar else "", texto_alcance(propuesta)))
    if not args.sesion and not abierta and ultima:
        print("· Sin una sesión abierta: queda como propuesta de la %s, la última que cerró antes de la puerta %d "
              "(si la propone otra, `--sesion <id>`)." % (ultima, puerta))
    if ids and not args.ajustar:
        print("· Sin --ajustar es informativa: el juez la lee con sus hallazgos, pero no recicla nada (por ejemplo, lo "
              "que depende de un vacío de herramienta y solo puede resolver un navegador o un dato tuyo).")
    print("Siguiente paso: no la apliques tú. El juez de la puerta %d la lee (`puerta --n %d` y el reporte la "
          "listan) y decide si recicla esa sesión; al decidir la puerta queda resuelta." % (puerta, puerta))


def cmd_modelos(args):
    carpeta, producto, registro = abrir(args)
    cambios = False
    for nivel in MODELOS:
        nombre = getattr(args, nivel)
        if nombre:
            producto.setdefault("modelos", {})[nivel] = nombre.strip()
            cambios = True
    if args.herramienta:
        if args.herramienta == "ninguna":
            producto["herramienta"] = None
        else:
            if args.herramienta == "otra" and not args.comando:
                raise Fallo("Con --herramienta otra, pasa --comando con {modelo} (y, si tu CLI lo admite, {esfuerzo}): "
                            "por ejemplo --comando \"mi-cli --model {modelo}\"")
            producto["herramienta"] = {"clave": args.herramienta, "comando": (args.comando or "").strip() or None}
        cambios = True
    elif args.comando:
        raise Fallo("--comando va con --herramienta")
    if args.comando and "{modelo}" not in args.comando:
        raise Fallo("--comando necesita {modelo}, que se reemplaza por el modelo de cada sesión")
    if cambios:
        guardar(carpeta, producto)
        actualizar_estado(carpeta, producto)
    herramienta = producto.get("herramienta") or {}
    print("| Sesión | Modelo | Esfuerzo | Abrir el chat |\n| --- | --- | --- | --- |")
    for sesion in SESIONES:
        nivel = sesion["modelo"]
        print("| %s · %s | %s | %s | %s |" % (sesion["id"], sesion["nombre"], modelo_de(producto, nivel),
                                             ESFUERZO[nivel], abrir_chat(producto, carpeta, nivel) or "—"))
    print("| Orquestador (modo orquestado) | %s | %s | %s |" % (
        modelo_de(producto, "economico"), ESFUERZO["economico"], abrir_chat(producto, carpeta, "economico") or "—"))
    print("\nHerramienta: %s." % ({"claude": "Claude Code", "copilot": "GitHub Copilot CLI"}.get(
        herramienta.get("clave"), herramienta.get("clave")) if herramienta else "sin anotar (`modelos --herramienta "
        "claude|copilot|otra`)"))
    print("Siguiente paso: `siguiente` trae el modelo%s de cada chat." % (
        " y el comando que lo abre" if herramienta else ""))


def texto_consumo(fila):
    partes = []
    if fila.get("costo") is not None:
        partes.append("%s USD" % numero(fila["costo"]))
    if fila.get("creditos") is not None:
        partes.append("%s AI Credits" % numero(fila["creditos"]))
    if fila.get("tokens") is not None:
        partes.append("%s tokens" % numero(fila["tokens"]))
    if fila.get("pasos"):
        partes.append("%d pasos" % fila["pasos"])
    if fila.get("incluye"):
        extra = fila.get("pasadas_incluye") or {}
        partes.append("incluye %s" % ", ".join(nombre_pasada(s, int(p)) for s in fila["incluye"]
                                               for p in extra.get(s) or [0]))
    return ", ".join(partes) or "sin datos"


def total_usd(filas):
    return sum((f.get("costo") or 0) + (f.get("creditos") or 0) * USD_POR_CREDITO for f in filas)


def con_costo(fila):
    return fila.get("costo") is not None or fila.get("creditos") is not None


def texto_total(filas):
    """El total anotado: en USD solo si alguna fila trae costo (si no, "sin dato en USD", nunca 0), con las sesiones
    que no lo traen y los tokens sumados."""
    costeadas = [f for f in filas if con_costo(f)]
    if costeadas:
        texto = "%s USD" % numero(total_usd(costeadas))
        sin_dato = [nombre_consumo(f) for f in filas if not con_costo(f)]
        if sin_dato:
            texto += " (sin dato en USD: %s)" % ", ".join(sin_dato)
    else:
        texto = "sin dato en USD"
    cubiertas = set().union(*[cubre(f, solo_incluye=True) for f in filas if f.get("tokens")])
    tokens = sum(f.get("tokens") or 0 for f in filas  # sin contar dos veces, pasada por pasada (feedback #59)
                 if f["sesion"] == "orquestador" or (f["sesion"], pasada_de(f)) not in cubiertas)
    return texto + (" · %s tokens" % numero(tokens) if tokens else "")


def monto(texto, opcion):
    """Un monto escrito por una persona ('0.40', '$0,40', '1.2 USD'); rechaza el que el shell mutiló con '$'."""
    limpio = str(texto).strip()
    if re.search(r"(bash|zsh|/bin/|->)", limpio) or re.match(r"^-", limpio):
        raise Fallo("%s llegó mutilado (%s): entre comillas dobles el shell expande `$`. Repite el comando con "
                    "comillas simples: %s '0.40'" % (opcion, limpio, opcion))
    sin_moneda = re.sub(r"(?i)(us\$|usd|\$|ai credits?|créditos?|creditos?)", "", limpio).strip()
    if not re.match(r"^\d[\d.,]*$", sin_moneda):
        raise Fallo("%s debe ser un número, no '%s'" % (opcion, limpio))
    return a_numero(sin_moneda)


def cantidad(texto, opcion):
    """Una cantidad entera escrita por una persona: '45000', '45k', '1.2M'."""
    if not re.match(r"^\d[\d.,]*\s*[kKmM]?$", str(texto).strip()):
        raise Fallo("%s debe ser un número (como 45000 o 45k), no '%s'" % (opcion, texto))
    return a_numero(texto)


def cmd_consumo(args):
    carpeta, producto, registro = abrir(args)
    filas = producto.setdefault("consumo", [])
    if not args.sesion:
        if not filas:
            print("Sin consumo anotado.")
        ancho = max([12] + [len(nombre_consumo(f)) for f in filas])
        for fila in filas:
            print("%s %s%s" % (nombre_consumo(fila).ljust(ancho), texto_consumo(fila), " · %s" % fila["modelo"]
                               if fila.get("modelo") else ""))
        if filas:
            print("Total: %s (los AI Credits, a %s USD)" % (texto_total(filas), numero(USD_POR_CREDITO)))
        pendientes = sin_consumo(producto)
        print("Siguiente paso: %s" % ("anotar %s con `consumo --sesion <id> --costo '<USD>'` (opcional)" % ", ".join(
            pendientes) if pendientes else "nada pendiente."))
        return
    rol = args.rol or "autor"
    if rol == "juez":
        if args.sesion not in ("P1", "P2", "P3"):
            raise Fallo("El juez anota su consumo con --sesion P1, P2 o P3 (la puerta que juzgó)")
    elif args.sesion not in SESION and args.sesion != "orquestador":
        raise Fallo("--sesion es una de %s, u orquestador (el chat que lanzó los subagentes)" % ", ".join(SESION))
    elif rol == "revisor" and not con_revision(args.sesion):
        raise Fallo("La sesión %s no pasa por el revisor" % args.sesion)
    pasada = None
    if args.sesion != "orquestador" and rol != "juez":  # cada pasada en su fila (feedback #59): por defecto, la vigente
        vigente_ = pasada_vigente(producto, args.sesion)
        pasada = vigente_
        if args.pasada is not None:
            if not re.match(r"^\d+$", str(args.pasada).strip()) or int(args.pasada) > vigente_:
                raise Fallo("--pasada es 0 (la primera)%s: la sesión %s va en la %s" % (
                    " o el número de una reapertura, hasta %d" % vigente_ if vigente_ else "", args.sesion,
                    "reapertura %d" % vigente_ if vigente_ else "primera pasada"))
            pasada = int(args.pasada)
    elif args.pasada is not None:
        raise Fallo("--pasada va con una sesión: el orquestador anota con --incluye la pasada vigente de cada una")
    chat = (args.chat or "").strip() or None
    if args.chat is not None and args.sesion != "orquestador":
        raise Fallo("--chat va con --sesion orquestador: identifica la fila de ese chat")
    if chat and not re.match(r"^[\w.-]{1,40}$", chat):
        raise Fallo("--chat es un nombre corto, sin espacios (como orq-1)")
    incluye = lista(args.incluye)
    desconocidas = [s for s in incluye if s not in SESION]
    if desconocidas:
        raise Fallo("--incluye lleva sesiones: %s no %s" % (", ".join(desconocidas), "existe" if len(desconocidas) == 1
                                                             else "existen"))
    valores = {"costo": monto(args.costo, "--costo") if args.costo else None,
               "creditos": monto(args.creditos, "--creditos") if args.creditos else None,
               "tokens": int(cantidad(args.tokens, "--tokens")) if args.tokens else None,
               "pasos": int(cantidad(args.pasos, "--pasos")) if args.pasos else None,
               "modelo": (args.modelo or "").strip() or None,
               "incluye": incluye or None}
    if all(valores[c] is None for c in ("costo", "creditos", "tokens")):
        raise Fallo("Anota al menos --costo (USD), --creditos (AI Credits de GitHub Copilot) o --tokens")
    pasadas_incluye = None
    if chat:
        # /cost es acumulado: el mismo chat (el mismo --chat) actualiza su fila y suma sus sesiones nuevas, aunque no
        # comparta ninguna con lo que anotó antes; otro chat va en una fila aparte (feedback #60)
        fila = chats_orquestador(filas).get(chat)
        if fila is not None and incluye:
            valores["incluye"] = list(dict.fromkeys((fila.get("incluye") or []) + incluye))
    elif args.sesion == "orquestador" and incluye:
        # sin --chat (como antes de #60): el que comparte alguna sesión es el mismo chat (feedback #46)
        fila = next((f for f in filas if f["sesion"] == "orquestador" and set(f.get("incluye") or []) & set(incluye)),
                    None)
        if fila is None and any(f["sesion"] == "orquestador" and not f.get("incluye") for f in filas):
            fila = next(f for f in filas if f["sesion"] == "orquestador" and not f.get("incluye"))
        if fila is not None:
            valores["incluye"] = list(dict.fromkeys((fila.get("incluye") or []) + incluye))
    else:
        fila = next((f for f in filas if f["sesion"] == args.sesion and pasada_de(f) == (pasada or 0)
                     and (f.get("rol") or "autor") == rol), None)
    if args.sesion == "orquestador":  # cada fila del orquestador queda con su chat, para la anotación siguiente
        if fila is not None:
            chat = next((c for c, f in chats_orquestador(filas).items() if f is fila), None) or fila.get("chat")
        valores["chat"] = chat or chat_nuevo(filas)
    if incluye:  # cada sesión de --incluye cubre su pasada vigente, sumada a las que la fila ya cubría (feedback #59)
        pares = (cubre(fila, solo_incluye=True) if fila is not None else set()) | {
            (s, pasada_vigente(producto, s)) for s in incluye}
        pasadas_incluye = {s: sorted(p for x, p in pares if x == s) for s in valores["incluye"]}
        pasadas_incluye = {s: p for s, p in pasadas_incluye.items() if p != [0]} or None
    if fila is None:
        fila = {"sesion": args.sesion}
        if pasada is not None:
            fila["pasada"] = pasada
        if rol != "autor":
            fila["rol"] = rol
        filas.append(fila)
    fila.update((clave, valor) for clave, valor in valores.items() if valor is not None)
    if pasadas_incluye:
        fila["pasadas_incluye"] = pasadas_incluye
    fila["fecha"] = ahora()
    guardar(carpeta, producto)
    actualizar_estado(carpeta, producto)
    print("✔ Consumo de %s: %s · total anotado: %s" % (nombre_consumo(fila), texto_consumo(fila), texto_total(filas)))
    pendientes = sin_consumo(producto)
    print("Siguiente paso: %s" % ("falta anotar %s (opcional)." % ", ".join(pendientes) if pendientes
                                  else "`siguiente` muestra por dónde seguir."))


def cmd_triangulacion(args):
    carpeta, producto, registro = abrir(args)
    claves = [h for h in registro.hallazgos.values() if h.get("critico")]
    if not claves:
        print("No hay hallazgos clave registrados (los que llevan --critico).")
        print("Siguiente paso: marca con --critico los hallazgos de los que dependen el puntaje y las puertas.")
        return
    incompletos = sin_busqueda = juntadas = 0
    extractos = set()
    for hallazgo in claves:
        evaluacion = registro.evaluar(hallazgo)
        incompletos += 0 if evaluacion["triangulado"] else 1
        sin_busqueda += 1 if evaluacion["sin_busqueda"] else 0
        print("%s %s · %s · peldaño %d (%s) · %d/%s fuentes independientes y vigentes%s" % (
            "✔" if evaluacion["triangulado"] else "✖", hallazgo["id"], registro.etiqueta(hallazgo),
            evaluacion["peldano"], PELDANOS[evaluacion["peldano"]][0], evaluacion["independientes"],
            producto["criterios"]["fuentes_minimas"], " · en contra: %d" % evaluacion["contra"]
            if evaluacion["contra"] else ""))
        print("    %s" % texto_corto(hallazgo["texto"], 160))
        for falta in evaluacion["faltan"]:
            print("    → %s" % falta)
        por_editor = textos_editor(registro, hallazgo)
        juntadas += 1 if por_editor else 0
        for texto in por_editor:
            print("    · %s" % texto)
        subir = detalle_confianza(registro, hallazgo)  # lo que triangular no resuelve, o lo que le falta (#70)
        subir = [f for f in subir if f not in evaluacion["faltan"]]
        if subir and evaluacion["nivel"] < 3:
            print("    ↑ %spara subir a confianza %s: %s" % (
                "triangulado, pero " if evaluacion["triangulado"] else "además de triangular, ",
                NIVELES[evaluacion["nivel"] + 1], "; ".join(subir)))
        if evaluacion["oficial"]:
            print("    · triangulado por la fuente oficial %s: en políticas, la norma misma basta" % ", ".join(
                evaluacion["oficial"]))
        if hallazgo.get("bloquea"):
            print("    · bloqueante en %s: esa tienda nombra o rechaza la categoría (riesgo de políticas 1)" % ", ".join(
                hallazgo["bloquea"]))
        if evaluacion["triangulado"] and evaluacion["acumuladas"]:
            uno = len(evaluacion["acumuladas"]) == 1
            print("    · %s: %s, solo contexto: no %s, y no hace falta" % (
                ", ".join(evaluacion["acumuladas"]), "dato acumulado" if uno else "datos acumulados",
                "cuenta" if uno else "cuentan"))
        if evaluacion["triangulado"] and evaluacion["no_vigentes"]:
            print("    · %s sin fecha o fuera de la ventana: no %s, y no hace falta" % (
                ", ".join(evaluacion["no_vigentes"]), "cuenta" if len(evaluacion["no_vigentes"]) == 1 else "cuentan"))
        if evaluacion["sin_busqueda"]:
            print("    → regla 4: falta registrar la búsqueda de evidencia en contra (--en-contra S-… o --sin-contra "
                  "\"<qué buscaste en contra>\")")
        de_extracto = [f["id"] for f in registro.fuentes_de(hallazgo.get("fuentes", []) + hallazgo.get(
            "en_contra", [])) if f.get("extracto")]
        if de_extracto:
            extractos.update(de_extracto)
            print("    · %s: %s (no se abrió la página): cuenta%s para la confianza como cualquier fuente; si el "
                  "dato no es puntual y verificable en el extracto, ábrela" % (
                      ", ".join(de_extracto), "extracto de búsqueda" if len(de_extracto) == 1 else
                      "extractos de búsqueda", "" if len(de_extracto) == 1 else "n"))
        manual = hallazgo.get("confianza_manual")
        if manual:
            print("    · confianza bajada a %s: %s" % (manual["nivel"], manual["motivo"]))
    print("\n%d de %d hallazgos clave triangulados (regla 2)%s%s%s." % (
        len(claves) - incompletos, len(claves), " · %d sin la búsqueda en contra (regla 4)" % sin_busqueda
        if sin_busqueda else "", " · %s" % plural(len(extractos), "fuente de extracto de búsqueda",
                                                  "fuentes de extracto de búsqueda") if extractos else "",
        " · %s con fuentes de un mismo editor contadas como un solo autor" % plural(juntadas, "hallazgo")
        if juntadas else ""))
    print("La confianza y la triangulación usan la misma regla de vigencia: una fuente sin fecha o fuera de la ventana "
          "no cuenta para ninguna de las dos, y solo un hallazgo triangulado llega a confianza alta.")
    mapa = cobertura(producto, registro)
    if mapa is not None:
        huecos = sum(1 for filas in mapa.values() for fila in filas if fila[2] == "falta")
        vacios = sum(1 for filas in mapa.values() for fila in filas if fila[2] == "vacio")
        parciales = len(vacios_parciales(registro))
        print("Cobertura: %s sin fuentes ni vacío registrado · %s%s (`cobertura`)." % (
            plural(huecos, "hueco"), plural(vacios, "vacío registrado", "vacíos registrados"),
            " · %s" % plural(parciales, "vacío parcial", "vacíos parciales") if parciales else ""))
    if incompletos or sin_busqueda:
        print("Siguiente paso: consigue lo que falta o deja el hallazgo con su confianza actual y dilo en la "
              "síntesis; nunca lo presentes como confirmado.")
    else:
        print("Siguiente paso: `puntaje --valores d,m,f,r,x` con las anclas de references/puntaje.md.")


def caso(valor, nombre, lleva_fuente, registro, sin_fuente, por_analogia, citas=None):
    """Un supuesto como {pesimista, base, optimista}: acepta un número (igual en los tres) o un objeto. `citas` recibe
    las fuentes de cada caso del supuesto, para el reporte y la puerta 2 (feedback #79 f)."""
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        if lleva_fuente:
            sin_fuente.append(nombre)
        return {"pesimista": float(valor), "base": float(valor), "optimista": float(valor)}
    if not isinstance(valor, dict) or not all(isinstance(valor.get(c), (int, float)) for c in
                                              ("pesimista", "base", "optimista")):
        raise Fallo("El supuesto `%s` debe ser un número o un objeto con pesimista, base y optimista" % nombre)
    if min(valor[c] for c in ("pesimista", "base", "optimista")) < 0:
        raise Fallo("El supuesto `%s` no puede ser negativo" % nombre)
    if lleva_fuente:
        por_caso = fuentes_por_caso(valor, nombre)
        fuentes = fuentes_supuesto(valor)
        faltan = [f for f in fuentes if f not in registro.fuentes]
        if faltan:
            raise Fallo("El supuesto `%s` cita %s, que no existe%s" % (
                nombre, "la fuente %s" % faltan[0] if len(faltan) == 1 else "las fuentes %s" % y_lista(faltan),
                "" if len(faltan) == 1 else "n"))
        vacios = [c for c in CASOS if not por_caso[c]]
        if not fuentes:
            sin_fuente.append(nombre)
        elif vacios:  # la fuente por caso (#79 f): un caso sin la suya deja el supuesto como estimación
            sin_fuente.append("%s (sin fuente en el caso %s)" % (nombre, y_lista(vacios)))
        # por analogía si algún caso se apoya solo en fuentes de los peldaños 3 a 6: una directa lo sostiene (#78 a)
        analogos = [c for c in CASOS if por_caso[c] and min(registro.fuentes[f]["peldano"] for f in por_caso[c]) >= 3]
        if analogos:
            por_analogia.append("%s (%s)" % (nombre, ", ".join(
                "%s, peldaño %d" % (f, registro.fuentes[f]["peldano"])
                for f in dict.fromkeys(f for c in analogos for f in por_caso[c]))))
        if citas is not None and fuentes:
            citas.append(dict({"supuesto": nombre}, **por_caso))
    return {c: float(valor[c]) for c in ("pesimista", "base", "optimista")}


CASOS = ("pesimista", "base", "optimista")


def fuentes_de_valor(fuente):
    """'S-1', 'S-1, S-2' o ['S-1', 'S-2'] → ['S-1', 'S-2'], sin repetir."""
    if isinstance(fuente, (list, tuple)):
        return list(dict.fromkeys(str(f).strip() for f in fuente if str(f).strip()))
    return list(dict.fromkeys(lista(fuente)))


def fuentes_por_caso(valor, nombre="?"):
    """Las fuentes de cada caso de un supuesto (feedback #79 f): {pesimista, base, optimista: [S-…]}. Con la forma de
    siempre (`"fuente": "S-1"`) o varias (#78 a: una lista o separadas por comas), las mismas en los tres casos; con un
    objeto por caso (`"fuente": {"pesimista": "S-1", "base": ["S-2", "S-3"], "optimista": "S-3"}`), las de cada uno."""
    fuente = valor.get("fuente") if isinstance(valor, dict) else None
    if isinstance(fuente, dict):
        otras = [c for c in fuente if c not in CASOS]
        if otras:
            raise Fallo("La fuente por caso del supuesto `%s` lleva pesimista, base y optimista: %s no es un caso" % (
                nombre, y_lista("`%s`" % c for c in otras)))
        return {c: fuentes_de_valor(fuente.get(c)) for c in CASOS}
    comunes = fuentes_de_valor(fuente)
    return {c: list(comunes) for c in CASOS}


def fuentes_supuesto(valor):
    """Las fuentes de un supuesto de los escenarios (feedback #78 a): `"fuente": "S-1"`, como siempre, o varias, en una
    lista (`["S-1", "S-2"]`) o separadas por comas (`"S-1, S-2"`); con una fuente por caso (#79 f), todas."""
    fuente = valor.get("fuente") if isinstance(valor, dict) else None
    if isinstance(fuente, dict):
        return list(dict.fromkeys(f for c in CASOS for f in fuentes_de_valor(fuente.get(c))))
    return fuentes_de_valor(fuente)


def texto_fuentes_casos(cita, casos=CASOS):
    """'pesimista S-1 · base S-2 · optimista S-2 y S-3', o 'S-1 (los tres casos)' si todos citan las mismas."""
    if all(cita.get(c) == cita.get(casos[0]) for c in casos):
        return "%s (%s)" % (y_lista(cita.get(casos[0]) or ["sin fuente"]), "los tres casos" if len(casos) == 3
                            else "los dos casos")
    return " · ".join("%s %s" % (c, y_lista(cita.get(c) or ["sin fuente"])) for c in casos)


RETENCION = ("d1", "d7", "d30")


def dias_activos(d1, d7, d30):
    """Los días que entra, en promedio, alguien en sus primeros 30 días desde que instala (feedback #43): el día de la
    instalación más la retención de cada día, interpolada en línea recta entre D1, D7 y D30. Con instalaciones
    parejas, los usuarios activos diarios de una app nueva son instalaciones del mes ÷ 30 × estos días; no cuenta a los
    que siguen después del día 30, que una app nueva todavía no tiene."""
    total = 1.0
    for dia in range(1, 30):
        if dia <= 7:
            total += d1 + (d7 - d1) * (dia - 1) / 6.0
        else:
            total += d7 + (d30 - d7) * (dia - 7) / 23.0
    return total


def comparable_maduro(registro, valor):
    """Si los usuarios activos diarios (`dau`) se tomaron de una app que ya está en la tienda (su fila de la matriz
    cita esa fuente, el supuesto la nombra con `comparable` o la fuente es un dato acumulado), el texto que la nombra;
    si no, None (feedback #43)."""
    if not isinstance(valor, dict):
        return None
    filas = []
    if valor.get("comparable"):
        fila = registro.competidor(str(valor["comparable"]))
        if fila:
            filas.append(fila)
    fuentes = fuentes_supuesto(valor)
    filas += [c for c in registro.competidores.values() if any(f in c.get("fuentes", []) for f in fuentes)
              and c.get("peldano", 1) <= 3 and c not in filas]
    if filas:
        return "%s, una app que ya está en la tienda" % y_lista(nombre_fila(c) for c in filas)
    acumuladas = [f for f in fuentes if f in registro.fuentes and registro.fuentes[f].get("acumulado")]
    if acumuladas:
        return "%s, %s acumulado desde el lanzamiento" % (y_lista(acumuladas), "un dato" if len(acumuladas) == 1
                                                          else "datos")
    return None


def costos_escenarios(entrada, producto, registro, sin_fuente, por_analogia, citas):
    """Los costos del dueño al mes por caso y de dónde salen: `costos_mes` del JSON (los suyos, sin fuente) o, si no está, los
    costos fijos del encargo más los de operación de la 1h."""
    if entrada.get("costos_mes") is not None:
        return caso(entrada["costos_mes"], "costos_mes", False, registro, sin_fuente, por_analogia, citas), \
            "del archivo de escenarios"
    fijos = float((producto.get("encargo") or {}).get("costos_fijos_mes") or 0)
    operacion = float((producto.get("factibilidad") or {}).get("costos") or 0)
    return dict.fromkeys(CASOS, fijos + operacion), "fijos del encargo%s" % (
        " y de operación de la 1h" if operacion else "")


def cmd_escenarios(args):
    carpeta, producto, registro = abrir(args)
    ruta = Path(args.entrada)
    if not ruta.is_absolute():
        ruta = (carpeta / ruta) if (carpeta / ruta).is_file() else Path(os.path.abspath(str(ruta)))
    entrada = leer_json(ruta)
    if entrada is None:
        raise Fallo("No existe %s" % ruta)
    mercados = entrada.get("mercados") if isinstance(entrada, dict) else None
    if not mercados:
        raise Fallo("%s no tiene `mercados`: mira la plantilla escenarios.json" % ruta)
    casos = ("pesimista", "base", "optimista")
    sin_fuente, por_analogia = [], []
    totales = dict.fromkeys(casos, 0.0)
    usuarios = dict.fromkeys(casos, 0.0)
    filas = []
    modelos = {}  # modelo de monetización → {"base", "sin_fuente"}: lo que aporta cada forma de ingreso

    citas = []  # las fuentes de cada caso de cada supuesto (feedback #79 f)

    def supuestos(valor, nombre, lleva_fuente=True):
        antes = len(sin_fuente)
        resultado = caso(valor, nombre, lleva_fuente, registro, sin_fuente, por_analogia, citas)
        return resultado, sin_fuente[antes:]

    def sumar(modelo, base, faltan):
        datos = modelos.setdefault(modelo, {"base": 0.0, "sin_fuente": []})
        datos["base"] += base
        datos["sin_fuente"] += [f for f in faltan if f not in datos["sin_fuente"]]

    avisos, origen = [], {}
    for mercado in mercados:
        nombre = str(mercado.get("mercado") or "?")
        retencion = mercado.get("retencion")
        instalaciones, sin_instalaciones = None, []
        # las instalaciones nuevas solo cuentan (y piden fuente) si las usa un pago único o la retención
        usa_instalaciones = retencion is not None or mercado.get("dias_uso") is not None or bool(
            mercado.get("aportes")) or any(isinstance(c, dict) and c.get("tipo") == "pago-unico"
                                           for c in mercado.get("compras", []))

        def leer_instalaciones():
            if usa_instalaciones and mercado.get("instalaciones_mes") is not None:
                return supuestos(mercado.get("instalaciones_mes"), "%s.instalaciones_mes" % nombre)
            return None, []

        if mercado.get("dias_uso") is not None:  # una app de uso temporal: se usa unos días y se borra
            if retencion is not None or mercado.get("dau") is not None:
                raise Fallo("`%s` trae `dias_uso` con `retencion` o `dau`: una app de uso temporal se calcula con las "
                            "instalaciones del mes y los días que la usa cada una" % nombre)
            instalaciones, sin_instalaciones = leer_instalaciones()
            if instalaciones is None:
                raise Fallo("`%s.dias_uso` necesita `%s.instalaciones_mes`" % (nombre, nombre))
            dias_uso, sin_dias = supuestos(mercado.get("dias_uso"), "%s.dias_uso" % nombre)
            if min(dias_uso.values()) <= 0 or max(dias_uso.values()) > 30:
                raise Fallo("`%s.dias_uso` son los días que usa la app cada instalación en su mes: entre 1 y 30" % nombre)
            dau = {c: instalaciones[c] * dias_uso[c] / 30.0 for c in casos}
            sin_dau = sin_instalaciones + sin_dias
            origen[nombre] = "temporal"
        elif retencion is not None:  # los usuarios activos de una app nueva salen de sus instalaciones (feedback #43)
            instalaciones, sin_instalaciones = leer_instalaciones()
            if mercado.get("dau") is not None:
                raise Fallo("`%s` trae `dau` y `retencion`: usa uno. Con `retencion` (D1, D7 y D30) e "
                            "`instalaciones_mes`, el script deriva los usuarios activos diarios de una app nueva" % nombre)
            if instalaciones is None:
                raise Fallo("`%s.retencion` deriva los usuarios activos diarios de las instalaciones nuevas: falta "
                            "`%s.instalaciones_mes`" % (nombre, nombre))
            if not isinstance(retencion, dict):
                raise Fallo("`%s.retencion` es un objeto con d1, d7 y d30" % nombre)
            curva, sin_dau = {}, list(sin_instalaciones)
            for dia in RETENCION:
                if retencion.get(dia) is None:
                    raise Fallo("`%s.retencion.%s` hace falta: la proporción de los que instalan que vuelve ese día "
                                "(entre 0 y 1, con su fuente)" % (nombre, dia))
                curva[dia], faltan = supuestos(retencion[dia], "%s.retencion.%s" % (nombre, dia))
                sin_dau += faltan
            for c in casos:
                if not 0 <= curva["d30"][c] <= curva["d7"][c] <= curva["d1"][c] <= 1:
                    raise Fallo("`%s.retencion` va entre 0 y 1 y no sube con los días (D30 ≤ D7 ≤ D1): en el caso %s es "
                                "D1 %s, D7 %s y D30 %s" % (nombre, c, numero(curva["d1"][c]), numero(curva["d7"][c]),
                                                           numero(curva["d30"][c])))
            dau = {c: instalaciones[c] / 30.0 * dias_activos(curva["d1"][c], curva["d7"][c], curva["d30"][c])
                   for c in casos}
            origen[nombre] = "instalaciones"
        else:
            if mercado.get("dau") is None:
                raise Fallo("`%s` necesita `dau` (usuarios activos diarios, con fuente) o `instalaciones_mes` y "
                            "`retencion` (D1, D7 y D30) para derivarlos: en una app nueva, mejor lo segundo" % nombre)
            dau, sin_dau = supuestos(mercado.get("dau"), "%s.dau" % nombre)
            instalaciones, sin_instalaciones = leer_instalaciones()
            origen[nombre] = "dau"
            maduro = comparable_maduro(registro, mercado.get("dau"))
            if maduro:
                origen[nombre] = "comparable"
                avisos.append("%s: los usuarios activos diarios salen de %s. Una app nueva no tiene esa base "
                              "instalada y el caso base queda inflado: derívalos de `instalaciones_mes` y `retencion` "
                              "(D1, D7 y D30, con fuente)" % (nombre, maduro))
        ingresos = dict.fromkeys(casos, 0.0)
        for anuncio in mercado.get("anuncios", []):
            ruta_supuesto = "%s.anuncios.%s" % (nombre, anuncio.get("formato", "?"))
            impresiones, sin_impresiones = supuestos(anuncio.get("impresiones_por_dau"),
                                                     ruta_supuesto + ".impresiones_por_dau")
            ecpm, sin_ecpm = supuestos(anuncio.get("ecpm"), ruta_supuesto + ".ecpm")
            propios = dict((c, dau[c] * impresiones[c] * 30 * ecpm[c] / 1000.0) for c in casos)
            for c in casos:
                ingresos[c] += propios[c]
            sumar("Anuncios · %s" % anuncio.get("formato", "?"), propios["base"], sin_dau + sin_impresiones + sin_ecpm)
        compras = mercado.get("compras", [])
        for compra in compras:
            if compra.get("tipo") not in TIPOS_COMPRA:
                raise Fallo("`%s.compras.%s` necesita `tipo`: pago-unico (se cobra una vez: instalaciones nuevas del "
                            "mes × conversión × precio × (1 − comisión)) o suscripcion (se cobra cada mes a la base "
                            "de pagadores: usuarios del mes × conversión × precio al mes × (1 − comisión))"
                            % (nombre, compra.get("nombre", "?")))
        tipos = {compra["tipo"] for compra in compras}
        sin_dau_mau = []
        if "suscripcion" in tipos:
            if mercado.get("dau_mau") is None:
                raise Fallo("`%s.dau_mau` hace falta para una suscripción: la proporción de los usuarios del mes que "
                            "entra cada día (entre 0 y 1)" % nombre)
            dau_mau, sin_dau_mau = supuestos(mercado.get("dau_mau"), "%s.dau_mau" % nombre)
            if min(dau_mau.values()) <= 0 or max(dau_mau.values()) > 1:
                raise Fallo("`%s.dau_mau` es la proporción de usuarios del mes que entran cada día: va entre 0 y 1"
                            % nombre)
        if "pago-unico" in tipos and instalaciones is None:
            raise Fallo("`%s.instalaciones_mes` hace falta para un pago único: las instalaciones nuevas de cada "
                        "mes (un pago único se cobra una vez, no cada mes a los mismos usuarios)" % nombre)
        for compra in compras:
            ruta_supuesto = "%s.compras.%s" % (nombre, compra.get("nombre", "?"))
            conversion, sin_conversion = supuestos(compra.get("conversion"), ruta_supuesto + ".conversion")
            precio, _ = supuestos(compra.get("precio"), ruta_supuesto + ".precio", False)
            comision = compra.get("comision")
            if not isinstance(comision, (int, float)) or not 0 <= comision < 1:
                raise Fallo("`%s.comision` es la comisión de la tienda como proporción entre 0 y 1 (por ejemplo, 0.15): "
                            "la tasa de tu programa y mercado, con su fuente oficial en `_leeme`" % ruta_supuesto)
            if max(conversion.values()) > 1:
                raise Fallo("`%s.conversion` es una proporción entre 0 y 1 (1 %% = 0.01)" % ruta_supuesto)
            if compra["tipo"] == "suscripcion":
                periodo = compra.get("periodo", "mes")
                if periodo not in PERIODOS:
                    raise Fallo("`%s.periodo` es mes o anio: lo que cubre el precio de la suscripción" % ruta_supuesto)
                propios = dict((c, dau[c] / dau_mau[c] * conversion[c] * precio[c] / PERIODOS[periodo]
                                * (1 - comision)) for c in casos)
                faltan = sin_dau + sin_dau_mau + sin_conversion
            else:
                propios = dict((c, instalaciones[c] * conversion[c] * precio[c] * (1 - comision)) for c in casos)
                faltan = sin_instalaciones + sin_conversion
            for c in casos:
                ingresos[c] += propios[c]
            sumar("%s · %s" % (TIPOS_COMPRA[compra["tipo"]], compra.get("nombre", "?")), propios["base"], faltan)
        for aporte in mercado.get("aportes", []):  # propinas y donaciones: cada persona aporta una vez
            ruta_supuesto = "%s.aportes.%s" % (nombre, aporte.get("nombre", "?"))
            if instalaciones is None:
                raise Fallo("`%s`: un aporte se calcula sobre las instalaciones nuevas, y `%s` no tiene "
                            "`instalaciones_mes`" % (ruta_supuesto, nombre))
            conversion, sin_conversion = supuestos(aporte.get("conversion"), ruta_supuesto + ".conversion")
            monto, _ = supuestos(aporte.get("monto"), ruta_supuesto + ".monto", False)
            comision = aporte.get("comision", 0)
            if not isinstance(comision, (int, float)) or not 0 <= comision < 1 or max(conversion.values()) > 1:
                raise Fallo("`%s`: `conversion` (la proporción de las instalaciones nuevas que aporta) y `comision` "
                            "(0 si el aporte va fuera de la tienda) van entre 0 y 1" % ruta_supuesto)
            propios = dict((c, instalaciones[c] * conversion[c] * monto[c] * (1 - comision)) for c in casos)
            for c in casos:
                ingresos[c] += propios[c]
            sumar("Aporte · %s" % aporte.get("nombre", "?"), propios["base"], sin_instalaciones + sin_conversion)
        for otro in mercado.get("otros", []):  # afiliados, patrocinio, licencias: un ingreso al mes con su fuente
            ruta_supuesto = "%s.otros.%s" % (nombre, otro.get("nombre", "?"))
            propios, faltan = supuestos(otro.get("ingreso_mes"), ruta_supuesto + ".ingreso_mes")
            for c in casos:
                ingresos[c] += propios[c]
            sumar("Otro · %s" % otro.get("nombre", "?"), propios["base"], faltan)
        if not (mercado.get("anuncios") or compras or mercado.get("aportes") or mercado.get("otros")):
            raise Fallo("El mercado %s no tiene `anuncios`, `compras`, `aportes` ni `otros`" % nombre)
        filas.append((nombre, dau, ingresos))
        for c in casos:
            totales[c] += ingresos[c]
            usuarios[c] += dau[c]
    analogia = bool(entrada.get("analogia")) or tipo_de(producto) == "nueva" or bool(por_analogia)
    if analogia:
        totales["pesimista"] *= 1 - AMPLITUD_ANALOGIA
        totales["optimista"] *= 1 + AMPLITUD_ANALOGIA
    rotulos = (["por analogía"] if analogia else []) + (["estimación"] if sin_fuente else [])
    criterios = producto["criterios"]
    moneda = str(entrada.get("moneda") or criterios["moneda"]).upper()
    meta = float(criterios.get("meta_ingresos_mes") or 0)
    necesarios = int(math.ceil(usuarios["base"] * meta / totales["base"])) if meta and totales["base"] > 0 else None
    costos, costos_origen = costos_escenarios(entrada, producto, registro, sin_fuente, por_analogia, citas)
    neto = {c: round(totales[c] - costos[c], 2) for c in casos}
    lista_modelos = [{"nombre": nombre, "base": round(datos["base"], 2), "sin_fuente": datos["sin_fuente"],
                      "viable": datos["base"] > 0 and not datos["sin_fuente"]} for nombre, datos in modelos.items()]
    producto["escenarios"] = {"fecha": ahora(), "moneda": moneda, "pesimista": round(totales["pesimista"], 2),
                              "base": round(totales["base"], 2), "optimista": round(totales["optimista"], 2),
                              "rotulos": rotulos, "dau_base": usuarios["base"], "dau_meta": necesarios,
                              "entrada": str(ruta), "modelos": lista_modelos, "calculo": CALCULO_ESCENARIOS,
                              "dau_origen": origen, "avisos": avisos, "fuentes": citas, "neto": neto,
                              "costos": {c: round(costos[c], 2) for c in casos}, "costos_origen": costos_origen,
                              "supuestos": supuestos_escenarios(mercados)}  # la puerta 2 los compara (#78 d)
    guardar(carpeta, producto)
    actualizar_estado(carpeta, producto)
    print("Escenarios de ingresos al mes, después de la comisión de la tienda (%s)%s" % (
        moneda, " · " + " · ".join(rotulos) if rotulos else ""))
    print("\n| Mercado | DAU base | Pesimista | Base | Optimista |\n| --- | --- | --- | --- | --- |")
    for nombre, dau, ingresos in filas:
        print("| %s | %s%s | %s | %s | %s |" % (nombre, numero(round(dau["base"])), " (de instalaciones y retención)"
                                             if origen.get(nombre) == "instalaciones" else "",
                                             numero(ingresos["pesimista"]), numero(ingresos["base"]),
                                             numero(ingresos["optimista"])))
    print("| **Total** | %s | %s | %s | %s |" % (numero(usuarios["base"]), numero(totales["pesimista"]),
                                               numero(totales["base"]), numero(totales["optimista"])))
    print("| Costos del dueño (%s) | | %s | %s | %s |" % (costos_origen, numero(costos["pesimista"]),
                                                       numero(costos["base"]), numero(costos["optimista"])))
    print("| **Ingreso neto** | | %s | %s | %s |" % (numero(neto["pesimista"]), numero(neto["base"]),
                                                   numero(neto["optimista"])))
    if neto["optimista"] < 0:
        print("⚠ Ni el caso optimista cubre los costos del dueño: es el motivo de descarte K4 de la puerta 2, si los "
              "supuestos citan su fuente. Antes, la 2b prueba otra mezcla de ingresos o menos costos.")
    if analogia:
        print("\nPor analogía: el rango se abre (pesimista × %s y optimista × %s sobre la suma de los mercados)%s."
              % (numero(1 - AMPLITUD_ANALOGIA), numero(1 + AMPLITUD_ANALOGIA),
                 "; supuestos de análogos: " + "; ".join(por_analogia) if por_analogia else ""))
    if sin_fuente:
        print("⚠ Estimación: supuestos sin fuente: %s" % ", ".join(sin_fuente))
    por_caso = [c for c in citas if not all(c[x] == c["base"] for x in CASOS)]
    if por_caso:  # una fuente por caso (feedback #79 f)
        print("· Fuentes por caso: %s." % "; ".join("%s: %s" % (c["supuesto"], texto_fuentes_casos(c))
                                                   for c in por_caso))
    for aviso in avisos:
        print("⚠ %s." % aviso)
    if "temporal" in origen.values():
        print("· App de uso temporal: usuarios activos diarios = instalaciones del mes × días de uso ÷ 30; cada usuario "
              "deja su ingreso durante su ventana de uso, no por la retención.")
    if "instalaciones" in origen.values():
        print("· Usuarios activos diarios de una app nueva: instalaciones del mes ÷ 30 × los días que entra cada una en "
              "sus primeros 30 días (1 + la retención de cada día, entre D1, D7 y D30).")
    print("\nFormas de ingreso de la mezcla (✔ con todos sus supuestos citados; sin fuente quedan como estimación, que "
          "no descarta). Anuncios: usuarios activos diarios × impresiones × 30 × eCPM ÷ 1000; pago único: instalaciones "
          "nuevas del mes × conversión × precio × (1 − comisión); suscripción: usuarios del mes × conversión × precio "
          "al mes × (1 − comisión); aporte: instalaciones nuevas × conversión × monto × (1 − comisión):")
    for modelo in lista_modelos:
        print("  %s %s · %s %s al mes en el caso base%s" % (
            "✔" if modelo["viable"] else "✖", modelo["nombre"], numero(modelo["base"]), moneda,
            "" if modelo["viable"] else " · " + motivo_modelo(modelo)))
    if not meta:
        print("\nSin meta de ingresos: es opcional y nunca decide una puerta.")
    elif necesarios is None:
        print("\nMeta (referencial): el escenario base no genera ingresos, así que no se puede calcular cuántos "
              "usuarios hacen falta.")
    else:
        print("\nMeta (referencial, nunca decide una puerta): %s %s al mes → el escenario base %s (%s). Para llegar "
              "hacen falta %s usuarios activos diarios; el base supone %s." % (
                  numero(meta), moneda, "la alcanza" if totales["base"] >= meta else "no la alcanza",
                  numero(totales["base"]), numero(necesarios), numero(usuarios["base"])))
    print("Siguiente paso: copia la tabla y los modelos a 02-estrategia.md con sus rótulos y cierra con "
          "`cerrar --sesion 2b`.")


def formas_ingreso(producto):
    return (producto.get("ingresos") or {}).get("formas") or []


def cmd_ingresos(args):
    """La mezcla de ingresos de la 2b: cada forma con su momento del recorrido; su estado legal lo da la 2c."""
    carpeta, producto, registro = abrir(args)
    formas = formas_ingreso(producto)
    if not (args.forma or args.id):
        for forma in formas:
            print("%s · %s (%s) · %s · legal: %s%s" % (
                forma["id"], forma["nombre"], FAMILIAS_INGRESO[forma["familia"]], forma["momento"],
                ESTADOS_LEGALES.get(forma.get("legal"), "sin revisar"),
                " (%s)" % forma["condicion"] if forma.get("condicion") else ""))
        print("Siguiente paso: %s" % ("registra la mezcla con `ingresos --forma …` en la 2b." if not formas else
                                      "la 2c revisa cada forma con `cumplimiento --elemento I-…`."))
        return
    if not (cerrada(producto, "0") and not cerrada(producto, "2b") and disponible(
            producto, decisiones(carpeta), "2b")):
        raise Fallo("La mezcla de ingresos la registra la sesión 2b abierta (después de la puerta 1)")
    datos = producto.setdefault("ingresos", {"formas": []})
    if args.id:
        forma = next((f for f in formas if f["id"] == args.id), None)
        if not forma or not args.quitar:
            raise Fallo("Con --id I-… va --quitar%s" % ("" if forma else (": %s no existe" % args.id)))
        datos["formas"] = [f for f in formas if f["id"] != args.id]
        datos["quitadas"] = sorted(set(datos.get("quitadas") or []) | {args.id})  # su ID no se vuelve a usar
        guardar(carpeta, producto)
        print("✔ %s quitada de la mezcla" % args.id)
        return
    faltan = [o for o, v in (("--familia", args.familia), ("--momento", args.momento)) if not v]
    if faltan:
        raise Fallo("Una forma de ingreso lleva %s: de qué familia es y en qué momento del recorrido aparece" %
                    y_lista(faltan))
    fuentes = ids_existentes(lista(args.fuentes), registro.fuentes, "esta fuente")
    usados = [f["id"] for f in formas] + list(datos.get("quitadas") or [])
    identificador = "I-%d" % (max([int(i[2:]) for i in usados] or [0]) + 1)
    datos["formas"].append({"id": identificador, "nombre": args.forma.strip(), "familia": args.familia,
                            "momento": args.momento.strip(), "tiendas": lista(args.tiendas),
                            "paises": [p.upper() for p in lista(args.paises)], "fuentes": fuentes, "legal": None,
                            "fecha": ahora()})
    guardar(carpeta, producto)
    actualizar_estado(carpeta, producto)
    print("✔ %s · %s (%s) · aparece: %s" % (identificador, args.forma.strip(), FAMILIAS_INGRESO[args.familia],
                                            args.momento.strip()))
    vetadas = (producto.get("encargo") or {}).get("ingresos_vetados")
    if vetadas:
        print("· El dueño vetó: %s. Si esta forma es una de ellas, quítala (`ingresos --id %s --quitar`)." % (
            vetadas, identificador))
    print("Siguiente paso: súmala a los escenarios (escenarios.json) y la 2c le da su estado legal.")


def elementos_diseno(producto, registro):
    """Lo que la matriz de cumplimiento de la 2c revisa: cada diferenciador y cada forma de ingreso."""
    return sorted(registro.diferenciadores) + [f["id"] for f in formas_ingreso(producto)]


def matriz_legal(producto):
    """{elemento: la última fila de la matriz de cumplimiento}."""
    return {fila["elemento"]: fila for fila in producto.get("cumplimiento") or []}


def sin_revision_legal(producto, registro):
    matriz = matriz_legal(producto)
    return [e for e in elementos_diseno(producto, registro) if e not in matriz]


def no_permitidas_en_mvp(producto, datos_prd):
    """Las funcionalidades del MVP que usan un diferenciador o una forma de ingreso «no permitida»."""
    matriz = matriz_legal(producto)
    return ["%s usa %s" % (f["id"], y_lista(e for e in f["diferenciadores"] + f.get("ingresos", [])
                                            if (matriz.get(e) or {}).get("estado") == "no"))
            for f in datos_prd["funciones"] if f["mvp"] and any(
                (matriz.get(e) or {}).get("estado") == "no" for e in f["diferenciadores"] + f.get("ingresos", []))]


def faltas_privacidad(carpeta, registro):
    """Cada dato y cada SDK de la tabla «Datos y SDKs» del PRD tienen que aparecer en la política de privacidad."""
    datos = prd(carpeta, registro)["datos"]
    if datos is None:
        return ["04-prd.md no tiene la tabla «Datos y SDKs»"]
    politica = normal(leer_md(carpeta, "04-legal/privacidad.md"))
    ausentes = [d for d in datos if normal(d) not in ("ninguno", "ninguna") and normal(d) not in politica]
    return ["la política de privacidad no nombra %s, que el PRD recoge o integra (cada dato y cada SDK, por su "
            "nombre)" % y_lista("«%s»" % d for d in ausentes)] if ausentes else []


def cmd_cumplimiento(args):
    """La matriz legal de la 2c y la comprobación de la política de privacidad contra el PRD."""
    carpeta, producto, registro = abrir(args)
    if args.privacidad:
        faltan = faltas_privacidad(carpeta, registro)
        if faltan:
            raise Fallo("%s. Corrige 04-legal/privacidad.md y vuelve a correr `cumplimiento --privacidad`" %
                        "; ".join(faltan))
        print("✔ La política de privacidad nombra cada dato y cada SDK del PRD.")
        print("Siguiente paso: `cerrar --sesion 4b`.")
        return
    matriz = matriz_legal(producto)
    if not args.elemento:
        for elemento in elementos_diseno(producto, registro):
            fila = matriz.get(elemento)
            print("%s · %s%s%s" % (elemento, ESTADOS_LEGALES[fila["estado"]] if fila else "sin revisar",
                                   " · %s" % fila["condicion"] if fila and fila.get("condicion") else "",
                                   " · revisión de un abogado recomendada" if fila and fila.get("abogado") else ""))
        for elemento, fila in matriz.items():
            if elemento not in elementos_diseno(producto, registro):
                print("%s · %s" % (elemento, ESTADOS_LEGALES[fila["estado"]]))
        print("Siguiente paso: cada diferenciador y cada forma de ingreso con `cumplimiento --elemento … --estado …`.")
        return
    if not (cerrada(producto, "0") and not cerrada(producto, "2c") and disponible(producto, decisiones(carpeta), "2c")):
        raise Fallo("La matriz de cumplimiento la registra legal con la sesión 2c abierta (después de la 2a y la 2b)")
    elemento = args.elemento.strip()
    if re.fullmatch(r"[DI]-\d+", elemento) and elemento not in elementos_diseno(producto, registro):
        raise Fallo("No existe %s entre los diferenciadores y las formas de ingreso" % elemento)
    if not args.estado:
        raise Fallo("Falta --estado permitida|condiciones|no")
    fuentes = ids_existentes(lista(args.fuentes), registro.fuentes, "esta fuente")
    if not fuentes:
        raise Fallo("El estado legal cita su fuente oficial (--fuentes S-…): la política de la tienda o la ley")
    if args.estado != "permitida" and len((args.condicion or "").strip()) < 10:
        raise Fallo("Con %s, --condicion dice %s" % (ESTADOS_LEGALES[args.estado], "la condición o la mitigación, "
                                                     "que entra como requisito del PRD" if args.estado == "condiciones"
                                                     else "qué lo prohíbe y dónde"))
    fila = {"elemento": elemento, "estado": args.estado, "tiendas": lista(args.tiendas),
            "paises": [p.upper() for p in lista(args.paises)], "condicion": (args.condicion or "").strip(),
            "fuentes": fuentes, "abogado": bool(args.abogado), "fecha": ahora()}
    producto["cumplimiento"] = [f for f in producto.get("cumplimiento") or [] if f["elemento"] != elemento] + [fila]
    for forma in formas_ingreso(producto):
        if forma["id"] == elemento:
            forma["legal"], forma["condicion"] = args.estado, fila["condicion"]
    guardar(carpeta, producto)
    actualizar_estado(carpeta, producto)
    print("✔ %s: %s%s%s" % (elemento, ESTADOS_LEGALES[args.estado], " · %s" % fila["condicion"] if fila["condicion"]
                            else "", " · revisión de un abogado recomendada" if args.abogado else ""))
    if args.estado == "no":
        print("· No entra al MVP. Si era una forma de ingreso y ninguna queda permitida, es el motivo K6 de la puerta 2.")
    elif args.estado == "condiciones":
        print("· Entra al MVP con su condición como requisito del PRD (checklist legal).")
    pendientes = sin_revision_legal(producto, registro)
    print("Siguiente paso: %s" % ("falta %s." % y_lista(pendientes) if pendientes else "`cerrar --sesion 2c`."))


def cmd_validacion(args):
    carpeta, producto, registro = abrir(args)
    filas = hipotesis(carpeta, registro)
    for fila in filas or []:
        print("%s · %s · confianza %s%s%s" % (
            fila["id"], fila["veredicto"] or "sin veredicto", NIVELES[fila["nivel"]],
            " · " + fila["diferenciador"] if fila["diferenciador"] else "",
            " · la más riesgosa" + (" (%s)" % fila["metrica"] if fila["metrica"] else " (sin métrica ni umbral)")
            if fila["riesgosa"] else ""))
    problemas = problemas_validacion(filas, registro.principal())
    for problema in problemas:
        print("✖ %s" % problema)
    if problemas:
        print("Siguiente paso: corrige la tabla de 03-validacion.md y vuelve a correr `validacion`.")
    else:
        refutadas = [fila["id"] for fila in filas if fila["veredicto"] == "refutada"]
        print("✔ %d hipótesis, tabla completa%s." % (len(filas), "; refutadas: " + ", ".join(refutadas)
                                                     if refutadas else ""))
        print("Siguiente paso: `cerrar --sesion 3`.")


def cmd_trazabilidad(args):
    carpeta, producto, registro = abrir(args)
    datos = prd(carpeta, registro)
    if not datos["existe"] or not datos["funciones"]:
        raise Fallo("04-prd.md no tiene la tabla de funcionalidades (ID, Funcionalidad, MVP, Hallazgos, "
                    "Diferenciador, Métrica, Alcance, Impacto, Semanas, Hipótesis)")
    mvp = [f for f in datos["funciones"] if f["mvp"]]
    for funcion in sorted(datos["funciones"], key=lambda f: -(f["rice"] or 0)):
        rice = numero(funcion["rice"]) if funcion["rice"] is not None else "— (faltan alcance, impacto o semanas)"
        print("%s %s%s · RICE %s · %s · %s · %s" % (
            "✖" if funcion["faltas"] else "✔", funcion["id"], " (MVP)" if funcion["mvp"] else "", rice,
            plural(funcion["semanas"], "semana"), plural(funcion["aceptacion"], "criterio de aceptación",
                                                       "criterios de aceptación"),
            "; ".join(funcion["faltas"]) or ", ".join(
                funcion["hallazgos"] + funcion["diferenciadores"] + funcion["metricas"])))
    trazadas = [f for f in mvp if not f["faltas"]]
    principal = registro.principal()
    print("\nTrazabilidad del MVP: %d de %d funcionalidades (%d %%) · %s de %s" % (
        len(trazadas), len(mvp), round(100.0 * len(trazadas) / len(mvp)) if mvp else 0,
        plural(sum(f["semanas"] for f in mvp), "semana"), numero(float(producto["criterios"]["presupuesto_semanas"]
                                                                       or 0))))
    sin_criterios = criterios_sin_aceptacion(mvp)
    print("%s Criterios de aceptación: %d de %d funcionalidades del MVP%s" % (
        "✖" if sin_criterios else "✔", len(mvp) - len(sin_criterios), len(mvp),
        " · sin criterios: %s (en «Historias de usuario», debajo de «Criterios de aceptación»)" % ", ".join(
            sin_criterios) if sin_criterios else " · %s" % plural(sum(f["aceptacion"] for f in mvp), "criterio")))
    if not principal:
        print("✖ No hay un diferenciador principal registrado (`diferenciador … --principal`).")
    elif not any(principal["id"] in f["diferenciadores"] for f in mvp):
        print("✖ El diferenciador principal (%s) no está en ninguna funcionalidad del MVP." % principal["id"])
    else:
        print("✔ El diferenciador principal (%s) está en el MVP." % principal["id"])
    print("El RICE lo calcula el script: alcance × impacto × confianza de los hallazgos (alta 100 %, media 80 %, "
          "baja 50 %) ÷ semanas.")
    print("Siguiente paso: %s" % ("`cerrar --sesion 4`." if mvp and len(trazadas) == len(mvp)
                                  else "completa lo que falta en 04-prd.md y vuelve a correr `trazabilidad`."))


def cmd_cerrar(args):
    carpeta, producto, registro = abrir(args)
    if args.sesion not in SESION:
        raise Fallo("No existe la sesión '%s'. Las que hay: %s" % (args.sesion, ", ".join(SESION)))
    linea = linea_de_sesion(args.sesion)
    datos_previos = producto["sesiones"].get(args.sesion) or {}
    correccion = bool(datos_previos.get("correccion"))
    uso = {}
    for clave in ("busquedas", "lecturas"):
        valor = getattr(args, clave)
        if valor is not None:
            if args.sesion not in CON_PRESUPUESTO and args.sesion != "0":
                raise Fallo("--busquedas y --lecturas son de una sesión que busca: el triaje de la 0 y las que tienen "
                            "presupuesto (%s)" % ", ".join(CON_PRESUPUESTO))
            if not re.match(r"^\d+$", valor.strip()):
                raise Fallo("--%s es un número entero: lo que usó la línea en esta pasada (desde que se abrió o se "
                            "reabrió la sesión)" % clave)
            uso[clave] = int(valor)
    if args.raiz:
        fijar_raiz(carpeta, producto, args.raiz)  # solo queda guardada si la sesión cierra
    if cerrada(producto, args.sesion):
        raise Fallo("La sesión %s ya está cerrada%s." % (args.sesion, "; espera su revisión" if estado_revision(
            producto, args.sesion) == "pendiente" else ""))
    faltan = pendientes_de(carpeta, producto, registro, args.sesion)
    if faltan:
        raise Fallo("La sesión %s · %s todavía no se puede cerrar:\n  - %s" % (
            args.sesion, SESION[args.sesion]["nombre"], "\n  - ".join(faltan)))
    datos_sesion = producto["sesiones"].setdefault(args.sesion, {})
    datos_sesion["cerrada"] = ahora()
    datos_sesion["tipo"] = tipo_de(producto)  # con qué tipo de idea trabajó: si cambia después, queda a revisar
    pasada = None
    if correccion:  # la corrección del revisor es la misma pasada, sin presupuesto nuevo: lo usado se suma
        datos_sesion.pop("correccion", None)
        if datos_sesion.get("revision"):
            datos_sesion["revision"]["estado"] = "pendiente"  # vuelve al revisor, para su segunda ronda
        anterior = next((p for p in reversed(datos_sesion.get("pasadas") or [])
                         if p["reapertura"] == pasada_vigente(producto, args.sesion)), None)
        if uso and anterior:
            uso = {clave: int(anterior.get(clave) or 0) + uso.get(clave, 0) for clave in ("busquedas", "lecturas")}
    if uso:  # la sesión 0: el triaje, con su tope de búsquedas y sin uno de lecturas (feedback #72 i)
        pasada = registrar_pasada(producto, args.sesion, uso, PRESUPUESTO_TRIAJE if args.sesion == "0" else None)
    invalidar_juicios(producto, args.sesion)
    guardar(carpeta, producto)
    siguiente = actualizar_estado(carpeta, producto)
    print("✔ Sesión %s · %s cerrada%s" % (args.sesion, SESION[args.sesion]["nombre"], " (corregida)" if correccion
                                         else ""))
    if con_revision(args.sesion):
        print("· Le toca al revisor: hasta su revisión, lo que depende de ella espera.")
    if pasada and args.sesion == "0":
        print("· Triaje del tipo de idea: %s." % texto_pasada(pasada).replace(" en la primera pasada", ""))
        if pasada["busquedas"] > PRESUPUESTO_TRIAJE["busquedas"]:
            print("⚠ El triaje se pasó de sus %d búsquedas: dilo en 00-idea.md. Lo que falte lo investigan las "
                  "líneas, con su presupuesto." % PRESUPUESTO_TRIAJE["busquedas"])
    elif pasada:
        print("· Presupuesto usado por %s: %s." % ("la línea %s" % linea if linea else "la sesión %s" % args.sesion,
                                                   texto_pasada(pasada)))
        if any(pasada[clave] > pasada["presupuesto"][clave] for clave in ("busquedas", "lecturas")):
            print("⚠ Esta pasada se pasó de su presupuesto: dilo en el entregable; el revisor y el juez lo ven.")
    if args.sesion == "2a":
        print("· Nota del valor agregado: %d de 5 (ordena la cartera; nunca descarta)." % nota_valor(registro))
    actualizar_tablero(carpeta, producto)
    print("\n" + siguiente)


# ---------------------------------------------------------------------------------------------------------------
# Modo orquestado (references/orquestacion.md): `siguiente --json` da el paso en una línea de JSON, para que el chat
# orquestador decida sin interpretar texto. El mismo diseño que hb-performance: un subagente por sesión con el modelo
# de su nivel, en paralelo lo que se puede, y una parada en cada puerta, donde decide el usuario en su terminal.

FORMATO_JSON = 1


def alias_subagente(producto, nivel):
    """El alias de familia para un subagente de Claude Code (haiku, sonnet, opus o fable), según el modelo del nivel;
    None si es de otro proveedor (el orquestador usa el equivalente de su herramienta)."""
    for palabra in re.split(r"[\s_.-]+", modelo_de(producto, nivel).lower()):
        if palabra in FAMILIAS_CLAUDE:
            return palabra
    return None


def paso_de(producto, tipo, rol, nivel, texto, **extra):
    """Un paso para un subagente: su rol, su modelo y su esfuerzo (references/orquestacion.md)."""
    return dict({"tipo": tipo, "quien": "subagente", "requiere_persona": False, "rol": rol,
                 "rol_nombre": nombre_rol(rol), "nivel": nivel, "modelo": modelo_de(producto, nivel),
                 "esfuerzo": ESFUERZO[nivel], "subagente": {"modelo": alias_subagente(producto, nivel),
                                                            "esfuerzo": ESFUERZO_CLI[ESFUERZO[nivel]]},
                 "texto": texto}, **extra)


def paso_sesion(carpeta, producto, sesion):
    datos = SESION[sesion]
    sesion_datos = producto["sesiones"].get(sesion) or {}
    return paso_de(producto, "sesion", datos["roles"][0], datos["modelo"], texto_sesion(carpeta, producto, sesion),
                   requiere_persona=sesion == "0" and not modo_autonomo(producto), sesion=sesion,
                   nombre=datos["nombre"], roles=list(datos["roles"]), referencia=datos["lee"],
                   reapertura=int(sesion_datos.get("reaperturas") or 0),
                   correccion=bool(sesion_datos.get("correccion")))


def datos_orquestador(carpeta, producto=None):
    """El chat orquestador: el nivel económico, con esfuerzo bajo (solo corre producto.py y lanza subagentes)."""
    nivel = "economico"
    modelo = modelo_de(producto or {}, nivel)
    return {"modelo": modelo, "esfuerzo": ESFUERZO[nivel],
            "abrir": "cd %s && claude --model %s --effort %s" % (shlex.quote(str(carpeta.parent)), id_modelo(
                modelo, "claude"), ESFUERZO_CLI[ESFUERZO[nivel]])}


def siguiente_json(carpeta):
    """El paso siguiente como datos: {formato, tipo, quien, requiere_persona, motivo, pasos, en_paralelo, avisos,
    costo, …}. `tipo` es sesion (autores y revisores, en paralelo), juicio (el juez), decision (el modo autónomo: el
    orquestador aplica el veredicto del juez), puerta (el modo guiado: decide el dueño) o fin."""
    base = {"formato": FORMATO_JSON, "skill": VERSION, "carpeta_skill": str(Path(GUION).parent.parent),
            "carpeta": str(carpeta), "estado": str(carpeta / "estado.md"), "orquestador": datos_orquestador(carpeta)}
    if not (carpeta / "producto.json").exists():
        archivadas = ideas_archivadas(carpeta)
        if archivadas:
            return dict(base, tipo="fin", quien="nadie", requiere_persona=False, pasos=[], titulo="sin idea activa",
                        motivo="No hay ninguna idea activa; archivadas: %s. Reabrir una o empezar otra lo decide el "
                               "dueño." % ", ".join(r.name for r in archivadas))
        producto = {"modelos": {}, "sesiones": {}, "criterios": dict(CRITERIOS_DEFECTO)}
        paso = paso_sesion(carpeta, producto, "0")
        paso["texto"] = ("Usa hb-product: <pedido del usuario, tal cual>. Haz todas las preguntas del encargo en una "
                         "sola tanda. Carpeta: %s. No hagas commit ni push." % carpeta)
        # modo autónomo: la sesión 0 no pregunta; lo que falta va a «Supuestos sin confirmar» de 00-idea.md
        paso["texto_autonomo"] = ("Usa hb-product en modo autónomo, sin preguntas: <la descripción del usuario, tal "
                                  "cual, o la ruta del archivo que la trae>. No hagas la entrevista: toma lo que diga "
                                  "la descripción, lo que falte va en «Supuestos sin confirmar» de 00-idea.md, con el "
                                  "valor que elegiste y por qué, y registra `criterio --clave modo --valor autonomo`. "
                                  "Carpeta: %s. No hagas commit ni push." % carpeta)
        return dict(base, tipo="sesion", quien="subagente", requiere_persona=True, titulo="sesión 0 · encargo",
                    motivo="la sesión 0 entrevista al dueño en una sola tanda: el subagente devuelve sus preguntas y el "
                           "orquestador se las hace (en el modo autónomo, usa texto_autonomo)",
                    pasos=[paso], en_paralelo=False, avisos=[], costo=None)
    with bloqueo(carpeta):
        producto = cargar(carpeta)
        registro = Registro(carpeta, producto["criterios"])
        actualizar_estado(carpeta, producto)
    avisos = avisos_siguiente(carpeta, producto, registro)
    consumo = producto.get("consumo") or []
    costo = {"sin_anotar": sin_consumo(producto), "anotado": texto_total(consumo) if consumo else None,
             "comando_sesion": orden("consumo --sesion <id> --tokens '<tokens>' --pasos '<pasos>' --modelo "
                                     "'<modelo>'", carpeta),
             "sin_orquestador": sin_orquestador(producto), "comando_orquestador": comando_orquestador(carpeta, producto),
             "recordatorio": recordatorio_costo(carpeta, producto),
             "chat": chat_anterior(consumo) or chat_nuevo(consumo), "chat_nuevo": chat_nuevo(consumo),
             "orquestador_anotado": any(f["sesion"] == "orquestador" for f in consumo)}
    base.update(titulo="%s (idea %s)" % (producto["nombre"], texto_tipo(producto)), avisos=avisos, costo=costo,
                reporte=str(carpeta / REPORTE), orquestador=datos_orquestador(carpeta, producto),
                modo=producto["criterios"].get("modo", "guiado"))
    if producto.get("archivo"):
        return dict(base, tipo="fin", quien="nadie", requiere_persona=False, pasos=[],
                    motivo="la idea está archivada (%s). Repite el recordatorio de /cost (costo.recordatorio) en el "
                           "mensaje final" % producto["archivo"].get("por", ""))
    abiertas = sesiones_abiertas(carpeta, producto)
    revisiones = revisiones_pendientes(producto)
    if abiertas or revisiones:
        pasos_ = [dict(paso_sesion(carpeta, producto, s), plano="primero") for s in abiertas]
        pasos_ += [paso_de(producto, "revision", "revisor", NIVEL_REVISOR, texto_revision(carpeta, producto, s),
                           sesion=s, nombre=SESION[s]["nombre"], plano="primero") for s in revisiones]
        return dict(base, tipo="sesion", quien="subagente", requiere_persona=pasos_[0]["requiere_persona"],
                    plano="primero",
                    motivo="lanza un subagente por paso (autores y revisores), todos en un solo mensaje y en primer "
                           "plano: tu turno sigue mientras corren; espera a que terminen todos, anota el consumo de "
                           "cada uno con lo que trae su resultado y vuelve a pedir el paso",
                    pasos=pasos_, en_paralelo=len(pasos_) > 1)
    numero_puerta = puerta_pendiente(carpeta, producto)
    if numero_puerta:
        juicio = juicio_vigente(producto, numero_puerta)
        if not juicio:
            paso = paso_de(producto, "juicio", "juez", NIVEL_JUEZ, texto_juez(carpeta, producto, numero_puerta),
                           puerta=numero_puerta, nombre=PUERTAS[numero_puerta],
                           rubrica=[{"id": c, "texto": texto_criterio(c)} for c in claves_rubrica(numero_puerta)])
            return dict(base, tipo="juicio", quien="subagente", requiere_persona=False, pasos=[paso],
                        en_paralelo=False,
                        motivo="puerta %d: lanza al juez en un subagente con el modelo alto; cuando registre el juicio, "
                               "vuelve a pedir el paso" % numero_puerta)
        texto = "\n".join(lineas_juicio(juicio))
        if modo_autonomo(producto):
            paso = {"tipo": "decision", "quien": "orquestador", "requiere_persona": False, "puerta": numero_puerta,
                    "veredicto": juicio["veredicto"], "comando": orden("decidir --puerta %d --juez" % numero_puerta,
                                                                      carpeta), "texto": texto}
            return dict(base, tipo="decision", quien="orquestador", requiere_persona=False, pasos=[paso],
                        motivo="modo autónomo: corre pasos[0].comando (aplica el veredicto del juez) y vuelve a pedir "
                               "el paso. Nunca otro comando de decidir")
        paso = {"tipo": "puerta", "quien": "usuario", "requiere_persona": True, "donde": "terminal",
                "puerta": numero_puerta, "nombre": PUERTAS[numero_puerta], "veredicto": juicio["veredicto"],
                "juicio": texto_juicio(juicio), "opciones": opciones_decision(numero_puerta, carpeta, producto, juicio),
                "texto": texto}
        return dict(base, tipo="puerta", quien="usuario", requiere_persona=True, pasos=[paso], donde="terminal",
                    motivo="puerta %d: arriba, el recordatorio de /cost (costo.recordatorio); después, el juicio. La "
                           "decisión es del dueño: corre el comando en su terminal y escribe «continúa». El "
                           "orquestador nunca corre decidir en el modo guiado" % numero_puerta)
    return dict(base, tipo="fin", quien="nadie", requiere_persona=False, pasos=[],
                motivo="el proceso cerró: el PRD y los documentos legales están aprobados; la construcción la hace "
                       "hb-implement. Repite el recordatorio de /cost "
                       "(costo.recordatorio) en el mensaje final")


def cmd_siguiente(args):
    carpeta = resolver_carpeta(args)
    if args.json:
        try:
            datos = siguiente_json(carpeta)
        except Fallo as fallo:
            print(json.dumps({"formato": FORMATO_JSON, "skill": VERSION, "tipo": "error", "quien": "usuario",
                              "requiere_persona": True, "motivo": str(fallo), "pasos": []}, ensure_ascii=False))
            raise SystemExit(1)
        print(json.dumps(datos, ensure_ascii=False))
        return
    if not (carpeta / "producto.json").exists():
        archivadas = ideas_archivadas(carpeta)
        if archivadas:
            print("No hay ninguna idea activa en %s. Ideas archivadas:" % carpeta)
            for ruta in archivadas:
                archivo = (leer_json(ruta / "producto.json") or {}).get("archivo") or {}
                print("  - %s: %s" % (ruta.name, archivo.get("motivo", "sin motivo")))
            print("Siguiente paso: `reabrir --idea <nombre>` recupera una; `nuevo --nombre \"<nombre>\"` empieza "
                  "otra.")
        else:
            print("No hay ninguna idea en %s.\nSiguiente paso: la sesión 0 crea la carpeta con `nuevo --nombre "
                  "\"<nombre>\" --meta <ingresos al mes> --semanas <presupuesto>`." % carpeta)
        return
    with bloqueo(carpeta):
        producto = cargar(carpeta)
        print(con_color(actualizar_estado(carpeta, producto)))


def cmd_estado(args):
    carpeta = resolver_carpeta(args)
    with bloqueo(carpeta):
        producto = cargar(carpeta)
        registro = Registro(carpeta, producto["criterios"])
        siguiente = actualizar_estado(carpeta, producto)
    print(re.sub(r"\*\*", "", texto_resumen(carpeta, producto, registro)))
    print("\n" + con_color(siguiente))


# ---------------------------------------------------------------------------------------------------------------
# Migración de una idea de 0.2.0 (references/puertas.md · Migración)

CRITERIOS_0_2 = ("puntaje_minimo", "puntaje_minimo_nueva", "analogos_minimos", "meta_obligatoria", "dias_descarte")
RENOMBRADOS_0_2 = (("01-investigacion/monetizacion.md", "01-investigacion/ingresos.md"),
                   ("01-investigacion/politicas.md", "01-investigacion/legal.md"))


def migrar_idea(carpeta):
    """Pasa una idea de formato 1 (0.2.0) al formato 2. Devuelve qué hizo, o '' si ya estaba al día. Conserva toda la
    investigación y el historial de decisiones (con las reglas de su momento); la idea se reevalúa desde la puerta 1:
    las líneas ya cerradas pasan por el revisor, la 1h es nueva y la 1f vuelve a puntuar con los criterios nuevos."""
    ruta = carpeta / "producto.json"
    producto = leer_json(ruta)
    if producto is None or producto.get("formato", 1) >= FORMATO:
        return ""
    hecho = []
    for viejo, nuevo in RENOMBRADOS_0_2:
        if (carpeta / viejo).exists() and not (carpeta / nuevo).exists():
            (carpeta / viejo).rename(carpeta / nuevo)
            hecho.append("%s → %s" % (viejo, nuevo))
    guardado = {"desde": producto.get("version") or "0.2.0", "fecha": ahora()}
    criterios = producto.setdefault("criterios", {})
    guardado["criterios"] = {c: criterios.pop(c) for c in CRITERIOS_0_2 if c in criterios}
    for clave, valor in CRITERIOS_DEFECTO.items():
        criterios.setdefault(clave, valor)
    sesiones = producto.setdefault("sesiones", {})
    for vieja in ("1g", "2"):  # la 1g es el insumo de la 2a; la 2 era la estrategia, que ahora es la 2b
        if vieja in sesiones:
            guardado["sesion_" + vieja] = sesiones.pop(vieja)
    for sesion in ("1f", "3", "4"):  # vuelven a correr después de sus puertas nuevas; sus archivos se conservan
        if (sesiones.get(sesion) or {}).get("cerrada"):
            guardado.setdefault("cerradas", {})[sesion] = sesiones[sesion].pop("cerrada")
    for sesion in ("1a", "1b", "1c", "1d", "1e"):  # lo investigado vale: lo revisa el revisor con su lista de hoy
        if (sesiones.get(sesion) or {}).get("cerrada"):
            sesiones[sesion]["revision"] = {"estado": "pendiente", "rondas": [], "migrada": True}
    if producto.get("puntaje"):
        guardado["puntaje"] = producto["puntaje"]
        producto["puntaje"] = None
    producto.setdefault("encargo", {})
    producto.setdefault("juicios", [])
    lista_decisiones = decisiones(carpeta)
    reabiertas = sorted({d["puerta"] for d in lista_decisiones if d.get("vigente")})
    for decision in lista_decisiones:
        decision["vigente"] = False
    for numero_puerta in reabiertas:
        lista_decisiones.append({"puerta": numero_puerta, "decision": "reabierta", "fecha": ahora(),
                                 "desde": "migración a %s" % VERSION, "vigente": False})
    if producto.get("archivo"):
        guardado["archivo"] = producto["archivo"]  # sigue archivada; `reabrir` la reevalúa
    producto.update(formato=FORMATO, version=VERSION, migracion=guardado)
    for origen_plantilla, destino in ARCHIVOS_PLANTILLA:  # las plantillas de las sesiones nuevas, sin pisar nada
        if not (carpeta / destino).exists():
            escribir(carpeta / destino, plantilla(origen_plantilla, producto))
            hecho.append("plantilla %s" % destino)
    for linea in LINEAS:
        if not ruta_linea(carpeta, linea).exists():
            escribir_json(ruta_linea(carpeta, linea), linea_vacia(linea))
    escribir_json(carpeta / "decisiones.json", lista_decisiones)
    guardar(carpeta, producto)
    escribir_criterios(carpeta, producto)
    return ("las líneas 1a a 1e pasan por el revisor; la 1h es nueva; la 1f vuelve a puntuar%s; %s" % (
        "; %s %s %s (su historial se conserva)" % (
            "puerta" if len(reabiertas) == 1 else "puertas", y_lista(str(n) for n in reabiertas),
            "reabierta" if len(reabiertas) == 1 else "reabiertas") if reabiertas else "",
        "falta el encargo del dueño: `encargo … --motivo \"migración\"`"))


def cmd_migrar(args):
    carpeta = resolver_carpeta(args)
    if args.raiz:
        raiz = Path(args.raiz).expanduser().resolve()
        candidatas = sorted({r.parent for r in raiz.rglob("producto.json") if not any(
            p.startswith(".") for p in r.relative_to(raiz).parts)})
    else:
        candidatas = [carpeta] + ideas_archivadas(carpeta)
    migradas = 0
    for candidata in candidatas:
        if not (candidata / "producto.json").exists():
            continue
        with bloqueo(candidata):
            hecho = migrar_idea(candidata)
        if hecho:
            migradas += 1
            print("✔ %s: %s" % (candidata, hecho))
    print("%s · Siguiente paso: %s" % (
        "%s al formato de hb-product %s" % (plural(migradas, "idea migrada", "ideas migradas"), VERSION)
        if migradas else "Nada que migrar: todas están al día",
        "`reabrir --idea <carpeta>` reevalúa una archivada desde la puerta 1; `tablero` muestra la cartera."))


def cmd_archivar(args):
    carpeta, producto, registro = abrir(args)
    if args.raiz:
        fijar_raiz(carpeta, producto, args.raiz)
    destino = mover_a_archivo(carpeta, producto, args.motivo.strip(), "archivada a mano")
    print("✔ Idea \"%s\" archivada en %s (no se borra nada)" % (producto["nombre"], destino))
    regenerar_reporte(destino)
    actualizar_tablero(carpeta, producto)
    print("Siguiente paso: `%s` la recupera; `nuevo --nombre \"<nombre>\"` empieza otra." % orden(
        "reabrir --idea %s" % destino.name, carpeta))


def cmd_reabrir(args):
    carpeta = resolver_carpeta(args)
    if (carpeta / "producto.json").exists():
        raise Fallo("Hay una idea activa en %s (%s): archívala antes de reabrir otra." % (
            carpeta, cargar(carpeta)["nombre"]))
    archivadas = ideas_archivadas(carpeta)
    if not archivadas:
        raise Fallo("No hay ideas archivadas en %s." % (carpeta / "archivo"))
    if args.idea:
        elegida = next((ruta for ruta in archivadas if ruta.name == args.idea), None)
    else:
        elegida = archivadas[0] if len(archivadas) == 1 else None
    if not elegida:
        raise Fallo("Elige cuál con --idea: %s" % ", ".join(ruta.name for ruta in archivadas))
    ocupados = [e.name for e in elegida.iterdir() if (carpeta / e.name).exists()]
    if ocupados:
        raise Fallo("No se puede reabrir sin pisar archivos que ya están en %s: %s" % (carpeta, ", ".join(ocupados)))
    for elemento in sorted(elegida.iterdir()):
        shutil.move(str(elemento), str(carpeta / elemento.name))
    elegida.rmdir()
    migrada = migrar_idea(carpeta)  # una idea de 0.2.0 se reevalúa con las reglas de hoy, desde la puerta 1
    producto = cargar(carpeta)
    anterior = producto.get("archivo") or {}
    producto["archivo"] = None
    if producto.get("migracion"):  # ya no es una archivada de 0.2.0: si se vuelve a archivar, es con las reglas de hoy
        producto["migracion"].pop("archivo", None)
    if args.raiz:
        fijar_raiz(carpeta, producto, args.raiz)
    lista_decisiones = decisiones(carpeta)
    a_confirmar = None
    for decision in lista_decisiones:
        if decision["decision"] in ("descartar", "pausar") and decision.get("vigente"):
            decision["vigente"] = False
            if decision.get("a_confirmar"):  # el juicio sigue en pie: el dueño confirma (o no) el descarte del juez
                a_confirmar = decision
                continue
            for juicio in producto.get("juicios") or []:  # el juez vuelve a calificar esa puerta con lo de hoy
                if juicio["puerta"] == decision["puerta"]:
                    juicio["vigente"] = False
    escribir_json(carpeta / "decisiones.json", lista_decisiones)
    guardar(carpeta, producto)
    siguiente = actualizar_estado(carpeta, producto)
    print("✔ Idea \"%s\" reabierta (estaba archivada: %s)" % (producto["nombre"], anterior.get("motivo", "")))
    if migrada:
        print("· Pasó al formato de hb-product %s: %s" % (VERSION, migrada))
    if a_confirmar:
        print("· El juez pidió descartarla en la puerta %d y el dueño lo confirma: `%s`. Para seguir o reciclar contra "
              "el juez, decide con --motivo." % (a_confirmar["puerta"], orden(
                  "decidir --puerta %d --descartar \"<motivo>\"" % a_confirmar["puerta"], carpeta)))
    regenerar_reporte(carpeta)
    actualizar_tablero(carpeta, producto)
    print("\n" + siguiente)


# ---------------------------------------------------------------------------------------------------------------
# Reporte de una idea y tablero de ideas (HTML de un solo archivo, sin red: CSS y gráficos SVG en línea)

# Cada idea está en un solo estado: las descartadas y las pausadas viven en archivo/, pero "archivada" es un lugar, no
# un estado (antes se cruzaba con "descartada").
ESTADOS_IDEA = {"en-curso": ("En curso", "◐"), "lista": ("Lista para construir", "✔"),
                "descartada": ("Descartada", "✖"), "pausada": ("Pausada", "■")}
ORDEN_ESTADOS = ("en-curso", "lista", "pausada", "descartada")
TONO_ESTADO = {"en-curso": "neutro", "lista": "bien", "descartada": "mal", "pausada": "neutro"}
EXPLICACION_ESTADOS = ("Cada idea está en un solo estado: en curso (con sesiones o una puerta por delante), lista para "
                       "construir (la puerta 3 siguió), pausada (prioridad baja, un descarte a confirmar o archivada a "
                       "mano) o descartada (con un motivo K1 a K6). Las pausadas y las descartadas se guardan en "
                       "archivo/ y se pueden reabrir: se reevalúan con las reglas de hoy.")
TIPOS_LLANO = {"existente": "Ya existen apps que hacen lo mismo y tienen usuarios.",
               "variante": "Ya existen apps parecidas, pero esta idea cambia algo importante.",
               "nueva": "No hay apps que hagan lo mismo: la evidencia sale de casos parecidos (por analogía)."}
CRITERIOS_LLANO = {
    "demanda": ("Demanda", "¿La gente lo necesita hoy?"),
    "ingresos": ("Ingresos", "¿Deja ingreso neto con alguna mezcla de formas permitidas?"),
    "factibilidad": ("Factibilidad", "¿Cabe en el presupuesto del dueño? (la calcula el script con la 1h)"),
    "riesgo": ("Riesgo legal", "¿Lo permiten las tiendas y las leyes? (5 = sin riesgo)"),
    "acceso": ("Acceso al mercado", "¿Tiene el dueño cómo llegar a los usuarios?"),
}
PUERTAS_LLANO = {1: "¿El problema y el mercado son reales para este dueño?",
                 2: "¿El producto tiene valor agregado y un negocio permitido?",
                 3: "¿El primer producto está bien definido, cabe en el tiempo y está blindado?"}
DECISIONES_LLANO = {"seguir": "Seguir", "reciclar": "Reciclar", "pausar": "Pausar", "descartar": "Descartar",
                    "ajustar": "Ajustar"}
TONO_DECISION = {"seguir": "bien", "reciclar": "aviso", "pausar": "neutro", "descartar": "mal", "ajustar": "aviso"}
LINEAS_LLANO = {"competencia": "Competencia y mercado", "voz-del-usuario": "Usuarios", "demanda": "Demanda",
                "monetizacion": "Ingresos", "politicas": "Legal y cumplimiento", "factibilidad": "Factibilidad",
                "diferenciacion": "Valor agregado", "estrategia": "Ingresos y posicionamiento",
                "cumplimiento": "Revisión legal", "validacion": "Pre-mortem"}
PELDANOS_LLANO = {1: "Hace lo mismo", 2: "Variante", 3: "Mismo mecanismo en otra categoría",
                  4: "Cómo se resuelve hoy sin una app así", 5: "La necesidad de fondo", 6: "Hipótesis general"}
TIPOS_FUENTE_LLANO = {"medido": "dato medido", "usuario": "opinión de usuarios", "terceros": "análisis de terceros",
                      "opinion": "opinión sin datos", "oficial": "texto oficial"}
DIFERENCIADOR_LLANO = {"evidencia": ("Con evidencia", "bien", "Lo sostienen hallazgos en confianza media o alta."),
                       "baja": ("Con evidencia en confianza baja", "aviso",
                                "Lo sostienen hallazgos, pero todavía en confianza baja."),
                       "apuesta": ("Apuesta de diseño", "neutro", "Nadie lo pidió todavía: se mide después del "
                                   "lanzamiento con su métrica y su umbral.")}
COPIABLE_LLANO = {"baja": "Difícil de copiar", "media": "Copiable con esfuerzo", "alta": "Fácil de copiar"}
TONO_CONFIANZA = {3: "bien", 2: "aviso", 1: "mal", 0: "neutro"}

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
h3{font-size:1rem;margin:0 0 4px}
p{margin:0 0 8px}
a{color:var(--enlace)}
.sub{color:var(--texto-2);margin:0 0 20px}
.tarjeta{background:var(--tarjeta);border:1px solid var(--borde);border-radius:12px;padding:18px 20px;margin:0 0 16px}
.resumen{border-width:2px}
.fila{display:flex;flex-wrap:wrap;gap:10px;align-items:center}
.cifras{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-top:14px}
.cifra{background:var(--suave);border-radius:10px;padding:10px 12px}
.cifra b{display:block;font-size:1.35rem;line-height:1.2}
.cifra span{color:var(--texto-2);font-size:.85rem}
.chip{display:inline-block;max-width:100%;border-radius:999px;padding:2px 10px;font-size:.85rem;font-weight:600;
white-space:normal;overflow-wrap:anywhere}
.bien{color:var(--bien);background:var(--bien-f)}.aviso{color:var(--aviso);background:var(--aviso-f)}
.mal{color:var(--mal);background:var(--mal-f)}.neutro{color:var(--neutro);background:var(--neutro-f)}
.estado{font-size:1rem;padding:4px 14px}
.ref{font:12px ui-monospace,SFMono-Regular,Menlo,monospace;color:var(--texto-2);overflow-wrap:anywhere}
.nota{color:var(--texto-2);font-size:.9rem}
.dato{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1.4fr) minmax(0,auto);gap:6px 14px;align-items:center;
padding:8px 0;border-top:1px solid var(--borde)}
.dato:first-of-type{border-top:0}
.dato svg{width:100%;height:18px;display:block}
.lista{list-style:none;margin:0;padding:0}
.lista>li{padding:12px 0;border-top:1px solid var(--borde)}
.lista>li:first-child{border-top:0;padding-top:0}
details{margin-top:6px}
summary{cursor:pointer;color:var(--texto-2);font-size:.9rem}
details ul{margin:6px 0 0;padding-left:18px;font-size:.9rem}
details.grupo{border-top:1px solid var(--borde);padding:10px 0 0;margin:10px 0 0}
details.grupo>summary{color:var(--texto);font-size:1rem}
details.grupo>ul.lista{padding-left:0;font-size:1rem;margin-top:10px}
.tabla{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:.92rem}
th,td{text-align:left;padding:8px 10px;border-top:1px solid var(--borde);vertical-align:top}
th{color:var(--texto-2);font-weight:600;border-top:0}
.grafico svg{width:100%;max-width:640px;height:auto;display:block}
.grafico text{fill:var(--texto);font:13px system-ui,-apple-system,sans-serif}
.grafico .t2{fill:var(--texto-2)}
.vacio{color:var(--texto-2);font-style:italic}
.veredicto{border:2px solid var(--borde);border-left-width:12px;border-radius:12px;padding:18px 20px;margin:0 0 16px}
.veredicto.mal{border-color:var(--mal);background:var(--mal-f);color:var(--texto)}
.veredicto.aviso{border-color:var(--aviso);background:var(--aviso-f);color:var(--texto)}
.veredicto.bien{border-color:var(--bien);background:var(--bien-f);color:var(--texto)}
.veredicto.neutro{background:var(--suave);color:var(--texto)}
.veredicto .titulo{font-size:1.6rem;font-weight:800;line-height:1.2;margin:0 0 4px}
.veredicto.mal .titulo{color:var(--mal)}.veredicto.aviso .titulo{color:var(--aviso)}
.veredicto.bien .titulo{color:var(--bien)}
.veredicto .recomienda{font-size:1.15rem;font-weight:700;margin:0 0 10px}
.veredicto ol,.veredicto ul{margin:4px 0 10px;padding-left:22px}
.veredicto h3{margin-top:8px}
.veredicto.compacto{padding:10px 14px;margin:8px 0 0;border-left-width:8px}
.veredicto.compacto .titulo{font-size:1.05rem}
.recorrido{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:2px 0 10px}
.fuentes{font-size:.9rem;color:var(--texto-2)}
footer{color:var(--texto-2);font-size:.85rem;margin-top:24px}
@media (max-width:640px){.dato{grid-template-columns:1fr}h1{font-size:1.4rem}.tarjeta{padding:14px}}
"""


def llano(texto):
    """El texto sin los comandos entre comillas invertidas: lo visible del reporte no lleva sintaxis del script."""
    texto = re.sub(r"\s*\(`[^`]*`\)", "", str(texto))
    return re.sub(r"`([^`]*)`", r"\1", texto)


def chip(texto, tono, icono=""):
    return '<span class="chip %s">%s%s</span>' % (tono, (icono + " ") if icono else "", escape(texto))


def ref(*ids):
    ids = [i for i in ids if i]
    return ' <span class="ref" title="Referencia en el registro de la idea">ref. %s</span>' % escape(", ".join(ids)) \
        if ids else ""


def tarjeta(titulo, cuerpo, clase=""):
    return '<section class="tarjeta %s"><h2>%s</h2>%s</section>' % (clase, escape(titulo), cuerpo)


def pagina(titulo, cuerpo, cabeza=""):
    return ("<!doctype html>\n<html lang=\"es\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n%s<title>%s</title>\n"
            "<style>%s</style>\n</head>\n<body>\n<main>\n%s\n</main>\n</body>\n</html>\n" % (
                cabeza, escape(titulo), ESTILO, cuerpo))


def enlace(fuente):
    """El enlace de una fuente; un CSV del usuario va como texto (es un archivo local)."""
    nombre = fuente.get("autor") or fuente.get("dominio") or fuente["id"]
    if str(fuente.get("url", "")).startswith(("http://", "https://")):
        return '<a href="%s" rel="noopener noreferrer">%s</a>%s' % (
            escape(fuente["url"], quote=True), escape(nombre),
            ' <span class="nota">(extracto de búsqueda: no se abrió la página)</span>' if fuente.get("extracto")
            else "")
    return "%s (reseñas que aportó el usuario)" % escape(nombre)


def barra(valor, maximo, titulo, marca=None, alto=18):
    """Una barra horizontal en SVG (una sola serie): la pista, el valor y, si hay, una marca vertical (el mínimo)."""
    ancho = 100.0 * max(0.0, min(valor, maximo)) / maximo if maximo else 0
    marca_svg = ""
    if marca is not None and maximo:
        x = 100.0 * marca / maximo
        marca_svg = '<line x1="%.2f" x2="%.2f" y1="0" y2="%d" stroke="currentColor" stroke-width="0.6" ' \
                    'stroke-dasharray="1.5 1"/>' % (x, x, alto)
    return ('<svg viewBox="0 0 100 %d" preserveAspectRatio="none" role="img" aria-label="%s"><title>%s</title>'
            '<rect x="0" y="4" width="100" height="%d" rx="2" fill="var(--pista)"/>'
            '<rect x="0" y="4" width="%.2f" height="%d" rx="2" fill="var(--serie)"/>%s</svg>' % (
                alto, escape(titulo, quote=True), escape(titulo), alto - 8, ancho, alto - 8, marca_svg))


def estado_idea(carpeta, producto):
    """El estado de una idea para el reporte y el tablero: {clave, etiqueta, motivo, ultima}."""
    lista_decisiones = decisiones(carpeta)
    hechas = [d for d in lista_decisiones if d.get("decision") in DECISIONES_LLANO]
    ultima = hechas[-1] if hechas else None
    archivo = producto.get("archivo")
    reevaluar = bool(archivo and (producto.get("migracion") or {}).get("archivo"))
    if reevaluar:  # archivada con las reglas de 0.2.0: no es un descarte de hoy; `reabrir` la reevalúa
        clave = "pausada"
        motivo = "Archivada con las reglas de %s (%s). `reabrir` la reevalúa desde la puerta 1 con lo ya investigado." % (
            producto["migracion"].get("desde", "0.2.0"), archivo.get("motivo", "sin motivo"))
    elif archivo:
        clave = "descartada" if str(archivo.get("por", "")).startswith("descarte") else "pausada"
        motivo = archivo.get("motivo", "")
    else:
        final = vigente(lista_decisiones, 3)
        clave = "lista" if final and final["decision"] == "seguir" else "en-curso"
        motivo = "Puerta 3: seguir." if clave == "lista" else ""
    return {"clave": clave, "etiqueta": "Por reevaluar" if reevaluar else ESTADOS_IDEA[clave][0],
            "icono": ESTADOS_IDEA[clave][1], "motivo": motivo, "ultima": ultima, "archivo": archivo,
            "reevaluar": reevaluar}


def paso_corto(carpeta, producto, registro):
    """El paso siguiente en una frase, sin comandos."""
    if producto.get("archivo"):
        return "Ninguno: la idea está archivada. Reabrirla la reevalúa con lo ya investigado."
    abiertas = sesiones_abiertas(carpeta, producto)
    revisiones = revisiones_pendientes(producto)
    if abiertas or revisiones:
        partes = ["%s · %s (%s)" % (s, SESION[s]["nombre"], texto_roles(s)) for s in abiertas]
        partes += ["revisión de la %s" % s for s in revisiones]
        return "%s: %s." % ("Toca" if len(partes) == 1 else "Tocan, en paralelo", "; ".join(partes))
    numero_puerta = puerta_pendiente(carpeta, producto)
    if numero_puerta:
        juicio = juicio_vigente(producto, numero_puerta)
        if not juicio:
            return "Puerta %d · %s: le toca al juez." % (numero_puerta, PUERTAS[numero_puerta])
        return "Puerta %d · %s: el juez dice %s; %s." % (
            numero_puerta, PUERTAS[numero_puerta], texto_juicio(juicio).lower(),
            "se aplica en el modo autónomo" if modo_autonomo(producto) else "la decisión es tuya")
    return ("Proceso cerrado: el PRD y los documentos legales están aprobados. Lo siguiente es construir el MVP, una "
            "funcionalidad a la vez.")


def fecha_corta(texto):
    return str(texto or "").replace("T", " ")[:16]


def recorrido(carpeta):
    """El recorrido por las puertas: cada decisión, en orden, con quién la tomó: [{puerta, texto, tono}]."""
    pasos_ = []
    for decision in decisiones(carpeta):
        if decision.get("decision") == "reabierta":  # `decidir --reabrir` deshace la decisión anterior de esa puerta
            for indice in range(len(pasos_) - 1, -1, -1):
                if pasos_[indice]["puerta"] == decision["puerta"]:
                    del pasos_[indice]
                    break
            continue
        if decision.get("decision") not in DECISIONES_LLANO:
            continue
        hecho = DECISIONES_LLANO[decision["decision"]].lower() + texto_ajuste(decision)
        if decision.get("por") == "juez":
            hecho += " (juez)"
        elif decision.get("por") == "dueño":
            hecho += " (dueño%s)" % (", contra el juez" if decision.get("contra_juez") else "")
        elif decision.get("automatica"):
            hecho += " (automática, 0.2.0)"
        pasos_.append({"puerta": decision["puerta"], "tono": TONO_DECISION.get(decision["decision"], "neutro"),
                       "texto": "P%d → %s" % (decision["puerta"], hecho)})
    return pasos_


def titulo_final(estado):
    """'Descartada en la puerta 3', 'Pausada en la puerta 1' o 'Lista para construir'; None si sigue en curso."""
    if estado.get("reevaluar"):
        return "Por reevaluar con las reglas de hoy"
    ultima = estado.get("ultima")
    en_puerta = " en la puerta %d" % ultima["puerta"] if ultima and ultima.get("decision") in (
        "descartar", "pausar") else ""
    if estado["clave"] == "descartada":
        return "Descartada" + en_puerta
    if estado["clave"] == "pausada":
        return "Pausada" + (en_puerta or " (archivada a mano)")
    return {"lista": "Lista para construir"}.get(estado["clave"])


def html_recorrido(pasos_):
    return '<div class="recorrido"><b>Recorrido:</b> %s</div>' % " ".join(
        chip(p["texto"], p["tono"]) for p in pasos_) if pasos_ else ""


def html_rubrica(juicio):
    return "<ul>%s</ul>" % "".join("<li>%s %s · %s%s</li>" % (
        {"cumple": "✔", "reservas": "◐", "no": "✖"}[juicio["rubrica"][c]["valor"]], escape(c),
        escape(llano(texto_criterio(c))), ref(*juicio["rubrica"][c]["hallazgos"]))
        for c in claves_rubrica(juicio["puerta"]) if c in juicio["rubrica"])


def seccion_veredicto(carpeta, producto, estado, compacto=False, pasos_=None):
    """El banner de arriba del reporte (y, compacto, del tablero): el estado final con su motivo, o el juicio de la
    puerta que toca."""
    pasos_ = recorrido(carpeta) if pasos_ is None else pasos_
    final = titulo_final(estado)
    if final:
        tono = TONO_ESTADO[estado["clave"]]
        cabeza = '<p class="titulo">%s %s</p>' % (escape(ESTADOS_IDEA[estado["clave"]][1]), escape(final))
        if compacto:
            return '<div class="veredicto compacto %s">%s%s</div>' % (tono, cabeza, html_recorrido(pasos_))
        motivo = '<p><b>Motivo:</b> %s</p>' % escape(estado["motivo"]) if estado.get("motivo") else ""
        return '<section class="veredicto %s">%s%s%s<p class="nota">Reabrir la idea la reevalúa con las reglas de hoy y ' \
               'lo ya investigado.</p></section>' % (tono, cabeza, html_recorrido(pasos_), motivo)
    numero_puerta = puerta_pendiente(carpeta, producto) if not producto.get("archivo") else None
    juicio = juicio_vigente(producto, numero_puerta) if numero_puerta else None
    if not juicio:
        if compacto:
            return '<div class="veredicto compacto neutro">%s</div>' % html_recorrido(pasos_) if pasos_ else ""
        return ('<section class="veredicto neutro"><p class="titulo">Todavía sin juicio</p>%s<p>El juez califica cada '
                'puerta con su rúbrica cuando cierran las sesiones de la etapa.</p></section>' % html_recorrido(pasos_))
    nombre, tono, marca = VEREDICTOS_JUEZ[juicio["veredicto"]]
    titulo = '<p class="titulo">%s %s</p><p class="recomienda">Puerta %d · %s · el juez: %s</p>' % (
        marca, escape(texto_juicio(juicio)), numero_puerta, escape(PUERTAS[numero_puerta]),
        escape(texto_juicio(juicio).lower()))
    if compacto:
        return '<div class="veredicto compacto %s">%s%s</div>' % (tono, titulo, html_recorrido(pasos_))
    partes = [titulo, html_recorrido(pasos_), "<h3>Rúbrica</h3>" + html_rubrica(juicio),
              "<p><b>Fundamento:</b> %s</p>" % escape(juicio["texto"])]
    if juicio.get("motivo_descarte"):
        partes.append("<p><b>Motivo de descarte:</b> %s · %s%s</p>" % (
            escape(juicio["motivo_descarte"]), escape(MOTIVOS_DESCARTE[juicio["motivo_descarte"]][0]),
            ref(*juicio["hallazgos"])))
    partes.append('<p class="nota">%s</p>' % escape(
        "Modo autónomo: se aplica el veredicto del juez." if modo_autonomo(producto)
        else "Modo guiado: la decisión es tuya, con el juicio delante."))
    return '<section class="veredicto %s">%s</section>' % (tono, "".join(partes))


def hallazgos_decisivos(carpeta, producto, registro, maximo=5):
    """Los 3 a 5 hallazgos que decidieron: los que cita el juicio de la última puerta y, si faltan, los clave de menor
    confianza."""
    ids = []
    for juicio in reversed(producto.get("juicios") or []):
        ids += list(juicio.get("hallazgos") or []) + [i for d in juicio["rubrica"].values() for i in d["hallazgos"]]
        if ids:
            break
    elegidos = [i for i in dict.fromkeys(ids) if i in registro.hallazgos][:maximo]
    if len(elegidos) < 3:
        claves = sorted((h for h in registro.hallazgos.values() if h.get("critico") and h["id"] not in elegidos),
                        key=lambda h: (registro.evaluar(h)["nivel"], h["id"]))
        elegidos += [h["id"] for h in claves[:3 - len(elegidos)]]
    return [registro.hallazgos[i] for i in elegidos]


def lista_decisivos(registro, hallazgos):
    items = []
    for hallazgo in hallazgos:
        etiqueta, _ = etiqueta_llana(registro, hallazgo)
        fuentes = registro.fuentes_de(hallazgo.get("fuentes", []))
        implica = '<p class="nota"><b>Implica:</b> %s</p>' % escape(hallazgo["implica"]) if hallazgo.get(
            "implica") else ""
        items.append('<li><p>%s%s</p><div class="fila">%s<span class="nota">%s</span></div>%s<p class="fuentes">'
                     '%s: %s</p></li>' % (
                         escape(hallazgo.get("texto", "")), ref(hallazgo["id"]), etiqueta,
                         escape(LINEAS_LLANO.get(hallazgo["linea"], hallazgo["linea"])), implica,
                         "Fuente" if len(fuentes) == 1 else "Fuentes",
                         " · ".join(enlace(f) for f in fuentes) or "sin fuentes registradas"))
    return '<ul class="lista">%s</ul>' % "".join(items)


def seccion_resumen(carpeta, producto, registro, estado):
    tono = TONO_ESTADO[estado["clave"]]
    partes = ['<div class="fila">%s</div>' % chip(estado["etiqueta"], tono + " estado", estado["icono"])]
    ultima = estado["ultima"]
    if estado["archivo"]:
        partes.append("<p><b>Decisión:</b> %s el %s.</p>" % (escape(titulo_final(estado) or "archivada"), escape(
            fecha_corta(estado["archivo"].get("fecha")))))
        partes.append("<p><b>Motivo:</b> %s</p>" % escape(estado["motivo"] or "sin motivo registrado"))
    elif ultima:
        partes.append("<p><b>Última decisión:</b> puerta %d · %s, %s el %s.</p>" % (
            ultima["puerta"], escape(PUERTAS[ultima["puerta"]]), escape(
                DECISIONES_LLANO[ultima["decision"]].lower() + texto_ajuste(ultima)),
            escape(fecha_corta(ultima["fecha"]))))
    else:
        partes.append("<p><b>Decisión:</b> todavía ninguna puerta decidida.</p>")
    partes.append("<p><b>Encargo:</b> %s</p>" % escape(llano(texto_encargo(producto))))
    partes.append("<p><b>Siguiente paso:</b> %s</p>" % escape(paso_corto(carpeta, producto, registro)))
    puntaje = producto.get("puntaje")
    global_ = confianzas(registro)[1]
    claves = [h for h in registro.hallazgos.values() if h.get("critico")]
    confirmados = sum(1 for h in claves if registro.evaluar(h)["triangulado"])
    cifras = [
        ("%d/25" % puntaje["total"] if puntaje else "—", "puntaje · prioridad %s" % prioridad(producto)
         if puntaje else "puntaje"),
        (NIVELES[global_].capitalize() if puntaje else "—", "confianza global"),
        ("%d/5" % nota_valor(registro) if registro.diferenciadores else "—", "valor agregado"),
        ("%d de %d" % (confirmados, len(claves)), "hallazgo clave confirmado" if len(claves) == 1
         else "hallazgos clave confirmados"),
        (str(len(registro.fuentes)), "fuentes registradas"),
    ]
    partes.append('<div class="cifras">%s</div>' % "".join(
        '<div class="cifra"><b>%s</b><span>%s</span></div>' % (escape(v), escape(t)) for v, t in cifras))
    decisivos = hallazgos_decisivos(carpeta, producto, registro)
    if decisivos:
        partes.append("<h3>Los hallazgos que decidieron</h3>" + lista_decisivos(registro, decisivos))
    return tarjeta("Resumen ejecutivo", "".join(partes), "resumen")


def seccion_puntaje(producto, registro):
    puntaje = producto.get("puntaje")
    if not puntaje:
        return tarjeta("Puntaje por criterio", '<p class="vacio">Todavía sin puntaje: lo da el caso de la oportunidad '
                                               '(sesión 1f).</p>')
    por_criterio, global_ = confianzas(registro)
    filas = []
    valores = puntaje["valores"]
    for criterio in CRITERIOS_PUNTAJE:
        if criterio not in valores:  # un puntaje de 0.2.0, con otros criterios: se muestra lo que hay
            continue
        nombre, pregunta = CRITERIOS_LLANO[criterio]
        valor, nivel = valores[criterio], por_criterio[criterio]
        confianza = chip("estimación · confianza baja", "neutro") if nivel is None else chip(
            "confianza " + NIVELES[nivel], TONO_CONFIANZA[nivel])
        filas.append('<div class="dato"><div><h3>%s · %d de 5</h3><span class="nota">%s</span></div>%s<div>%s</div>'
                     '</div>' % (escape(nombre), valor, escape(pregunta), barra(valor, 5, "%s: %d de 5" % (
                         nombre, valor)), confianza))
    baja = int(producto["criterios"]["prioridad_baja"])
    total = puntaje["total"]
    filas.append('<div class="dato"><div><h3>Total · %d de 25</h3><span class="nota">La línea punteada es la prioridad '
                 'baja: %d. El total ordena la cartera; no descarta.</span></div>%s<div>%s</div></div>' % (
                     total, baja, barra(total, 25, "Total: %d de 25 (prioridad baja bajo %d)" % (total, baja),
                                        marca=baja),
                     chip("prioridad %s" % prioridad(producto), "aviso" if prioridad(producto) == "baja" else "bien")))
    texto = ('<p class="nota">Cada criterio va de 1 a 5 con anclas fijas. Sin datos, la nota se estima y la confianza '
             'queda baja; solo la evidencia en contra baja la nota. La confianza global es la más baja: <b>%s</b>.</p>'
             % escape(NIVELES[global_]))
    if puntaje.get("estimacion"):
        texto += "<p><b>Cómo se estimó:</b> %s</p>" % escape(puntaje["estimacion"])
    if puntaje.get("mitigacion"):
        texto += "<p><b>Mitigación del riesgo legal:</b> %s</p>" % escape(puntaje["mitigacion"])
    return tarjeta("Puntaje por criterio", texto + "".join(filas))


def seccion_puertas(carpeta, producto, registro):
    lista_decisiones = decisiones(carpeta)
    items = []
    for numero_puerta, nombre in PUERTAS.items():
        decision = vigente(lista_decisiones, numero_puerta)
        historial = [d for d in lista_decisiones if d["puerta"] == numero_puerta and d.get("decision") in
                     DECISIONES_LLANO]
        juicio = juicio_vigente(producto, numero_puerta)
        detalle = ""
        if decision:
            estado = chip(DECISIONES_LLANO[decision["decision"]] + texto_ajuste(decision),
                          TONO_DECISION.get(decision["decision"], "neutro"))
            linea = "Decidida el %s por %s." % (fecha_corta(decision["fecha"]), "el juez" if decision.get("por") ==
                                                "juez" else "el dueño" if decision.get("por") else "el usuario (0.2.0)")
            if decision.get("contra_juez"):
                estado += chip("Contra el juez", "aviso", "⚠")
                linea += " Motivo del dueño: «%s»." % decision.get("motivo_decision", "")
            if decision.get("riesgos"):
                linea += " Riesgos a medir después del lanzamiento: %s." % ", ".join(
                    r["criterio"] for r in decision["riesgos"])
            if decision.get("juicio") and decision["juicio"].get("rubrica"):
                detalle = "<details><summary>Rúbrica del juez</summary>%s<p>%s</p></details>" % (
                    html_rubrica(dict(decision["juicio"], puerta=numero_puerta)), escape(decision["juicio"]["texto"]))
        elif juicio:
            nombre_v, tono, marca = VEREDICTOS_JUEZ[juicio["veredicto"]]
            estado = chip("Pendiente de decisión", "aviso", "◐") + chip("El juez: %s" % texto_juicio(juicio), tono,
                                                                         marca)
            linea = "Juicio del %s." % fecha_corta(juicio["fecha"])
            detalle = "<details><summary>Rúbrica del juez</summary>%s<p>%s</p></details>" % (
                html_rubrica(juicio), escape(juicio["texto"]))
        elif not producto.get("archivo") and disponible(producto, lista_decisiones, "P%d" % numero_puerta):
            estado = chip("Le toca al juez", "aviso", "◐")
            linea = ""
        else:
            estado = chip("Todavía no se llega", "neutro")
            linea = ""
        if len(historial) > 1:
            detalle += "<details><summary>Historial (%d decisiones)</summary><ul>%s</ul></details>" % (
                len(historial), "".join("<li>%s · %s%s</li>" % (
                    escape(fecha_corta(d["fecha"])), escape(DECISIONES_LLANO[d["decision"]]),
                    escape(texto_ajuste(d))) for d in historial))
        items.append('<li><div class="fila"><h3>Puerta %d · %s</h3>%s</div><p class="nota">%s</p><p>%s</p>%s</li>' % (
            numero_puerta, escape(nombre), estado, escape(PUERTAS_LLANO[numero_puerta]), escape(linea), detalle))
    pendientes = [p for p in producto.get("propuestas", []) if p.get("estado") == "pendiente"]
    extra = ""
    if pendientes:
        extra = "<details><summary>Propuestas pendientes para la puerta (%d)</summary><ul>%s</ul></details>" % (
            len(pendientes), "".join("<li>%s%s</li>" % (escape(p["texto"]), ref(p["id"])) for p in pendientes))
    return tarjeta("Puertas", '<p class="nota">En cada puerta el juez califica una rúbrica y da su veredicto: seguir, '
                              'reciclar una sesión, pausar o descartar (solo con un motivo K1 a K6). En el modo guiado '
                              'decides tú; en el autónomo se aplica el del juez.</p><ul class="lista">%s</ul>%s' % (
                                  "".join(items), extra))


def seccion_diferenciadores(producto, registro):
    if not registro.diferenciadores:
        return tarjeta("Valor agregado", '<p class="vacio">Sin diferenciadores todavía: los diseña la sesión 2a, '
                                         'después de la puerta 1.</p>')
    texto = ('<p class="nota">El valor agregado se diseña: sale del recorrido del usuario, de sus momentos, de lo que '
             'ninguna app tiene, de otras categorías y también de las quejas. Lo que nadie pidió todavía entra como '
             'apuesta de diseño, con su métrica. Nota del valor agregado: <b>%d de 5</b> (ordena; nunca descarta).'
             '</p>' % nota_valor(registro))
    items = []
    orden_estado = list(DIFERENCIADOR_LLANO)
    for diferenciador in sorted(registro.diferenciadores.values(),
                                key=lambda d: (not d.get("principal"), orden_estado.index(registro.estado(d)),
                                               d["id"])):
        nombre, tono, explicacion = DIFERENCIADOR_LLANO[registro.estado(diferenciador)]
        se_ve = ("Se ve en la ficha de la tienda: atrae descargas." if diferenciador.get("se_ve") == "ficha"
                 else "Se nota al usarla: retiene usuarios.")
        medida = ("<p class=\"nota\"><b>Se mide con:</b> %s · <b>umbral:</b> %s</p>" % (
            escape(diferenciador.get("metrica", "")), escape(diferenciador.get("umbral", "")))
            if diferenciador.get("apuesta") else "")
        items.append(
            '<li><div class="fila"><h3>%s</h3>%s%s%s</div><p>%s%s</p><p class="nota">%s · %s · %s · %s</p>%s</li>' % (
                escape(diferenciador.get("texto", "")), chip(nombre, tono),
                chip("principal", "neutro", "★") if diferenciador.get("principal") else "",
                chip("falla básica: va al MVP", "neutro") if diferenciador.get("basica") else "",
                escape(explicacion), ref(diferenciador["id"], *diferenciador.get("hallazgos", [])),
                escape(ORIGENES_VALOR.get(diferenciador.get("origen"), "origen sin registrar").capitalize()),
                escape(se_ve), escape(COPIABLE_LLANO.get(diferenciador.get("copiable"), "copiabilidad sin evaluar")),
                plural(float(diferenciador.get("semanas") or 0), "semana"), medida))
    return tarjeta("Valor agregado", texto + '<ul class="lista">%s</ul>' % "".join(items))


def etiqueta_llana(registro, hallazgo):
    evaluacion = registro.evaluar(hallazgo)
    confirmado = ("confirmado por una fuente oficial" if evaluacion["oficial"] else
                  "confirmado por %s fuentes independientes" % registro.criterios["fuentes_minimas"]
                  if evaluacion["triangulado"] else "sin confirmar")
    return chip("confianza %s · %s" % (evaluacion["confianza"], confirmado), TONO_CONFIANZA[evaluacion["nivel"]]), \
        evaluacion


def seccion_hallazgos(registro):
    claves = [h for h in registro.hallazgos.values() if h.get("critico")]
    if not claves:
        return tarjeta("Hallazgos clave", '<p class="vacio">Sin hallazgos clave registrados.</p>')
    grupos = {}
    for hallazgo in sorted(claves, key=lambda h: (list(LINEAS).index(h["linea"]) if h["linea"] in LINEAS else 99,
                                                  h["id"])):
        etiqueta, evaluacion = etiqueta_llana(registro, hallazgo)
        items = grupos.setdefault(hallazgo["linea"], [[], 0])
        items[1] += 1 if evaluacion["triangulado"] else 0
        items = items[0]
        fuentes = registro.fuentes_de(hallazgo.get("fuentes", []))
        lista_fuentes = "".join("<li>%s · %s · %s%s%s</li>" % (
            enlace(f), escape(TIPOS_FUENTE_LLANO.get(f.get("tipo"), f.get("tipo", ""))),
            escape(texto_publicada(f) + (" · %s" % CLASES_VIGENCIA[f["clase"]] if f.get("clase") else "")),
            escape(" · versión %s" % f["version"] if f.get("version") else ""),
            "" if registro.vigente(f) and not registro.acumulada(hallazgo, f) else
            ' · <span class="nota">no cuenta (%s)</span>' % escape(
                "dato acumulado" if registro.vigente(f) else "sin fecha o antigua")) for f in fuentes)
        contra = registro.fuentes_de(hallazgo.get("en_contra", []))
        en_contra = ("<li>En contra: %s</li>" % ", ".join(enlace(f) for f in contra)) if contra else (
            "<li>Búsqueda en contra: %s</li>" % escape(hallazgo["sin_contra"]) if hallazgo.get("sin_contra") else "")
        faltan = "".join("<li>Le falta: %s</li>" % escape(f) for f in evaluacion["faltan"])
        extra = ""
        if hallazgo.get("bloquea"):
            extra = "<p>%s</p>" % chip("Bloqueante en %s" % ", ".join(hallazgo["bloquea"]), "mal", "✖")
        items.append('<li><p>%s%s</p><div class="fila">%s<span class="nota">%s</span></div>%s<details><summary>'
                     'Fuentes (%d) y lo que le falta</summary><ul>%s%s%s</ul></details></li>' % (
                         escape(hallazgo.get("texto", "")), ref(hallazgo["id"]), etiqueta,
                         escape(LINEAS_LLANO.get(hallazgo["linea"], hallazgo["linea"])), extra, len(fuentes),
                         lista_fuentes, en_contra, faltan))
    bloques = "".join(
        '<details class="grupo"><summary><b>%s</b> · %s, %s</summary><ul class="lista">%s'
        '</ul></details>' % (escape(LINEAS_LLANO.get(linea, linea)), plural(len(items), "hallazgo"),
                             plural(confirmados, "confirmado"), "".join(items))
        for linea, (items, confirmados) in grupos.items())
    return tarjeta("Hallazgos clave", '<p class="nota">Lo que sostiene el puntaje y las puertas, por línea de '
                                      'investigación. Un hallazgo está confirmado con 3 fuentes independientes y '
                                      'vigentes, una de ellas reciente (o, en políticas, con el texto oficial).</p>'
                   + bloques)


def seccion_peldanos(producto, registro):
    """Los hallazgos por peldaño de la escalera de una idea nueva (feedback #32): vigentes, vencidos y lo no buscado."""
    if tipo_de(producto) != "nueva":
        return ""
    filas = []
    for peldano, datos in sorted(conteo_peldanos(registro).items()):
        if datos["no_buscado"]:
            estado = chip("no buscado", "neutro")
        else:
            estado = " · ".join([plural(datos["vigentes"], "vigente"), plural(datos["vencidos"], "vencido")] + (
                [texto_vacios_peldano(datos, " · ")] if texto_vacios_peldano(datos) else []))
        filas.append("<tr><td>%d · %s</td><td>%s</td></tr>" % (peldano, escape(PELDANOS_LLANO[peldano]),
                                                               estado if datos["no_buscado"] else escape(estado)))
    return tarjeta("Hallazgos por peldaño", '<p class="nota">Una idea nueva se investiga por analogía: cada peldaño se '
                   'aleja un paso de lo directo. Un hallazgo vencido no tiene ninguna fuente vigente; un peldaño sin '
                   'hallazgos ni búsquedas registradas no se buscó, y eso no es evidencia en contra.</p><div '
                   'class="tabla"><table><thead><tr><th>Peldaño</th><th>Hallazgos</th></tr></thead><tbody>%s</tbody>'
                   '</table></div>' % "".join(filas))


def seccion_competidores(registro):
    if not registro.competidores:
        return tarjeta("Competidores y sustitutos", '<p class="vacio">La matriz está vacía.</p>')
    quejas = {}
    for hallazgo in registro.hallazgos.values():
        for identificador in registro.referencias(hallazgo)[0]:
            quejas.setdefault(identificador, []).append(hallazgo["id"])
    filas = []
    for fila in sorted(registro.competidores.values(), key=lambda c: (c.get("peldano", 9), -(c.get("descargas")
                                                                                            or 0))):
        que = PELDANOS_LLANO.get(fila.get("peldano"), "")
        if fila.get("peldano") == 4:
            que += " · %s · %s" % (SUSTITUTOS.get(fila.get("sustituto"), "sin evaluar"),
                                   RESUELVE.get(fila.get("resuelve"), "sin evaluar"))
        if fila in registro.rivales():
            que += " · rival de referencia"
        precio = " · ".join(str(v) for v in (fila.get("precio"), fila.get("modelo")) if v)
        filas.append("<tr><td>%s%s%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
            escape(fila.get("nombre", "")), " ★" if registro.con_traccion(fila) else "", ref(fila["id"]), escape(que),
            escape(numero(fila["descargas"]) if fila.get("descargas") else "—"),
            escape(numero(fila["nota"]) if fila.get("nota") else "—"), escape(precio or "—"),
            '<details><summary>%s</summary><p class="ref">%s</p></details>' % (
                plural(len(quejas[fila["id"]]), "hallazgo"), escape(", ".join(quejas[fila["id"]])))
            if quejas.get(fila["id"]) else "—"))
    return tarjeta("Competidores y sustitutos", '<p class="nota">★ = con tracción (descargas sobre el umbral, '
                   'valoraciones sobre el umbral cuando no hay descargas publicadas, o respaldo institucional). Las descargas son acumuladas desde el lanzamiento: sirven de contexto, no '
                   'miden la demanda de hoy.</p><div class="tabla"><table>'
                   '<thead><tr><th>Nombre</th><th>Qué es</th><th>Descargas</th><th>Nota</th><th>Precio y modelo</th>'
                   '<th>Hallazgos que lo nombran</th></tr></thead><tbody>%s</tbody></table></div>' % "".join(filas))


def seccion_cobertura(producto, registro):
    mapa = cobertura(producto, registro)
    if mapa is None:
        return tarjeta("Cobertura por mercado, idioma y tienda", '<p class="vacio">Sin objetivo de mercados, idiomas y '
                                                                 'tiendas registrado: no se sabe qué quedó sin '
                                                                 'investigar.</p>')
    objetivo = objetivo_de(producto)
    filas, huecos, vacios = [], 0, 0
    parciales = vacios_parciales(registro)  # el vacío de algo que ya tiene fuentes, a la vista (feedback #51)
    for vacio, _ in parciales:
        mapa.setdefault(vacio["linea"], [])

    def chip_parcial(valor, vacio):
        return '<span title="%s">%s</span>' % (escape("Vacío parcial %s, %s: %s" % (
            vacio["id"], MOTIVOS_VACIO[vacio["motivo"]], vacio["texto"]), quote=True),
            chip("%s ✔ · ⚠ vacío parcial (%s)" % (valor, MOTIVOS_VACIO[vacio["motivo"]]), "aviso"))

    for linea, datos in mapa.items():
        celdas, mostrados = [], set()
        propios = [v for v, _ in parciales if v["linea"] == linea]
        for dimension, valor, estado, detalle in datos:
            if estado == "fuentes":
                suyos = [v for v in propios if v["dimension"] == dimension and normal(v["valor"]) == normal(valor)]
                mostrados.update(v["id"] for v in suyos)
                celdas.append(" ".join(chip_parcial(valor, v) for v in suyos) if suyos else chip("%s ✔" % valor, "bien"))
            elif estado == "vacio":
                vacios += 1
                celdas.append('<span title="%s">%s</span>' % (escape(MOTIVOS_VACIO[detalle["motivo"]] + ": "
                                                                     + detalle["texto"], quote=True),
                                                              chip("%s ⚠ %s" % (valor, MOTIVOS_VACIO[detalle["motivo"]]),
                                                                   "aviso")))
            else:
                huecos += 1
                celdas.append(chip("%s ✖ sin fuentes" % valor, "mal"))
        celdas += [chip_parcial(v["valor"], v) for v in propios if v["id"] not in mostrados]
        filas.append("<tr><td>%s</td><td>%s</td></tr>" % (escape(LINEAS_LLANO[linea]), " ".join(celdas)
                                                          or '<span class="nota">nada que cubrir</span>'))
    return tarjeta("Cobertura por mercado, idioma y tienda", '<p class="nota">Objetivo: mercados %s · idiomas %s · '
                   'tiendas %s. %s sin explicar y %s con su motivo%s. Un vacío por límite de las '
                   'herramientas no es falta de evidencia.</p><div class="tabla"><table><thead><tr><th>Línea</th>'
                   '<th>Cobertura</th></tr></thead><tbody>%s</tbody></table></div>' % (
                       escape(", ".join(objetivo["mercados"]) or "—"), escape(", ".join(objetivo["idiomas"]) or "—"),
                       escape(", ".join(objetivo["tiendas"]) or "ninguna"), plural(huecos, "hueco"),
                       plural(vacios, "vacío"), "; %s: esa cobertura tiene fuentes, pero lo que dice el vacío "
                       "sigue sin leerse" % plural(len(parciales), "vacío parcial", "vacíos parciales")
                       if parciales else "", "".join(filas)))


def seccion_escenarios(producto):
    escenarios = producto.get("escenarios")
    if not escenarios:
        return tarjeta("Escenarios de ingresos (solo referencia)", '<p class="vacio">Sin escenarios: los calcula la '
                                                                   'sesión 2b (ingresos y posicionamiento).</p>')
    moneda = escenarios.get("moneda", "USD")
    meta = float(producto["criterios"].get("meta_ingresos_mes") or 0)
    casos = [("Pesimista", escenarios["pesimista"]), ("Base", escenarios["base"]), ("Optimista", escenarios["optimista"])]
    maximo = max([v for _, v in casos] + [meta]) * 1.08 or 1
    alto_fila, izquierda, ancho = 34, 90, 600
    barras = []
    for indice, (nombre, valor) in enumerate(casos):
        y = 10 + indice * alto_fila
        largo = (ancho - izquierda - 110) * valor / maximo
        barras.append('<g><title>%s: %s %s al mes</title><text x="0" y="%d" class="t2">%s</text>'
                      '<rect x="%d" y="%d" width="%.1f" height="16" rx="4" fill="var(--serie)"/>'
                      '<text x="%.1f" y="%d">%s %s</text></g>' % (
                          nombre, numero(valor), moneda, y + 13, nombre, izquierda, y, max(largo, 1),
                          izquierda + max(largo, 1) + 6, y + 13, escape(numero(valor)), escape(moneda)))
    alto = 10 + len(casos) * alto_fila
    if meta:
        x = izquierda + (ancho - izquierda - 110) * meta / maximo
        barras.append('<line x1="%.1f" x2="%.1f" y1="2" y2="%d" stroke="var(--texto-2)" stroke-dasharray="4 3"/>'
                      '<text x="%.1f" y="%d" class="t2">meta (referencia)</text>' % (x, x, alto, x + 4, alto + 14))
        alto += 20
    grafico = '<div class="grafico"><svg viewBox="0 0 %d %d" role="img" aria-label="Ingresos netos al mes por ' \
              'escenario">%s</svg></div>' % (ancho, alto, "".join(barras))
    texto = ('<p class="nota">Ingresos netos al mes. Son una referencia calculada con supuestos, no una promesa%s.</p>'
             % (": " + ", ".join(escenarios.get("rotulos") or []) if escenarios.get("rotulos") else ""))
    if meta:
        texto += "<p>Meta de ingresos (%s): %s %s al mes%s.</p>" % (
            "referencial, no decide ninguna puerta", numero(meta),
            escape(producto["criterios"]["moneda"]), "; para llegar harían falta unos %s usuarios activos por día" %
            numero(escenarios["dau_meta"]) if escenarios.get("dau_meta") else "")
    for aviso in escenarios.get("avisos") or []:  # el DAU de un comparable maduro infla el caso base (feedback #43)
        texto += "<p>%s %s.</p>" % (chip("Usuarios activos de un comparable maduro", "aviso", "⚠"), escape(llano(aviso)))
    derivados = [m for m, origen in (escenarios.get("dau_origen") or {}).items() if origen == "instalaciones"]
    if derivados:
        texto += ('<p class="nota">Usuarios activos de %s: derivados de las instalaciones nuevas y la retención (D1, D7 '
                  'y D30), como corresponde a una app nueva.</p>' % escape(y_lista(derivados)))
    citas = escenarios.get("fuentes")
    if citas:  # la fuente de cada caso de cada supuesto (feedback #79 f)
        texto += "<details><summary>Fuentes de cada caso (%d %s)</summary><ul>%s</ul></details>" % (
            len(citas), "supuesto" if len(citas) == 1 else "supuestos", "".join(
                "<li><b>%s</b> · %s</li>" % (escape(c["supuesto"]), escape(texto_fuentes_casos(c))) for c in citas))
    modelos = escenarios.get("modelos")
    if modelos is None:
        texto += '<p class="nota">Calculados con una versión anterior: sin el detalle por modelo de monetización.</p>'
    else:
        texto += "<details><summary>Modelos de monetización (%d)</summary><ul>%s</ul></details>" % (
            len(modelos), "".join("<li>%s %s · %s %s al mes en el caso base%s</li>" % (
                "✔" if m["viable"] else "✖", escape(m["nombre"]), escape(numero(m["base"])), escape(moneda),
                "" if m["viable"] else " · " + escape(motivo_modelo(m))) for m in modelos))
    return tarjeta("Escenarios de ingresos (solo referencia)", texto + grafico)


def seccion_hipotesis(carpeta, registro):
    filas = hipotesis(carpeta, registro)
    nota = ""
    if not filas:
        return tarjeta("Hipótesis más riesgosa", nota + '<p class="vacio">Sin validación documental todavía (sesión '
                                                        '3).</p>')
    riesgosas = [f for f in filas if f["riesgosa"]]
    tono = {"sostenida": "bien", "débil": "aviso", "refutada": "mal"}
    cuerpo = ""
    if riesgosas:
        fila = riesgosas[0]
        cuerpo += "<p><b>%s</b>%s</p><p>%s %s</p>" % (
            escape(fila["texto"]), ref(fila["id"]), chip(fila["veredicto"] or "sin veredicto",
                                                         tono.get(fila["veredicto"], "neutro")),
            escape("Se mide después del lanzamiento con: %s" % fila["metrica"] if fila["metrica"] else
                   "Sin métrica ni umbral definidos."))
    else:
        cuerpo += '<p class="vacio">Ninguna hipótesis marcada como la más riesgosa.</p>'
    cuerpo += "<details><summary>Todas las hipótesis (%d)</summary><ul>%s</ul></details>" % (len(filas), "".join(
        "<li>%s %s%s</li>" % (chip(f["veredicto"] or "sin veredicto", tono.get(f["veredicto"], "neutro")),
                              escape(f["texto"]), ref(f["id"])) for f in filas))
    return tarjeta("Hipótesis más riesgosa", '<p class="nota">La que el primer producto tiene que poner a prueba '
                                             'antes que nada.</p>' + nota + cuerpo)


def seccion_legal(producto, registro):
    """La matriz de cumplimiento de la 2c: el estado de cada diferenciador y forma de ingreso, y los avisos de abogado."""
    matriz = matriz_legal(producto)
    elementos = list(dict.fromkeys(elementos_diseno(producto, registro) + list(matriz)))
    if not elementos:
        return tarjeta("Legal y cumplimiento", '<p class="vacio">Sin diseño que revisar todavía (sesiones 2a a 2c).'
                                               '</p>')
    tono = {"permitida": "bien", "condiciones": "aviso", "no": "mal"}
    filas = "".join("<li>%s %s%s%s</li>" % (
        chip(ESTADOS_LEGALES[fila["estado"]] if fila else "sin revisar", tono.get((fila or {}).get("estado"), "neutro")),
        ref(elemento), escape(" · %s" % fila["condicion"]) if fila and fila.get("condicion") else "",
        " " + chip("revisar con un abogado", "aviso") if fila and fila.get("abogado") else "")
        for elemento, fila in ((e, matriz.get(e)) for e in elementos))
    abogado = [e for e in elementos if (matriz.get(e) or {}).get("abogado")]
    nota = ('<p class="nota">Revisión de un abogado recomendada antes de lanzar: %s.</p>' % escape(", ".join(abogado))
            if abogado else "")
    return tarjeta("Legal y cumplimiento", nota + "<ul>%s</ul>" % filas)


TONO_POLITICA = {"cumple": "bien", "pendiente": "aviso", "bloqueo": "mal", "no aplica": "neutro"}


def seccion_prd(carpeta, producto, registro):
    """El resumen del PRD cuando la sesión 4 corrió (feedback #45): el MVP (dentro y fuera), las semanas contra el
    presupuesto, la trazabilidad, los criterios de aceptación, las métricas HEART y los requisitos de políticas."""
    if not producto["sesiones"].get("4"):  # la sesión 4 todavía no corrió: 04-prd.md es la plantilla
        return ""
    datos = prd(carpeta, registro)
    if not datos["existe"] or not datos["funciones"]:
        return ""
    mvp = [f for f in datos["funciones"] if f["mvp"]]
    fuera = [f for f in datos["funciones"] if not f["mvp"]]
    presupuesto = float(producto["criterios"].get("presupuesto_semanas") or 0)
    semanas = sum(f["semanas"] for f in mvp)
    trazadas = [f for f in mvp if not f["faltas"]]
    sin_criterios = criterios_sin_aceptacion(mvp)
    principal = registro.principal()
    cifras = [
        (str(len(mvp)), "funcionalidad en el MVP" if len(mvp) == 1 else "funcionalidades en el MVP"),
        ("%s de %s" % (numero(semanas), numero(presupuesto)), "semanas del presupuesto"),
        ("%d de %d" % (len(trazadas), len(mvp)), "con trazabilidad (evidencia y métrica)"),
        ("%d de %d" % (len(mvp) - len(sin_criterios), len(mvp)), "con criterios de aceptación"),
        (str(len(datos["metricas"])), "métrica HEART" if len(datos["metricas"]) == 1 else "métricas HEART"),
    ]
    partes = ['<p class="nota">El producto mínimo que se va a construir (sesión 4): cada funcionalidad enlaza a su '
              'evidencia y a la métrica que dirá si funciona. La construcción la hace hb-implement, una funcionalidad '
              'a la vez.</p>',
              '<div class="cifras">%s</div>' % "".join('<div class="cifra"><b>%s</b><span>%s</span></div>' % (
                  escape(v), escape(t)) for v, t in cifras)]
    if principal:
        dentro = [f["id"] for f in mvp if principal["id"] in f["diferenciadores"]]
        partes.append("<p>%s</p>" % (chip("El diferenciador principal está en el MVP (%s)" % ", ".join(dentro), "bien",
                                          "✔") if dentro else chip("El diferenciador principal no está en el MVP",
                                                                   "mal", "✖")))
    else:
        partes.append("<p>%s</p>" % chip("Sin diferenciador principal: el MVP no tiene una razón para elegir la app",
                                         "mal", "✖"))

    def item(funcion):
        estado_ = chip("con trazabilidad", "bien", "✔") if not funcion["faltas"] else chip(
            "falta: %s" % "; ".join(funcion["faltas"]), "mal", "✖")
        criterios = chip(plural(funcion["aceptacion"], "criterio de aceptación", "criterios de aceptación"),
                         "bien" if funcion["aceptacion"] else "mal") if funcion["mvp"] or funcion["aceptacion"] else ""
        return '<li><p><b>%s</b>%s</p><div class="fila">%s%s<span class="nota">%s · RICE %s%s</span></div></li>' % (
            escape(funcion["nombre"]), ref(funcion["id"]), estado_, criterios, escape(plural(funcion["semanas"],
                                                                                            "semana")),
            escape(numero(funcion["rice"]) if funcion["rice"] is not None else "—"),
            escape(" · materializa %s" % ", ".join(funcion["diferenciadores"]) if funcion["diferenciadores"] else ""))

    partes.append("<h3>Dentro del MVP</h3><ul class=\"lista\">%s</ul>" % "".join(item(f) for f in mvp) if mvp
                  else '<p class="vacio">Ninguna funcionalidad marcada como MVP.</p>')
    if fuera:
        partes.append("<details><summary>Fuera del MVP (%d)</summary><ul class=\"lista\">%s</ul></details>" % (
            len(fuera), "".join(item(f) for f in fuera)))
    if datos["detalle_metricas"]:
        partes.append("<details><summary>Métricas HEART (%d)</summary><ul>%s</ul></details>" % (
            len(datos["detalle_metricas"]), "".join("<li><b>%s</b> · %s: %s → %s%s</li>" % (
                escape(m["id"]), escape(m["dimension"]), escape(m["metrica"]), escape(m["meta"] or "sin meta"),
                "" if m["completa"] else " " + chip("incompleta", "mal")) for m in datos["detalle_metricas"])))
    if datos["politicas"]:
        partes.append("<details><summary>Requisitos de políticas (%d)</summary><ul>%s</ul></details>" % (
            len(datos["politicas"]), "".join("<li>%s %s%s</li>" % (
                chip(estado_ or "sin estado", TONO_POLITICA.get(estado_, "neutro")), escape(requisito),
                (' <span class="nota">· %s</span>' % escape(datos["notas"].get(requisito)))
                if datos["notas"].get(requisito) else "") for requisito, estado_ in datos["politicas"])))
    return tarjeta("PRD · el producto mínimo", "".join(partes))


def seccion_costo(producto):
    consumo = producto.get("consumo") or []
    if not consumo:
        return tarjeta("Costo", '<p class="vacio">Sin consumo anotado: es opcional, y se anota con el comando consumo.</p>')
    filas = "".join("<tr><td>%s</td><td>%s</td></tr>" % (escape(nombre_consumo(f)), escape(texto_consumo(f)))
                    for f in consumo)
    return tarjeta("Costo", "<p><b>Total anotado:</b> %s%s</p><div class=\"tabla\"><table><thead><tr><th>Sesión"
                            "</th><th>Consumo</th></tr></thead><tbody>%s</tbody></table></div>" % (
                                escape(texto_total(consumo)),
                                escape(" (sin anotar: %s)" % ", ".join(sin_consumo(producto))
                                       if sin_consumo(producto) else ""), filas))


GLOSARIO = (
    ("Puerta", "Un punto de control donde el juez califica lo hecho y la idea sigue, recicla una parte, se pausa o "
               "se descarta."),
    ("Revisor", "Revisa cada sesión cerrada contra su lista: la aprueba o la devuelve una vez para corregir."),
    ("Juez", "Califica cada puerta con una rúbrica fija y da el veredicto: seguir, reciclar, pausar o descartar. Solo "
             "descarta con un motivo K1 a K6 y su evidencia; en el modo guiado, la decisión es tuya."),
    ("Motivo de descarte", "K1 prohibido en todas las tiendas, K2 evidencia medida de que no hay demanda, K3 no se "
                           "puede construir con lo que hay, K4 los números no dan ni en el caso optimista, K5 una "
                           "hipótesis crítica refutada sin corrección, K6 ninguna forma de ingreso permitida. La falta "
                           "de datos, el puntaje y la cantidad de competidores nunca lo son."),
    ("Prioridad", "El puntaje ordena la cartera: con menos de prioridad_baja puntos la idea va después, no se "
                  "descarta."),
    ("Hallazgo clave", "Una afirmación con fuentes de la que dependen el puntaje o una puerta."),
    ("Confirmado", "Tiene 3 fuentes independientes y vigentes (18 meses; 5 años para la estadística oficial y los "
                   "estudios académicos), una de ellas de los últimos 18 meses, y un dato medido si es de demanda o de "
                   "ingresos; en políticas basta el texto oficial."),
    ("Fecha aproximada", "Una fuente de la que solo se sabe el año cuenta desde el 1 de enero de ese año."),
    ("Confianza", "Qué tan sólida es la evidencia: alta, media, baja o sin evidencia. La calcula el script."),
    ("Sustituto", "Cómo se resuelve hoy la necesidad sin una app así: una función del sistema, una hoja de cálculo, "
                  "un grupo de chat."),
    ("Rival de referencia", "La alternativa gratis más fuerte, sea otra app o un sustituto: la 2a posiciona el valor "
                            "agregado frente a ella. Igualarla no descarta nada."),
    ("Paridad", "Un diferenciador que solo iguala al rival: es lo básico para competir, no una razón para elegir la "
                "app."),
    ("Dato acumulado", "Descargas o valoraciones desde el lanzamiento: contexto, no la demanda de hoy."),
    ("Vacío", "Un mercado, idioma o tienda sin fuentes, con su motivo (límite de las herramientas, sin resultados o "
              "sin presupuesto)."),
    ("Referencias", "Los códigos como H-DEM-1 (hallazgo), S-COM-2 (fuente), D-1 (diferenciador) o C-3 (competidor) "
                    "son los identificadores del registro de la idea."),
)


def html_reporte(carpeta, producto, registro):
    estado = estado_idea(carpeta, producto)
    tipo = tipo_de(producto)
    cabecera = '<h1>%s</h1><p class="sub">%s Creada el %s · reporte generado el %s.</p>' % (
        escape(producto["nombre"]), escape(TIPOS_LLANO.get(tipo, "Tipo de idea sin registrar todavía.")),
        escape(producto.get("creado", "")), escape(fecha_corta(ahora())))
    secciones = [
        cabecera, seccion_veredicto(carpeta, producto, estado),
        seccion_resumen(carpeta, producto, registro, estado),
        seccion_puntaje(producto, registro),
        seccion_puertas(carpeta, producto, registro), seccion_diferenciadores(producto, registro),
        seccion_hallazgos(registro), seccion_peldanos(producto, registro), seccion_competidores(registro),
        seccion_cobertura(producto, registro),
        seccion_escenarios(producto), seccion_legal(producto, registro), seccion_hipotesis(carpeta, registro),
        seccion_prd(carpeta, producto, registro),
        seccion_costo(producto),
        tarjeta("Glosario", "<details><summary>Qué significa cada término</summary><ul>%s</ul></details>" % "".join(
            "<li><b>%s:</b> %s</li>" % (escape(t), escape(d)) for t, d in GLOSARIO)),
        "<footer>Generado por hb-product %s con los datos de esta carpeta. La confianza se calcula con la fecha del "
        "reporte. Se regenera solo al decidir cada puerta y al archivar; a mano, con <code>producto.py reporte</code>."
        "</footer>" % VERSION,
    ]
    return pagina("%s · reporte" % producto["nombre"], "\n".join(secciones))


def escribir_reporte(carpeta):
    """Genera <carpeta>/reporte.html con lo que hay en el disco y devuelve su ruta."""
    producto = cargar(carpeta)
    ruta = carpeta / REPORTE
    escribir(ruta, html_reporte(carpeta, producto, Registro(carpeta, producto["criterios"])))
    return ruta


def regenerar_reporte(carpeta):
    """Regenera el reporte después de una decisión o de archivar; si falla, lo dice sin deshacer nada."""
    try:
        print("· Reporte actualizado: %s" % escribir_reporte(carpeta))
    except Exception as error:  # el reporte nunca deshace una decisión ya registrada
        print("⚠ No se pudo regenerar el reporte (%s: %s). La decisión quedó registrada; `reporte` lo reintenta." % (
            type(error).__name__, error))


def carpeta_de_idea(args):
    """La carpeta de la idea del reporte: la activa o, con --idea, una archivada."""
    carpeta = resolver_carpeta(args)
    if args.idea:
        elegida = next((ruta for ruta in ideas_archivadas(carpeta) if ruta.name == args.idea), None)
        if not elegida:
            raise Fallo("No existe la idea archivada '%s'. Las que hay: %s" % (args.idea, ", ".join(
                ruta.name for ruta in ideas_archivadas(carpeta)) or "ninguna"))
        return elegida
    if not (carpeta / "producto.json").exists():
        archivadas = ideas_archivadas(carpeta)
        if len(archivadas) == 1:
            return archivadas[0]
        if archivadas:
            raise Fallo("No hay ninguna idea activa en %s. Elige una archivada con --idea: %s" % (
                carpeta, ", ".join(ruta.name for ruta in archivadas)))
    return carpeta


def cmd_reporte(args):
    carpeta = carpeta_de_idea(args)
    ruta = escribir_reporte(carpeta)
    print("✔ Reporte de \"%s\": %s" % (cargar(carpeta)["nombre"], ruta))
    print("Siguiente paso: ábrelo en el navegador (un solo archivo, sin red). Se regenera solo al decidir cada puerta "
          "y al archivar.")


SALTAR_CARPETAS = ("node_modules", "__pycache__", "build", "dist", "venv", "Pods", "DerivedData")


def buscar_ideas(raiz, profundidad=6):
    """Las carpetas con un producto.json de hb-product bajo la raíz (en curso y archivadas), sin seguir enlaces."""
    encontradas = []
    base = len(raiz.parts)
    for actual, carpetas, archivos in os.walk(str(raiz)):
        ruta = Path(actual)
        carpetas[:] = sorted(c for c in carpetas if not c.startswith(".") and c not in SALTAR_CARPETAS
                             and len(ruta.parts) - base < profundidad)
        if "producto.json" in archivos:
            try:
                datos = leer_json(ruta / "producto.json", {})
            except Fallo:  # JSON roto: va al tablero como "no se pudo leer"
                encontradas.append(ruta)
                continue
            if isinstance(datos, dict) and {"nombre", "sesiones", "criterios"} <= set(datos):
                encontradas.append(ruta)
    return encontradas


def html_tablero(raiz, filas, fallidas):
    conteo = {clave: sum(1 for f in filas if f["estado"]["clave"] == clave) for clave in ORDEN_ESTADOS}
    tonos = TONO_ESTADO
    cifras = '<div class="cifras">%s</div><p class="nota">%s</p>' % ("".join(
        '<div class="cifra"><b>%d</b><span>%s</span></div>' % (conteo[c], escape(ESTADOS_IDEA[c][0].lower()))
        for c in ORDEN_ESTADOS), escape(EXPLICACION_ESTADOS))
    renglones = []
    for fila in filas:
        estado, puntaje = fila["estado"], fila["puntaje"]
        ultima = estado["ultima"]
        renglones.append(
            '<li><div class="fila"><h3>%s</h3>%s%s<span class="nota">%s</span></div>'
            '<div class="dato"><div><b>Puntaje:</b> %s<br><span class="nota">prioridad baja bajo %d%s</span></div>'
            '%s<div class="nota"><b>Última puerta:</b> %s</div></div>%s<p><b>%s</b> %s</p></li>' % (
                '<a href="%s">%s</a>' % (escape(fila["enlace"], quote=True), escape(fila["nombre"]))
                if fila["enlace"] else escape(fila["nombre"]),
                '<span class="nota">%s</span>' % escape(fila["distingue"]) if fila.get("distingue") else "",
                chip(estado["etiqueta"], tonos[estado["clave"]], estado["icono"]),
                escape("idea %s" % fila["tipo"] if fila["tipo"] else "tipo sin registrar"),
                "%d/25 · confianza %s" % (puntaje, NIVELES[fila["confianza"]]) if puntaje is not None
                else "sin puntaje", fila["baja"],
                " · valor agregado %d/5" % fila["valor"] if fila.get("valor") else "",
                barra(puntaje, 25, "%s: %d de 25" % (fila["nombre"], puntaje), marca=fila["baja"])
                if puntaje is not None else "<span></span>",
                escape("puerta %d · %s · %s" % (ultima["puerta"], DECISIONES_LLANO[ultima["decision"]].lower(),
                                                 fecha_corta(ultima["fecha"])[:10]) if ultima else "ninguna"),
                fila["banner"], "Motivo:" if estado["archivo"] or estado["clave"] == "lista" else "Siguiente paso:",
                escape(fila["motivo"])))
    tabla_html = ('<ul class="lista">%s</ul>' % "".join(renglones)) if filas else \
        '<p class="vacio">No se encontró ninguna idea.</p>'
    aviso = ""
    if fallidas:
        aviso = tarjeta("No se pudieron leer", "<ul>%s</ul>" % "".join(
            "<li>%s: %s</li>" % (escape(ruta), escape(motivo)) for ruta, motivo in fallidas))
    cuerpo = ('<h1>Tablero de ideas</h1><p class="sub">%s bajo esta carpeta · generado el %s. Cada nombre '
              'abre su reporte.</p>%s%s<footer>Generado por hb-product %s. Se regenera con <code>producto.py tablero '
              '--raiz &lt;carpeta&gt;</code>. Las ideas van ordenadas por estado y, dentro de cada uno, por puntaje y '
              'confianza; la barra marca la prioridad baja. Cada puerta la califica el juez.</footer>' % (
                  plural(len(filas), "idea"), escape(fecha_corta(ahora())), tarjeta("Resumen", cifras, "resumen"),
                  tarjeta("Ideas", tabla_html) + aviso, VERSION))
    return pagina("Tablero de ideas", cuerpo, MARCA_TABLERO + "\n")


# Tablero siempre al día (feedback #48): nuevo, cerrar, decidir, archivar y reabrir lo regeneran en la carpeta raíz de
# las ideas, sin pisar nunca un index.html que no generó `tablero`.
MARCA_TABLERO = '<meta name="generator" content="hb-product tablero">'


def es_tablero(ruta):
    """True si ese index.html lo generó `tablero`: con la marca de ahora o, uno anterior a la marca, con su título y su
    pie."""
    try:
        texto = ruta.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return MARCA_TABLERO in texto or ("<title>Tablero de ideas</title>" in texto and "Generado por hb-product" in texto)


def base_de_idea(carpeta):
    """La carpeta activa de una idea: la misma o, si está archivada (`<carpeta>/archivo/<nombre>/`), la de arriba."""
    carpeta = Path(os.path.abspath(str(carpeta)))
    return carpeta.parent.parent if carpeta.parent.name == "archivo" else carpeta


def en_repo(ruta):
    """True si la carpeta está dentro de un repositorio git (ella o alguna de arriba tiene `.git`)."""
    return any((r / ".git").exists() for r in [ruta] + list(ruta.parents))


def raiz_tablero(carpeta, producto):
    """La carpeta raíz de las ideas, donde vive el tablero: (ruta o None, de dónde sale). En este orden: la guardada en
    producto.json (`--raiz`, relativa a la carpeta de la idea, así sobrevive a archivarla o copiarla); si no, la carpeta
    más cercana hacia arriba que ya tiene un tablero (`<raíz>/<idea>/product/` y `<raíz>/<idea>/` funcionan igual); si
    no, la que contiene la carpeta de la idea, salvo dentro de un repositorio, donde un index.html nuevo puede servirse
    como página: ahí hace falta `--raiz`."""
    base = base_de_idea(carpeta)
    if producto.get("raiz"):
        return Path(os.path.normpath(str(base / producto["raiz"]))), "guardada"
    for ancestro in [base] + list(base.parents):
        if es_tablero(ancestro / TABLERO):
            return ancestro, "tablero"
    if en_repo(base.parent):
        return None, "repositorio"
    return base.parent, "carpeta de arriba"


def fijar_raiz(carpeta, producto, valor):
    """Guarda en producto.json la carpeta raíz de las ideas (`--raiz`), relativa a la carpeta de la idea."""
    raiz = Path(os.path.abspath(os.path.expanduser(valor)))
    if not raiz.is_dir():
        raise Fallo("--raiz: no existe la carpeta %s" % raiz)
    base = base_de_idea(carpeta)
    producto["raiz"] = os.path.relpath(str(raiz), str(base))
    if raiz != base and raiz not in base.parents:
        print("⚠ La idea no está dentro de %s: el tablero de esa carpeta no la va a listar." % raiz)
    return raiz


def actualizar_tablero(carpeta, producto, silencio=True):
    """Regenera el tablero de la carpeta raíz de las ideas después de un comando que cambia el estado de una idea.
    Nunca hace fallar el comando: si no puede, lo dice en una línea. No regenera ningún reporte (eso lo hacen las
    puertas, archivar, reabrir y `tablero`): una idea sin reporte todavía sale sin enlace."""
    try:
        raiz, motivo = raiz_tablero(carpeta, producto)
        if raiz is None:
            if not silencio:
                print("· Tablero: la carpeta está dentro de un repositorio y no tiene raíz fijada; para tenerlo al día, "
                      "fíjala con `--raiz <carpeta de tus ideas>` (por ejemplo, en `nuevo` o en `cerrar`).")
            return None
        destino = raiz / TABLERO
        if destino.exists() and not es_tablero(destino):
            print("⚠ Tablero sin actualizar: %s no lo generó `tablero` y no se pisa; fija otra raíz con `--raiz`." %
                  destino)
            return None
        destino, _, _ = escribir_tablero(raiz, reportes=False)
        print("· Tablero actualizado: %s" % destino)
        return destino
    except Exception as error:  # el tablero nunca deshace ni hace fallar el comando principal
        print("⚠ No se pudo actualizar el tablero (%s: %s); `tablero --raiz <carpeta>` lo reintenta." % (
            type(error).__name__, error))
        return None


def escribir_tablero(raiz, reportes=True):
    """Escribe <raíz>/index.html con las ideas que encuentra debajo: (destino, filas, fallidas). Con reportes, también
    regenera el reporte de cada idea. Nunca pisa un index.html que no generó `tablero`."""
    if not raiz.is_dir():
        raise Fallo("No existe la carpeta %s" % raiz)
    destino = raiz / TABLERO
    if destino.exists() and not es_tablero(destino):
        raise Fallo("%s no lo generó `tablero`: no se pisa. Muévelo o elige otra carpeta raíz." % destino)
    filas, fallidas = filas_tablero(raiz, reportes)
    escribir(destino, html_tablero(raiz, filas, fallidas))
    return destino, filas, fallidas


def filas_tablero(raiz, reportes=True):
    filas, fallidas = [], []
    for carpeta in buscar_ideas(raiz):
        try:
            producto = cargar(carpeta)
            registro = Registro(carpeta, producto["criterios"])
            ruta = carpeta / REPORTE
            if reportes:
                escribir(ruta, html_reporte(carpeta, producto, registro))
        except (Fallo, KeyError, TypeError, ValueError) as error:
            fallidas.append((str(carpeta), "%s" % error))
            continue
        estado = estado_idea(carpeta, producto)
        puntaje = producto.get("puntaje")
        filas.append({
            "nombre": producto["nombre"], "tipo": tipo_de(producto) or "", "estado": estado,
            "puntaje": puntaje["total"] if puntaje else None, "confianza": confianzas(registro)[1] if puntaje else 0,
            "valor": nota_valor(registro) if registro.diferenciadores else None,
            "baja": int(producto["criterios"].get("prioridad_baja") or 12),
            "motivo": estado["motivo"] or paso_corto(carpeta, producto, registro),
            "banner": seccion_veredicto(carpeta, producto, estado, compacto=True), "recorrido": recorrido(carpeta),
            "enlace": Path(os.path.relpath(str(ruta), str(raiz))).as_posix() if ruta.exists() else None,
            "carpeta": Path(os.path.relpath(str(carpeta), str(raiz))).as_posix(), "creado": producto.get("creado", ""),
            "fecha": max([producto.get("creado", "")] + [d.get("fecha", "") for d in decisiones(carpeta)]
                         + [(estado["archivo"] or {}).get("fecha", "")]),
        })
    # la cartera: por estado y, dentro de cada uno, por puntaje y confianza (el total ordena, no descarta)
    filas.sort(key=lambda f: f["fecha"], reverse=True)
    filas.sort(key=lambda f: (ORDEN_ESTADOS.index(f["estado"]["clave"]), -(f["puntaje"] or 0), -f["confianza"]))
    repetidos = {normal(f["nombre"]) for f in filas if sum(1 for g in filas if normal(g["nombre"]) == normal(
        f["nombre"])) > 1}
    for fila in filas:  # dos ideas con el mismo nombre se distinguen por su carpeta y su fecha de creación
        fila["distingue"] = "carpeta %s%s" % (fila["carpeta"], " · creada el %s" % fila["creado"] if fila["creado"]
                                              else "") if normal(fila["nombre"]) in repetidos else ""
    return filas, fallidas


def cmd_tablero(args):
    raiz = Path(os.path.abspath(os.path.expanduser(args.raiz)))
    destino, filas, fallidas = escribir_tablero(raiz)
    print("✔ Tablero con %s: %s" % (plural(len(filas), "idea"), destino))
    for fila in filas:
        if titulo_final(fila["estado"]):  # el estado final con el recorrido por las puertas (feedback #45)
            detalle = " · %s" % " · ".join(p["texto"] for p in fila["recorrido"]) if fila["recorrido"] else ""
            print("  · %s · %s%s · %s" % (fila["nombre"] + (" (%s)" % fila["distingue"] if fila["distingue"] else ""),
                                          titulo_final(fila["estado"]), detalle, fila["enlace"]))
            continue
        print("  · %s · %s%s · %s" % (fila["nombre"] + (" (%s)" % fila["distingue"] if fila["distingue"] else ""),
                                      fila["estado"]["etiqueta"], " · %d/25" % fila["puntaje"]
                                      if fila["puntaje"] is not None else "", fila["enlace"]))
    for ruta, motivo in fallidas:
        print("⚠ No se pudo leer %s: %s" % (ruta, motivo))
    print("Siguiente paso: abre %s en el navegador; cada nombre lleva a su reporte (regenerado ahora)." % destino)


# ---------------------------------------------------------------------------------------------------------------
# Línea de comandos

SOLO_LECTURA = ("tipo", "matriz", "triangulacion", "validacion", "trazabilidad", "puerta", "cobertura", "resenas",
                "uso")  # `ingresos` y `cumplimiento` sin opciones también leen, pero escriben con ellas: van con candado
# reporte y tablero solo escriben su HTML, de forma atómica: no necesitan el candado de la carpeta
SIN_CANDADO = ("nuevo", "siguiente", "estado", "reabrir", "reporte", "tablero", "migrar")


def agregar_objetivo(sub):
    sub.add_argument("--mercados", help="países o regiones del lanzamiento: MX,ES,BR")
    sub.add_argument("--idiomas", help="idiomas del lanzamiento: es,pt")
    sub.add_argument("--tiendas", help="google-play,app-store, o ninguna")


def agregar_raiz(sub):
    sub.add_argument("--raiz", help="la carpeta raíz de tus ideas, donde vive el tablero (index.html) que se regenera "
                                    "solo; queda guardada en producto.json")


def parser():
    principal = argparse.ArgumentParser(prog="producto.py", description="Herramienta de hb-product %s" % VERSION)
    comandos = principal.add_subparsers(dest="comando", metavar="<comando>")
    comandos.required = True

    def comando(nombre, funcion, ayuda):
        sub = comandos.add_parser(nombre, help=ayuda, description=ayuda)
        sub.add_argument("--carpeta", help="carpeta del producto (por defecto, la de AGENTS.md o ./%s)"
                         % CARPETA_DEFECTO)
        sub.set_defaults(funcion=funcion)
        return sub

    sub = comando("nuevo", cmd_nuevo, "Crea la estructura desde las plantillas y escribe estado.md")
    sub.add_argument("--nombre", required=True)
    sub.add_argument("--meta", help="ingreso neto al mes desde el que vale la pena (referencial: nunca decide una "
                                    "puerta)")
    sub.add_argument("--moneda", help="moneda de la meta y de los costos (por defecto USD)")
    sub.add_argument("--semanas", help="presupuesto de semanas para el MVP")
    sub.add_argument("--autonomo", action="store_true",
                     help="modo autónomo: el juez decide cada puerta y nadie se detiene por un dato")
    sub.add_argument("--confirmar-descartes", dest="confirmar_descartes", action="store_true",
                     help="en el modo autónomo, un descarte del juez deja la idea pausada para que la revise el dueño")
    agregar_encargo(sub)
    agregar_objetivo(sub)
    agregar_raiz(sub)

    sub = comando("encargo", cmd_encargo, "Muestra o registra el encargo del dueño (sesión 0; después, con motivo)")
    agregar_encargo(sub)
    sub.add_argument("--motivo", help="obligatorio después de cerrar la sesión 0")

    sub = comando("criterio", cmd_criterio, "Muestra los criterios o cambia uno (después de la sesión 0, con motivo)")
    sub.add_argument("--clave")
    sub.add_argument("--valor")
    sub.add_argument("--motivo")

    sub = comando("tipo", cmd_tipo, "Muestra el tipo de idea o lo registra (provisional en la sesión 0; lo confirma 1a)")
    grupo = sub.add_mutually_exclusive_group()
    for tipo in TIPOS_IDEA:
        grupo.add_argument("--" + tipo, action="store_true")
    sub.add_argument("--motivo")
    sub.add_argument("--provisional", action="store_true",
                     help="sesión 0: el tipo del triaje, antes de lanzar las líneas; la sesión 1a lo confirma")

    sub = comando("fuente", cmd_fuente, "Registra una fuente y devuelve su ID (S-…)")
    sub.add_argument("--linea", required=True, help=", ".join(LINEAS))
    sub.add_argument("--url", help="la página pública")
    sub.add_argument("--archivo", help="un CSV de reseñas exportado por el usuario, en vez de --url")
    sub.add_argument("--publicada",
                     help="obligatorio en una fuente nueva: la fecha real de publicación (AAAA-MM-DD, AAAA-MM o AAAA si solo se sabe el año), "
                          "desconocida o, con --archivo, auto")
    sub.add_argument("--consultada", help="AAAA-MM-DD (por defecto, hoy)")
    sub.add_argument("--vivo", action="store_true",
                     help="dato vivo de una ficha o de una búsqueda (instalaciones, precios, valoraciones, orden de "
                          "resultados): su fecha es la de consulta, en vez de --publicada; la «última actualización» "
                          "de la ficha va en el resumen")
    sub.add_argument("--tipo", choices=TIPOS_FUENTE,
                     help="obligatorio en una fuente nueva. oficial: el texto de una política de tienda o de una ley (con --version o --publicada)")
    sub.add_argument("--version", help="versión o fecha de la norma, para --tipo oficial")
    sub.add_argument("--clase", choices=sorted(CLASES_VIGENCIA),
                     help="vigencia larga: estadistica (censo o encuesta nacional: hasta una edición más nueva, máximo "
                          "5 años) o academica (estudio académico: 5 años); sin ella, 18 meses")
    sub.add_argument("--reemplaza", metavar="S-…", help="con --clase estadistica: la edición anterior que reemplaza")
    sub.add_argument("--acumulado", action="store_true",
                     help="dato medido acumulado (descargas o valoraciones desde el lanzamiento): contexto, no señal "
                          "actual de demanda")
    sub.add_argument("--extracto", action="store_true",
                     help="lo visto solo en el extracto de un resultado de búsqueda, sin abrir la página: no cuenta "
                          "como lectura y queda marcado (cuenta para la confianza como cualquier fuente; una norma, "
                          "--tipo oficial, vista así no basta sola: se lee en su página)")
    sub.add_argument("--misma-lectura", dest="misma_lectura", metavar="S-…",
                     help="la fuente de la misma línea con la que salió de una sola lectura (una API pública que "
                          "devuelve las fichas de varios mercados): juntas cuentan como una lectura; no cambia la "
                          "independencia ni la confianza")
    sub.add_argument("--peldano", type=int, choices=sorted(PELDANOS), help="obligatorio en una fuente nueva")
    sub.add_argument("--resumen", help="obligatorio en una fuente nueva; 3 líneas como máximo. Con una URL ya "
                                       "registrada, basta lo que se agrega (--mercados, --idiomas, --tiendas)")
    sub.add_argument("--autor", help="la app, la empresa o el medio que publica; nunca un nombre de usuario")
    sub.add_argument("--editor", metavar="NOMBRE|C-…",
                     help="el editor del producto que describe la fuente (su web, su nota de prensa, su ficha): las "
                          "fuentes de un mismo editor cuentan como un solo autor. La misma app en la URL de la tienda "
                          "y la fila de la matriz ya lo juntan solas; no va con reseñas de usuarios")
    sub.add_argument("--mercados", help="mercados del objetivo que cubre esta fuente (MX,ES)")
    sub.add_argument("--idiomas", help="idiomas del objetivo que cubre (es,pt)")
    sub.add_argument("--tiendas", help="tiendas del objetivo que cubre (google-play,app-store)")

    sub = comando("hallazgo", cmd_hallazgo, "Registra un hallazgo (H-…) con su implicación (--implica o "
                  "--sin-implicacion) y calcula su confianza. Con --id H-… y solo --implica, se la agrega a uno ya "
                  "registrado, aunque su sesión esté cerrada. Con --id H-… "
                  "--competidor C-…, enlaza un hallazgo ya registrado a filas de la matriz (las que la 1a creó "
                  "después), sin cambiar su ID ni su confianza: solo agrega enlaces y sirve con la sesión ya cerrada. "
                  "Con --id H-… --fuentes S-…, le suma fuentes sin cambiar su ID y recalcula su confianza, y con --id "
                  "H-… --en-contra S-…, evidencia en contra, y con --id H-… --texto, corrige su texto sin cambiar su ID: las tres "
                  "piden la sesión dueña del hallazgo abierta")
    sub.add_argument("--id", metavar="H-…", help="un hallazgo ya registrado: con --competidor, le agrega esos "
                                                  "competidores de la matriz; con --fuentes o --en-contra, le suma "
                                                  "esas fuentes a favor o en contra (sin --linea ni --texto)")
    sub.add_argument("--linea", help="obligatorio sin --id: " + ", ".join(LINEAS))
    sub.add_argument("--texto", help="obligatorio sin --id; con --id, corrige el texto de un hallazgo ya registrado "
                                     "sin cambiar su ID (con la sesión dueña abierta)")
    sub.add_argument("--fuentes", help="obligatorio sin --id: S-…,S-…")
    sub.add_argument("--en-contra", dest="en_contra", help="fuentes con evidencia en contra")
    sub.add_argument("--sin-contra", dest="sin_contra", metavar='"<qué buscaste>"',
                     help="lleva un texto: qué se buscó en contra cuando no apareció nada (por ejemplo, --sin-contra "
                          "\"Se buscaron quejas por pagos únicos: nada\"); no es una marca suelta")
    sub.add_argument("--critico", action="store_true", help="hallazgo clave: sostiene el puntaje o una puerta")
    sub.add_argument("--competidor", "--competidores", dest="competidores",
                     help="competidores a los que se refiere, por su ID en la matriz (C-3,C-5); sin fila todavía, por "
                          "la URL de su ficha o su nombre")
    sub.add_argument("--bloquea", help="líneas politicas y cumplimiento: tiendas del objetivo que nombran la categoría o la rechazan "
                                       "(google-play,app-store)")
    sub.add_argument("--implica", help="qué hacemos con esto en el producto (toda la data se usa). Con --id H-… y "
                                       "nada más, se lo agrega a uno ya registrado, aunque su sesión esté cerrada")
    sub.add_argument("--sin-implicacion", dest="sin_implicacion", help="por qué este hallazgo no implica nada")
    sub.add_argument("--reune", metavar="H-…", help="sin --id: hallazgos de otra línea (de una sesión cerrada) que el "
                                                    "nuevo reúne con sus fuentes nuevas para fortalecerlos: lleva sus "
                                                    "fuentes a favor y en contra y sigue sus reglas de triangulación")

    sub = comando("confianza", cmd_confianza, "Baja la confianza de un hallazgo, con su motivo (nunca la sube)")
    sub.add_argument("--hallazgo", required=True)
    sub.add_argument("--bajar", required=True, choices=("baja", "media"))
    sub.add_argument("--motivo", required=True)

    sub = comando("competidor", cmd_competidor, "Registra o completa una fila de la matriz de competidores (C-…)")
    sub.add_argument("--nombre", help="obligatorio, salvo con --sin-rival")
    sub.add_argument("--peldano", type=int, choices=(1, 2, 3, 4),
                     help="1 directo, 2 variante, 3 análogo, 4 sustituto (obligatorio, salvo con --sin-rival)")
    sub.add_argument("--fuentes", help="S-…,S-… (obligatorio, salvo con --sin-rival)")
    sub.add_argument("--rival", action="store_true",
                     help="la alternativa gratis más fuerte, sea sustituto o competidor directo: la referencia del "
                          "posicionamiento en la 2a (una sola; marcar otra reemplaza a la anterior). Con --tienda, la de "
                          "esa tienda del objetivo")
    sub.add_argument("--sin-rival", dest="sin_rival", metavar="MOTIVO",
                     help="en vez de una fila: por qué ninguna alternativa gratis resuelve la necesidad (con --tienda, "
                          "en esa tienda)")
    sub.add_argument("--tienda", help="con --rival o --sin-rival: la tienda del objetivo de la que es (google-play, "
                                      "app-store); sin ella, vale para todas. Marcar el de una tienda reemplaza solo al "
                                      "de esa tienda")
    sub.add_argument("--descargas", help="número, 100k o 1M")
    sub.add_argument("--valoraciones", help="cantidad de valoraciones, cuando la fuente no da descargas (App Store): "
                                            "tracción estimada desde `traccion_valoraciones`")
    sub.add_argument("--nota")
    sub.add_argument("--actualizada", help="fecha de la última actualización (AAAA-MM)")
    sub.add_argument("--precio")
    sub.add_argument("--modelo", help="gratis, anuncios, compra única, suscripción…")
    sub.add_argument("--anuncios", type=valor_anuncios, metavar="{ninguno,pocos,muchos,si,no}",
                     help="ninguno, pocos o muchos; si la ficha solo dice «Contiene anuncios», si (queda «sí, sin "
                          "saber cuántos»); no equivale a ninguno")
    sub.add_argument("--tamano-mb", dest="tamano_mb")
    sub.add_argument("--idiomas", help="es,en")
    sub.add_argument("--permisos", help="ubicacion,camara o ninguno")
    sub.add_argument("--sin-conexion", dest="sin_conexion", choices=("si", "no", "parcial"))
    sub.add_argument("--accesibilidad")
    sub.add_argument("--plataformas", help="android,ios,web")
    sub.add_argument("--funciones", help="funcionalidades clave, separadas por ;")
    sub.add_argument("--traccion", help="nota de tracción (contexto, no cuenta): cuentan --descargas desde el umbral "
                                        "o --respaldo")
    sub.add_argument("--respaldo", help="respaldo institucional que da tracción sin descargas (un ministerio, un "
                                        "organismo), documentado en las fuentes de la fila")
    sub.add_argument("--sustituto", choices=sorted(SUSTITUTOS),
                     help="con --peldano 4: nativo (viene con el sistema), gratuito o pago")
    sub.add_argument("--resuelve", choices=sorted(RESUELVE),
                     help="con --peldano 4: si el sustituto ya resuelve la necesidad (si, parcial o no)")

    comando("matriz", cmd_matriz, "Muestra la matriz de competidores con los hallazgos enlazados a cada uno")

    sub = comando("intento", cmd_intento, "Registra la búsqueda de intentos anteriores de la misma idea")
    sub.add_argument("--resultado", required=True, choices=("sin-rastro", "fracaso-demanda", "fracaso-otra-causa"))
    sub.add_argument("--texto", required=True, help="qué se buscó y qué apareció")
    sub.add_argument("--fuentes", help="S-…,S-…")

    sub = comando("objetivo", cmd_objetivo, "Muestra o registra los mercados, idiomas y tiendas de la idea (sesión 0)")
    agregar_objetivo(sub)
    sub.add_argument("--motivo", help="obligatorio después de cerrar la sesión 0")

    sub = comando("vacio", cmd_vacio, "Registra un mercado, idioma o tienda del objetivo, o un peldaño, que quedó sin "
                                      "fuentes")
    sub.add_argument("--linea", required=True, help="cualquier línea: %s" % ", ".join(LINEAS))
    sub.add_argument("--mercado")
    sub.add_argument("--idioma")
    sub.add_argument("--tienda")
    sub.add_argument("--peldano", type=int, choices=sorted(PELDANOS),
                     help="un peldaño de la escalera que se buscó sin resultado (o no se pudo buscar), con su motivo")
    sub.add_argument("--motivo", required=True, choices=sorted(MOTIVOS_VACIO),
                     help="herramienta (página dinámica o bloqueada, un 403 o un PDF sin herramienta para extraer "
                          "su texto: una lectura fallida no cuenta como lectura), sin-resultados o presupuesto")
    sub.add_argument("--texto", required=True, help="qué se intentó y qué pasó")
    sub.add_argument("--buscadas", metavar='"<dónde>"',
                     help="con --motivo sin-resultados: dónde se buscó (tiendas, foros, buscadores, reportes); "
                          "obligatorio con --peldano, para que «se buscó y no hay» diga dónde")

    sub = comando("cobertura", cmd_cobertura, "Lista por línea los mercados, idiomas y tiendas sin fuentes")
    sub.add_argument("--linea", help=", ".join(COBERTURA_LINEAS))

    sub = comando("resenas", cmd_resenas, "Muestra las reseñas de un CSV exportado, sin columnas de autor")
    sub.add_argument("--archivo", required=True)
    sub.add_argument("--estrellas", default="1-3", help="número o rango (por defecto 1-3)")
    sub.add_argument("--idioma")
    sub.add_argument("--desde", help="AAAA-MM-DD")
    sub.add_argument("--limite", type=int, default=30)

    sub = comando("diferenciador", cmd_diferenciador, "Registra un diferenciador (D-…) de la sesión 2a: con evidencia "
                  "(--hallazgos) o como apuesta de diseño (--apuesta --metrica --umbral). Con --id D-…, corrige uno "
                  "registrado. Sin opciones, lista los registrados")
    sub.add_argument("--id", metavar="D-…", help="un diferenciador ya registrado: corrige --motivo, --copiable, "
                                                  "--se-ve, --semanas, --metrica o --umbral sin cambiar su ID")
    sub.add_argument("--origen", choices=sorted(ORIGENES_VALOR),
                     help="obligatorio sin --id: de dónde sale el valor agregado (recorrido, momento, sin-competencia, "
                          "queja, otra-categoria, segmento, ventaja)")
    sub.add_argument("--vector", help="opcional: %s" % ", ".join(VECTORES))
    sub.add_argument("--texto", help="obligatorio sin --id")
    sub.add_argument("--hallazgos", help="H-…,H-…: la evidencia (obligatoria sin --apuesta)")
    sub.add_argument("--apuesta", action="store_true",
                     help="apuesta de diseño: nadie lo pidió todavía; va con --metrica y --umbral y se mide después del "
                          "lanzamiento")
    sub.add_argument("--metrica", help="con --apuesta: qué se mide después del lanzamiento")
    sub.add_argument("--umbral", help="con --apuesta: desde qué valor la apuesta funcionó")
    sub.add_argument("--basica", action="store_true",
                     help="una falla básica de los competidores que la app resuelve: entra al MVP aunque sea fácil de "
                          "copiar")
    sub.add_argument("--se-ve", dest="se_ve", choices=("ficha", "uso"), help="obligatorio sin --id")
    sub.add_argument("--copiable", choices=("baja", "media", "alta"), help="obligatorio sin --id")
    sub.add_argument("--motivo", help="obligatorio sin --id: por qué es difícil o fácil de copiar")
    sub.add_argument("--semanas", help="obligatorio sin --id: semanas estimadas para construirlo")
    sub.add_argument("--principal", action="store_true")

    sub = comando("frente", cmd_frente, "Compara un diferenciador con un competidor (posicionamiento; no descarta)")
    sub.add_argument("--id", required=True, help="el diferenciador (D-…)")
    sub.add_argument("--rival", help="C-…: la fila de la matriz con la que se compara (por defecto, el rival marcado)")
    sub.add_argument("--resultado", required=True, choices=sorted(COMPARACIONES), help="supera, iguala o no")
    sub.add_argument("--hallazgos", required=True, help="H-…,H-…: la evidencia de la comparación")
    sub.add_argument("--texto", required=True, help="en qué lo supera o lo iguala, en una frase")

    sub = comando("principal", cmd_principal, "Elige el diferenciador principal (con la sesión 2a abierta)")
    sub.add_argument("--id", required=True)

    sub = comando("propuesta", cmd_propuesta, "Deja un cambio a una sesión cerrada como propuesta para la puerta")
    sub.add_argument("--texto", required=True, help="qué cambiar y por qué")
    sub.add_argument("--ajustar", help="la sesión que habría que reciclar para aplicarla (por ejemplo, 2a)")
    sub.add_argument("--sesion", help="la sesión que la propone (por defecto, la abierta; en la puerta, con todas "
                                         "cerradas, la última que cerró antes de ella)")
    sub.add_argument("--hallazgos", help="lo que resuelve al ajustar: los hallazgos a triangular o confirmar, H-1,H-2; "
                                         "sin --ajustar, los hallazgos de los que habla (informativa: no cuenta como "
                                         "ajuste)")

    sub = comando("anular", cmd_anular, "Anula una fuente, un hallazgo, un competidor o un diferenciador")
    sub.add_argument("--id", required=True)
    sub.add_argument("--motivo", required=True)

    comando("triangulacion", cmd_triangulacion, "Lista los hallazgos clave y lo que les falta para triangular")

    sub = comando("puntaje", cmd_puntaje, "El puntaje de la puerta 1 (sesión 1f), su confianza y su prioridad")
    sub.add_argument("--valores", required=True,
                     help="demanda,ingresos,factibilidad,riesgo,acceso (1 a 5); la factibilidad es la que calcula la 1h")
    sub.add_argument("--bajo", action="append", metavar="CRITERIO=H-…,H-…",
                     help="la evidencia en contra de un criterio por debajo de 3 (se repite por criterio): sin ella, la "
                          "nota se estima en 3 con confianza baja")
    sub.add_argument("--estimacion", help="cómo se estimaron las notas sin datos (análogos, rangos, la matriz)")
    sub.add_argument("--mitigacion", help="la mitigación escrita de un bloqueo legal (por ejemplo, no lanzar en esa "
                                          "tienda)")

    sub = comando("ingresos", cmd_ingresos, "La mezcla de ingresos de la 2b: cada forma con su momento del recorrido. "
                                            "Sin opciones, la lista")
    sub.add_argument("--forma", help="la forma, en concreto: «banner en el inicio», «recompensado para el PDF», "
                                     "«propina después de aprobar»")
    sub.add_argument("--familia", choices=sorted(FAMILIAS_INGRESO))
    sub.add_argument("--momento", help="dónde y cuándo aparece en el recorrido del usuario")
    sub.add_argument("--tiendas", help="las tiendas donde se ofrece, si no son todas las del objetivo")
    sub.add_argument("--paises", help="los países donde se ofrece, si no son todos los del objetivo")
    sub.add_argument("--fuentes", help="S-…: de dónde salen el precio, el eCPM o la tasa")
    sub.add_argument("--id", metavar="I-…", help="una forma registrada: con --quitar la saca de la mezcla")
    sub.add_argument("--quitar", action="store_true")

    sub = comando("cumplimiento", cmd_cumplimiento, "La matriz legal de la 2c (cada diferenciador y cada forma de "
                                                    "ingreso) o, con --privacidad, la política contra el PRD (4b)")
    sub.add_argument("--elemento", help="D-…, I-… o una funcionalidad en texto")
    sub.add_argument("--estado", choices=sorted(ESTADOS_LEGALES))
    sub.add_argument("--condicion", help="con condiciones: la condición o la mitigación; no permitida: qué lo prohíbe")
    sub.add_argument("--tiendas", help="las tiendas a las que aplica")
    sub.add_argument("--paises", help="los países a los que aplica")
    sub.add_argument("--fuentes", help="S-…: la fuente oficial (la política de la tienda o la ley)")
    sub.add_argument("--abogado", action="store_true", help="revisión de un abogado recomendada (salud, finanzas, "
                                                            "menores, pagos fuera de la tienda, contenido de terceros, "
                                                            "publicidad dirigida)")
    sub.add_argument("--privacidad", action="store_true", help="comprueba que la política de privacidad nombra cada "
                                                               "dato y cada SDK del PRD")

    sub = comando("factibilidad", cmd_factibilidad, "La estimación del líder técnico (sesión 1h) contra el presupuesto")
    sub.add_argument("--semanas", required=True, help="semanas para el MVP mínimo")
    sub.add_argument("--supuestos", required=True, help="cómo se estimó: stack, servicios y lo que no cuenta por el "
                                                        "encargo")
    sub.add_argument("--inaccesible", help="algo de lo que depende y el dueño no puede conseguir (una API, datos, una "
                                           "licencia): la nota es 1 y es el motivo K3")
    sub.add_argument("--costos", help="costos de operación al mes (servidor, APIs), en la moneda de los criterios: "
                                      "entran en el ingreso neto de los escenarios de la 2b")

    sub = comando("escenarios", cmd_escenarios, "Casos pesimista, base y optimista, y usuarios para la meta")
    sub.add_argument("--entrada", required=True, help="JSON de supuestos (plantilla: escenarios.json)")

    comando("validacion", cmd_validacion, "Revisa la tabla de hipótesis de 03-validacion.md")
    comando("trazabilidad", cmd_trazabilidad, "Revisa la tabla de funcionalidades de 04-prd.md y calcula el RICE")

    sub = comando("cerrar", cmd_cerrar, "Cierra una sesión si su entregable está completo; después la revisa el revisor")
    sub.add_argument("--sesion", required=True, help=", ".join(SESION))
    sub.add_argument("--busquedas", help="sesiones que buscan (el triaje de la 0, con 3 como máximo; %s): búsquedas "
                                         "usadas en esta pasada" % ", ".join(CON_PRESUPUESTO))
    sub.add_argument("--lecturas", help="las mismas sesiones: lecturas usadas en esta pasada (una lectura fallida, "
                                        "un 403 o un PDF sin extraer, no cuenta; si deja un hueco, `vacio --motivo "
                                        "herramienta`)")
    agregar_raiz(sub)

    sub = comando("revision", cmd_revision, "Registra la revisión de una sesión cerrada (el revisor)")
    sub.add_argument("--sesion", required=True, help=", ".join(s["id"] for s in SESIONES if con_revision(s["id"])))
    sub.add_argument("--resultado", required=True, choices=("aprobada", "devuelta"))
    sub.add_argument("--observaciones", help="obligatorio si la devuelves: qué corregir, punto por punto")

    comando("uso", cmd_uso, "Lista los hallazgos sin implicación o que ningún entregable posterior cita").add_argument(
        "--linea", help=", ".join(LINEAS))

    sub = comando("puerta", cmd_puerta, "Lo que una puerta tiene hoy para el juez (no decide nada)")
    sub.add_argument("--n", required=True, type=int, choices=(1, 2, 3))

    sub = comando("juicio", cmd_juicio, "Registra el juicio de una puerta (el juez)")
    sub.add_argument("--puerta", required=True, type=int, choices=(1, 2, 3))
    sub.add_argument("--rubrica", required=True,
                     help="R1=cumple,R2=reservas:H-VOZ-3 H-VOZ-5,…,P1-5=no: cada criterio de la rúbrica común y de la "
                          "puerta con cumple, reservas o no, y si hace falta, sus hallazgos")
    sub.add_argument("--veredicto", required=True, choices=sorted(VEREDICTOS_JUEZ))
    sub.add_argument("--sesion", nargs="+", metavar="SESIÓN", help="con reciclar: las sesiones de la etapa a reabrir")
    sub.add_argument("--motivo-descarte", dest="motivo_descarte", choices=sorted(MOTIVOS_DESCARTE),
                     help="con descartar: el motivo (K1 a K6)")
    sub.add_argument("--hallazgos", help="con descartar: la evidencia del motivo, H-…,H-…")
    sub.add_argument("--texto", required=True, help="el fundamento: qué pesa, los riesgos a medir y, si recicla, qué "
                                                    "conseguir")

    sub = comando("decidir", cmd_decidir, "Registra la decisión de una puerta: el dueño en el modo guiado; --juez en el "
                                          "autónomo")
    sub.add_argument("--puerta", required=True, type=int, choices=(1, 2, 3))
    sub.add_argument("--juez", action="store_true", help="aplica el veredicto del juez tal cual (el modo autónomo)")
    sub.add_argument("--seguir", action="store_true")
    sub.add_argument("--reciclar", metavar="SESIÓN", nargs="+", help="las sesiones de la etapa que se reabren")
    sub.add_argument("--pausar", action="store_true")
    sub.add_argument("--descartar", metavar="MOTIVO")
    sub.add_argument("--reabrir", action="store_true", help="deshace la decisión vigente de la puerta")
    sub.add_argument("--motivo", help="por qué el dueño decide distinto del juez (obligatorio en ese caso)")
    agregar_raiz(sub)

    sub = comando("modelos", cmd_modelos, "Muestra o cambia el modelo de cada nivel y la herramienta que abre los chats")
    for nivel in MODELOS:
        sub.add_argument("--" + nivel, help="nombre del modelo (por defecto %s)" % MODELOS[nivel])
    sub.add_argument("--herramienta", choices=("claude", "copilot", "otra", "ninguna"))
    sub.add_argument("--comando", help="comando propio con {modelo} y, si se puede, {esfuerzo}")

    sub = comando("consumo", cmd_consumo, "Anota el costo de una sesión o del orquestador (opcional)")
    sub.add_argument("--sesion", help="%s u orquestador; con --rol juez, P1, P2 o P3" % ", ".join(SESION))
    sub.add_argument("--rol", choices=("autor", "revisor", "juez"), help="de quién es el consumo (por defecto, del "
                                                                         "autor de la sesión)")
    sub.add_argument("--costo", help="USD, entre comillas simples: '0.40'")
    sub.add_argument("--creditos", help="AI Credits de GitHub Copilot (/usage)")
    sub.add_argument("--tokens", help="tokens totales, como 45k")
    sub.add_argument("--pasos")
    sub.add_argument("--modelo")
    sub.add_argument("--incluye", help="sesiones que cubre una fila del orquestador, en su pasada vigente: 1a,1b,…")
    sub.add_argument("--pasada", help="0 (la primera) o el número de una reapertura; por defecto, la vigente")
    sub.add_argument("--chat", help="la fila del chat orquestador (orq-1): el mismo chat la actualiza con su /cost "
                                    "acumulado; un chat que no anotó antes usa una nueva (`siguiente --json`: "
                                    "costo.chat_nuevo)")

    sub = comando("siguiente", cmd_siguiente, "El paso siguiente o los carriles paralelos, con el texto para cada chat")
    sub.add_argument("--json", action="store_true",
                     help="modo orquestado: el paso en una línea de JSON (references/orquestacion.md)")
    comando("estado", cmd_estado, "Resumen de la idea y el paso siguiente")

    sub = comando("reporte", cmd_reporte, "Genera reporte.html de la idea (un solo archivo, sin red)")
    sub.add_argument("--idea", help="una idea archivada: la carpeta dentro de archivo/")

    sub = comando("tablero", cmd_tablero, "Genera index.html con todas las ideas que encuentre bajo una carpeta")
    sub.add_argument("--raiz", required=True, help="la carpeta donde buscar las ideas (en curso y archivadas)")

    sub = comando("migrar", cmd_migrar, "Pasa las ideas de 0.2.0 al formato de 0.3.0: la activa y las archivadas de la "
                                        "carpeta, o todas las de --raiz")
    sub.add_argument("--raiz", help="una carpeta donde buscar todas las ideas (cada producto.json debajo de ella)")

    sub = comando("archivar", cmd_archivar, "Mueve la idea activa a archivo/ (no borra nada)")
    sub.add_argument("--motivo", required=True)
    agregar_raiz(sub)

    sub = comando("reabrir", cmd_reabrir, "Recupera una idea archivada")
    sub.add_argument("--idea", help="la carpeta dentro de archivo/")
    agregar_raiz(sub)
    return principal


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.comando in SOLO_LECTURA + SIN_CANDADO and not (
                args.comando == "tipo" and any(getattr(args, t) for t in TIPOS_IDEA)):
            args.funcion(args)
        else:
            carpeta = resolver_carpeta(args)
            cargar(carpeta)  # sin idea activa, falla antes de crear nada
            with bloqueo(carpeta):
                args.funcion(args)
    except Fallo as fallo:
        print("✖ %s" % fallo, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
