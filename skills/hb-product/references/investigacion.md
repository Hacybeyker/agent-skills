# Investigación: las 6 líneas (sesiones 1a a 1e y 1h)

Cada línea es una sesión en su propio chat (o en su propio subagente), y las seis corren a la vez. Lee también [evidencia.md](evidencia.md); si la idea es nueva, [analogia.md](analogia.md).

| Sesión | Rol | Línea (clave interna) | Entregable |
| --- | --- | --- | --- |
| 1a · Competencia y mercado | Analista de mercado | `competencia` | `01-investigacion/competencia.md` |
| 1b · Usuarios | Investigador de usuarios | `voz-del-usuario` | `01-investigacion/voz-del-usuario.md` |
| 1c · Demanda | Analista de mercado | `demanda` | `01-investigacion/demanda.md` |
| 1d · Ingresos | Analista de negocio | `monetizacion` | `01-investigacion/ingresos.md` |
| 1e · Legal y cumplimiento | Legal y cumplimiento | `politicas` | `01-investigacion/legal.md` |
| 1h · Factibilidad | Líder técnico | `factibilidad` | `01-investigacion/factibilidad.md` |

Las claves `monetizacion` y `politicas` no cambiaron con los nombres de las sesiones: así los IDs de siempre (`S-MON-…`, `H-POL-…`) siguen valiendo.

## Presupuesto y lista de tareas

**Presupuesto por línea:** 15 búsquedas y 10 lecturas; 20 y 12 si la idea es nueva (`producto.py tipo` lo dice). Si el juez **recicla** la sesión, esa pasada tiene su propio presupuesto, la mitad del original (8 y 5; 10 y 6 en una idea nueva), y es una sola vez por puerta. Si el **revisor la devuelve**, la corrección va en la misma pasada y sin búsquedas nuevas. Al llegar al 80 %, dilo en el chat y cierra con lo que tienes; si te pasas, `cerrar` lo avisa y el revisor y el juez lo ven. Una lectura es una página abierta y resumida, no un resultado de búsqueda.

**Una lectura fallida no cuenta como lectura.** Una página que no se pudo leer (un 403, un muro, un PDF sin una herramienta para extraer su texto) no se registra con `fuente` ni se suma a `--lecturas`. Si deja un hueco, regístralo como vacío por límite de las herramientas: `producto.py vacio --linea <l> --mercado|--idioma|--tienda <v>|--peldano <n> --motivo herramienta --texto "<qué no se pudo leer y por qué>"`.

**Extractos de búsqueda (`fuente --extracto`).** Si el dato está entero en el extracto del buscador, regístralo con `--extracto`: no cuenta como lectura, y para la confianza cuenta como cualquier fuente. Úsalo solo con un dato **puntual y verificable** (una cifra con su fecha y su autor, el precio o la nota de una ficha) y con la **fecha de publicación** en el extracto. **Abre la página** cuando el dato depende del contexto (una reseña, un hilo), cuando el extracto está cortado o sin fecha, o cuando es una norma: una norma vista solo en un extracto no basta sola. Si después la abres, repite `fuente` con la misma URL y sin `--extracto`.

**Varias fuentes de una sola lectura (`fuente --misma-lectura S-…`).** Si una lectura trae varias fuentes (una API que devuelve la ficha de cada mercado, un listado con varias apps), registra la primera como siempre y las demás con `--misma-lectura <ID de la primera>`: cuentan como una lectura. No cambia la independencia ni la confianza.

**Fuentes de un mismo editor (`fuente --editor`).** Lo que un producto publica sobre sí mismo (su ficha en cada tienda y país, su web, su nota de prensa) es **un solo autor**: tres fuentes así no triangulan ([evidencia.md](evidencia.md) · Triangulación). Pasa `--editor C-…` en la web, el blog o la nota de prensa de una app; no en una reseña de usuarios ni en un medio independiente.

1. Primera línea: `Sesión 1c · Demanda · Analista de mercado (<motivo>)`.
2. Lee `00-idea.md` (con el encargo del dueño) y `criterios.md`. No leas los archivos de las otras líneas: están a medias.
3. `producto.py tipo`: el tipo de idea y tu presupuesto. La sesión 0 deja uno provisional y la 1a lo confirma; trabaja con él desde el inicio (si es nueva, por analogía). Vuelve a consultarlo antes de cerrar: si cambió y tu línea no tiene fuentes de los peldaños que pide el tipo nuevo, queda «a revisar por cambio de tipo».
4. `producto.py cobertura --linea <tu línea>`: los mercados, idiomas y tiendas que te tocan. Busca en **cada uno**, no solo en el que más resultados da.
5. Por cada página útil, `producto.py fuente` con la cobertura que aporta (`--mercados`, `--idiomas`, `--tiendas`). Nunca copies la página: 3 líneas en `--resumen`.
6. Cuando una afirmación tiene sus fuentes, `producto.py hallazgo`; los que sostienen el puntaje o una puerta llevan `--critico`. **Cada hallazgo lleva `--implica "<qué hacemos con esto en el producto>"` o `--sin-implicacion "<por qué>"`**: toda la data se usa. Si después encuentras otra fuente, súmala con `hallazgo --id H-… --fuentes S-…` (con tu sesión abierta); la evidencia en contra, con `--id H-… --en-contra S-…`; un error de redacción, con `--id H-… --texto "…"`. La implicación se puede agregar con la sesión cerrada: `hallazgo --id H-… --implica "…"`.
7. **Abogado del diablo:** por cada hallazgo clave, una búsqueda en contra, registrada con `--en-contra S-…` o con `--sin-contra "<qué buscaste en contra>"`.
8. **No te detengas por un dato.** Lo que quedó sin fuentes se registra como vacío con su motivo (`producto.py vacio`, abajo) y, si el producto lo necesita, va en tu archivo como **supuesto**, con cómo lo estimaste. La línea no cierra con huecos sin registrar.
9. Completa tu `.md` con los IDs, tu lectura y la salida de `cobertura`. Lo que no tiene fuente va en «⚠ Sin evidencia». Tus notas para las otras sesiones van en «Para el caso de la oportunidad», no en `estado.md`.
10. `producto.py cerrar --sesion <id> --busquedas <n> --lecturas <n>` (lo de **esta pasada**). Después la revisa el revisor ([equipo.md](equipo.md)); el caso de la oportunidad (1f) no cierra con hallazgos de estas líneas sin implicación.

**No hagas:** escribir en archivos de otra línea, calcular puntajes o tamaños por tu cuenta, recomendar seguir o descartar, ni seguir con otra sesión en el mismo chat.

## Cobertura por mercado, idioma y tienda

La sesión 0 registra el objetivo (`producto.py objetivo --mercados MX,ES --idiomas es,pt --tiendas google-play,app-store`). Cada línea cubre lo suyo; la 1h no tiene cobertura propia.

| Línea | Necesita fuentes de cada |
| --- | --- |
| Competencia | Mercado y tienda |
| Usuarios (`voz-del-usuario`) | Idioma y tienda |
| Demanda | Mercado |
| Ingresos (`monetizacion`) | Mercado |
| Legal y cumplimiento (`politicas`) | Mercado y tienda |

- Una fuente cubre lo que dicen sus etiquetas, con las mismas etiquetas del objetivo. Repetir `fuente` con la misma URL y etiquetas nuevas se las agrega.
- Lo que no se pudo cubrir se registra como **vacío**: `producto.py vacio --linea voz-del-usuario --tienda google-play --motivo herramienta --texto "<qué intentaste y qué pasó>"`. Cualquier línea registra vacíos de cualquier valor del objetivo.

| `--motivo` | Cuándo |
| --- | --- |
| `herramienta` | La página existe, pero tus herramientas no la leen: dinámica, bloqueada o con inicio de sesión |
| `sin-resultados` | Buscaste en ese mercado o idioma y no hay nada sobre el tema. Es evidencia: dilo así en tu archivo |
| `presupuesto` | Se te acabaron las búsquedas antes de llegar |

- **Por peldaño (idea nueva).** Lo buscado sin resultado en un peldaño se registra diciendo dónde: `vacio --linea demanda --peldano 4 --motivo sin-resultados --buscadas "tiendas, foros y prensa" --texto "…"`. Lo que no buscaste no va en `--buscadas`: nómbralo en `--texto` o regístralo con su motivo. Así se distingue lo buscado sin resultado de lo no buscado.
- `producto.py cobertura` lista lo cubierto (✔), los vacíos (⚠) y los huecos sin registrar (✖). Un vacío de algo que ya tiene fuentes es un **vacío parcial**: se muestra, pero no cambia la cobertura.

## Fuentes difíciles

Las reseñas de Google Play y de la App Store, Reddit, los foros, TikTok y YouTube son justo las fuentes de los usuarios, y casi siempre son páginas dinámicas o bloqueadas para una lectura web simple. En este orden:

1. **Herramientas de navegador.** Si las tienes (Claude in Chrome, el navegador integrado de tu herramienta u otro), úsalas para esas páginas: abrir la ficha, ordenar por recientes, filtrar de 1 a 3★ y leer lo visible. Solo lo público, sin iniciar sesión, sin saltar muros y sin automatizar más allá de leer; cada página cuenta como una lectura.
2. **Un CSV que aporta el usuario.** Regístralo como fuente: `producto.py fuente --linea voz-del-usuario --archivo <ruta.csv> --autor "<app> · <tienda>" --publicada auto --tipo usuario --peldano 1 --resumen "…" --tiendas <tienda>`. Léelo con `producto.py resenas --archivo <ruta.csv> [--estrellas 1-3] [--idioma es] [--limite 30]`, que lo muestra sin columnas de autor. Nunca abras el CSV entero en el chat.
3. **Si nada de eso alcanza**, registra el vacío con `--motivo herramienta` y sigue. No es falta de evidencia: es un límite de las herramientas, y el aviso de «dale un navegador» va en «Para el caso de la oportunidad». Reciclar la línea con las mismas herramientas no lo resuelve.

## 1a · Competencia y mercado

| Qué buscar | Dónde |
| --- | --- |
| Top 10 de la categoría por tienda y por mercado | Fichas públicas de las tiendas y sus listas |
| Apps que hacen lo mismo o una parte | Búsqueda en las tiendas con los términos del usuario, «alternativas a <app>», comparativas |
| Datos de cada competidor | Su ficha: descargas, nota, actualización, precio y **modelo de ingresos**, anuncios, tamaño, idiomas, permisos y funcionalidades |
| Intentos anteriores | «<idea> cerró», post-mortems, fichas sin actualizar hace años |
| Distribución (ASO y SEO) | Los resultados de búsqueda en cada tienda, por país e idioma del objetivo; si la idea va a la web, también en Google: quién sale arriba, con qué tipo de página (una app, un artículo, un directorio) y qué palabras quedan libres |

- **Matriz de competidores.** Una fila por competidor con `producto.py competidor --nombre "<app>" --peldano <1-4> --fuentes S-COM-… [--descargas 1M] [--nota 4,2] [--actualizada 2026-03] [--precio "…"] [--modelo "…"] [--anuncios ninguno|pocos|muchos|si|no] [--tamano-mb 80] [--idiomas es,en] [--permisos …] [--sin-conexion si|no|parcial] [--plataformas android,ios] [--funciones "a; b"]`. Repetir el comando con el mismo nombre completa la fila. El peldaño dice qué es: 1 directo, 2 variante, 3 análogo, 4 sustituto. `producto.py matriz` la muestra; pégala en `competencia.md`. Las columnas de funciones vacías son materia prima de la 2a ([diferenciacion.md](diferenciacion.md)).
- **Sustitutos.** Registra siempre cómo se resuelve hoy la necesidad sin una app así (la función del sistema, una hoja de cálculo, un grupo de chat, papel), con `--peldano 4 --sustituto nativo|gratuito|pago --resuelve si|parcial|no`. Sin al menos uno, la 1a no cierra.
- **El rival, informativo.** Si hay una alternativa gratis claramente más fuerte, márcala con `competidor … --rival` (por tienda, con `--tienda`; o `--sin-rival "<por qué>"`). La 2a compara con ella su valor agregado para el posicionamiento. No es un requisito para cerrar ni un criterio de descarte: la paridad no descarta.
- **Tracción.** Desde 100 000 descargas (`traccion_descargas`) o, si la fuente solo da valoraciones, desde 2 000 (`--valoraciones`), o con un respaldo institucional documentado (`--respaldo`). Una nota en `--traccion` es contexto y no cuenta.
- **Tipo de idea.** Confírmalo apenas lo sepas: `producto.py tipo --existente | --variante | --nueva --motivo "<por qué>"`. La 1a no cierra sin confirmarlo.
- **Intentos anteriores.** `producto.py intento --resultado sin-rastro | fracaso-demanda | fracaso-otra-causa --texto "<qué buscaste y qué apareció>" [--fuentes S-…]`. Un fracaso por demanda es evidencia en contra (y puede sostener el motivo K2).
- **Distribución.** Cada consulta en una tienda, o en Google si la idea va a la web, es una fuente `--tipo medido --vivo` con sus etiquetas; lo que muestran va en un hallazgo. Las búsquedas de una misma tienda (o de Google) son un solo autor. En Google, anota también el tipo de página que sale arriba: si son artículos o directorios y no apps, la búsqueda pide contenido, no solo una página de la app. **Cuenta** en el acceso al mercado de la puerta 1 y en el canal de la 2b ([estrategia.md](estrategia.md)).
- **La cantidad de competidores** pesa solo en el acceso al mercado, y solo con evidencia de que copan el canal. Muchos competidores con tracción muestran demanda.

## 1b · Usuarios

| Qué buscar | Dónde |
| --- | --- |
| Dolores, pedidos y quejas de cada competidor | Reseñas de 1 a 3★, por recientes, en cada idioma y tienda (ver «Fuentes difíciles») |
| **Momentos positivos**: qué alegra o alivia | Reseñas de 4 y 5★, hilos de gente que logró lo que buscaba |
| **El recorrido actual** y el trabajo que el usuario quiere resolver (JTBD) | Foros, Reddit, comentarios de YouTube y TikTok, blogs |
| En una idea nueva | Quejas sobre cómo se resuelve hoy (peldaño 4) y la necesidad de fondo (peldaño 5) |

- Cuenta la **frecuencia por competidor**: en cuántas fuentes independientes aparece cada tema. No midas el tamaño del dolor con reseñas: exageran.
- Enlaza cada hallazgo con sus competidores **por su ID en la matriz** (`--competidor C-1,C-3`). Si la fila todavía no existe, regístralo sin enlace (o con la URL de la ficha) y enlázalo después con `hallazgo --id H-VOZ-3 --competidor C-1,C-3`, aunque la 1b ya esté cerrada.
- Lee los datos para construir, no para juzgar: una reseña de alguien que logró su objetivo es un momento que la app puede acompañar, no evidencia en contra.

## 1c · Demanda

| Qué buscar | Dónde |
| --- | --- |
| Volumen y tendencia de búsqueda | Herramientas públicas de tendencias, autocompletado de buscadores y de tiendas |
| Estacionalidad por mercado | La serie de tendencias de 12 meses o más |
| Tamaño de la audiencia | Descargas recientes de los competidores, estadísticas oficiales, reportes del sector |
| En una idea nueva: la necesidad de fondo | Censos, encuestas nacionales e investigación académica (`fuente --clase estadistica\|academica`) |

- Un hallazgo clave de demanda necesita **una fuente `medido`** y **señales actuales**. Las descargas acumuladas son contexto (`fuente --acumulado`).
- En una idea nueva se busca **el problema, no la solución**. El tamaño se estima desde arriba (peldaño 6), como estimación.
- Sin datos, la demanda se estima con su confianza baja: la nota no baja ([puntaje.md](puntaje.md)). Si buscaste y ningún peldaño muestra el problema, dilo tal cual con sus vacíos `sin-resultados`. Descartar por demanda (K2) pide evidencia medida en contra o un intento que fracasó por demanda.

## 1d · Ingresos

Todas las formas de ingreso, no solo las de los competidores: anuncios con su ubicación, valor a cambio de atención, pagos en la app, aportes voluntarios, terceros y empresas, con sus referencias y los costos del dueño. El catálogo y qué buscar están en [ingresos.md](ingresos.md) · Qué investiga la 1d.

## 1e · Legal y cumplimiento

Políticas de cada tienda, leyes de cada país, términos de las APIs y de los contenidos de terceros, requisitos de la cuenta de desarrollador y cada forma de ingreso por tienda y país. Una fuente oficial basta, y `--bloquea <tienda>` marca a la tienda que nombra o rechaza la categoría. El detalle está en [legal.md](legal.md) · 1e.

## Factibilidad

La sesión **1h**, del **líder técnico**: si se puede construir, en cuánto tiempo y con qué costos de operación, con fuentes. Usa el presupuesto de cualquier línea y la línea `factibilidad` (`S-FAC-…`, `H-FAC-…`).

| Qué buscar | Dónde |
| --- | --- |
| El stack y las plataformas del objetivo | La documentación oficial de cada plataforma |
| Servicios y APIs: qué ofrecen, sus límites, sus precios y sus términos | La documentación y la página de precios de cada uno |
| Los datos y los contenidos de los que depende la app | Quién los publica y con qué licencia |
| Los costos de operación al mes | Las páginas de precios: servidor, APIs, dominio, cuenta de desarrollador |

- **Una fuente oficial basta** para un hallazgo de esta línea: la documentación de la API o del servicio.
- **La estimación** se registra con `producto.py factibilidad --semanas <n> --supuestos "<stack, servicios y lo que no cuenta>" [--inaccesible "<qué>"] [--costos <al mes>]`. Estima el **MVP mínimo**, no la visión completa. Repetir el comando la reemplaza; solo vale con la 1h abierta.
- **El script calcula la nota de factibilidad** contra el presupuesto de semanas del dueño: hasta la mitad, 5; hasta tres cuartos, 4; hasta el presupuesto, 3; hasta una vez y media, 2; más, 1. El puntaje de la 1f tiene que coincidir con ella ([puntaje.md](puntaje.md)).
- **`--inaccesible`** es algo de lo que depende la app y el dueño no puede conseguir (una API cerrada, unos datos o una licencia): la nota es 1 y sostiene el motivo K3. Una estimación que no cabe en el presupuesto también.
- **Lo que el dueño pidió que no cuente, no cuenta** (`encargo --no-cuenta`, por ejemplo el backend o el mantenimiento): no sumes esas semanas ni lo trates como riesgo, y dilo en `--supuestos`.
- **`--costos`** son los costos de operación al mes: entran en el ingreso neto de los escenarios de la 2b ([estrategia.md](estrategia.md)).
- La 1h no cierra sin la estimación y al menos un hallazgo de su línea.
