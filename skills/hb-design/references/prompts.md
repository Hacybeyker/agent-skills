# Prompts listos para copiar

Para el usuario, no para el agente. Cada caso dice dónde va (un chat nuevo, con el modelo que conviene, o la terminal) y trae, en un bloque aparte, el texto para pegar: **copia solo el bloque**. Lo que va entre `<>` se completa.

- **Después del primer pedido, solo pegas lo que imprime `diseno.py siguiente`:** cada paso termina con el que sigue, con el texto de cada chat (autor, revisor o juez) o el comando completo. También queda en «Siguiente paso» de `estado.md`.
- **Cada paso va en un chat nuevo.** Cada paso del agente reenvía todo el chat, y el revisor y el juez no pueden leer el del autor. La excepción es el modo orquestado: un solo chat, pero cada paso corre en un subagente con su propio contexto.
- **Modelo:** `siguiente` dice el de cada chat: Opus 5.5 (alto) para el brief, la dirección, los componentes y el juez; Sonnet 5.5 (medio) para los tokens, cada tarea, la auditoría y el revisor; Haiku 5.5 (bajo) para el orquestador.
- **La carpeta** es `design/` en la raíz del proyecto. Para usar otra, agrega a `AGENTS.md` una sección `## Diseño` con la línea `Carpeta: <ruta>` ([abajo](#cambiar-la-carpeta)).
- **Cada texto termina con «No hagas commit ni push.»** La skill ya lo dice; la línea explícita evita sorpresas.

## Empezar

Todas las preguntas van al inicio, en la sesión 0 y en una sola tanda. Cuanto más traiga tu pedido, menos te pregunta.

### Modo guiado

Decides tú en cada puerta (la dirección y la auditoría), con el juicio del juez delante.

**Dónde:** chat nuevo, abierto en la raíz del proyecto · Opus 5.5, esfuerzo alto

```text
Usa hb-design: diseña la app de <ruta absoluta del proyecto>.
- Qué es y para quién: <…>
- Tono: <tres adjetivos>; no debe parecer <…>
- Referencias que me gustan: <qué te gusta y de dónde, o "ninguna">
- Plataformas: <web, android, ios>
- Pantallas: <inicio, detalle, carrito…>
- Restricciones: <colores o logotipo que ya existen, tipografías con licencia, o "ninguna">
- Aplicar las tareas: <sí, con hb-implement | no, solo proponerlas>
- Modo guiado: yo decido cada puerta.
No hagas commit ni push.
```

El agente pregunta lo que falte en una sola tanda, registra el brief y termina con el paso de la sesión 1 (dirección visual).

### Modo orquestado (un solo chat)

Como el guiado, pero un orquestador lanza cada sesión como un subagente y se detiene en cada puerta para que decidas en tu terminal. Necesita una herramienta con subagentes (Claude Code los tiene).

**Dónde:** chat nuevo · Haiku 5.5, esfuerzo bajo. **Ábrelo** desde la raíz del proyecto: `cd <raíz> && claude --model claude-haiku-5-5 --effort low`.

```text
Usa hb-design en modo orquestado con la app de <ruta absoluta>: <el mismo pedido del modo guiado>. Lanza los subagentes siempre en primer plano, los que corren juntos en un mismo mensaje, y no cierres tu turno mientras corre uno. No hagas commit ni push.
```

En cada puerta te muestra el juicio y los comandos de `decidir`, el del juez primero, y se detiene. Corre el que elijas en tu terminal ([abajo](#decidir-la-puerta-1-en-la-terminal)) y escribe en el mismo chat:

```text
Continúa. No hagas commit ni push.
```

### Modo autónomo

El juez decide cada puerta y nadie se detiene por un dato: lo que falte queda en «Supuestos sin confirmar» de `proyecto.md`, para que lo confirmes al final.

**Dónde:** chat nuevo · Haiku 5.5, esfuerzo bajo, abierto como el orquestado

```text
Usa hb-design en modo autónomo con la app de <ruta absoluta>: <qué es, para quién, el tono y las pantallas, si los sabes>. Sin preguntas: lo que falte va como supuesto. <Si quieres que aplique el diseño: Aplica las tareas con hb-implement (brief --aplicar tareas).> Lanza un subagente por sesión con su modelo, en primer plano, y aplica el veredicto del juez en cada puerta (decidir --juez), nunca otro decidir. No hagas commit ni push.
```

Termina con el recorrido por las puertas, la dirección elegida, los supuestos que puedes confirmar, los hallazgos abiertos y las rutas del tablero y del reporte. Sin `--aplicar tareas`, se detiene con las tareas listas para hb-implement.

## Seguir

### Con `estado.md`

**Dónde:** chat nuevo · el modelo y el esfuerzo que diga «Siguiente paso» de `estado.md`

```text
Sigue hb-design con <ruta absoluta>/design/estado.md. No hagas commit ni push.
```

El revisor y el juez tienen su propio texto, también en `siguiente`: siempre en un chat aparte del autor.

### Retomar en modo orquestado o autónomo

**Dónde:** chat nuevo · Haiku 5.5, esfuerzo bajo

```text
Sigue hb-design con <ruta absoluta>/design/estado.md en modo <orquestado|autónomo>. Lanza los subagentes siempre en primer plano, los que corren juntos en un mismo mensaje, y no cierres tu turno mientras corre uno. No hagas commit ni push.
```

### Ver por dónde va

**Dónde:** terminal, sin chat

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py estado
```

## Decidir la puerta 1 en la terminal

**Dónde:** terminal, sin chat. Abre antes `design/directions/tablero.html` en el navegador: las direcciones lado a lado, en claro y oscuro. `diseno.py siguiente` trae el juicio y los comandos completos, el del juez primero; el agente nunca los corre en el modo guiado.

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py decidir --puerta 1 --juez
```

Para elegir otra dirección que la del juez (queda como decisión tuya, con su motivo):

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py decidir --puerta 1 --elegir <a|b|c> --motivo "<por qué prefieres esta>"
```

Para pedir direcciones nuevas o detenerte: `--reciclar 1 --motivo "…"` o `--pausar --motivo "…"`. La puerta 2 se decide igual, con `--seguir`, `--reciclar <2|3|5>` o `--pausar`. Para deshacer una decisión:

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py decidir --puerta 1 --reabrir
```

## Aplicar las tareas

Las tareas quedan en `design/tareas.md`. Si no autorizaste `--aplicar tareas`, hazlas tú con la skill hb-implement, una por chat (también las que deja la auditoría: después, la 5 vuelve una vez a reverificarlas). Las de «Para el dueño» (`--duenio`) son contenido que solo tú puedes dar, como fotos o textos legales:

**Dónde:** chat nuevo, en el repo de la app

```text
Implementa T-1 de <ruta absoluta>/design/tareas.md, con la especificación que nombra. Al terminar, márcala con diseno.py tarea --hecha T-1 --nota "<qué hiciste>". No hagas commit ni push.
```

Para que el orquestador las aplique de aquí en adelante:

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py brief --aplicar tareas --motivo "<por qué>"
```

## Solo auditar un proyecto que ya tiene UI

hb-design no audita sin registro: arranca igual por la sesión 0, con un brief mínimo, y la identidad actual puede ser una de las direcciones.

**Dónde:** chat nuevo · Opus 5.5, esfuerzo alto

```text
Usa hb-design: audita el diseño de la app de <ruta absoluta>, que ya tiene UI. Brief mínimo: <qué es y para quién>; plataformas <…>; pantallas <las que existen>. La identidad actual es una de las direcciones (léela del código). No hagas commit ni push.
```

## Corregir algo ya aprobado

**Dónde:** chat nuevo · el modelo de la sesión que lo dijo

```text
Sigue hb-design con <ruta absoluta>/design/estado.md: <qué está mal, dónde y cómo lo sabes>. Reabre la sesión que lo dijo (reabrir --sesion <n> --motivo "…") y corrígelo. No hagas commit ni push.
```

## Cambiar la carpeta

Por defecto, `design/` en la raíz del proyecto. Para otra, agrega a `AGENTS.md` del proyecto, antes de empezar:

```markdown
## Diseño

Carpeta: docs/diseno
```

La ruta es relativa a la raíz o absoluta. `--carpeta <ruta>` en un comando manda sobre todo.

## Una consulta rápida

**Dónde:** terminal, sin chat. No necesita registro:

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py contraste --colores "#55524d" "#ffffff"
```
