# Brief (sesión 0)

**Jefe de producto** (con el criterio de un diseñador líder), en el modelo alto. La sesión 0 deja todo lo que las demás necesitan: qué se diseña, para quién, con qué tono, en qué plataformas y con qué límites. Es la única que pregunta.

## 1 · Detectar

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py detectar --proyecto <raíz>
```

`detectar` lee el proyecto **sin modificarlo** y escribe `proyecto.md`:

- **Stack:** web (con su framework), Compose, SwiftUI, Flutter o varios. Define a qué se traducen los tokens.
- **Perfil y `AGENTS.md`:** el perfil `hb-stack-*` que nombra el proyecto (cómo se aplica el diseño en ese stack) y la sección `## Diseño`, con su línea `Carpeta:`. Sin perfil, manda el stack real.
- **Pantallas o rutas que existen:** la base para el brief de un proyecto que ya tiene UI.
- **Herramientas:** el navegador (Chrome, Chromium o Edge), `lighthouse` y `node`/`npx`, con lo que falta y **qué se pierde sin cada una** ([auditoria.md](auditoria.md#herramientas)). `lighthouse=si` solo si se puede medir el rendimiento con Lighthouse; si la herramienta de Lighthouse disponible no da las métricas de rendimiento, la auditoría mide con una traza del navegador (`--origen traza`). La skill no instala nada: si el dueño quiere la herramienta, la instala él.

Si existe una carpeta de `hb-product` con su PRD, el producto, el público y las pantallas salen de ahí: regístralo como fuente (`fuente --tipo referencia`) y no lo vuelvas a preguntar.

## 2 · Preguntar, en una sola tanda

Sin repetir lo que el pedido, la detección o el PRD ya dicen:

| Pregunta | Para qué sirve | Opción de `brief` |
| --- | --- | --- |
| Qué es el producto | El contexto de cada decisión | `--producto` |
| Quién lo usa | Legibilidad, densidad y tono | `--publico` |
| El tono: tres adjetivos y lo que no debe parecer | La dirección visual (D3) | `--tono` |
| Referencias que le gustan | Principios que se extraen, nunca para copiar | `--referencias` |
| Plataformas | Objetivos táctiles, breakpoints y guías | `--plataformas` |
| Pantallas a diseñar | Una especificación y una tarea por pantalla | `--pantallas a,b` |
| Restricciones: colores o logotipo que ya existen, tipografías con licencia, lo que no se cambia | Lo que las direcciones respetan | `--restricciones` |
| Presupuesto de rendimiento | A6 de la puerta 2 | `--presupuesto "lcp=2.5,inp=200,cls=0.1"` |
| Nivel de accesibilidad | AA como mínimo; con AAA, el texto pide 7:1 en la auditoría | `--accesibilidad AA|AAA` |
| Stacks a los que se traducen los tokens | `tokens --traducir` | `--traducir css,compose` |
| Herramientas que sí tiene | Lo que la auditoría puede medir | `--herramientas "navegador=si,lighthouse=no"` |
| El modo | Quién decide las puertas | `--modo guiado|autonomo` |
| Si las tareas se aplican con hb-implement o solo se proponen | La sesión 4 | `--aplicar no|tareas` |
| Si la carpeta del diseño se versiona (solo dentro de un repo git) | Con `no`, el script deja `<carpeta>/.gitignore` con `*` y nunca toca el del proyecto; con `si`, quita solo el que dejó él | `--versionar si|no` |

Una referencia es una app o un sitio que al dueño le gusta: se anota **qué** le gusta («la tipografía grande en los títulos», «pocos colores»), y la sesión 1 lo vuelve un principio con palabras y valores propios. Nunca se pide «que se parezca a» una marca.

## 3 · Registrar

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py brief --producto "<qué es>" --publico "<quién lo usa>" --tono "<tres adjetivos; no debe parecer …>" --referencias "<qué le gusta y de dónde, o ninguna>" --plataformas "<web, android, ios>" --pantallas inicio,detalle,carrito --restricciones "<… o ninguna>" --presupuesto "lcp=2.5,inp=200,cls=0.1" --accesibilidad AA --modo guiado --aplicar no --versionar no --herramientas "navegador=si,lighthouse=si" --traducir css
```

- Corregir un campo después de la sesión 0: `brief --<campo> "…" --motivo "<por qué>"`. Queda registrado y el juez lo ve.
- Los modelos se cambian con `brief --modelos "alto=…,intermedio=…,economico=…"` ([orquestacion.md](orquestacion.md#roles-y-modelos)).
- Si el dueño quiere otra carpeta, escribe en `AGENTS.md` una sección `## Diseño` con la línea `Carpeta: <ruta>` antes de registrar. Tiene que ser una carpeta propia: no la del proyecto (`Carpeta: .`) ni una que lo contiene, y vacía o ya de hb-design (con `diseno.json`); si no, `detectar` falla sin escribir nada.

## 4 · Cerrar

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py cerrar --sesion 0
```

`cerrar` exige el producto, el público, el tono, las plataformas, las pantallas y el modo (en el modo autónomo, completados por los supuestos), y que `detectar` se haya corrido. En el modo guiado, pega la salida: es la sesión 1.

## Modo autónomo: los supuestos

En el modo autónomo nada se pregunta. La sesión 0 registra lo que dice el pedido con `brief` y completa el resto con `brief --modo autonomo --supuestos`. Cada valor queda en «Supuestos sin confirmar» de `proyecto.md`, para que el dueño lo confirme al final:

| Campo | Supuesto |
| --- | --- |
| Producto y público | Lo que dicen el PRD de hb-product, el `AGENTS.md` o el README del proyecto; si no dicen nada, «sin definir» y la dirección se mantiene neutra |
| Tono | «Claro, confiable y sobrio; no debe parecer recargado ni genérico». Si el pedido trae un tono con menos de tres adjetivos o sin lo que no debe parecer, se completa con los de por defecto y el resultado queda como supuesto |
| Referencias | Ninguna |
| Plataformas | Las detectadas; sin ninguna, web |
| Pantallas | Las que existen en el proyecto (las primeras, si son muchas; las demás quedan en `proyecto.md`); sin ninguna, la de inicio |
| Restricciones | Ninguna declarada; si el código ya usa colores fijos, los más frecuentes (hex opacos, sin los íconos del lanzador) se respetan o se justifica el cambio |
| Presupuesto | Core Web Vitals «bueno»: `lcp=2.5,inp=200,cls=0.1`; en una app nativa (sin web), `no aplica` |
| Accesibilidad | AA |
| Traducción | La de cada stack detectado: web → `css`, Compose → `compose`, SwiftUI → `swiftui`, Flutter → `flutter` (en Compose Multiplatform, la app de iOS que solo aloja la UI de Compose es un contenedor, no otro stack); si ninguno tiene traducción, la de cada plataforma (web → `css`, android → `compose`, ios → `swiftui`) y, sin nada, `css` |
| Herramientas | Las que detectó `detectar` para las plataformas de la app (web: `navegador` y `lighthouse`, y `npx` solo no cuenta como `lighthouse`; Android o iOS: `emulador`), y por eso `--supuestos` pide correr `detectar` antes. Si el agente sabe que tiene un navegador propio (por ejemplo, un servidor MCP de navegador), lo dice con `--herramientas navegador=si`, que manda; lo que no diga sale de la detección |
| Aplicar las tareas | No: hb-design propone y deja las tareas; aplicarlas lo autoriza el dueño (`brief --aplicar tareas`) o su pedido |
| Versionar la carpeta | No: el registro y las capturas son material de trabajo (`brief --versionar si` lo cambia) |

Si las pantallas del brief no coinciden con las que existen, `proyecto.md` dice, para cada una, cuál detectada le corresponde (por nombre) o «sin correspondencia».

Nadie se detiene después: lo que falta queda como supuesto o, en la auditoría, como herramienta ausente, y sin dato nunca cuenta en contra.
