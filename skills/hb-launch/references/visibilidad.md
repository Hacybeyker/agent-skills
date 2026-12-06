# Visibilidad: ASO y SEO (sesión 1a)

**Marketing de producto**, en el modelo alto, con el **líder técnico** cuando la mejora toca el código. La visibilidad es todo lo que hace que la app se encuentre y que quien la encuentra la instale o la abra. **Antes va el cumplimiento:** una mejora de visibilidad nunca justifica prometer lo que la app no hace ni pedir reseñas de forma engañosa ([cumplimiento.md](cumplimiento.md)).

| Dónde | Qué es | Lo que más pesa |
| --- | --- | --- |
| **Google Play** | ASO | El título, la descripción corta, las capturas, el gráfico destacado, la nota y Android vitals |
| **App Store** | ASO | El nombre, el subtítulo, el campo de palabras clave, las capturas y la nota |
| **Web** | SEO | Que los buscadores puedan rastrear e indexar las páginas, el título y la meta description de cada página, los datos estructurados y Core Web Vitals |
| **Entre la web y la app** | Enlaces | App Links (Android), Universal Links (iOS), el Smart App Banner y `related_applications` |

Las reglas y los números de esta guía son los **vigentes al 2026-12-05**, cada uno con su fuente oficial: **verifícalos** antes de citarlos y registra tu lectura con `fuente --sesion 1a --tipo oficial --vigencia "vigente al AAAA-MM-DD"`. Ninguna página se cita de memoria.

## Lo que detecta el script

`detectar` lee el proyecto sin modificarlo y deja en `proyecto.md` la sección **«Visibilidad (ASO y SEO)»**: lo que cada app ya tiene y lo que no se encontró ([deteccion.md](deteccion.md#la-visibilidad)). Con eso calcula las mejoras `V-…`.

- **Web:** el framework y cómo arma las páginas, y en el código el `<title>`, la meta description, Open Graph, `twitter:card`, la URL canónica, `hreflang`, JSON-LD, `<html lang>`, `noindex`, el Smart App Banner y el favicon. En los archivos, `robots.txt` (y si bloquea todo el sitio), el sitemap (también por el plugin del framework), `.well-known/assetlinks.json`, `.well-known/apple-app-site-association` y `related_applications` en el manifiesto web.
- **Apps:** si pide reseñas con la API de la tienda, los `intent-filter` https con y sin `android:autoVerify="true"`, el entitlement de Universal Links (`applinks:`), el ícono adaptativo de Android y el `AppIcon` de iOS.
- **Gráficos de la ficha en el repo:** las capturas de teléfono y el gráfico destacado de `fastlane/metadata/android/<idioma>/images` y las capturas de `fastlane/screenshots/<idioma>`.

### Por qué importa cómo se arman las páginas

Google rastrea, renderiza e indexa JavaScript, pero renderizar en el servidor o de antemano sigue siendo «una gran idea»: hace la web más rápida para usuarios y rastreadores, y no todos los bots ejecutan JavaScript ([JavaScript SEO](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics), vigente al 2026-12-05, verifícala). Una web que arma sus páginas **solo en el navegador (CSR)** deja el contenido en manos de que el bot ejecute JavaScript: los que no lo hacen ven una página vacía, y la vista previa al compartir puede salir sin título ni imagen. El renderizado dinámico (servir otra versión a los bots) es «un parche y no una solución recomendada» ([dynamic rendering](https://developers.google.com/search/docs/crawling-indexing/javascript/dynamic-rendering), vigente al 2026-12-05). Por eso CSR es una mejora **alta**, salvo que la web sea una app detrás de un inicio de sesión, que no necesita indexarse: se descarta con ese motivo.

Lo que el script no ve lo revisa el autor a mano (abajo). La detección busca patrones en el código: un título armado en tiempo de ejecución o una etiqueta generada por una librería que no conoce puede no aparecer. Si la ves en el código, regístrala con `fuente --tipo codigo` y descarta la mejora con ese motivo.

## Las mejoras `V-…`

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py visibilidad
```

Lista cada mejora abierta: su ID, la prioridad, la tienda, el tema, qué falta, la propuesta y su decisión (o «sin decidir»). Los IDs son estables: una mejora que vuelve a aparecer conserva el suyo. Las de la web solo se calculan si la web está en las tiendas del encargo; las de una app, si su tienda está en el encargo y su plataforma se detectó.

| Mejora | Tienda | Tema | Prioridad | Por qué (estándar vigente al 2026-12-05) |
| --- | --- | --- | --- | --- |
| La web arma sus páginas solo en el navegador | Web | Indexación | Alta | SSR o prerender siguen siendo lo recomendado ([JavaScript SEO](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics)) |
| `robots.txt` le cierra todo el sitio a Google (`Disallow: /` o `/*` en el grupo de `Googlebot` o, si no hay, en el de `*`) | Web | Indexación | Alta | Google no rastrea lo bloqueado ([robots.txt](https://developers.google.com/search/docs/crawling-indexing/robots/robots_txt)) |
| `noindex` en el código | Web | Indexación | Alta | Si el HTML original lo trae, Google puede no renderizar la página, y quitarlo con JavaScript no sirve ([JavaScript SEO](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics)) |
| Sin `<title>` | Web | Metadatos | Alta | El título es el enlace del resultado: único y descriptivo por página ([title links](https://developers.google.com/search/docs/appearance/title-link)) |
| Sin meta description | Web | Metadatos | Alta | Google la usa para el fragmento del resultado ([snippets](https://developers.google.com/search/docs/appearance/snippet)) |
| Sin `robots.txt` | Web | Indexación | Media | Va en la raíz del host y puede declarar el sitemap ([robots.txt](https://developers.google.com/search/docs/crawling-indexing/robots/robots_txt)) |
| Sin sitemap | Web | Indexación | Media | Ayuda a descubrir las URL canónicas ([sitemaps](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap)) |
| Sin URL canónica | Web | Metadatos | Media | Evita duplicados; absoluta y en el `<head>` ([canonical](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls)) |
| Sin Open Graph | Web | Compartir | Media | La vista previa al compartir pide `og:title`, `og:type`, `og:image` y `og:url` ([ogp.me](https://ogp.me/)) |
| Sin `<html lang>` | Web | Idiomas | Media | Dice en qué idioma está cada página |
| Varios idiomas sin `hreflang` | Web | Idiomas | Media | Recíproco, con autorreferencia y `x-default` ([versiones localizadas](https://developers.google.com/search/docs/specialty/international/localized-versions)) |
| Con varios idiomas, códigos del encargo que no valen para `hreflang` (como `es-419`) | Web | Idiomas | Media | Google acepta el idioma ISO 639-1 y, si hace falta, el país ISO 3166-1 de dos letras: **`es-419` no** ([versiones localizadas](https://developers.google.com/search/docs/specialty/international/localized-versions)) |
| Sin `twitter:card` | Web | Compartir | Baja | La vista previa en X (`summary_large_image`) |
| Sin JSON-LD | Web | Datos estructurados | Baja | Google recomienda JSON-LD ([datos estructurados](https://developers.google.com/search/docs/appearance/structured-data/intro-structured-data)) |
| Sin favicon | Web | Gráficos | Baja | Google lo muestra junto al resultado |
| Sin Smart App Banner, con app de iOS | Web | Enlaces | Baja | [Smart App Banners](https://developer.apple.com/documentation/webkit/promoting-apps-with-smart-app-banners) |
| PWA sin `related_applications`, con app de Android | Web | Enlaces | Baja | Deja que el navegador sugiera la app ([MDN](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Manifest/Reference/prefer_related_applications)) |
| La app no pide reseñas con la API de la tienda | Todas | Reseñas | Media | La nota y las reseñas pesan en la ficha ([In-App Review](https://developer.android.com/guide/playcore/in-app-review), [StoreKit](https://developer.apple.com/documentation/storekit/requesting-app-store-reviews)) |
| Enlaces https sin `autoVerify` | Google Play | Enlaces | Media | Sin verificar, Android muestra el selector o abre el navegador ([App Links](https://developer.android.com/training/app-links/verify-android-applinks)) |
| Hay web y la app no tiene App Links | Google Play | Enlaces | Baja | Lo mismo |
| La app verifica su dominio y la web no publica `assetlinks.json` | Web (o todas) | Enlaces | Media | La verificación falla sin el archivo ([App Links](https://developer.android.com/training/app-links/verify-android-applinks)) |
| Hay web y la app de iOS no tiene Universal Links | App Store | Enlaces | Baja | [Associated domains](https://developer.apple.com/documentation/xcode/supporting-associated-domains) |
| La app declara Universal Links y la web no publica `apple-app-site-association` | Web (o todas) | Enlaces | Media | Lo mismo |
| Sin ícono adaptativo | Google Play | Gráficos | Baja | El ícono que Android recorta según el dispositivo |
| Sin `AppIcon` de iOS | App Store | Gráficos | Baja | [App icons](https://developer.apple.com/design/human-interface-guidelines/app-icons) |
| La app está traducida a un idioma que la ficha no tiene | Todas | Idiomas | Media | Se resuelve en la ficha (`encargo --idiomas`) |
| Menos de 4 capturas de teléfono en fastlane | Google Play | Gráficos | Media | 4 capturas de 1080 px o más hacen la app elegible para las recomendaciones ([recursos gráficos](https://support.google.com/googleplay/android-developer/answer/9866151)) |
| Menos de 3 capturas en fastlane | App Store | Gráficos | Baja | Criterio del script: Apple pide de 1 a 10 por tamaño ([capturas](https://developer.apple.com/help/app-store-connect/reference/screenshot-specifications)) |
| Sin gráfico destacado en fastlane | Google Play | Gráficos | Alta | 1024 × 500, obligatorio para publicar ([recursos gráficos](https://support.google.com/googleplay/android-developer/answer/9866151)) |
| Ficha publicada y el repo no guarda los gráficos | Google Play y App Store | Gráficos | Media | Criterio del script: revisarlos a mano y anotar lo que falte con `visibilidad --nueva` |
| El título publicado es solo el nombre (2 palabras o menos y 18 caracteres o menos) | Google Play y App Store | Metadatos | Media | El título es lo que más pesa en la búsqueda de la tienda ([política de metadatos](https://support.google.com/googleplay/android-developer/answer/9898842)) |
| La descripción publicada tiene menos de 300 caracteres o una sola oración | Google Play y App Store | Metadatos | Media | Criterio del script: no cuenta el valor ni lleva las palabras objetivo |

## Decidir cada mejora

Cada mejora **alta o media** se decide en la 1a; las bajas, si vale la pena. Una decisión por mejora:

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py visibilidad --id V-3 --tarea --fuentes S-8
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py visibilidad --id V-1 --descartar "La web es el panel de la app, detrás de un inicio de sesión: no se indexa" --fuentes S-9
```

| Decisión | Cuándo | Qué hace |
| --- | --- | --- |
| `--tarea` | Se corrige en el código | Crea la tarea `T-…` para hb-implement, con la mejora como motivo y la urgencia de su prioridad (sin bloquear la publicación). `--texto` cambia el texto; por defecto, la propuesta |
| `--ficha` | Se corrige en los textos o los gráficos de la ficha | La resuelve la sesión 2 |
| `--consola` | Se corrige en Play Console, App Store Connect o Search Console | La hace el dueño; queda en el plan |
| `--descartar "<motivo>"` | No aplica a esta app | 10 caracteres de motivo como mínimo |

- **`--fuentes S-…`** cita la página del estándar que sostiene la decisión; el juez lo pide (P1-5). `--nota` agrega un comentario a `--ficha` o `--consola`.
- Una mejora que la detección ya no ve está **hecha**: `visibilidad --id` la rechaza.
- Cada decisión deja sin efecto el juicio de las puertas que dependen de la 1a y de la 2.
- **La 1a no cierra** con una mejora alta o media sin decidir, y la **puerta 1 no sigue** sin ellas (P1-5). En la **puerta 2**, el punto **K8** del checklist pide cada mejora **alta** decidida y, si es una tarea, hecha y cerrada por la detección: marcar la tarea hecha no basta si `detectar` todavía la ve. Entonces se decide de nuevo, con otra tarea (`--tarea` crea una nueva) o con su motivo ([revision.md](revision.md#juez)).
- En una **versión nueva** la 1a se omite, pero K8 sigue valiendo: si aparece una mejora alta nueva, decídela en la sesión 2.

## Lo que el autor revisa a mano

La detección no ve la consola, las imágenes ni la web publicada. El autor revisa esto contra el estándar, registra cada página que lee y deja en `1-ficha.md` lo que encontró. Con la ficha publicada registrada, `visibilidad` ya trae tres mejoras medias que salen de ella:

- **Gráficos.** Si el repo no guarda los gráficos (fastlane), hay que revisarlos a mano.
- **Título.** Un título publicado que es solo el nombre.
- **Descripción.** Una descripción publicada de menos de 300 caracteres o de una sola oración.

Lo que encuentres y la detección no ve, anótalo como mejora, para que se decida como las demás:

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py visibilidad --nueva "Las capturas publicadas son de la interfaz anterior y una es el splash" --tema graficos --prioridad alta --propuesta "Rehacer las 5 capturas con la interfaz actual, en el orden del guion" --tienda google-play --fuentes S-4
```

Una mejora anotada a mano se cierra cuando su tarea queda hecha. Si se decide para la ficha o la consola, queda decidida.

### Google Play

- **Gráficos** ([recursos gráficos](https://support.google.com/googleplay/android-developer/answer/9866151)): ícono de 512 × 512, PNG de 32 bits con alfa, 1024 KB como máximo, sin insignias ni textos de rango, precio o categoría. Gráfico destacado de 1024 × 500, JPEG o PNG de 24 bits sin alfa: es obligatorio para publicar, así que si fastlane no lo tiene la mejora es alta. Que un PNG no tenga alfa no se puede ver en la ficha pública: compruébalo en el archivo. Capturas en JPEG o PNG de 24 bits sin alfa, cada lado de 320 a 3840 px; en teléfono, de 2 a 8. Para las recomendaciones, al menos 4 capturas de 1080 px o más en una app, y en un juego 3 que muestren el juego, todas horizontales o todas verticales. Un video promocional: una URL de YouTube pública u oculta, con la monetización desactivada; solo los primeros 30 s se reproducen solos, y el uso real va en los primeros 10 s.
- **Textos** ([política de metadatos](https://support.google.com/googleplay/android-developer/answer/9898842)): sin «gratis» ni «sin anuncios» en el título; la descripción completa no repite la corta ni lleva listas de palabras clave ([ficha.md](ficha.md#palabras-objetivo)).
- **Fichas personalizadas:** hasta 50, por país, búsqueda, campaña o URL propia; un país va en una sola ([custom store listings](https://support.google.com/googleplay/android-developer/answer/9867158)).
- **Experimentos de la ficha:** uno de gráficos o hasta 5 localizados a la vez, con hasta 2 variantes, y se detienen solos a los 6 meses ([store listing experiments](https://support.google.com/googleplay/android-developer/answer/6227309)). Propónlos para después del lanzamiento, cuando haya tráfico.
- **Contenido promocional (LiveOps):** para juegos y apps que cumplen los criterios; se envía con al menos 4 días de anticipación (14 para pedir que lo destaquen) y dura 4 semanas como máximo ([promotional content](https://support.google.com/googleplay/android-developer/answer/12932541)).
- **Android vitals:** pasar el umbral de mal comportamiento (1,09 % de cierres o 0,47 % de ANR percibidos por los usuarios, en 28 días) puede bajar la visibilidad en Google Play y mostrar una advertencia en la ficha ([Android vitals](https://developer.android.com/topic/performance/vitals)). Es una métrica con umbral `estandar` ([medicion.md](medicion.md#umbrales)).
- **Reseñas:** sin botón ni llamado a la acción que lance la API, sin preguntas antes («¿te gusta la app?») y sin cambiar la tarjeta; la cuota no se publica ([In-App Review](https://developer.android.com/guide/playcore/in-app-review)). Nada de reseñas incentivadas ni manipuladas ([política de valoraciones](https://support.google.com/googleplay/android-developer/answer/9898684)).

### App Store

- **Capturas** ([especificaciones](https://developer.apple.com/help/app-store-connect/reference/screenshot-specifications)): al menos una para iPhone con Dynamic Island (1179 × 2556 o 1206 × 2622) y, si la app corre en iPad, para iPad de 13" (2064 × 2752 o 2048 × 2732); de 1 a 10 por tamaño, en JPG o PNG sin alfa, mostrando la app en uso (guía 2.3.3). Las vistas previas duran de 15 a 30 s, hasta 3 por tamaño e idioma ([app previews](https://developer.apple.com/help/app-store-connect/reference/app-preview-specifications)).
- **Palabras clave** ([App Store search](https://developer.apple.com/app-store/search/)): 100 bytes, separadas por comas sin espacios, cada una de más de 2 caracteres, sin repetir el nombre, el subtítulo ni la categoría, sin «app» ni «juego» y sin marcas ni nombres de competidores. El texto promocional (170) cambia sin versión nueva y no cuenta para la búsqueda.
- **Páginas de producto personalizadas:** hasta 70, con sus capturas, vistas previas y texto promocional, y palabras clave propias ([custom product pages](https://developer.apple.com/app-store/custom-product-pages/)).
- **Optimización de la página:** hasta 3 variantes, una prueba a la vez, hasta 90 días ([product page optimization](https://developer.apple.com/app-store/product-page-optimization/)).
- **Eventos dentro de la app:** hasta 10 publicados a la vez, cada uno de 31 días como máximo; nombre de 30, descripción corta de 50 y larga de 120 ([in-app events](https://developer.apple.com/app-store/in-app-events/)).
- **Reseñas:** solo con la API de Apple; las peticiones propias no se admiten (guía 5.6.1 de las [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/)). Como máximo 3 veces en 365 días, nunca como respuesta a una acción del usuario ni al abrir la app ([requesting reviews](https://developer.apple.com/documentation/storekit/requesting-app-store-reviews)).

### Web

- **Título y meta description**, únicos por página y descriptivos, sin relleno; Google no les fija un límite y corta lo que no cabe ([title links](https://developers.google.com/search/docs/appearance/title-link), [snippets](https://developers.google.com/search/docs/appearance/snippet)).
- **Canonical** absoluta, en el `<head>` y con autorreferencia; nunca `robots.txt` ni `noindex` para canonicalizar ([canonical](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls)).
- **hreflang** en el HTML, en un encabezado HTTP o en el sitemap, recíproco y con `x-default`. Códigos ISO 639-1 más una región ISO 3166-1 de dos letras: para Latinoamérica, `es` o un código por país, nunca `es-419` ([versiones localizadas](https://developers.google.com/search/docs/specialty/international/localized-versions)).
- **robots.txt** en la raíz del host (500 KiB como máximo; campos `user-agent`, `allow`, `disallow` y `sitemap`). No impide la indexación: para eso, `noindex` ([robots.txt](https://developers.google.com/search/docs/crawling-indexing/robots/robots_txt)).
- **Sitemap:** 50 000 URL o 50 MB sin comprimir por archivo, URL absolutas y canónicas; `priority` y `changefreq` se ignoran y `lastmod` solo cuenta si es exacto. Se envía en Search Console o con `Sitemap:` en `robots.txt` ([sitemaps](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap)).
- **JSON-LD `SoftwareApplication`** (o `MobileApplication` o `WebApplication`) si la web presenta la app: pide `name`, `offers.price` (0 si es gratis) y `aggregateRating` o `review`; se recomiendan `applicationCategory` y `operatingSystem` ([software app](https://developers.google.com/search/docs/appearance/structured-data/software-app)). Valídalo con la prueba de resultados enriquecidos.
- **Open Graph** con `og:title`, `og:type`, `og:image` y `og:url` ([ogp.me](https://ogp.me/)), y la tarjeta de X.
- **JavaScript:** enlaces como `<a href>` y códigos de estado HTTP reales ([JavaScript SEO](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics)).
- **Core Web Vitals:** «bueno» en el percentil 75 es LCP ≤ 2,5 s, INP ≤ 200 ms y CLS ≤ 0,1 ([web.dev](https://web.dev/articles/vitals)); Google dice que se alinean con lo que premian sus sistemas de ranking ([Core Web Vitals](https://developers.google.com/search/docs/appearance/core-web-vitals)).
- **Mobile-first:** Google indexa la versión móvil, que lleva el mismo contenido, títulos y datos estructurados que la de escritorio ([mobile-first](https://developers.google.com/search/docs/crawling-indexing/mobile/mobile-sites-mobile-first-indexing)).
- **Lighthouse SEO:** si el agente tiene las herramientas de Chrome DevTools, corre la auditoría de Lighthouse en las páginas publicadas (o en la vista previa local) y registra el resultado como fuente. Revisa `is-crawlable`, `http-status-code`, `crawlable-anchors`, `robots-txt`, `document-title`, `meta-description`, `link-text`, `image-alt`, `hreflang` y `canonical`; los datos estructurados son una revisión manual ([Lighthouse SEO](https://developer.chrome.com/docs/lighthouse/seo/)). Sin esas herramientas, todo se hace igual.
- **Search Console:** el dueño verifica el sitio y envía el sitemap (una decisión `--consola`).

## Entre la web y la app

| Enlace | En la app | En la web |
| --- | --- | --- |
| **App Links** (Android) | `intent-filter` con `android:autoVerify="true"`, acción `VIEW`, categorías `BROWSABLE` y `DEFAULT`, esquema https | `https://<dominio>/.well-known/assetlinks.json` con el id y la huella del certificado de firma de Google Play. Android 15 o superior vuelve a verificar cada cierto tiempo ([App Links](https://developer.android.com/training/app-links/verify-android-applinks)) |
| **Universal Links** (iOS) | Entitlement `com.apple.developer.associated-domains` con `applinks:<dominio>` | `https://<dominio>/.well-known/apple-app-site-association`, sin extensión, por HTTPS y sin redirecciones ([associated domains](https://developer.apple.com/documentation/xcode/supporting-associated-domains)) |
| **Smart App Banner** (iOS) | — | `<meta name="apple-itunes-app" content="app-id=…">` ([Smart App Banners](https://developer.apple.com/documentation/webkit/promoting-apps-with-smart-app-banners)) |
| **App relacionada** (Android) | — | `related_applications` con `{"platform": "play", "id": "com.ejemplo.app"}` en el manifiesto web ([MDN](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Manifest/Reference/prefer_related_applications)) |

- En Android no hay un banner por meta etiqueta: si la web invita a instalar la app, que sea un banner pequeño y no un intersticial que tape el contenido ([intersticiales](https://developers.google.com/search/docs/appearance/avoid-intrusive-interstitials)).
- Firebase App Indexing ya no es lo recomendado: lo son App Links y Universal Links ([Firebase](https://firebase.google.com/docs/app-indexing)).
- La web del dominio puede no estar en el repo: si `assetlinks.json` o `apple-app-site-association` se publican en otro lado, ábrelos en el dominio, regístralos como fuente y descarta la mejora con ese motivo.

## Aplicar y verificar

- **Por defecto, hb-launch propone:** las tareas quedan en `tareas.md` y el dueño se las da a hb-implement.
- **Con `encargo --aplicar tareas`**, que autoriza el dueño, el orquestador manda cada tarea a hb-implement después de la puerta 1 en seguir, una a la vez y sin commit ([orquestacion.md](orquestacion.md#aplicar-las-tareas)).
- **`tarea --hecha T-… --nota "<qué cambió>"`** vuelve a detectar el proyecto y dice si la detección todavía ve la mejora `V-…` (o la brecha `B-…`) que pidió la tarea. Si la ve, revisa el cambio o explica en la nota por qué queda así.
- **`tarea --no-aplicada T-… --nota "<por qué>"`** la deja para el dueño o para otra pasada.
- `detectar` cierra como **hecha y verificada** cada mejora que ya no ve; `visibilidad` las lista al final y `reporte.html` las muestra en su tarjeta.

## Medir la visibilidad

La 1c deja en el plan de medición cómo se mide la visibilidad, con sus umbrales ([medicion.md](medicion.md)):

| Dónde | Métricas | De dónde |
| --- | --- | --- |
| Google Play | `visitantes_ficha`, `adquisiciones_ficha`, `conversion_ficha`, `tasa_cierres`, `tasa_anr` | El CSV de la ficha y el de Android vitals de Play Console |
| App Store | `impresiones_tienda`, `visitantes_ficha` (vistas únicas de la página), `instalaciones` | App Store Connect Analytics |
| Web | `clics`, `impresiones`, `ctr`, `posicion`, `lcp`, `inp`, `cls` | El CSV de rendimiento de Search Console y los informes de Core Web Vitals |

Los umbrales de Android vitals y de Core Web Vitals van con `--origen estandar` y su fuente. Lo que la medición descubre de la ficha (muchas visitas y pocas instalaciones) vuelve como una pasada de la ficha ([medicion.md](medicion.md#lo-que-la-medición-descubre)).
