# La ficha y el ASO (sesiones 1a y 2)

**Marketing de producto**, en el modelo alto. En la 1a investiga: la ficha de hoy, lo que buscan los usuarios en cada idioma, quién aparece en esas búsquedas y qué le falta a la app para encontrarse según el estándar vigente (ASO en las tiendas y SEO en la web: [visibilidad.md](visibilidad.md)). En la 2 escribe los textos que se pegan en la consola y el guion de las capturas. **Antes que el ASO va el cumplimiento:** la ficha nunca promete lo que la app no hace ni usa marcas ajenas sin permiso ([cumplimiento.md](cumplimiento.md#marcas-y-propiedad-intelectual)).

## 1a · Investigar

1. Primera línea: `Sesión 1a · Ficha y visibilidad (ASO y SEO) · Marketing de producto (<motivo>)`.
2. Lee `proyecto.md`: la ficha publicada (la sección «Ficha publicada», si la sesión 0 la registró con `tienda`), los textos del repo (`fastlane/metadata`) y, si existe, el PRD de hb-product. Sin ficha, el borrador sale del código y del PRD. **Si hb-product investigó la distribución**, tu paso trae la ruta de su `02-estrategia.md`: parte de la fila «Canales» (las palabras que el rival deja libres y quién sale arriba, por país e idioma) y de la sección «Distribución» de su `competencia.md`, y vuelve a buscar solo para confirmar que siguen vigentes.
3. **Las búsquedas, por idioma.** Por cada idioma del encargo, las palabras que usaría el usuario para encontrar la app (el problema que resuelve, no el nombre), búscalas en cada tienda (y en Google, si la web está en el encargo) y anota qué aparece. Cada búsqueda y cada competidor van como fuente (varias de una vez con `fuente --sesion 1a --lote <archivo.json>`, una lista con las mismas claves):

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py fuente --sesion 1a --tipo tienda --url "https://play.google.com/store/search?q=cartelera%20cine&c=apps&hl=es_419" --titulo "Búsqueda «cartelera cine» en Google Play (es-419)" --resumen "Primeros 5: … Nota media 4,2; dos sin actualizar desde 2024"
```

4. **Los competidores reales de la búsqueda**, no los que uno imagina: nota, descargas, fecha de actualización y qué hace bien su ficha (título, primera línea, capturas). Nada de copiar sus textos, marcas ni capturas.
   - **Leer la búsqueda de Google Play:** como la ficha, la página de resultados se arma con JavaScript. Guárdala con curl y busca los enlaces `/store/apps/details?id=…` en orden: son los resultados. De cada uno, su ficha (con `hl` y `gl` del idioma y el país) da la nota, las descargas y la fecha.
   - **Las capturas de un competidor o de la app:** la URL de cada imagen de la ficha termina en un tamaño (`=w526-h296`); con `=s0` baja el original. Comprueba la proporción y el tamaño con `sips -g pixelWidth -g pixelHeight` (macOS) o `file`: para entrar en las recomendaciones de Google Play, una captura vertical de teléfono es 9:16 y de 1080×1920 o más; una de 1080×2220 (18.5:9) es válida para la ficha, pero no la recomendada.
   - **Las palabras objetivo no llevan marcas** ajenas ni nombres de competidores, aunque la gente las busque: es relleno con marcas ([políticas de metadatos](#políticas-de-metadatos)).
5. **La visibilidad.** `visibilidad` lista las mejoras `V-…` que salen de la detección. Decide cada una alta o media (`--tarea`, `--ficha`, `--consola` o `--descartar "<motivo>"`, con `--fuentes` del estándar) y revisa a mano lo que la detección no ve: lo que encuentres (capturas viejas o un splash, un título que es solo el nombre) va con `visibilidad --nueva` ([visibilidad.md](visibilidad.md#lo-que-el-autor-revisa-a-mano)).
   - **Lo que toca a otra sesión** va con `hallazgo --para 1d`. Por ejemplo, pósters o logos de terceros en las capturas: el riesgo lo decide legal en la 1b, y la 1d lo junta en el plan. Como la 1a y la 1b corren en paralelo, ninguna espera a la otra.
6. Escribe `1-ficha.md`: la ficha de hoy o el borrador, las palabras objetivo **de cada idioma** (el script comprueba que nombras cada código, como `es-419`), los competidores, el posicionamiento, las capturas y las mejoras de visibilidad con su decisión. `cerrar --sesion 1a`.

- La 1a no cierra sin al menos una fuente suya cuando hay una tienda de apps en el encargo, ni con una mejora de visibilidad alta o media sin decidir.
- Sin acceso a una tienda (una página que no carga), regístralo como vacío y sigue.
- La puerta 1 pide que la ficha se compare con los competidores reales de la búsqueda (P1-3) y que cada mejora alta o media tenga su decisión, con el estándar vigente (P1-5).

## Leer la ficha publicada

Google Play y App Store arman casi toda la página con JavaScript: una lectura web común trae solo el título. Guarda la página con curl y regístrala con `tienda --html`, que lee sus datos estructurados (JSON-LD `SoftwareApplication`) y Open Graph: título, descripción, categoría, clasificación, nota, valoraciones, web del desarrollador y el enlace a la política.

```bash
curl -sL "https://play.google.com/store/apps/details?id=com.ejemplo.app&hl=en&gl=US" -o /tmp/ficha.html
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py tienda --tienda google-play --html /tmp/ficha.html --descargas "50+" --seguridad-datos "No data shared with third parties; no data collected"
```

- **Lo que la página no trae en sus datos estructurados** va a mano: las descargas (`--descargas`), la descripción corta, el texto de «Novedades» y el resumen de la sección de seguridad de los datos (`--seguridad-datos`).
- **La sección de seguridad de los datos** se lee en `https://play.google.com/store/apps/datasafety?id=<id>&hl=en`. En App Store, la consulta `https://itunes.apple.com/lookup?bundleId=<id>` devuelve JSON con la descripción, la nota y la versión.
- **Lo que mandan los campos que pases a mano:** pisan a lo leído de la página.
- **El gráfico destacado** se ve en la página pública cuando la ficha lo tiene: es la imagen ancha de arriba; con `=s0` baja el original, de 1024×500.
- **Lo que no se puede leer de la página pública** queda para revisar a mano en la consola: los PNG sin alfa y la descripción corta, si no la muestra. Anótalo como vacío.
- **Los competidores, en una línea cada uno:** su nombre, su ID, qué promete y qué le falta frente a esta app; la 2 los usa sin volver a abrirlos.
- **Del HTML visible** `tienda --html` saca también, si están: las descargas, la fecha de actualización, el correo de ayuda, la descripción completa y si la ficha publica a una persona como autora (entonces el encargo lleva `--persona natural`, con la ficha como fuente). Lo que no encontró lo dice al final: pásalo a mano si lo ves.
- **Varios idiomas:** guarda la página de cada idioma (`hl=en`, `hl=es-419`…) y regístrala con `tienda --html <archivo> --idioma <código>`. Los textos (título, descripciones y novedades) quedan por idioma; los datos de la app (nota, categoría, política), una sola vez.

## 2 · Escribir la ficha

Después de la puerta 1, el script crea `ficha/<idioma>.md` por cada idioma del encargo, con una sección por tienda y los campos de cada una. Si el repo tiene los textos en `fastlane/metadata`, los copia como punto de partida. Los textos van **tal cual se pegan en la consola**. Las mejoras de visibilidad que la 1a decidió con `--ficha` (las capturas, el gráfico destacado, un idioma más) se resuelven aquí, y la sesión las cita por su `V-…`.

### El formato

```markdown
# Ficha · es-419

## Google Play

### Título

Cartelera Ejemplo

### Descripción corta

Horarios y estrenos de los cines cerca de ti.

### Descripción completa

…

### Notas de la versión

<!-- opcional: si no aplica, déjalo vacío -->

### Palabras objetivo

cartelera cine, horarios cine, estrenos

### Guion de capturas

1. La cartelera de hoy · «Todos los estrenos en un lugar»
2. …

## App Store

### Nombre
…
```

- **Secciones (`##`):** el título contiene «Google Play», «App Store» o empieza con «Web» (el nombre que el script le da a la tienda web, sea una PWA o no). Lo que va en otra sección no se lee.
- **Campos (`###`):** el script ignora mayúsculas, acentos y lo que va entre paréntesis (`### Título (30)` vale). Los nombres que acepta:

| Campo | Nombres aceptados |
| --- | --- |
| Título (Google Play; en la web, el `<title>`) | Título, Title |
| Nombre (App Store; en la web, el `name` del manifiesto) | Nombre, Name |
| Subtítulo | Subtítulo, Subtitle |
| Descripción corta | Descripción corta, Short description |
| Descripción | Descripción, Descripción completa, Description, Full description |
| Texto promocional | Texto promocional, Promotional text |
| Palabras clave | Palabras clave, Keywords |
| Nombre corto (web) | Nombre corto, Short name |
| Notas | Notas, Notas de la versión, Novedades, Novedades de esta versión, Release notes, What's new |
| Capturas | Guion de capturas, Capturas, Screenshots |
| Palabras objetivo | Palabras objetivo, Palabras clave objetivo, Búsquedas objetivo, Target keywords |

### Los límites

Los aplica `ficha` (y el checklist). Los de las tiendas los publican Google y Apple; los de la web son una recomendación del script.

| Tienda | Campo | Límite | Obligatorio |
| --- | --- | --- | --- |
| Google Play | Título | 30 caracteres | Sí |
| | Descripción corta | 80 | Sí |
| | Descripción completa | 4000 | Sí |
| | Notas de la versión | 500 | No |
| App Store | Nombre | 30 | Sí |
| | Subtítulo | 30 | Sí |
| | Texto promocional | 170 | No |
| | Descripción | 4000 | Sí |
| | Palabras clave | **100 bytes** | Sí |
| | Novedades de esta versión | 4000 | No |
| Web | Título (`<title>`) | 60, como aviso | Sí |
| | Descripción (meta description) | 160, como aviso | Sí |
| | Nombre (`name` del manifiesto) | 45 | Solo en una PWA |
| | Nombre corto (`short_name`) | 12 | Solo en una PWA |

- Las **palabras clave de App Store cuentan bytes**, no caracteres: una letra con acento o una ñ ocupa dos. Van separadas por comas, sin repetir el nombre ni el de la empresa, que ya cuentan para la búsqueda ([App Store Connect](https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information), vigente al 2026-12-05).
- Los límites de Google Play valen para caracteres de ancho completo y medio ([ayuda de la ficha](https://support.google.com/googleplay/android-developer/answer/9859152), vigente al 2026-12-05).
- **En la web, el título y la meta description no tienen límite:** Google no lo fija y corta lo que no cabe en el resultado ([title links](https://developers.google.com/search/docs/appearance/title-link) y [snippets](https://developers.google.com/search/docs/appearance/snippet), vigentes al 2026-12-05, verifícalas). Pasar de 60 o 160 caracteres es un aviso, no un error. Lo que pide Google es que sean únicos por página y descriptivos, y eso lo revisa el autor ([visibilidad.md](visibilidad.md#web)).
- El `name` y el `short_name` son obligatorios solo si la web es una PWA (tiene manifiesto): son lo que se muestra al instalarla.
- Cada tienda de apps pide su **guion de capturas**: cada captura con su pantalla y su texto. Las capturas siguen el guion (lo comprueba el dueño: es un punto manual del checklist).

## Políticas de metadatos

`ficha` revisa cada tienda de cada idioma. Un **error** impide cerrar la 2 y aprobar la puerta 2; un **aviso** lo mira el autor y el revisor.

| Qué revisa | Dónde | Nivel |
| --- | --- | --- |
| Un campo con `<por completar…>`, uno obligatorio vacío o uno fuera del límite | Todos | Error |
| Un campo opcional vacío (las plantillas lo dejan con un comentario `<!-- opcional … -->`, que no cuenta como texto) | Todos | Nada |
| Emojis | Título o nombre | Error en Google Play; aviso en las demás |
| Rango, precio o promoción («#1», «top», «mejor», «gratis», «oferta», «descuento», «descarga ya», «app del año», «sin anuncios» y sus equivalentes en inglés, como «no ads» o «ad-free») | Título o nombre | Error en Google Play; aviso en las demás |
| «Nuevo», «nueva» o «new» | Título o nombre | Aviso: es promoción si anuncia la app («¡Nueva!»), no si es parte del nicho («new releases») |
| Lo mismo | Descripción corta o subtítulo | Aviso |
| Palabras en MAYÚSCULAS (4 letras o más) | Título o nombre | Aviso: solo si son parte de la marca |
| Una palabra repetida muchas veces (relleno de palabras clave), sin contar las comunes («your», «with», «para», «como»…) | Descripción | Aviso |
| Marcas ajenas (las de los servicios detectados y las comunes, como plataformas de streaming o redes sociales) sin un aviso de «no oficial», «no afiliada» o «not affiliated» | Título, nombre, subtítulo, descripciones | Aviso |
| Falta el guion de capturas | Google Play y App Store | Error |
| El guion tiene menos de 4 capturas (cuenta las líneas numeradas o con viñeta: una nota fuera de la lista no cuenta) | Google Play | Aviso: con menos de 4 de 1080 px o más, la app no es elegible para las recomendaciones |
| La descripción completa repite la descripción corta | Google Play | Aviso |
| «Palabras objetivo» con `<por completar…>` | Todas | Error |
| Sin «Palabras objetivo», o una que no está en la ficha o solo está en la descripción | Todas | Aviso ([abajo](#palabras-objetivo)) |
| Palabras clave con espacios después de las comas, que repiten el nombre o el subtítulo, de 2 caracteres o menos, o con «app» o «juego» | App Store | Aviso |

Lo que el script busca es una red, no la política. Según la [política de metadatos de Google Play](https://support.google.com/googleplay/android-developer/answer/9898842) vigente al 2026-12-05 (verifícala): el título tiene 30 caracteres como máximo; ni el título, ni el ícono, ni el nombre del desarrollador llevan emojis, caracteres especiales repetidos, MAYÚSCULAS fuera de la marca, ni textos de rango, precio, promoción o programas de Google Play («#1», «App del año», «Nuevo», «gratis», «sin anuncios»); la descripción completa no repite la corta ni palabras clave, ni lleva testimonios anónimos; y no se usa el nombre ni el logo de una marca sin permiso. Apple rechaza los nombres y metadatos engañosos o que copian a otra app (guías 2.3 y 4.1 de las [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/)).

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py ficha [--idioma es-419]
```

Muestra cada campo con su largo y su límite, y los errores y avisos. Termina con código 1 si hay algún error.

## Palabras objetivo

Cada sección de tienda lleva `### Palabras objetivo`: las búsquedas que esa ficha quiere ganar en ese idioma, separadas por comas o una por línea. Salen de las búsquedas de la 1a. **No se pegan en la consola:** sirven para que `ficha` compruebe el ASO o el SEO.

| Qué comprueba | Nivel |
| --- | --- |
| Cada palabra objetivo está en los campos que más pesan: el título o la descripción corta en Google Play; el nombre, el subtítulo o las palabras clave en App Store; el título o la meta description en la web | Nada si está como frase; aviso si sus palabras están pero separadas («no juntas»), si solo está en la descripción («pesa más en…») o si no está en ninguna parte |
| El campo queda `<por completar…>` | Error |
| El campo falta o está vacío | Aviso: sin él no se comprueba nada |

En **App Store**, además, el campo de palabras clave no desperdicia bytes. Según [App Store search](https://developer.apple.com/app-store/search/) y la [información de la versión](https://developer.apple.com/help/app-store-connect/reference/platform-version-information), vigentes al 2026-12-05 (verifícalas): comas sin espacios, cada palabra de más de 2 caracteres, sin repetir lo que ya dicen el nombre o el subtítulo (Apple ya los indexa) y sin «app» ni «juego». `ficha` avisa de cada uno. Tampoco van marcas ni nombres de competidores: eso lo revisa el autor.

Una palabra objetivo no justifica el relleno: Google Play suspende por relleno de palabras clave ([política de metadatos](https://support.google.com/googleplay/android-developer/answer/9898842)) y Apple rechaza los metadatos engañosos. Cada búsqueda va una o dos veces, donde se lee natural.

## Nada que la app no haga

- **Cada promesa de la ficha se ve en el código o en la app.** Si la descripción dice «sin anuncios», no hay SDK de anuncios en la versión publicada; si dice «funciona sin conexión», el código lo hace. El revisor lo compara con `proyecto.md`.
- **Una acción que la ficha describe** («abre la plataforma», «reproduce el tráiler») cita una lectura del código (`fuente --tipo codigo --archivo …`) cuyo resumen dice **a dónde lleva**. El texto de un botón también es una promesa: si «Reproducir» abre una página web en vez de la plataforma, es un riesgo de comportamiento engañoso ([cumplimiento.md](cumplimiento.md)), que va a la matriz y, si se corrige en el código, a una tarea.
- **Lo que todavía no hace:** si la ficha describe algo que trae una tarea sin hacer (`T-…`), regístralo con `tarea --id T-… --asumida-en ficha/<idioma>.md`; el checklist (K9) pide publicarla con la versión que trae esa tarea.
- **Las notas de la versión las escribe `hb-release`** (la dueña de la versión y de las notas de la tienda). Pégalas en «Notas de la versión» o «Novedades»: el script comprueba el límite, y el autor y el revisor comprueban que no anuncian nada que la versión no trae.
- **Marcas ajenas:** si la app muestra datos de terceros (por ejemplo, en qué plataforma ver una película), la ficha lo dice sin usar sus logos y aclara que la app no es oficial ni está afiliada.
- **Posicionamiento:** lo que la ficha dice que los competidores de la búsqueda no dicen, con lo que la app hace hoy, no con lo que hará.

Lo que la ficha cambia en la consola (y lo que cuesta cambiarla) va al plan, en el bloque de la ficha y la visibilidad, después de lo bloqueante y de los riesgos ([plan.md](plan.md)).
