# Componentes y pantallas (sesión 3)

**Diseñador de producto**, en el modelo alto. Especifica cada componente con sus estados y cada pantalla del brief, **celular primero**, con los tokens de la sesión 2, y deja las tareas para hb-implement. Pasa por el revisor.

Lee el brief (`proyecto.md`), `tokens/2-tokens.md` y los tokens. Si el proyecto ya tiene UI, lee las pantallas que existen y registra lo que afirmes de ellas (`fuente --tipo codigo --archivo <ruta relativa>`).

## Componentes

Un archivo por componente en `components/<nombre>.md` (nombre en minúsculas y con guiones: `boton-principal.md`), con la plantilla [componente.md](../assets/plantillas/componente.md). Hay un componente por **cada uno que nombran las pantallas** (`componente: <slug>`). El nombre es un slug `[a-z0-9-]+`: lo primero tras `componente:` (también entre acentos graves, `` componente: `boton-principal` ``), leído sin tildes y en minúsculas; lo que sigue se ignora, así que «componente: Botón principal» nombra `boton`. Mientras la 3 está abierta, cada comando que escribe (`diseno.py estado` basta) crea la plantilla de cada componente citado que todavía no tiene archivo, y `cerrar --sesion 3` falla si alguno sigue sin ella. Al cerrar la 3, las plantillas que siguen intactas (todas sus marcas `<por completar`) y que ya no cita ninguna pantalla se borran solas, y `cerrar` lo dice. Escribe primero las pantallas y después completa los componentes.

| Sección | Qué lleva |
| --- | --- |
| `## Uso` | Cuándo se usa y cuándo no (y qué usar en su lugar) |
| `## Anatomía` | Sus partes, de afuera hacia adentro |
| `## Tokens` | Las rutas que usa, entre acentos graves: `color.primary.default`, `space.4`, `radius.md`. Cada una existe en los tokens: `cerrar` lo comprueba |
| `## Estados` | `### Normal`, `### Foco`, `### Deshabilitado`, `### Cargando`, `### Vacío` y `### Error`, cada uno con su texto o «No aplica: <motivo>» |
| `## Accesibilidad` | El nombre accesible, el objetivo táctil, el foco visible y el movimiento reducido |

### Estados

Un estado que falta es una pantalla que se rompe en producción. Cada uno dice qué ve el usuario y qué puede hacer:

- **Vacío:** qué falta y la acción para llenarlo («Todavía no tienes pedidos» y el botón para empezar).
- **Cargando:** qué se muestra mientras tanto, sin saltos de diseño al llegar el contenido (el espacio reservado).
- **Error:** qué pasó en lenguaje claro y cómo salir (reintentar, corregir el campo); el color de error nunca es la única señal.
- **Deshabilitado:** por qué no está disponible, si no es obvio. Los componentes inactivos están exentos del contraste mínimo de WCAG, pero tienen que reconocerse como inactivos.
- **Foco:** visible en todos los temas (WCAG 2.4.7) y sin quedar tapado por contenido propio, como una barra fija (2.4.11).

«No aplica» lleva su motivo: un ícono decorativo no tiene estado de error.

### Objetivos táctiles por plataforma

| Plataforma | Mínimo | Fuente |
| --- | --- | --- |
| Web | 24×24 CSS px, con sus excepciones (espaciado, equivalente, en línea) | WCAG 2.2, criterio 2.5.8 (AA) |
| Android y Material | 48×48 dp, y 8 dp o más entre objetivos | Material Design 3 y la guía de accesibilidad de Android |
| iOS y iPadOS | 44×44 pt por defecto, 28×28 pt como mínimo | Apple HIG, Accessibility |

En una app multiplataforma, cada plataforma con el suyo. Las URL y las fechas están en [estandares.md](estandares.md).

### Movimiento

Cada animación dice su duración y su curva (tokens `motion.*`) y qué pasa con el movimiento reducido (`prefers-reduced-motion` en la web, el ajuste de reducir movimiento del sistema en las apps): por ejemplo, sin desplazamientos, solo un cambio de opacidad.

## Pantallas

Una por cada pantalla del brief en `screens/<nombre>.md`, con la plantilla [pantalla.md](../assets/plantillas/pantalla.md):

| Sección | Qué lleva |
| --- | --- |
| `## Objetivo` | Qué viene a hacer el usuario y cómo se sabe que lo logró |
| `## Celular` | De arriba abajo, con cada componente como `componente: <slug>` |
| `## Tablet y escritorio` | Qué cambia con más ancho: columnas, paneles, lo que pasa al costado |
| `## Estados` | Vacío, cargando y error de la pantalla entera |
| `## Contenido y jerarquía` | Qué se lee primero, segundo y tercero, y por qué |
| `## Criterios de aceptación` | Verificables en la auditoría: «el botón principal se ve sin desplazar a 375 px» |
| `## Tareas` | Ya viene escrita: las tareas las registra `tarea --pantalla <nombre>` y las muestra `tareas.md` (no se copian los `T-…`) |

**Celular primero:** «Celular» va antes que «Tablet y escritorio» y se diseña primero. A 320 CSS px de ancho el contenido no pide desplazamiento horizontal (WCAG 1.4.10, Reflow), salvo lo que necesita dos dimensiones (un mapa, una tabla de datos). Para los anchos mayores, los breakpoints de Material Design 3 y de las window size classes de Android (compact por debajo de 600 dp, medium hasta 840, expanded hasta 1200…) sirven de guía en cualquier plataforma ([estandares.md](estandares.md#material-design-3)).

## Tareas

Cada pantalla deja al menos una tarea para hb-implement:

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py tarea --texto "Construir la pantalla Inicio según screens/inicio.md: lista con su estado vacío, cargando y error" --pantalla inicio --archivos "<rutas que tocará, si las sabes>" --urgencia media
```

- Una tarea por cambio que hb-implement puede hacer y probar de una vez: una pantalla, un componente compartido, el reemplazo de colores fijos. `--pantalla` es opcional: un componente compartido no la lleva (queda como tarea general).
- **Sin solapes:** lo que tiene su propia tarea de componente no se reimplementa en la de una pantalla; la pantalla lo usa. Se aplican en este orden: la integración de los tokens, los componentes (sin pantalla) y las pantallas.
- **La especificación describe el diseño objetivo,** no el código actual: lo que hoy hace el código («Hoy el código…») va en el texto de la tarea.
- **Si falta un token** o la especificación necesita contradecir una decisión de `2-tokens.md` (por ejemplo, quitar un movimiento que la 2 permite), no edites `tokens/`: regístralo con `hallazgo --sesion-afectada 2` y decide el juez (la 2 lo cambia si se recicla o se reabre); nunca lo contradigas en silencio. Las notas del revisor de la 2 que piden cambiar `tokens/` o `2-tokens.md` tampoco se editan aquí: pasan al juez (R4).
- El texto nombra la especificación (`screens/…`, `components/…`) y los criterios de aceptación: hb-implement no lee este chat.
- La tarea de integrar los tokens ya la creó la sesión 2: las demás dependen de ella y lo dicen.
- Lo que solo puede dar el dueño (fotos reales, textos legales) va con `--duenio`: no se manda a hb-implement ni bloquea.
- Para corregir una: `tarea --id T-… --texto "…"`.
- Registra con `fuente --sesion 3` cada guía que citas y cada lectura del código en la que te apoyas. La `S-…` de una guía se cita en la especificación, junto a la decisión que apoya; la de una lectura del código, en el texto de la tarea, junto a «Hoy el código…» (o en la especificación solo como dato que el diseño respeta, por ejemplo «los datos llegan sin imagen, S-4»).

## Cerrar

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py cerrar --sesion 3
```

Exige un componente por cada uno nombrado en las pantallas, cada uno con los estados vacío, cargando, error y deshabilitado (o «No aplica: <motivo>») y con tokens que existen; una especificación por pantalla del brief, con «Celular» antes que «Tablet y escritorio»; al menos una tarea `T-…` por pantalla, buscada en el registro (no en el Markdown); y al menos una fuente de la sesión o una `S-…` ya registrada citada en `screens/` o `components/`. Después, el revisor.
