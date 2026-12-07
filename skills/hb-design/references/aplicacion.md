# Aplicación (sesión 4)

**Líder técnico con hb-implement**, en el modelo intermedio, **una tarea por subagente**. El diseño llega al código solo a través de las tareas de `tareas.md`: **hb-design nunca modifica la app por sí sola**. No pasa por el revisor: cada tarea la revisa `tarea --hecha` con el escaneo del código, y la auditoría de la sesión 5 mide el resultado.

## Quién aplica

| Brief | Quién | Cómo |
| --- | --- | --- |
| `--aplicar no` (por defecto, y el supuesto del modo autónomo) | El dueño | `siguiente` da el paso `tareas`: el dueño le pide cada una a hb-implement en su chat y, al terminar, la marca con `tarea --hecha` |
| `--aplicar tareas` | El orquestador | Manda cada tarea a un subagente con hb-implement (`siguiente --json` da `tipo: implementacion` o el paso dentro de `pasos`) |

Para autorizarlo después de la sesión 0:

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py brief --aplicar tareas --motivo "<por qué>"
```

## El orden

1. **La integración de los tokens** primero (la creó `cerrar --sesion 2`): copiar `tokens/generated/` al proyecto y conectar el tema claro y oscuro. Las demás tareas la usan.
2. Los **componentes compartidos** antes que las pantallas que los usan.
3. Las **pantallas**, por urgencia.

`siguiente` las entrega en este orden y `tareas.md` las lista igual («Por aplicar (en este orden)»).

Una tarea con `--duenio` es contenido que solo puede dar el dueño (fotos reales, textos legales): no va a hb-implement, no bloquea ninguna sesión y queda en `tareas.md` bajo «Para el dueño» (el mensaje final la recuerda).

## Cada tarea

El subagente (o el chat del dueño) usa **la skill hb-implement** con el texto de la tarea (el paso no trae su ruta: el agente la tiene instalada): lee el `AGENTS.md` del proyecto y su perfil `hb-stack-*`, implementa con tests y corre el DoD, **sin commit ni push**. La especificación está en `components/` y `screens/`: el texto de la tarea la nombra. Reglas que hb-implement cumple con el diseño:

- Los colores, tamaños, espacios, radios y duraciones salen de la traducción de los tokens, **nunca fijos en el código**: el escaneo los cuenta.
- Los estados de la especificación (vacío, cargando, error, deshabilitado) se implementan todos.
- El foco visible, los objetivos táctiles del mínimo de la plataforma y el movimiento reducido, como dice la sección de accesibilidad de cada componente.
- **Nunca edita la carpeta del diseño** (`tokens/`, `components/`, `screens/`) **ni corre `reabrir`**: si la especificación o los tokens están mal, lo dice en la nota de `tarea --hecha`; la auditoría lo registra como hallazgo (`hallazgo --sesion-afectada 2|3`) y decide el juez.
- **Las notas del revisor de la 3** (si aprobó con notas) vienen como contexto en las tareas de componentes y pantallas (no en la de los tokens): son sobre la especificación, que la 4 no edita; manda la especificación y, si una nota toca lo implementado, se anota en la nota de `tarea --hecha`.

Termina con uno de estos:

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py tarea --hecha T-2 --nota "Pantalla Inicio con sus estados; usa los tokens de tokens.css" --archivos src/pages/inicio.tsx,src/components/lista.tsx
cd <raíz> && python3 -I <skill>/scripts/diseno.py tarea --no-aplicada T-5 --nota "La pantalla depende de un servicio que todavía no existe"
```

- **`--hecha`** revisa con el escaneo los archivos de la tarea (los de `--archivos` o los de la tarea; sin ninguno, el proyecto): dice si quedan **colores fijos** fuera de la traducción de los tokens y cuántas referencias a tokens hay, con el mismo conteo que `auditar --codigo` y cada archivo excluido con su motivo (por ejemplo, «tokens.css: generado por hb-design, excluido»). `--archivos` va relativo a la raíz del proyecto (una ruta absoluta dentro de él se convierte); un archivo que ya no existe se toma como borrado a propósito. Si quedan colores fijos, el subagente los corrige o explica por qué quedan (por ejemplo, el color de un logotipo) con `tarea --id T-… --nota "…"`, que se suma a la nota; un recurso de contenido (los vectores de una foto de ejemplo) sale del escaneo con `auditar --excluir <ruta o patrón> --motivo "…"`. Los íconos del lanzador (`res/mipmap*/ic_launcher*`, `res/drawable*/ic_launcher*`) y los colores totalmente transparentes no cuentan nunca. Avisa (⚠) también si un archivo de `--archivos` no cambió desde que se creó la tarea, y si un archivo de `directions/`, `tokens/`, `components/` o `screens/` cambió después de cerrar su sesión, con el `hallazgo --sesion-afectada` que corresponde. Ese aviso queda en el registro: sale en `siguiente --json` (`avisos`), en el texto de la 5 y en `listar juez`, para que decida el juez.
- **`--no-aplicada`** lleva el motivo en `--nota` y deja la tarea para el dueño o para otra pasada: el orquestador no la vuelve a mandar. La auditoría la verá como pendiente.
- El commit lo hace el dueño (o `hb-commit`, si lo pide).

La 4 no se cierra con `cerrar` (el script lo rechaza y lo explica): cuando no queda ninguna tarea por aplicar, `siguiente` abre la **sesión 5**. Las tareas `--no-aplicada` y las del dueño no bloquean nada. Las que crea la auditoría no bloquean la 4 ni el cierre de la 5: se aplican **después de cerrar la 5** (con `--aplicar tareas`, el orquestador; sin él, el dueño), y entonces la 5 se reabre **una vez** para reverificar lo que tocaron antes de ir al juez ([auditoria.md](auditoria.md#reverificación)). Si una puerta recicla la 3, las tareas nuevas se aplican antes de volver a auditar; las que ya estaban hechas siguen hechas. Si se reabre la 2 después de integrar los tokens, al cerrarla el script crea una tarea «Vuelve a integrar» los tokens, con los tokens que cambiaron desde la integración anterior.
