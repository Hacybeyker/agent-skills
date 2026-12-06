# Medición (sesiones 1c y 4)

El **analista de datos**, en el modelo intermedio, prepara la medición en la 1c y mide en la 4 con el **jefe de producto**, que propone qué sigue. Los números los calcula `lanzamiento.py`; el analista interpreta. **Sin dato nunca cuenta en contra:** lo que falta queda «sin dato», no como incumplido.

## 1c · Preparar la medición

1. Primera línea **de tu respuesta** (no del entregable): `Sesión 1c · Medición · Analista de datos (<motivo>)`.
2. **Los eventos que ya existen.** Busca en el código las llamadas al SDK de analítica de `proyecto.md` (por ejemplo, `logEvent` o `track`) y anota cada evento con su archivo, o «ninguno». Lo leído va como fuente de tipo código.
3. **Las métricas disponibles**, según el acceso del encargo: los CSV de la consola, una API o, sin acceso, lo que muestra la ficha pública (abajo). Carga lo que haya.
4. **La línea base**, si hay datos: `metricas --linea-base` (sin datos cargados, lo dice y no guarda nada).
5. **Los umbrales**, al menos uno por métrica clave (`umbral`, abajo). La 1c no cierra sin ninguno.
6. **La visibilidad:** cómo se mide si la app se encuentra. En las tiendas, los visitantes, las instalaciones y la conversión de la ficha, y Android vitals; en la web, los clics, las impresiones, el CTR y la posición de Search Console, y Core Web Vitals ([visibilidad.md](visibilidad.md#medir-la-visibilidad)).
7. Escribe `1-medicion.md`: los eventos, las métricas y desde cuándo, la línea base (o «sin línea base») y el plan: cada `U-…` con su métrica, su umbral, su origen y cuántos días después de publicar se mide, también los de la visibilidad. `cerrar --sesion 1c`.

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

Los informes que más sirven para la visibilidad, según las páginas de ayuda vigentes al 2026-12-05 (verifícalas: las columnas cambian):

| Consola | Informe | Columnas que reconoce |
| --- | --- | --- |
| Play Console | La ficha (*store listing*): `Store listing visitors`, `Store listing acquisitions` y `Store listing conversion rate` ([ayuda](https://support.google.com/googleplay/android-developer/answer/6135870)). En la consola, el CTR (visitantes que tocaron Instalar) reemplaza a la conversión antigua ([ayuda](https://support.google.com/googleplay/android-developer/answer/9859173)) | `visitantes_ficha`, `adquisiciones_ficha`, `conversion_ficha` |
| Play Console | Android vitals: tasa de cierres y de ANR percibidos por los usuarios | `tasa_cierres`, `tasa_anr` |
| App Store Connect | Analytics: vistas únicas de la página de producto, impresiones y descargas ([ayuda](https://developer.apple.com/help/app-store-connect-analytics/acquisition/acquisition/)). La API de informes los exporta en texto separado por tabuladores y comprimido: descomprímelo antes | `visitantes_ficha` (`Unique Product Page Views`), `instalaciones` (`Total Downloads`). `impresiones_tienda` (`Unique Impressions`), aparte de las impresiones en Google |
| Search Console | Rendimiento: `Clicks`, `Impressions`, `CTR` y `Position`; la exportación trae hasta 1000 filas ([ayuda](https://support.google.com/webmasters/answer/7576553)). Usa la pestaña por fecha | `clics`, `impresiones`, `ctr`, `posicion` |
| PageSpeed Insights, CrUX o Search Console | Core Web Vitals en el percentil 75 | `lcp` (segundos), `inp` (milisegundos), `cls` |

### Un dato suelto

Sin acceso a la consola, la ficha pública muestra la nota, las valoraciones y las descargas. Un dato suelto lleva su origen:

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py metricas --metrica nota --valor 4.3 --origen ficha --fuente S-1 --fecha 2026-12-05
```

- `--origen ficha` pide `--fuente`: la ficha registrada con `tienda` (que ya carga la nota sola si le diste `--nota`).
- `--origen manual` es un dato que da el dueño.
- **Android vitals de memoria** (las tasas de errores de memoria insuficiente o de bitmaps grandes) no tienen una `--metrica` en el script ni vienen en los CSV que lee `metricas --csv`: escríbelos en `1-medicion.md` (qué se mira, dónde y con qué referencia), sin umbral registrado.
- **Un umbral sin línea base vale:** sin datos, el umbral sale del estándar o del PRD, y `1-medicion.md` dice «sin línea base».
- **La fuente va antes que el umbral que la cita:** registra la fuente (`fuente --sesion 1c …`) y después el umbral con su `S-…` en `--texto`.
- **Una app sin web** no mide visibilidad web: escríbelo y sigue.
- Sin `--fecha`, es la de hoy.
- **Un rango no es una métrica.** Las descargas que la ficha muestra como rango («50+», «1 k+») no se cargan: van en el resumen de la fuente de la ficha. Una nota que la tienda muestra con menos reseñas de las que necesita para mostrarla (o que no muestra) es «sin dato».

## Registrar las fuentes

Cada umbral del estándar y cada lectura del código llevan su fuente:

- **`--fecha`** es la fecha en que la propia página dice que se actualizó. Si la página no la dice, `--vigencia "vigente al AAAA-MM-DD"` con la fecha de hoy.
- **Una lectura del código** (`--tipo codigo`, por ejemplo los eventos de analítica) no lleva fecha ni URL: lleva `--archivo <ruta relativa>[:línea]`.
- **El resumen conserva las condiciones** de la fuente (por ejemplo, «solo con la pantalla bloqueada» o «en 28 días»): el juez valida desde el resumen, no vuelve a leer la página.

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
| `tasa_anr` | Tasa de ANR (usuarios afectados) | Promedio |
| `visitantes_ficha` | Visitantes de la ficha (en App Store, vistas únicas de la página) | Suma |
| `adquisiciones_ficha` | Instalaciones desde la ficha | Suma |
| `conversion_ficha` | Conversión de la ficha (CTR) | Promedio |
| `clics` | Clics en Google | Suma |
| `impresiones` | Impresiones en Google | Suma |
| `impresiones_tienda` | Impresiones en la tienda (App Store Connect) | Suma |
| `ctr` | CTR en Google | Promedio |
| `posicion` | Posición media en Google (menor es mejor) | Promedio |
| `lcp` | LCP en el percentil 75, en segundos | El último valor |
| `inp` | INP en el percentil 75, en milisegundos | El último valor |
| `cls` | CLS en el percentil 75 | El último valor |

Las retenciones, las tasas de cierres y de ANR, la conversión de la ficha y el CTR son **tasas**: `30`, `30%` y `0.3` valen lo mismo (un valor mayor que 1 se lee como porcentaje). Por eso una tasa menor que 1 % se escribe **con su signo**: `0.47%`, no `0.47`, que se leería como 47 %. La posición media no es una tasa: `8.3` es 8,3. LCP, INP y CLS van en la unidad de la tabla, la misma en los datos y en el umbral.

`metricas` sin opciones muestra cada métrica en los últimos días del período (el del encargo, 28 por defecto, o `--dias`) hasta la última fecha con datos, con su origen. Con `--linea-base`, guarda esos valores como la línea base.

## Umbrales

Un umbral es el valor mínimo o máximo de una métrica que se compara después de publicar. Lleva **de dónde sale**:

| `--origen` | Cuándo |
| --- | --- |
| `prd` | La hipótesis más riesgosa, las apuestas de diseño y su criterio de descarte, si existe el PRD de hb-product |
| `encargo` | Lo que el dueño dijo que cuenta como éxito |
| `linea-base` | Sin PRD ni meta del dueño, a partir de la línea base (por ejemplo, no empeorar la tasa de cierres) |
| `estandar` | El umbral que publica la tienda o Google, con su fuente: Android vitals y Core Web Vitals (abajo) |
| `supuesto` | Sin ningún dato: un valor razonable, explícito y que nunca sostiene un retiro |

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py umbral --metrica retencion_d7 --minimo 20% --origen prd --texto "PRD · apuesta A2: el 20 % vuelve a la semana" --dias 28
```

- Lleva `--minimo` o `--maximo` (uno de los dos) y `--texto` (de dónde sale el valor).
- `--dias` es el período que se mide; sin él, el del encargo.
- `umbral --quitar U-…` lo quita y lo deja en el historial.

Los umbrales del estándar, vigentes al 2026-12-05 (verifícalos y registra la página como fuente, y después el umbral que cita su `S-…`):

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py fuente --sesion 1c --tipo oficial --url "https://developer.android.com/topic/performance/vitals" --titulo "Android vitals" --vigencia "vigente al 2026-12-05" --resumen "Umbral de mal comportamiento de ANR percibidos por los usuarios: 0,47 % de los usuarios activos al día, en 28 días; 8 % por modelo de teléfono"
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py umbral --metrica tasa_anr --maximo 0.47% --origen estandar --texto "Android vitals: umbral de mal comportamiento de ANR percibidos (S-12)"
```


| Métrica | Umbral | Fuente |
| --- | --- | --- |
| `tasa_cierres` | `--maximo 1.09%`: el umbral de mal comportamiento de cierres percibidos, en 28 días (8 % por modelo de teléfono) | [Android vitals](https://developer.android.com/topic/performance/vitals) |
| `tasa_anr` | `--maximo 0.47%`: el de ANR percibidos (8 % por modelo) | Lo mismo |
| `lcp` | `--maximo 2.5` (segundos) | [Web Vitals](https://web.dev/articles/vitals) |
| `inp` | `--maximo 200` (milisegundos) | Lo mismo |
| `cls` | `--maximo 0.1` | Lo mismo |

Pasar el umbral de Android vitals puede bajar la visibilidad de la app en Google Play y mostrar una advertencia en su ficha; Core Web Vitals se alinea con lo que premian los sistemas de ranking de Google ([Core Web Vitals](https://developers.google.com/search/docs/appearance/core-web-vitals)).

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

El juez la califica con la rúbrica común y la de la medición: cada métrica con su origen y su fecha (P3-1), la comparación completa con lo que falta como «sin dato» (P3-2) y la decisión que se sigue de los umbrales (P3-3) ([revision.md](revision.md#juez)).

| Veredicto | Cuándo lo acepta `juicio` | Qué sigue |
| --- | --- | --- |
| **Seguir** | Ningún umbral incumplido ni criterio en «no» | La próxima medición, en el mismo período |
| **Iterar** | Algún umbral incumplido o algún criterio con reservas o en «no» | Lo que diga el fundamento (abajo); después, la próxima medición |
| **Retirar** | `--metricas` con los `M-…` **incumplidos** de esta medición que lo sostienen | El dueño retira la app en la consola de cada tienda |

**Retirar es el último recurso.** `juicio` lo rechaza sin `--metricas`, con un `M-…` que cumple o no tiene dato, o con uno que mide contra un umbral **supuesto**: un retiro pide un umbral del PRD, del encargo, de la línea base o del estándar. La falta de datos nunca es motivo. En el **modo autónomo**, el retiro del juez queda **a confirmar por el dueño**: lo confirma con `decidir --puerta 3 --retirar "<motivo>"` o lo deshace con `decidir --puerta 3 --reabrir`. Retirar la app de la tienda lo hace siempre el dueño.

## Lo que la medición descubre

- **Un cambio de código** (un cierre frecuente, un permiso que espanta, el consentimiento que falla): una tarea para hb-implement con su motivo, `tarea --texto "…" --motivo "M-3 · tasa de cierres" --urgencia alta`.
- **La ficha y la visibilidad** (muchas visitas y pocas instalaciones, reseñas que piden algo que la app ya hace, muchas impresiones y pocos clics en Google, la posición que cae): una pasada de la ficha con `ciclo` y `encargo --punto publicada` ([deteccion.md](deteccion.md#una-versión-nueva-ciclo)), con un experimento de la ficha o una mejora `V-…` nueva ([visibilidad.md](visibilidad.md)).
- **Android vitals o Core Web Vitals** sobre el umbral del estándar: una tarea para hb-implement, como un cierre frecuente.
- **El producto** (la hipótesis más riesgosa no se cumple, los usuarios piden otra cosa): una idea nueva o una iteración para **hb-product**, escrita en «Propuesta» con los `M-…` que la sostienen. hb-launch no decide qué construir.
