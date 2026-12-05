# Prompts listos para copiar

Para el usuario, no para el agente. Cada caso dice dónde va (un chat nuevo, con el modelo que conviene, o la terminal) y trae, en un bloque aparte, el texto para pegar: **copia solo el bloque**. Lo que va entre `<>` se completa.

- **Después del primer pedido, solo pegas lo que imprime `producto.py siguiente`:** cada paso termina con el que sigue, con el texto de cada chat (autor, revisor o juez) o el comando completo. También queda en "Siguiente paso" de `estado.md`.
- **Cada paso va en un chat nuevo.** Cada paso del agente reenvía todo el chat, y uno que encadena sesiones cuesta varias veces más. Además, el revisor y el juez no pueden leer el chat del autor. La excepción es el modo orquestado (abajo): un solo chat, pero cada paso corre en un subagente con su propio contexto.
- **Modelo:** `siguiente` dice el de cada chat, con su esfuerzo: Opus 5.5 (alto) para el encargo, legal, el caso de la oportunidad, el diseño, el pre-mortem, el PRD y el juez; Sonnet 5.5 (medio) para las líneas 1a a 1d, la 1h y el revisor; Haiku 5.5 (bajo) para el orquestador. Con otra herramienta, cámbialos con `producto.py modelos` ([modelos.md](modelos.md)).
- **La carpeta** es `product/` dentro de la carpeta donde abres el chat. Para usar otra, agrégala al pedido ("en la carpeta `docs/producto`") o anótala en `AGENTS.md`: una sección `## Producto` con la línea `Carpeta: docs/producto`.
- **Cada texto termina con "No hagas commit ni push."** La skill ya lo dice; la línea explícita evita sorpresas.

## Empezar

Todas las preguntas del encargo van al inicio, en la sesión 0 y en una sola tanda. Cuanto más traiga tu pedido, menos te pregunta. En el modo autónomo no te pregunta nada: lo que falte lo elige el jefe de producto y queda en "Supuestos sin confirmar" de `00-idea.md`, para que lo confirmes al final.

### Una idea nueva, modo guiado

Decides tú cada puerta, con el juicio del juez delante.

**Dónde:** chat nuevo · Opus 5.5, esfuerzo alto

```text
Usa hb-product: tengo una idea de app. <Qué problema resuelve, para quién y cómo lo resuelven hoy>.
- Plataformas, países, idiomas y tiendas: <…>
- Semanas para construir el MVP: <n>
- Objetivo: <un ingreso pasivo pequeño, un negocio o un servicio a clientes propios>; vale la pena desde <ingreso neto al mes, o "sin meta">
- Mis ventajas: <clientes, audiencia, marca, canal, conocimiento local, otras apps desde donde promocionar, o "ninguna">
- Costos fijos al mes: <cuenta de desarrollador, servidor, dominio; 0 si no tengo>
- Soy <persona natural o empresa> y resido en <país>
- Formas de ingreso que acepto: <…>; las que no quiero: <…>
- Lo que no debe ser: <…>; lo que no cuenta en contra: <por ejemplo, el backend o el mantenimiento>
- Modo guiado: yo decido cada puerta.
No hagas commit ni push.
```

El agente pregunta lo que falte en una sola tanda, crea la carpeta y termina con los seis chats de la investigación. Muchos competidores no descartan la idea, y una idea que no existe todavía tampoco: la investigación busca cómo diferenciarse o trabaja por analogía.

### Una idea nueva, modo autónomo

El juez decide cada puerta, nadie se detiene por un dato y el orquestador lanza cada paso como un subagente ([orquestacion.md](orquestacion.md)). Necesita una herramienta con subagentes (Claude Code los tiene).

**Dónde:** chat nuevo · Haiku 5.5, esfuerzo bajo (es el orquestador). **Ábrelo** desde la carpeta donde vivirá `product/`: `cd <raíz> && claude --model claude-haiku-5-5 --effort low`.

```text
Usa hb-product en modo autónomo: <qué problema resuelve, para quién y cómo lo resuelven hoy, o "la descripción está en <ruta absoluta del archivo>">.
- Plataformas, países, idiomas y tiendas: <…>
- Semanas para construir el MVP: <n>
- Objetivo: <un ingreso pasivo pequeño, un negocio o un servicio a clientes propios>; vale la pena desde <ingreso neto al mes, o "sin meta">
- Mis ventajas: <…, o "ninguna">
- Costos fijos al mes: <…; 0 si no tengo>
- Soy <persona natural o empresa> y resido en <país>
- Formas de ingreso que acepto: <…>; las que no quiero: <…>
- Lo que no debe ser: <…>; lo que no cuenta en contra: <…>
- Descartes: <el juez descarta solo | si el juez descarta, deja la idea pausada para que yo la revise>.
Sin preguntas: lo que falte va a Supuestos sin confirmar. En cada puerta aplica el veredicto del juez con decidir --juez, nunca otro decidir. Lanza los subagentes siempre en primer plano, los que corren juntos en un mismo mensaje, y no cierres tu turno mientras corre uno. Al terminar, pon arriba el recordatorio de /cost con su comando armado. No hagas commit ni push.
```

Solo se detiene por un error o si la descripción no trae ni el problema ni el usuario. Al terminar te da el recorrido por las puertas, los supuestos que puedes confirmar, los avisos de "revisar con un abogado" y el lugar de la idea en la cartera. Un descarte del juez se deshace con `reabrir` (abajo).

### Una idea nueva desde un solo chat, modo guiado (orquestado)

Como el modo autónomo, pero la sesión 0 te pregunta en el mismo chat y el orquestador se detiene en cada puerta: decides tú en tu terminal.

**Dónde:** chat nuevo · Haiku 5.5, esfuerzo bajo, abierto como arriba

```text
Usa hb-product en modo orquestado: <el mismo pedido del modo guiado, con sus respuestas>. Lanza los subagentes siempre en primer plano, los que corren juntos en un mismo mensaje, y no cierres tu turno mientras corre uno. En cada parada, pon arriba el recordatorio de /cost con su comando armado. No hagas commit ni push.
```

En cada puerta te muestra el juicio y los comandos de `decidir`, el del juez primero, y se detiene. Corre el que elijas en tu terminal y escribe en el mismo chat:

```text
Continúa. No hagas commit ni push.
```

## Seguir

### Con `estado.md`

**Dónde:** chat nuevo · el modelo y el esfuerzo que diga "Siguiente paso" de `estado.md`

```text
Sigue hb-product con <ruta absoluta>/product/estado.md. No hagas commit ni push.
```

Si hay varios pasos en paralelo, copia el texto que imprime `producto.py siguiente` para cada uno, cada uno en su chat. Tiene esta forma:

```text
Sigue hb-product con <ruta absoluta>/product/estado.md: sesión 1c · Demanda. Tu rol: Analista de mercado (references/equipo.md). No hagas commit ni push.
```

El revisor y el juez tienen su propio texto ("Usa hb-product como revisor…", "Usa hb-product como juez…"), también en `siguiente`: siempre en un chat aparte del autor.

### Retomar en modo orquestado o autónomo

**Dónde:** chat nuevo · Haiku 5.5, esfuerzo bajo

```text
Sigue hb-product con <ruta absoluta>/product/estado.md en modo <orquestado|autónomo>. Lanza los subagentes siempre en primer plano, los que corren juntos en un mismo mensaje, y no cierres tu turno mientras corre uno. En cada parada, pon arriba el recordatorio de /cost con su comando armado. No hagas commit ni push.
```

Si el chat se quedó quieto con un subagente que ya terminó:

```text
Continúa en modo orquestado: anota el consumo de los subagentes que terminaron y sigue el ciclo. No hagas commit ni push.
```

Para pasar una idea de un modo al otro: `criterio --clave modo --valor <guiado|autonomo> --motivo "<por qué>"`.

### Ver por dónde va

**Dónde:** terminal, sin chat

```bash
cd <raíz> && python3 -I <skill>/scripts/producto.py estado --carpeta product
```

## Decidir en una puerta (modo guiado)

**Dónde:** terminal, sin chat. `producto.py siguiente` trae el juicio del juez (el veredicto, la rúbrica y el fundamento) y los comandos completos, el del juez primero; el agente nunca los corre ([puertas.md](puertas.md)).

```bash
cd <raíz> && python3 -I <skill>/scripts/producto.py decidir --puerta 1 --juez --carpeta product
```

Para decidir distinto del juez, la opción que elijas (`--seguir`, `--reciclar <sesión>`, `--pausar` o `--descartar "<motivo>"`) con `--motivo`; queda registrada como decisión tuya contra el juez:

```bash
cd <raíz> && python3 -I <skill>/scripts/producto.py decidir --puerta 1 --seguir --motivo "<por qué decides distinto del juez>" --carpeta product
```

Para volver a mirar la puerta sin decidir, o deshacer una decisión:

```bash
cd <raíz> && python3 -I <skill>/scripts/producto.py puerta --n 1 --carpeta product
```

```bash
cd <raíz> && python3 -I <skill>/scripts/producto.py decidir --puerta 1 --reabrir --carpeta product
```

## Reevaluar ideas viejas

Las ideas de hb-product 0.2.0 se reevalúan con las reglas de hoy, sin perder lo investigado ([puertas.md](puertas.md#migración)).

**Dónde:** terminal, sin chat. Primero, pásalas al formato nuevo: la activa y las archivadas de una carpeta, o todas las que haya bajo tu carpeta de ideas:

```bash
cd <raíz> && python3 -I <skill>/scripts/producto.py migrar --carpeta product
```

```bash
cd <raíz> && python3 -I <skill>/scripts/producto.py migrar --raiz <carpeta con tus ideas>
```

Las archivadas salen como «Por reevaluar» en el tablero. Para reevaluar una (sin otra idea activa en esa carpeta):

```bash
cd <raíz> && python3 -I <skill>/scripts/producto.py reabrir --idea <nombre> --carpeta product
```

Completa el encargo que la sesión 0 de 0.2.0 no preguntaba (las opciones entre corchetes, si aplican) y sigue con `estado.md` ([arriba](#con-estadomd)):

```bash
cd <raíz> && python3 -I <skill>/scripts/producto.py encargo --objetivo <ingreso-pequeno|negocio|servicio-clientes> --persona <natural|empresa> --residencia <país> --costos-fijos <monto> [--ventajas "<…>"] [--ingresos-aceptados "<…>"] [--ingresos-vetados "<…>"] [--no-cuenta "<…>"] --motivo "migración" --carpeta product
```

## Pedidos puntuales

### Cambiar un criterio o el encargo después de la sesión 0

**Dónde:** terminal, sin chat. Queda registrado y el juez lo ve.

```bash
cd <raíz> && python3 -I <skill>/scripts/producto.py criterio --clave prioridad_baja --valor 10 --motivo "<por qué>" --carpeta product
```

```bash
cd <raíz> && python3 -I <skill>/scripts/producto.py encargo --ventajas "<…>" --motivo "<por qué>" --carpeta product
```

### Aportar reseñas en CSV

**Dónde:** el chat de la sesión 1b (o el de una 1b reciclada). Sirve cuando el agente no puede leer las reseñas de una tienda.

```text
Te paso reseñas exportadas de <app> en <tienda>: <ruta absoluta del CSV>. Regístralas como fuente y léelas con producto.py resenas. No hagas commit ni push.
```

El CSV necesita una columna de texto o de estrellas; la de fecha y la de idioma ayudan. Las columnas de autor nunca se leen.

### Elegir el modelo o la herramienta

**Dónde:** terminal, sin chat

```bash
cd <raíz> && python3 -I <skill>/scripts/producto.py modelos --herramienta claude --carpeta product
```

Con `--intermedio "<modelo>"`, `--alto "<modelo>"` y `--economico "<modelo>"` cambias los nombres ([modelos.md](modelos.md)).

### Anotar el costo

**Dónde:** terminal, sin chat. Opcional, al cerrar cada chat:

```bash
cd <raíz> && python3 -I <skill>/scripts/producto.py consumo --sesion <id> --costo '<USD>' --carpeta product
```

El revisor anota con `--rol revisor` y el juez con `--rol juez --sesion P<n>`. Con un orquestador: `--sesion orquestador --incluye <las sesiones que lanzó ese chat> --chat <id>` y el total que muestre `/cost`, sin `--tokens`; el orquestador te da el comando armado. Con GitHub Copilot CLI, `--creditos <AI Credits>` en vez de `--costo`.

### Guardar una idea para después, o recuperarla

**Dónde:** terminal, sin chat

```bash
cd <raíz> && python3 -I <skill>/scripts/producto.py archivar --motivo "<motivo>" --carpeta product
```

```bash
cd <raíz> && python3 -I <skill>/scripts/producto.py reabrir --idea <nombre> --carpeta product
```

Reabrir una idea que se pausó o se descartó en una puerta la vuelve a poner ante el juez, con lo ya investigado.

### Ver el reporte de una idea o el tablero de todas

**Dónde:** terminal, sin chat. El reporte (`reporte.html`, en la carpeta de la idea) se regenera solo al decidir, archivar y reabrir; para regenerarlo a mano, o el de una idea archivada:

```bash
cd <raíz> && python3 -I <skill>/scripts/producto.py reporte --idea <nombre> --carpeta product
```

El tablero reúne todas las ideas bajo una carpeta en `<carpeta>/index.html`, ordenadas por estado y, dentro de cada uno, por puntaje y confianza. Se regenera solo en la carpeta que fijas con `--raiz` (por ejemplo, en `nuevo`); para armarlo a mano:

```bash
cd <raíz> && python3 -I <skill>/scripts/producto.py tablero --raiz <carpeta con tus ideas>
```

### Construir una funcionalidad del PRD

**Dónde:** chat nuevo, en el repo de la app. Lo hace `hb-implement`, no hb-product.

```text
Implementa F-01 de <ruta absoluta>/product/04-prd.md: su historia y sus criterios de aceptación.
```

### Entender un concepto

**Dónde:** chat nuevo. Lo hace `hb-coach`.

```text
Explícame <RICE, Kano, HEART, Jobs To Be Done o PR/FAQ>: lo estoy usando en el PRD de mi app. Solo la duda, sin plan.
```
