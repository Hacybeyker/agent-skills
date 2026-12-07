# Estándares

Los hechos que usa hb-design, cada uno con la URL que se leyó y su fecha o su vigencia. **Verificados el 2026-12-06:** antes de citarlos, vuelve a abrir la fuente y registra tu lectura (`fuente --tipo oficial --fecha …` o `--vigencia "vigente al AAAA-MM-DD"`). Lo que figura al final como «No verificado» no se afirma.

## WCAG 2.2

WCAG 2.2 es una Recomendación del W3C, publicada el 2023-10-05 y republicada con erratas el 2024-12-12. No hay una edición 2.x más reciente; WCAG 3 sigue siendo un borrador temprano.

- Norma: https://www.w3.org/TR/WCAG22/ (2024-12-12; vigente al 2026-12-06)
- Estado y versiones: https://www.w3.org/WAI/standards-guidelines/wcag/ (actualizada el 2026-09-17)

| Criterio (AA) | Qué exige | Dónde lo usa hb-design |
| --- | --- | --- |
| 1.4.3 Contraste (mínimo) | Texto: 4.5:1. Texto grande: 3:1. Exentos los logotipos y lo incidental (componentes inactivos, decoración) | Pares AA de las direcciones y de los tokens; contraste medido |
| 1.4.4 Cambio de tamaño del texto | El texto se amplía hasta el 200 % sin perder contenido ni funcionalidad | Auditoría (A2) |
| 1.4.10 Reflow | Sin desplazamiento en dos dimensiones a 320 CSS px de ancho, salvo lo que necesita dos dimensiones (mapas, tablas de datos) | Pantallas celular primero; auditoría (A7) |
| 1.4.11 Contraste no textual | 3:1 contra los colores adyacentes para identificar componentes y sus estados (salvo los inactivos) y las partes de un gráfico | Pares de borde, foco, primario y acento |
| 1.4.12 Espaciado del texto | Sin pérdida al fijar interlineado 1.5, espacio tras párrafo 2, letras 0.12 y palabras 0.16 veces el tamaño | Interlineado de la tipografía |
| 2.4.7 Foco visible | El indicador de foco del teclado es visible | Estado «Foco» de cada componente |
| 2.4.11 Foco no oculto (mínimo) | El contenido del autor no tapa por completo el componente con foco (nuevo en 2.2) | Barras fijas y diálogos |
| 2.5.7 Movimientos de arrastre | Lo que se hace arrastrando también se hace con un solo puntero sin arrastrar (nuevo en 2.2) | Componentes con arrastre |
| 2.5.8 Tamaño del objetivo (mínimo) | 24×24 CSS px, con las excepciones de espaciado, equivalente, en línea, control del agente de usuario y esencial (nuevo en 2.2) | Objetivos táctiles en la web |
| 3.3.8 Autenticación accesible (mínimo) | Ningún paso exige una prueba cognitiva, salvo con una alternativa o una ayuda (pegar, autocompletar) (nuevo en 2.2) | Pantallas de inicio de sesión |

**Texto grande:** al menos 18 puntos, o 14 puntos en negrita. La norma dice que equivale «aproximadamente a 1.2 y 1.5 em» y que conviene comprobarlo con cada fuente.

**Luminancia relativa (sRGB)** y **relación de contraste**, que calcula `diseno.py contraste`:

- Cada canal: `c = valor8bit / 255`; si `c <= 0.04045`, `c / 12.92`; si no, `((c + 0.055) / 1.055) ^ 2.4`. El umbral vigente es 0.04045 (antes de mayo de 2021 era 0.03928, sin efecto práctico).
- `L = 0.2126 * R + 0.7152 * G + 0.0722 * B`.
- Relación: `(L1 + 0.05) / (L2 + 0.05)`, con L1 la del color más claro. Va de 1:1 a 21:1.

## Design Tokens (DTCG)

- **Versión estable vigente: 2025.10**, publicada el 2025-10-28, con los módulos Format (https://www.designtokens.org/TR/2025.10/format/), Color (https://www.designtokens.org/TR/2025.10/color/) y Resolver (https://www.designtokens.org/TR/2025.10/resolver/). Índice: https://www.designtokens.org/TR/2025.10/. Anuncio: https://www.w3.org/community/design-tokens/2025/10/28/design-tokens-specification-reaches-first-stable-version/
- **Estado:** *Final Community Group Report* del Design Tokens Community Group. El documento dice que no es un estándar del W3C ni está en su vía de estándares: **no es una Recomendación del W3C**.
- **Borrador:** hay uno de vista previa (https://www.designtokens.org/TR/drafts/format/, «Experimental», 2026-09-08) que pide no implementarlo ni citarlo. Se usa la 2025.10.
- **Archivo:** JSON, extensión `.tokens` o `.tokens.json`; media type `application/design-tokens+json` (o `application/json`). El resolver, `.resolver.json`.
- **Nombres:** distinguen mayúsculas; no empiezan con `$`; no llevan `{`, `}` ni `.`.
- **Propiedades:** `$value` (obligatoria), `$type` (se hereda del grupo; el del token gana; las herramientas no adivinan el tipo), `$description`, `$extensions` (se conservan aunque no se entiendan), `$deprecated`.
- **Alias:** `"{grupo.token}"` al `$value` completo; JSON Pointer `{"$ref": "#/…"}`; una referencia circular es un error.
- **Tipos básicos:** `color`, `dimension`, `fontFamily`, `fontWeight`, `duration`, `cubicBezier` y `number`. Compuestos: `strokeStyle`, `border`, `transition`, `shadow`, `gradient` y `typography`.
- **Valores:** `color` con `colorSpace` (por ejemplo `srgb`), `components` (en `srgb`, de 0 a 1), `alpha` opcional (1 por defecto) y `hex` opcional; `dimension` con `unit` `px` o `rem`, obligatoria también en 0; `duration` con `unit` `ms` o `s`; `fontWeight` de 1 a 1000 o su alias en minúsculas (`regular` 400, `semi-bold` 600, `bold` 700…).
- **Resolver:** raíz con `version: "2025.10"` y `resolutionOrder` (obligatorias), `sets` (con `sources`) y `modifiers` (con `contexts` y un `default` que coincide con un contexto). Si dos elementos definen el mismo token, gana el posterior; los alias se resuelven después. El patrón de [tokens.md](tokens.md#claro-y-oscuro-con-el-resolver) sale de su ejemplo.

## Core Web Vitals

- https://web.dev/articles/vitals (actualizada el 2024-10-31)
- https://web.dev/articles/inp (actualizada el 2025-09-02)

| Métrica | Bueno |
| --- | --- |
| LCP (Largest Contentful Paint) | ≤ 2.5 s |
| INP (Interaction to Next Paint) | ≤ 200 ms (mejorable hasta 500 ms; malo por encima) |
| CLS (Cumulative Layout Shift) | ≤ 0.1 |

- Se evalúan en el **percentil 75** de las cargas, por separado en móvil y en escritorio, con **datos de campo**.
- INP reemplazó a FID como Core Web Vital el 12 de marzo de 2024 (https://web.dev/blog/inp-cwv-march-12).
- En laboratorio, Lighthouse no mide INP: usa **TBT** como sustituto, y TBT no es una Core Web Vital. No hay una cifra oficial verificada de «bueno» para TBT.

## Heurísticas de Nielsen

- Las 10 heurísticas de usabilidad, de Jakob Nielsen: https://www.nngroup.com/articles/ten-usability-heuristics/ (1994-04-24, actualizadas en 2020 y revisadas el 2024-01-30). Los nombres, en [auditoria.md](auditoria.md#4--heurísticas-de-nielsen).
- La escala de severidad de 0 a 4: https://www.nngroup.com/articles/how-to-rate-the-severity-of-usability-problems/ (1994-11-01). Combina frecuencia, impacto y persistencia.

## Guías de plataforma

### Apple Human Interface Guidelines

- **Accesibilidad:** https://developer.apple.com/design/human-interface-guidelines/accessibility (último cambio: 2025-06-09). Controles en iOS y iPadOS: **44×44 pt por defecto y 28×28 pt como mínimo** (44×44 no es el mínimo). Texto propio en iOS: 17 pt por defecto, 11 pt como mínimo. Contraste con los valores AA de WCAG (4.5:1 hasta 17 pt; 3:1 desde 18 pt o en negrita); si no se alcanza por defecto, ofrecer un esquema de mayor contraste con Increase Contrast. Texto ampliable al menos al 200 %.
- **Tipografía y Dynamic Type:** https://developer.apple.com/design/human-interface-guidelines/typography (último cambio: 2025-12-16). El diseño se adapta a todos los tamaños; se prueba con los tamaños grandes de accesibilidad; se trunca lo mínimo.
- **Modo oscuro:** https://developer.apple.com/design/human-interface-guidelines/dark-mode (último cambio: 2024-08-06). La app respeta la apariencia del sistema, sin un ajuste propio; colores semánticos, nunca fijos en el código; contraste no menor a 4.5:1 y 7:1 como meta en texto pequeño; probar con Increase Contrast y Reduce Transparency.

### Material Design 3

Las páginas no traen fecha visible: vigentes al 2026-12-06. El sitio se carga con JavaScript: una lectura web sin navegador puede traer solo el título; usa herramientas de navegador o una fuente oficial alternativa que verifiques.

- **Objetivos táctiles:** https://m3.material.io/foundations/designing/structure. Al menos **48×48 dp**; 8 dp o más entre objetivos; los de puntero, al menos 44×44 dp.
- **Roles de color:** https://m3.material.io/styles/color/roles. Los roles `on-*` son el color del texto o del ícono sobre su pareja; los pares tienen un contraste mínimo de 3:1, garantizado solo en sus pares previstos; los roles se implementan como tokens.
- **Escala tipográfica:** https://m3.material.io/styles/typography/type-scale-tokens. Roles Display, Headline, Title, Body y Label, cada uno en large, medium y small.
- **Breakpoints:** https://m3.material.io/foundations/layout/breakpoints/overview. Compact < 600 dp, Medium 600–839, Expanded 840–1199, Large 1200–1599, Extra-large ≥ 1600.

### Android

- **Window size classes:** https://developer.android.com/develop/ui/compose/layouts/adaptive/use-window-size-classes (vigente al 2026-12-06). Ancho: compact < 600 dp, medium 600–840, expanded 840–1200, large 1200–1600, extra-large ≥ 1600 (límite inferior incluido).
- **`ColorScheme` de Compose Material 3:** https://developer.android.com/reference/kotlin/androidx/compose/material3/ColorScheme (vigente al 2026-12-07). 29 roles desde material3 1.0.0, 7 `surface*` (`surfaceBright`, `surfaceDim`, `surfaceContainer*`) desde 1.2.0 y 12 `*Fixed` en el constructor desde 1.4.0; la lista está en [tokens.md](tokens.md).
- **Accesibilidad:** https://developer.android.com/guide/topics/ui/accessibility/apps (vigente al 2026-12-06). Objetivos táctiles de al menos **48×48 dp**; contraste de 4.5:1 para texto de menos de 18 sp (o 14 sp en negrita) y 3:1 para el resto.

## No verificado

No se afirma hasta verificarlo:

- La equivalencia del texto grande en CSS px (18 pt ≈ 24 px y 14 pt ≈ 18.66 px): la norma solo dice «aproximadamente 1.2 y 1.5 em».
- La posición exacta del objeto `$ref` dentro de un token DTCG: el alias seguro es el de llaves.
- Las propiedades de los tipos compuestos de DTCG (`border`, `shadow`, `typography`…).
- Si la tabla de pesos de Lighthouse corresponde a su versión actual.
- Cuántos roles de color describe hoy la guía de Material 3 (m3.material.io); los de la API de Compose sí están verificados (Android, arriba).
