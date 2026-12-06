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

El ciclo: pide el paso, lanza lo que dice (los subagentes en primer plano, todos en un mismo mensaje), espera a que terminen todos y vuelve a pedirlo. Cada subagente lee las reglas de [SKILL.md](../SKILL.md) y la referencia que nombra su texto (con su ruta absoluta), hace solo su paso, nunca corre `decidir` ni hace commit ni push, y devuelve un resumen corto: estado, lo registrado con sus IDs, la salida de `cerrar`, `revision` o `juicio`, los supuestos y el bloqueo. **No pega `siguiente`**: el paso lo pide el orquestador. En la sesión 0 del modo guiado, si necesita al dueño, vuelve con todas las preguntas juntas.

- **Salida corta.** Los comandos que registran (`fuente`, `hallazgo`, `cumplimiento`, `umbral`, `visibilidad --id`, `tarea`, `encargo`, `tienda`, `declaracion`) no repiten el paso siguiente. Los que mueven el flujo (`cerrar`, `revision`, `reabrir`, `juicio`, `decidir`, `publicar`, `ciclo`, `medir`) lo muestran entero solo en el modo guiado.
- **Sesiones en paralelo.** La 1a, la 1b y la 1c escriben en el mismo registro a la vez: `lanzamiento.py` lo bloquea en cada comando (`.lanzamiento.lock`), así que no se pisan. Por eso los IDs de una sesión pueden saltar (S-12, S-15): los del medio los tomó otra.
- **`siguiente` no sabe qué está corriendo.** Si lo pides mientras un subagente trabaja, vuelve a dar su paso: pídelo solo cuando terminen todos los del paso anterior.
- **`--carpeta` y `--proyecto`** valen antes o después del comando.
- **Cada comando, completo.** zsh no separa las palabras de una variable: `$L listar fuentes` con `L="python3 -I …"` falla («no such file or directory»). Escribe el comando entero o usa una función: `L(){ python3 -I <skill>/scripts/lanzamiento.py "$@" --carpeta <carpeta>; }`. Los textos del revisor ya traen sus comandos completos.
- **Para leer sin cambiar nada:** `listar fuentes|hallazgos|tareas|revisiones|umbrales|supuestos|brechas [--sesion …] [--json]` (con fuentes, también `--ids S-3,S-44` y `--tipo`), `listar juez --puerta <n>` (todo lo que el juez necesita de una vez), `cumplimiento` (la matriz con sus fuentes), `visibilidad` y `checklist --ver`. Nunca leas `lanzamiento.json` directamente.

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

## Plan, revisor y juez

El plan de la 1d está en [plan.md](plan.md); lo que comprueba el revisor y cómo califica el juez cada puerta, en [revision.md](revision.md). Así cada subagente lee solo lo suyo.

## Autonomía

El usuario lo pide **explícitamente** ("en modo autónomo", "sin paradas"). Es el modo orquestado con estos cambios:

1. **Todas las preguntas, al inicio.** El pedido trae lo que el dueño sabe. La sesión 0 corre con `texto_autonomo`, en tres pasos: registra lo que dice el pedido con `encargo`; si la app está publicada, registra su ficha (`tienda --html` y la fuente con `--fuente S-…`); y completa el resto con `encargo --modo autonomo --supuestos`, que deja cada valor en «Supuestos sin confirmar» de `proyecto.md`. Con `--versionar no`, `encargo` crea el `.gitignore` de la carpeta:

| Campo | Supuesto |
| --- | --- |
| Tiendas | Las de las plataformas detectadas (Google Play si no hay ninguna) |
| Idiomas | Los de la app (español → `es-419`, inglés → `en-US`, portugués → `pt-BR`, más el inglés si es el predeterminado de Android); sin traducciones, `es-419` |
| Países | Todos los que permite la tienda (legal revisa también las leyes de alcance amplio) |
| Cuenta | Personal: la más exigente para un primer lanzamiento (en una app ya publicada, sin dato del dueño: la prueba cerrada ya no aplica) |
| Persona y residencia | Persona natural, residencia desconocida (los documentos la dejan a completar) |
| Métricas | Sin acceso: la ficha pública |
| Aplicar las tareas | No: hb-launch propone y deja las tareas; aplicarlas con hb-implement lo autoriza el dueño (`encargo --aplicar tareas`) |
| Quién publica | El dueño |
| Versionar `launch/` | No |
| Días hasta medir | 28 |
| Documentos | La política que ya enlaza la ficha publicada; si no hay, «sin definir»: el checklist lo recuerda |
| Éxito | Lo que fijen los umbrales de la 1c |

2. **Nadie se detiene después.** Lo que falta queda como vacío o supuesto, y un aviso de abogado no detiene nada.
3. **Las puertas las decide el juez:** con `tipo: decision`, corre `pasos[0].comando` y vuelve a pedir el paso. Un reciclaje se aplica una vez por sesión en cada puerta; después el juez decide con lo que hay.
4. **Termina en «listo para publicar»** (`fin`, con el checklist, los textos de `ficha/` para pegar y el comando de `publicar`) o **pausado**. El mensaje final lleva el recorrido por las puertas, los supuestos que el dueño puede confirmar, los avisos de abogado y las rutas del checklist y del reporte.
5. **Publicar no se hace solo.** Solo si el encargo tiene `--publica api --autoriza-api si --comando-publicar "…"` (dado por el dueño en la sesión 0), la puerta 2 en seguir cuenta como autorización: `tipo: publicacion` trae el comando, que publica en la pista elegida (por defecto, `interna`), y `publicar … --por api` lo registra.
6. **Retirar** queda a confirmar por el dueño ([medicion.md](medicion.md#puerta-3--seguir-iterar-o-retirar)).
