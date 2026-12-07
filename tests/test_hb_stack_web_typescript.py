"""hb-stack-web-typescript: lo que el perfil afirma tras probarlo con Docker, y la plantilla del handler de caché."""
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROFILE = ROOT / "skills" / "hb-stack-web-typescript"
HANDLER = PROFILE / "assets" / "cache-handler-redis.mjs"


def read(relative):
    return (PROFILE / relative).read_text(encoding="utf-8")


class VersionTest(unittest.TestCase):
    def test_version(self):
        self.assertRegex(read("SKILL.md"), r'(?m)^  version: "1\.1\.0"$')


class CacheHandlerTemplateTest(unittest.TestCase):
    """1.1.0: la plantilla de cacheHandlers que el perfil enlaza."""

    def setUp(self):
        self.code = HANDLER.read_text(encoding="utf-8")

    def test_el_perfil_la_enlaza(self):
        self.assertIn("[assets/cache-handler-redis.mjs](assets/cache-handler-redis.mjs)", read("SKILL.md"))
        self.assertIn("[assets/cache-handler-redis.mjs](../../assets/cache-handler-redis.mjs)",
                      read("references/variants/nextjs.md"))

    def test_implementa_la_interfaz_de_next(self):
        for method in ("get", "set", "refreshTags", "getExpiration", "updateTags"):
            self.assertRegex(self.code, r"(?m)^  async %s\(" % method)
        self.assertIn("export default {", self.code)

    def test_falla_abierta_y_separa_por_despliegue(self):
        self.assertIn("disableOfflineQueue: true", self.code)
        self.assertIn("return fallback;", self.code)
        self.assertIn("process.env.DEPLOYMENT_ID", self.code)
        self.assertIn("const tagsKey = 'next:tags';", self.code)  # las invalidaciones llegan a todas las versiones
        self.assertIn("if (!client.isReady) return fallback;", self.code)  # nunca espera a que el almacén vuelva
        self.assertIn("revalidate = -1", self.code)  # revalidateTag(tag, 'max'): se sirve y se regenera

    def test_sintaxis_valida(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node no está instalado")
        result = subprocess.run([node, "--check", str(HANDLER)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


class VerifiedFactsTest(unittest.TestCase):
    """1.1.0: lo que salió de las pruebas con PostgreSQL, el navegador, contenedores y Kubernetes."""

    def test_rls_con_nullif(self):
        data = read("references/data.md")
        self.assertIn("nullif(current_setting('app.tenant_id', true), '')::uuid", data)
        self.assertNotRegex(data, r"using \(tenant_id = current_setting\(")

    def test_csp_con_nonce_y_cache_components(self):
        nextjs = read("references/variants/nextjs.md")
        self.assertIn("el área autenticada no es dinámica por leer la sesión", nextjs)
        self.assertIn("`<Suspense fallback={null}>`", nextjs)

    def test_ninguna_url_absoluta_desde_request_url(self):
        self.assertIn("**Ninguna URL absoluta sale de `request.url`.**", read("references/variants/nextjs.md"))

    def test_apagado_y_despliegue(self):
        deployment = read("references/deployment.md")
        self.assertNotIn("devuelve 503 mientras se apaga", deployment)
        self.assertIn("preStop: { sleep: { seconds: 5 } }", deployment)
        self.assertIn("matchLabelKeys: [pod-template-hash]", deployment)
        self.assertIn("`PodDisruptionBudget`", deployment)
        self.assertIn("**El pool de la base no hace falta cerrarlo a mano:**", deployment)
        self.assertIn("no cierres lo que las solicitudes en curso todavía usan", deployment)

    def test_e2e_contra_el_servidor_standalone(self):
        nextjs = read("references/variants/nextjs.md")
        self.assertNotIn("next build && next start", nextjs)
        self.assertIn("`node .next/standalone/server.js`", nextjs)

    def test_presupuesto_relativo_a_la_base_del_framework(self):
        performance = read("references/performance.md")
        self.assertNotRegex(performance, r"\| 150 kB, y nunca")
        self.assertIn("La base del framework", performance)


if __name__ == "__main__":
    unittest.main()
