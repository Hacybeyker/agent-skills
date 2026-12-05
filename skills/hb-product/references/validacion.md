# Pre-mortem (sesión 3)

La hace el **abogado del diablo**, después de la revisión legal del diseño (2c). Imagina que el producto fracasó un año después del lanzamiento: busca por qué, con evidencia **en contra**, **y propone la corrección**. No juzga ni decide: deja cada riesgo con su corrección o con su métrica, y el juez de la puerta 2 lo califica. No reemplaza la validación con usuarios reales, que llega después del lanzamiento.

## Presupuesto y lista de tareas

**Cuándo:** con la 2c cerrada y revisada. **Presupuesto:** 15 búsquedas y 10 lecturas (20 y 12 en una idea nueva), casi todas en contra. Lo nuevo va en la línea `validacion` (`S-VAL-…`, `H-VAL-…`).

1. Primera línea: `Sesión 3 · Pre-mortem · Abogado del diablo (<motivo>)`.
2. `producto.py estado`, `tipo` y `triangulacion`. Lee `00-idea.md`, `01-sintesis.md`, `02-valor.md`, `02-estrategia.md` y `02-cumplimiento.md`.
3. Lista las hipótesis críticas: de 4 a 8.
4. Por cada una, **busca en contra** y registra lo que aparezca (`producto.py fuente --linea validacion` y `hallazgo`, con `--implica`), o qué buscaste si no apareció nada.
5. Completa la tabla de `03-validacion.md`, con la **corrección** de cada hipótesis, y la sección «Por qué fracasó».
6. Marca la hipótesis más riesgosa, con su métrica y su umbral.
7. `producto.py validacion`: revisa la tabla y calcula la confianza de cada fila.
8. `producto.py cerrar --sesion 3 --busquedas <n> --lecturas <n>` (lo de **esta pasada**). Esta sesión termina en la puerta 2: no pasa por el revisor, la califica el juez ([equipo.md](equipo.md)).

Tus notas van en «Para la puerta 2» de tu archivo, no en `estado.md`.

## Qué es una hipótesis crítica

Una afirmación que, si es falsa, tumba el producto. Estas casi siempre están:

- **Problema:** el usuario tiene el problema con la frecuencia suficiente.
- **Solución:** la app lo resuelve mejor que lo que usa hoy.
- **Diferenciador:** una por el principal (siempre: `validacion` la pide) y una por cada diferenciador que sostenga el negocio. Una apuesta de diseño ya trae su métrica: úsala.
- **Canal:** hay una forma de que los usuarios lleguen a la app.
- **Ingresos:** la mezcla deja ingreso neto; alguien paga, aporta o el volumen alcanza para los anuncios.
- **Legal:** las condiciones de la 2c se pueden cumplir y las tiendas aceptan la app.

## La tabla

`producto.py validacion`, `cerrar --sesion 3` y el juicio de la puerta 2 leen esta tabla: respeta las columnas.

| ID | Hipótesis | Hallazgos | En contra | Diferenciador | Veredicto | Más riesgosa | Métrica y umbral | Corrección |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| HIP-01 | Quien prepara el examen registra la fecha si la app se la pide | H-VOZ-4, H-DEM-2 | Busqué quejas por apps que piden datos al inicio: nada | D-2 | débil | sí | 40 % registra la fecha en la primera semana; descarta con menos de 15 % a los 60 días | Si no la registran, el plan se arma con una fecha estimada que se puede cambiar |
| HIP-02 | Los usuarios aceptan un anuncio recompensado a cambio del temario en PDF | H-MON-3 | S-VAL-1 | — | refutada | — | — | Quitar el recompensado; el PDF va en el pase hasta el examen (I-2) |

- **Hallazgos:** los IDs a favor. La **confianza** de la fila es la menor de sus **hallazgos clave** (`--critico`) o, si no cita ninguno clave, la menor de todos. La calcula el script: no se escribe.
- **En contra:** los IDs de las fuentes en contra o, si no apareció nada, qué buscaste. Nunca vacía: «no busqué» no es lo mismo que «no hay».
- **Un hallazgo mayormente en contra** no va en Hallazgos, que son los a favor: sus fuentes van en **En contra**. Si contradice un hallazgo a favor de tu línea, regístralo también como `hallazgo --id H-… --en-contra S-…`: eso sí baja la confianza de la fila. Si es de una sesión ya cerrada, la columna lo deja escrito y lo pesa tu veredicto.
- **Diferenciador:** el ID si la hipótesis lo pone a prueba; si no, «—».
- **Veredicto:**
  - *sostenida:* evidencia a favor en confianza media o alta, y lo que hay en contra no la contradice. Con confianza baja, el script no acepta «sostenida».
  - *débil:* poca evidencia a favor, o evidencia en contra que no alcanza para refutarla. Es lo normal antes de lanzar: pasa como **riesgo a medir después del lanzamiento**, con su métrica.
  - *refutada:* la evidencia en contra es más fuerte que la que hay a favor.
- **Más riesgosa:** «sí» en una sola fila: el script lo exige.
- **El script también exige** un veredicto, al menos un hallazgo que exista y la columna En contra en cada fila.
- **Métrica y umbral:** obligatoria en la más riesgosa (`validacion` la muestra «sin métrica ni umbral» si falta) y recomendada en cada débil. Es lo que la puerta 2 mira en P2-5: que las hipótesis críticas se puedan medir después del lanzamiento.
- **Corrección:** qué cambia en el producto si la hipótesis falla. En una sostenida puede ir «—».

## La corrección y el motivo K5

Un pre-mortem que solo encuentra problemas es una auditoría. Este propone cómo seguir:

- **Una corrección es un cambio concreto:** de diseño (otro momento del recorrido, otro diferenciador), de mezcla de ingresos, de canal, de segmento o de alcance del MVP. O, en una débil, la métrica que dirá si hay que corregir.
- **Una hipótesis refutada sin corrección es el motivo de descarte K5** de la puerta 2. El juicio, además, tiene que citar la evidencia en contra triangulada ([puertas.md](puertas.md)). Con su corrección, una refutada no descarta: la corrección entra al PRD.
- **Si la corrección cambia una sesión cerrada** (la 2a o la 2b), no la apliques tú: `producto.py propuesta --texto "<qué cambiar y por qué>" --ajustar 2a`. El juez decide si la recicla.
- **Débil o sin poner a prueba no es refutada:** le falta evidencia, no tiene evidencia en contra. La falta de datos nunca es motivo de descarte.

## Abogado del diablo

Por cada hipótesis, búsquedas pensadas para **perder**: «por qué fallaría <idea>», «<categoría> no funciona», «<app parecida> cerró», «dejé de usar <tipo de app>». Y según el tipo de idea:

- **Idea nueva:** ¿no existe porque nadie la pensó, o porque alguien la probó y no funcionó? Revisa lo que la 1a registró con `producto.py intento` y profundiza.
- **Idea con competencia:** ¿por qué los competidores no lo hicieron ya? ¿Cuánto tardarían en copiarlo? ¿Lo probó alguno y lo quitó? También sobre cada diferenciador.
- **Legal:** las condiciones de `02-cumplimiento.md`. ¿Qué pasa si una tienda las endurece?

Lo que aparece se registra y se enlaza: un hallazgo nuevo en la línea `validacion`, o `--en-contra` en un hallazgo propio.

## La hipótesis más riesgosa

Es la que combina más impacto si es falsa con menos evidencia a favor. El MVP tiene que ponerla a prueba primero ([prd.md](prd.md)), así que lleva desde ahora:

- **Métrica:** qué se mide (por ejemplo, usuarios que registran la fecha del examen).
- **Umbral:** el valor que la confirma y el que la descarta («descarta con menos de 15 %»).
- **Plazo:** en cuánto tiempo después del lanzamiento.

El umbral sale de lo registrado (el caso pesimista de los escenarios, una referencia de la línea `validacion`), con su fuente. Revísalo contra `02-estrategia.md`: un umbral de descarte por debajo del caso pesimista no descartaría nada.

## Fortalecer un hallazgo de otra sesión

Si lo que hay que triangular es un hallazgo de una sesión ya cerrada (`H-DEM-5`, de la 1c), no se le suman fuentes (`hallazgo --id --fuentes` pide su sesión abierta). Registra uno nuevo en tu línea que lo reúna: `producto.py hallazgo --linea validacion --reune H-DEM-5 --fuentes <las nuevas> --texto "…" --critico --implica "…"`. Lleva las fuentes a favor y en contra del original y sigue sus reglas de triangulación ([evidencia.md](evidencia.md)). En la columna Hallazgos, **cita el nuevo en lugar del original**: si quedan los dos, la fila toma la confianza del más débil.

## Lo que esta sesión no hace

No cambia el puntaje, los escenarios, los diferenciadores ni la mezcla de ingresos, y no decide. No convierte «no encontré nada en contra» en «validado»: deja escrito con qué confianza llega cada hipótesis a la construcción y qué se corrige si falla.
