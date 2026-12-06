# Cumplimiento (sesión 1b)

**Legal y cumplimiento** con el **líder técnico**, en el modelo alto. El objetivo es **ningún strike**: nada que pueda provocar el rechazo, la suspensión de la app o un reclamo legal queda sin su corrección, y eso va primero en el plan. El líder técnico dice qué hace el código; legal, qué piden las políticas y la ley.

**La IA no reemplaza a un abogado.** Lee las normas en su fuente oficial, reduce el riesgo y dice dónde queda. Lo de riesgo alto va con `--abogado` ([legal.md](legal.md#revisión-de-un-abogado)).

1. Primera línea: `Sesión 1b · Cumplimiento · Legal y cumplimiento (<motivo>)`.
2. Lee `proyecto.md` y corre `cumplimiento --comparar` (las brechas).
3. Por cada tienda, revisa cada tema (abajo) en su fuente oficial y regístralo con `fuente --tipo oficial`.
4. Una fila por tema con `cumplimiento`, y cada brecha cubierta por una fila.
5. Escribe `1-cumplimiento.md` (el razonamiento; la matriz vive en el registro) y `cerrar --sesion 1b`.

## Las fuentes

Las políticas cambian: **la fecha dice qué versión se leyó**. Una fuente oficial lleva `--fecha` (la de la política o su última actualización) o `--vigencia "vigente al AAAA-MM-DD"` si la página no tiene fecha; sin ninguna de las dos, `fuente` la rechaza.

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py fuente --sesion 1b --tipo oficial --url "https://support.google.com/googleplay/android-developer/answer/10787469" --titulo "Google Play · Seguridad de los datos" --vigencia "vigente al 2026-12-05" --resumen "El formulario incluye lo que recogen los SDKs; lo que no sale del dispositivo no se declara"
```

Un blog que resume una política es `terceros` y no alcanza. Lo leído en el código va con `--tipo codigo` y la ruta del archivo ([deteccion.md](deteccion.md#lo-que-no-reconoce)). El mismo archivo puede ser varias fuentes si cada lectura dice algo distinto (su `--resumen`); solo se rechaza la que repite el mismo resumen.

- **Una ley en PDF:** prefiere su versión HTML oficial (el boletín o el portal del gobierno). Si solo hay PDF, léelo con la herramienta de tu agente que lee PDF o páginas web; cita el artículo y la fecha de la versión, no la del día en que lo leíste.
- **No vuelvas a abrir lo que ya resume una guía:** las páginas que esta referencia cita con su vigencia se citan así (con su URL y «vigente al …» de tu fecha de lectura) si lo que necesitas está en el resumen; ábrelas cuando necesites un detalle que el resumen no tiene.
- **La política del dueño ya publicada** (y la ficha) es `--tipo tienda`: dice lo que el dueño publicó, no lo que exige la tienda.
- **Corregir lo registrado:** `fuente --id S-… --resumen|--titulo|--fecha|--vigencia|--url`, y en una lectura del código, `--archivo <ruta>[:línea]` (relativa a la raíz del proyecto). Un hallazgo de otra sesión se contesta con `hallazgo --id H-… --respuesta "<qué se hizo, por ejemplo: lo cubre C-14>"`; sigue vigente, y la respuesta sale en `listar hallazgos`.
- **Lo que deduces y no está escrito** (por ejemplo, el país de una persona por el idioma de su ficha) va en el resumen con «(inferido)», y en el encargo, como supuesto.

## La matriz

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py cumplimiento --tienda google-play --tema permisos --elemento ACCESS_BACKGROUND_LOCATION --estado bloqueante --correccion "Quitar la ubicación en segundo plano: la app solo la usa con la pantalla abierta" --urgencia alta --donde codigo --fuentes S-3,S-7 --brechas B-2
```

| `--estado` | Qué pide |
| --- | --- |
| `cumple` | `--fuentes` con al menos una oficial |
| `riesgo` | Lo mismo, más `--correccion` (qué hacer para cumplir) y `--donde`. La urgencia es media si no la das |
| `bloqueante` | Lo mismo, más `--urgencia alta|media|baja`. Lo que puede provocar un rechazo o una suspensión |
| `no-aplica` | `--fuentes` (puede bastar la lectura del código) |

- **Cada fila cita una fuente oficial**, salvo el tema `tecnico` (una revisión del código, que cita la lectura) y las filas que no aplican.
- **`--tema`:** `permisos`, `datos`, `anuncios`, `pagos`, `terceros`, `cuenta`, `clasificacion`, `marcas`, `privacidad`, `ley`, `tecnico` u `otro`.
- **`--tienda`:** una o varias; sin ella, la fila vale para todas las del encargo.
- **`--elemento`:** lo que revisa, como lo nombra `cumplimiento` en «Temas sin fila»: el permiso (`ACCESS_BACKGROUND_LOCATION`), el id del servicio (`tmdb`, el que `proyecto.md` muestra junto al nombre) o del SDK.
- **`--donde`:** `codigo`, `ficha`, `consola`, `documentos`, `cuenta` u `otro`. **`--donde codigo`** crea la tarea para hb-implement en `tareas.md` (`T-…`), con la fila como motivo; la de un bloqueante bloquea la publicación hasta que se marca hecha (`tarea --hecha T-… --nota "<PR>"`).
- **`--abogado`:** revisión de un abogado recomendada antes de publicar; el checklist lo repite.
- **Actualizar una fila:** `cumplimiento --id C-4 --estado cumple --nota "<qué cambió>"`. Pasar de riesgo o bloqueante a cumple la marca resuelta y guarda el historial. Cada cambio deja sin efecto el juicio de las puertas 1 y 2. Si la fila pasa a riesgo o bloqueante con `--donde codigo`, se crea su tarea; si ya la tenía, la tarea bloquea o no según el estado nuevo.
- `cumplimiento` sin opciones lista la matriz, las brechas sin fila y los temas sin fila.

## Brechas

`cumplimiento --comparar` recalcula lo que **el código hace y la declaración, la política o la ficha no dicen**. Cada brecha (`B-…`) conserva su ID; la que ya no aparece queda resuelta, no se borra.

| Tipo | Qué es |
| --- | --- |
| `no-declarado` | El código recoge o envía un dato que la declaración publicada no dice (por tienda) |
| `sin-declaracion` | La app está publicada y su declaración de datos no está registrada |
| `sin-politica` | La ficha publicada no enlaza una política de privacidad |
| `politica` | La política publicada no nombra un SDK, un servicio o un dato del código |
| `permiso-sensible` | Un permiso con política propia en Google Play, que puede pedir una declaración en la consola |
| `sin-atribucion` | No se encontró en la interfaz la atribución que pide un servicio de terceros (si la interfaz ya lo nombra, lo dice: hay una atribución parcial, sin el aviso que piden sus términos) |
| `contradiccion` | La declaración de datos dice «no se recogen datos» y la política publicada dice que sí recoge algo (por tienda) |
| `receptores` | La declaración dice «no se recogen datos» y un servicio de terceros recibe la IP y lo consultado en cada llamada: decide si es efímero o se declara (por tienda) |
| `desarrollo` | Un SDK de depuración, de respuestas simuladas o de registro de red va en la versión publicada |
| `host` | La app llama a un host que no es un servicio identificado |
| `sin-xcprivacy` | La app iOS no tiene `PrivacyInfo.xcprivacy` |
| `nuevo` | En una versión nueva: un permiso, SDK, servicio o host nuevo desde la última publicación |

La declaración y la política publicadas se registran para compararlas:

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py declaracion --tienda google-play --datos ids-dispositivo,actividad-app --comparte ids-dispositivo --fuente S-2
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py declaracion --politica fuentes/publicada-privacidad.md
```

`--datos` lleva las categorías de `proyecto.md` (o `ninguno`). Una declaración vacía frente a una política que dice «recopilamos…» es la brecha `contradiccion`, y en la matriz va como bloqueante: lo publicado hoy se contradice. La política publicada se guarda como texto en `fuentes/` (nunca en `legal/`, que guarda solo lo que se va a publicar; cómo leerla, en [legal.md](legal.md#las-políticas-que-ya-están-publicadas)). Cada brecha queda cubierta por una fila con `--brechas B-…` (en `cumplimiento --id`, `--fuentes` y `--brechas` se suman a las que ya tiene, no las reemplazan), con el estado que legal le dé: una brecha no es siempre un incumplimiento (un dato que no sale del dispositivo no se declara).

## Temas por tienda

`cumplimiento` lista los que faltan; la 1b no cierra ni se aprueba sin ellos.

| Tienda | Temas que pide |
| --- | --- |
| Google Play y App Store | `datos`, `privacidad`, `ley`, `cuenta`, `clasificacion`, `marcas` y una fila de `permisos` por cada permiso de la versión publicada |
| Web | `privacidad`, `ley` y `marcas` |
| Todas, si aplica | `anuncios` con un SDK de anuncios, `pagos` con uno de pagos y `terceros` por cada servicio detectado |

En una **versión nueva** se piden `datos`, `privacidad` y `ley` (o `privacidad` y `ley` en la web), y solo los permisos y servicios nuevos; las filas del ciclo anterior siguen valiendo.

## Qué revisar en cada tienda

Lo que sigue es lo vigente al 2026-12-05, cuando se escribió esta guía: **verifícalo siempre en la fuente oficial** y cita la fecha de tu lectura. Las direcciones son el punto de partida.

### Permisos

Cada permiso con su uso en el código y su justificación; el que no se usa, como tarea para quitarlo.

- **Google Play** revisa con una política propia los permisos que dan acceso a información sensible, y varios piden una declaración en la consola: SMS y registro de llamadas, ubicación en segundo plano, acceso a todos los archivos, `QUERY_ALL_PACKAGES`, fotos y videos (si el selector de fotos del sistema no alcanza), `USE_EXACT_ALARM`, `USE_FULL_SCREEN_INTENT`, accesibilidad, VPN y `REQUEST_INSTALL_PACKAGES`, según la [política de permisos y APIs con información sensible](https://support.google.com/googleplay/android-developer/answer/16558241) vigente al 2026-12-05 (verifícala: anuncia restricciones nuevas, como el acceso amplio a los contactos). Los tipos de servicio en primer plano tienen su propia declaración.
- El script marca como `permiso-sensible` una lista fija de esos permisos (incluidos `READ_CONTACTS` y `WRITE_CONTACTS`, por la restricción anunciada); no reemplaza la lectura de la política. La ubicación precisa en primer plano no pide declaración, pero sí su fila de permiso y su dato en la declaración.
- **App Store:** cada clave `NS…UsageDescription` explica en el idioma del usuario para qué se pide; ninguna función puede exigir un permiso que no necesita (guía 5.1.2 de las [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/), vigente al 2026-12-05, verifícala).

### Declaración de datos

- **Google Play · Seguridad de los datos:** cada dato que la app **o sus SDKs** recogen (que sale del dispositivo) o comparten con terceros, comparado con lo declarado. Lo que se procesa solo en el dispositivo no se declara. El formulario es obligatorio aunque la app no recoja nada, y pide el enlace a la política de privacidad, según la [ayuda de Seguridad de los datos](https://support.google.com/googleplay/android-developer/answer/10787469) vigente al 2026-12-05 (verifícala). Una declaración inexacta puede bloquear actualizaciones o retirar la app.
- **Apple · etiqueta de privacidad:** los datos usados para rastrear, los vinculados al usuario y los no vinculados ([App Privacy Details](https://developer.apple.com/app-store/app-privacy-details/)).
- **App Tracking Transparency:** rastrear la actividad del usuario entre apps de otras empresas pide su permiso explícito con ATT (guía 5.1.2(i), vigente al 2026-12-05, verifícala). Un SDK de anuncios con el IDFA es el caso típico.
- **Manifiesto de privacidad:** `PrivacyInfo.xcprivacy`, con las APIs de uso declarado («required reason APIs») y lo que recogen los SDKs, que Apple exige en los envíos desde el 1 de mayo de 2024 ([Privacy manifest files](https://developer.apple.com/documentation/bundleresources/privacy-manifest-files); verifica las reglas vigentes).

### Los datos que salen en cada llamada

- **Cada llamada a un servicio le entrega la dirección IP** del dispositivo (y los encabezados de la petición). Si la clave de la API va en la URL, el servicio también la recibe: es una credencial del desarrollador, no un dato del usuario, pero sí un secreto expuesto en el cliente (tema `tecnico`). La política nombra a cada servicio que la app llama como destinatario.
- **Google Play y la IP:** su [ayuda de Seguridad de los datos](https://support.google.com/googleplay/android-developer/answer/10787469) (sin fecha en la página, leída el 2026-12-06) no tiene un tipo de dato «dirección IP»: dice que la recogida, el uso y el intercambio de las IP se declaran según su uso, y que si la IP se usa para determinar la ubicación, se declara ese tipo de dato (la ubicación aproximada o precisa «inferida, por ejemplo, mediante la dirección IP»). «Recoger» es transmitir datos fuera del dispositivo, también por los SDKs y hacia servidores de terceros; lo que se procesa de forma efímera (solo en memoria y no más de lo que dura la petición) se incluye igual en el formulario, aunque, si cumple esa definición, no se muestra en la ficha.
- Lo que dice esa página es el criterio: regístrala como fuente con su fecha y decide con ella, por dato, qué se declara.
- `cumplimiento --comparar` separa los servicios que **reciben datos** en cada llamada de los que solo son **fuente** de lo que la app muestra, y `proyecto.md` lo dice en cada servicio.
- **La caché de un servicio y la de la app no son lo mismo.** Lo que un servicio pide sobre sus datos (por ejemplo, no guardarlos más de cierto tiempo) se compara con lo que la app guarda de ellos (una base local o una caché de imágenes como la de Coil o Glide), no con lo que la app pide.

### Fuente o destinatario de los datos

- **Destinatario:** el servicio que la app llama (o que llama un SDK). Recibe al menos la IP y lo que vaya en la petición; va en la política de privacidad y, si corresponde, en el formulario de datos.
- **Fuente:** el servicio de donde vienen los datos que la app muestra, con su atribución en la interfaz, sin que la app lo llame (por ejemplo, la disponibilidad en plataformas de streaming que una API de películas entrega y que viene de otra empresa). No recibe nada del usuario: va en `atribuciones`, y la política solo lo nombra para decir que no recibe datos.
- Si la app sí lo llama (aunque sea para un logo o un enlace profundo), es destinatario.

### Anuncios

- Formatos, frecuencia y que no se confundan con el contenido de la app ([políticas de Google Play](https://play.google.com/about/developer-content-policy/)).
- **Consentimiento donde la ley lo pide.** Para servir anuncios personalizados en el Espacio Económico Europeo y el Reino Unido (desde el 16 de enero de 2024) y en Suiza (desde el 31 de julio de 2024), Google pide una plataforma de consentimiento certificada por Google e integrada con el TCF de IAB, según su [ayuda de AdMob](https://support.google.com/admob/answer/13554116) vigente al 2026-12-05 (verifícala). La solución de Google es el SDK UMP; sin ella, es una tarea para hb-implement.
- **Menores y familias.** Si el público objetivo incluye niños, Google Play pide solo SDKs de anuncios autocertificados para familias, sin publicidad basada en intereses para niños ni usuarios de edad desconocida, y sin transmitir el ID de publicidad de niños, según su [política de familias](https://support.google.com/googleplay/android-developer/answer/9893335) vigente al 2026-12-05 (verifícala). Es un tema de abogado.
- **ID de publicidad (Android).** Una app que apunta a Android 13 o superior y usa el ID de publicidad declara en el manifiesto el permiso `com.google.android.gms.permission.AD_ID`; algunos SDKs (como el de Google Mobile Ads) ya lo declaran y se fusiona con el manifiesto de la app aunque ella no lo escriba, según la [ayuda del ID de publicidad](https://support.google.com/googleplay/android-developer/answer/6048248) (sin fecha en la página, leída el 2026-12-06). Sin ese permiso, el ID llega como una cadena de ceros ([ayuda de AdMob](https://support.google.com/admob/answer/11402075)). Revisa el manifiesto **final** (el fusionado) aunque la app no tenga anuncios: un SDK de analítica también puede traerlo.
- **La declaración del ID de publicidad** en «Contenido de la app» de Play Console pregunta si la app usa el ID de publicidad y para qué. Ninguna página oficial de la ayuda leída el 2026-12-06 trae el texto de esa pregunta: léelo en la consola y responde lo mismo que dice el manifiesto final y la seguridad de los datos (va en `formularios/google-play/contenido-app.md`).

### Pagos

Cada forma de cobro, por tienda **y por país** (incluidas las propinas, las donaciones y los enlaces externos):

- **Google Play:** lo digital (funciones, suscripciones, versión sin anuncios, monedas virtuales) va con la facturación de Google Play; los bienes y servicios físicos y las donaciones exentas de impuestos, no. La app no puede llevar al usuario a otro medio de pago salvo en los programas de facturación alternativa o de enlaces externos de los países que los admiten, según la [política de pagos](https://support.google.com/googleplay/android-developer/answer/9858738) vigente al 2026-12-05 (verifica el país).
- **App Store:** desbloquear funciones o contenido digital va con compras dentro de la app; las propinas a desarrolladores o creadores, también. Los botones y enlaces externos a otros medios de pago están permitidos en la tienda de Estados Unidos y, en otras, solo con los permisos especiales de cada país. Recaudar para causas benéficas lo hacen solo las organizaciones aprobadas (guías 3.1.1, 3.1.1(a), 3.1.3 y 3.2.2 de las [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/), vigentes al 2026-12-05; verifícalas).
- Los pagos fuera de la tienda llevan `--abogado`.

### APIs y contenidos de terceros

Por cada servicio de `proyecto.md`: sus **términos**, la **atribución** que piden y si permiten el **uso comercial**. Un ejemplo con una API de datos de películas, como TMDB:

- Sus [términos de uso de la API](https://www.themoviedb.org/api-terms-of-use) (última actualización del 20 de octubre de 2023, leídos el 2026-12-06), en el punto 3, piden el logo de TMDB, menos prominente que el de la app y sin sugerir aval, y este aviso, en un lugar destacado: «This [website, program, service, application, product] uses TMDB and the TMDB APIs but is not endorsed, certified, or otherwise approved by TMDB.» Su [FAQ](https://developer.themoviedb.org/docs/faq) trae una versión más corta («This product uses the TMDB API but is not endorsed or certified by TMDB.»), pide la atribución en la sección «Acerca de» o «Créditos» de la app y uno de los [logos aprobados](https://www.themoviedb.org/about/logos-attribution), sin cambiarle el color ni la proporción. Los términos son el contrato: usa su texto. La licencia estándar **no permite el uso comercial**, que pide un acuerdo escrito aparte, y cuenta como comercial ganar dinero con anuncios. Una app con anuncios sin ese acuerdo es un bloqueante, con `--abogado`.
- Los datos de plataformas de streaming que TMDB entrega vienen de JustWatch, y la [referencia de esos endpoints](https://developer.themoviedb.org/reference/tv-season-watch-providers) pide atribuirlos a JustWatch. Si la app no llama a JustWatch, es una fuente, no un destinatario (arriba). Los [términos de uso de JustWatch](https://support.justwatch.com/article/just-watchs-terms-of-use) (actualizados el 5 de mayo de 2026, leídos el 2026-12-06) limitan su servicio al uso personal y no comercial y prohíben reproducir su contenido con fines comerciales: un uso comercial de esos datos lleva `--abogado`.

Son datos de una lectura: **legal lee los términos vigentes y los cita con su fecha**. `proyecto.md` dice si la atribución aparece en la interfaz; si no, es la brecha `sin-atribucion` y una tarea de código.

### Cuenta de desarrollador

- **Google Play:** las cuentas personales creadas después del 13 de noviembre de 2023 hacen una prueba cerrada con al menos 12 testers inscritos de forma continua durante 14 días antes de pedir el acceso a producción, según la [ayuda de requisitos de prueba](https://support.google.com/googleplay/android-developer/answer/14151465) vigente al 2026-12-05 (verifica los números: ya cambiaron antes). El checklist lo repite en un primer lanzamiento con cuenta personal.
- **Nivel de API objetivo:** desde el 31 de agosto de 2026, las apps nuevas y las actualizaciones apuntan a Android 16 (API 36) o superior, con prórroga posible hasta el 1 de noviembre de 2026, según la [ayuda del nivel de API objetivo](https://support.google.com/googleplay/android-developer/answer/11926878) vigente al 2026-12-05 (verifícala cada año: sube en agosto). Compara con el `targetSdk` de `proyecto.md`.
- La verificación de identidad y los datos de contacto públicos, según la cuenta sea personal o de empresa.

### Clasificación y público objetivo

El cuestionario de clasificación (IARC en Google Play, la clasificación por edad en App Store) con lo que la app muestra de verdad, y el público objetivo. Si atrae a menores, aplican las políticas de familias (arriba).

- **Google Play:** las clasificaciones las asignan autoridades independientes a partir de las respuestas; hay que responder completo y exacto, y tergiversar el contenido puede llevar al rechazo, la retirada o la suspensión de la app. El cuestionario se repite cuando una actualización cambia lo que respondiste, según la [ayuda de clasificación del contenido](https://support.google.com/googleplay/android-developer/answer/188189) (sin fecha en la página, leída el 2026-12-06). La [ayuda del cuestionario](https://support.google.com/googleplay/android-developer/topic/6181287) explica cada tema: violencia, material sexual, drogas, alcohol, apuestas, interacción en línea e intercambio de contenido, redes sociales y contenido de los usuarios, mostrar la ubicación del usuario a otros y compras digitales, entre otros.
- **Cómo responder:** por lo que la app muestra de verdad, también lo que viene de terceros (las sinopsis y los pósters de una API de películas pueden tener violencia o desnudos aunque la app no los cree). Si el contenido de terceros no se filtra, dilo así.
- **Una sola edad mínima.** La edad mínima de la política de privacidad, el público objetivo de «Contenido de la app» y la clasificación tienen que coincidir: una clasificación «para todos» con una política «mayores de 13» es una incoherencia que el revisor marca. Si el público objetivo incluye menores de 13, aplica la política de familias.

### Marcas y propiedad intelectual

Que la ficha y la app no usen marcas, logos ni contenido ajeno sin permiso, y que **no se presenten como oficiales** si no lo son: Apple no admite apps que suplanten otras ni el nombre o el ícono de otro desarrollador sin su aprobación (guías 4.1 y 5.2), y Google Play no admite el nombre ni el logo de una marca sin permiso ([política de metadatos](https://support.google.com/googleplay/android-developer/answer/9898842)). Si la app muestra datos de plataformas o estudios, la ficha aclara que no es oficial ni está afiliada ([ficha.md](ficha.md#políticas-de-metadatos)).

### Lo que un botón promete

Un botón o una etiqueta que promete algo («Reproducir», «Ver en <plataforma>») hace lo que dice. Si abre otro destino (por ejemplo, la página de la película en la web de la API en vez de la plataforma), es un riesgo: la [política de comportamiento engañoso](https://support.google.com/googleplay/android-developer/answer/9888077) pide que la app dé descripciones exactas de su funcionalidad y que funcione como el usuario espera razonablemente, y la de [metadatos](https://support.google.com/googleplay/android-developer/answer/9898842) pide lo mismo en la ficha (las dos sin fecha en la página, leídas el 2026-12-06). La corrección es el texto («Dónde verla») o el destino, como tarea de código. La detección marca los textos de botón que prometen reproducir (`boton-promete`) cuando la app abre URLs: comprueba a dónde lleva cada uno.

### La declaración de la política

`declaracion --politica <archivo>` toma una ruta relativa a la carpeta del lanzamiento (por ejemplo, `legal/privacidad-es-419.md`) y, si no existe ahí, a la carpeta actual. Además de lo que la política no nombra, avisa de lo que **describe y el código no tiene** (una base local, reglas de copia de seguridad, analítica, anuncios): la brecha `politica-de-mas` se corrige quitando el párrafo o, si el código lo va a tener, con su tarea. DataStore Preferences cuenta como SharedPreferences: los dos guardan las preferencias en el dispositivo.

**La urgencia de una fila sigue a su tarea:** `cumplimiento --id C-… --urgencia alta` también sube la de su `T-…` (si no está hecha), y la salida lo dice. `--nota` deja el motivo y no cambia la corrección: para eso, `--correccion`.

### Privacidad y ley

- **`privacidad`:** que exista la política, que la ficha la enlace y que nombre lo que el código hace ([legal.md](legal.md)).
- **El enlace dentro de la app.** La [política de datos del usuario](https://support.google.com/googleplay/android-developer/answer/10144311) (sin fecha en la página, leída el 2026-12-06) pide el enlace a la política en el campo de Play Console **y** un enlace o el texto dentro de la app, en una URL activa, pública, sin restricción geográfica, que no sea un PDF y que no se pueda editar, rotulada como política de privacidad, con el nombre del desarrollador de la ficha o de la app. El revisor comprueba que el enlace de la app lleve a la política, no a una portada; si la app no lo tiene, es una tarea de código.
- **`ley`:** la ley de protección de datos del país de residencia del dueño y la de los países del encargo, con su fuente oficial (el regulador o el texto de la ley). Con «todos los países», también las de alcance amplio, como el RGPD.

## Otras herramientas

`play-policy-insights` es una skill externa opcional ([CATALOG.md](../../../CATALOG.md)) que audita una app Android contra las políticas de Google Play. Si está instalada, úsala para contrastar el código con la matriz; sin ella, todo se hace igual.
