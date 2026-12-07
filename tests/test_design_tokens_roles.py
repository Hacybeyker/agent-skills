"""Tests de hb-design (skills/hb-design/scripts/diseno.py): tokens, contraste entre roles y Compose.

La escala tipográfica propia de los tokens, los semánticos como alias, los pares de distinción entre roles, el foco
contra la superficie, quitar un par, los roles del ColorScheme de Material 3 en 2-tokens.md y los textos que lo
piden. Los datos son inventados y cada test trabaja en una carpeta temporal.
"""
import json
import unittest

import test_design_dominio as dom
import test_design_flujo as flujo
from helpers import write

d = dom.diseno


def setUpModule():
    dom.setUpModule()


class DistincionTest(dom.Base):
    def test_distancia_de_color(self):
        self.assertAlmostEqual(d.distancia_color("#f87171", "#f87171"), 0.0)
        self.assertGreater(d.distancia_color("#000000", "#ffffff"), 99)
        self.assertEqual(d.parecidos({"primario": "#1a7f37", "error": "#b42318", "exito": "#2563eb"}), [])

    def test_direcciones_avisan_primario_igual_al_error(self):
        datos = dom.direccion("a")
        datos["paleta"]["oscuro"]["primario"] = datos["paleta"]["oscuro"]["error"]
        self.escribir_direccion(datos)
        codigo, salida, _ = self.correr("direcciones")
        self.assertEqual(codigo, 0, salida)
        self.assertIn("⚠ a.json · `paleta.oscuro`: primario y error casi iguales (ΔE 0, 1.00:1)", salida)
        self.assertNotIn("⚠ b.json · `paleta.oscuro`", salida)

    def test_tokens_avisan_primario_igual_al_error(self):
        self.sembrar()
        base = self.tokens("base.tokens.json")
        base["palette"]["dark"]["primario"]["$value"] = base["palette"]["dark"]["error"]["$value"]
        self.guardar_tokens("base.tokens.json", base)
        _, avisos, _ = self.validar()
        self.assertIn("dark · color.primary.default y color.feedback.error casi iguales (ΔE 0, 1.00:1): deben "
                      "distinguirse a la vista, y no solo por el color (WCAG 1.4.1)", avisos)


class FocoTest(dom.Base):
    def test_foco_contra_la_superficie_en_la_direccion(self):
        datos = dom.direccion("a")
        datos["paleta"]["claro"]["foco"] = datos["paleta"]["claro"]["superficie"]
        self.escribir_direccion(datos)
        revision = d.revisar_direcciones(self.carpeta)
        self.assertFalse(revision["direcciones"]["a"]["pasa_aa"])
        codigo, salida, _ = self.correr("direcciones")
        self.assertIn("✖ a · claro · foco sobre superficie: 1.00:1 (mínimo 3)", salida)
        self.assertIn("claro 8/10 AA", salida)  # también falla foco sobre fondo

    def test_foco_contra_otras_superficies_y_par_registrado(self):
        self.sembrar()
        base = self.tokens("base.tokens.json")
        for tema in ("light", "dark"):
            base["palette"][tema]["inversa"] = {"$value": d.color_dtcg("#1c1b1a" if tema == "light" else "#f2f0ed")}
        self.guardar_tokens("base.tokens.json", base)
        for archivo, tema in (("light.tokens.json", "light"), ("dark.tokens.json", "dark")):
            documento = self.tokens(archivo)
            documento["color"]["surface"]["inverse"] = {"$value": "{palette.%s.inversa}" % tema}
            self.guardar_tokens(archivo, documento)
        errores, avisos, _ = self.validar()
        self.assertEqual(errores, [])
        self.assertTrue(any(a.startswith("light · color.focus.ring sobre color.surface.inverse:") for a in avisos),
                        avisos)
        codigo, salida, _ = self.correr("tokens", "--par", "color.focus.ring,color.surface.inverse,3")
        self.assertEqual(codigo, 0, salida)
        errores, avisos, _ = self.validar()
        self.assertTrue(any("color.focus.ring sobre color.surface.inverse: contraste" in e for e in errores), errores)
        self.assertFalse(any("sobre color.surface.inverse:" in a for a in avisos), avisos)


class AliasTest(dom.Base):
    def test_semilla_accent_on_es_alias(self):
        self.sembrar()
        for archivo, tema in (("light.tokens.json", "light"), ("dark.tokens.json", "dark")):
            self.assertEqual(self.tokens(archivo)["color"]["accent"]["on"]["$value"], "{palette.%s.sobre-acento}" % tema)
        _, avisos, resueltos = self.validar()
        self.assertIn(resueltos["light"]["color.accent.on"]["valor"]["hex"], ("#ffffff", "#000000"))
        self.assertFalse(any("valor propio" in a for a in avisos), avisos)

    def test_semantico_literal_avisa(self):
        self.sembrar()
        claro = self.tokens("light.tokens.json")
        claro["color"]["text"]["default"]["$value"] = d.color_dtcg("#111111")
        self.guardar_tokens("light.tokens.json", claro)
        errores, avisos, _ = self.validar()
        self.assertEqual(errores, [])
        self.assertIn("light.tokens.json: color.text.default con un valor propio; los semánticos son alias de "
                      "palette.* (agrega el primitivo en base.tokens.json y apunta a él)", avisos)


class EscalaTest(dom.Base):
    def tamanos(self, base_px, razon, declarar=True):
        base = self.tokens("base.tokens.json")
        for nombre, paso in (("sm", -1), ("md", 0), ("lg", 1), ("xl", 2), ("2xl", 3), ("3xl", 4)):
            base["font"]["size"][nombre]["$value"]["value"] = d.redondear(base_px * razon ** paso)
        if declarar:
            base["$extensions"]["hb-design"]["escala"] = {"base": base_px, "razon": razon}
        else:
            del base["$extensions"]["hb-design"]["escala"]
        self.guardar_tokens("base.tokens.json", base)

    def test_la_semilla_declara_la_escala(self):
        self.sembrar()
        self.assertEqual(self.tokens("base.tokens.json")["$extensions"]["hb-design"]["escala"],
                         {"base": 16, "razon": 1.25})

    def test_escala_declarada_distinta_de_la_direccion_avisa(self):
        self.sembrar()
        self.tamanos(15, 1.2)
        errores, avisos, _ = self.validar()
        self.assertEqual(errores, [])
        self.assertIn("La escala de los tokens (base 15, razón 1.2, declarada en base.tokens.json) difiere de la de "
                      "la dirección a (base 16, razón 1.25): anota el motivo en 2-tokens.md", avisos)

    def test_escala_deducida_sin_declarar(self):
        self.sembrar()
        self.tamanos(15, 1.2, declarar=False)
        errores, avisos, _ = self.validar()
        self.assertEqual(errores, [])
        self.assertTrue(any("base 15, razón 1.2, deducida de font.size.*" in a and "difiere" in a for a in avisos),
                        avisos)

    def test_tamanos_fuera_de_la_escala_declarada(self):
        self.sembrar()
        base = self.tokens("base.tokens.json")
        base["$extensions"]["hb-design"]["escala"] = {"base": 15, "razon": 1.2}
        self.guardar_tokens("base.tokens.json", base)
        errores, _, _ = self.validar()
        self.assertIn("font.size.lg: 20 px, la escala de los tokens (base 15, razón 1.2, declarada en "
                      "base.tokens.json) da 18 px (±1)", errores)

    def test_escala_igual_a_la_direccion_sin_aviso(self):
        self.sembrar()
        _, avisos, _ = self.validar()
        self.assertFalse(any("difiere" in a for a in avisos), avisos)


class QuitarParTest(dom.Base):
    def test_quitar_par(self):
        codigo, salida, _ = self.correr("tokens", "--par", "color.accent.default,color.surface.default,3")
        self.assertEqual(codigo, 0, salida)
        codigo, salida, _ = self.correr("tokens", "--quitar-par", "color.accent.default,color.surface.default")
        self.assertEqual(codigo, 0, salida)
        self.assertIn("✔ Par quitado", salida)
        registro = json.loads((self.carpeta / "diseno.json").read_text(encoding="utf-8"))
        self.assertEqual(registro["pares"], [])
        codigo, _, errores = self.correr("tokens", "--quitar-par", "color.accent.default,color.surface.default")
        self.assertEqual(codigo, 1)
        self.assertIn("No hay un par registrado", errores)


class RespaldoDeColoresTest(dom.Base):
    def test_color_atribuido_a_una_lectura_que_no_lo_tiene(self):
        write(self.proyecto / "app" / "Color.kt", "val Marca = Color(0xFF1D4ED8)\nval Velo = Color(0x33000000)\n")
        write(self.carpeta / "directions" / "1-direcciones.md",
              "# Direcciones\n\n- El azul #1d4ed8 sale del código (S-7).\n- El velo #44000000 también (S-7).\n")
        datos = {"fuentes": {"S-7": {"id": "S-7", "tipo": "codigo", "archivo": "app/Color.kt:1"}}}
        self.assertEqual(d.colores_sin_respaldo(self.carpeta, datos), [("#44000000", ["S-7"], ["app/Color.kt:1"])])


class ComposeTest(flujo.Base):
    def test_sesion_2_con_compose_pide_los_roles(self):
        self.etapa_0(modo="guiado", extra=("--traducir", "compose"))
        self.etapa_1()
        self.puerta_1()
        texto = self.siguiente("sesion")["pasos"][0]["texto"]
        self.assertIn("tokens --traducir compose --paquete <paquete del proyecto>", texto)
        self.assertIn("los %d roles de " % len(flujo.diseno.ROLES_COLORSCHEME), texto)
        self.correr("tokens", "--semilla")
        self.correr("tokens", "--traducir", "compose", "--paquete", "ejemplo.app.design")
        rellenar_tabla = {"Integración en el stack": "Tema en `app/src/main/kotlin/ejemplo/Theme.kt`: "
                                                     "primary ← color.primary.default."}
        flujo.rellenar(self.carpeta / "tokens" / "2-tokens.md", rellenar_tabla)
        self.correr("fuente", "--sesion", "2", "--tipo", "oficial", "--url", "https://example.org/formato-tokens",
                    "--titulo", "Formato de tokens", "--fecha", "2025-10")
        salida = self.correr("cerrar", "--sesion", "2", codigo=1)
        self.assertIn("no nombra 35 roles del ColorScheme", salida)
        self.assertIn("onPrimary", salida)
        tabla = "\n".join("| `%s` | color.surface.default |" % rol for rol in flujo.diseno.ROLES_COLORSCHEME)
        ruta = self.carpeta / "tokens" / "2-tokens.md"
        ruta.write_text(ruta.read_text(encoding="utf-8") + "\n" + tabla + "\n", encoding="utf-8")
        self.correr("cerrar", "--sesion", "2")
        tarea = [t for t in self.datos()["tareas"].values() if t.get("integracion")][0]
        self.assertEqual(tarea["archivos"], ["app/src/main/kotlin/ejemplo/Theme.kt"])
        texto = self.siguiente()
        self.assertNotIn("--paquete <paquete del proyecto>", json.dumps(texto, ensure_ascii=False))

    def test_una_ruta_de_token_no_nombra_el_rol(self):
        self.etapa_0(modo="guiado", extra=("--traducir", "compose"))
        ruta = self.carpeta / "tokens" / "2-tokens.md"
        write(ruta, "Tema: color.primary.default, color.surface.default y color.feedback.error.\n"
                    "| `onPrimary` | color.primary.on |\n")
        faltan = flujo.diseno.roles_sin_nombrar(self.carpeta, self.datos())
        self.assertIn("primary", faltan)
        self.assertIn("surface", faltan)
        self.assertIn("error", faltan)
        self.assertNotIn("onPrimary", faltan)

    def test_escala_deducida_con_base_no_positiva(self):
        self.assertIsNone(d.escala_deducida({"md": 0, "lg": 20}, None))
        self.assertIsNone(d.escala_deducida({"md": -4, "lg": 20}, 1.25))

    def test_roles_de_compose_y_fijos(self):
        self.assertEqual(len(flujo.diseno.ROLES_COLORSCHEME), 36)
        self.assertEqual(len(flujo.diseno.ROLES_COLORSCHEME_FIJOS), 12)
        self.assertIn("onTertiaryFixedVariant", flujo.diseno.ROLES_COLORSCHEME_FIJOS)

    def test_nivel_del_reporte_de_hb_implement(self):
        self.assertEqual(flujo.diseno.NIVEL_REPORTE, {"alta": "alto", "media": "medio", "baja": "bajo"})
        tarea = {"id": "T-9", "texto": "Integrar", "urgencia": "baja"}
        self.proyecto.joinpath("design").mkdir()
        texto = flujo.diseno.texto_aplicar(self.carpeta, {"tareas": {}, "sesiones": {}, "revisiones": {}}, tarea)
        self.assertIn("el riesgo o la severidad de esta tarea es «bajo» (urgencia baja)", texto)


if __name__ == "__main__":
    unittest.main()
