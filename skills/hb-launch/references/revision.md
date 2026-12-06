# Revisor y juez

Nadie se revisa ni se juzga a sí mismo. El **revisor** comprueba la 1a, la 1b, la 1c y la 2 al cerrarlas. El **juez** califica cada puerta. Ninguno de los dos lee el chat del autor: leen los entregables y el registro, con comandos que no cambian nada:

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py listar fuentes --sesion 1b
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py listar juez --puerta 1
```

Además están `listar hallazgos|tareas|revisiones|umbrales|supuestos|brechas`, `listar fuentes --ids S-3,S-44` o `--tipo oficial`, `cumplimiento` (la matriz, con sus fuentes), `cumplimiento --id C-…` (una fila, con su historial), `visibilidad` y `checklist --ver`. `proyecto.md` también se lee: es la base de «nada inventado». Los entregables se leen en la carpeta del lanzamiento: `1-ficha.md`, `1-cumplimiento.md`, `1-medicion.md`, `2-plan.md`, y en la 2, `ficha/`, `legal/` (con `legal/notas.md`, las fuentes de los documentos) y `formularios/`. Nunca leas `lanzamiento.json` ni `estado.md`, ni corras `estado` para revisar: muestran los textos de los demás pasos, que no son para ti.

## Revisor

Revisa la **1a, la 1b, la 1c y la 2**. La 0, la 1d y la 4 no pasan por el revisor. Comprueba:

1. **Fuentes oficiales.** Cada política, ley o término citado tiene su fuente oficial registrada, con su fecha o su vigencia.
2. **Nada inventado.**
   - Lo que se dice del código sale de `proyecto.md` o de una lectura registrada (`--tipo codigo --archivo`).
   - Una lectura que sostiene una acción dice **a dónde lleva**: la pantalla, la URL o la app que abre. «Abre la plataforma» sin el destino no alcanza. Así se escapó, en una prueba real, un botón «Reproducir» que abría una página web y no la plataforma.
3. **Coherencia.**
   - El código, los formularios, los documentos y la ficha dicen lo mismo.
   - Lo que la ficha o un documento promete lo hace el código hoy, o su tarea lo registra con `tarea --id T-… --asumida-en <archivos>`.
   - Un botón hace lo que dice su texto.
   - El enlace a la política lleva a una política, no a una portada.
4. **El encargo:** las tiendas, los países, los idiomas y el objetivo del dueño.

### Comparar con el registro o abrir la fuente

Compara siempre el entregable con el registro. Abre la fuente cuando su resumen no alcanza para sostener lo que dice el entregable, o cuando algo parece fuera de lugar: una fecha vieja, una condición que falta, una URL que no es la oficial. Un resumen que pierde una condición («solo con la pantalla bloqueada») es una observación.

### El resultado

No corrijas nada por tu cuenta: registra el resultado.

- **Devolver** es para un error de fondo: un dato falso, una fuente que falta, una contradicción o un strike posible. Siempre se devuelve:
  - una contradicción entre la declaración de datos y la política de privacidad;
  - un dato falso en un documento, un formulario o la ficha, también lo que dice que el código hace y todavía no hace (sin su `--asumida-en`);
  - una fila mal clasificada: un «riesgo» que ya incumple la política vigente. La vara: si lo publicado hoy (la ficha, la declaración o la política) es falso o ya incumple una política vigente, es bloqueante, no riesgo.

  Las observaciones van punto por punto:

  ```bash
  cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py revision --sesion 1b --resultado devuelta --observaciones "1) C-4 cita un blog, no la política. 2) B-3 no tiene fila."
  ```

- **Aprobar con notas** es para lo menor: una redacción, un detalle que no cambia ninguna decisión. También una afirmación cierta sin su lectura registrada (la verificaste en el código) o el texto de una fila que quedó viejo frente a los entregables. Las notas pasan al juez, numeradas (`1) … 2) …` o `a) … b) …`):

  ```bash
  cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py revision --sesion 2 --resultado aprobada --observaciones "La ficha en en-US repite «movies» 7 veces"
  ```

- **Aprobar** sin observaciones, si todo está bien. `revision` no deja aprobar en dos casos, y dice qué falta:
  - **la 1b**, si hay temas o brechas sin fila;
  - **la 2**, si falta un documento, si queda alguno por completar o si no nombra lo que el código hace.

Qué pasa con una sesión devuelta:

- **La primera vez**, se reabre como **corrección**. El autor recibe tus observaciones con un texto propio: corrige solo esos puntos, sin investigar temas nuevos. Volver a leer una fuente o el código para verificar sí vale. Después la revisas otra vez, y tu texto trae las observaciones de la vuelta anterior.
- **La segunda vez**, la sesión queda **observada**. Cuenta como hecha y sus observaciones pasan al juez, que no puede marcar R4 como «cumple». Así nunca hay un ciclo sin fin.

### Dos lecturas que no coinciden

Si dos fuentes de tipo código dicen cosas distintas del mismo archivo, se resuelve leyendo el código: quien lo nota lo lee, corrige la equivocada (`fuente --id S-… --resumen "…"`) y sigue. No se pasa a otra sesión.

### Un error en una sesión ya aprobada

Si al revisar la 2 descubres que la 1a dijo algo falso, reabre esa sesión. Solo se reabre esa: las demás quedan como están, y el juez de su puerta vuelve a calificar.

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py reabrir --sesion 1a --motivo "1-ficha.md dice que el botón abre la plataforma; S-60 muestra que abre la página de TMDB" --desde "revisión de la 2"
```

Cada revisión deja sin efecto el juicio de las puertas que dependen de esa sesión.

**Una fila de la 1b que cambia en la 2:** si la corrección nace de algo que la 2 leyó (una fuente nueva, como la política de un servicio), la 2 la actualiza con `cumplimiento --id C-… --nota "<motivo y fuente>"` y lo explica en `legal/notas.md`. Si la 1b se equivocó con lo que tenía, se reabre la 1b. Después de la puerta 1, la matriz manda sobre `2-plan.md`: el plan no se reescribe.

## Juez

Califica cada puerta cuando su etapa está hecha. Empieza con `listar juez --puerta <n>`, que trae en una sola salida:

- el encargo (tiendas, países, idiomas, modo, persona y objetivo);
- la rúbrica;
- los juicios anteriores de la puerta, con lo que pidieron y lo que se decidió: comprueba que se resolvió;
- las rondas de revisión, con sus observaciones;
- la matriz, los hallazgos, la visibilidad y las tareas;
- las fuentes oficiales citadas, con su fecha o su vigencia;
- en la puerta 2, el checklist (cada falta dice quién la resuelve: hb-implement, el dueño o la sesión) y `legal/notas.md`.

Califica **criterio por criterio**, con `cumple`, `reservas` o `no`.

| Puerta | Criterios | Veredictos |
| --- | --- | --- |
| Todas | R1 fuentes oficiales con fecha · R2 nada inventado sobre el código · R3 el encargo · R4 las revisiones resueltas o explicadas | |
| 1 · Plan | P1-1 lo que arriesga un strike va primero · P1-2 cada bloqueante y riesgo con su corrección y su urgencia · P1-3 la ficha frente a los competidores reales de la búsqueda · P1-4 métricas con umbrales o una línea base · P1-5 cada mejora de visibilidad (ASO y SEO) alta o media con su decisión, con el estándar vigente | seguir · reciclar · pausar |
| 2 · Listo para publicar | P2-1 el checklist automático completo · P2-2 la declaración y la política coinciden con el código · P2-3 la ficha en los límites y las políticas de metadatos · P2-4 los avisos de abogado listados · P2-5 las tareas de código con su motivo y su urgencia | seguir · reciclar · pausar |
| 3 · Medición | P3-1 cada métrica con su origen y su fecha · P3-2 la comparación completa (sin dato, no en contra) · P3-3 la decisión se sigue de los umbrales | seguir · iterar · retirar |

### El alcance de R1 y R2

En la puerta 1, R1 y R2 alcanzan a todo lo de la etapa (1a, 1b, 1c y 1d). En la puerta 2, a todos los entregables de la 2. La 1d no pasa por el revisor: en la puerta 1, el juez es su único control.

- **R1:** una lectura del código no lleva fecha; una política, una ley o unos términos, sí.
- **R2:** cada afirmación sobre el código tiene su lectura, y las acciones, su destino.
- **R1, con fecha:** una vigencia («vigente al 1 de noviembre de 2026») cuenta como su fecha.
- **R4 se juzga por el contenido:** una observación resuelta en la vuelta siguiente no le quita el «cumple»; una que quedó sin resolver o sin explicar, sí. Una nota de una revisión aprobada que nadie resolvió es R4 en reservas, aunque el script solo rechace «cumple» con una sesión observada.
- **Lo heredado también se juzga.** Si una fila de la 1b está mal clasificada (un «riesgo» que ya incumple la política vigente), es P1-1 en reservas o «no»: en la puerta 1, recicla la 1b. En la puerta 2, el checklist no pide los riesgos, así que una fila así queda en «no» y se corrige reabriendo la 1b (`reabrir --sesion 1b --motivo "…"`), no reciclando la 2.

### Cumple, reservas o no

- **Cumple:** nada que objetar. Si escribes en el fundamento un riesgo nuevo o sin resolver, ese criterio no es «cumple»: es «reservas». Los riesgos de la matriz con su corrección y su urgencia no cuentan: son lo que pide P1-2.
- **Reservas:** el criterio se cumple en lo esencial, y lo que falta:
  - lo resuelve el dueño antes de publicar, porque está en el checklist como paso manual (publicar la política en una URL de solo lectura, completar sus datos), o
  - es una falla menor con su arreglo escrito en el fundamento, para que la sesión siguiente lo haga.
- **No:** algo que llegaría así a la tienda y arriesga un strike o engaña al usuario.

### Seguir, reciclar o pausar

| Veredicto | Cuándo |
| --- | --- |
| Seguir | Cada reserva tiene su paso en el checklist o en las tareas, y ningún criterio está en «no» |
| Reciclar | Un entregable tiene un error que llegaría a la tienda y su sesión lo puede corregir |
| Pausar | Falta algo que ninguna sesión puede dar, como una tarea de hb-implement, un dato del dueño o lo que el dueño guarda en la consola |

**Lo que cierra el dueño en la consola** (el formulario de datos, la clasificación): la fila sigue bloqueante hasta que lo guarda. Después, el dueño o el orquestador la pasan a cumple: `cumplimiento --id C-… --estado cumple --nota "guardado en la consola el <fecha>"`. El checklist dice en K1 quién resuelve cada fila.

Si hacen falta las dos cosas (una tarea de hb-implement y arreglos menores de la 2), **pausa** y escribe los arreglos en el fundamento: al retomar, el orquestador reabre la 2 con ellos (`reabrir --sesion 2 --motivo "<lo que pidió el juez>"`). Reciclar la 2 mientras falta la tarea solo gasta una vuelta.

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py juicio --puerta 2 --rubrica "R1=cumple,R2=cumple,R3=cumple,R4=reservas,P2-1=no,P2-2=cumple,P2-3=cumple,P2-4=cumple,P2-5=cumple" --veredicto pausar --texto "<qué pesa, qué riesgos quedan y, si recicla o pausa, qué hacer>"
```

`juicio` solo se registra si la puerta espera un juicio, con `--rubrica` completa (todos los criterios, sin faltar ni sobrar) y `--texto` de 20 caracteres como mínimo. Rechaza lo que no se sigue del registro:

| Regla | Qué comprueba |
| --- | --- |
| R4 | No es «cumple» si una sesión de esta etapa o de las anteriores quedó observada |
| Seguir | Ningún criterio en «no», y además: en la puerta 1, la matriz completa (sin temas ni brechas sin fila) y, si la 1a no se omitió, cada mejora de visibilidad alta o media decidida; en la 2, el checklist automático completo (también K8 y K9); en la 3, ningún umbral incumplido |
| Reciclar | `--sesion` con sesiones de esta etapa no omitidas (puerta 1: 1a, 1b, 1c o 1d; puerta 2: la 2), **cada una una sola vez por puerta**, y algún criterio con reservas o en «no» |
| Pausar | Algún criterio con reservas o en «no» o, en la puerta 2, el checklist incompleto (por ejemplo, hasta que hb-implement haga las tareas de los bloqueantes o hasta que salga la versión que traen los documentos de K9) |
| Iterar | Algún umbral incumplido o algún criterio con reservas o en «no» |
| Retirar | `--metricas` con los `M-…` incumplidos de la medición actual, ninguno contra un umbral supuesto ([medicion.md](medicion.md#puerta-3--seguir-iterar-o-retirar)) |

Un juicio nuevo reemplaza al anterior de esa puerta. Cerrar, revisar, reabrir o reciclar una sesión, o cambiar una fila de la matriz, deja sin efecto el juicio que depende de ella: el juez juzga lo que hay.

### La decisión

- **Modo guiado:** decide el dueño en su terminal, con el juicio delante.
  - `decidir --puerta <n> --juez` aplica el veredicto del juez.
  - Para decidir distinto: `--seguir`, `--reciclar <sesión>`, `--pausar`, `--iterar` o `--retirar "<motivo>"`, con `--motivo "<por qué>"` (10 caracteres como mínimo). Queda como decisión del dueño contra el juez.
  - Ningún agente corre `decidir` en este modo.
- **Modo autónomo:** solo `decidir --puerta <n> --juez`, que corre el orquestador. Para que decida el dueño, primero `encargo --modo guiado`.
- **Reciclar** reabre las sesiones elegidas y las que dependen de ellas (reciclar la 1b reabre también la 1d). Todas reciben el texto del juez como lo que hay que resolver, y su revisor comprueba primero eso.
- **Seguir con reservas:** el texto del juez de la puerta 1 llega a la sesión 2, que lo resuelve o deja escrito por qué no.
- **Pausar** detiene el flujo: `siguiente --json` da `fin` con `estado_final: pausado`. Se retoma con `decidir --puerta <n> --reabrir`, que deja sin efecto la pausa y su juicio, y el juez juzga otra vez con lo que cambió.
- **`--reabrir`** deshace la decisión vigente de una puerta. La de la puerta 1 deshace también la de la 2.
- Cada decisión regenera `reporte.html`.
