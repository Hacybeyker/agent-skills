# Modo orquestado y modo autónomo

Un solo chat recorre la idea entera: el **orquestador** lanza a cada autor, revisor y juez como un **subagente** con su propio contexto y el modelo de su rol, en paralelo lo que se puede. El usuario no abre chats ni pega pasos, y el ahorro de "una sesión por chat" se mantiene: cada subagente empieza con la skill, su referencia y `estado.md`, y el orquestador solo acumula salidas cortas de `producto.py` y resúmenes de 10 líneas. Es el mismo diseño que el modo orquestado de `hb-performance`.

- **Modo orquestado (guiado):** se detiene en cada puerta, donde decide el dueño en su terminal.
- **Modo autónomo:** no se detiene. En cada puerta aplica el veredicto del juez con `decidir --juez` y nadie se detiene por un dato ([abajo](#modo-autónomo)).

**El orquestador nunca decide.** Usa el nivel económico (esfuerzo bajo), corre `producto.py`, lee su JSON y lanza subagentes. Nunca investiga, no lee fuentes, entregables completos, `producto.py` ni `estado.md` entero, no responde por el dueño una pregunta que es suya y no hace commit ni push. En el modo guiado nunca corre `decidir`; en el autónomo, solo el comando de `decidir --juez` que trae `siguiente --json`.

**Regla de oro: subagentes en primer plano.** Lanza **siempre en primer plano** los subagentes que corren juntos, **todos en un mismo mensaje** (una llamada por subagente), y **no cierres tu turno mientras uno corre**: así el turno sigue, el resultado de cada uno vuelve en ese mismo mensaje con su consumo y no hay avisos que esperar. **Nunca uses segundo plano** (en Claude Code, nada de `run_in_background`): un orquestador que cierra su turno "esperando el aviso de fin" se queda quieto cuando el aviso llega.

## Cuándo se usa

- **Solo si el usuario lo pide** ("en modo orquestado", "en modo autónomo"). Sin ese pedido, el modo es el de siempre: un chat por sesión, con el texto que imprime `siguiente`.
- **Hace falta un agente con subagentes** que acepten un modelo propio: Claude Code los tiene (la herramienta Agent, con su parámetro de modelo). Si tu herramienta no los tiene, dilo en una línea y sigue con un chat por sesión.
- **El chat del orquestador:** `cd <raíz> && claude --model claude-haiku-5-5 --effort low` (`siguiente --json` lo trae en `orquestador.abrir`). Si se desordena (salta una puerta, lee de más), ábrelo con el intermedio.

## El ciclo

1. **Pide el paso:** `cd <raíz> && python3 -I <skill>/scripts/producto.py siguiente --json --carpeta <carpeta>`. La salida es **una línea de JSON** y además deja "Siguiente paso" en `estado.md`.
2. **Mira `tipo`:**
   - `sesion`: lanza **un subagente por cada paso de `pasos`, todos a la vez, en un solo mensaje y en primer plano**. Son autores (`pasos[].tipo: sesion`) y revisores (`pasos[].tipo: revision`): por ejemplo, la 1c y la revisión de la 1a juntas.
   - `juicio`: lanza al juez en un subagente, con el modelo alto.
   - `decision` (modo autónomo): corre `pasos[0].comando` (`decidir --puerta <n> --juez`) tal cual.
   - `puerta` (modo guiado): es una parada; sigue "Paradas".
   - `fin`: la idea cerró o está archivada; sigue "Al cerrar".
   - `error`: `motivo` trae el mensaje de `producto.py` (código de salida 1); sigue "Paradas".
3. **Espera a que terminen todos los subagentes que lanzaste**, sin cerrar tu turno. Nunca resumas, nunca muestres una puerta y nunca vuelvas a pedir el paso mientras uno sigue corriendo.
4. **Anota el consumo de cada subagente** con lo que trae su resultado (en Claude Code, sus tokens y la cantidad de herramientas que usó): `costo.comando_sesion`, con `--rol revisor` para un revisor y `--rol juez --sesion P<n>` para el juez. Si el resultado no trae nada, no lo inventes.
5. Vuelve al paso 1 **en el mismo turno**. Lanza solo los pasos nuevos.

El orden lo da `producto.py`: después de la 0, las seis líneas a la vez (1a a 1e y 1h); la revisión de cada una apenas cierra; la 1f con las seis revisadas; el juez de la puerta 1; la 2a y la 2b a la vez; la 2c; la 3; el juez de la puerta 2; la 4; la 4b, y el juez de la puerta 3. Una sesión devuelta por el revisor vuelve como paso de autor con `correccion: true`.

**Si igual te detuviste**, el usuario te reanuda con `Continúa en modo orquestado: anota el consumo de los subagentes que terminaron y sigue el ciclo. No hagas commit ni push.` Anota el consumo que falte y vuelve al paso 1.

## `siguiente --json`

| Campo | Qué es |
| --- | --- |
| `tipo` | `sesion`, `juicio`, `decision`, `puerta`, `fin` o `error` |
| `quien` | `subagente`, `orquestador` (la decisión del modo autónomo), `usuario` o `nadie`; `requiere_persona` es `true` en una puerta del modo guiado y en la sesión 0 (sin idea todavía, o con la idea en el modo guiado) |
| `motivo` | Qué hacer o por qué se detiene, en una línea |
| `pasos` | Lo que hay que lanzar o decidir (abajo). `en_paralelo` dice si son varios, y `plano: "primero"`, que van en primer plano |
| `modo` | `guiado` o `autonomo` |
| `avisos` | Lo que `siguiente` dice debajo de los pasos: la última puerta decidida, las líneas a revisar por cambio de tipo, los vacíos de herramienta (no detienen nada) y el consumo sin anotar |
| `costo` | `sin_anotar`, `comando_sesion`, `sin_orquestador`, `comando_orquestador`, `chat`, `chat_nuevo`, `recordatorio` (el texto de `/cost`) y `orquestador_anotado` |
| `orquestador`, `carpeta_skill`, `carpeta`, `estado`, `reporte` | El modelo y el comando del chat orquestador, las rutas de la skill y de la idea, y la del reporte |

Cada paso para un subagente (`paso_de`) trae `rol` y `rol_nombre`, `nivel`, `modelo`, `esfuerzo`, `subagente` y `texto`. `subagente` es `{"modelo": "haiku" | "sonnet" | "opus" | "fable" | null, "esfuerzo": "low" | "medium" | "high"}`: los valores para Claude Code; `null` es un modelo de otro proveedor (usa el equivalente de tu herramienta para su `nivel`). Además:

- **Autor** (`paso_sesion`): `sesion`, `nombre`, `roles`, `referencia`, `reapertura` y `correccion`. La sesión 0 sin idea trae también `texto_autonomo`.
- **Revisor:** `sesion` y `nombre`.
- **Juez:** `puerta`, `nombre` y `rubrica` (cada criterio con `id` y `texto`).
- **Decisión** (modo autónomo): `puerta`, `veredicto`, `comando` y `texto` (el juicio).
- **Puerta** (modo guiado): `puerta`, `nombre`, `veredicto`, `juicio`, `opciones` (cada una con `nombre`, `recomendado` y `comando`; la del juez primero) y `texto`.

## El subagente

Lánzalo con `subagente.modelo` y `subagente.esfuerzo` (en Claude Code, un subagente de propósito general con su parámetro de modelo). El prompt:

```text
Eres el <rol_nombre> de hb-product, en modo orquestado. Lee <carpeta_skill>/SKILL.md y la referencia de tu rol
(<referencia>, o references/equipo.md · Revisor o · Juez), y haz solo este paso, con sus reglas y su presupuesto.
<texto>
- No hablas con el usuario. Si la sesión 0 necesita preguntarle algo, detente y devuelve todas las preguntas juntas,
  en una sola tanda, en un bloque "Preguntas para el usuario".
- Nunca corras `decidir`. No hagas commit ni push.
- Termina con `producto.py siguiente --carpeta <carpeta>`, pero no pegues su salida: devuelve solo este resumen,
  10 líneas como máximo:
  Estado: terminada | preguntas | bloqueada
  Paso: <sesión, revisión de la sesión o puerta> · Carpeta: <ruta absoluta>
  Hecho: <en una a tres líneas: lo registrado, con sus IDs, o el resultado de la revisión o el veredicto>
  Cerró: <la salida de `cerrar`, `revision` o `juicio` en una línea, o por qué no>
  Presupuesto: <búsquedas y lecturas de esta pasada, si busca>
  Supuestos: <los datos que faltaron y el supuesto con el que siguió, o "ninguno">
  Bloqueo: <qué falla y qué intentaste, o "ninguno">
```

- **Sesión 0.** Todas las preguntas del encargo van en la sesión 0, **en una sola tanda**. Sin idea en la carpeta, `pasos[0].texto` empieza con `Usa hb-product: <pedido del usuario, tal cual>`: pon ahí el pedido. En el modo guiado, el subagente vuelve con `Estado: preguntas`; házselas al usuario **en un solo mensaje** y **continúa el mismo subagente** con las respuestas (en Claude Code, con SendMessage). Si tu herramienta no puede continuarlo, lanza otro con el mismo prompt más "Respuestas del usuario: <respuestas>".
- **Bloqueada.** Vuelve al paso 1. Si `siguiente --json` da el mismo paso, lánzalo una vez más con el bloqueo en el prompt; si vuelve a bloquearse por lo mismo, es una parada.
- **No leas lo que hizo:** el resumen alcanza. Si el usuario pregunta por un hallazgo, dale la ruta del entregable o del reporte.

## Paradas

En cada parada dices **qué hacer y dónde**, con el comando entero en un bloque de código (empieza con `cd <ruta absoluta> && ...`), y esperas.

**Arriba de cada parada, el costo:** "Corre `/cost` en este chat ahora (el total incluye a los subagentes) y anótalo:" y `costo.comando_orquestador` **armado**: en `--incluye`, solo las sesiones que lanzó **este** chat (`costo.sin_orquestador` trae las candidatas). **Cada chat anota siempre con el mismo `--chat`:** `costo.chat` es el del último chat que anotó; si este chat todavía no anotó, usa `costo.chat_nuevo`.

| Cuándo | Qué le dices al usuario | Cómo sigues |
| --- | --- | --- |
| Una puerta del modo guiado (`tipo: puerta`) | El recordatorio de `/cost`; el `texto` tal cual, en un bloque de código (el banner del juez, la rúbrica y el fundamento); los comandos de `opciones`, el del juez primero, y la ruta del reporte. La decisión es suya, en su terminal | Al leer "continúa", paso 1 |
| La sesión 0 con preguntas (modo guiado) | Las preguntas del subagente, en un solo mensaje | Continúas el subagente con las respuestas |
| Un error o un paso bloqueado dos veces | Qué pasó y el comando que da `producto.py` para seguir | Al leer "continúa", paso 1 |

## Modo autónomo

El usuario lo pide **explícitamente** ("en modo autónomo", "sin paradas") y el orquestador corre la idea entera. Es el modo orquestado con estos cambios; los subagentes en primer plano, el consumo y `/cost` siguen igual.

1. **Todas las preguntas, al inicio.** El pedido del usuario trae las respuestas del encargo ([prompts.md](prompts.md)). Lanza la sesión 0 con `pasos[0].texto_autonomo`, con la descripción tal cual o la ruta del archivo que la trae: no hace la entrevista, toma lo que dice la descripción y lo que falta va a "Supuestos sin confirmar" de `00-idea.md`, con el valor elegido y por qué. El subagente deja la idea en el modo autónomo (`criterio --clave modo --valor autonomo`).
2. **Nadie se detiene por un dato.** Cuando falta uno, la sesión registra el vacío, lo estima con un supuesto explícito y sigue. Un vacío de herramienta (una página que no se lee) también: el aviso de "dale un navegador" va al reporte. El aviso de "revisar con un abogado" tampoco detiene nada.
3. **Las puertas las decide el juez.** Con `tipo: decision`, corre `pasos[0].comando` y vuelve al paso 1, sin detenerte; nunca otro comando de `decidir`. En el mensaje de esa vuelta, una línea por puerta ("Puerta 1: seguir (juez)"). Un reciclaje se aplica una vez por sesión en cada puerta; después el juez decide con lo que hay.
4. **Descartar.** El juez descarta solo con un motivo K1 a K6 y su evidencia; queda marcado como decisión del juez y se puede reabrir. Si el dueño eligió confirmar los descartes (`confirmar_descartes`), la idea queda **pausada a la espera de su revisión**. Si el pedido trae un lote de ideas, sigue con la siguiente.
5. **Solo te detienes** por un error (`tipo: error`, o un paso bloqueado dos veces) o si la descripción no trae ni el problema ni el usuario de la idea: eso solo lo puede dar el dueño.

## Al cerrar

Con `tipo: fin` (la idea cerró, se pausó o se descartó), el mensaje final lleva, en este orden:

1. **El costo, arriba:** el recordatorio de `/cost` con `costo.comando_orquestador` armado (`consumo --sesion orquestador --incluye <las sesiones que lanzó este chat> --costo '<USD que muestra /cost>' --chat <id>`), sin `--tokens`: los de los subagentes ya están anotados por rol y no se cuentan dos veces. Con GitHub Copilot CLI, `--creditos`. Anotar es opcional y nunca detiene nada.
2. **El recorrido por las puertas,** con quién decidió cada una (el juez o el dueño).
3. **Los supuestos que el dueño puede confirmar** ("Supuestos sin confirmar" de `00-idea.md`). El juicio no cambia solo: si un supuesto corregido cambia una puerta, el dueño pasa al modo guiado, la reabre (`decidir --puerta <n> --reabrir`) y recicla la sesión afectada; al cerrarla, el juez juzga otra vez. Una idea pausada o descartada se recupera con `reabrir`, y el juez la juzga otra vez.
4. **Los avisos de "revisar con un abogado".**
5. **El lugar de la idea en la cartera:** la ruta del reporte, la del tablero y, si llegó al final, la del PRD.

## Reglas que siguen valiendo

Todas las de [SKILL.md](../SKILL.md), para el orquestador y para cada subagente: evidencia o nada, los números de `producto.py`, un paso por subagente, autor, revisor y juez en subagentes distintos, ningún autor ni revisor corre `decidir`, salidas acotadas, privacidad, comandos para el usuario que empiezan con `cd <ruta absoluta> && ...`, español neutro (tú) y nada de commit ni push. Lo único que cambia es quién abre cada paso: el orquestador, con un subagente, en vez del usuario con un chat.
