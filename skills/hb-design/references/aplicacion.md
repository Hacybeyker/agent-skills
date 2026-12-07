# Aplicación (sesión 4)

**Líder técnico con hb-implement**, en el modelo intermedio, **una tarea por subagente**. El diseño llega al código solo a través de las tareas de `tareas.md`: **hb-design nunca modifica la app por sí sola**. No pasa por el revisor: cada tarea la verifica `tarea --hecha` con el escaneo del código, y la auditoría de la sesión 5 mide el resultado.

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

## Cada tarea

El subagente (o el chat del dueño) usa **hb-implement** con el texto de la tarea: lee el `AGENTS.md` del proyecto y su perfil `hb-stack-*`, implementa con tests y corre el DoD, **sin commit ni push**. La especificación está en `components/` y `screens/`: el texto de la tarea la nombra. Reglas que hb-implement cumple con el diseño:

- Los colores, tamaños, espacios, radios y duraciones salen de la traducción de los tokens, **nunca fijos en el código**: el escaneo los cuenta.
- Los estados de la especificación (vacío, cargando, error, deshabilitado) se implementan todos.
- El foco visible, los objetivos táctiles del mínimo de la plataforma y el movimiento reducido, como dice la sección de accesibilidad de cada componente.

Termina con uno de estos:

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py tarea --hecha T-2 --nota "Pantalla Inicio con sus estados; usa los tokens de tokens.css" --archivos src/pages/inicio.tsx,src/components/lista.tsx
cd <raíz> && python3 -I <skill>/scripts/diseno.py tarea --no-aplicada T-5 --nota "La pantalla depende de un servicio que todavía no existe"
```

- **`--hecha`** vuelve a escanear los archivos de la tarea (los de `--archivos` o los de la tarea) y verifica: dice si quedan **colores fijos** fuera de la traducción de los tokens y cuántas referencias a tokens hay. Si quedan colores fijos, el subagente los corrige o explica en la nota por qué quedan (por ejemplo, el color de un logotipo).
- **`--no-aplicada`** lleva el motivo en `--nota` y deja la tarea para el dueño o para otra pasada: el orquestador no la vuelve a mandar. La auditoría la verá como pendiente.
- El commit lo hace el dueño (o `hb-commit`, si lo pide).

La 4 no se cierra con `cerrar` (el script lo rechaza y lo explica): cuando no queda ninguna tarea por aplicar, `siguiente` abre la **sesión 5**. Las tareas `--no-aplicada` y las que se crean durante la auditoría no bloquean la 4 ni la 5. Si una puerta recicla la 3, las tareas nuevas se aplican antes de volver a auditar; las que ya estaban hechas siguen hechas. Si se reabre la 2 después de integrar los tokens, al cerrarla el script crea una tarea «Vuelve a integrar» los tokens.
