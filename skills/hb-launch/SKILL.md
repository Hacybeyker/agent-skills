---
name: hb-launch
description: 'Lleva una app (Android, iOS, web o multiplataforma, nueva o ya publicada) a su tienda o a la web y la mantiene ahí, con un equipo: detecta permisos, SDKs, servicios y datos; revisa las políticas y la ley con fuentes oficiales y fechas; compara el código con la declaración de datos y la política de privacidad; audita la visibilidad con el estándar vigente (ASO en las tiendas, SEO en la web) y propone o aplica las mejoras con hb-implement, verificándolas; prepara la ficha, los documentos legales y los formularios, y mide después de publicar. Lo primero es que no haya ningún strike. Un revisor revisa cada sesión y un juez califica cada puerta; puede correr de forma autónoma y nunca publica sola. Úsala cuando el usuario quiera lanzar o mantener una app en una tienda ("lanza la app", "prepara la ficha de la tienda", "¿mi app cumple las políticas de Google Play?", "revisa la declaración de datos", "mejora el ASO", "revisa el SEO de la web", "¿cómo va la app?", "sigue hb-launch con estado.md", "/hb-launch").'
license: MIT
compatibility: "Requiere un agente con búsqueda y lectura web, y Python 3.8+ (solo librería estándar). Opcional: play-policy-insights, el CLI de android, las herramientas de Chrome DevTools (Lighthouse) y hb-implement para aplicar las tareas. No instala nada; por sí sola no modifica el código de la app."
metadata:
  author: hacybeyker
  version: "0.3.1"
  category: flow
---

# hb-launch

Lleva una app a su tienda (o a la web) y la mantiene bien ahí: **el cumplimiento de las políticas y la ley, la visibilidad (ASO y SEO), la ficha, los documentos legales, los formularios de la tienda y la medición después del lanzamiento**, con decisiones basadas en datos. Lo hace un **equipo de roles** (marketing de producto, legal y cumplimiento, líder técnico, analista de datos y jefe de producto), con un **revisor** que revisa cada sesión y un **juez** que califica cada puerta ([orquestacion.md](references/orquestacion.md)).

- **Cualquier proyecto.** Funciona igual con una app que salió de `hb-product` y con una publicada hace años que nunca pasó por él. Detecta lo que hay y no exige nada de las otras skills ([deteccion.md](references/deteccion.md)).
- **Cualquier plataforma:** Android, iOS, web (cualquier web, PWA o no: Next.js, Angular, Vite, Astro, Hugo, Django… también en un monorepo) o multiplataforma. Con varias tiendas, cada una se trabaja por separado.
- **Visible según el estándar vigente.** Analiza, revisa y verifica lo que hace que la app se encuentre: el ASO en Google Play y App Store, el SEO en la web y los enlaces entre la web y la app. Propone cada mejora (`V-…`) y, si el dueño lo autoriza, la aplica con `hb-implement` y comprueba con la detección que quedó hecha ([visibilidad.md](references/visibilidad.md)).
- **Primero, ningún strike.** Lo que puede provocar el rechazo, la suspensión de la app o un reclamo legal va primero, antes que el ASO ([cumplimiento.md](references/cumplimiento.md)).
- **El código manda.** La declaración de datos, la política de privacidad y la ficha dicen lo que el código hace de verdad, y el script lo comprueba.
- **No es** `hb-release` (versión, changelog y tag), ni `hb-implement` (código), ni `hb-product` (qué construir). Cuando hay que cambiar código, deja la tarea en `tareas.md` para `hb-implement`: **hb-launch nunca modifica la app por sí sola.** Con `encargo --aplicar tareas`, el orquestador manda cada tarea a `hb-implement` (sin commit) y la verifica.

## Lo que cuesta son los tokens

Cada sesión vive en **su propio chat** (o subagente) y pasa el trabajo por `estado.md`. Lo determinista lo hace `scripts/lanzamiento.py`: la detección, las brechas entre el código y lo declarado, la matriz, los límites de la ficha, la coherencia de los documentos, el checklist, las métricas y el paso siguiente. Cada rol corre en el modelo de su nivel: el revisor en uno intermedio, el juez en uno alto y el orquestador en uno económico.

## Reglas

1. **Fuentes oficiales con fecha.** Cada política, ley o término que se cita va registrado con `fuente --tipo oficial` y su fecha (`--fecha`) o su vigencia (`--vigencia "vigente al AAAA-MM-DD"`). Cada fila de la matriz cita al menos una; las políticas cambian, y la fecha dice qué versión se leyó.
2. **Nada inventado sobre el código.** Lo que se dice de la app sale de `proyecto.md` (lo que generó `detectar`) o de una lectura del código registrada (`fuente --tipo codigo --archivo <ruta relativa>`). Si algo no se detecta, se lee y se registra; nunca se supone. Una lectura que sostiene una acción («el botón abre…») dice **a dónde lleva**: la pantalla, la URL o la app.
3. **Cada brecha se cubre.** `cumplimiento --comparar` lista lo que el código hace y la declaración, la política o la ficha no dicen. Cada brecha queda cubierta por una fila de la matriz (`--brechas B-…`), con el estado que legal le dé.
4. **Cada mejora de visibilidad se decide.** `visibilidad` lista lo que falta según el estándar (ASO, SEO técnico, reseñas dentro de la app, enlaces, gráficos). Cada mejora alta o media se decide en la 1a: tarea, ficha, consola o descartada con su motivo, citando la fuente del estándar. `detectar` cierra las que quedaron hechas.
5. **Bloqueante, riesgo o cumple, con su corrección.** Un riesgo lleva su corrección; un bloqueante, su corrección y su urgencia. Lo que se corrige en el código va con `--donde codigo` y queda como tarea para `hb-implement`.
6. **Lo que falta no detiene nada.** Sin `AGENTS.md`, se deduce de los archivos de build; sin PRD, el producto se reconstruye desde el código y la ficha; sin acceso a la ficha o a las métricas, se trabaja con lo que hay y queda como vacío o supuesto. **Sin dato nunca cuenta en contra.**
7. **Los documentos legales siguen al código**, no a una plantilla: la política de privacidad nombra cada SDK con datos, cada servicio que recibe datos y cada dato que sale del dispositivo, en cada idioma y en lenguaje claro. Lo que un entregable promete lo hace el código hoy; si describe una tarea sin hacer, se registra (`tarea --id T-… --asumida-en …`) y se publica con la versión que la trae. Lo publicado no lleva citas: las fuentes van en el registro. La IA no reemplaza a un abogado: lo de riesgo alto va con `--abogado` y lo repite el checklist ([legal.md](references/legal.md)).
8. **Los números y las comparaciones los calcula `lanzamiento.py`:** límites de la ficha, brechas, mejoras de visibilidad, checklist, métricas y umbrales. Tú interpretas: nunca editas a mano ni lees `lanzamiento.json` (para leer, `listar`), y nunca editas `proyecto.md`, `estado.md`, `tareas.md` ni `3-checklist.md`. Lo registrado se corrige con su comando (`fuente --id`, `hallazgo --id`, `tarea --id`), y una sesión aprobada con un error se reabre con `reabrir`.
9. **Autor, revisor y juez nunca son el mismo chat.** El revisor y el juez leen los entregables y el registro, no el chat del autor, y no corrigen nada por su cuenta.
10. **La decisión de cada puerta:** en el **modo guiado** la toma el dueño con el juicio delante (`decidir --seguir|--reciclar …|--pausar|--iterar|--retirar "…"`; contra el juez, con `--motivo`). En el **modo autónomo** se aplica el veredicto del juez (`decidir --puerta <n> --juez`). Ningún autor ni revisor corre `decidir`.
11. **Publicar no se hace solo.** Es irreversible y hacia afuera: el flujo termina en «listo para publicar», con el checklist, los textos para pegar y los comandos. Solo si el dueño configuró una API de publicación y la autorizó en la sesión 0, la puerta 2 aprobada cuenta como esa autorización y publica en la pista elegida (por defecto, la de prueba interna). Retirar una app lo hace siempre el dueño.
12. **Todas las preguntas al inicio.** La sesión 0 hace todas las preguntas del encargo en una sola tanda; en el modo autónomo no pregunta: `encargo --modo autonomo --supuestos` completa lo que falta y lo deja como supuesto, y nadie se detiene después.
13. **Una sesión por chat, y al terminar te detienes**, con el traspaso en `estado.md`. Lo que no depende de otra sesión corre en paralelo. La excepción es el modo orquestado ([orquestacion.md](references/orquestacion.md)).
14. **Privacidad y respeto.** Nada de credenciales en los archivos (las cuentas de prueba para la revisión van en la consola). Nada de marcas, textos ni capturas de la competencia. La ficha no presenta la app como oficial si no lo es.
15. **Salidas acotadas.** Nunca vuelques páginas completas ni CSV: cada fuente se resume en 3 líneas como máximo, **con sus condiciones** («solo con la pantalla bloqueada»), y las métricas se leen con `metricas`. No leas `lanzamiento.py`: usa `--help` y lo que imprime.
16. **Siguiente paso siempre explícito.** En un chat, tu último paso es `lanzamiento.py siguiente`: pega su salida tal cual, como último bloque de tu respuesta y en un bloque de código. Como subagente, devuelve un resumen corto y no pegues `siguiente`: el paso lo pide el orquestador.
17. **Comandos para el usuario:** uno por paso, en un bloque de código y empezando con `cd <ruta absoluta> && ...`. Los que imprime `lanzamiento.py` ya vienen así.
18. **Primera línea de tu respuesta** (no del entregable) en cada sesión: `Sesión <n> · <nombre> · <rol> (<motivo>)`, por ejemplo `Sesión 1b · Cumplimiento · Legal y cumplimiento (Siguiente paso de estado.md)`.
19. **Español neutro** (tú, no vos) en lo que escribas para el dueño; los textos de la ficha y los documentos, en el idioma de cada uno.
20. **Git:** no hagas commit ni push salvo que el usuario lo pida. Si la carpeta del lanzamiento queda dentro de un repo público, la sesión 0 pregunta si se versiona (la estrategia y las métricas pueden ser sensibles).

## Punto de partida

`detectar` lee el proyecto y deja todo en `proyecto.md`; con eso, y con la ficha publicada si existe (`tienda`), se elige el punto de partida, que el dueño puede corregir con `encargo --punto`.

| Punto de partida | Cuándo | Qué se hace |
| --- | --- | --- |
| **Primer lanzamiento** | No hay ficha publicada | Todo lo necesario para salir a la tienda |
| **App publicada** | Hay ficha publicada | Audita lo que hay, corrige lo que arriesga un strike y mejora la ficha |
| **Versión nueva** | Ya pasó por hb-launch y hay una versión nueva (`ciclo`) | Solo lo que cambió: permisos, SDKs, servicios y datos nuevos; se omiten la 1a y la 1c |
| **Medición** | Ya se publicó y toca medir | Directo a la sesión 4 |

## Sesiones

El rol de cada sesión y su modelo los da `siguiente`. Pasan por el revisor la 1a, la 1b, la 1c y la 2; la 1d y la 4 terminan en una puerta y las califica el juez.

| Sesión | Rol | Lee | Hace | Entregable | Después |
| --- | --- | --- | --- | --- | --- |
| 0 · Encargo | Jefe de producto | Esta página y [deteccion.md](references/deteccion.md) | `detectar`, la ficha publicada (`tienda`), todas las preguntas en una tanda y `encargo` | `proyecto.md`, `estado.md` | 1a, 1b y 1c, en paralelo |
| 1a · Ficha y visibilidad (ASO y SEO) | Marketing de producto | [ficha.md](references/ficha.md) y [visibilidad.md](references/visibilidad.md) | La ficha actual o el borrador, las palabras objetivo por idioma, los competidores de las búsquedas, las capturas y la decisión de cada mejora de visibilidad (`visibilidad`) | `1-ficha.md` | Revisor |
| 1b · Cumplimiento | Legal y líder técnico | [cumplimiento.md](references/cumplimiento.md) | El código contra las políticas y la ley, la declaración de datos contra el código, terceros y cuenta: la matriz (`cumplimiento`) | `1-cumplimiento.md` | Revisor |
| 1c · Medición | Analista de datos | [medicion.md](references/medicion.md) | Eventos que ya existen, métricas disponibles, línea base y umbrales (`umbral`) | `1-medicion.md` | Revisor |
| 1d · Plan priorizado | Jefe de producto | [plan.md](references/plan.md) | El plan: primero lo bloqueante, después los riesgos, los hallazgos, la ficha y la medición | `2-plan.md` | **Puerta 1** |
| 2 · Entregables | Marketing, legal y líder técnico | [ficha.md](references/ficha.md) y [legal.md](references/legal.md) | Textos de la ficha por idioma, guion de capturas, documentos legales, formularios y tareas de código (con `--aplicar tareas`, hb-implement las hace en paralelo y `tarea --hecha` las verifica) | `ficha/`, `legal/`, `formularios/`, `tareas.md` | Revisor y **puerta 2** |
| 3 · Publicación | El dueño (o la API autorizada) | `3-checklist.md` | Publica y lo registra con `publicar` | Lo publicado, con su fecha | Medición |
| 4 · Medición | Analista de datos y jefe de producto | [medicion.md](references/medicion.md) | Las métricas del período (`metricas`), `medir` y la lectura | `4-medicion-<fecha>.md` | **Puerta 3** |

Cada sesión se cierra con `lanzamiento.py cerrar --sesion <id>`, que comprueba el entregable. La 1b no cierra con temas o brechas sin fila; la 2 no cierra con documentos que no nombran lo que el código hace o con textos de la ficha fuera de los límites.

### Qué te toca

- **Con un `estado.md`** ("sigue hb-launch con …/estado.md"): corre primero `lanzamiento.py siguiente --carpeta <carpeta>`. Haz el paso que nombra el pedido con el rol que te da; si no lo nombra y hay varios en paralelo, pregunta cuál.
- **Como revisor** ("revisa la sesión 1b de …"): sigue [revision.md](references/revision.md) · Revisor y registra con `revision`.
- **Como juez** ("juzga la puerta 2 de …"): sigue [revision.md](references/revision.md) · Juez, empieza con `listar juez` y registra con `juicio`.
- **En modo orquestado o autónomo:** eres el orquestador; sigue [orquestacion.md](references/orquestacion.md) · Autonomía y decide con `siguiente --json`.
- **Solo la visibilidad** ("revisa el SEO de mi web", "mejora el ASO"): es la misma sesión 0 y después la 1a; `visibilidad` muestra lo que falta desde la detección.
- **Una versión nueva de una app que ya pasó por hb-launch:** `detectar` y después `ciclo` (conserva la matriz, las fuentes, las tareas y las métricas).
- **Solo una consulta** ("¿mi app cumple las políticas?"): dilo en la primera línea y ofrece empezar por la sesión 0; no audites sin registro.

### Sesión 0 · Encargo

1. `lanzamiento.py detectar --proyecto <raíz de la app>` y lee `proyecto.md`. Abre la ficha pública de cada app (las direcciones de «Fichas a buscar»; cómo leerla, en [ficha.md](references/ficha.md#leer-la-ficha-publicada)) y, si está publicada, regístrala: `tienda --tienda google-play --html <página guardada> --descargas … --seguridad-datos "…" --privacidad <enlace>|--sin-privacidad`. Lo que tomes de la ficha para el encargo va con `encargo … --fuente S-…`.
2. Haz **todas las preguntas en una sola tanda**, sin repetir lo que el pedido o la detección ya dicen: tiendas y países; **cuenta de desarrollador personal o de empresa** (cambia los requisitos de verificación y de prueba antes de producción); idiomas de la ficha; objetivo y qué cuenta como éxito (si viene de hb-product, se toma de allí); **dónde se publicarán los documentos legales** y el contacto público de la ficha; el acceso a las métricas (CSV de la consola, una API o ninguno); persona natural o empresa y país de residencia; el modo (guiado o autónomo); quién publica (el dueño, o una API configurada y si la puerta 2 la autoriza); si las tareas de código se aplican con hb-implement (`--aplicar tareas`) o solo se proponen; y si la carpeta del lanzamiento se versiona.
3. Regístralo: `encargo --tiendas … --paises … --idiomas … --cuenta personal|empresa --persona natural|empresa --residencia … --documentos <url|"sin definir"> --contacto … --metricas csv|api|ninguno --modo guiado|autonomo --publica dueno|api [--comando-publicar "…" --autoriza-api si --pista interna] --versionar si|no [--aplicar no|tareas] [--objetivo "…"] [--exito "…"]`. **En el modo autónomo** agrega `--supuestos`: lo que falte toma un valor razonable y queda en «Supuestos sin confirmar» de `proyecto.md`.
4. `lanzamiento.py cerrar --sesion 0`. En el modo guiado, pega la salida: son las sesiones 1a, 1b y 1c, cada una con su rol y su modelo. En el modo autónomo, el orquestador pide el paso con `siguiente --json`. Al abrirse cada sesión, el script deja sus entregables con la plantilla: se leen y se completan. Con `--versionar no` dentro de un repo git, el script deja `launch/.gitignore` con `*` (el `.gitignore` del proyecto no se toca).

## Puertas

Cuando cierran las sesiones de una etapa, el **juez** califica la puerta con la rúbrica común (R1 fuentes oficiales, R2 nada inventado, R3 el encargo, R4 las revisiones) y la de la puerta, cada criterio con «cumple», «reservas» o «no». `juicio` comprueba que el veredicto se siga del registro.

| Puerta | Pregunta | Veredictos |
| --- | --- | --- |
| P1 · Plan | ¿El plan pone primero lo que arriesga un strike, la matriz está completa y cada mejora de visibilidad está decidida? | seguir · reciclar 1a, 1b, 1c o 1d · pausar |
| P2 · Listo para publicar | ¿El checklist automático está completo y todo coincide con el código? | seguir · reciclar la 2 · pausar (por ejemplo, hasta que hb-implement haga las tareas de los bloqueantes) |
| P3 · Medición | ¿Qué dicen las métricas frente a los umbrales? | seguir · iterar (tareas, una pasada de la ficha o una idea para hb-product) · retirar, solo con umbrales incumplidos y su evidencia |

Los criterios, cuándo calificar con reservas, la decisión en cada modo y `--reabrir` están en [revision.md](references/revision.md). Cada decisión regenera `reporte.html`; al terminar una puerta, nombra su ruta.

## Archivos del lanzamiento

```text
launch/                         por defecto en la raíz del proyecto (o la línea `Carpeta:` de `## Lanzamiento` en AGENTS.md)
├── estado.md                   traspaso entre sesiones (lo genera lanzamiento.py)
├── proyecto.md                 lo que detectó la sesión 0, el encargo y los supuestos (lo genera lanzamiento.py)
├── 1-ficha.md · 1-cumplimiento.md · 1-medicion.md
├── 2-plan.md · 3-checklist.md · 4-medicion-<fecha>.md
├── ficha/<idioma>.md           títulos, descripciones, notas y guion de capturas, por tienda
├── legal/                      privacidad, términos, atribuciones y eliminación de datos, por idioma (solo lo que se publica; las fuentes, en legal/notas.md)
├── fuentes/                    copias de lo que ya está publicado, para comparar (por ejemplo, la política vigente)
├── formularios/<tienda>/       seguridad de los datos o etiqueta de privacidad, clasificación y lo demás de la consola
├── tareas.md                   tareas para hb-implement, con su motivo y su urgencia (lo genera lanzamiento.py)
├── lanzamiento.json            registro del script: detección, encargo, fuentes, matriz, brechas, métricas y decisiones
└── reporte.html                el reporte (se regenera al decidir cada puerta)
```

La sección `## Lanzamiento` de `AGENTS.md` (con la línea `Carpeta:`) la escribes tú si el dueño quiere otra carpeta.

## Herramientas

`python3 -I <carpeta-de-la-skill>/scripts/lanzamiento.py <comando> [--proyecto <raíz de la app>] [--carpeta <carpeta>]`, cada uno con `--help`. Los comandos que registran imprimen una línea; los que mueven el flujo, en el modo guiado, terminan con el paso siguiente.

| Comando | Qué hace |
| --- | --- |
| `detectar` | Lee el proyecto sin modificarlo y escribe `proyecto.md`: apps, permisos, SDKs (los de la versión publicada aparte de los de depuración), servicios de terceros, almacenamiento, idiomas e historial |
| `encargo` · `tienda` · `declaracion` | El encargo del dueño (y `--supuestos` en el modo autónomo) · la ficha publicada (`--html` lee la página guardada) · la declaración de datos o la política publicadas |
| `fuente` · `hallazgo` | Registra una fuente (`S-…`, las oficiales con su fecha; varias con `--lote`) o la corrige (`--id`, `--reemplazada-por`) · un hallazgo con sus fuentes (`--para` otra sesión) o lo corrige (`--id`, `--obsoleto`) |
| `cumplimiento` | La matriz (`--tema --estado --fuentes`, `C-…`), su actualización (`--id`) o la comparación entre el código, la declaración y la política (`--comparar`, `B-…`) |
| `visibilidad` | Las mejoras de ASO y SEO que faltan según el estándar (`V-…`), la decisión de una (`--id V-… --tarea|--ficha|--consola|--descartar`) o una que la detección no ve (`--nueva`) |
| `tarea` | Una tarea de código para hb-implement (`T-…`), su corrección (`--id`, con `--asumida-en` si un entregable ya la describe), la marca hecha y la verifica con la detección (`--hecha`) o no aplicada (`--no-aplicada`) |
| `ficha` | Comprueba los textos de `ficha/<idioma>.md`: los límites de cada tienda y las políticas de metadatos |
| `metricas` · `umbral` · `medir` | Carga un CSV de la consola o un dato suelto, o guarda la línea base · registra un umbral (`U-…`) · compara con los umbrales (`M-…`) y abre la sesión 4 |
| `cerrar` · `revision` · `reabrir` | Cierra una sesión · el revisor la aprueba (con notas, si hace falta) o la devuelve · reabre una sesión aprobada por un error que se descubrió después |
| `listar` | Lo registrado, sin cambiar nada: `fuentes`, `hallazgos`, `tareas`, `revisiones`, `umbrales`, `supuestos`, `brechas` y, para el juez, `juez --puerta <n>` |
| `juicio` · `decidir` | El juicio de la puerta · la decisión (el dueño, o `--juez` en el modo autónomo; `--reabrir` la deshace) |
| `checklist` · `publicar` · `ciclo` | Escribe `3-checklist.md` (`--ver`, sin escribir) · registra una publicación · empieza un ciclo nuevo (versión nueva) |
| `siguiente` · `estado` · `reporte` | El paso siguiente (`--json` para el orquestador) · el resumen · el reporte HTML |

Otras skills, por intención y sin depender de sus archivos: `hb-product` (si existe su carpeta, se toman el PRD, los documentos de la 4b, las hipótesis y, en la 1a, las palabras libres y el rival de «Canales» de su estrategia), `hb-implement` (hace las tareas de `tareas.md`, citando su ID), `hb-release` (dueña de la versión y de las notas de la tienda; hb-launch comprueba que no prometan lo que la app no hace) y, si están instalados, `play-policy-insights` y el CLI de `android` para las capturas ([CATALOG.md](../../CATALOG.md)).

## Checklist

- [ ] Primera línea con la sesión, el rol y el motivo; una sesión por chat; en un chat, la última salida es la de `lanzamiento.py siguiente`, en un bloque de código (como subagente, un resumen corto).
- [ ] Todas las preguntas en la sesión 0, en una sola tanda; en el modo autónomo, ninguna parada después y los supuestos listados.
- [ ] Cada política, ley o término con su fuente oficial y su fecha; nada afirmado sobre el código sin la detección o una lectura registrada.
- [ ] Cada tema de cada tienda con su fila y cada brecha cubierta; los bloqueantes con su corrección y su urgencia, primero en el plan.
- [ ] La ficha dentro de los límites, con sus palabras objetivo, sin promesas que la app no cumple ni marcas ajenas sin aclarar que no es oficial.
- [ ] Cada mejora de visibilidad (ASO y SEO) alta o media decidida con el estándar vigente y su fuente; las hechas, verificadas por la detección.
- [ ] Los documentos legales y los formularios nombran cada SDK, servicio y dato del código, sin citas; lo que describen lo hace el código hoy o su tarea dice `--asumida-en`; los avisos de abogado, listados.
- [ ] Las tareas de código en `tareas.md`; el código lo cambia solo hb-implement y solo con `--aplicar tareas`; ninguna publicación ni retiro hechos por la IA sin la autorización del dueño.
- [ ] Ningún `.json` ni archivo generado editado a mano; sin commit ni push no pedidos.
