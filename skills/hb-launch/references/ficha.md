# La ficha y el ASO (sesiones 1a y 2)

**Marketing de producto**, en el modelo alto. En la 1a investiga: la ficha de hoy, lo que buscan los usuarios en cada idioma y quién aparece en esas búsquedas. En la 2 escribe los textos que se pegan en la consola y el guion de las capturas. **Antes que el ASO va el cumplimiento:** la ficha nunca promete lo que la app no hace ni usa marcas ajenas sin permiso ([cumplimiento.md](cumplimiento.md#marcas-y-propiedad-intelectual)).

## 1a · Investigar

1. Primera línea: `Sesión 1a · Ficha y ASO · Marketing de producto (<motivo>)`.
2. Lee `proyecto.md`: la ficha publicada (si la sesión 0 la registró con `tienda`), los textos del repo (`fastlane/metadata`) y, si existe, el PRD de hb-product. Sin ficha, el borrador sale del código y del PRD.
3. **Las búsquedas, por idioma.** Por cada idioma del encargo, las palabras que usaría el usuario para encontrar la app (el problema que resuelve, no el nombre), búscalas en cada tienda y anota qué aparece. Cada búsqueda y cada competidor van como fuente:

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py fuente --sesion 1a --tipo tienda --url "https://play.google.com/store/search?q=cartelera%20cine&c=apps&hl=es_419" --titulo "Búsqueda «cartelera cine» en Google Play (es-419)" --resumen "Primeros 5: … Nota media 4,2; dos sin actualizar desde 2024"
```

4. **Los competidores reales de la búsqueda**, no los que uno imagina: nota, descargas, fecha de actualización y qué hace bien su ficha (título, primera línea, capturas). Nada de copiar sus textos, marcas ni capturas.
5. Escribe `1-ficha.md`: la ficha de hoy o el borrador, las palabras clave **de cada idioma** (el script comprueba que nombras cada código, como `es-419`), los competidores, el posicionamiento y las capturas. `cerrar --sesion 1a`.

- La 1a no cierra sin al menos una fuente suya cuando hay una tienda de apps en el encargo.
- Sin acceso a una tienda (una página que no carga), regístralo como vacío y sigue.
- La puerta 1 pide que la ficha se compare con los competidores reales de la búsqueda (P1-3).

## 2 · Escribir la ficha

Después de la puerta 1, el script crea `ficha/<idioma>.md` por cada idioma del encargo, con una sección por tienda y los campos de cada una. Si el repo tiene los textos en `fastlane/metadata`, los copia como punto de partida. Los textos van **tal cual se pegan en la consola**.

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

### Guion de capturas

1. La cartelera de hoy · «Todos los estrenos en un lugar»
2. …

## App Store

### Nombre
…
```

- **Secciones (`##`):** el título contiene «Google Play», «App Store» o empieza con «Web». Lo que va en otra sección no se lee.
- **Campos (`###`):** el script ignora mayúsculas, acentos y lo que va entre paréntesis (`### Título (30)` vale). Los nombres que acepta:

| Campo | Nombres aceptados |
| --- | --- |
| Título (Google Play) | Título, Title |
| Nombre (App Store y web) | Nombre, Name |
| Subtítulo | Subtítulo, Subtitle |
| Descripción corta | Descripción corta, Short description |
| Descripción | Descripción, Descripción completa, Description, Full description |
| Texto promocional | Texto promocional, Promotional text |
| Palabras clave | Palabras clave, Keywords |
| Nombre corto (web) | Nombre corto, Short name |
| Notas | Notas, Notas de la versión, Novedades, Novedades de esta versión, Release notes, What's new |
| Capturas | Guion de capturas, Capturas, Screenshots |

### Los límites

Los aplica `ficha` (y el checklist). Los de las tiendas los publican Google y Apple; los de la web son la recomendación del script para el manifiesto y la meta descripción.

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
| Web | Nombre (`name`) | 45 | Sí |
| | Nombre corto (`short_name`) | 12 | No |
| | Descripción (meta description) | 160 | Sí |

- Las **palabras clave de App Store cuentan bytes**, no caracteres: una letra con acento o una ñ ocupa dos. Van separadas por comas, sin repetir el nombre ni el de la empresa, que ya cuentan para la búsqueda ([App Store Connect](https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information), vigente al 2026-12-05).
- Los límites de Google Play valen para caracteres de ancho completo y medio ([ayuda de la ficha](https://support.google.com/googleplay/android-developer/answer/9859152), vigente al 2026-12-05).
- Cada tienda de apps pide su **guion de capturas**: cada captura con su pantalla y su texto. Las capturas siguen el guion (lo comprueba el dueño: es un punto manual del checklist).

## Políticas de metadatos

`ficha` revisa cada tienda de cada idioma. Un **error** impide cerrar la 2 y aprobar la puerta 2; un **aviso** lo mira el autor y el revisor.

| Qué revisa | Dónde | Nivel |
| --- | --- | --- |
| Un campo con `<por completar…>`, uno obligatorio vacío o uno fuera del límite | Todos | Error |
| Un campo opcional vacío (las plantillas lo dejan con un comentario `<!-- opcional … -->`, que no cuenta como texto) | Todos | Nada |
| Emojis | Título o nombre | Error en Google Play; aviso en las demás |
| Rango, precio o promoción («#1», «top», «mejor», «gratis», «oferta», «descuento», «nuevo», «descarga ya», «app del año» y sus equivalentes en inglés) | Título o nombre | Error en Google Play; aviso en las demás |
| Lo mismo | Descripción corta o subtítulo | Aviso |
| Palabras en MAYÚSCULAS (4 letras o más) | Título o nombre | Aviso: solo si son parte de la marca |
| Una palabra repetida muchas veces (relleno de palabras clave) | Descripción | Aviso |
| Marcas ajenas (las de los servicios detectados y las comunes, como plataformas de streaming o redes sociales) sin un aviso de «no oficial», «no afiliada» o «not affiliated» | Título, nombre, subtítulo, descripciones | Aviso |
| Falta el guion de capturas | Google Play y App Store | Error |

Lo que el script busca es una red, no la política. Según la [política de metadatos de Google Play](https://support.google.com/googleplay/android-developer/answer/9898842) vigente al 2026-12-05 (verifícala): el título tiene 30 caracteres como máximo; ni el título, ni el ícono, ni el nombre del desarrollador llevan emojis, caracteres especiales repetidos, MAYÚSCULAS fuera de la marca, ni textos de rango, precio, promoción o programas de Google Play («#1», «App del año», «Nuevo», «gratis por tiempo limitado»); la descripción no repite palabras clave ni lleva testimonios anónimos; y no se usa el nombre ni el logo de una marca sin permiso. Apple rechaza los nombres y metadatos engañosos o que copian a otra app (guías 2.3 y 4.1 de las [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/)).

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py ficha [--idioma es-419]
```

Muestra cada campo con su largo y su límite, y los errores y avisos. Termina con código 1 si hay algún error.

## Nada que la app no haga

- **Cada promesa de la ficha se ve en el código o en la app.** Si la descripción dice «sin anuncios», no hay SDK de anuncios en la versión publicada; si dice «funciona sin conexión», el código lo hace. El revisor lo compara con `proyecto.md`.
- **Las notas de la versión las escribe `hb-release`** (la dueña de la versión y de las notas de la tienda). Pégalas en «Notas de la versión» o «Novedades»: el script comprueba el límite, y el autor y el revisor comprueban que no anuncian nada que la versión no trae.
- **Marcas ajenas:** si la app muestra datos de terceros (por ejemplo, en qué plataforma ver una película), la ficha lo dice sin usar sus logos y aclara que la app no es oficial ni está afiliada.
- **Posicionamiento:** lo que la ficha dice que los competidores de la búsqueda no dicen, con lo que la app hace hoy, no con lo que hará.

Lo que la ficha cambia en la consola (y lo que cuesta cambiarla) va al plan, en el bloque de la ficha y el ASO, después de lo bloqueante y de los riesgos ([orquestacion.md](orquestacion.md#plan)).
