# Puntaje y el caso de la oportunidad (sesión 1f)

La 1f la escribe el jefe de producto: integra las seis líneas de la etapa B, le da a cada hallazgo su implicación para el producto y puntúa la oportunidad. No pasa por el revisor: la califica el juez en la puerta 1. Las anclas fijan qué nota corresponde a qué evidencia; el total, la confianza, la factibilidad y la prioridad los calcula `producto.py`. **El total ordena la cartera: no descarta** ([puertas.md](puertas.md)).

## Lista de tareas

**Cuándo:** con las seis líneas (1a a 1e y 1h) cerradas y revisadas. **Sin búsquedas nuevas:** si falta evidencia, se dice y se estima; el juez puede reciclar una línea.

1. Primera línea: `Sesión 1f · El caso de la oportunidad · Jefe de producto (<motivo>)`.
2. `producto.py estado`, `tipo`, `triangulacion`, `cobertura` y `uso`.
3. Lee los seis archivos de `01-investigacion/`. Confirma el tipo de idea; si la investigación lo cambió, regístralo con su motivo.
4. Dale a cada hallazgo de la etapa B su implicación: `hallazgo --id H-… --implica "<qué hacemos con esto>"` o `--sin-implicacion "<por qué>"`. `cerrar` no cierra la 1f sin eso.
5. Elige cada nota con las anclas de abajo y corre `producto.py puntaje --valores d,i,f,r,a [--bajo <criterio>=H-…] [--estimacion "<cómo se estimó lo que no tiene datos>"] [--mitigacion "<texto>"]`, en este orden: demanda, ingresos, factibilidad, riesgo legal y acceso al mercado.
6. Completa `01-sintesis.md` y cierra con `producto.py cerrar --sesion 1f` (sin `--busquedas`: la 1f no busca). Pega la salida: le toca al juez.

## Anclas

De 1 a 5; el 2 y el 4 son intermedios. **Sin datos, la nota se estima** con lo que hay (análogos, rangos de referencia, la matriz) y la confianza queda baja. **Solo la evidencia en contra baja la nota de 3.**

| Criterio | 1 | 3 | 5 |
| --- | --- | --- | --- |
| Demanda | Evidencia medida de que no hay demanda, o intentos que fracasaron por demanda sin un cambio que lo explique | Demanda estable y visible (competidores con miles de descargas al mes, búsquedas medidas), o estimada por análogos. Medida y pequeña es 2 | Crece en los mercados que pesan |
| Ingresos | Ninguna forma de ingreso permitida o posible (prohibida en las tiendas y la ley, o evidencia de que el público no paga y no hay inventario de anuncios) | El caso base deja ingreso neto, aunque sea pequeño, con supuestos estimados. Si no cubre los costos del dueño, es 2 | Caso base alto frente al objetivo del dueño, con supuestos medidos o varias formas de ingreso con evidencia de pago |
| Factibilidad (contra el presupuesto del dueño) | No cabe ni con el MVP mínimo, o depende de algo inaccesible | Cabe en el presupuesto | Cabe en la mitad del presupuesto o menos |
| Riesgo legal (5 = sin riesgo) | Prohibido en todas las tiendas y mercados del objetivo, sin mitigación | Requisitos manejables, con su mitigación escrita. Si hace falta un abogado o una licencia de costo alto, es 2 | Sin requisitos especiales |
| Acceso al mercado (para este dueño) | Evidencia de que el dueño no tiene forma de llegar a los usuarios (por ejemplo, solo se distribuye por contratos con instituciones) | Hay un canal: huecos de ASO medidos, un mercado o idioma desatendido, una comunidad | Ventaja propia: clientes, audiencia, marca o canal |

- **El backend y el mantenimiento** restan en la factibilidad solo si el dueño no dijo lo contrario en el encargo (`--no-cuenta`).
- **La cantidad de competidores** pesa solo en el acceso al mercado, y solo con evidencia de que copan el canal (por ejemplo, las palabras clave de cada idioma del objetivo con apps de más de un millón de descargas y sin palabras de nicho libres). Muchos competidores con tracción suben la demanda.
- **La diferenciación no está en el puntaje:** se diseña en la 2a y la evalúa la puerta 2 ([diferenciacion.md](diferenciacion.md)).

## Lo que comprueba `puntaje`

Si algo no corresponde, `puntaje` no registra nada y dice qué falta:

- **Bajo 3** (demanda, ingresos, riesgo o acceso) pide la evidencia en contra: `--bajo <criterio>=H-…,H-…` (se repite por criterio) con hallazgos en confianza media o alta de estas líneas. Sin ella, la nota es 3 con confianza baja.

| Criterio | Líneas que pueden bajarlo |
| --- | --- |
| Demanda | demanda, competencia y voz-del-usuario |
| Ingresos | monetizacion |
| Riesgo legal | politicas |
| Acceso al mercado | competencia, demanda y voz-del-usuario |

- **4 y 5 piden evidencia:** la demanda y los ingresos en 4 o 5, un hallazgo clave (`--critico`) de su línea (demanda y monetizacion) en confianza media o alta; en 5, además, **triangulado**. En la demanda, los datos acumulados (`fuente --acumulado`: descargas o valoraciones desde el lanzamiento) son contexto y no triangulan. El acceso en 4 pide una ventaja del dueño o un hallazgo clave de competencia o demanda en confianza media o alta.
- **El acceso en 5** es una ventaja propia del dueño: pide `encargo --ventajas "…"`.
- **El riesgo y los bloqueos:** una tienda que prohíbe o rechaza la categoría se registra con `hallazgo --bloquea <tienda>`. Con el bloqueo en todas las tiendas del objetivo y sin mitigación escrita, el riesgo es 1 (y es el motivo K1 en la puerta). Con cualquier bloqueo, `puntaje` pide `--mitigacion` (por ejemplo, no lanzar en esa tienda); cambiar las tiendas del objetivo para evitarlo es un cambio del objetivo, con su motivo.
- **La factibilidad la calcula el script** con la estimación de la 1h (`factibilidad --semanas`) frente al presupuesto de semanas. Si no coincide, `puntaje` la rechaza. No se baja con `--bajo`: solo cambia con otra estimación de la 1h o recortando el MVP.

| Semanas de la 1h frente al presupuesto | Factibilidad |
| --- | --- |
| La mitad o menos | 5 |
| Hasta el 75 % | 4 |
| Hasta el 100 % | 3 |
| Hasta el 150 % | 2 |
| Más del 150 %, o algo inaccesible (`factibilidad --inaccesible`) | 1 |

Sin la estimación de la 1h o sin presupuesto de semanas, no hay cálculo y la nota es tuya.

## Confianza y prioridad

- **Confianza de cada criterio:** la menor de los hallazgos clave que lo sostienen: la demanda, los de la línea demanda; los ingresos, los de monetizacion; la factibilidad, los de factibilidad; el riesgo, los de politicas; el acceso, los de competencia y demanda. Sin hallazgos clave, la nota es una **estimación con confianza baja** y no baja por eso. Di en `--estimacion` y en la síntesis cómo la estimaste.
- **Confianza global:** la menor de los criterios que tienen hallazgos clave; si ninguno tiene, «sin evidencia».
- **La confianza no es la dirección.** Dice qué tan seguro es un hallazgo, no si es favorable: «la demanda es pequeña», con confianza alta, es una demanda de 2 con confianza alta.
- **Prioridad:** baja si el total es menor que `prioridad_baja` (12/25 por defecto). Con prioridad baja, el juez puede pausar la idea, nunca descartarla por eso. El tablero ordena las ideas por puntaje y confianza para que el dueño elija cuáles construir.

## Qué va en el caso (`01-sintesis.md`)

- **El problema y el usuario,** con sus hallazgos, y el tipo de idea confirmado.
- **Lo que encontramos y qué implica:** cada hallazgo con su confianza y su implicación para el producto.
- **Huecos donde atacar:** lo que ninguna app hace bien, los segmentos, mercados o idiomas desatendidos y los momentos que nadie acompaña. Es el insumo de la 2a.
- **Cobertura, vacíos y supuestos:** cada vacío con el supuesto con el que se siguió. Un vacío de herramienta se completa con un navegador o un CSV de reseñas y no detiene nada.
- **Evidencia en contra,** también cuando no apareció. La falta de datos no es evidencia en contra.
- **Puntaje:** cada nota con cómo se llegó a ella y sus hallazgos; el total, la confianza y la prioridad, copiados de la salida de `puntaje`.
- **Lectura del jefe de producto:** por qué esta oportunidad vale o no para este dueño, en 5 líneas como máximo. La decisión es de la puerta.
