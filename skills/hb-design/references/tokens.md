# Tokens (sesión 2)

**Diseñador de sistemas**, en el modelo intermedio. Convierte la dirección elegida en **tokens de diseño** en el formato DTCG, con tema claro y oscuro, y los traduce al stack del proyecto. Pasa por el revisor.

## El formato: DTCG 2025.10

Los tokens siguen la versión estable **2025.10** del formato del Design Tokens Community Group (módulos Format, Color y Resolver, publicados el 2025-10-28: https://www.designtokens.org/TR/2025.10/). Es un *Final Community Group Report*, **no una Recomendación del W3C**. El borrador de vista previa no se implementa ([estandares.md](estandares.md#design-tokens-dtcg)).

- **Archivos** JSON con la extensión `.tokens.json`.
- **Un token** es un objeto con `$value`; puede llevar `$type`, `$description`, `$extensions` y `$deprecated`. Un grupo puede fijar `$type` para todos sus tokens: el del token gana sobre el del grupo, y sin ninguno el token es inválido.
- **Nombres:** distinguen mayúsculas, no empiezan con `$` y no llevan `{`, `}` ni `.`.
- **Alias:** `"{grupo.token}"` toma el `$value` completo del token apuntado. El validador también acepta `{"$ref": "#/…"}`, pero usa llaves: es la forma confirmada. Un ciclo es un error.

### Las formas de cada valor

| `$type` | `$value` |
| --- | --- |
| `color` | `{"colorSpace": "srgb", "components": [r, g, b], "alpha": 1, "hex": "#rrggbb"}`, con cada componente de 0 a 1 |
| `dimension` | `{"value": 16, "unit": "px"}` o `"rem"`; la unidad es obligatoria también en 0 |
| `duration` | `{"value": 200, "unit": "ms"}` o `"s"` |
| `cubicBezier` | `[x1, y1, x2, y2]` |
| `fontFamily` | Un texto o una lista en orden de preferencia: `["Familia", "system-ui", "sans-serif"]` |
| `fontWeight` | Un número de 1 a 1000 o su nombre (`regular`, `semi-bold`, `bold`…, en minúsculas) |
| `number` | Un número (por ejemplo, el interlineado) |

## Los archivos

| Archivo | Qué lleva |
| --- | --- |
| `tokens/base.tokens.json` | Lo que no cambia con el tema: `font.family.heading`, `font.family.body`, `font.weight.*`, `font.size.*` (de la escala), `font.line-height.body` (`number`), `space.*` (múltiplos de la base), `radius.*`, `border.width.default`, `motion.duration.*`, `motion.easing.standard` (`cubicBezier`) y los primitivos de color `palette.light.*` y `palette.dark.*` |
| `tokens/light.tokens.json` | Los tokens semánticos del tema claro, como alias de `palette.light.*` |
| `tokens/dark.tokens.json` | Los mismos nombres, como alias de `palette.dark.*` |
| `tokens/design.resolver.json` | Los temas, con el módulo Resolver |

### Claro y oscuro con el resolver

```json
{
  "version": "2025.10",
  "sets": { "base": { "sources": [{ "$ref": "base.tokens.json" }] } },
  "modifiers": {
    "theme": {
      "contexts": {
        "light": [{ "$ref": "light.tokens.json" }],
        "dark": [{ "$ref": "dark.tokens.json" }]
      },
      "default": "light"
    }
  },
  "resolutionOrder": [{ "$ref": "#/sets/base" }, { "$ref": "#/modifiers/theme" }]
}
```

El set `base` va primero y el tema elegido encima; los alias se resuelven después. El validador lee el resolver si existe; si no, los tres archivos por su nombre.

### Tokens semánticos mínimos

En `light` y en `dark`, con los mismos nombres (son identificadores de código, en inglés):

| Token | Rol de la dirección |
| --- | --- |
| `color.background.default` | fondo |
| `color.surface.default` | superficie |
| `color.text.default` | texto |
| `color.text.muted` | texto-suave |
| `color.primary.default` | primario |
| `color.primary.on` | sobre-primario |
| `color.accent.default` | acento |
| `color.border.control` | borde |
| `color.feedback.error` | error |
| `color.feedback.success` | éxito |
| `color.focus.ring` | foco |

El código usa los semánticos, nunca los primitivos `palette.*`: así el tema cambia sin tocar las pantallas. Cada semántico es un alias de un primitivo: el color nuevo va primero a `palette.light.*` y `palette.dark.*` (en `base`) y el semántico apunta a él; `tokens` avisa (⚠) de un `color.*` de tema con un valor propio.

### Pares AA

`tokens` calcula en cada tema: `text.default`/`background.default` (4.5) · `text.default`/`surface.default` (4.5) · `text.muted`/`background.default` (4.5) · `primary.on`/`primary.default` (4.5) · `feedback.error`/`background.default` (4.5) · `primary.default`/`background.default` (3) · `border.control`/`background.default` (3) · `focus.ring`/`background.default` (3) · `focus.ring`/`surface.default` (3) · `accent.default`/`background.default` (3). Además avisa (⚠, sin error) del foco por debajo de 3 sobre otro `color.surface.*` o `color.background.*` (WCAG 1.4.11) y de los colores de estado casi iguales, que deben distinguirse a la vista: `primary.default`/`feedback.error`, `feedback.success`/`feedback.error` y `feedback.success`/`primary.default` (ΔE menor que 20). Si un componente pone texto sobre otro color (por ejemplo, un aviso sobre la superficie), registra ese par; el mismo frente y fondo reemplaza el mínimo, y `--quitar-par` lo quita:

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py tokens --par color.feedback.error,color.surface.default,4.5
cd <raíz> && python3 -I <skill>/scripts/diseno.py tokens --quitar-par color.feedback.error,color.surface.default
```

## Qué se edita

Los `tokens/*.tokens.json` son **tus entregables**: la semilla es el punto de partida y se editan a mano para ajustar valores y agregar los tokens que la semilla no trae (los que piden los componentes previstos). Lo que nunca se edita es `tokens/generated/` (se vuelve a traducir) y el registro (`diseno.json`). La semilla ya trae `color.accent.on` en cada tema, alias de `palette.<tema>.sobre-acento`: blanco o negro, el de más contraste sobre el acento.

## Pasos

1. **La semilla.** Parte de la dirección elegida en la puerta 1:

   ```bash
   cd <raíz> && python3 -I <skill>/scripts/diseno.py tokens --semilla
   ```

   Escribe `base`, `light`, `dark` y `design.resolver.json` en DTCG (con `--direccion <id>`, desde otra dirección). No pisa archivos que ya existen salvo con `--forzar`. Las dimensiones van en `px`; con `--unidad rem`, los tamaños, los espacios y los radios van en `rem` (16 px = 1 rem) y el grosor del borde queda en `px`.
2. **Ajusta** lo que la dirección no dice. La semilla nombra la escala tipográfica `font.size.xs` a `font.size.3xl` (`md` es la base; no siembra los pasos que quedan por debajo de 12 px), el espaciado `space.<n>` (múltiplos de la base), los radios `radius.none|sm|md|lg|full` y las duraciones `motion.duration.fast|normal|slow`; agrega los pasos que usen los componentes. Escalas:

   ```bash
   cd <raíz> && python3 -I <skill>/scripts/diseno.py escala --tipo --base 16 --razon 1.25 --pasos -2:6
   cd <raíz> && python3 -I <skill>/scripts/diseno.py escala --espacio --base 4 --pasos 0:12
   ```

   Los tamaños de letra salen de la escala de los tokens y el espaciado, de múltiplos de la base: `tokens` lo comprueba. La escala es la que declara `base.tokens.json` en `$extensions.hb-design.escala` (`{"base": 16, "razon": 1.25}`; la semilla la escribe con la de la dirección) o, sin ella, la que deduce de `font.size.*`. Si hace falta otra base o razón que la de la dirección (por ejemplo, la que pidió el juez), cambia la declarada y los tamaños: `tokens` avisa (⚠) que difiere de la dirección y el motivo va en `2-tokens.md` · Escalas; la dirección no se edita.

   Los tamaños que no son de letra ni espacio van en `size.<qué>.<talla>`, con las mismas tallas (`sm`, `md`, `lg`): `size.icon.*` (íconos), `size.control.*` (alto de botones y campos), `size.touch.min` (el objetivo táctil de la plataforma) y `size.avatar.*`. `escala --tipo` y `tokens` avisan (⚠) de cada tamaño por debajo de 12 px: sirve solo para texto no esencial. El texto del cuerpo no baja del mínimo de la plataforma (en iOS, 17 pt por defecto y 11 pt como mínimo, según las HIG; [estandares.md](estandares.md#guías-de-plataforma)).
3. **Valida** hasta que no quede ningún error:

   ```bash
   cd <raíz> && python3 -I <skill>/scripts/diseno.py tokens
   ```

   Comprueba el formato DTCG, los tipos, que los alias resuelvan sin ciclos, los mismos nombres en claro y oscuro, los semánticos mínimos, los pares AA de cada tema, la tipografía en la escala y el espaciado en múltiplos de la base, e imprime el contraste de cada par en cada tema (una línea por par y tema). `tokens --json` da la validación, los pares y la lista plana; `listar tokens [--tema claro|oscuro]`, la lista plana `ruta=valor` ya resuelta, para no leer los JSON.
4. **Traduce** a cada stack del brief:

   ```bash
   cd <raíz> && python3 -I <skill>/scripts/diseno.py tokens --traducir css
   ```

   | Stack | Archivo en `tokens/generated/` |
   | --- | --- |
   | Web | `tokens.css` |
   | Compose | `DesignTokens.kt` |
   | SwiftUI | `DesignTokens.swift` |
   | Flutter | `design_tokens.dart` |

   Cada uno trae claro y oscuro. Lo generado nunca se edita: se cambia el token y se vuelve a traducir.

   **Compose:** `DesignTokens.kt` va por defecto en el paquete `design.tokens`. Si el proyecto o su perfil pide otro lugar (por ejemplo, `core/designsystem` con el paquete del proyecto), tradúcelo con `--paquete <paquete>`. El script lo recuerda para las traducciones siguientes, así que nadie tiene que editar el archivo generado. El archivo sigue la convención de Kotlin (las `const val` van en SCREAMING_SNAKE_CASE). `LightColors` y `DarkColors` no son un `ColorScheme`: la integración asigna cada color a un rol de Material 3 en el tema (`lightColorScheme` y `darkColorScheme`), y `2-tokens.md` dice qué rol toma cada token. **Ningún rol queda con el valor por defecto.** Los roles del `ColorScheme` (referencia de `androidx.compose.material3.ColorScheme` en Android Developers, consultada el 2026-12-07), que la tabla nombra uno por uno y `cerrar --sesion 2` comprueba:

   - Desde material3 1.0.0: `primary`, `onPrimary`, `primaryContainer`, `onPrimaryContainer`, `inversePrimary`, `secondary`, `onSecondary`, `secondaryContainer`, `onSecondaryContainer`, `tertiary`, `onTertiary`, `tertiaryContainer`, `onTertiaryContainer`, `background`, `onBackground`, `surface`, `onSurface`, `surfaceVariant`, `onSurfaceVariant`, `surfaceTint`, `inverseSurface`, `inverseOnSurface`, `error`, `onError`, `errorContainer`, `onErrorContainer`, `outline`, `outlineVariant`, `scrim`.
   - Desde 1.2.0: `surfaceBright`, `surfaceDim`, `surfaceContainer`, `surfaceContainerHigh`, `surfaceContainerHighest`, `surfaceContainerLow`, `surfaceContainerLowest`.
   - En el constructor desde 1.4.0 (si la versión del proyecto los trae, también van en la tabla; `cerrar` no los exige): `primaryFixed`, `primaryFixedDim`, `onPrimaryFixed`, `onPrimaryFixedVariant` y los mismos de `secondary` y `tertiary`.

   Los que no tienen token se cubren con tokens nuevos en `tokens/*.tokens.json` (con sus pares AA) o, si el rol puede usar uno que ya existe, la tabla lo dice. Si no, los componentes de Material que usan esos roles (tarjetas, botones flotantes, barras de navegación, chips) se ven con la paleta de base. Las familias de CSS pasan a `FontFamily` (`serif` → `Serif`, `system-ui` → `Default`…); una fuente propia queda nombrada en un comentario y se carga como recurso en la tipografía del tema. **Una sola fuente de verdad:** la integración conecta también la tipografía, el espaciado y las formas que el proyecto ya tenga (por ejemplo, `Type.kt`, `Spacing.kt` y `Shape.kt`) con `DesignTokens`, o `2-tokens.md` explica por qué no.

   **Stacks sin traducción automática:** React Native, Android con Views (XML) y UIKit se detectan, pero no tienen traducción; `proyecto.md` lo dice. Los tokens se integran a mano siguiendo `2-tokens.md`, que explica la correspondencia de cada token con el mecanismo del stack (por ejemplo, los recursos de color y de dimensión de Android con sus variantes para el modo oscuro).
5. **`2-tokens.md`** ([plantilla](../assets/plantillas/2-tokens.md)): las decisiones que no se ven en el JSON (por qué esa escala, qué cambia en el oscuro, los pares extra) y **cómo se integra en el stack**: dónde va el archivo generado, cómo elige el tema la app (el del sistema, sin ajuste propio en iOS según las HIG) y qué parte del código existente reemplaza. La técnica sale del `AGENTS.md` del proyecto y de su perfil `hb-stack-*`; sin perfil, del stack real (por ejemplo, el tema de Material 3 en Compose o las variables CSS con `prefers-color-scheme` en la web).
6. **Cierra:**

   ```bash
   cd <raíz> && python3 -I <skill>/scripts/diseno.py cerrar --sesion 2
   ```

   Exige tokens sin errores, la traducción de cada stack del brief, `2-tokens.md` completo (con Compose, nombrando cada rol del `ColorScheme`) y al menos una fuente de la sesión (`fuente --sesion 2`: el estándar que citas o la lectura del código) o una `S-…` ya registrada citada en `2-tokens.md`. Al cerrar, crea la **tarea de integrar los tokens** (`T-…`, si no existe): copiar lo generado al proyecto y conectar el tema. Esa tarea la hace hb-implement en la sesión 4. Después, el revisor.
