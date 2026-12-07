"""Tests de hb-design (skills/hb-design/scripts/diseno.py): las apps nativas.

La detección de Compose Multiplatform con su contenedor de iOS, el emulador y el simulador (con dobles: no depende de la
máquina), el presupuesto «no aplica», las capturas en dp, el escaneo (íconos del lanzador, colores transparentes,
exclusiones, carpetas y escaneos parciales), la corrección de contrastes y de hallazgos, y la reverificación que sigue a
los componentes compartidos. El proyecto es inventado (una huerta comunitaria en Kotlin Multiplatform).
"""
import collections
import contextlib
import importlib.util
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from helpers import ROOT, write

SCRIPT = ROOT / "skills" / "hb-design" / "scripts" / "diseno.py"
spec = importlib.util.spec_from_file_location("diseno_nativo", str(SCRIPT))
diseno = importlib.util.module_from_spec(spec)
spec.loader.exec_module(diseno)

PNG = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x01w\x00\x00\x02\x00\x08\x02\x00\x00\x00"
UI = "composeApp/src/commonMain/kotlin/ui"
RES = "composeApp/src/androidMain/res"


def ejecutar(*argumentos):
    salida, errores = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(errores):
        codigo = diseno.main([str(a) for a in argumentos])
    return codigo, salida.getvalue(), errores.getvalue()


def setUpModule():
    os.environ["HB_DESIGN_HOY"] = "2026-12-01"


def proyecto_kmp(raiz, vistas_swiftui=False):
    write(raiz / "settings.gradle.kts", 'rootProject.name = "huerta"\n')
    write(raiz / "composeApp" / "build.gradle.kts",
          'plugins { kotlin("multiplatform"); id("org.jetbrains.compose"); id("com.android.application") }\n'
          'kotlin { androidTarget(); iosArm64(); iosSimulatorArm64() }\nandroid {\n}\n')
    write(raiz / UI / "InicioScreen.kt", "@Composable\nfun InicioScreen() {\n  Box(Modifier.background("
          "Color(0x00000000)))\n  Text(\"Hola\", color = Color(0xFF6A1B9A))\n}\n")
    write(raiz / RES / "drawable" / "ic_launcher_foreground.xml",
          '<vector><path android:fillColor="#3DDC84"/><path android:fillColor="#FF3DDC84"/></vector>\n')
    write(raiz / RES / "mipmap-anydpi-v26" / "ic_launcher.xml", '<adaptive-icon android:tint="#3ddc84"/>\n')
    write(raiz / RES / "drawable" / "velo.xml", '<shape><solid android:color="#44000000"/>'
          '<stroke android:color="#00000000"/><gradient android:startColor="#ff6a1b9a" android:endColor="#6A1B9A"/>'
          '</shape>\n')
    swift = ("import SwiftUI\nimport ComposeApp\n\nstruct ComposeView: UIViewControllerRepresentable {}\n\n"
             "struct ContentView: View { var body: some View { ComposeView() } }\n")
    if vistas_swiftui:
        swift += "struct PerfilView: View { var body: some View { Text(\"Perfil\") } }\n"
    write(raiz / "iosApp" / "iosApp" / "ContentView.swift", swift)


class Base(unittest.TestCase):
    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.temporal = Path(temporal.name).resolve()
        self.proyecto = self.temporal / "huerta"
        proyecto_kmp(self.proyecto)
        self.carpeta = self.proyecto / "design"
        for nombre, valor in (("buscar_herramientas", lambda: collections.OrderedDict([
                ("navegador", None), ("lighthouse", None), ("node", None), ("npx", None)])),
                ("buscar_emulador", lambda plataformas: "emulador de Android (2 AVD)")):
            self.addCleanup(setattr, diseno, nombre, getattr(diseno, nombre))
            setattr(diseno, nombre, valor)

    def correr(self, *argumentos, codigo=0):
        resultado, salida, errores = ejecutar(*(list(argumentos) + ["--carpeta", self.carpeta]))
        self.assertEqual(resultado, codigo, "%s\n%s%s" % (" ".join(map(str, argumentos)), salida, errores))
        return salida + errores

    def datos(self):
        return json.loads((self.carpeta / "diseno.json").read_text(encoding="utf-8"))

    def brief(self):
        self.correr("detectar", "--proyecto", self.proyecto)
        self.correr("brief", "--modo", "autonomo", "--supuestos")

    def png(self, nombre):
        ruta = self.temporal / nombre
        ruta.write_bytes(PNG)
        return ruta


class DeteccionTest(Base):
    def test_compose_multiplatform_con_contenedor_de_ios(self):
        deteccion = diseno.detectar_proyecto(self.proyecto, self.carpeta)
        swift = [s for s in deteccion["stacks"] if s["stack"] == "swiftui"][0]
        self.assertTrue(swift["contenedor"])
        self.assertEqual(diseno.destinos_detectados(deteccion), ["compose"])
        self.assertEqual(deteccion["plataformas"], ["android", "ios"])
        # sin los íconos del lanzador ni los velos con alfa: solo el hex opaco que se usa de verdad
        self.assertEqual(deteccion["colores"]["frecuentes"], [["#6a1b9a", 2]])
        self.assertEqual(deteccion["herramientas"]["emulador"], "emulador de Android (2 AVD)")

    def test_vistas_propias_de_swiftui_si_son_otro_stack(self):
        otro = self.temporal / "otra"
        proyecto_kmp(otro, vistas_swiftui=True)
        deteccion = diseno.detectar_proyecto(otro, otro / "design")
        self.assertEqual(diseno.destinos_detectados(deteccion), ["compose", "swiftui"])

    def test_supuestos_de_una_app_nativa(self):
        salida = self.correr("detectar", "--proyecto", self.proyecto)
        self.assertIn("herramientas que faltan: ninguna", salida)
        self.correr("brief", "--modo", "autonomo", "--supuestos")
        b = self.datos()["brief"]
        self.assertEqual(b["presupuesto"], "no aplica")
        self.assertEqual(b["herramientas"], {"emulador": "si"})
        self.assertEqual(b["traducir"], ["compose"])
        self.assertIn("#6a1b9a", b["restricciones"])
        self.assertNotIn("3ddc84", b["restricciones"].lower())
        texto = (self.carpeta / "proyecto.md").read_text(encoding="utf-8")
        self.assertIn("| emulador | ✔ emulador de Android (2 AVD) | — |", texto)
        self.assertNotIn("| navegador |", texto)
        self.assertIn("Presupuesto de rendimiento: no aplica", texto)
        self.assertIn("no puede ser negativo", self.correr("brief", "--presupuesto", "ttid=-1", codigo=1))
        self.correr("brief", "--presupuesto", "ttid=450,ttfd=1200", "--motivo", "El dueño fija el arranque")
        self.assertEqual(self.datos()["brief"]["presupuesto"], {"ttid": 450, "ttfd": 1200})


class EmuladorTest(unittest.TestCase):
    """buscar_emulador con dobles del SDK y de los comandos: no instala ni arranca nada."""

    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.sdk = Path(temporal.name)
        write(self.sdk / "emulator" / "emulator", "")
        write(self.sdk / "xcode" / "usr" / "bin" / "simctl", "")
        self.comandos = []

    def correr_lista(self, comando, segundos=20):
        self.comandos.append(comando)
        if comando[-1] == "-list-avds":
            return "INFO    | Storing crashdata\nPixel_8\nTablet_10\n"
        if comando[0] == "xcode-select":
            return str(self.sdk / "xcode") + "\n"
        if comando[1:] == ["list", "devices", "available"]:
            return ("-- iOS 18.0 --\n    iPhone 16 (0A1B2C3D-4E5F-4A6B-8C7D-0E1F2A3B4C5D) (Shutdown)\n"
                    "    iPad Air (1A1B2C3D-4E5F-4A6B-8C7D-0E1F2A3B4C5D) (Shutdown)\n")
        return None

    def test_lista_avd_y_simuladores(self):
        with mock.patch.object(diseno, "sdk_android", lambda: self.sdk), \
                mock.patch.object(diseno, "correr_lista", self.correr_lista), \
                mock.patch.object(diseno.sys, "platform", "darwin"):
            self.assertEqual(diseno.buscar_emulador(["android", "ios"]),
                             "emulador de Android (2 AVD), simulador de iOS (2 dispositivos)")
            self.comandos = []
            self.assertIsNone(diseno.buscar_emulador(["web"]))
            self.assertEqual(self.comandos, [])  # en la web no pregunta nada
        self.assertNotIn("xcrun", [c[0] for c in self.comandos])

    def test_sin_sdk_ni_xcode(self):
        with mock.patch.object(diseno, "sdk_android", lambda: None), \
                mock.patch.object(diseno, "correr_lista", lambda comando, segundos=20: None):
            self.assertIsNone(diseno.buscar_emulador(["android", "ios"]))

    def test_herramientas_relevantes(self):
        self.assertEqual(diseno.herramientas_relevantes(["android", "ios"]), ["emulador"])
        self.assertEqual(diseno.herramientas_relevantes(["web"]), ["navegador", "lighthouse"])
        self.assertEqual(diseno.herramientas_relevantes(["web", "android"]), ["navegador", "lighthouse", "emulador"])


class EscaneoTest(Base):
    def test_alfa_y_hex_opaco(self):
        self.assertEqual(diseno.alfa_de("#00000000", "res/drawable/a.xml"), 0)
        self.assertEqual(diseno.alfa_de("#ffffff00", "estilos.css"), 0)  # CSS: #RRGGBBAA
        self.assertEqual(diseno.alfa_de("#ffffff00", "res/drawable/a.xml"), 1.0)  # Android: #AARRGGBB
        self.assertEqual(diseno.alfa_de("Color(0x00FFFFFF", "Tema.kt"), 0)
        self.assertEqual(diseno.alfa_de("rgba(0, 0, 0, 0)", "a.css"), 0)
        self.assertEqual(diseno.hex_opaco("#FF6A1B9A", "res/values/a.xml"), "#6a1b9a")
        self.assertIsNone(diseno.hex_opaco("#33ffffff", "res/drawable/a.xml"))

    def test_lanzador_transparentes_y_exclusiones(self):
        self.brief()
        codigo, salida, _ = ejecutar("auditar", "--codigo", "--carpeta", self.carpeta)
        self.assertIn("ícono del lanzador (no es UI de la app), excluido", salida)
        self.assertIn("· 2 colores totalmente transparentes: no pintan ningún color, no cuentan", salida)
        self.assertIn("colores fijos: 4 ·", salida)  # Color(0xFF6A1B9A), #44000000 y los dos #6a1b9a
        salida = self.correr("auditar", "--excluir", RES + "/drawable/velo.xml", "--motivo",
                             "Velo de una foto de ejemplo")
        self.assertIn("Fuera del escaneo", salida)
        self.assertIn("relativo al proyecto", self.correr("auditar", "--excluir", "../fuera", "--motivo",
                                                       "No es de este proyecto", codigo=1))
        codigo, salida, _ = ejecutar("auditar", "--codigo", "--carpeta", self.carpeta)
        self.assertIn("· %s/drawable/velo.xml: Velo de una foto de ejemplo, excluido" % RES, salida)
        self.assertIn("colores fijos: 1 ·", salida)

    def test_carpeta_y_escaneo_parcial(self):
        self.brief()
        ejecutar("auditar", "--codigo", "--carpeta", self.carpeta)
        codigo, salida, _ = ejecutar("auditar", "--codigo", "--archivos", RES + "/", "--carpeta", self.carpeta)
        self.assertEqual(codigo, 0)
        self.assertNotIn("No existe", salida)
        self.assertIn("Alcance: 1 carpeta dada (3 archivos de UI)", salida)
        self.assertIn("como escaneo parcial", salida)
        auditoria = self.datos()["auditoria"]
        self.assertEqual(auditoria["codigo"]["alcance"], "todo el proyecto")  # la parcial no la pisa
        self.assertEqual(auditoria["codigo_parcial"]["solo"], [RES + "/"])
        absoluta = str(self.proyecto / UI / "InicioScreen.kt")
        codigo, salida, _ = ejecutar("auditar", "--codigo", "--archivos", absoluta, "--carpeta", self.carpeta)
        self.assertIn("Alcance: 1 archivo dado", salida)

    def test_rutas_relativas(self):
        self.assertEqual(diseno.rutas_relativas("%s/a.kt,b.kt" % self.proyecto, self.proyecto), ["a.kt", "b.kt"])
        with self.assertRaises(diseno.Fallo):
            diseno.rutas_relativas(str(self.temporal / "otra" / "a.kt"), self.proyecto)


class TareaTest(Base):
    def test_borrado_y_nota_despues(self):
        self.brief()
        self.correr("tarea", "--texto", "Quitar el color fijo de la pantalla de inicio", "--pantalla", "inicio")
        datos = self.datos()
        ident = sorted(datos["tareas"])[-1]
        salida = self.correr("tarea", "--hecha", ident, "--nota", "Quitado el archivo viejo de colores",
                             "--archivos", "%s/Viejo.kt,%s/InicioScreen.kt" % (UI, UI))
        self.assertIn("%s/Viejo.kt ya no existe: se toma como borrado" % UI, salida)
        self.assertNotIn("⚠ No existe", salida)
        self.assertIn("tarea --id %s --nota" % ident, salida)
        self.assertIn("auditar --excluir", salida)
        self.correr("tarea", "--id", ident, "--nota", "El morado es el del logotipo de la huerta")
        nota = self.datos()["tareas"][ident]["hecha"]["nota"]
        self.assertEqual(nota, "Quitado el archivo viejo de colores · El morado es el del logotipo de la huerta")
        self.correr("tarea", "--texto", "Otra tarea todavía sin aplicar en inicio", "--pantalla", "inicio")
        otra = sorted(self.datos()["tareas"], key=diseno.numero_id)[-1]
        self.assertIn("no lo está", self.correr("tarea", "--id", otra, "--nota", "Una nota que no va", codigo=1))


class AuditoriaNativaTest(Base):
    def test_capturas_en_dp(self):
        self.brief()
        self.assertIn("en dp, de 240 a 3840", self.correr("auditar", "--captura", self.png("a.png"), "--pantalla",
                                                          "inicio", "--ancho", "100", "--tema", "claro", codigo=1))
        salida = self.correr("auditar", "--captura", self.png("b.png"), "--pantalla", "inicio", "--ancho", "360",
                             "--tema", "claro")
        self.assertIn("inicio · 360 dp · claro", salida)
        salida = self.correr("auditar", "--captura", self.png("c.png"), "--pantalla", "inicio", "--ancho", "360",
                             "--tema", "claro", "--caso", "foco")
        self.assertIn("audit/screenshots/inicio-360-claro-foco.png", salida)
        datos = diseno.cargar(self.carpeta)
        self.assertEqual(len(datos["auditoria"]["capturas"]), 2)  # la de apoyo no reemplaza la exigida
        faltas = diseno.pendientes_sesion(self.carpeta, datos, "5")
        texto = "; ".join(faltas)
        self.assertIn("capturas de inicio: ventana grande (600 dp o más) claro, celular (menos de 600 dp) oscuro, "
                      "ventana grande (600 dp o más) oscuro", texto)
        self.assertIn("--sin-herramienta emulador", texto)
        self.assertNotIn("las medidas de", texto)  # el presupuesto no aplica
        self.correr("auditar", "--sin-herramienta", "emulador", "--motivo", "Sin emulador en esta máquina")
        faltas = diseno.pendientes_sesion(self.carpeta, diseno.cargar(self.carpeta), "5")
        self.assertFalse([f for f in faltas if f.startswith("capturas de")])

    def test_anchos_de_la_web(self):
        datos = {"brief": {"plataformas": ["web"]}}
        self.assertEqual(diseno.anchos_faltantes(datos, {375}), ["1280 px"])
        self.assertEqual(diseno.anchos_faltantes({"brief": {"plataformas": ["android"]}}, {360, 840}), [])

    def test_contrastes_con_id(self):
        self.brief()
        self.correr("auditar", "--contraste", "#777777,#ffffff", "--pantalla", "inicio", "--tema", "claro",
                    "--donde", "Texto secundario")
        salida = self.correr("auditar", "--contraste", "#777777,#FFFFFF", "--pantalla", "inicio", "--tema", "claro",
                             "--donde", "Subtítulo de la fila")
        self.assertIn("Duplicaría C-1", salida)
        self.assertIn("auditar --contraste-id C-1 --quitar", salida)
        self.assertIn("señala C-1 y C-2; usa el id", self.correr("auditar", "--contraste-id", "#777777,#ffffff",
                                                                "--donde", "Otro", codigo=1))
        self.assertIn("--motivo", self.correr("auditar", "--contraste-id", "C-2", "--quitar", codigo=1))
        self.correr("auditar", "--contraste-id", "C-2", "--quitar", "--motivo", "Era el mismo lugar que C-1")
        salida = self.correr("auditar", "--contraste-id", "#777777,#ffffff", "--donde", "Texto secundario de la fila",
                             "--minimo", "3")
        self.assertIn("C-1 corregido (dónde, mínimo)", salida)
        salida = self.correr("auditar", "--contraste", "#000000,#ffffff", "--pantalla", "inicio", "--tema", "oscuro",
                             "--donde", "Título")
        self.assertIn("C-3", salida)  # un id quitado no se reutiliza
        auditoria = self.datos()["auditoria"]
        self.assertEqual([c["id"] for c in auditoria["contrastes"]], ["C-1", "C-3"])
        self.assertEqual(auditoria["contrastes_quitados"][0]["quitado"]["motivo"], "Era el mismo lugar que C-1")
        self.correr("heuristica", "--n", "N4", "--estado", "cumple", "--nota", "Coherente con la plataforma")
        salida = self.correr("listar", "auditoria")
        self.assertIn("Contraste ✔ C-1 · inicio · claro · Texto secundario de la fila", salida)
        self.assertIn("N4 · cumple: Coherente con la plataforma", salida)

    def test_hallazgo_sin_sesion_afectada(self):
        self.brief()
        self.correr("hallazgo", "--sesion-afectada", "3", "--severidad", "2", "--pantalla", "inicio", "--texto",
                    "El botón no tiene estado deshabilitado", "--correccion", "Agregar el estado en la pantalla")
        self.assertIn("--heuristica", self.correr("hallazgo", "--id", "A-1", "--sesion-afectada", "no", codigo=1))
        self.correr("hallazgo", "--id", "A-1", "--sesion-afectada", "no", "--heuristica", "N5")
        hallazgo = self.datos()["hallazgos"]["A-1"]
        self.assertNotIn("sesion_afectada", hallazgo)
        self.assertEqual(hallazgo["heuristica"], "N5")

    def test_fuente_de_codigo_con_archivo_en_el_juez(self):
        self.brief()
        self.correr("fuente", "--sesion", "0", "--tipo", "codigo", "--archivo", "%s/InicioScreen.kt" % UI, "--linea",
                    "3", "--titulo", "Pantalla de inicio", "--resumen", "La pantalla de inicio pinta su fondo y texto")
        salida = self.correr("listar", "juez", "--puerta", "1")
        self.assertIn("· codigo · Pantalla de inicio · %s/InicioScreen.kt:3" % UI, salida)


class ReverificacionTest(Base):
    def test_sigue_a_los_componentes_compartidos(self):
        write(self.proyecto / UI / "BotonFavorito.kt", "@Composable\nfun BotonFavorito() {}\n")
        write(self.proyecto / UI / "CatalogoScreen.kt", "@Composable\nfun CatalogoScreen() { BotonFavorito() }\n")
        write(self.proyecto / UI / "DetalleScreen.kt", "@Composable\nfun DetalleScreen() { BotonFavorito() }\n")
        datos = {"tareas": {"T-1": {"id": "T-1", "pantalla": "detalle", "archivos": [
            "%s/BotonFavorito.kt" % UI, "%s/DetalleScreen.kt" % UI]}}}
        texto = diseno.texto_usos_compartidos(self.proyecto, self.carpeta, datos, ["T-1"])
        self.assertIn("BotonFavorito también lo usan %s/CatalogoScreen.kt" % UI, texto)
        self.assertNotIn("DetalleScreen también", texto)
        datos["tareas"]["T-1"]["archivos"] = ["%s/CatalogoScreen.kt" % UI]
        self.assertIsNone(diseno.texto_usos_compartidos(self.proyecto, self.carpeta, datos, ["T-1"]))


if __name__ == "__main__":
    unittest.main()
