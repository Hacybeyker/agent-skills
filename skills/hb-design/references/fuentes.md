# Fuentes de principios

El catálogo del que la sesión 1 (y las demás, cuando lo necesitan) extrae principios. Las URL se abrieron el **2026-12-06**: vuelve a abrir la página concreta que citas y regístrala con `fuente --tipo principios --vigencia "vigente al AAAA-MM-DD"`.

## La regla

De estas fuentes **se extraen principios**: criterios de accesibilidad, de jerarquía, de espaciado, de estados, de patrones de interacción, de contenido y de estructura de tokens. **Nunca se copia** su identidad visual, sus logotipos, sus nombres de marca, sus ilustraciones, sus íconos, sus tipografías propias ni el diseño propio de sus componentes o pantallas.

- Lo que se extrae se **reescribe** con palabras y valores propios del proyecto, y se cita la fuente en el registro (`S-…`).
- **Ningún entregable nombra una marca:** ni las direcciones, ni los tokens, ni los componentes, ni las pantallas. La fuente se nombra solo en el registro. Los nombres técnicos de plataformas, APIs y estándares que el código usa o cumple (Material 3, `ColorScheme`, HIG, WCAG) sí van.
- El código o los tokens con licencia abierta solo se reutilizan cumpliendo esa licencia, y **nunca para imitar la marca** de la que vienen. En la duda, no se reutiliza: se extrae el principio.

## Catálogo

| Fuente | URL oficial | Qué sirve para extraer | Términos |
| --- | --- | --- | --- |
| Material Design 3 | https://m3.material.io/ | Breakpoints, objetivos táctiles (48×48 dp), roles de color en pares con contraste mínimo de 3:1, escala tipográfica (Display, Headline, Title, Body y Label) como tokens, movimiento con tokens y accesibilidad | Se presenta como un sistema de diseño open source; el repositorio de componentes para Android tiene licencia Apache-2.0. La licencia del texto y las imágenes del sitio no está verificada |
| Shopify Polaris | https://shopify.dev/docs/api/polaris y sus guías de apps en https://shopify.dev/docs/apps/design | Diseñar primero para móvil, ser coherente con el entorno donde vive la app, accesibilidad y una exigencia mínima de calidad | Polaris React está deprecado (su repositorio se archivó el 2026-09-11). El código tiene una licencia propia que limita su uso a apps que se integran con esa plataforma; íconos e imágenes, otra licencia. **Solo principios** |
| IBM Carbon Design System | https://carbondesignsystem.com/ | Fundamentos (cuadrícula, accesibilidad, color, contenido, movimiento, espaciado, temas y tipografía), patrones (diálogos, formularios, estados vacíos, filtros, carga y búsqueda) y visualización de datos | El repositorio tiene licencia Apache 2.0; la marca es de su dueño |
| GitHub Primer | https://primer.style/ | Fundamentos de accesibilidad, tokens de color, espaciado y tipografía, y cómo se estructuran tokens con `$value`, `$type` y `$extensions` | El repositorio de primitivas tiene licencia MIT; los íconos y la marca son de su dueño |
| Atlassian Design System | https://atlassian.design/ | Fundamentos (color, tipografía, accesibilidad, iconografía) y cómo se nombran los tokens semánticos (por ejemplo, `color.text.danger`) | Licencia restrictiva (https://atlassian.design/license, actualizada el 2025-03-13): prohíbe modificar, redistribuir y crear obras derivadas. **Solo principios:** no se copian sus tokens, código ni recursos |
| Apple Human Interface Guidelines | https://developer.apple.com/design/human-interface-guidelines | Tamaños de control por plataforma (44×44 pt por defecto en iOS, 28×28 pt como mínimo), Dynamic Type, modo oscuro con colores semánticos, contraste y accesibilidad | Las páginas no indican una licencia de reutilización; las marcas, los símbolos y las fuentes del sistema son de su dueño |
| Baymard Institute | https://baymard.com/research | Investigación de usabilidad para comercio electrónico: artículos públicos, *benchmarks* de casos de estudio y ejemplos de diseño anotados | Solo se citan y resumen los artículos públicos; el contenido de pago (https://baymard.com/pricing) no se reproduce |

Los estándares (WCAG 2.2, DTCG, Core Web Vitals, las heurísticas de Nielsen) no son fuentes de principios sino **fuentes oficiales**: van con `--tipo oficial` ([estandares.md](estandares.md)).

## Cómo elegir

| Si el producto… | Empieza por |
| --- | --- |
| Es Android o multiplataforma con Compose | Material Design 3 y la guía de accesibilidad de Android |
| Es iOS | Apple HIG |
| Es web con formularios, tablas o datos | Carbon (patrones y visualización de datos) y Primer (accesibilidad y tokens) |
| Vende algo en línea | Los artículos públicos de Baymard sobre el recorrido de compra |
| Necesita nombrar muchos tokens semánticos | Cómo los nombran Atlassian y Primer (solo el criterio de nombres) |

**m3.material.io se carga con JavaScript:** una lectura web sin navegador puede traer solo el título. Ábrela con herramientas de navegador o usa una fuente oficial alternativa que verifiques (por ejemplo, la documentación de Android para desarrolladores sobre el mismo tema), y registra la que leíste de verdad. **Las HIG de Apple tampoco cargan sin JavaScript:** cada página tiene su versión en JSON, que sí se lee sin navegador: `https://developer.apple.com/tutorials/data/design/human-interface-guidelines/<página>.json` (por ejemplo, `…/accessibility.json`); registra la URL de la página, no la del JSON.

Una fuente fuera del catálogo vale si es la página oficial de quien la publica, con su fecha o su vigencia, y respeta la misma regla.

## Registrar y citar en cada sesión

Cada sesión registra con `fuente --sesion <n>` cada estándar o guía que cita (`--tipo oficial` o `principios`, con su fecha o su vigencia) y cada lectura del código en la que se apoya (`--tipo codigo --archivo <ruta relativa>` y, si aplica, `--linea <n>`), y cita su `S-…` en el entregable. `cerrar --sesion 2` y `cerrar --sesion 3` exigen al menos una fuente registrada en esa sesión o una `S-…` ya registrada citada en sus entregables (`2-tokens.md`; `screens/` y `components/`). `listar fuentes --sesion <n>` muestra las de la sesión y también las citadas en sus entregables, marcadas «citada».

## No verificado

- La licencia del texto y las imágenes de m3.material.io, de carbondesignsystem.com y de primer.style (los datos de licencia salen de sus repositorios).
- Los términos de uso del sitio de Apple Developer aplicables a las HIG.
- Si las antiguas guías de diseño de Polaris siguen publicadas en el sitio nuevo.
- Si el nivel gratuito de Baymard incluye alguna guía completa.
