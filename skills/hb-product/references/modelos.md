# Modelo, esfuerzo y costo por rol

La skill no elige el modelo: lo recomienda. `producto.py siguiente` imprime en cada chat el **nombre concreto** del modelo y el esfuerzo, y, si anotaste tu herramienta, el comando que abre el chat con los dos. Para el usuario y para el chat orquestador, no para leer en cada sesión.

## Por sesión y por rol

**Las decisiones importantes van en el nivel alto:** el encargo, legal, el caso de la oportunidad, el diseño, los ingresos de la 2b, el pre-mortem, el PRD y el juez. Las líneas que buscan y registran, y el revisor, van en el intermedio.

| Sesión o rol | Modelo (nivel) | Esfuerzo | Por qué |
| --- | --- | --- | --- |
| 0 · Encargo | Opus 5.5 (alto) | alto | El jefe de producto fija el encargo y todas las preguntas van en una sola tanda |
| 1a · Competencia y mercado | Sonnet 5.5 (intermedio) | medio | Buscar, leer y registrar con el script |
| 1b · Usuarios | Sonnet 5.5 (intermedio) | medio | Ídem |
| 1c · Demanda | Sonnet 5.5 (intermedio) | medio | Ídem |
| 1d · Ingresos | Sonnet 5.5 (intermedio) | medio | Ídem |
| 1e · Legal y cumplimiento | Opus 5.5 (alto) | alto | Leer políticas y leyes en su fuente oficial, por tienda y país |
| 1h · Factibilidad | Sonnet 5.5 (intermedio) | medio | El líder técnico estima semanas y costos con fuentes |
| 1f · El caso de la oportunidad | Opus 5.5 (alto) | alto | Integra las líneas y elige las anclas del puntaje |
| 2a · Valor agregado | Opus 5.5 (alto) | alto | Diseña el recorrido, los momentos y las apuestas |
| 2b · Ingresos y posicionamiento | Opus 5.5 (alto) | alto | La mezcla de ingresos, los escenarios y el PR/FAQ |
| 2c · Revisión legal del diseño | Opus 5.5 (alto) | alto | Cada diferenciador y cada forma de ingreso frente a la ley |
| 3 · Pre-mortem | Opus 5.5 (alto) | alto | Abogado del diablo, con la corrección de cada riesgo |
| 4 · PRD | Opus 5.5 (alto) | alto | Priorización y trazabilidad |
| 4b · Documentos legales | Opus 5.5 (alto) | alto | Términos, privacidad y declaraciones, coherentes con el PRD |
| Revisor (cada sesión revisada) | Sonnet 5.5 (intermedio) | medio | Comprueba una lista fija contra el entregable y el registro |
| Juez (puertas 1, 2 y 3) | Opus 5.5 (alto) | alto | Califica la rúbrica y decide el veredicto |
| Orquestador (modo orquestado y autónomo) | Haiku 5.5 (económico) | bajo | Solo corre `producto.py`, lee su JSON y lanza subagentes; nunca decide |

Los nombres son los de fábrica (`intermedio`, `alto` y `economico`). En el modo guiado, la decisión de una puerta no usa modelo: la toma el dueño en su terminal.

## Cambiar los nombres o la herramienta

`producto.py modelos` muestra la tabla de esta idea. Con opciones, la cambia una vez y `siguiente` la usa en adelante:

```bash
cd <raíz> && python3 -I <skill>/scripts/producto.py modelos --intermedio "Sonnet 5.5" --alto "Opus 5.5" --herramienta claude --carpeta product
```

- **`--intermedio`, `--alto` y `--economico`:** el nombre del modelo de cada nivel (el económico es el del chat orquestador). Un id (sin espacios ni mayúsculas, como `claude-opus-5-5`) va tal cual al comando.
- **`--herramienta`:** con `claude` o `copilot`, cada chat de `siguiente` trae su línea `Abrir:` con el comando completo; `ninguna` la quita.
- **`--herramienta otra --comando "<cli> --model {modelo}"`:** para otra CLI. `{modelo}` se reemplaza por el nombre del nivel y, si el comando lo lleva, `{esfuerzo}` por `low`, `medium` o `high`.

| Herramienta | Comando que imprime `siguiente` | Id del modelo | Esfuerzo |
| --- | --- | --- | --- |
| Claude Code | `cd <raíz> && claude --model <id> --effort <nivel>` | "Sonnet 5.5" → `claude-sonnet-5-5` | `medio` → `medium`, `alto` → `high` |
| GitHub Copilot CLI | `cd <raíz> && copilot --model <id> --effort <nivel>` | "Sonnet 5.5" → `claude-sonnet-5.5`; otro proveedor, en minúsculas y con guiones ("GPT 5.3 Codex" → `gpt-5.3-codex`) | Igual |

Sin herramienta anotada, eliges el modelo y el esfuerzo en el selector del chat antes de escribir. Dentro de una sesión, `/model` cambia los dos en ambas CLIs.

## Subagentes del modo orquestado

En el modo orquestado y en el autónomo ([orquestacion.md](orquestacion.md)) cada autor, cada revisor y cada juez es un subagente, con el modelo de su nivel: `producto.py siguiente --json` trae, por cada paso, `rol`, `nivel`, `modelo` y `subagente` con los valores que acepta la herramienta. En Claude Code, el parámetro de modelo de un subagente es un alias de familia (`haiku`, `sonnet`, `opus` o `fable`), que toma la versión más nueva de esa familia, y el de esfuerzo, `low`, `medium` o `high`.

| Paso | Nivel | Subagente en Claude Code (por defecto) | Esfuerzo |
| --- | --- | --- | --- |
| Autores de 1a, 1b, 1c, 1d y 1h, y el revisor | `intermedio` | `sonnet` | `medium` |
| Autores de 0, 1e, 1f, 2a, 2b, 2c, 3, 4 y 4b, y el juez | `alto` | `opus` | `high` |
| El orquestador (el chat) | `economico` | — (es el chat: `claude --model claude-haiku-5-5 --effort low`) | `low` |

- **El alias sale del nombre:** "Opus 5.5" da `opus`. Si cambias un nivel con `modelos`, el subagente cambia con él. Un nombre de otro proveedor ("GPT 5.3 Codex") da `null`: el orquestador usa el equivalente de su herramienta para ese nivel.
- **Mismo ahorro que un chat por sesión:** un subagente arranca con su propio contexto (la skill, su referencia y `estado.md`), no con el del orquestador, y le devuelve un resumen de 10 líneas como máximo.

## Por qué se encarece

Cada paso del agente reenvía todo el chat. El costo de una sesión es, a grandes rasgos, **pasos × tamaño del contexto × precio del modelo**. Lo que lo dispara:

1. **Encadenar sesiones en un chat.** El contexto crece en cada paso y nunca baja. Un chat nuevo por sesión arranca con `SKILL.md`, su referencia y `estado.md`.
2. **Volcar páginas.** Una página leída entera queda en el contexto de todos los pasos siguientes. Por eso cada fuente se resume en 3 líneas, las reseñas de un CSV se leen con `resenas` (filtradas y cortas) y el agente no lee `producto.py`.
3. **El modelo alto en todo.** Las líneas que buscan y registran (1a a 1d y 1h) y el revisor son mecánicos: el intermedio alcanza.

Más roles gastan más: un revisor por sesión, un juez por puerta y las sesiones 1h, 2c y 4b. Para contenerlo, el revisor usa el intermedio y lee el entregable y el registro, no las fuentes; el juez solo actúa en las tres puertas, y `consumo` anota el gasto por rol para medirlo antes de ajustar nada.

## Medir el costo (`consumo`)

Anotar es opcional y nunca detiene nada. Queda en `producto.json`, por rol, en el resumen de `estado.md` y, desde la primera anotación, `siguiente` recuerda las sesiones cerradas que faltan.

```bash
cd <raíz> && python3 -I <skill>/scripts/producto.py consumo --sesion 1a --costo '0.40' --carpeta product
```

| Opción | Qué anota |
| --- | --- |
| `--sesion` | La sesión (`0`, `1a`… `4b`) u `orquestador`; con `--rol juez`, la puerta (`P1`, `P2` o `P3`) |
| `--rol` | `autor` (por defecto), `revisor` (solo en una sesión que pasa por el revisor) o `juez`. Cada rol de una sesión va en su fila |
| `--costo` | USD, **entre comillas simples**: entre dobles, el shell expande `$` y `"$0.40"` llega mutilado (`consumo` lo rechaza) |
| `--creditos` | AI Credits de GitHub Copilot (`/usage`); el total los suma a 0,01 USD cada uno |
| `--tokens`, `--pasos`, `--modelo` | Lo que informe la herramienta (`45k`, `1.2M`) |
| `--incluye 1a,1b,…` | En la fila del `orquestador`: las sesiones que corrieron como sus subagentes, cada una en su pasada vigente |
| `--pasada <n>` | Otra pasada de la sesión que la vigente: `0` es la primera y `n`, la reapertura `n` (para anotar una que quedó sin anotar) |
| `--chat <id>` | En la fila del `orquestador`: qué chat anota (`orq-1`). El mismo chat usa siempre el mismo y actualiza su fila (`/cost` es acumulado); un chat que no anotó antes usa uno nuevo (`siguiente --json`: `costo.chat_nuevo`). Una fila anotada sin `--chat` es `orq-<n>`, por su orden |

Cada pasada de una sesión (la primera y cada reapertura) va en su fila: `consumo --sesion 1c` anota la pasada vigente y el total, el reporte y `siguiente` las suman. Repetir `consumo` con la misma `--sesion` en la misma pasada actualiza su fila: lo nuevo reemplaza lo mismo y lo demás se conserva. Una fila anotada sin pasada (antes de que se anotaran) cuenta como la primera, y una reapertura cerrada sin consumo aparece como sin anotar (`1c (reapertura 1)`).

| Herramienta | Dónde se ve | Por sesión con subagentes |
| --- | --- | --- |
| Claude Code | `/cost` (USD del chat) | El resultado de cada subagente en primer plano trae sus tokens y la cantidad de herramientas que usó: el orquestador espera a que terminen todos y anota cada uno con `consumo --sesion <id> --tokens <n> --pasos <n>` (el revisor, con `--rol revisor`; el juez, con `--rol juez --sesion P<n>`); en cada parada, arriba, el total del chat con `consumo --sesion orquestador --incluye <las sesiones que lanzó ese chat> --costo '<USD de /cost>'`, sin `--tokens` (ya van por sesión: el total no los cuenta dos veces). El mismo chat actualiza su fila en cada parada con el mismo `--chat` (`/cost` es acumulado); otro chat orquestador va en otra fila, con otro `--chat`. Por verificar en cada versión: el formato no está documentado como estable |
| GitHub Copilot CLI | `/usage` (AI Credits y tokens) | Solo el total del chat: `consumo --sesion orquestador --incluye <sesiones> --creditos <n>` |
| Otra | Lo que muestre | Si no da el uso por subagente, el total con `--incluye` |

Nunca anotes un costo de memoria: si la herramienta no lo muestra, no se anota.
