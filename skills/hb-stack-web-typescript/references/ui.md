# UI y accesibilidad

## Design system (obligatorio)

Los tokens viven en `shared/design-system/` junto con los componentes reutilizables. En un componente **nunca** se escribe un color (`#1a73e8`, `rgb(…)`), un tamaño en `px` o `rem` suelto, una sombra ni una familia tipográfica: se usa un token.

### Tokens en tres niveles

Para un proyecto nuevo, o cuando se decide en `## Modernización`. Un proyecto con un set plano de tokens sigue con el suyo: lo nuevo usa esos tokens y no se agregan niveles por una tarea.

| Nivel | Ejemplo | Quién lo usa |
| --- | --- | --- |
| Primitivo: la paleta y las escalas | `--blue-600`, `--space-4`, `--radius-2` | Solo los tokens semánticos |
| Semántico: el propósito | `--color-surface`, `--color-text-muted`, `--color-danger`, `--space-inline-md` | Los componentes |
| De componente (opcional) | `--button-primary-bg` | Ese componente, cuando necesita variar sin tocar el semántico |

- **Viven como propiedades CSS** (`:root { --color-surface: … }`) para que funcionen en Server Components, sin JavaScript. Con Tailwind CSS, los mismos tokens se declaran en su tema (`@theme` en la v4) y las clases usan solo esos valores; con CSS Modules, las reglas usan `var(--…)`.
- **Una sola fuente.** Si el equipo de diseño exporta tokens, el formato estándar es el Design Tokens Format Module del W3C Community Group (versión estable 2025.10: archivos `.tokens` o `.tokens.json`, cada token con `$value` y, si no lo hereda, `$type`). Se generan las propiedades CSS desde ese archivo; nadie las edita a mano.
- **Escala de espaciado de 4 px** (`--space-1` = 0.25rem) y tipografía en `rem`, para que respete el tamaño de fuente que el usuario eligió.

### Tema

- Claro y oscuro con los mismos tokens semánticos: el oscuro solo cambia los valores (`[data-theme='dark']` o `@media (prefers-color-scheme: dark)`). Ningún componente pregunta por el tema.
- Si el proyecto tiene tema oscuro, toda pantalla funciona en los dos y cada par de colores texto/fondo cumple el contraste en ambos. Un proyecto sin tema oscuro no lo agrega por una tarea: se decide en `## Modernización`.
- Si el tema se elige por usuario, se aplica antes del primer pintado (una clase en `<html>` desde el servidor o una cookie), sin parpadeo.

## Componentes

- **Primero HTML semántico:** `<button>` para acciones, `<a href>` para navegar, `<form>` con `<label>`, encabezados en orden, `<nav>`, `<main>`, listas y tablas de verdad. Un `<div onClick>` es un hallazgo.
- **Server Component por defecto**; un componente pasa al cliente solo para la interacción, y como hoja ([rendering.md](rendering.md)).
- Props tipadas y pequeñas; `className` opcional se combina con las clases del componente; nada de pasar estilos en línea salvo valores dinámicos que se expresan como variables CSS (`style={{ '--progress': value }}`).
- Componentes en `shared/design-system/` cuando 2 o más dominios los usan; antes, en el `ui/` de su dominio.
- **Textos de la UI:** si el proyecto traduce, en el catálogo de mensajes de su librería de i18n, nunca concatenados (los idiomas ordenan distinto); si no, en el componente. Fechas, números y monedas con `Intl` y la configuración regional del usuario.
- **Estados de cada vista:** carga (esqueleto del mismo tamaño), contenido, vacío (con la acción siguiente), error (con reintento) y sin permiso. Un estado que falta es un hallazgo de review.

## Formularios

- Cada campo con su `<label>` asociado; las instrucciones y el error con `aria-describedby`; el campo inválido con `aria-invalid="true"`. Un grupo de radios o casillas va en un `<fieldset>` con su `<legend>`; como su rol es `group`, que no admite `aria-invalid`, el error se asocia al `fieldset` con `aria-describedby`.
- Validación en el servidor siempre (es la que cuenta) y en el cliente solo como ayuda. Los errores se muestran junto al campo y en un resumen al inicio con enlaces a cada campo, y el foco va al resumen tras un envío fallido.
- `autocomplete` con el valor que corresponde (`email`, `current-password`, `one-time-code`); `type` e `inputmode` correctos para el teclado móvil.
- No se pide dos veces un dato que ya se dio en el mismo proceso (3.3.7). El login permite pegar y usar el gestor de contraseñas, sin pruebas cognitivas (3.3.8).
- El botón de enviar se deshabilita mientras se envía y el resultado se anuncia (una región `aria-live` o el foco en el mensaje).

## Accesibilidad: WCAG 2.2 AA

WCAG 2.2 es Recomendación del W3C desde el 12 de diciembre de 2024; su nivel AA es el mínimo. WCAG 3 sigue en borrador: no se usa como requisito.

| Regla | Criterio |
| --- | --- |
| Contraste de texto 4.5:1; texto grande (18 pt, o 14 pt en negrita) 3:1 | 1.4.3 |
| Contraste 3:1 de bordes de campos, íconos con significado y estados de foco | 1.4.11 |
| El significado no depende solo del color: ícono o texto además | 1.4.1 |
| Todo funciona con teclado, en un orden lógico, sin trampas de foco | 2.1.1, 2.1.2, 2.4.3 |
| Foco siempre visible y **no tapado** por cabeceras fijas, banners de cookies ni barras | 2.4.7, 2.4.11 |
| Objetivos táctiles de al menos **24 × 24 px CSS** (o con espacio equivalente alrededor) | 2.5.8 |
| Lo que se arrastra también se hace con un clic o toque | 2.5.7 |
| La ayuda (contacto, chat) en el mismo lugar en todas las páginas | 3.2.6 |
| Imágenes con `alt` útil; `alt=""` en las decorativas | 1.1.1 |
| Un `<h1>` por página y encabezados sin saltos; `<title>` único por página; `lang` en `<html>` | 1.3.1, 2.4.2, 3.1.1 |
| La página se usa con zoom al 200% y con 320 px CSS de ancho sin scroll horizontal | 1.4.4, 1.4.10 |
| Nombre, rol y estado accesibles en los controles propios (ARIA solo cuando el HTML no alcanza) | 4.1.2 |
| Mensajes de estado anunciados sin mover el foco (`role="status"`, `aria-live`) | 4.1.3 |

- **Movimiento:** las animaciones respetan `prefers-reduced-motion`; nada parpadea más de tres veces por segundo.
- **Navegación entre páginas:** al cambiar de ruta en el cliente, el foco y el anuncio llegan al contenido nuevo (el framework lo hace con su enrutador; no lo rompas con un foco manual); un enlace "Saltar al contenido" al inicio.
- **Diálogos:** `<dialog>` nativo o un componente que atrape el foco, se cierre con Escape y devuelva el foco a quien lo abrió.
- **Confirmaciones:** el texto dice qué se va a hacer y el botón lo nombra ("Liberar la parcela A-3"), no solo un color. Si la acción debe funcionar sin JavaScript, la confirmación es un paso propio (una ruta con su formulario); un diálogo o una confirmación en línea en el cliente es una mejora sobre ese paso. Si el proyecto acepta que esa acción pida JavaScript, se anota en la entrega.
- **Se comprueba** con axe en los tests e2e de cada página ([testing.md](testing.md)) y a mano con teclado y un lector de pantalla en los flujos principales: la herramienta automática encuentra una parte de los problemas, no todos.
