"""Tests de hb-design (skills/hb-design/scripts/diseno.py): el dominio.

Contraste WCAG 2.2, escalas, direcciones y su tablero, tokens DTCG 2025.10 (semilla, validación y traducción) y el
escaneo de colores fijos en el código. Los datos son inventados (una tienda de ropa de ejemplo) y cada test trabaja en
una carpeta temporal.
"""
import contextlib
import copy
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from helpers import ENV, ROOT, write

SCRIPT = ROOT / "skills" / "hb-design" / "scripts" / "diseno.py"
HOY = "2026-12-01"

spec = importlib.util.spec_from_file_location("diseno", str(SCRIPT))
diseno = importlib.util.module_from_spec(spec)
spec.loader.exec_module(diseno)

CLARO = {"fondo": "#ffffff", "superficie": "#f6f4f1", "texto": "#1c1b1a", "texto-suave": "#55524d",
         "primario": "#c2410c", "sobre-primario": "#ffffff", "acento": "#0f766e", "borde": "#8a857d",
         "error": "#b42318", "exito": "#1a7f37", "foco": "#1d4ed8"}
OSCURO = {"fondo": "#121212", "superficie": "#1e1e1e", "texto": "#f2f0ed", "texto-suave": "#b8b3ab",
          "primario": "#fb923c", "sobre-primario": "#1c1b1a", "acento": "#2dd4bf", "borde": "#8a857d",
          "error": "#f87171", "exito": "#4ade80", "foco": "#93c5fd"}


def direccion(identificador="a", **cambios):
    datos = {
        "id": identificador,
        "nombre": "Vitrina luminosa" if identificador == "a" else "Taller sobrio",
        "idea": "Una tienda clara y directa para quien compra desde el celular",
        "principios": ["S-2: jerarquía por tamaño antes que por color", "S-5: un solo color de acción"],
        "paleta": {"claro": dict(CLARO), "oscuro": dict(OSCURO)},
        "tipografia": {"titulos": "\"Familia Ejemplo\", system-ui, sans-serif", "texto": "system-ui, sans-serif",
                       "base": 16, "razon": 1.25 if identificador == "a" else 1.2, "pesos": [400, 600, 700],
                       "interlineado": 1.5},
        "espaciado": {"base": 4},
        "bordes": {"radios": [0, 4, 8, 16, 999], "grosor": 1},
        "movimiento": {"duraciones": [120, 200, 320], "curva": [0.2, 0, 0, 1],
                       "reducido": "Con prefers-reduced-motion, sin desplazamientos: solo cambios de opacidad"},
        "componente": {"nombre": "Botón principal", "texto": "Agregar a la bolsa"},
        "pantalla": {"titulo": "Novedades", "texto": "Lo nuevo de la semana", "accion": "Ver todo",
                     "elementos": ["Camiseta básica · S/ 49", "Jean recto · S/ 129", "Polera con capucha · S/ 99"]},
    }
    datos.update(cambios)
    return datos


def ejecutar(*argumentos):
    """main() en el proceso: (código, salida, errores)."""
    salida, errores = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(errores):
        codigo = diseno.main([str(a) for a in argumentos])
    return codigo, salida.getvalue(), errores.getvalue()


def setUpModule():
    os.environ["HB_DESIGN_HOY"] = HOY


class Base(unittest.TestCase):
    """Un proyecto temporal con su carpeta design/ y dos direcciones válidas."""

    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.proyecto = Path(temporal.name) / "tienda"
        self.proyecto.mkdir()
        self.carpeta = self.proyecto / "design"
        self.escribir_direccion(direccion("a"))
        self.escribir_direccion(direccion("b"))

    def escribir_direccion(self, datos, nombre=None):
        write(self.carpeta / "directions" / ("%s.json" % (nombre or datos["id"])), json.dumps(datos))

    def correr(self, *argumentos):
        return ejecutar(*(list(argumentos) + ["--carpeta", self.carpeta]))

    def tokens(self, archivo):
        return json.loads((self.carpeta / "tokens" / archivo).read_text(encoding="utf-8"))

    def guardar_tokens(self, archivo, datos):
        write(self.carpeta / "tokens" / archivo, json.dumps(datos))

    def sembrar(self):
        codigo, salida, errores = self.correr("tokens", "--semilla", "--direccion", "a")
        self.assertEqual(codigo, 0, salida + errores)

    def validar(self):
        return diseno.validar_tokens(self.carpeta, diseno.registro_o_vacio(self.carpeta))


class ContrasteTest(unittest.TestCase):
    def test_negro_sobre_blanco_es_21(self):
        self.assertAlmostEqual(diseno.relacion_contraste("#000", "#ffffff"), 21.0, places=6)
        self.assertEqual(diseno.cifra(diseno.relacion_contraste("#000000", "#fff")), "21.00")

    def test_gris_777_sobre_blanco_no_pasa_texto(self):
        relacion = diseno.relacion_contraste("#777", "#fff")
        self.assertAlmostEqual(relacion, 4.478, places=3)
        self.assertLess(relacion, 4.5)
        self.assertGreaterEqual(relacion, 3)
        self.assertEqual(diseno.cifra(relacion), "4.47")  # truncada: nunca muestra 4.48 o 4.50 si no pasa

    def test_simetrica(self):
        self.assertAlmostEqual(diseno.relacion_contraste("#fff", "#123456"),
                               diseno.relacion_contraste("#123456", "#fff"))

    def test_alfa_se_compone_sobre_el_fondo(self):
        # negro al 50 % sobre blanco = gris #808080 (aprox.)
        compuesto = diseno.relacion_contraste("#00000080", "#ffffff")
        self.assertAlmostEqual(compuesto, diseno.relacion_contraste("#7f7f7f", "#ffffff"), places=1)
        self.assertLess(compuesto, 21)
        # transparente del todo: el mismo color que el fondo
        self.assertAlmostEqual(diseno.relacion_contraste("#00000000", "#ffffff"), 1.0)

    def test_umbral_0_04045(self):
        # 10/255 = 0.0392 está bajo el umbral: tramo lineal
        self.assertAlmostEqual(diseno.canal_lineal(10 / 255.0), (10 / 255.0) / 12.92)
        self.assertAlmostEqual(diseno.canal_lineal(11 / 255.0), ((11 / 255.0 + 0.055) / 1.055) ** 2.4)

    def test_color_dtcg_usa_hex_o_components(self):
        con_hex = {"colorSpace": "display-p3", "components": [1, 0, 0], "hex": "#ff0000"}
        self.assertEqual(diseno.color_rgba(con_hex)[:3], (1.0, 0.0, 0.0))
        srgb = {"colorSpace": "srgb", "components": [0, 0, 0], "alpha": 1}
        self.assertAlmostEqual(diseno.relacion_contraste(srgb, "#fff"), 21.0)
        with self.assertRaises(diseno.Fallo) as contexto:
            diseno.color_rgba({"colorSpace": "oklch", "components": [0.5, 0.1, 30]})
        self.assertIn("oklch", str(contexto.exception))
        self.assertIn("hex", str(contexto.exception))

    def test_formas_de_hex(self):
        self.assertEqual(diseno.color_rgba("#abc"), diseno.color_rgba("#aabbcc"))
        self.assertAlmostEqual(diseno.color_rgba("#11223380")[3], 128 / 255.0)
        with self.assertRaises(diseno.Fallo):
            diseno.color_rgba("#12345")

    def test_comando(self):
        codigo, salida, _ = ejecutar("contraste", "--colores", "#777777", "#ffffff")
        self.assertEqual(codigo, 0)
        self.assertIn("4.47:1", salida)
        self.assertIn("✖ Texto normal", salida)
        self.assertIn("✔ Texto grande", salida)


class EscalaTest(unittest.TestCase):
    def test_escala_tipografica(self):
        self.assertEqual(diseno.escala_tipo(16, 1.25, -2, 4),
                         [(-2, 10), (-1, 13), (0, 16), (1, 20), (2, 25), (3, 31), (4, 39)])
        # xs (10 px) queda por debajo de 12 px: no se siembra
        self.assertEqual(list(diseno.tallas_de(16, 1.25)), ["sm", "md", "lg", "xl", "2xl", "3xl"])
        self.assertEqual(list(diseno.tallas_de(18, 1.125)), ["xs", "sm", "md", "lg", "xl", "2xl", "3xl"])

    def test_comando_avisa_texto_bajo_12_px(self):
        codigo, salida, _ = ejecutar("escala", "--tipo", "--base", "16", "--razon", "1.25", "--pasos", "-2:0")
        self.assertEqual(codigo, 0)
        self.assertIn("menos de 12 px", salida)

    def test_escala_de_espacio(self):
        self.assertEqual(diseno.escala_espacio(4, 0, 3), [(0, 0), (1, 4), (2, 8), (3, 12)])

    def test_comando_con_pasos_negativos(self):
        codigo, salida, _ = ejecutar("escala", "--tipo", "--base", "16", "--razon", "1.2", "--pasos", "-1:1")
        self.assertEqual(codigo, 0)
        self.assertIn("13 px", salida)
        self.assertIn("19 px", salida)
        self.assertNotIn("23 px", salida)

    def test_comando_espacio(self):
        codigo, salida, _ = ejecutar("escala", "--espacio", "--base", "8", "--pasos", "0:2")
        self.assertEqual(codigo, 0)
        self.assertIn("16 px", salida)

    def test_elegir_un_tipo(self):
        codigo, _, errores = ejecutar("escala")
        self.assertEqual(codigo, 1)
        self.assertIn("--tipo", errores)


class DireccionesTest(Base):
    def test_validas(self):
        revision = diseno.revisar_direcciones(self.carpeta)
        self.assertEqual(revision["errores"], [])
        self.assertEqual(list(revision["direcciones"]), ["a", "b"])
        self.assertTrue(all(e["pasa_aa"] for e in revision["direcciones"].values()))
        codigo, salida, _ = self.correr("direcciones")
        self.assertEqual(codigo, 0, salida)
        self.assertIn("claro 10/10 AA", salida)
        self.assertIn("✔ 2 direcciones válidas", salida)

    def test_rol_faltante(self):
        datos = direccion("b")
        del datos["paleta"]["oscuro"]["foco"]
        self.escribir_direccion(datos)
        codigo, salida, errores = self.correr("direcciones")
        self.assertEqual(codigo, 1)
        self.assertIn("paleta.oscuro.foco", salida)
        self.assertIn("error", errores)

    def test_par_que_no_pasa(self):
        datos = direccion("b")
        datos["paleta"]["claro"]["texto-suave"] = "#999999"
        self.escribir_direccion(datos)
        revision = diseno.revisar_direcciones(self.carpeta)
        self.assertFalse(revision["direcciones"]["b"]["pasa_aa"])
        self.assertTrue(revision["direcciones"]["a"]["pasa_aa"])
        codigo, salida, _ = self.correr("direcciones")
        self.assertEqual(codigo, 0)  # no pasar AA es un aviso: la puerta 1 no deja elegirla
        self.assertIn("✖ b · claro · texto-suave sobre fondo", salida)

    def test_cantidad_e_id(self):
        os.remove(str(self.carpeta / "directions" / "b.json"))
        self.escribir_direccion(direccion("a"), "c")
        revision = diseno.revisar_direcciones(self.carpeta)
        self.assertIn("`id` es «a» pero el archivo se llama c.json", revision["direcciones"]["c"]["errores"])
        os.remove(str(self.carpeta / "directions" / "c.json"))
        revision = diseno.revisar_direcciones(self.carpeta)
        self.assertTrue(any("deben ser 2 o 3" in e for e in revision["errores"]))

    def test_campos_y_colores(self):
        datos = direccion("b", nombre="")
        datos["tipografia"]["razon"] = 1
        datos["paleta"]["claro"]["borde"] = "gris"
        datos["movimiento"]["curva"] = [2, 0, 0, 1]
        errores, _ = diseno.validar_direccion(datos, "b")
        texto = " | ".join(errores)
        self.assertIn("nombre", texto)
        self.assertIn("tipografia.razon", texto)
        self.assertIn("paleta.claro.borde", texto)
        self.assertIn("x1 y x2", texto)


class TableroTest(Base):
    def test_genera_escapa_y_muestra_ambos_temas(self):
        datos = direccion("b", nombre="<script>alert(1)</script>")
        datos["pantalla"]["elementos"].append("Oferta & <b>regalo</b>")
        self.escribir_direccion(datos)
        codigo, salida, errores = self.correr("tablero")
        self.assertEqual(codigo, 0, salida + errores)
        html = (self.carpeta / "directions" / "tablero.html").read_text(encoding="utf-8")
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html)
        self.assertIn("Oferta &amp; &lt;b&gt;regalo&lt;/b&gt;", html)
        self.assertIn("prefers-reduced-motion", html)
        self.assertIn("prefers-color-scheme:dark", html)
        self.assertIn("Paleta · claro", html)
        self.assertIn("Paleta · oscuro", html)
        self.assertIn("Pantalla de ejemplo, tema oscuro", html)
        self.assertIn("max-width:360px", html)
        self.assertIn("disabled", html)
        self.assertIn('aria-busy="true"', html)
        self.assertIn("#c2410c", html)
        self.assertNotIn("http", html.split("<body>")[0].replace("http-equiv", ""))
        self.assertNotIn("Elegida en la puerta 1", html)

    def test_marca_la_elegida(self):
        diseno.guardar(self.carpeta, dict(diseno.nuevo_registro(self.proyecto, self.carpeta), decisiones=[
            {"puerta": 1, "decision": "elegir", "direccion": "b", "vigente": True}]))
        self.correr("tablero")
        html = (self.carpeta / "directions" / "tablero.html").read_text(encoding="utf-8")
        self.assertIn("Elegida en la puerta 1", html)
        self.assertIn('class="tarjeta columna elegida" aria-label="Dirección b"', html)

    def test_familia_no_inyecta_css(self):
        self.assertEqual(diseno.familia_css("Fam; background:url(x)"), "Fam backgroundurlx")

    def test_direccion_con_errores_no_genera(self):
        datos = direccion("b")
        del datos["pantalla"]
        self.escribir_direccion(datos)
        codigo, _, errores = self.correr("tablero")
        self.assertEqual(codigo, 1)
        self.assertIn("b.json", errores)
        self.assertFalse((self.carpeta / "directions" / "tablero.html").exists())


class SemillaTest(Base):
    def test_semilla_valida_sin_errores(self):
        self.sembrar()
        for archivo in ("base.tokens.json", "light.tokens.json", "dark.tokens.json", "design.resolver.json"):
            self.assertTrue((self.carpeta / "tokens" / archivo).is_file(), archivo)
        errores, avisos, resueltos = self.validar()
        self.assertEqual(errores, [])
        # la semilla no propone tamaños por debajo de 12 px: sin avisos (salvo el primario naranja y el error rojo,
        # parecidos en el tema claro de los datos de prueba)
        self.assertEqual([a for a in avisos if "casi iguales" not in a], [])
        self.assertEqual(set(resueltos), {"light", "dark"})
        claro, oscuro = resueltos["light"], resueltos["dark"]
        self.assertEqual(claro["color.text.default"]["valor"]["hex"], "#1c1b1a")
        self.assertEqual(oscuro["color.text.default"]["valor"]["hex"], "#f2f0ed")
        self.assertEqual(claro["color.text.default"]["origen"], "tema")
        self.assertEqual(claro["font.size.md"]["valor"], {"value": 16, "unit": "px"})
        self.assertEqual(claro["font.size.3xl"]["valor"]["value"], 39)
        self.assertEqual(claro["space.12"]["valor"]["value"], 48)
        self.assertEqual(claro["radius.full"]["valor"]["value"], 999)
        self.assertEqual(claro["motion.duration.normal"]["valor"], {"value": 200, "unit": "ms"})
        self.assertEqual(claro["motion.easing.standard"]["tipo"], "cubicBezier")
        self.assertEqual(claro["font.weight.semi-bold"]["valor"], 600)
        resolver = self.tokens("design.resolver.json")
        self.assertEqual(resolver["version"], "2025.10")
        self.assertEqual(resolver["modifiers"]["theme"]["default"], "light")
        self.assertEqual(resolver["resolutionOrder"], [{"$ref": "#/sets/base"}, {"$ref": "#/modifiers/theme"}])
        self.assertEqual(self.tokens("light.tokens.json")["color"]["text"]["muted"]["$value"],
                         "{palette.light.texto-suave}")

    def test_semilla_desde_la_decision(self):
        diseno.guardar(self.carpeta, dict(diseno.nuevo_registro(self.proyecto, self.carpeta), decisiones=[
            {"puerta": 1, "decision": "elegir", "direccion": "b", "vigente": True}]))
        codigo, salida, _ = self.correr("tokens", "--semilla")
        self.assertEqual(codigo, 0, salida)
        self.assertIn("dirección b", salida)
        self.assertEqual(self.tokens("base.tokens.json")["font"]["size"]["3xl"]["$value"]["value"], 33)

    def test_sin_eleccion_ni_direccion(self):
        codigo, _, errores = self.correr("tokens", "--semilla")
        self.assertEqual(codigo, 1)
        self.assertIn("--direccion", errores)

    def test_no_pisa_sin_forzar(self):
        self.sembrar()
        self.guardar_tokens("light.tokens.json", {"marca": "mía"})
        codigo, _, errores = self.correr("tokens", "--semilla", "--direccion", "a")
        self.assertEqual(codigo, 1)
        self.assertIn("--forzar", errores)
        self.assertEqual(self.tokens("light.tokens.json"), {"marca": "mía"})
        codigo, _, _ = self.correr("tokens", "--semilla", "--direccion", "a", "--forzar")
        self.assertEqual(codigo, 0)
        self.assertIn("color", self.tokens("light.tokens.json"))

    def test_comando_validar(self):
        self.sembrar()
        codigo, salida, _ = self.correr("tokens")
        self.assertEqual(codigo, 0)
        self.assertIn("✔ Tokens válidos", salida)

    def test_sin_resolver_lee_los_tres_archivos(self):
        self.sembrar()
        os.remove(str(self.carpeta / "tokens" / "design.resolver.json"))
        errores, _, resueltos = self.validar()
        self.assertEqual(errores, [])
        self.assertIn("color.focus.ring", resueltos["dark"])


class ValidacionTest(Base):
    def setUp(self):
        super().setUp()
        self.sembrar()

    def errores(self):
        return " | ".join(self.validar()[0])

    def test_alias_roto(self):
        claro = self.tokens("light.tokens.json")
        claro["color"]["text"]["default"]["$value"] = "{palette.light.inexistente}"
        self.guardar_tokens("light.tokens.json", claro)
        self.assertIn("light · color.text.default: alias a {palette.light.inexistente}, que no existe",
                      self.errores())

    def test_ciclo(self):
        base = self.tokens("base.tokens.json")
        base["space"]["1"]["$value"] = "{space.2}"
        base["space"]["2"]["$value"] = "{space.1}"
        self.guardar_tokens("base.tokens.json", base)
        errores = self.errores()
        self.assertIn("ciclo de alias", errores)
        self.assertEqual(errores.count("ciclo de alias"), 1)

    def test_nombre_con_punto(self):
        base = self.tokens("base.tokens.json")
        base["space"]["1.5"] = {"$value": {"value": 6, "unit": "px"}}
        self.guardar_tokens("base.tokens.json", base)
        self.assertIn("nombre inválido «1.5»", self.errores())

    def test_dimension_sin_unidad(self):
        base = self.tokens("base.tokens.json")
        base["space"]["0"]["$value"] = {"value": 0}
        base["radius"]["sm"]["$value"] = 4
        self.guardar_tokens("base.tokens.json", base)
        errores = self.errores()
        self.assertIn("space.0: dimensión sin unidad", errores)
        self.assertIn("radius.sm: dimensión sin unidad", errores)

    def test_temas_con_nombres_distintos(self):
        oscuro = self.tokens("dark.tokens.json")
        oscuro["color"]["text"]["subtle"] = {"$value": "{palette.dark.texto-suave}"}
        self.guardar_tokens("dark.tokens.json", oscuro)
        self.assertIn("solo en dark: color.text.subtle", self.errores())

    def test_par_aa_que_falla(self):
        base = self.tokens("base.tokens.json")
        base["palette"]["dark"]["texto-suave"]["$value"] = diseno.color_dtcg("#555555")
        self.guardar_tokens("base.tokens.json", base)
        self.assertIn("dark · color.text.muted sobre color.background.default: contraste", self.errores())

    def test_par_registrado(self):
        codigo, salida, _ = self.correr("tokens", "--par", "color.accent.default,color.surface.default,4.5")
        self.assertEqual(codigo, 0, salida)
        registro = json.loads((self.carpeta / "diseno.json").read_text(encoding="utf-8"))
        self.assertEqual(registro["pares"], [{"fg": "color.accent.default", "bg": "color.surface.default",
                                              "minimo": 4.5}])
        self.assertEqual(registro["formato"], 1)
        self.assertEqual(self.validar()[0], [])
        codigo, _, _ = self.correr("tokens", "--par", "color.text.muted,color.nada")
        self.assertEqual(codigo, 0)
        self.assertIn("no existe color.nada", self.errores())

    def test_semantico_faltante_y_tipo_sin_heredar(self):
        for archivo in ("light.tokens.json", "dark.tokens.json"):
            tema = self.tokens(archivo)
            del tema["color"]["focus"]
            del tema["color"]["$type"]
            tema["color"]["extra"] = {"$value": {"colorSpace": "srgb", "components": [0, 0, 0]}}
            self.guardar_tokens(archivo, tema)
        errores = self.errores()
        self.assertIn("light · falta el token semántico color.focus.ring", errores)
        self.assertIn("light · color.extra: no tiene `$type`", errores)
        self.assertNotIn("color.text.default: no tiene", errores)  # los alias toman el tipo del destino

    def test_escala_fuera_de_la_direccion(self):
        base = self.tokens("base.tokens.json")
        base["font"]["size"]["lg"]["$value"]["value"] = 22
        base["space"]["3"]["$value"]["value"] = 13
        self.guardar_tokens("base.tokens.json", base)
        errores = self.errores()
        self.assertIn("font.size.lg: 22 px, la escala de los tokens (base 16, razón 1.25, declarada en "
                      "base.tokens.json) da 20 px", errores)
        self.assertIn("space.3: 13 px no es múltiplo de la base 4 px", errores)

    def test_sin_direccion_los_tamanos_crecen(self):
        base = self.tokens("base.tokens.json")
        del base["$extensions"]
        base["font"]["size"]["lg"]["$value"]["value"] = 14
        self.guardar_tokens("base.tokens.json", base)
        self.assertIn("font.size.lg: 14 px no crece respecto de font.size.md", self.errores())

    def test_ref_json_pointer(self):
        claro = self.tokens("light.tokens.json")
        claro["color"]["text"]["default"]["$value"] = {"$ref": "#/palette/light/texto/$value"}
        self.guardar_tokens("light.tokens.json", claro)
        errores, _, resueltos = self.validar()
        self.assertEqual(errores, [])
        self.assertEqual(resueltos["light"]["color.text.default"]["valor"]["hex"], "#1c1b1a")
        claro["color"]["text"]["default"]["$value"] = {"$ref": "otro.json#/palette"}
        self.guardar_tokens("light.tokens.json", claro)
        self.assertIn("no se admite", self.errores())

    def test_formas_de_valor(self):
        self.assertIsNone(diseno.problema_forma("fontWeight", "semi-bold"))
        self.assertIsNotNone(diseno.problema_forma("fontWeight", "Bold"))
        self.assertIsNotNone(diseno.problema_forma("cubicBezier", [0.2, 0, 1.2, 1]))
        self.assertIsNotNone(diseno.problema_forma("duration", {"value": 1, "unit": "min"}))
        self.assertIsNotNone(diseno.problema_forma("color", {"colorSpace": "srgb", "components": [1.2, 0, 0]}))
        self.assertIsNone(diseno.problema_forma("fontFamily", ["A", "sans-serif"]))

    def test_resolver_sin_tema(self):
        resolver = self.tokens("design.resolver.json")
        resolver["modifiers"]["theme"]["contexts"] = {"claro": [{"$ref": "light.tokens.json"}]}
        resolver["modifiers"]["theme"]["default"] = "claro"
        self.guardar_tokens("design.resolver.json", resolver)
        self.assertIn("falta un modifier con los contextos light y dark", self.errores())

    def test_comando_con_errores_sale_1(self):
        base = self.tokens("base.tokens.json")
        base["space"]["0"]["$value"] = {"value": 0}
        self.guardar_tokens("base.tokens.json", base)
        codigo, salida, errores = self.correr("tokens")
        self.assertEqual(codigo, 1)
        self.assertIn("✖ space.0", salida)
        self.assertNotIn("Traceback", errores)


class TraduccionTest(Base):
    def setUp(self):
        super().setUp()
        self.sembrar()
        codigo, salida, errores = self.correr("tokens", "--traducir", "css,compose,swiftui,flutter")
        self.assertEqual(codigo, 0, salida + errores)
        self.generados = self.carpeta / "tokens" / "generated"

    def leer(self, nombre):
        return (self.generados / nombre).read_text(encoding="utf-8")

    def test_css(self):
        css = self.leer("tokens.css")
        self.assertTrue(css.startswith("/* Generado por hb-design desde tokens/design.resolver.json: no lo edites "
                                       "a mano."))
        raiz = css.split("[data-theme")[0]
        self.assertIn("--color-text-default: #1c1b1a;", raiz)
        self.assertIn("--font-size-md: 16px;", raiz)
        self.assertIn("--space-4: 16px;", raiz)
        self.assertIn("--motion-easing-standard: cubic-bezier(0.2, 0, 0, 1);", raiz)
        self.assertIn('--font-family-heading: "Familia Ejemplo", system-ui, sans-serif;', raiz)
        self.assertNotIn("--palette-", css)
        oscuro = css.split("@media (prefers-color-scheme: dark)")[1]
        self.assertIn("--color-text-default: #f2f0ed;", oscuro)
        self.assertIn('[data-theme="dark"]', css)
        self.assertIn('[data-theme="light"]', css)

    def test_compose(self):
        kotlin = self.leer("DesignTokens.kt")
        self.assertIn("// Generado por hb-design desde tokens/", kotlin)
        self.assertIn("package design.tokens", kotlin)
        self.assertIn("object LightColors {", kotlin)
        self.assertIn("val TextDefault = Color(0xFF1C1B1A)", kotlin)
        self.assertIn("object DarkColors {", kotlin)
        self.assertIn("val TextDefault = Color(0xFFF2F0ED)", kotlin)
        self.assertIn("val FontSizeMd = 16.sp", kotlin)
        self.assertIn("val Space4 = 16.dp", kotlin)
        # ktlint: las const val van en SCREAMING_SNAKE_CASE y una declaración con comentario, tras una línea en blanco
        self.assertIn("const val MOTION_DURATION_FAST = 120 // ms", kotlin)
        self.assertIn("const val FONT_LINE_HEIGHT_BODY = 1.5f", kotlin)
        # familias de CSS → FontFamily de Compose; la propia queda nombrada en un comentario
        self.assertIn('// Fuente propia "Familia Ejemplo": agrégala como recurso', kotlin)
        self.assertIn("val FontFamilyHeading = FontFamily.Default", kotlin)  # system-ui va antes que sans-serif
        self.assertIn("val FontFamilyBody = FontFamily.Default", kotlin)
        self.assertNotIn("listOf(", kotlin)
        self.assertTrue(all(len(linea) <= 100 for linea in kotlin.splitlines()), "una línea pasa de 100 caracteres")
        self.assertNotRegex(kotlin, r"const val [a-z]*[a-z][A-Z]")
        lineas = kotlin.splitlines()
        for i, linea in enumerate(lineas):
            anterior = lineas[i - 1].strip()
            if linea.strip().startswith("// Fuente propia") and not anterior.endswith("{"):
                self.assertEqual(anterior, "", "falta la línea en blanco antes de la línea %d" % (i + 1))
        self.assertIn("CubicBezierEasing(0.2f, 0f, 0f, 1f)", kotlin)
        self.assertIn("import androidx.compose.ui.unit.sp", kotlin)

    def test_compose_con_paquete_del_proyecto(self):
        codigo, salida, error = self.correr("tokens", "--traducir", "compose",
                                         "--paquete", "com.ejemplo.tienda.core.designsystem")
        self.assertEqual(codigo, 0, salida + error)
        kotlin = self.leer("DesignTokens.kt")
        self.assertIn("package com.ejemplo.tienda.core.designsystem\n", kotlin)
        self.assertTrue(all(len(linea) <= 100 for linea in kotlin.splitlines()), "una línea pasa de 100 caracteres")
        codigo, _, error = self.correr("tokens", "--traducir", "compose",
                                    "--paquete", "Com.Mal")
        self.assertEqual(codigo, 1)
        self.assertIn("--paquete", error)
        codigo, _, error = self.correr("tokens", "--paquete", "a.b")
        self.assertEqual(codigo, 1)

    def test_swiftui(self):
        swift = self.leer("DesignTokens.swift")
        self.assertIn("// Generado por hb-design", swift)
        self.assertIn("Requisitos: iOS 13", swift)
        self.assertIn("import SwiftUI", swift)
        self.assertIn("static let textDefault = dinamico(0xFF1C1B1A, 0xFFF2F0ED)", swift)
        self.assertIn("userInterfaceStyle == .dark", swift)
        self.assertIn("static let space4: CGFloat = 16", swift)
        self.assertNotIn("Color(\"", swift)  # sin catálogo de assets

    def test_flutter(self):
        dart = self.leer("design_tokens.dart")
        self.assertIn("// Generado por hb-design", dart)
        self.assertIn("class LightColors {", dart)
        self.assertIn("static const Color textDefault = Color(0xFF1C1B1A);", dart)
        self.assertIn("class DarkColors {", dart)
        self.assertIn("static const double fontSizeMd = 16.0;", dart)
        self.assertIn("static const Duration motionDurationSlow = Duration(milliseconds: 320);", dart)
        self.assertIn("static const FontWeight fontWeightBold = FontWeight.w700;", dart)

    def test_no_traduce_con_errores(self):
        for archivo in os.listdir(str(self.generados)):
            os.remove(str(self.generados / archivo))
        base = self.tokens("base.tokens.json")
        base["palette"]["light"]["fondo"]["$value"] = diseno.color_dtcg("#1c1b1a")
        self.guardar_tokens("base.tokens.json", base)
        codigo, _, errores = self.correr("tokens", "--traducir", "css")
        self.assertEqual(codigo, 1)
        self.assertIn("antes de traducir", errores)
        self.assertEqual(os.listdir(str(self.generados)), [])

    def test_destino_desconocido(self):
        codigo, _, errores = self.correr("tokens", "--traducir", "css,qt")
        self.assertEqual(codigo, 1)
        self.assertIn("qt", errores)


class EscaneoTest(Base):
    def setUp(self):
        super().setUp()
        write(self.proyecto / "src" / "Boton.tsx",
              "export const Boton = () => <button style={{color: '#ff0000', padding: 4}}>Comprar</button>;\n"
              "const borde = 'rgba(0, 0, 0, 0.2)';\nconst bien = 'var(--color-text-default)';\n")
        write(self.proyecto / "src" / "estilos.css",
              "#cabecera { color: var(--color-text-default); margin: var(--space-4); }\n"
              ".x { border: 1px solid #ccc; background: rgb(var(--fondo)); }\n")
        write(self.proyecto / "app" / "Pantalla.kt", "// corrige el issue #123\nval fondo = Color(0xFF112233)\n"
              "Text(color = LightColors.TextDefault)\n")
        write(self.proyecto / "app" / "res" / "values" / "colors.xml", '<color name="marca">#FF0000</color>\n')
        write(self.proyecto / "app" / "res" / "layout" / "main.xml", '<View android:background="#00FF00"/>\n')
        write(self.proyecto / "src" / "Boton.test.tsx", "expect(color).toBe('#123456');\n")
        write(self.proyecto / "node_modules" / "lib" / "x.css", "a { color: #abcdef; }\n")
        write(self.carpeta / "tokens" / "generated" / "tokens.css", ":root { --c: #ffffff; }\n")
        write(self.proyecto / "src" / "tokens-copiados.css",
              "/* Generado por hb-design desde tokens/x: no lo edites a mano. */\n:root { --c: #eeeeee; }\n")

    def test_encuentra_colores_fijos_y_referencias(self):
        resultado = diseno.escanear_codigo(self.proyecto, self.carpeta)
        lugares = {(c["archivo"], c["texto"]) for c in resultado["colores"]}
        self.assertIn(("src/Boton.tsx", "#ff0000"), lugares)
        self.assertIn(("src/Boton.tsx", "rgba(0, 0, 0, 0.2)"), lugares)
        self.assertIn(("src/estilos.css", "#ccc"), lugares)
        self.assertIn(("app/Pantalla.kt", "Color(0xFF112233"), lugares)
        self.assertIn(("app/res/layout/main.xml", "#00FF00"), lugares)
        archivos = {c["archivo"] for c in resultado["colores"]}
        self.assertNotIn("app/res/values/colors.xml", archivos)
        self.assertNotIn("src/Boton.test.tsx", archivos)
        self.assertFalse(any("node_modules" in a or "design/" in a or "copiados" in a for a in archivos))
        self.assertNotIn(("src/estilos.css", "#cabecera"), lugares)  # un selector de id no es un color
        self.assertFalse(any("var(" in c["texto"] for c in resultado["colores"]))
        self.assertEqual(resultado["total_colores"], 5)
        self.assertEqual(resultado["referencias"], 4)
        linea = [c for c in resultado["colores"] if c["texto"] == "#ccc"][0]
        self.assertEqual(linea["linea"], 2)

    def test_solo_los_archivos_dados(self):
        resultado = diseno.escanear_codigo(self.proyecto, self.carpeta, ["app/Pantalla.kt", "no/existe.kt"])
        self.assertEqual(resultado["archivos"], 1)
        self.assertEqual(resultado["total_colores"], 1)
        self.assertEqual(resultado["faltan"], ["no/existe.kt"])

    def test_comando_es_de_solo_lectura(self):
        antes = sorted(str(p) for p in self.proyecto.rglob("*"))
        codigo, salida, _ = ejecutar("auditar", "--codigo", "--proyecto", self.proyecto)
        self.assertEqual(codigo, 0)
        self.assertIn("src/Boton.tsx:1  #ff0000", salida)
        self.assertIn("colores fijos: 5 · referencias a tokens: 4", salida)
        self.assertEqual(sorted(str(p) for p in self.proyecto.rglob("*")), antes)

    def test_tope_de_lineas(self):
        write(self.proyecto / "src" / "muchos.css", "".join(".c%d { color: #%06x; }\n" % (i, i) for i in range(40)))
        codigo, salida, _ = ejecutar("auditar", "--codigo", "--proyecto", self.proyecto)
        self.assertEqual(codigo, 0)
        self.assertIn("… y 15 más", salida)


class LineaDeComandosTest(Base):
    def test_fallo_sin_traceback_por_subproceso(self):
        resultado = subprocess.run([sys.executable, "-I", str(SCRIPT), "tokens", "--carpeta", str(self.carpeta)],
                                   env=dict(ENV, HB_DESIGN_HOY=HOY), capture_output=True, text=True,
                                   encoding="utf-8")
        self.assertEqual(resultado.returncode, 1)
        self.assertIn("✖", resultado.stderr)
        self.assertNotIn("Traceback", resultado.stderr)

    def test_carpeta_antes_del_comando(self):
        codigo, salida, _ = ejecutar("--carpeta", self.carpeta, "direcciones")
        self.assertEqual(codigo, 0, salida)

    def test_carpeta_desde_agents(self):
        write(self.proyecto / "AGENTS.md", "# Tienda\n\n## Diseño\n\n- Carpeta: `docs/diseno`\n\n## Git\n\nx\n")
        _, carpeta = diseno.resolver(diseno.parser().parse_args(["direcciones", "--proyecto", str(self.proyecto)]))
        self.assertEqual(carpeta, (self.proyecto / "docs" / "diseno").resolve())

    def test_hoy_inyectable(self):
        self.assertEqual(diseno.hoy().isoformat(), HOY)
        os.environ["HB_DESIGN_HOY"] = "no-es-fecha"
        try:
            with self.assertRaises(diseno.Fallo):
                diseno.hoy()
        finally:
            os.environ["HB_DESIGN_HOY"] = HOY

    def test_registro_minimo(self):
        datos = diseno.cargar(self.carpeta, crear_en=self.proyecto)
        for clave in ("formato", "proyecto", "brief", "sesiones", "fuentes", "tareas", "decisiones", "juicios",
                      "pares", "auditoria"):
            self.assertIn(clave, datos)
        self.assertEqual(datos["proyecto"], "..")
        with self.assertRaises(diseno.Fallo):
            diseno.cargar(self.carpeta)

    def test_candado_libre_al_terminar(self):
        self.correr("tablero")
        self.assertFalse((self.carpeta / ".diseno.lock").exists())


if __name__ == "__main__":
    unittest.main()
