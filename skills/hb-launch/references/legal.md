# Documentos legales y formularios (sesión 2)

**Legal y cumplimiento**, en el modelo alto, en la sesión 2 junto con marketing (la ficha) y el líder técnico (las tareas de código). Escribe los documentos que la app publica y las respuestas para los formularios de cada consola. No busca de nuevo: escribe con lo registrado en la 1b y con lo que el código hace.

**La IA no reemplaza a un abogado.** Los documentos reducen el riesgo, no lo eliminan. Lo dice el reporte, lo repite el checklist y lo de riesgo alto va marcado (abajo).

## Qué se escribe

Después de la puerta 1, el script copia las plantillas de lo que falta. Todo va por idioma de la ficha (`<idioma>` es el código del encargo, como `es-419`); para un idioma `en-*`, los documentos legales salen de la plantilla en inglés (`<nombre>.en.md`).

| Archivo | Cuándo | Coherencia con el código |
| --- | --- | --- |
| `legal/privacidad-<idioma>.md` | Siempre | Sí: nombra cada SDK con datos, cada servicio y cada dato, y dice lo mínimo (abajo) |
| `legal/terminos-<idioma>.md` | Siempre | No (se revisa a mano) |
| `legal/atribuciones-<idioma>.md` | Si hay servicios de terceros detectados | Sí: nombra cada servicio |
| `legal/eliminacion-datos-<idioma>.md` | Si la versión publicada tiene un SDK de cuentas (inicio de sesión) | No |
| `formularios/google-play/seguridad-datos.md` | Con Google Play | Sí: nombra cada dato |
| `formularios/google-play/clasificacion.md` | Con Google Play | No |
| `formularios/google-play/contenido-app.md` | Con Google Play | No |
| `formularios/app-store/etiqueta-privacidad.md` | Con App Store | Sí: nombra cada dato |
| `formularios/app-store/clasificacion.md` | Con App Store | No |
| `formularios/app-store/revision.md` | Con App Store | No |

La web no tiene formularios de tienda: lleva la política, los términos y, si aplica, las atribuciones. Si la app tiene cuentas propias que la detección no ve (un backend propio, sin SDK de cuentas), escribe igual la eliminación de datos: Google Play la exige a toda app que permite crear una cuenta.

**`legal/` y `formularios/` guardan solo entregables:** lo que se publica o se pega en la consola, sin instrucciones, citas, IDs de fuentes ni comentarios HTML (se filtran al pegar). Lo que se lee para comparar va a `fuentes/` (abajo) y las notas para el revisor, a `legal/notas.md`, que no se publica.

## Los marcadores

| Marcador | Qué es | ¿Bloquea el cierre? |
| --- | --- | --- |
| `<por completar: …>` (en inglés, `<to complete: …>`) | Lo que escribe legal con lo registrado | Sí: la 2 no cierra con uno |
| `<lo completa el dueño: …>` (en inglés, `<owner completes: …>`) | Lo que solo sabe el dueño: el nombre legal, la dirección, el correo de la clasificación, el teléfono para la revisión | No: el checklist lo lista como punto manual (M5) antes de publicar |

Usa el del dueño solo para lo que solo él puede saber o hacer (sus datos personales o legales, una decisión suya, un dato de su consola), nunca para lo que se puede leer del código o del registro. El **contacto** de la política no es del dueño: es el contacto público del encargo (un correo o una web con un formulario), y la comprobación lo pide.

## Coherentes con el código, no con una plantilla

`problemas_documentos` (lo usan `cerrar --sesion 2`, `revision` y el punto K5 del checklist) comprueba cada archivo de la tabla:

- **Que exista** y que no le quede ningún `<por completar…>` ni `<to complete…>`.
- **La política de privacidad** de cada idioma tiene que nombrar:
  - cada **SDK de la versión publicada que recoge datos**, por su nombre o un alias (por ejemplo, «Firebase» para Analytics o Crashlytics, y «AdMob» o «Google Mobile Ads» para el SDK de anuncios de Google);
  - cada **servicio de terceros** detectado, por su nombre, su nombre corto o su id;
  - cada **dato esperado** de «Datos que el código recoge o envía», con alguna de las palabras de su categoría (en español o en inglés, sin importar los acentos: «ubicación» o «location», «identificador» o «advertising id», «fallo» o «crash»…);
  - **lo que se guarda en el dispositivo**, si la detección encontró almacenamiento local («en el dispositivo», «en tu dispositivo», «localmente» u «on your device»);
  - **lo mínimo:** el responsable («responsable» o «controller»), un contacto (un correo o una URL), los derechos («derechos» o «rights») y la línea «Última actualización: AAAA-MM-DD» («Last updated: …»).
- **Los formularios de datos** (seguridad de los datos y etiqueta de privacidad) tienen que nombrar cada dato esperado y lo que se guarda en el dispositivo. Un «no» explícito vale: la fila «<dato> · No se recoge ni se comparte · <motivo>» de «Datos que la app trata y no se declaran» lo nombra. Lo que no sale del dispositivo no se declara en la consola: el formulario dice que se guarda solo ahí.
- **El aviso de atribuciones** de cada idioma tiene que nombrar cada servicio.

Si falta algo, la 2 no cierra, el revisor no puede aprobarla y la puerta 2 no sigue. La comprobación busca palabras: el revisor lee además que lo dicho sea verdad (que el propósito, el tiempo de conservación y con quién se comparte coincidan con el código y con la matriz). Cada instrucción al usuario (cómo borrar sus datos, cómo vaciar la caché, cómo contactar) describe un camino que existe hoy en la app o en el sistema: «desde los ajustes de la app» solo si la app tiene esa opción.

### Cuando lo que lees cambia una fila aprobada

Si al escribir los documentos una fuente nueva desmiente un supuesto de la matriz (por ejemplo, la política de un servicio dice que guarda la IP, y la fila contaba con que no), actualiza la fila con `cumplimiento --id C-… --nota "<qué cambió y con qué fuente>"` (y `--estado` si cambia su gravedad), y explícalo en `legal/notas.md`. Si la 1b se equivocó con lo que ya tenía, `reabrir --sesion 1b`.

### El orden de publicación

- **Un documento que se publica antes que una tarea no la describe.** La política va antes que la versión que trae su enlace dentro de la app (esa tarea necesita la URL), así que no menciona ese enlace.
- **Una frase cierta hoy que deja de serlo con una tarea** (por ejemplo, «los textos llegan en inglés» hasta que la app pida el idioma) no lleva `--asumida-en`: se anota en `legal/notas.md` que se quita al publicar la versión que trae la tarea.

## Cómo escribirlos

- **En lenguaje claro y sin letra chica:** qué datos, para qué, con quién y cómo borrarlos, dicho como lo entendería el usuario. En cada idioma de la ficha, escrito en ese idioma (no una traducción literal). Si existe la de la 4b de hb-product, parte de ella (abajo).
- **Lo que el código hace de verdad.** Cada dato y cada SDK sale de `proyecto.md` o de una lectura registrada; nada que la app no haga.
- **Lo que el código todavía no hace.** Si una fila de la matriz pide un cambio de código (por ejemplo, el consentimiento para anuncios o una pantalla de licencias), el documento describe la app **con la tarea hecha** y lo registras: `tarea --id T-… --asumida-en legal/privacidad-es-419.md,legal/atribuciones-es-419.md`. El checklist (K9) dice entonces que esos archivos se publican junto con la versión que trae la tarea, no antes.
- **Sin citas en lo publicado.** La fuente de cada afirmación va en el registro (`fuente`, `hallazgo`) y, para el revisor, en `legal/notas.md`, una línea por afirmación: «Los datos de streaming vienen de JustWatch → S-14».

### La política de privacidad

Sigue lo que piden el artículo 13 del [RGPD](https://eur-lex.europa.eu/eli/reg/2016/679/oj) y leyes parecidas, y la [política de datos del usuario de Google Play](https://support.google.com/googleplay/android-developer/answer/10144311) (vigente al 2026-12-06):

- **Responsable y contacto:** la persona o empresa y su país (el nombre que muestra la ficha de la tienda, o la app nombrada en la política), y el contacto público.
- **Datos y finalidad:** cada dato que sale del dispositivo, para qué y quién lo envía; aparte, lo que se guarda solo en el dispositivo.
- **Base legal** de cada finalidad: consentimiento, contrato, obligación legal o interés legítimo (y cuál).
- **Servicios y SDKs de terceros:** cada uno que **recibe** datos, qué recibe y el enlace a su política. Cada llamada a una API envía al menos la dirección IP ([cumplimiento.md](cumplimiento.md#los-datos-que-salen-en-cada-llamada)). Un servicio que solo es **fuente** de lo que la app muestra, sin que la app lo llame, no recibe nada: la política puede nombrarlo para decirlo, y su atribución va en `atribuciones`.
- **Transferencias internacionales:** a qué países llegan los datos por cada servicio y con qué garantías.
- **Conservación y borrado:** cuánto tiempo y cómo se borran.
- **Derechos:** acceso, rectificación, supresión, oposición, portabilidad, limitación y retirar el consentimiento, cómo ejercerlos y el derecho a reclamar ante la autoridad de protección de datos. Los que suma la ley de cada país del encargo se escriben en el documento; su fuente (la ley o el regulador) va en el registro, no en el documento.
- **Seguridad:** cómo se protegen (por ejemplo, HTTPS en cada conexión).
- **Menores:** la edad mínima, la misma de la clasificación y del público objetivo ([cumplimiento.md](cumplimiento.md#clasificación-y-público-objetivo)).
- **Cambios:** cómo se avisan, y la línea «Última actualización».

### Los demás

- **Los términos:** quién ofrece la app, qué hace y qué no promete, el uso permitido, los pagos y los reembolsos (o «la app no cobra»), el contenido de terceros con su atribución y el aviso de que la app no es oficial ni está afiliada, la responsabilidad, la ley aplicable y el contacto.
- **Las atribuciones:** cada servicio con el aviso exacto que piden sus términos y dónde se muestra en la app (por ejemplo, el logo y el aviso de una API de datos de películas en «Acerca de»), y cada biblioteca o recurso con su licencia (abajo).
- **La eliminación de datos:** los dos caminos que pide Google Play, desde la app y desde una web que no obliga a reinstalarla, y qué se borra y qué se conserva por ley ([ayuda de eliminación de cuentas](https://support.google.com/googleplay/android-developer/answer/13327111), vigente al 2026-12-05; verifícala). En App Store, la app que permite crear una cuenta también permite borrarla desde la app (guía 5.1.1(v) de las [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/)).
- **Seguridad de los datos (Google Play):** las tres preguntas de «Recogida de datos y seguridad», y por dato la categoría de Google Play, si se recoge o se comparte, si se procesa de forma efímera, si es obligatorio, el propósito y el SDK o servicio que lo origina. Los datos que la app trata y no se declaran van con su «no» y su motivo.
- **Etiqueta de privacidad (App Store):** lo que rastrea (y si la app pide permiso con App Tracking Transparency), lo vinculado y lo no vinculado, y lo que no se recoge con su motivo.
- **Contenido de la app (Google Play):** la URL de la política (la misma que enlaza la app), el acceso, los anuncios, el público objetivo, el ID de publicidad y las demás declaraciones ([cumplimiento.md](cumplimiento.md#anuncios)).
- **Clasificación:** cada respuesta del cuestionario con lo que la app muestra de verdad ([cumplimiento.md](cumplimiento.md#clasificación-y-público-objetivo)).
- **Sin datos personales ni credenciales en los archivos:** el nombre, el correo y la dirección del dueño van con el marcador del dueño si `launch/` va a un repo público, y las cuentas de prueba para la revisión se cargan en la consola, nunca aquí.

### Las licencias de las bibliotecas

Cada biblioteca de la versión publicada que lo exige va en `atribuciones` con su licencia, leída de su metadato (lo leído va como fuente de tipo código):

| Ecosistema | Dónde está la licencia |
| --- | --- |
| Gradle (Android, KMP) | El POM en la caché: `~/.gradle/caches/modules-2/files-2.1/<grupo>/<artefacto>/<versión>/*.pom`, bloque `<licenses>` |
| npm, pnpm, yarn | El campo `license` del `package.json` de cada paquete en `node_modules` |
| CocoaPods | El campo `license` del `.podspec` |
| Swift Package Manager | El archivo `LICENSE` del repositorio del paquete |
| Fuentes tipográficas | Su archivo de licencia (`OFL.txt`) o su metadato (por ejemplo, `METADATA.pb` en Google Fonts) |

- **Las dependencias transitivas** también van en la versión publicada: lee el árbol (`./gradlew :app:dependencies --configuration releaseRuntimeClasspath`, `pnpm list --prod --depth Infinity` o `npm ls --omit=dev --all` con el gestor del proyecto) y cuenta las licencias que piden aviso (Apache-2.0, MIT, BSD), no solo las de las bibliotecas que declara el proyecto.
- **Si la app ya tiene una pantalla de licencias** generada (por ejemplo, con un plugin de licencias), `atribuciones` dice dónde está en vez de repetir la lista. Si no la tiene, el aviso puede ir en `atribuciones` publicado y enlazado desde la app; una pantalla en la app es una tarea opcional (`tarea`), no un bloqueo.

## Las políticas que ya están publicadas

- **El texto publicado se lee y va a `fuentes/`**, nunca a `legal/`: por ejemplo, `fuentes/publicada-privacidad.md`, que después registra `declaracion --politica fuentes/publicada-privacidad.md`. Un Google Doc se lee en texto con `https://docs.google.com/document/d/<id>/export?format=txt`.
- **Una política publicada vive en una URL pública de solo lectura:** la de edición de un Google Doc (`/edit`) no vale. En Google Docs, Archivo › Compartir › Publicar en la Web da una URL `/pub`; si no, una página estática. Google Play pide una URL activa, pública, sin restricción geográfica, que no sea un PDF y que no se pueda editar ([política de datos del usuario](https://support.google.com/googleplay/android-developer/answer/10144311)). El checklist lo repite (M1).

## Si existen los de hb-product

Si `proyecto.md` dice que la carpeta de hb-product tiene documentos de la 4b (`04-legal/`), **parte de ellos**: el tono, el responsable y lo que el PRD pensó. Después ajústalos a lo que el código hace hoy: un SDK que el PRD no tenía se agrega, uno que se quitó sale. La comprobación es la misma.

## Dónde se publican

El encargo dice dónde se publicarán (una web propia, un sitio estático u otra) y el contacto público. Publicarlos, enlazar la política desde la ficha y desde la app, y comprobar que el enlace lleva a la política y no a una portada lo hace el dueño: es el punto manual M1 del checklist. Sin ese dato, el modo autónomo lo deja como «sin definir» y el checklist lo recuerda.

## Revisión de un abogado

Estos casos llevan el aviso **«revisión de un abogado recomendada»**: salud, finanzas, menores de 18 años (o un público que los incluye, como uno de 13 o más), pagos fuera de la tienda y contenido de terceros con licencia dudosa (por ejemplo, datos de una API sin licencia comercial en una app con anuncios).

- Márcalo en la fila de la matriz con `cumplimiento … --abogado` (o `cumplimiento --id C-… --abogado`) y escríbelo en `1-cumplimiento.md` y en `legal/notas.md`.
- El checklist lo lista como punto manual (M3) con las filas marcadas, y la puerta 2 pide los avisos listados (P2-4).
- **No detiene nada:** en el modo autónomo el flujo sigue hasta «listo para publicar», y el aviso queda para que el dueño lo vea antes de publicar.

## Cerrar la 2

`cerrar --sesion 2` pide, además de los documentos, la ficha de cada tienda e idioma sin errores ([ficha.md](ficha.md)) y que cada tarea tenga su motivo. Después la revisa el revisor y sigue la puerta 2 ([revision.md](revision.md#juez)). Antes de cerrar, `checklist` muestra lo que falta.
