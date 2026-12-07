# Auditoría (sesión 5)

**Auditor de UX y accesibilidad**, en el modelo intermedio. Mide lo implementado contra el sistema y la calidad pedida: capturas, contraste medido, jerarquía, estados, consistencia con los tokens, las heurísticas de Nielsen y el rendimiento. No pasa por el revisor: termina en la **puerta 2**. Solo lee el código y mira la app: no la modifica.

Lee el brief (`proyecto.md`), `tareas.md`, las especificaciones de `screens/` y `components/`, y la plantilla de [5-auditoria.md](../assets/plantillas/5-auditoria.md).

## Herramientas

`detectar` dice cuáles hay, solo las de las plataformas de la app (la web: navegador y Lighthouse; Android e iOS: el emulador). Ninguna se instala ni se arranca: la que falta se registra y la auditoría sigue con lo que hay. **Sin dato nunca cuenta en contra.**

| Herramienta | Para qué | Sin ella se pierde |
| --- | --- | --- |
| Navegador con sus herramientas (Chrome, Chromium o Edge; por ejemplo, Chrome DevTools en el agente) | Capturas a cada ancho y tema, los colores que se pintan de verdad, el desplazamiento horizontal | Las capturas y la prueba de ancho; el contraste se mide con los colores del código |
| Lighthouse (desde DevTools o con `node`/`npx`) | Las medidas de laboratorio: LCP, CLS y TBT | El presupuesto de laboratorio; quedan la traza del navegador y los datos de campo, si los hay |
| `emulador`: el emulador de Android (sus AVD, con `emulator -list-avds` del SDK) o el simulador de iOS (`simctl`, en macOS) | Las capturas del celular y de la ventana grande en la app nativa | Las capturas: `auditar --sin-herramienta emulador`; el contraste se mide con los colores del código |

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py auditar --sin-herramienta lighthouse --motivo "No está instalado; sin node en esta máquina"
```

## 1 · Capturas

Por cada pantalla del brief, **a 375 y a 1280 px de ancho, en claro y en oscuro** (cuatro capturas; en una app nativa, en dp, abajo), guardadas en `audit/screenshots/`:

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py auditar --captura audit/screenshots/inicio-375-claro.png --pantalla inicio --ancho 375 --tema claro
```

- Formatos: PNG, JPEG o WebP. Si la captura está fuera de `audit/screenshots/`, el script la copia ahí como `<pantalla>-<ancho>-<tema>.<ext>`.
- En la web: cambia el ancho de la ventana y el esquema de color con las herramientas del navegador, y comprueba que no haya **desplazamiento horizontal** (A7; WCAG 1.4.10 lo pide a 320 CSS px).
- En una app nativa (sin web en las plataformas): el ancho va en **dp**, el de la ventana del emulador o del simulador, y se exige por tema una captura de celular (menos de 600 dp, por ejemplo 360) y una de ventana grande (600 u 840 dp, la que pida la especificación). El ancho en dp es el de la pantalla del dispositivo (en Android, `adb shell wm size` y `wm density`: px × 160 / densidad); para probar 320 dp sin otro dispositivo, `adb shell wm size` y `wm density` lo cambian y `wm size reset` lo devuelve. El dispositivo real se anota en `5-auditoria.md`. Cualquier ancho de 240 a 3840 se acepta.
- **Capturas de apoyo** (el foco visible, el texto al 200 %, un estado, la reflow a 320): `--caso foco` (o `texto-200`, `cargando`…). Van aparte y no reemplazan las exigidas.
- Sin la herramienta: `auditar --sin-herramienta navegador --motivo "…"` en la web y `--sin-herramienta emulador` en la app nativa.

## 2 · Contraste medido

Al menos un par **por pantalla y por tema**, con los colores que se pintan de verdad (los estilos calculados en el navegador o el valor exacto del código, registrado como lectura), no con los de los tokens:

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py auditar --contraste "#4f5449,#ffffff" --pantalla inicio --tema claro --donde "Texto secundario de cada fila de la lista"
cd <raíz> && python3 -I <skill>/scripts/diseno.py auditar --contraste "#7c8075,#ffffff" --pantalla inicio --tema claro --donde "Borde del campo de búsqueda" --minimo 3
```

El mínimo es 4.5 para el texto (7 si el brief pide AAA) y 3 para el texto grande y para lo no textual (bordes de controles, íconos que informan, el anillo de foco), con `--minimo 3`. Volver a medir la misma pantalla, tema y `--donde` reemplaza la medida anterior; el mismo par con otro `--donde` avisa que duplicaría. Cada medida tiene su id `C-…` (`listar auditoria`): `auditar --contraste-id C-2 --donde "…"` (o `--contraste`, `--minimo`) la corrige y `auditar --contraste-id C-2 --quitar --motivo "…"` la quita; el id acepta también el par `"<frente>,<fondo>"` si señala una sola medida. Prioriza lo que más riesgo tiene: el texto suave, el texto sobre el color primario, los avisos de error y los controles. Un par bajo el mínimo es un hallazgo y bloquea A1.

## 3 · Jerarquía, estados y consistencia

- **Jerarquía y legibilidad (A2):** lo que la pantalla dice que se lee primero se lee primero; el tamaño del texto del cuerpo, el interlineado y el largo de línea; el texto ampliado al 200 % sin perder contenido (WCAG 1.4.4).
- **Estados (A3):** vacío, cargando, error y deshabilitado implementados como dice la especificación. Provócalos (sin datos, red lenta, un campo inválido) y captúralos con `--caso` si puedes. Si un estado o el peor caso que pide un criterio no se puede provocar sin editar el código (los datos locales responden al instante), no lo edites: verifícalo leyendo el código (o su vista previa, si el stack la tiene), regístralo con `fuente --tipo codigo --archivo <ruta> --linea N` y cítalo en `5-auditoria.md` como «verificado en el código (S-…)». Eso es un dato, no «sin dato».
- **Consistencia con los tokens (A4):**

  ```bash
  cd <raíz> && python3 -I <skill>/scripts/diseno.py auditar --codigo
  ```

  Imprime primero su alcance («todo el proyecto» o lo dado). Con `--archivos a,b` (archivos o carpetas) es un escaneo parcial: se registra aparte y no pisa el de todo el proyecto, que es el que cuenta para cerrar. Los íconos del lanzador y los colores totalmente transparentes no cuentan; un recurso de contenido (imágenes de ejemplo) sale con `auditar --excluir <ruta o patrón> --motivo "…"`, y cada escaneo lo imprime. Escanea los archivos de UI: los **colores fijos** (hex, `rgb`/`hsl`, `Color(0x…)`) fuera de la traducción de los tokens y cuántas referencias a tokens hay. Solo lee. Es el mismo conteo que `tarea --hecha`, y nada se omite en silencio: cada exclusión se imprime con su motivo (la traducción copiada al código, «tokens.css: generado por hb-design, excluido»; la carpeta del diseño; la de reportes de hb-implement, que es `reports/` o la `Carpeta de reportes:` del `AGENTS.md`). Cada color fijo que no tenga una razón (un logotipo) es un hallazgo con su tarea.

## 4 · Heurísticas de Nielsen

Las 10 heurísticas de usabilidad de Jakob Nielsen (https://www.nngroup.com/articles/ten-usability-heuristics/), cada una con su estado: `cumple`, `problemas` o `no-aplica` (con `--nota` de 10 caracteres o más que diga por qué no aplica a este producto, por ejemplo N7 sin usuarios expertos ni atajos que ofrecer):

| ID | Heurística |
| --- | --- |
| N1 | Visibilidad del estado del sistema (*Visibility of System Status*) |
| N2 | Relación entre el sistema y el mundo real (*Match Between the System and the Real World*) |
| N3 | Control y libertad del usuario (*User Control and Freedom*) |
| N4 | Consistencia y estándares (*Consistency and Standards*) |
| N5 | Prevención de errores (*Error Prevention*) |
| N6 | Reconocer antes que recordar (*Recognition Rather than Recall*) |
| N7 | Flexibilidad y eficiencia de uso (*Flexibility and Efficiency of Use*) |
| N8 | Diseño estético y minimalista (*Aesthetic and Minimalist Design*) |
| N9 | Ayudar a reconocer, diagnosticar y recuperarse de errores (*Help Users Recognize, Diagnose, and Recover from Errors*) |
| N10 | Ayuda y documentación (*Help and Documentation*) |

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py heuristica --n N1 --estado cumple --nota "Cada acción muestra su estado: cargando, guardado y error"
cd <raíz> && python3 -I <skill>/scripts/diseno.py heuristica --n N5 --estado problemas --nota "Eliminar un elemento no pide confirmación ni permite deshacer (A-2)"
```

### Hallazgos y severidad

Cada problema es un hallazgo `A-…` con su heurística, su severidad, su pantalla y su corrección. La severidad usa la escala de Nielsen (https://www.nngroup.com/articles/how-to-rate-the-severity-of-usability-problems/), que combina la frecuencia, el impacto y la persistencia:

| Severidad | Significado |
| --- | --- |
| 0 | No es un problema de usabilidad |
| 1 | Solo cosmético: se corrige si sobra tiempo |
| 2 | Problema menor: prioridad baja |
| 3 | Problema mayor: importante corregirlo, prioridad alta |
| 4 | Catástrofe de usabilidad: hay que corregirlo antes de lanzar |

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py hallazgo --heuristica N5 --severidad 3 --pantalla carrito --texto "Eliminar un producto no se puede deshacer" --correccion "Mostrar un aviso con la opción de deshacer durante unos segundos"
cd <raíz> && python3 -I <skill>/scripts/diseno.py hallazgo --id A-2 --resuelto "Aviso con deshacer agregado en T-9 y verificado en la captura"
```

Un hallazgo de severidad 3 o 4 abierto impide seguir en la puerta 2 (A5): se corrige con una tarea (la 3 reciclada o una tarea nueva) o la puerta se pausa. Un problema de contraste también es un hallazgo (N8 o N4, según el caso), con el par medido.

### Tareas o hallazgos de especificación

Lo que hay que corregir **en el código** va como `tarea` (hb-implement la aplica). Lo que exige cambiar **los tokens, los componentes o las pantallas** no es una tarea ni se edita: es un hallazgo con la sesión que afecta (`--heuristica` es opcional) y decide el juez (reciclar). La auditoría no edita la carpeta del diseño (salvo `audit/`) ni corre `reabrir`; `tarea --hecha` avisa si un archivo de `tokens/`, `components/` o `screens/` cambió después de cerrar su sesión.

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py hallazgo --sesion-afectada 2 --severidad 2 --pantalla todas --texto "El borde de los campos no tiene token" --correccion "Agregar color.border.input en la sesión 2"
```

Si un hallazgo de especificación resulta ser del código, `hallazgo --id A-… --sesion-afectada no --heuristica N…` le quita la sesión afectada (y al revés, `--sesion-afectada 2|3` se la pone).

Si la corrección de un hallazgo es una decisión del dueño (la marca, un texto legal), sale de los abiertos con su motivo y aparece en el reporte y en el fin, como las tareas del dueño:

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py hallazgo --id A-3 --para-duenio "Cambiar el logotipo lo decide la marca"
```

## 5 · Rendimiento

El presupuesto del brief; por defecto, Core Web Vitals «bueno» (https://web.dev/articles/vitals): **LCP ≤ 2.5 s, INP ≤ 200 ms y CLS ≤ 0.1**, en el percentil 75, por separado en móvil y en escritorio, con datos de campo.

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py auditar --medida lcp=2.1 --medida cls=0.02 --origen lighthouse --pantalla inicio
```

- **Laboratorio:** Lighthouse no mide INP (no hay interacción); registra TBT como sustituto (`--medida tbt=180`), y TBT no es una Core Web Vital. Al cerrar, una medida de `tbt` cubre la de `inp`; se compara con un presupuesto solo si el brief fija `tbt` (no hay una cifra oficial verificada para TBT).
- Volver a registrar la misma pantalla, métrica y origen reemplaza la medida anterior.
- **Traza:** si la herramienta de Lighthouse que tienes no trae la categoría de rendimiento, regístralo (`auditar --sin-herramienta lighthouse --motivo "la herramienta no trae la categoría de rendimiento"`), mide con una traza de rendimiento del navegador y registra con `--origen traza` (cuenta como laboratorio, igual que Lighthouse).
- **Campo:** si el dueño tiene datos de usuarios reales, van con `--origen campo`; una medida a mano, con `--origen manual`.
- **Apps nativas:** Core Web Vitals son de la web: el supuesto es `presupuesto: no aplica` (o `brief --presupuesto no-aplica`), sin medidas que exigir ni herramienta que registrar como ausente. Si el dueño fija uno, el arranque va como `ttid` y `ttfd` en ms (`brief --presupuesto "ttid=<ms>,ttfd=<ms>"`, medido con `--origen traza` o `manual`; sin forma de medirlo, `auditar --sin-herramienta medidas --motivo "…"`). Para investigar el rendimiento de una app Android está `hb-performance`.
- Sin herramienta: `auditar --sin-herramienta lighthouse --motivo "…"`. Sin dato, A6 no cuenta en contra.

## 6 · El reporte escrito y cerrar

Completa `audit/5-auditoria.md`: el alcance y las herramientas (con lo que no se pudo medir), las capturas, el contraste, la jerarquía, los estados, la consistencia con los tokens, las heurísticas con sus hallazgos, el rendimiento, celular y escritorio, y la conclusión con lo que queda abierto. Sin marcas `<por completar: …>`. Para revisar lo registrado: `listar auditoria` y `listar hallazgos`.

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py cerrar --sesion 5
```

Exige las 10 heurísticas con estado; por cada pantalla, las capturas a 375 y 1280 px en claro y oscuro (en una app nativa, celular y ventana grande en dp) o la herramienta registrada como ausente; al menos un contraste medido por pantalla y tema; las medidas del presupuesto o la herramienta ausente; `5-auditoria.md` completo; y `auditar --codigo` corrido. Las tareas que dejaste no impiden cerrar. Después viene la **puerta 2** ([revision.md](revision.md#juez)) o, si dejaste tareas, su aplicación y la reverificación.

## Reverificación

Con la 5 cerrada, las tareas de la auditoría se aplican (con `--aplicar tareas`, el orquestador; sin él, el dueño), y la puerta 2 espera. Cuando no queda ninguna abierta y alguna se hizo, la 5 **se reabre una sola vez** con un texto propio: vuelve a medir **solo lo que tocaron esas `T-…`** (sus pantallas y sus archivos), reemplaza las capturas y los contrastes afectados (la misma pantalla, ancho, tema y lugar reemplazan el registro anterior), corre `auditar --codigo --archivos <los de las tareas>`, marca resueltos los hallazgos corregidos (`hallazgo --id A-… --resuelto "…"`), vuelve a calificar la heurística cuyo único problema se resolvió (`heuristica --n N8 --estado cumple --nota "… (A-2 resuelto)"`) y actualiza solo las secciones afectadas de `5-auditoria.md`. Si una tarea tocó un componente compartido, el texto de la reverificación nombra los otros archivos que lo usan: mira también esas pantallas. Las capturas que prueban algo fuera de los anchos exigidos (el foco, el texto al 200 %) van con `--caso`. Al cerrarla, va al juez. Si en la reverificación aparece una tarea nueva, se aplica antes del juez, pero la 5 no vuelve otra vez. Si todas quedaron `--no-aplicada`, no hay reverificación.
