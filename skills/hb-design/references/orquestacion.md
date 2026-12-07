# El equipo, las puertas y el modo autónomo

Cada sesión tiene un **autor** con su rol; la 2 y la 3, un **revisor** que las comprueba; y cada puerta, un **juez** que la califica. Nadie se revisa ni se juzga a sí mismo: trabajan en chats o subagentes distintos. `diseno.py siguiente` da el rol, el modelo y el texto de cada uno. **El orquestador nunca decide.**

## Roles y modelos

| Rol | Es dueño de | Sesiones |
| --- | --- | --- |
| **Dueño** (el usuario) | El brief y, en el modo guiado, cada puerta; sin `--aplicar tareas`, pedir las tareas a hb-implement | 0, puertas y 4 |
| **Jefe de producto** (y diseñador líder) | El brief, las preguntas y los supuestos | 0 |
| **Director de arte** | Los principios extraídos y las direcciones | 1 |
| **Diseñador de sistemas** | Los tokens, sus temas y su traducción al stack | 2 |
| **Diseñador de producto** | Los componentes, las pantallas y las tareas | 3 |
| **Líder técnico** | Aplicar cada tarea con hb-implement y verificarla | 4 |
| **Auditor de UX y accesibilidad** | Las capturas, el contraste medido, las heurísticas, los hallazgos y el rendimiento | 5 |
| **Revisor** | Comprobar la 2 y la 3 | 2 y 3 |
| **Juez** | Calificar cada puerta con su rúbrica | P1 y P2 |
| **Orquestador** | Correr `diseno.py` y lanzar subagentes, sin decidir | Modo orquestado y autónomo |

| Nivel | Modelo por defecto | Esfuerzo | Dónde |
| --- | --- | --- | --- |
| alto | Opus 5.5 | alto | Sesiones 0, 1 y 3, y el juez |
| intermedio | Sonnet 5.5 | medio | Sesiones 2, 4 (una tarea por subagente) y 5, y el revisor |
| económico | Haiku 5.5 | bajo | El orquestador |

`brief --modelos "alto=…,intermedio=…,economico=…"` cambia los nombres. En el JSON, cada paso trae `subagente: {"modelo": "opus" | "sonnet" | "haiku" | "fable" | null, "esfuerzo": "high" | "medium" | "low"}`; `null` es un modelo de otro proveedor.

## Sesiones y dependencias

```text
0 ─ 1 ─ P1 ─ 2 ─ 3 ─ 4 (tareas) ─ 5 ─ P2 ─ fin
```

- Una sesión con revisor cuenta como hecha cuando está cerrada y aprobada (u observada tras la segunda devolución).
- La **2** espera a la puerta 1 con una dirección elegida; la **3**, a la 2 aprobada; la **4**, a la 3 aprobada; la **5**, a que no quede ninguna tarea por aplicar; la **puerta 2**, a la 5 cerrada con sus tareas aplicadas y, si alguna se hizo, reverificada (la 5 vuelve una sola vez). Las tareas del dueño (`--duenio`) y las `--no-aplicada` no bloquean.
- Reciclar en una puerta reabre la sesión y las que dependen de ella (reciclar la 2 reabre la 3 y la 5).

## `siguiente`

`siguiente` imprime el paso, con el texto para cada chat, y lo deja en `estado.md`. Cuando no queda nada, lo dice: «No queda ningún paso: el diseño está aplicado y auditado (reporte: <ruta>).» Con `--json`, una línea para el orquestador:

| `tipo` | Qué hacer |
| --- | --- |
| `sesion` | Lanzar un subagente por cada paso de `pasos`: el autor (`pasos[].tipo: sesion`), el revisor (`pasos[].tipo: revision`) y, con `--aplicar tareas` en la 4, la tarea que toca (`pasos[].tipo: implementacion`). `en_paralelo` dice si son varios |
| `implementacion` | Con `--aplicar tareas`: lanzar un subagente con `pasos[0].texto`, que aplica una tarea con hb-implement |
| `juicio` | Lanzar al juez, con el modelo alto |
| `decision` | Modo autónomo: correr `pasos[0].comando` (`decidir --puerta <n> --juez`) y volver a pedir el paso |
| `puerta` | Modo guiado: parada; el dueño decide en su terminal |
| `tareas` | Sin `--aplicar tareas`: parada; el dueño hace las tareas con hb-implement y las marca con `tarea --hecha` (antes de la 5 o, con la 5 cerrada, las que dejó la auditoría) |
| `fin` | `estado_final`: `terminado` (aplicado y auditado), `pausado` o `sin-pasos` |
| `error` | `motivo` trae el mensaje del script: el JSON sale por la salida estándar, el mensaje por la de error y el código de salida es 1 |

- **Campos comunes:** `tipo`, `quien` (`subagente`, `orquestador`, `usuario` o `nadie`), `requiere_persona`, `motivo`, `pasos`, `en_paralelo`, `modo`, `orquestador` (modelo y esfuerzo), `carpeta_skill`, `carpeta`, `proyecto`, `estado` y `reporte`.
- **Cada paso para un subagente** trae `rol`, `rol_nombre`, `nivel`, `modelo`, `esfuerzo`, `subagente` y `texto`. El de un autor suma `sesion`, `nombre` y `referencia`; el de una implementación, `tarea` (el `T-…`); el del juez, `puerta` y `rubrica`.
- **`avisos`** (en todos los tipos): los archivos de la carpeta del diseño que cambiaron después de cerrar su sesión, cada uno con `sesion`, `archivo`, `tarea` y `comando` (el `hallazgo --sesion-afectada` que corresponde). No se corrigen solos: los ve la 5 y decide el juez.
- **El texto de cada paso** define una vez el script y la carpeta («Script: `python3 -I <skill>/scripts/diseno.py --carpeta <carpeta>` · Carpeta: …») y después escribe los comandos como `diseno.py <comando>`; agrega «Escribe cada comando completo…» (en zsh, una variable no se separa en palabras) y «No leas estado.md ni diseno.json». Todos traen la ruta absoluta de `SKILL.md` («Reglas de hb-design: …»). Los comandos para el dueño (`decidir` en el modo guiado, sus tareas) y los campos `comando` del JSON van completos, con `cd <raíz> &&`.
- **Sin registro todavía,** el paso es la sesión 0: `texto` empieza con `Usa hb-design: <pedido del usuario, tal cual>` y `texto_autonomo` es el del modo autónomo. Si el usuario pidió el modo autónomo, pide `siguiente --json --modo autonomo`: `texto` ya es el autónomo y `requiere_persona` es `false` (vale hasta que `brief` registra el modo).

### El ciclo

Pide el paso, lanza lo que dice (los subagentes en primer plano, los que corren juntos en un mismo mensaje), espera a que terminen todos y vuelve a pedirlo. Cada subagente lee las reglas de [SKILL.md](../SKILL.md) y la referencia que nombra su texto (con su ruta absoluta), hace solo su paso, nunca corre `decidir` ni hace commit ni push, y devuelve un resumen corto: estado, lo registrado con sus IDs, la salida de `cerrar`, `revision`, `juicio` o `tarea`, los supuestos y el bloqueo. **No pega `siguiente`**: el paso lo pide el orquestador.

- **Salida corta.** Los comandos que registran (`fuente`, `tarea`, `auditar`, `heuristica`, `hallazgo`, `brief`) imprimen una línea. Los que mueven el flujo terminan, en el modo autónomo, con «· El orquestador sigue con `siguiente --json`.».
- **Varios a la vez.** El autor y una tarea pueden escribir en el registro al mismo tiempo: `diseno.py` lo bloquea en cada comando (`.diseno.lock`), así que no se pisan, y los IDs pueden saltar.
- **`siguiente` no sabe qué está corriendo.** Pídelo solo cuando terminen todos los del paso anterior.
- **`--carpeta` y `--proyecto`** valen antes o después del comando.
- **Cada comando, completo.** zsh no separa las palabras de una variable (ni `$cmd` ni `set -- $par` en un bucle de colores: usa `${=par}` o escribe los valores): escribe el comando entero o usa una función, `D(){ python3 -I <skill>/scripts/diseno.py "$@" --carpeta <carpeta>; }`.
- **Para leer sin cambiar nada:** `listar fuentes|tareas|hallazgos|revisiones|decisiones|supuestos|auditoria [--sesion …] [--json]` (con fuentes, también `--ids S-1,S-4` y `--tipo`; con `--sesion N`, también las citadas en los entregables de esa sesión, marcadas «citada»), `listar tokens [--tema claro|oscuro]` (la lista plana `ruta=valor` resuelta) y `listar juez --puerta <n>` (un resumen con los textos largos recortados, `--detalle` para todo; sin repetir los criterios, que trae el texto del juez, ni las devoluciones ya corregidas). Nunca leas `diseno.json`.

## Aplicar las tareas

Por defecto, **hb-design propone**: las tareas quedan en `tareas.md` y el dueño se las da a hb-implement (`tipo: tareas`). Si el dueño lo autoriza (`brief --aplicar tareas`), el orquestador las aplica en la sesión 4, **una por subagente**, primero la integración de los tokens y después por urgencia ([aplicacion.md](aplicacion.md)). Cada subagente usa la skill hb-implement sin commit ni push y termina con `tarea --hecha T-… --nota "…"` (que la revisa con el escaneo) o `tarea --no-aplicada T-… --nota "<motivo>"` (el orquestador no la vuelve a mandar). Las tareas de la auditoría se mandan cuando la 5 cierra; después, la 5 vuelve una vez a reverificar. Las del dueño (`--duenio`) nunca se mandan. **Las implementaciones van en serie**, una tarea por paso: todas trabajan en el mismo árbol de trabajo del proyecto, y dos a la vez se pisarían los archivos y los tests.

## Autonomía

El usuario lo pide **explícitamente** ("en modo autónomo", "sin paradas"). Es el modo orquestado con estos cambios:

1. **Ninguna pregunta.** La sesión 0 corre con `texto_autonomo`: registra lo que dice el pedido con `brief` y completa el resto con `brief --modo autonomo --supuestos` ([brief.md](brief.md#modo-autónomo-los-supuestos)).
2. **Nadie se detiene después.** Lo que falta queda como supuesto (después de la 0, `supuesto --clave … --valor … --motivo …`) o como herramienta ausente, y sin dato nunca cuenta en contra.
3. **Las puertas las decide el juez:** con `tipo: decision`, corre `pasos[0].comando` y vuelve a pedir el paso. Un reciclaje se aplica una vez por sesión en cada puerta.
4. **`decidir` solo acepta `--juez`** en este modo, y la carpeta no se versiona salvo que el pedido lo diga (`--versionar no`: `<carpeta>/.gitignore` con `*`).
5. **Las tareas no se aplican** salvo que el pedido lo diga (`--aplicar tareas`): sin eso, el flujo se detiene en `tipo: tareas` y el mensaje final lista las tareas para hb-implement.
6. **Termina** en `fin` (`terminado` o `pausado`). El mensaje final lleva el recorrido por las puertas, la dirección elegida, los supuestos que el dueño puede confirmar, los hallazgos abiertos y las rutas de `tablero.html` y `reporte.html`.
