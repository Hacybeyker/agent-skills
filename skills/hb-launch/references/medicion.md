# Medición (sesiones 1c y 4)

El **analista de datos**, en el modelo intermedio, prepara la medición en la 1c y mide en la 4 con el **jefe de producto**, que propone qué sigue. Los números los calcula `lanzamiento.py`; el analista interpreta. **Sin dato nunca cuenta en contra:** lo que falta queda «sin dato», no como incumplido.

## 1c · Preparar la medición

1. Primera línea: `Sesión 1c · Medición · Analista de datos (<motivo>)`.
2. **Los eventos que ya existen.** Busca en el código las llamadas al SDK de analítica de `proyecto.md` (por ejemplo, `logEvent` o `track`) y anota cada evento con su archivo, o «ninguno». Lo leído va como fuente de tipo código.
3. **Las métricas disponibles**, según el acceso del encargo: los CSV de la consola, una API o, sin acceso, lo que muestra la ficha pública (abajo). Carga lo que haya.
4. **La línea base**, si hay datos: `metricas --linea-base`.
5. **Los umbrales**, al menos uno por métrica clave (`umbral`, abajo). La 1c no cierra sin ninguno.
6. Escribe `1-medicion.md`: los eventos, las métricas y desde cuándo, la línea base (o «sin línea base») y el plan: cada `U-…` con su métrica, su umbral, su origen y cuántos días después de publicar se mide. `cerrar --sesion 1c`.

En una **versión nueva** la 1c se omite y siguen valiendo los umbrales del ciclo anterior.

## Las fuentes de las métricas

### CSV exportados de la consola

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py metricas --csv ~/Descargas/instalaciones.csv
```

- Lee los CSV de Play Console, App Store Connect u otra consola: separados por comas, punto y coma o tabuladores; en UTF-8 o en **UTF-16** (como los que exporta Play Console).
- Necesita una columna de fecha (`Date`, `Fecha`, `Day`, `Period`, `Month`…) y reconoce las columnas por su encabezado, primero exacto y después por contenido (por ejemplo, `Daily User Installs`, `Active Device Installs`, `Total Average Rating`, `Daily Crashes`, `Proceeds`, `Day 7 retention`). Si no reconoce ninguna, dice cuáles busca.
- Entiende los números con separadores de miles, decimales con coma o punto, `%` y símbolos de moneda.
- Varias filas del mismo día (por país o por versión) se suman; las notas y las tasas se promedian.
- Cada carga es un `D-…` con el archivo, las columnas que tomó y el rango de fechas. Si el CSV viene de una API, agrega `--origen api`.

### Un dato suelto

Sin acceso a la consola, la ficha pública muestra la nota, las valoraciones y las descargas. Un dato suelto lleva su origen:

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py metricas --metrica nota --valor 4.3 --origen ficha --fuente S-1 --fecha 2026-12-05
```

- `--origen ficha` pide `--fuente`: la ficha registrada con `tienda` (que ya carga la nota sola si le diste `--nota`).
- `--origen manual` es un dato que da el dueño.
- Sin `--fecha`, es la de hoy.

## Las métricas

| Id | Métrica | Cómo se agrega en un período |
| --- | --- | --- |
| `instalaciones` | Instalaciones | Suma |
| `desinstalaciones` | Desinstalaciones | Suma |
| `activos` | Usuarios activos | El último valor |
| `nota` | Nota media | El último valor |
| `resenas` | Reseñas nuevas | Suma |
| `cierres` | Cierres (crashes) | Suma |
| `anr` | ANR | Suma |
| `sesiones` | Sesiones | Suma |
| `ingresos` | Ingresos | Suma |
| `retencion_d1`, `retencion_d7`, `retencion_d30` | Retención al día 1, 7 y 30 | Promedio |
| `tasa_cierres` | Tasa de cierres (usuarios afectados) | Promedio |

Las retenciones y la tasa de cierres son **tasas**: `30`, `30%` y `0.3` valen lo mismo (un valor mayor que 1 se lee como porcentaje).

`metricas` sin opciones muestra cada métrica en los últimos días del período (el del encargo, 28 por defecto, o `--dias`) hasta la última fecha con datos, con su origen. Con `--linea-base`, guarda esos valores como la línea base.

## Umbrales

Un umbral es el valor mínimo o máximo de una métrica que se compara después de publicar. Lleva **de dónde sale**:

| `--origen` | Cuándo |
| --- | --- |
| `prd` | La hipótesis más riesgosa, las apuestas de diseño y su criterio de descarte, si existe el PRD de hb-product |
| `encargo` | Lo que el dueño dijo que cuenta como éxito |
| `linea-base` | Sin PRD ni meta del dueño, a partir de la línea base (por ejemplo, no empeorar la tasa de cierres) |
| `supuesto` | Sin ningún dato: un valor razonable, explícito y que nunca sostiene un retiro |

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py umbral --metrica retencion_d7 --minimo 20% --origen prd --texto "PRD · apuesta A2: el 20 % vuelve a la semana" --dias 28
```

- Lleva `--minimo` o `--maximo` (uno de los dos) y `--texto` (de dónde sale el valor).
- `--dias` es el período que se mide; sin él, el del encargo.
- `umbral --quitar U-…` lo quita y lo deja en el historial.
- En el punto de partida **medición** la 1c no corre: si no hay umbrales de un ciclo anterior, regístralos antes de `medir`.

## 4 · Medir

La sesión 4 se abre sola cuando toca medir: **28 días** (o los de `encargo --dias`) después de la publicación registrada con `publicar` o de la última medición decidida; en el punto de partida medición, de inmediato. Antes, `siguiente --json` da `tipo: espera` con la fecha (`desde`). El dueño puede pedirla antes: `medir` funciona igual.

1. Primera línea: `Sesión 4 · Medición después de publicar · Analista de datos (<motivo>)`.
2. Carga las métricas del período (`metricas --csv …` o los datos sueltos).
3. Compara:

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py medir [--hasta 2026-12-31] [--dias 28]
```

4. `medir` crea `4-medicion-<fecha>.md` desde su plantilla y escribe la tabla entre `<!-- hb-launch:medicion -->` y `<!-- /hb-launch:medicion -->`: por cada umbral, una fila `M-…` con el valor del período, el umbral, los días con dato, el origen y el estado (**cumple**, **incumple** o **sin dato**). Correrlo otra vez mientras la medición está abierta la recalcula; no edites la tabla.
5. Completa «Lectura» (qué dice cada umbral, qué lo explica y qué falta medir) y «Propuesta» (seguir, iterar o retirar, con los `M-…` que lo sostienen).
6. `cerrar --sesion 4`: pide el archivo sin `<por completar…>`. Después juzga el juez la puerta 3.

Una medición cerrada espera su decisión: `medir` no abre otra hasta que la puerta 3 se decide. Los `M-…` siguen numerándose entre mediciones.

## Puerta 3 · Seguir, iterar o retirar

El juez la califica con la rúbrica común y la de la medición: cada métrica con su origen y su fecha (P3-1), la comparación completa con lo que falta como «sin dato» (P3-2) y la decisión que se sigue de los umbrales (P3-3) ([orquestacion.md](orquestacion.md#juez)).

| Veredicto | Cuándo lo acepta `juicio` | Qué sigue |
| --- | --- | --- |
| **Seguir** | Ningún umbral incumplido ni criterio en «no» | La próxima medición, en el mismo período |
| **Iterar** | Algún umbral incumplido o algún criterio con reservas o en «no» | Lo que diga el fundamento (abajo); después, la próxima medición |
| **Retirar** | `--metricas` con los `M-…` **incumplidos** de esta medición que lo sostienen | El dueño retira la app en la consola de cada tienda |

**Retirar es el último recurso.** `juicio` lo rechaza sin `--metricas`, con un `M-…` que cumple o no tiene dato, o con uno que mide contra un umbral **supuesto**: un retiro pide un umbral del PRD, del encargo o de la línea base. La falta de datos nunca es motivo. En el **modo autónomo**, el retiro del juez queda **a confirmar por el dueño**: lo confirma con `decidir --puerta 3 --retirar "<motivo>"` o lo deshace con `decidir --puerta 3 --reabrir`. Retirar la app de la tienda lo hace siempre el dueño.

## Lo que la medición descubre

- **Un cambio de código** (un cierre frecuente, un permiso que espanta, el consentimiento que falla): una tarea para hb-implement con su motivo, `tarea --texto "…" --motivo "M-3 · tasa de cierres" --urgencia alta`.
- **La ficha** (muchas visitas y pocas instalaciones, reseñas que piden algo que la app ya hace): una pasada de la ficha con `ciclo` y `encargo --punto publicada` ([deteccion.md](deteccion.md#una-versión-nueva-ciclo)).
- **El producto** (la hipótesis más riesgosa no se cumple, los usuarios piden otra cosa): una idea nueva o una iteración para **hb-product**, escrita en «Propuesta» con los `M-…` que la sostienen. hb-launch no decide qué construir.
