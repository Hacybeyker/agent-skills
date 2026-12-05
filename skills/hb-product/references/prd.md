# PRD (sesión 4)

La hacen el **jefe de producto con el líder técnico**. Define el producto mínimo que se va a construir, con cada funcionalidad enlazada a su evidencia, su métrica y, si la tiene, su forma de ingreso. Después del PRD, legal escribe los documentos (4b, [legal.md](legal.md) · Documentos) y el juez califica la puerta 3.

## Presupuesto y lista de tareas

**Cuándo:** con la puerta 2 decidida como «seguir». **Sin búsquedas nuevas:** el PRD se arma con lo registrado.

1. Primera línea: `Sesión 4 · PRD · Jefe de producto (<motivo>)`.
2. `producto.py estado`, `tipo`, `diferenciador`, `ingresos` y `cumplimiento`. Lee `00-idea.md`, `01-sintesis.md`, `01-investigacion/factibilidad.md`, `02-valor.md`, `02-estrategia.md`, `02-cumplimiento.md` y `03-validacion.md`.
3. Lista las funcionalidades candidatas: el diferenciador principal, las básicas (Kano) y las fallas básicas de los competidores, las apuestas de diseño, lo que pone a prueba la hipótesis más riesgosa y lo que implementa cada forma de ingreso.
4. Define las métricas HEART (`M-01`…).
5. Completa la tabla de funcionalidades y corre `producto.py trazabilidad`: calcula el RICE y marca lo que falta.
6. Decide el MVP con el orden del RICE y el presupuesto de semanas, y vuelve a correr `trazabilidad`.
7. Historias con criterios de aceptación, plan de eventos, ingresos, **datos y SDKs**, checklist legal y estimación.
8. `producto.py cerrar --sesion 4`. Después la revisa el revisor ([equipo.md](equipo.md)), y con el PRD revisado empieza la 4b.

## La tabla de funcionalidades

`producto.py trazabilidad`, `cerrar --sesion 4` y el juez leen esta tabla: respeta las columnas.

| ID | Funcionalidad | MVP | Hallazgos | Diferenciador | Métrica | Alcance | Impacto | Semanas | Hipótesis | Ingreso |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F-01 | Plan de repaso hasta la fecha del examen | sí | H-VOZ-4, H-DEM-2 | D-2 | M-01 | 2000 | 2 | 2 | HIP-01 | — |
| F-02 | Guardar el progreso sin crear cuenta | sí | H-VOZ-1 | D-4 | M-02 | 2000 | 1 | 1 | — | — |
| F-03 | Pase hasta el examen, con el temario en PDF | sí | H-MON-2 | — | M-03 | 400 | 1 | 1 | HIP-02 | I-2 |
| F-04 | Temas de color | no | H-VOZ-5 | — | M-02 | 100 | 0,5 | 1 | — | — |

- **MVP:** «sí» o «no».
- **Hallazgos:** los que la justifican. Una funcionalidad sin hallazgo no tiene trazabilidad (`trazabilidad` la marca «sin hallazgo»). Una que materializa una apuesta de diseño cita los hallazgos del recorrido o del momento de donde salió (la ansiedad antes del examen, por ejemplo).
- **Diferenciador:** su ID (`D-…`), si la funcionalidad lo materializa.
- **Métrica:** el ID de la métrica HEART con la que se sabrá si funciona.
- **Alcance, Impacto y Semanas:** los datos del RICE.
- **Hipótesis:** el ID de la hipótesis que pone a prueba.
- **Ingreso:** el ID de la forma de ingreso que implementa (`I-…`, de la mezcla de la 2b).

### Qué entra siempre al MVP

- **El diferenciador principal.** Sin él, el MVP es otra app más: `trazabilidad` avisa si falta.
- **Las funcionalidades básicas** (Kano) y **las fallas básicas de los competidores** (`diferenciador --basica`), aunque sean fáciles de copiar: la app es mejor desde el primer día.
- **Lo que pone a prueba la hipótesis más riesgosa**, con su métrica y su umbral de `03-validacion.md`. En una idea nueva, eso y poco más: un MVP más chico, centrado en aprender.
- **Las apuestas de diseño que entran al MVP**, cada una con la métrica y el umbral que trae de la 2a como métrica HEART. Si cuestan pocas semanas, su riesgo es bajo.
- **Las correcciones del pre-mortem** que el juez dejó para el PRD.

### Lo que no entra, o entra con condiciones

- **Nada «no permitida» entra al MVP.** `cerrar --sesion 4` rechaza una funcionalidad del MVP que cite en Diferenciador o en Ingreso un elemento que la 2c marcó como «no permitida».
- **Lo que tiene condiciones entra con su condición como requisito:** cada condición de la 2c va al checklist legal y, si cambia la funcionalidad, a sus criterios de aceptación.

## RICE

`RICE = alcance × impacto × confianza ÷ esfuerzo`. Lo calcula `producto.py trazabilidad`:

- **Alcance:** usuarios al mes a los que les llega la funcionalidad, con la base del escenario de la 2b. Escríbelo sin separador de miles.
- **Impacto:** 3 (enorme), 2 (alto), 1 (medio), 0,5 (bajo) o 0,25 (mínimo).
- **Confianza:** no se escribe. Sale de la menor confianza de sus hallazgos: alta 100 %, media 80 %, baja 50 %.
- **Esfuerzo:** las semanas de la columna `Semanas`.

El RICE ordena, no decide: el diferenciador principal y las básicas entran aunque otra funcionalidad tenga más puntaje.

## Métricas HEART

Cinco dimensiones para medir la experiencia: felicidad, interacción, adopción, retención y éxito de la tarea. Elige las que digan si el producto funciona. Cada métrica necesita la dimensión, qué se mide y una meta con valor y plazo: sin las tres, `trazabilidad` la cuenta como sin definir.

| ID | Dimensión | Métrica | Meta |
| --- | --- | --- | --- |
| M-01 | Adopción | Usuarios nuevos que registran la fecha del examen. Mide HIP-01 | 40 % a los 60 días del lanzamiento; por debajo de 15 %, se rediseña el inicio |
| M-03 | Adopción | Ingreso neto al mes de la mezcla. Mide los ingresos | El caso base de los escenarios a los 90 días |

**El plan de medición** es un criterio de la puerta 3 (P3-3): cada riesgo que la puerta 2 dejó para medir después del lanzamiento (una hipótesis débil, una apuesta, los ingresos) tiene una métrica con su umbral. Nómbralo en la columna Métrica («Mide HIP-04», «Mide los ingresos») para que el juez lo encuentre.

## Historias y criterios de aceptación

Una por funcionalidad del MVP: «como <usuario>, quiero <acción>, para <beneficio>», con criterios en formato «dado …, cuando …, entonces …». Son lo que `hb-implement` va a recibir: tienen que poder probarse.

**Los cuenta el script.** Respeta la forma de la plantilla: un título con el ID (`### F-01`) y, debajo de `- **Criterios de aceptación:**`, una viñeta por criterio. `trazabilidad` dice cuáles del MVP no tienen.

## Plan de eventos de analítica

Los eventos que alimentan cada métrica: nombre, cuándo se envía, parámetros y a qué métrica sirve. Sin datos personales en los parámetros. Una métrica sin evento no se va a poder medir.

## Ingresos

Dónde y cuándo aparece cada forma de la mezcla (cada anuncio, compra, propina o aporte), qué queda siempre gratis y su estado legal de la 2c. Tiene que ser coherente con el valor agregado: si un diferenciador es «sin anuncios durante la práctica», el PRD dice cuántos anuncios hay y dónde.

## Datos y SDKs

Cada dato que la app recoge y cada SDK que integra (anuncios, analítica, pagos), **por su nombre**, con para qué y en qué funcionalidad. Si no recoge nada, una fila «ninguno». `cerrar --sesion 4` no cierra sin esta tabla, y la 4b la usa: la política de privacidad tiene que nombrar cada fila (`cumplimiento --privacidad`).

## Checklist legal

Cada requisito de la 1e y cada condición de la 2c, con su estado: **cumple**, **pendiente**, **no aplica** o **bloqueo**. Un pendiente se resuelve antes de publicar. Un bloqueo sin mitigación en todas las tiendas del objetivo es el motivo K1 ([legal.md](legal.md)).

## Estimación

Las semanas del MVP salen de la suma de la columna `Semanas` y se comparan con `presupuesto_semanas` (`trazabilidad` lo muestra), junto con la estimación de la 1h. Di los supuestos (una persona, qué stack, qué no cuenta por el encargo). Si no cabe, se recorta el MVP sin sacar el diferenciador principal ni lo legal. Si ni el MVP mínimo cabe, es el motivo K3 de la puerta 3.

## Después del PRD

La 4b escribe los documentos legales y el juez califica la puerta 3. La construcción no es parte de hb-product: se pide a `hb-implement` una funcionalidad a la vez, citando su ID («Implementa F-01 de product/04-prd.md»); las independientes pueden ir en paralelo, en ramas separadas.
