# Documentos legales y formularios (sesión 2)

**Legal y cumplimiento**, en el modelo alto, en la sesión 2 junto con marketing (la ficha) y el líder técnico (las tareas de código). Escribe los documentos que la app publica y las respuestas para los formularios de cada consola. No busca de nuevo: escribe con lo registrado en la 1b y con lo que el código hace.

**La IA no reemplaza a un abogado.** Los documentos reducen el riesgo, no lo eliminan. Lo dice el reporte, lo repite el checklist y lo de riesgo alto va marcado (abajo).

## Qué se escribe

Después de la puerta 1, el script copia las plantillas de lo que falta. Todo va por idioma de la ficha (`<idioma>` es el código del encargo, como `es-419`).

| Archivo | Cuándo | Coherencia con el código |
| --- | --- | --- |
| `legal/privacidad-<idioma>.md` | Siempre | Sí: nombra cada SDK con datos, cada servicio y cada dato |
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

## Coherentes con el código, no con una plantilla

`problemas_documentos` (lo usan `cerrar --sesion 2`, `revision` y el punto K5 del checklist) comprueba cada archivo de la tabla:

- **Que exista** y que no le quede ningún `<por completar…>`.
- **La política de privacidad** de cada idioma tiene que nombrar:
  - cada **SDK de la versión publicada que recoge datos**, por su nombre o un alias (por ejemplo, «Firebase» para Analytics o Crashlytics, y «AdMob» o «Google Mobile Ads» para el SDK de anuncios de Google);
  - cada **servicio de terceros** detectado, por su nombre, su nombre corto o su id;
  - cada **dato esperado** de «Datos que el código recoge o envía», con alguna de las palabras de su categoría (en español o en inglés, sin importar los acentos: «ubicación» o «location», «identificador» o «advertising id», «fallo» o «crash»…);
  - **lo que se guarda en el dispositivo**, si la detección encontró almacenamiento local («en el dispositivo», «en tu dispositivo», «localmente» u «on your device»).
- **Los formularios de datos** (seguridad de los datos y etiqueta de privacidad) tienen que nombrar cada dato esperado y lo que se guarda en el dispositivo. Lo que no sale del dispositivo no se declara en la consola: el formulario dice que se guarda solo ahí.
- **El aviso de atribuciones** de cada idioma tiene que nombrar cada servicio.

Si falta algo, la 2 no cierra, el revisor no puede aprobarla y la puerta 2 no sigue. La comprobación busca palabras: el revisor lee además que lo dicho sea verdad (que el propósito, el tiempo de conservación y con quién se comparte coincidan con el código y con la matriz).

## Cómo escribirlos

- **En lenguaje claro y sin letra chica:** qué datos, para qué, con quién y cómo borrarlos, dicho como lo entendería el usuario. En cada idioma de la ficha, escrito en ese idioma (no una traducción literal).
- **Lo que el código hace de verdad.** Cada dato y cada SDK sale de `proyecto.md` o de una lectura registrada; nada que la app no haga. Si una fila de la matriz pide un cambio de código (por ejemplo, el consentimiento para anuncios), el documento describe la app **con la tarea hecha** y el checklist exige la tarea antes de publicar.
- **La política de privacidad:** el responsable (persona o empresa y país, del encargo), qué datos se recogen y para qué, lo que se guarda sin enviarlo, cada servicio y SDK con el enlace a su política, cuánto tiempo se conservan y cómo borrarlos, los menores y la fecha de la versión.
- **Los términos:** quién ofrece la app, qué hace y qué no promete, el uso permitido, los pagos y los reembolsos (o «la app no cobra»), el contenido de terceros con su atribución y el aviso de que la app no es oficial ni está afiliada, la responsabilidad, la ley aplicable y el contacto.
- **Las atribuciones:** cada servicio con la atribución que piden sus términos y dónde se muestra en la app (por ejemplo, el logo y el aviso de una API de datos de películas en la pantalla «Acerca de»), y dónde se ven las licencias de código abierto.
- **La eliminación de datos:** los dos caminos que pide Google Play, desde la app y desde una web que no obliga a reinstalarla, y qué se borra y qué se conserva por ley ([ayuda de eliminación de cuentas](https://support.google.com/googleplay/android-developer/answer/13327111), vigente al 2026-12-05; verifícala). En App Store, la app que permite crear una cuenta también permite borrarla desde la app (guía 5.1.1(v) de las [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/)).
- **Los formularios:** las respuestas tal como se marcan en la consola, por sección. La seguridad de los datos usa las categorías de Google Play y dice, por dato, si se recoge o se comparte, si es obligatorio, el propósito y el SDK o servicio que lo origina. La etiqueta de privacidad separa lo que rastrea, lo vinculado y lo no vinculado, y dice si la app pide permiso con App Tracking Transparency.
- **Sin datos personales en los archivos:** el nombre, el correo y la dirección del dueño se completan en su copia si `launch/` va a un repo público, y nunca hay credenciales: las cuentas de prueba para la revisión van en la consola.

## Si existen los de hb-product

Si `proyecto.md` dice que la carpeta de hb-product tiene documentos de la 4b (`04-legal/`), **parte de ellos**: el tono, el responsable y lo que el PRD pensó. Después ajústalos a lo que el código hace hoy: un SDK que el PRD no tenía se agrega, uno que se quitó sale. La comprobación es la misma.

## Dónde se publican

El encargo dice dónde se publicarán (una web propia, un sitio estático u otra) y el contacto público. Publicarlos y enlazar la política desde la ficha lo hace el dueño: es el punto manual M1 del checklist. Sin ese dato, el modo autónomo lo deja como «sin definir» y el checklist lo recuerda.

## Revisión de un abogado

Estos casos llevan el aviso **«revisión de un abogado recomendada»**: salud, finanzas, menores (o un público que los incluye), pagos fuera de la tienda y contenido de terceros con licencia dudosa (por ejemplo, datos de una API sin licencia comercial en una app con anuncios).

- Márcalo en la fila de la matriz con `cumplimiento … --abogado` (o `cumplimiento --id C-… --abogado`) y escríbelo en `1-cumplimiento.md` y al final de los términos.
- El checklist lo lista como punto manual (M3) con las filas marcadas, y la puerta 2 pide los avisos listados (P2-4).
- **No detiene nada:** en el modo autónomo el flujo sigue hasta «listo para publicar», y el aviso queda para que el dueño lo vea antes de publicar.

## Cerrar la 2

`cerrar --sesion 2` pide, además de los documentos, la ficha de cada tienda e idioma sin errores ([ficha.md](ficha.md)) y que cada tarea tenga su motivo. Después la revisa el revisor y sigue la puerta 2 ([orquestacion.md](orquestacion.md#juez)). Antes de cerrar, `checklist` muestra lo que falta.
