# El equipo, las puertas y el modo autónomo

Cada sesión tiene un **autor** con su rol, un **revisor** que la comprueba al cerrarla y, en cada puerta, un **juez** que la califica. Nadie se revisa ni se juzga a sí mismo: trabajan en chats o subagentes distintos. `lanzamiento.py siguiente` da el rol, el modelo y el texto de cada uno. **El orquestador nunca decide.**

## Roles y modelos

| Rol | Es dueño de | Sesiones |
| --- | --- | --- |
| **Dueño** (el usuario) | El encargo, las cuentas de las tiendas, la publicación y, en el modo guiado, cada puerta | 0 y 3 |
| **Marketing de producto** | La ficha, la visibilidad (ASO y SEO), las capturas y su guion, el posicionamiento frente a la búsqueda | 1a y 2 |
| **Legal y cumplimiento** | Políticas, leyes, terceros, cuenta de desarrollador, formularios y documentos legales | 1b y 2 |
| **Líder técnico** | Que el código coincida con lo que se declara, las tareas para hb-implement y, si el dueño lo autoriza, aplicarlas con hb-implement | 1b, 2 y la implementación |
| **Analista de datos** | Las métricas, la línea base y la medición contra los umbrales | 1c y 4 |
| **Jefe de producto** | El encargo, el plan priorizado y la propuesta después de medir | 0, 1d y 4 |
| **Revisor** | Comprobar cada sesión revisada | 1a, 1b, 1c y 2 |
| **Juez** | Calificar cada puerta con su rúbrica | P1, P2 y P3 |
| **Orquestador** | Correr `lanzamiento.py` y lanzar subagentes, sin decidir | Modo orquestado y autónomo |

El modelo va por sesión, no por persona:

| Nivel | Modelo por defecto | Esfuerzo | Dónde |
| --- | --- | --- | --- |
| alto | Opus 5.5 | alto | Sesiones 0, 1a, 1b, 1d y 2, la implementación y el juez |
| intermedio | Sonnet 5.5 | medio | Sesiones 1c y 4, y el revisor |
| económico | Haiku 5.5 | bajo | El orquestador |

`encargo --modelos "alto=…,intermedio=…,economico=…"` cambia los nombres. Con dos o tres roles en una sesión, `siguiente --json` da el primero en `rol` y todos en `roles`.

## Sesiones y dependencias

```text
0 ─┬─ 1a ─┐
   ├─ 1b ─┼─ 1d ─ P1 ─ 2 ─ P2 ─ 3 publicación ─ (días) ─ 4 ─ P3
   └─ 1c ─┘
```

- Después de la 0, la **1a, la 1b y la 1c van en paralelo**. Una sesión cuenta como hecha cuando está cerrada y, si pasa por el revisor, revisada.
- La **1d** espera a las tres; la **puerta 1** a la 1d; la **2** a la puerta 1 en seguir; la **puerta 2** a la 2 revisada.
- Con `encargo --aplicar tareas`, cada tarea de código se aplica con hb-implement después de la puerta 1 en seguir, en paralelo con la 2 ([abajo](#aplicar-las-tareas)).
- La **3** la hace el dueño (o la API autorizada) y se registra con `publicar`. La **4** se abre cuando toca medir ([medicion.md](medicion.md#4--medir)).
- El punto de partida omite sesiones: la versión nueva, la 1a y la 1c; la medición, todo hasta la 2 ([deteccion.md](deteccion.md#punto-de-partida)). Una puerta cuyas sesiones están todas omitidas no se juzga.

## `siguiente`

`siguiente` imprime el paso, con el texto para cada chat, y lo deja en `estado.md`. Con `--json`, una línea para el orquestador:

| `tipo` | Qué hacer |
| --- | --- |
| `sesion` | Lanzar un subagente por cada paso de `pasos`, todos a la vez: autores (`pasos[].tipo: sesion`), revisores (`pasos[].tipo: revision`) y, con `--aplicar tareas`, la tarea que toca (`pasos[].tipo: implementacion`). `en_paralelo` dice si son varios |
| `implementacion` | Con `--aplicar tareas` y nada más abierto: lanzar un subagente con `pasos[0].texto`, que aplica una tarea con hb-implement ([abajo](#aplicar-las-tareas)) |
| `juicio` | Lanzar al juez, con el modelo alto |
| `decision` | Modo autónomo: correr `pasos[0].comando` (`decidir --puerta <n> --juez`) |
| `puerta` | Modo guiado: parada; el dueño decide en su terminal (`donde: terminal`) |
| `publicacion` | Con la API autorizada: correr `pasos[0].comando` y después `pasos[0].registrar`, con la tienda |
| `ciclo` | Hay una versión nueva después de la última publicación: correr `pasos[0].comando` (`ciclo`) y volver a pedir el paso |
| `espera` | Nada que hacer hasta `desde` (la próxima medición) |
| `fin` | `estado_final`: `listo-para-publicar` (con `checklist`), `pausado`, `retirar` (lo hace o lo confirma el dueño) o `sin-pasos` |
| `error` | `motivo` trae el mensaje del script (código de salida 1) |

- **Campos comunes:** `tipo`, `quien` (`subagente`, `orquestador`, `usuario` o `nadie`), `requiere_persona`, `motivo`, `pasos`, `modo`, `punto`, `titulo`, `avisos` (los de la detección), `orquestador` (modelo y esfuerzo), `carpeta_skill`, `carpeta`, `proyecto`, `estado` y `reporte`.
- **Cada paso para un subagente** trae `rol`, `rol_nombre`, `nivel`, `modelo`, `esfuerzo`, `subagente` (`{"modelo": "opus" | "sonnet" | "haiku" | "fable" | null, "esfuerzo": "high" | "medium" | "low"}`; `null` es un modelo de otro proveedor) y `texto`. El de un autor suma `sesion`, `nombre`, `roles` y `referencia`; el de un revisor, `sesion` y `nombre`; el de una implementación, `tarea` (el `T-…`) y `nombre`; el del juez, `puerta`, `nombre` y `rubrica` (cada criterio con `id` y `texto`).
- **Sin lanzamiento todavía,** el paso es la sesión 0, con `requiere_persona: true`: `texto` empieza con `Usa hb-launch: <pedido del usuario, tal cual>` y `texto_autonomo` es el del modo autónomo.

El ciclo: pide el paso, lanza lo que dice (los subagentes en primer plano, todos en un mismo mensaje), espera a que terminen todos y vuelve a pedirlo. Cada subagente lee [SKILL.md](../SKILL.md) y su referencia, hace solo su paso, nunca corre `decidir` ni hace commit ni push, y devuelve un resumen corto (estado, lo registrado con sus IDs, la salida de `cerrar`, `revision` o `juicio`, los supuestos y el bloqueo). En la sesión 0 del modo guiado, si necesita al dueño, vuelve con todas las preguntas juntas.

## Aplicar las tareas

Por defecto, **hb-launch propone**: las tareas de código quedan en `tareas.md` (`T-…`, de una fila `C-…` con `--donde codigo` o de una mejora `V-…` con `--tarea`) y el dueño se las da a hb-implement. Si el dueño lo autoriza en la sesión 0, el orquestador las aplica:

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py encargo --aplicar tareas
```

- **Cuándo:** después de la puerta 1 en seguir (en el punto de partida medición, de inmediato). En el modo autónomo, el supuesto es `aplicar = no`: se aplica solo si el pedido del dueño lo dice.
- **Una a la vez,** primero las que bloquean la publicación y después por urgencia. Si hay sesiones abiertas (por ejemplo, la 2), el paso va en `pasos` junto a ellas y corre en paralelo; si no, `siguiente --json` da `tipo: implementacion`. Las puertas esperan a que no quede ninguna tarea por aplicar.
- **El subagente** (líder técnico, modelo alto) usa hb-implement con el texto del paso: sigue el `AGENTS.md` del proyecto, con sus tests y su DoD, **sin commit ni push**. Termina con uno de estos:

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py tarea --hecha T-3 --nota "Agrega robots.txt y el sitemap del framework"
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py tarea --no-aplicada T-4 --nota "Pide la huella del certificado de firma de Google Play: la da el dueño"
```

- **`--hecha`** vuelve a detectar el proyecto y verifica: dice si la detección todavía ve la mejora `V-…` o la brecha `B-…` que pidió la tarea (`✔ Verificada` o `⚠ La detección todavía ve…`). Si la ve, el subagente revisa el cambio o explica en la nota por qué queda así.
- **`--no-aplicada`** lleva el motivo en `--nota` (5 caracteres como mínimo) y deja la tarea para el dueño o para otra pasada: el orquestador no la vuelve a mandar. Sigue abierta: si bloquea, la puerta 2 espera.
- El commit lo hace el dueño (o `hb-commit`, si lo pide).

## Plan

La **1d**, del jefe de producto con el modelo alto. No busca: ordena lo que dejaron la 1a, la 1b y la 1c.

1. Primera línea: `Sesión 1d · Plan priorizado · Jefe de producto (<motivo>)`.
2. Lee `1-ficha.md`, `1-cumplimiento.md`, `1-medicion.md` y la matriz (`cumplimiento`).
3. Escribe `2-plan.md` en este orden:
   1. **Bloqueantes:** cada `C-…` bloqueante abierto, con su corrección, su urgencia y quién la hace (hb-implement, el dueño en la consola, legal en los documentos).
   2. **Riesgos:** cada `C-…` de riesgo abierto, con su corrección.
   3. **Ficha y visibilidad:** cada mejora `V-…` decidida, las altas primero, y los cambios de la ficha por idioma, en orden de impacto ([visibilidad.md](visibilidad.md)).
   4. **Medición:** qué se mide, cuándo y con qué umbral (`U-…`).
4. `cerrar --sesion 1d` comprueba que **cada fila bloqueante y de riesgo abierta aparece por su ID** y que **cada bloqueante aparece antes que el primer riesgo**: si no, dice cuál falta o cuál quedó tarde.

La 1d no pasa por el revisor: termina en la puerta 1, que califica el juez.

## Revisor

Revisa la **1a, la 1b, la 1c y la 2**; la 0, la 1d y la 4 no pasan por él. Lee el entregable y el registro, nunca el chat del autor, y comprueba:

1. **Fuentes oficiales:** cada política, ley o término citado tiene su fuente oficial registrada, con su fecha o su vigencia, y se leyó en su página.
2. **Nada inventado:** lo que se dice del código sale de `proyecto.md` o de una lectura registrada.
3. **Coherencia:** el código, los formularios, los documentos y la ficha dicen lo mismo (la ficha no promete lo que la app no hace).
4. **El encargo:** las tiendas, los países, los idiomas y el objetivo del dueño.

Registra el resultado y no corrige nada por su cuenta:

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py revision --sesion 1b --resultado devuelta --observaciones "1. C-4 cita un blog, no la política. 2. B-3 no tiene fila."
```

- **Aprobada:** la sesión queda hecha. **La 1b no se aprueba** con temas o brechas sin fila, ni **la 2** con documentos que faltan, quedan por completar o no nombran lo que el código hace: `revision` lo rechaza y dice qué falta.
- **Devuelta la primera vez:** lleva `--observaciones` punto por punto (10 caracteres como mínimo). La sesión se reabre como **corrección**: el autor corrige una vez, sin búsquedas nuevas, y vuelve a cerrarla; después la revisas otra vez.
- **Devuelta la segunda vez:** la sesión queda **observada**. Cuenta como hecha y sus observaciones pasan al juez, que no puede marcar R4 como «cumple». Así nunca hay un ciclo sin fin.

Cada revisión deja sin efecto el juicio de las puertas que dependen de esa sesión.

## Juez

Califica cada puerta cuando su etapa está hecha. Lee los entregables, el registro y las revisiones de `estado.md`, nunca los chats de los autores, y califica **criterio por criterio** con `cumple`, `reservas` o `no`.

| Puerta | Criterios | Veredictos |
| --- | --- | --- |
| Todas | R1 fuentes oficiales con fecha · R2 nada inventado sobre el código · R3 el encargo · R4 las revisiones resueltas o explicadas | |
| 1 · Plan | P1-1 lo que arriesga un strike va primero · P1-2 cada bloqueante y riesgo con su corrección y su urgencia · P1-3 la ficha frente a los competidores reales de la búsqueda · P1-4 métricas con umbrales o una línea base · P1-5 cada mejora de visibilidad (ASO y SEO) alta o media con su decisión, con el estándar vigente | seguir · reciclar · pausar |
| 2 · Listo para publicar | P2-1 el checklist automático completo · P2-2 la declaración y la política coinciden con el código · P2-3 la ficha en los límites y las políticas de metadatos · P2-4 los avisos de abogado listados · P2-5 las tareas de código con su motivo y su urgencia | seguir · reciclar · pausar |
| 3 · Medición | P3-1 cada métrica con su origen y su fecha · P3-2 la comparación completa (sin dato, no en contra) · P3-3 la decisión se sigue de los umbrales | seguir · iterar · retirar |

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py juicio --puerta 2 --rubrica "R1=cumple,R2=cumple,R3=cumple,R4=reservas,P2-1=no,P2-2=cumple,P2-3=cumple,P2-4=cumple,P2-5=cumple" --veredicto pausar --texto "<qué pesa, qué riesgos quedan y, si recicla o pausa, qué hacer>"
```

`juicio` solo se registra si la puerta espera un juicio, con `--rubrica` completa (todos los criterios, sin faltar ni sobrar) y `--texto` de 20 caracteres como mínimo. Rechaza lo que no se sigue del registro:

| Regla | Qué comprueba |
| --- | --- |
| R4 | No es «cumple» si una sesión de esta etapa o de las anteriores quedó observada |
| Seguir | Ningún criterio en «no». En la puerta 1, la matriz completa (sin temas ni brechas sin fila) y, si la 1a no se omitió, cada mejora de visibilidad alta o media decidida; en la 2, el checklist automático completo (también K8: cada mejora alta decidida y su tarea hecha); en la 3, ningún umbral incumplido |
| Reciclar | `--sesion` con sesiones de esta etapa no omitidas (puerta 1: 1a, 1b, 1c o 1d; puerta 2: la 2), **cada una una sola vez por puerta**, y algún criterio con reservas o en «no» |
| Pausar | Algún criterio con reservas o en «no» o, en la puerta 2, el checklist incompleto (por ejemplo, hasta que hb-implement haga las tareas de los bloqueantes) |
| Iterar | Algún umbral incumplido o algún criterio con reservas o en «no» |
| Retirar | `--metricas` con los `M-…` incumplidos de la medición actual, ninguno contra un umbral supuesto ([medicion.md](medicion.md#puerta-3--seguir-iterar-o-retirar)) |

Un juicio nuevo reemplaza al anterior de esa puerta. Cerrar, revisar o reciclar una sesión, o cambiar una fila de la matriz, deja sin efecto el juicio que depende de ella: el juez juzga lo que hay.

### La decisión

- **Modo guiado:** decide el dueño en su terminal, con el juicio delante. `decidir --puerta <n> --juez` aplica el veredicto del juez; para decidir distinto, `--seguir`, `--reciclar <sesión>`, `--pausar`, `--iterar` o `--retirar "<motivo>"`, con `--motivo "<por qué>"` (10 caracteres como mínimo): queda como decisión del dueño contra el juez. Ningún agente corre `decidir` en este modo.
- **Modo autónomo:** solo `decidir --puerta <n> --juez`, que corre el orquestador. Para decidir el dueño, primero `encargo --modo guiado`.
- **Reciclar** reabre las sesiones elegidas y las que dependen de ellas (reciclar la 1b reabre también la 1d), con el texto del juez como lo que hay que resolver.
- **Pausar** detiene el flujo: `siguiente --json` da `fin` con `estado_final: pausado`. Se retoma con `decidir --puerta <n> --reabrir`, que deja sin efecto la pausa y su juicio: el juez juzga otra vez con lo que cambió.
- **`--reabrir`** deshace la decisión vigente de una puerta (la de la puerta 1 deshace también la de la 2).
- Cada decisión regenera `reporte.html`.

## Autonomía

El usuario lo pide **explícitamente** ("en modo autónomo", "sin paradas"). Es el modo orquestado con estos cambios:

1. **Todas las preguntas, al inicio.** El pedido trae lo que el dueño sabe. La sesión 0 corre con `texto_autonomo`: registra lo que dice el pedido con `encargo` y completa el resto con `encargo --modo autonomo --supuestos`, que deja cada valor en «Supuestos sin confirmar» de `proyecto.md`:

| Campo | Supuesto |
| --- | --- |
| Tiendas | Las de las plataformas detectadas (Google Play si no hay ninguna) |
| Idiomas | Los de la app (español → `es-419`, inglés → `en-US`, portugués → `pt-BR`, más el inglés si es el predeterminado de Android); sin traducciones, `es-419` |
| Países | Todos los que permite la tienda (legal revisa también las leyes de alcance amplio) |
| Cuenta | Personal: la más exigente para un primer lanzamiento |
| Persona y residencia | Persona natural, residencia desconocida (los documentos la dejan a completar) |
| Métricas | Sin acceso: la ficha pública |
| Aplicar las tareas | No: hb-launch propone y deja las tareas; aplicarlas con hb-implement lo autoriza el dueño (`encargo --aplicar tareas`) |
| Quién publica | El dueño |
| Versionar `launch/` | No |
| Días hasta medir | 28 |
| Documentos | «Sin definir»: el checklist lo recuerda |

2. **Nadie se detiene después.** Lo que falta queda como vacío o supuesto, y un aviso de abogado no detiene nada.
3. **Las puertas las decide el juez:** con `tipo: decision`, corre `pasos[0].comando` y vuelve a pedir el paso. Un reciclaje se aplica una vez por sesión en cada puerta; después el juez decide con lo que hay.
4. **Termina en «listo para publicar»** (`fin`, con el checklist, los textos de `ficha/` para pegar y el comando de `publicar`) o **pausado**. El mensaje final lleva el recorrido por las puertas, los supuestos que el dueño puede confirmar, los avisos de abogado y las rutas del checklist y del reporte.
5. **Publicar no se hace solo.** Solo si el encargo tiene `--publica api --autoriza-api si --comando-publicar "…"` (dado por el dueño en la sesión 0), la puerta 2 en seguir cuenta como autorización: `tipo: publicacion` trae el comando, que publica en la pista elegida (por defecto, `interna`), y `publicar … --por api` lo registra.
6. **Retirar** queda a confirmar por el dueño ([medicion.md](medicion.md#puerta-3--seguir-iterar-o-retirar)).
