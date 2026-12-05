---
name: hb-product
description: 'Lleva una idea de app (Android, iOS, web o multiplataforma) desde un texto general hasta un producto definido y sustentado con evidencia pública, con un equipo de roles: investiga en paralelo competencia, usuarios, demanda, ingresos, legal y factibilidad; arma el caso de la oportunidad; diseña el valor agregado desde el recorrido del usuario; combina cualquier forma de ingreso permitida; revisa todo con legal; hace un pre-mortem; escribe el PRD y los documentos legales. Un revisor revisa cada sesión y un juez califica cada puerta, y solo descarta con un motivo y su evidencia; puede correr de forma autónoma de punta a punta. Úsala cuando el usuario quiera evaluar o definir una app nueva ("tengo una idea de app", "valida esta idea", "investiga el mercado de X", "cómo me diferencio de X", "arma el PRD de mi app", "sigue hb-product con estado.md", "/hb-product").'
license: MIT
compatibility: "Requiere un agente con búsqueda y lectura web, y Python 3.8+ (solo librería estándar). Opcional: herramientas de navegador para las páginas dinámicas. No instala ni configura nada en la máquina."
metadata:
  author: hacybeyker
  version: "0.3.0"
  category: flow
---

# hb-product

Lleva una idea de app, escrita en términos generales, hasta un **producto definido, con valor agregado, un negocio permitido y sustentado con evidencia pública**: investigación, caso de la oportunidad, valor agregado, ingresos, revisión legal, pre-mortem, PRD y documentos legales. Lo hace un **equipo de roles** (jefe de producto, analistas, diseñador, legal, líder técnico, abogado del diablo), con un **revisor** que revisa cada sesión y un **juez** que califica cada puerta ([equipo.md](references/equipo.md)).

- **Investigar no es validar.** Todo hallazgo es una hipótesis con su confianza. La validación con usuarios reales llega después del lanzamiento, con métricas.
- **Sin datos no es lo mismo que en contra.** Lo que falta se estima, con su confianza baja, y la nota no baja: solo la evidencia en contra la baja. Una idea se descarta solo con un motivo K1 a K6 y su evidencia ([puertas.md](references/puertas.md)).
- **Toda la data se usa.** Cada hallazgo lleva su implicación para el producto, y un entregable posterior la cita (`uso`).
- **El valor agregado se diseña**, no solo se busca en las quejas: el recorrido del usuario, sus momentos, lo que ninguna app tiene, otras categorías y las ventajas del dueño ([diferenciacion.md](references/diferenciacion.md)).
- **Cualquier forma de ingreso, combinadas**, cada una aprobada por legal en cada tienda y país ([ingresos.md](references/ingresos.md) y [legal.md](references/legal.md)).
- **No es** un generador de ideas ni reemplaza a `hb-implement`. No garantiza el éxito: reduce el riesgo de construir algo sin demanda, sin valor o fuera de las reglas.

## Lo que cuesta son los tokens

Cada sesión vive en **su propio chat** (o subagente) y pasa el trabajo por `estado.md`; lo determinista lo hace `scripts/producto.py` (registro de fuentes, confianza, cobertura, puntaje, escenarios, trazabilidad, rúbrica, motivos de descarte y el paso siguiente). Cada rol corre en el modelo de su nivel: el revisor en uno intermedio, el juez en uno alto y el orquestador en uno económico ([modelos.md](references/modelos.md)). Para el usuario, [prompts.md](references/prompts.md) tiene los textos listos para copiar.

## Reglas

1. **Evidencia o nada.** Cada afirmación clave lleva fuentes registradas con `producto.py fuente` (URL, **fecha de publicación real** o `--publicada desconocida`, tipo, línea y peldaño). Lo que no tiene fuente va como **⚠ Sin evidencia** o como **supuesto** con cómo se estimó ([evidencia.md](references/evidencia.md)).
2. **Triangulación y confianza las calcula el script.** Un hallazgo clave necesita 3 fuentes independientes y vigentes; en demanda e ingresos, una de tipo *medido*; en legal, cumplimiento y factibilidad, una fuente oficial basta. Puedes bajar una confianza con su motivo (`confianza`), nunca subirla.
3. **Cada hallazgo con su implicación:** `hallazgo … --implica "<qué hacemos con esto>"` o `--sin-implicacion "<por qué>"`; también después, con la sesión cerrada (`hallazgo --id H-… --implica …`). El revisor no aprueba una sesión sin eso, y el juez revisa que la data se use (R2).
4. **Ni la falta de datos, ni la confianza baja, ni el puntaje, ni la cantidad de competidores, ni la paridad con el rival, ni la meta de ingresos descartan.** El total del puntaje ordena la cartera: por debajo de la prioridad baja (12/25), la idea se pausa, no se descarta.
5. **Abogado del diablo con corrección.** El pre-mortem busca por qué fracasaría, con evidencia en contra, y propone la corrección; una hipótesis refutada sin corrección es el motivo K5 ([validacion.md](references/validacion.md)).
6. **Legal en tres etapas:** investiga (1e), revisa el diseño (2c: cada diferenciador y cada forma de ingreso, permitida, con condiciones o no) y escribe los documentos (4b: términos, privacidad y declaraciones, en lenguaje claro). Nada «no permitida» entra al MVP; la privacidad nombra cada dato y cada SDK del PRD. No reemplaza a un abogado: dice dónde hace falta uno ([legal.md](references/legal.md)).
7. **El encargo del dueño manda.** Su objetivo (un ingreso pequeño también es éxito), sus ventajas, sus costos, su situación legal y lo que no cuenta se preguntan en la sesión 0, **en una sola tanda**, y cada rol los respeta. Después solo cambian con `encargo … --motivo`.
8. **Los números los calcula `producto.py`:** confianza, cobertura, puntaje, factibilidad, escenarios con su ingreso neto, RICE y la evidencia de cada motivo de descarte. Tú interpretas: nunca haces cuentas por tu lado ni editas a mano los `.json`.
9. **Autor, revisor y juez nunca son el mismo chat.** El revisor y el juez leen los entregables y el registro, no el chat del autor, y no corrigen nada por su cuenta.
10. **La decisión de cada puerta:** en el **modo guiado** la toma el dueño, con el juicio delante (`decidir --seguir|--reciclar …|--pausar|--descartar "…"`; contra el juez, con `--motivo`). En el **modo autónomo** se aplica el veredicto del juez (`decidir --puerta <n> --juez`) y **nadie se detiene por un dato**: lo que falta va como supuesto explícito y se sigue. Ningún autor ni revisor corre `decidir`; el orquestador solo con `--juez`.
11. **Una sesión por chat, y al terminar te detienes**, con el traspaso en `estado.md`. Lo que no depende de otra sesión corre en paralelo. La excepción es el **modo orquestado** ([orquestacion.md](references/orquestacion.md)).
12. **Agnóstica y con cobertura.** La plataforma, el stack, los mercados, los idiomas y las tiendas salen de la sesión 0 (`objetivo`). No asumas Android, anuncios ni ningún país. Cada línea trae fuentes de cada mercado, idioma y tienda, o registra el vacío con su motivo (`vacio`).
13. **Privacidad y respeto.** Citas breves o parafraseadas, sin nombres de usuario. Nada de scraping que viole los términos de uso ni de saltar muros de pago. Diferenciarse no es copiar: nada de marcas, textos, íconos ni diseños de la competencia.
14. **Salidas acotadas.** Nunca vuelques páginas completas: cada fuente se resume en 3 líneas como máximo, y las reseñas de un CSV se leen con `resenas`. No leas `producto.py`: usa `--help` y lo que imprime.
15. **Siguiente paso siempre explícito.** Tu último paso es `producto.py siguiente`: pega su salida tal cual, como último bloque de tu respuesta y en un bloque de código.
16. **Lo cerrado se cambia por su camino:** la implicación de un hallazgo, con `hallazgo --id`; lo demás, como `propuesta` para la puerta, o lo pide el revisor (corrección) o el juez (reciclar).
17. **Comandos para el usuario:** uno por paso, en un bloque de código y empezando con `cd <ruta absoluta> && ...`. Los que imprime `producto.py` ya vienen así.
18. **Primera línea de cada sesión:** `Sesión <n> · <nombre> · <rol> (<motivo>)`, por ejemplo `Sesión 1c · Demanda · Analista de mercado (Siguiente paso de estado.md)`.
19. **Español neutro** (tú, no vos) en todo lo que escribas.
20. **Git:** no hagas commit ni push salvo que el usuario lo pida. Si la carpeta del producto queda dentro de un repo público, pregunta antes de versionarla.

## Sesiones

El rol de cada sesión y su modelo de fábrica los da `siguiente`; `producto.py modelos` los cambia ([modelos.md](references/modelos.md)). Todas las sesiones, menos la 0 y las que terminan en una puerta (1f, 3 y 4b), pasan por el revisor.

| Sesión | Rol | Lee | Hace | Entregable | Después |
| --- | --- | --- | --- | --- | --- |
| 0 · Encargo | Jefe de producto | Esta página | Entrevista en una sola tanda, `nuevo`, `encargo`, objetivo, criterios y el tipo provisional | `00-idea.md`, `criterios.md` | Las 6 líneas, en paralelo |
| 1a · Competencia y mercado | Analista de mercado | [investigacion.md](references/investigacion.md) | Matriz de competidores y sustitutos, **confirma el tipo** e intentos anteriores | `01-investigacion/competencia.md` | Revisor |
| 1b · Usuarios | Investigador de usuarios | Ídem | El recorrido, los momentos y lo que falta; reseñas, foros y redes | `01-investigacion/voz-del-usuario.md` | Revisor |
| 1c · Demanda | Analista de mercado | Ídem | Búsquedas, tendencia, estacionalidad y tamaño | `01-investigacion/demanda.md` | Revisor |
| 1d · Ingresos | Analista de negocio | Ídem y [ingresos.md](references/ingresos.md) | Todas las formas de ingreso, sus referencias y los costos | `01-investigacion/ingresos.md` | Revisor |
| 1e · Legal y cumplimiento | Legal | Ídem y [legal.md](references/legal.md) | Tiendas, leyes, contenidos de terceros y cada forma de ingreso por país | `01-investigacion/legal.md` | Revisor |
| 1h · Factibilidad | Líder técnico | Ídem · Factibilidad | Stack, dependencias, semanas del MVP mínimo (`factibilidad`) y costos | `01-investigacion/factibilidad.md` | Revisor |
| 1f · El caso de la oportunidad | Jefe de producto | [puntaje.md](references/puntaje.md) | Integra las líneas, la implicación de cada hallazgo, los huecos y el `puntaje` | `01-sintesis.md` | **Puerta 1** |
| 2a · Valor agregado | Diseñador y jefe de producto | [diferenciacion.md](references/diferenciacion.md) | Recorrido, momentos, diferenciadores con evidencia y apuestas de diseño | `02-valor.md` | Revisor |
| 2b · Ingresos y posicionamiento | Analista de negocio y marketing | [estrategia.md](references/estrategia.md) | La mezcla de ingresos (`ingresos`), `escenarios` con el neto, posicionamiento, Lean Canvas y PR/FAQ | `02-estrategia.md` | Revisor |
| 2c · Revisión legal del diseño | Legal | [legal.md](references/legal.md) | La matriz de cumplimiento (`cumplimiento`) | `02-cumplimiento.md` | Revisor |
| 3 · Pre-mortem | Abogado del diablo | [validacion.md](references/validacion.md) | Hipótesis críticas, evidencia en contra y su corrección | `03-validacion.md` | **Puerta 2** |
| 4 · PRD | Jefe de producto y líder técnico | [prd.md](references/prd.md) | MVP con RICE, historias, HEART, eventos, ingresos, datos y SDKs, y checklist legal | `04-prd.md` | Revisor |
| 4b · Documentos legales | Legal | [legal.md](references/legal.md) · Documentos | Términos, privacidad y declaraciones de las tiendas (`cumplimiento --privacidad`) | `04-legal/` | **Puerta 3** |

La 1a a la 1e y la 1h corren a la vez; la 2a y la 2b, también. Cada sesión se cierra con `producto.py cerrar --sesion <id>` (las que buscan, con `--busquedas` y `--lecturas`), que comprueba el entregable y lo mínimo registrado. La construcción se delega a `hb-implement`, una funcionalidad del PRD a la vez, citando su ID (`F-01`).

### Qué te toca

- **Con un `estado.md`** ("sigue hb-product con …/estado.md"): corre primero `producto.py siguiente --carpeta <carpeta>`. Haz el paso que nombra el pedido con el rol que te da; si no lo nombra y hay varios en paralelo, pregunta cuál.
- **Como revisor** ("revisa la sesión 1c de …"): sigue [equipo.md](references/equipo.md) · Revisor y registra con `revision`.
- **Como juez** ("juzga la puerta 1 de …"): `puerta --n <n>` muestra lo que el registro dice; sigue [equipo.md](references/equipo.md) · Juez y registra con `juicio`.
- **En modo orquestado o autónomo:** eres el orquestador; sigue [orquestacion.md](references/orquestacion.md) y decide con `siguiente --json`.
- **Sin `estado.md`:** es la sesión 0. **Con ideas de 0.2.0:** `migrar` las pasa al formato nuevo y `reabrir` reevalúa una archivada ([puertas.md](references/puertas.md) · Migración).
- **Solo una consulta** ("cómo me diferencio de X"): dilo en la primera línea y ofrece empezar por la sesión 0; no investigues sin registro.

### Sesión 0 · Encargo

1. Haz **todas las preguntas en una sola tanda**, sin repetir lo que el pedido ya dice: problema, usuario y contexto de uso; plataformas, **mercados, idiomas y tiendas**; **presupuesto de semanas**; **qué es éxito** (un ingreso pasivo pequeño, un negocio o un servicio a clientes propios, y desde qué ingreso neto vale la pena); **las ventajas del dueño** (clientes, audiencia, marca, canal, otras apps); **costos fijos al mes**; **persona natural o empresa y país de residencia**; formas de ingreso aceptadas o vetadas; lo que no debe ser y lo que no cuenta en contra; y **el modo**: guiado o autónomo, y si un descarte del juez queda pausado para revisarlo (`--confirmar-descartes`). **En modo autónomo no preguntas después:** lo que falta lo eliges tú y lo anotas en "Supuestos sin confirmar", con por qué.
2. Crea la carpeta: `producto.py nuevo --nombre "<nombre>" --semanas <n> --mercados <PE,MX> --idiomas <es> --tiendas <google-play,app-store|ninguna> --objetivo ingreso-pequeno|negocio|servicio-clientes --persona natural|empresa --residencia <país> --costos-fijos <monto> [--ventajas "…"] [--exito "…"] [--no-cuenta "…"] [--ingresos-aceptados "…"] [--ingresos-vetados "…"] [--meta <ingreso al mes>] [--moneda <ISO>] [--autonomo [--confirmar-descartes]] [--carpeta <ruta>] [--raiz <carpeta de las ideas>]`. No pisa nada. `encargo` y `objetivo` completan después lo que falte.
3. Completa `00-idea.md` (con la **necesidad de fondo**: el trabajo del usuario sin nombrar la solución) y `criterios.md`.
4. **Triaje del tipo de idea:** 3 búsquedas como máximo en las tiendas del objetivo y `producto.py tipo --existente|--variante|--nueva --provisional --motivo "<lo que dio>"` ([analogia.md](references/analogia.md)).
5. `producto.py cerrar --sesion 0 --busquedas <n> --lecturas <n>` y pega la salida: son los carriles de la investigación, cada uno con su rol y su modelo.

## Puertas

Cuando cierran las sesiones de una etapa, el **juez** califica la puerta: la rúbrica común (R1 cobertura, R2 uso de la data, R3 fidelidad, R4 dirección y confianza, R5 el encargo, R6 las revisiones) y la de la puerta, cada criterio con «cumple», «reservas» o «no» y sus hallazgos. Su veredicto es **seguir**, **reciclar** sesiones de la etapa (una vez cada una por puerta), **pausar** (prioridad baja o un «no» que no se arregla) o **descartar**, solo con un motivo y su evidencia, que `juicio` comprueba.

| Puerta | Pregunta | Motivos de descarte |
| --- | --- | --- |
| P1 · Oportunidad | ¿El problema y el mercado son reales para este dueño? | K1 prohibido en todas las tiendas · K2 sin demanda medida · K3 no se puede construir |
| P2 · Producto y negocio | ¿Tiene valor agregado y un negocio permitido? | K1 · K4 ni el caso optimista cubre los costos · K5 hipótesis refutada sin corrección · K6 ninguna forma de ingreso permitida |
| P3 · Alcance | ¿El MVP está definido, cabe en el tiempo y está blindado? | K1 · K3 |

Los detalles, la decisión en cada modo, reabrir y la migración están en [puertas.md](references/puertas.md). Cada decisión regenera `reporte.html`, el reporte de la idea, y el **tablero** (`index.html` en la raíz de las ideas), que ordena la cartera por estado y, dentro de cada uno, por puntaje y confianza. Al terminar una puerta, nombra la ruta del reporte.

## Archivos del producto

```text
<carpeta>/                     por defecto ./product/ (o la línea `Carpeta:` de `## Producto` en AGENTS.md)
├── estado.md                  traspaso entre sesiones (los bloques marcados los reescribe producto.py)
├── criterios.md · 00-idea.md  sesión 0
├── 01-investigacion/          una línea por archivo: <línea>.md y <línea>.json (fuentes, hallazgos, matriz)
├── 01-sintesis.md · 02-valor.md · 02-estrategia.md · 02-cumplimiento.md · 03-validacion.md · 04-prd.md
├── 04-legal/                  terminos.md, privacidad.md y declaraciones.md (sesión 4b)
├── escenarios.json            supuestos de los escenarios de ingresos (sesión 2b)
├── producto.json              registro del script: encargo, criterios, sesiones y revisiones, juicios, puntaje, ingresos, cumplimiento
├── decisiones.json            decisiones de las puertas, con quién decidió y el juicio de ese momento
├── reporte.html               el reporte de la idea (lo regenera producto.py; no se edita)
└── archivo/                   ideas pausadas o descartadas, con su motivo
```

Si el proyecto todavía no existe, la carpeta vive sola; cuando se crea el repo, se mueve a su raíz. La sección `## Producto` de `AGENTS.md` la escribes tú; `hb-setup` la conserva y lista `<carpeta>/04-prd.md` en sus documentos.

## Herramientas

`python3 -I <carpeta-de-la-skill>/scripts/producto.py <comando> [--carpeta <carpeta>]`, cada uno con `--help`. Lo que imprime cada comando termina con el paso siguiente.

| Comando | Qué hace |
| --- | --- |
| `nuevo` · `encargo` · `criterio` · `objetivo` | Crea la idea · el encargo del dueño · los criterios (`modo`, `prioridad_baja`, `confirmar_descartes`…) · mercados, idiomas y tiendas. Después de la sesión 0, con `--motivo` |
| `tipo` | Muestra o registra el tipo de idea (`--provisional` en la sesión 0; lo confirma la 1a) |
| `fuente` · `resenas` · `vacio` · `cobertura` | Registra una fuente (`S-COM-1`) · lee un CSV de reseñas · registra un hueco con su motivo · muestra la cobertura ([evidencia.md](references/evidencia.md)) |
| `hallazgo` · `confianza` · `triangulacion` · `uso` | Registra un hallazgo (`H-DEM-1`) con `--implica` o `--sin-implicacion`, o completa uno con `--id` · baja una confianza · lo que le falta a cada hallazgo clave · los hallazgos sin implicación o sin citar |
| `competidor` · `matriz` · `intento` | La matriz de competidores y sustitutos · la muestra · los intentos anteriores |
| `factibilidad` | La estimación de la 1h: `--semanas --supuestos [--inaccesible] [--costos]` |
| `puntaje` | El puntaje de la 1f: `--valores d,i,f,r,a [--bajo criterio=H-…] [--estimacion] [--mitigacion]` ([puntaje.md](references/puntaje.md)) |
| `diferenciador` · `principal` · `frente` | Los diferenciadores de la 2a, con evidencia o como apuesta (`--apuesta --metrica --umbral`), su origen y si son una falla básica · el principal · la comparación con un competidor (informativa) |
| `ingresos` · `escenarios` | La mezcla de la 2b, forma por forma · los casos pesimista, base y optimista, con los costos y el ingreso neto |
| `cumplimiento` | La matriz legal de la 2c (`--elemento --estado --fuentes`) o, con `--privacidad`, la política contra el PRD |
| `validacion` · `trazabilidad` | Revisan las tablas de `03-validacion.md` y de `04-prd.md` (esta calcula el RICE) |
| `propuesta` · `anular` | Un cambio a lo cerrado, para la puerta · anula algo registrado sin borrarlo |
| `cerrar` · `revision` | Cierra una sesión · el revisor la aprueba o la devuelve |
| `puerta` · `juicio` · `decidir` | Lo que el registro dice para el juez · el juicio de la puerta · la decisión (el dueño, o `--juez` en el modo autónomo; `--reabrir` la deshace) |
| `siguiente` · `estado` | El paso siguiente con su rol, su modelo y el texto para cada chat (`--json`, para el orquestador) · el resumen |
| `reporte` · `tablero` | El reporte de la idea · el tablero de todas las ideas bajo `--raiz` |
| `archivar` · `reabrir` · `migrar` | Archiva la idea · la recupera y la reevalúa · pasa ideas de 0.2.0 al formato nuevo |
| `modelos` · `consumo` | El modelo de cada nivel y la herramienta · el costo de cada rol (opcional) |

Otras skills, por intención y sin depender de sus archivos: `hb-setup`, `hb-implement` (construye cada `F-…`), `hb-review`, `hb-performance`, `hb-commit`, `hb-release`, `play-policy-insights` (legal, si está instalada) y `hb-coach` (para aprender RICE, Kano o HEART).

## Checklist

- [ ] Primera línea con la sesión, el rol y el motivo; una sesión por chat; la última salida es la de `producto.py siguiente`, en un bloque de código.
- [ ] Todas las preguntas en la sesión 0, en una sola tanda; el encargo registrado y respetado; en el modo autónomo, ninguna parada por un dato.
- [ ] Cada fuente con su fecha, su tipo, su peldaño y su cobertura, resumida en 3 líneas; ninguna página ni CSV volcados; ninguna cita con nombre de usuario.
- [ ] Cada hallazgo con su implicación y citado por un entregable posterior (`uso` vacío), o con el porqué de no implicar nada.
- [ ] Ninguna nota bajada por falta de datos: lo que falta se estima y la confianza queda baja; las notas bajo 3, con su evidencia en contra.
- [ ] El valor agregado diseñado desde el recorrido y los momentos, no solo desde las quejas; las apuestas, con su métrica y su umbral.
- [ ] La mezcla de ingresos completa, cada forma en su momento y con su estado legal por tienda y país; los escenarios con los costos y el neto.
- [ ] Legal en 1e, 2c y 4b; nada «no permitida» en el MVP; la privacidad nombra cada dato y cada SDK; los avisos de abogado donde corresponden.
- [ ] Autor, revisor y juez en chats distintos; el juicio con su rúbrica y, si descarta, con un motivo K1 a K6 y su evidencia.
- [ ] Ningún número calculado a mano y ningún `.json` editado a mano.
- [ ] Ningún entregable con texto de plantilla; nada copiado de la competencia; sin commit ni push no pedidos.
