---
name: hb-design
description: 'Da identidad visual y un sistema de diseño a una app (Android, iOS, web o multiplataforma, nueva o con UI) y audita lo implementado, con un equipo: arma el brief, extrae principios de fuentes oficiales sin copiar ninguna marca, propone 2 o 3 direcciones visuales comparables, escribe los tokens en formato DTCG con tema claro y oscuro y su traducción al stack, especifica componentes y pantallas celular primero, deja las tareas para hb-implement y audita el resultado (contraste WCAG 2.2 AA medido, heurísticas de Nielsen, estados, consistencia con los tokens y Core Web Vitals). Un revisor revisa cada sesión y un juez califica cada puerta; puede correr de forma autónoma. Úsala cuando el usuario quiera diseñar o auditar la UI ("diseña la app", "dale identidad visual", "crea el sistema de diseño", "define los tokens", "audita el diseño", "revisa la accesibilidad de la UI", "sigue hb-design con estado.md", "/hb-design").'
license: MIT
compatibility: "Requiere un agente con búsqueda y lectura web, y Python 3.8+ (solo librería estándar). Opcional: herramientas de navegador (por ejemplo, Chrome DevTools) y Lighthouse para las capturas y las medidas, y hb-implement para aplicar las tareas. No instala nada; por sí sola no modifica el código de la app."
metadata:
  author: hacybeyker
  version: "0.1.0"
  category: flow
---

# hb-design

Lleva una app del brief a un **sistema de diseño aplicado y auditado**: la dirección visual, los tokens (color, tipografía, espaciado, bordes y movimiento, en claro y oscuro), los componentes con sus estados, las pantallas celular primero, las tareas para aplicarlo y la auditoría de lo implementado. Lo hace un **equipo de roles** (jefe de producto, director de arte, diseñador de sistemas, diseñador de producto, líder técnico y auditor de UX y accesibilidad), con un **revisor** que revisa las sesiones de tokens y de componentes y un **juez** que califica cada puerta ([orquestacion.md](references/orquestacion.md)).

- **Cualquier proyecto y cualquier stack:** web (con cualquier framework), Compose, SwiftUI, Flutter o varios a la vez, nuevo o con UI de hace años. La técnica de cada plataforma sale del `AGENTS.md` del proyecto y de su perfil `hb-stack-*` si existe; sin perfil, del stack real que detecta `detectar`.
- **Principios sí, marcas nunca.** Las direcciones se apoyan en principios extraídos de fuentes oficiales (Material Design 3, Apple HIG, Carbon, Primer y otras: [fuentes.md](references/fuentes.md)), reescritos con palabras y valores propios. Nunca se copia una identidad, un logotipo ni el diseño propio de nadie.
- **Accesible desde el inicio.** Cada par de colores pasa el contraste AA de WCAG 2.2 en claro y en oscuro, los objetivos táctiles respetan el mínimo de cada plataforma y el movimiento tiene su versión reducida ([estandares.md](references/estandares.md)).
- **No es** `hb-implement` (escribe el código), ni `hb-product` (decide qué construir). Cuando hay que cambiar código, deja la tarea en `tareas.md`: **hb-design nunca modifica la app por sí sola.** Con `brief --aplicar tareas`, el orquestador manda cada tarea a `hb-implement` (sin commit) y la verifica ([aplicacion.md](references/aplicacion.md)).

## Lo que cuesta son los tokens

Cada sesión vive en **su propio chat** (o subagente) y pasa el trabajo por `estado.md`. Lo determinista lo hace `scripts/diseno.py`: el contraste, las escalas, la validación de las direcciones y de los tokens, el tablero, la traducción al stack, el escaneo del código, las tareas, el paso siguiente y el reporte. Cada rol corre en el modelo de su nivel: el revisor en uno intermedio, el juez en uno alto y el orquestador en uno económico.

## Reglas

1. **Fuentes oficiales con fecha.** Cada estándar, guía o principio que se cita va registrado con `fuente` y su fecha (`--fecha`) o su vigencia (`--vigencia "vigente al AAAA-MM-DD"`). Los hechos ya verificados están en [estandares.md](references/estandares.md) con su URL; verifícalos antes de citarlos y registra tu lectura.
2. **Nada inventado sobre el proyecto.** Lo que se dice de la app (su stack, sus pantallas, sus colores actuales) sale de `proyecto.md` o de una lectura registrada (`fuente --tipo codigo --archivo <ruta relativa>`). Si algo no se detecta, se lee y se registra; nunca se supone.
3. **Principios sí, copiar marcas nunca.** De cada fuente se extrae un criterio (de accesibilidad, jerarquía, espaciado, estados o estructura de tokens) y se reescribe con valores propios. Nunca se copia una identidad visual, un logotipo, una tipografía propia, ilustraciones, íconos ni el diseño propio de componentes o pantallas, y ningún entregable lleva nombres de marca: las fuentes se nombran solo en el registro. Los nombres técnicos de plataformas, APIs y estándares (Android, Material 3, `ColorScheme`, HIG, WCAG) sí van: no copian ninguna identidad.
4. **Los números los calcula `diseno.py`:** contrastes, escalas, pares AA, validación DTCG, traducción y escaneo. Tú interpretas: nunca editas a mano ni lees `diseno.json` (para leer, `listar`), y nunca editas `estado.md`, `proyecto.md`, `tareas.md`, `directions/tablero.html`, `tokens/generated/` ni `reporte.html`. Los `tokens/*.tokens.json`, en cambio, son entregables de la sesión 2 y se editan a mano. Lo registrado se corrige con su comando (`tarea --id`, `hallazgo --id`). En la 4 y la 5 nadie edita la carpeta del diseño (salvo `audit/`) ni corre `reabrir`: lo que exige cambiar tokens, componentes o pantallas se registra con `hallazgo --sesion-afectada 2|3` y decide el juez (reciclar). `reabrir` queda para el dueño o para un revisor que descubre un error en una sesión ya aprobada.
5. **Autor, revisor y juez nunca son el mismo chat.** El revisor y el juez leen los entregables y el registro, no el chat del autor, y no corrigen nada por su cuenta ([revision.md](references/revision.md)).
6. **La decisión de cada puerta:** en el **modo guiado** la toma el dueño en su terminal con el juicio delante (`decidir --puerta <n> --juez`, o contra el juez con `--motivo`). En el **modo autónomo** `decidir` solo acepta `--juez`, y lo corre el orquestador. Ningún autor ni revisor corre `decidir`. Elegir una dirección exige que pase sus pares AA, también contra el juez.
7. **Todas las preguntas al inicio.** La sesión 0 hace todas las preguntas en una sola tanda. En el modo autónomo no pregunta nada: `brief --modo autonomo --supuestos` completa lo que falta y lo deja en «Supuestos sin confirmar» de `proyecto.md`, y nadie se detiene después.
8. **No instala nada.** `detectar` busca el navegador, `lighthouse` y `node`/`npx`, y dice cuál falta y qué se pierde sin él. Lo que falta no detiene nada: se registra con `auditar --sin-herramienta` y **sin dato nunca cuenta en contra**.
9. **hb-design no modifica la app.** Lo que hay que cambiar en el código queda como tarea `T-…` para `hb-implement`; solo con `--aplicar tareas` el orquestador se la manda y `tarea --hecha` la verifica con el escaneo.
10. **Celular primero.** Cada pantalla se especifica primero en el celular y después en tablet y escritorio; cada componente, con sus estados (vacío, cargando, error y deshabilitado).
11. **Una sesión por chat, y al terminar te detienes**, con el traspaso en `estado.md`. La excepción es el modo orquestado.
12. **Salidas acotadas.** Cada fuente se resume en 3 líneas como máximo; no vuelques páginas completas. No leas `diseno.py`: usa `--help` y lo que imprime.
13. **Siguiente paso siempre explícito.** En un chat, tu último paso es `diseno.py siguiente`: pega su salida tal cual, como último bloque de tu respuesta y en un bloque de código. Cuando no queda nada, dilo con su texto («No queda ningún paso: el diseño está aplicado y auditado…»). Como subagente, devuelve un resumen corto: el paso lo pide el orquestador.
14. **Comandos para el usuario:** uno por paso, en un bloque de código y empezando con `cd <ruta absoluta> && ...`. Los que imprime `diseno.py` ya vienen así.
15. **Primera línea de tu respuesta** (no del entregable) en cada sesión: `Sesión <n> · <nombre> · <rol> (<motivo>)`, por ejemplo `Sesión 2 · Tokens · Diseñador de sistemas (Siguiente paso de estado.md)`.
16. **Español neutro** (tú, no vos) en lo que escribas para el dueño; los textos de la interfaz, en el idioma de la app.
17. **Git:** no hagas commit ni push salvo que el usuario lo pida. Si la carpeta del diseño queda dentro de un repo, la sesión 0 pregunta si se versiona (`brief --versionar si|no`; en el modo autónomo, `no`).

## Sesiones

El rol de cada sesión y su modelo los da `siguiente`. Pasan por el revisor la 2 y la 3; la 1 y la 5 terminan en una puerta y las califica el juez; la 4 la verifica `tarea --hecha`.

| Sesión | Rol | Lee | Hace | Entregable | Después |
| --- | --- | --- | --- | --- | --- |
| 0 · Brief | Jefe de producto (y diseñador líder) | Esta página y [brief.md](references/brief.md) | `detectar`, todas las preguntas en una tanda y `brief` | `proyecto.md`, `estado.md` | 1 |
| 1 · Dirección visual | Director de arte | [direccion.md](references/direccion.md) y [fuentes.md](references/fuentes.md) | Principios de las fuentes y 2 o 3 direcciones distintas, cada una completa y con sus pares AA | `directions/*.json`, `1-direcciones.md`, `tablero.html` | **Puerta 1** |
| 2 · Tokens | Diseñador de sistemas | [tokens.md](references/tokens.md) | Los tokens DTCG de la dirección elegida, en claro y oscuro, y su traducción al stack | `tokens/`, `2-tokens.md` | Revisor y 3 |
| 3 · Componentes y pantallas | Diseñador de producto | [componentes.md](references/componentes.md) | Un archivo por componente (con sus estados) y por pantalla (celular primero), y las tareas | `components/`, `screens/`, `tareas.md` | Revisor y 4 |
| 4 · Aplicación | Líder técnico con hb-implement | [aplicacion.md](references/aplicacion.md) | Cada tarea con hb-implement (una por subagente) o, sin `--aplicar tareas`, el dueño | El código del proyecto (sin commit) | 5 |
| 5 · Auditoría | Auditor de UX y accesibilidad | [auditoria.md](references/auditoria.md) | Capturas, contraste medido, heurísticas, hallazgos, rendimiento y escaneo del código; sus tareas se aplican al cerrar y la 5 vuelve una vez a reverificar | `audit/5-auditoria.md`, `audit/screenshots/` | **Puerta 2** |

Cada sesión se cierra con `diseno.py cerrar --sesion <n>`, que comprueba el entregable (la 4 no: se cumple cuando no queda ninguna tarea por aplicar, y `cerrar --sesion 4` lo explica): la 1 no cierra sin 2 o 3 direcciones válidas y una fuente de principios; la 2, con tokens inválidos, sin la traducción de cada stack del brief o sin fuente; la 3, con un componente sin sus estados, una pantalla sin tarea o sin fuente; la 5, sin las 10 heurísticas o sin las capturas de cada pantalla (o la herramienta registrada como ausente). Al abrirse cada sesión, el script deja sus entregables con la plantilla (mientras la 3 está abierta, también un archivo por cada `componente: <slug>` que cita una pantalla; al cerrar la 3 se borran las plantillas intactas que ya nadie cita): se leen y se completan, y no puede quedar ninguna marca `<por completar: …>`.

### Qué te toca

- **Con un `estado.md`** ("sigue hb-design con …/estado.md"): corre primero `diseno.py siguiente --carpeta <carpeta>` y haz el paso que te da, con su rol.
- **Como revisor** ("revisa la sesión 2 de …"): sigue [revision.md](references/revision.md) · Revisor y registra con `revision`.
- **Como juez** ("juzga la puerta 1 de …"): sigue [revision.md](references/revision.md) · Juez, empieza con `listar juez --puerta <n>` y registra con `juicio`.
- **En modo orquestado o autónomo:** eres el orquestador; sigue [orquestacion.md](references/orquestacion.md) y decide con `siguiente --json`.
- **Aplicar una tarea** ("implementa T-3 de …/tareas.md"): lo hace `hb-implement`; al terminar, `tarea --hecha T-3 --nota "…"` la verifica ([aplicacion.md](references/aplicacion.md)).
- **Solo auditar un proyecto que ya tiene UI:** no se audita sin registro. Arranca igual por la sesión 0, con un brief mínimo (producto, público, plataformas y las pantallas que ya existen); la dirección puede describir la identidad actual como una de las opciones, leída del código y registrada ([prompts.md](references/prompts.md)).
- **Solo una consulta** ("¿este color pasa AA?"): `diseno.py contraste --colores "#…" "#…"` responde sin registro; para algo más, ofrece empezar por la sesión 0.

### Sesión 0 · Brief

1. `diseno.py detectar --proyecto <raíz>` y lee `proyecto.md`: el stack, el perfil `hb-stack-*`, la sección `## Diseño` de `AGENTS.md`, las pantallas o rutas que existen y las herramientas, con lo que falta y qué se pierde sin cada una.
2. Haz **todas las preguntas en una sola tanda**, sin repetir lo que el pedido o la detección ya dicen: el producto y su público; el tono (tres adjetivos y lo que no debe parecer); las referencias que le gustan (se usan como principios, nunca para copiar); las plataformas; las pantallas a diseñar; las restricciones (colores o logotipo que ya existen, tipografías con licencia, lo que no se puede cambiar); el presupuesto de rendimiento (por defecto, Core Web Vitals «bueno»); el nivel de accesibilidad (AA como mínimo); los stacks a los que se traducen los tokens; el modo (guiado o autónomo); si las tareas se aplican con hb-implement (`--aplicar tareas`) o solo se proponen; y, si la carpeta queda dentro de un repo, si se versiona (`--versionar`).
3. Regístralo con `brief` (todas las opciones en [brief.md](references/brief.md)). **En el modo autónomo** agrega `--supuestos`: lo que falte toma un valor razonable y queda en «Supuestos sin confirmar». Con `--versionar no` dentro de un repo git, el script deja `<carpeta>/.gitignore` con `*` (el `.gitignore` del proyecto no se toca).
4. `diseno.py cerrar --sesion 0`. En el modo guiado, pega la salida: es la sesión 1, con su rol y su modelo. En el modo autónomo, el orquestador pide el paso con `siguiente --json`.

## Puertas

Cuando cierra la etapa, el **juez** califica la puerta con la rúbrica común (R1 fuentes con fecha, R2 nada inventado sobre el proyecto, R3 el brief, R4 las revisiones resueltas) y la de la puerta, cada criterio con «cumple», «reservas» o «no». `juicio` comprueba que el veredicto se siga del registro.

| Puerta | Pregunta | Criterios propios | Veredictos |
| --- | --- | --- | --- |
| P1 · Dirección | ¿Cuál dirección sirve mejor al brief y por qué? | D1 cada dirección completa · D2 la elegida pasa el contraste AA en sus pares · D3 coherente con el tono, el público y las restricciones · D4 direcciones distintas entre sí · D5 principios extraídos, sin copiar ninguna marca | elegir (`--direccion <id>`) · reciclar la 1 · pausar |
| P2 · Auditoría | ¿Lo implementado cumple el sistema y la calidad pedida? | A1 contraste AA medido en claro y oscuro · A2 jerarquía y legibilidad · A3 estados implementados · A4 consistencia con los tokens · A5 sin problemas de severidad 3 o 4 abiertos · A6 presupuesto de rendimiento · A7 celular y escritorio | seguir · reciclar la 2, la 3 o la 5 · pausar |

Reciclar reabre la sesión y las que dependen de ella (reciclar la 2 reabre la 3 y la 5), y todas reciben el texto del juez. Los criterios, cuándo calificar con reservas, la decisión en cada modo y `--reabrir` están en [revision.md](references/revision.md). Cada decisión regenera `reporte.html`; al terminar una puerta, nombra su ruta.

## Archivos del diseño

La carpeta del diseño es propia: nunca la del proyecto ni una que lo contiene, y si ya tiene archivos que no son de hb-design y no tiene `diseno.json`, el script no escribe nada y pide elegir otra.

```text
design/                       por defecto en la raíz del proyecto (o la línea `Carpeta:` de `## Diseño` en AGENTS.md)
├── estado.md                 traspaso entre sesiones (lo genera diseno.py)
├── proyecto.md               detección, herramientas, brief y supuestos (lo genera diseno.py)
├── tareas.md                 tareas para hb-implement (lo genera diseno.py)
├── diseno.json               registro del script (nunca se edita a mano)
├── reporte.html              reporte en claro y oscuro (se regenera en cada decisión y con `reporte`)
├── .gitignore                solo con `--versionar no` dentro de un repo (`*`)
├── directions/
│   ├── a.json · b.json · c.json   una dirección por archivo
│   ├── 1-direcciones.md      el porqué de cada una y los principios extraídos (con sus fuentes S-…)
│   └── tablero.html          tablero comparable (lo genera `tablero`)
├── tokens/
│   ├── base.tokens.json      primitivos y tokens sin tema (DTCG)
│   ├── light.tokens.json     tema claro (mismos nombres que el oscuro)
│   ├── dark.tokens.json      tema oscuro
│   ├── design.resolver.json  los temas, con el módulo Resolver de DTCG
│   ├── 2-tokens.md           decisiones y la traducción al stack
│   └── generated/            traducción al stack (la genera `tokens --traducir`)
├── components/<nombre>.md    un componente por archivo, con sus estados
├── screens/<nombre>.md       una pantalla por archivo, celular primero
└── audit/
    ├── 5-auditoria.md        la auditoría escrita
    └── screenshots/          capturas (celular y escritorio, claro y oscuro)
```

`--carpeta` manda sobre todo. La sección `## Diseño` de `AGENTS.md`, con la línea `Carpeta: <ruta>` (relativa a la raíz o absoluta), la escribes tú si el dueño quiere otra carpeta.

## Herramientas

`python3 -I <carpeta-de-la-skill>/scripts/diseno.py <comando> [--proyecto <raíz>] [--carpeta <carpeta>]`, cada uno con `--help`. Los comandos que registran imprimen una línea; los que mueven el flujo (`cerrar`, `revision`, `juicio`, `decidir`, `reabrir`, `tarea --hecha|--no-aplicada`), en el modo guiado, terminan con el paso siguiente.

| Comando | Qué hace |
| --- | --- |
| `detectar` | Lee el proyecto sin modificarlo y escribe `proyecto.md`: stack, perfil, `## Diseño`, pantallas y herramientas (con lo que falta y qué se pierde) |
| `brief` | El brief del dueño (y `--supuestos` en el modo autónomo), el modo, `--aplicar`, `--versionar` y los modelos |
| `fuente` | Registra una fuente `S-…` (`oficial`, `principios`, `referencia` o `codigo`), con su fecha o su vigencia, o la corrige (`--id`) |
| `contraste` · `escala` | La relación de contraste WCAG de dos colores y si pasa 4.5 y 3 · la escala tipográfica modular o la de espaciado |
| `direcciones` · `tablero` | Valida `directions/*.json` (campos, colores y pares AA: un resumen por dirección y tema con los pares que no pasan; `--detalle` los muestra todos, `--json`) · escribe `directions/tablero.html` |
| `tokens` | Valida los tokens e imprime un resumen por tema con los pares que no pasan (`--detalle`, todos; `--json`; `--semilla [--unidad px|rem]` los parte de la dirección elegida, `--par` suma o reemplaza un par de contraste y `--quitar-par` lo quita, `--traducir css|compose|swiftui|flutter` escribe `tokens/generated/`, con `--paquete` para el paquete de Kotlin) |
| `tarea` | Una tarea `T-…` para hb-implement (o `--duenio`, que no se manda ni bloquea), su corrección (`--id`), la marca hecha y revisada con el escaneo (`--hecha`) o no aplicada (`--no-aplicada`) |
| `auditar` | Registra una captura, un contraste medido, una medida de rendimiento o una herramienta ausente; `--codigo` escanea los colores fijos (solo lectura) |
| `heuristica` · `hallazgo` | El estado de cada heurística de Nielsen (`cumple`, `problemas` o `no-aplica` con su nota) · un hallazgo `A-…` con su severidad y su corrección (`--sesion-afectada 2|3` si cambia la especificación), su resolución o `--para-duenio` |
| `cerrar` · `revision` · `reabrir` | Cierra una sesión · el revisor la aprueba o la devuelve · reabre una sesión aprobada por un error descubierto después |
| `juicio` · `decidir` | El juicio de la puerta · la decisión (el dueño, o `--juez` en el modo autónomo; `--reabrir` la deshace) |
| `listar` | Lo registrado, sin cambiar nada: `fuentes` (con `--ids`, `--tipo` o `--sesion`), `tareas`, `hallazgos`, `revisiones` (también las de antes de un reciclaje), `decisiones` (cada puerta con el texto del juez), `supuestos`, `auditoria`, `tokens` (la lista plana `ruta=valor`, con `--tema`) y, para el juez, `juez --puerta <n>` (un resumen; `--detalle`, completo); `--json` en todos |
| `supuesto` | Un supuesto que una sesión tuvo que hacer sin preguntar, después del brief (`--clave`, `--valor`, `--motivo`): queda sin confirmar en `proyecto.md` y lo ve el juez |
| `siguiente` · `estado` · `reporte` | El paso siguiente (`--json` para el orquestador) · el resumen · `reporte.html` |

Otras skills, por intención y sin depender de sus archivos: `hb-implement` (hace las tareas de `tareas.md`, citando su ID), el perfil `hb-stack-*` del proyecto (cómo se aplica el diseño en ese stack), `hb-product` (si existe su carpeta, el PRD da el producto, el público y las pantallas del brief), `hb-launch` (las capturas de la ficha salen de las pantallas ya auditadas) y `hb-performance` (el rendimiento de una app Android, más allá del presupuesto de la auditoría).

## Checklist

- [ ] Primera línea con la sesión, el rol y el motivo; una sesión por chat; en un chat, la última salida es la de `diseno.py siguiente`, en un bloque de código (como subagente, un resumen corto).
- [ ] Todas las preguntas en la sesión 0, en una sola tanda; en el modo autónomo, ninguna parada después y los supuestos listados.
- [ ] Cada estándar y principio con su fuente y su fecha; nada afirmado sobre el proyecto sin la detección o una lectura registrada.
- [ ] Ninguna marca copiada: ni identidad, ni logotipo, ni tipografía propia, ni diseño propio, ni nombres de marca en los entregables.
- [ ] 2 o 3 direcciones distintas y completas; la elegida, con sus pares AA en claro y oscuro.
- [ ] Tokens DTCG válidos, con los mismos nombres en claro y oscuro y la traducción de cada stack del brief.
- [ ] Cada componente con sus estados y su accesibilidad; cada pantalla celular primero, con sus tareas.
- [ ] Las tareas en `tareas.md`; el código lo cambia solo hb-implement y solo con `--aplicar tareas` (o el dueño), y `tarea --hecha` lo verifica.
- [ ] La auditoría con capturas a 375 y 1280 px en claro y oscuro (en una app nativa, celular y ventana grande en dp; o la herramienta ausente), contraste medido, las 10 heurísticas, los hallazgos con severidad y el escaneo del código.
- [ ] Ningún `.json` del registro ni archivo generado editado a mano; sin commit ni push no pedidos.
