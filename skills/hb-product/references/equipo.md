# El equipo: autor, revisor y juez

Cada sesión tiene un **autor** con su rol, un **revisor** que comprueba el trabajo al cerrarla y, en cada puerta, un **juez** que lo califica. Nadie se revisa ni se juzga a sí mismo: el autor, el revisor y el juez trabajan en chats o subagentes distintos. `producto.py siguiente` da el rol, el modelo y el texto de cada uno.

## Roles

| Sesión | Autor | Nivel del modelo | Después |
| --- | --- | --- | --- |
| 0 · Encargo | Jefe de producto (con el dueño) | alto | Las líneas de la etapa B |
| 1a · Competencia y mercado | Analista de mercado | intermedio | Revisor |
| 1b · Usuarios | Investigador de usuarios | intermedio | Revisor |
| 1c · Demanda | Analista de mercado | intermedio | Revisor |
| 1d · Ingresos | Analista de negocio | intermedio | Revisor |
| 1e · Legal y cumplimiento | Legal y cumplimiento | alto | Revisor |
| 1h · Factibilidad | Líder técnico | intermedio | Revisor |
| 1f · El caso de la oportunidad | Jefe de producto | alto | Juez · puerta 1 |
| 2a · Valor agregado | Diseñador de producto con el jefe de producto | alto | Revisor |
| 2b · Ingresos y posicionamiento | Analista de negocio con marketing de producto | alto | Revisor |
| 2c · Revisión legal del diseño | Legal y cumplimiento | alto | Revisor |
| 3 · Pre-mortem | Abogado del diablo | alto | Juez · puerta 2 |
| 4 · PRD | Jefe de producto con el líder técnico | alto | Revisor |
| 4b · Documentos legales | Legal y cumplimiento | alto | Juez · puerta 3 |

- **Dueño:** el usuario. Da el encargo en la sesión 0 y, en el modo guiado, decide cada puerta ([puertas.md](puertas.md)).
- **Revisor:** nivel intermedio, al cerrar cada sesión que no termina en una puerta.
- **Juez:** nivel alto, en las puertas 1, 2 y 3.
- **Orquestador:** nivel económico. Corre `producto.py` y lanza subagentes; **nunca decide** ([orquestacion.md](orquestacion.md)).

Los niveles se traducen a modelos concretos en [modelos.md](modelos.md). Con dos roles en una sesión, el primero es el que da `siguiente --json` en `rol`, y los dos en `roles`.

| | Autor | Revisor | Juez |
| --- | --- | --- | --- |
| Pregunta | ¿Qué encontramos o diseñamos? | ¿El trabajo es correcto? | ¿El trabajo es bueno y la conclusión está justificada? |
| Cuándo | En la sesión | Al cerrar la sesión | En la puerta |
| Lee | Lo de su sesión | El entregable y el registro, no el chat del autor | Los entregables, el registro y las revisiones, no los chats de los autores |
| Registra | El entregable y `cerrar` | `revision` | `juicio` |

## Revisor

Revisa las sesiones 1a, 1b, 1c, 1d, 1e, 1h, 2a, 2b, 2c y 4. **No pasan por él** la 0 (la entrevista del dueño) ni la 1f, la 3 y la 4b, que terminan en una puerta y las califica el juez. Hasta que revisa una sesión, lo que depende de ella espera.

Lee el entregable de la sesión y el registro (`uso`, `triangulacion` y `cobertura`), nunca el chat del autor, y comprueba esta lista:

1. **Fuentes:** cada fuente citada está registrada, con su fecha real, y se leyó (no solo el extracto de la búsqueda).
2. **Nada inventado:** cada afirmación del entregable cita un hallazgo o está marcada como estimación o supuesto, con su cálculo.
3. **Cobertura:** cada mercado, idioma y tienda del objetivo tiene fuentes o un vacío registrado, y cada vacío tiene su supuesto.
4. **Uso de la data:** cada hallazgo de la sesión tiene su implicación (`--implica`) o el motivo por el que no la tiene (`--sin-implicacion`).
5. **Dirección y confianza:** la falta de datos está como confianza baja, no como nota baja ni como evidencia en contra.
6. **El encargo:** respeta el objetivo, el presupuesto y las restricciones del dueño (por ejemplo, el backend que no cuenta).
7. **Lo propio de la sesión:** por ejemplo, en la 1e, que cada política se leyó en su fuente oficial ([legal.md](legal.md)).

Registra el resultado y no corrige nada por su cuenta:

```bash
cd <raíz> && python3 -I <skill>/scripts/producto.py revision --sesion 1c --resultado devuelta --observaciones "1. H-DEM-3 sin implicación. 2. El vacío de MX no dice con qué supuesto se siguió." --carpeta product
```

- **Aprobada:** la sesión queda cumplida. `revision` no la aprueba si algún hallazgo de su línea no tiene implicación: la devuelves con esa observación.
- **Devuelta la primera vez:** lleva `--observaciones`, punto por punto. La sesión se reabre como **corrección**: el autor corrige en la misma pasada, sin presupuesto nuevo (lo que use se suma a esa pasada), y vuelve a cerrarla. Después la miras otra vez.
- **Devuelta la segunda vez:** la sesión queda **observada**. Cuenta como cumplida y sus observaciones pasan al juez, que no puede marcar R6 como «cumple». Así nunca hay un ciclo sin fin.

Cada revisión deja sin efecto el juicio de las puertas que dependen de esa sesión. Una idea migrada de 0.2.0 trae las líneas 1a a 1e cerradas y con la revisión pendiente ([puertas.md](puertas.md#migración)).

## Juez

Califica cada puerta cuando cierran (y quedan revisadas) las sesiones de su etapa. Lee los entregables, el registro, las revisiones de `estado.md` y `uso`. **Nunca lee los chats de los autores.** `producto.py puerta --n <n>` muestra lo que el registro dice de R1, R2 y R6, la prioridad y qué motivos de descarte permite hoy el registro.

Califica **criterio por criterio**, cada uno con `cumple`, `reservas` (cumple con reservas) o `no`, y los hallazgos que lo prueban.

### Rúbrica común

| ID | Criterio |
| --- | --- |
| R1 | Cobertura: cada línea cubrió su objetivo o registró el vacío con su supuesto |
| R2 | Uso de la data: `uso` no lista hallazgos sin implicación ni sin citar |
| R3 | Fidelidad: las conclusiones se siguen de los hallazgos y las estimaciones dicen cómo se calcularon |
| R4 | Dirección y confianza: nada se juzga en contra por falta de datos |
| R5 | El encargo: respeta el objetivo, el presupuesto y las restricciones del dueño |
| R6 | Revisiones: las observaciones del revisor quedaron resueltas o explicadas |

### Rúbrica de cada puerta

| Puerta | Criterios propios |
| --- | --- |
| 1 · Oportunidad | P1-1 El problema existe · P1-2 La demanda, con su nota y su confianza · P1-3 El dueño tiene cómo llegar a los usuarios · P1-4 Cabe en el presupuesto · P1-5 Ningún bloqueo legal sin mitigación |
| 2 · Producto y negocio | P2-1 El valor agregado está diseñado sobre el recorrido completo · P2-2 La mezcla de ingresos tiene escenarios y deja ingreso neto en el caso base · P2-3 La matriz legal no tiene ningún «no permitida» dentro del MVP · P2-4 El pre-mortem dejó cada riesgo con su corrección o su métrica · P2-5 Las hipótesis críticas son medibles después del lanzamiento |
| 3 · Alcance | P3-1 El PRD es trazable · P3-2 El MVP cabe en el presupuesto · P3-3 Tiene un plan de medición con umbrales · P3-4 Los documentos legales están listos · P3-5 Los avisos de «revisar con un abogado» están listados |

`juicio` rechaza un «cumple» que contradice el registro: R1 con huecos de cobertura sin fuentes ni vacío, R2 con hallazgos en `uso` y R6 con sesiones observadas (van como reservas, y `--texto` dice qué hiciste con ellas).

### Veredictos

| Veredicto | Cuándo lo acepta `juicio` |
| --- | --- |
| **Seguir** | Ningún criterio en «no». Los que tienen reservas pasan como **riesgos a medir después del lanzamiento**: el PRD lleva la métrica y el umbral de cada uno |
| **Reciclar** | Algún criterio con reservas o en «no», y un hueco que se puede cerrar con las herramientas disponibles. `--sesion` lleva sesiones de la etapa de esa puerta, **una vez cada una por puerta**: si después sigue igual, decides con lo que hay. `--texto` dice qué conseguir |
| **Pausar** | Sin motivo de descarte, con la prioridad baja (el total de la puerta 1 bajo `prioridad_baja`) o con un criterio en «no» que no se arregla reciclando. La idea queda en la cartera |
| **Descartar** | Solo con `--motivo-descarte K1` a `K6` y su evidencia en `--hallazgos`: `juicio` comprueba lo que pide cada motivo ([puertas.md](puertas.md#motivos-de-descarte)). Nunca por falta de datos, confianza baja, el puntaje o la cantidad de competidores |

```bash
cd <raíz> && python3 -I <skill>/scripts/producto.py juicio --puerta 1 --rubrica "R1=cumple,R2=cumple,R3=cumple,R4=cumple,R5=cumple,R6=reservas:H-VOZ-3,P1-1=cumple,P1-2=reservas:H-DEM-2,P1-3=cumple,P1-4=cumple,P1-5=cumple" --veredicto seguir --texto "<qué pesa, qué riesgos pasan a medirse y, si recicla, qué conseguir>" --carpeta product
```

- `--rubrica` lleva todos los criterios de la común y de la puerta, sin faltar ni sobrar. Los hallazgos van después de `:`, separados por espacios.
- `--texto` es el fundamento (20 caracteres como mínimo). `--sesion` va solo con reciclar, y `--motivo-descarte` solo con descartar.
- Un juicio nuevo reemplaza al anterior de esa puerta. Cerrar, revisar o reciclar una sesión deja sin efecto el juicio de las puertas que dependen de ella: el juez juzga lo que hay.
- Una puerta ya decidida con seguir no se juzga otra vez sin `decidir --puerta <n> --reabrir`.

Quién aplica el veredicto depende del modo: en el guiado decide el dueño con el juicio delante; en el autónomo se aplica el del juez ([puertas.md](puertas.md)).
