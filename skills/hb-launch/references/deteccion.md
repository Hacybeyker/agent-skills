# Detección y punto de partida (sesión 0)

Lo primero es entender qué hay, sin suponer nada. `lanzamiento.py detectar` lee el proyecto **sin modificarlo** y deja todo en `proyecto.md`: las apps, los permisos, los SDKs, los servicios de terceros, lo que se guarda en el dispositivo, los idiomas, la visibilidad (ASO y SEO) y el historial. Con eso, y con la ficha publicada si existe, se elige el punto de partida.

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py detectar --proyecto <raíz de la app>
```

- La carpeta del lanzamiento es `launch/` en la raíz del proyecto, o la que diga la línea `Carpeta:` de la sección `## Lanzamiento` de `AGENTS.md`. `--carpeta` la cambia en cada comando.
- `proyecto.md` lo regenera el script en cada comando: **no lo edites**. Lo que falte o esté mal se corrige leyendo el código y registrándolo (abajo).
- Correr `detectar` otra vez es seguro: muestra qué cambió desde la detección anterior y recalcula las brechas ([cumplimiento.md](cumplimiento.md#brechas)) y las mejoras de visibilidad ([visibilidad.md](visibilidad.md)). Para cada app web imprime el framework y cómo arma sus páginas, y al final cuántas mejoras de visibilidad hay por prioridad.

## Qué lee

| Fuente | Qué saca |
| --- | --- |
| `AGENTS.md` | El título, el perfil (`Perfil:`), si tiene `## Producto` (la carpeta de hb-product) y `## Lanzamiento` (la carpeta del lanzamiento) |
| Gradle (`build.gradle` y `build.gradle.kts`, hasta 4 niveles) y `libs.versions.toml` | El módulo de la app (`com.android.application` o `applicationId`), el id (`applicationId` o `namespace`), `versionName`, `versionCode`, `minSdk`, `targetSdk` y los tipos de build. Lee valores literales, constantes del archivo y `libs.versions.<clave>` |
| `AndroidManifest.xml` | Los permisos (`uses-permission`, también los quitados con `tools:node="remove"`), si hay `<queries>` (consultas a otras apps), los hosts de los enlaces profundos y, para la visibilidad, los `intent-filter` https con y sin `android:autoVerify="true"` |
| Xcode: `project.pbxproj`, `Info.plist`, `Podfile`, `Package.resolved`, `PrivacyInfo.xcprivacy` | El bundle id (sin los de pruebas), `MARKETING_VERSION`, `CURRENT_PROJECT_VERSION`, `IPHONEOS_DEPLOYMENT_TARGET`, las configuraciones, las claves `NS…UsageDescription` (los permisos de iOS), los pods y los Swift Packages, y si existe el manifiesto de privacidad |
| `package.json`, el manifiesto web, el service worker y los archivos de un sitio sin npm | Los SDKs de las `dependencies` (no de las `devDependencies`), el framework web y cómo arma sus páginas, el nombre y el `short_name` del manifiesto (`manifest.webmanifest`, `manifest.json` o `site.webmanifest`), si hay service worker (`sw.js`, `service-worker.js` o un plugin de PWA) y si es React Native o Expo. En la raíz y en las carpetas de un monorepo ([abajo](#las-apps-web)) |
| `pubspec.yaml` | Las dependencias de Flutter y la versión |
| El código (`.kt`, `.java`, `.swift`, `.dart`, `.js`, `.ts`, `.xml`, `.json`, `.plist` y otros) | Los servicios de terceros conocidos, los hosts que no reconoce, lo que guarda en el dispositivo y dónde se muestra cada servicio en la interfaz |
| `res/values-*/strings.xml` y `*.lproj` | Los idiomas de la app; en Android, si `values/` tiene traducciones al lado, supone que el predeterminado es inglés |
| `CHANGELOG.md` y los tags de git | Las versiones con su fecha y los 20 tags más recientes |
| La carpeta de hb-product | La de `Carpeta:` en `## Producto` de `AGENTS.md`, o `product/` con su `producto.json`: si hay PRD (`04-prd.md`), documentos legales de la 4b (`04-legal/`) y validación (`03-validacion.md`) |
| `fastlane/metadata` y `fastlane/screenshots` | Los textos de la ficha guardados en el repo: título y descripciones de Google Play, y nombre, subtítulo, descripción, palabras clave y texto promocional de App Store, por idioma. También cuántas capturas de teléfono hay y si está el gráfico destacado (`images/phoneScreenshots` y `images/featureGraphic.*` de Google Play) y cuántas capturas de App Store hay por idioma |
| El código de la web y sus archivos públicos | Lo que la web ya tiene para los buscadores y para compartir, y los archivos de `.well-known` ([abajo](#la-visibilidad)) |
| El código de las apps | Si piden reseñas con la API de la tienda, Universal Links (`applinks:` en un `.entitlements`), el ícono adaptativo y el `AppIcon` de iOS ([abajo](#la-visibilidad)) |

No entra en las carpetas de build, dependencias, pruebas ni depuración (`build`, `node_modules`, `Pods`, `test`, `androidTest`, `debug`, `mocks`, `fixtures`, `generated` y otras), ni en `launch/`, `product/`, `reports/` y `docs/` de la raíz.

## Las apps web

Cualquier web cuenta, no solo una PWA: un sitio, una landing, un blog o la versión web de la app.

- **Dónde busca:** en la raíz y en cada carpeta de hasta 3 niveles con un `package.json` o un archivo de un sitio sin npm (abajo). La raíz de un **monorepo** (un `package.json` con `workspaces`, o `pnpm-workspace.yaml`, `turbo.json`, `nx.json` o `lerna.json`) no es una app: las apps son sus carpetas (`apps/web`, `packages/site`…). Una carpeta dentro de otra app web ya detectada no cuenta aparte, y una librería del monorepo (con `peerDependencies`, `exports`, `module` o `types`, y sin HTML ni manifiesto) tampoco es una web.
- **Qué es una app web:** una carpeta con un framework web, un manifiesto web con `name` o un `index.html` (en la raíz, `public/` o `src/`). Un `package.json` solo de herramientas o de un backend no cuenta. **React Native y Expo son apps móviles**, no web: sus SDKs de npm se leen igual.
- **El framework**, por las dependencias (también las de desarrollo), el primero que coincide en este orden:

| Framework | Paquete | Cómo arma las páginas | Cuándo cambia |
| --- | --- | --- | --- |
| Next.js | `next` | SSR | `output: 'export'` en `next.config.*` → SSG |
| Nuxt | `nuxt` | SSR | `ssr: false` en `nuxt.config.*` → CSR |
| Astro | `astro` | SSG | `output: 'server'` o `'hybrid'` en `astro.config.*` → SSR |
| SvelteKit | `@sveltejs/kit` | SSR | Con `@sveltejs/adapter-static` → SSG |
| Gatsby | `gatsby` | SSG | |
| Remix · React Router | `@remix-run/react` · `@react-router/dev` | SSR | |
| Angular | `@angular/core` | CSR | Con `@angular/ssr` o `@nguniversal/express-engine` → SSR |
| Ionic, Vue, Svelte, Solid, Preact, React, Vite | `@ionic/core`, `vue`, `svelte`, `solid-js`, `preact`, `react-dom`, `vite` | CSR | |

- **Prerender:** una web CSR con un paquete de prerender (`vite-ssg`, `vike`, `vite-plugin-ssr`, `react-snap`, `vite-plugin-prerender`, `prerender-spa-plugin`, `@prerenderer/rollup-plugin` o `react-static`) cuenta como SSG.
- **Sitios sin npm** (o con un `package.json` solo con Vite para los assets): Hugo (`hugo.toml`, `hugo.yaml` o un `config.toml` con `baseURL`), Jekyll (`_config.yml`), Eleventy (`.eleventy.js` o `eleventy.config.js`) y MkDocs (`mkdocs.yml`) generan las páginas de antemano (SSG); Django (`manage.py` con `templates/`), Laravel (`artisan` con `resources/views/`) y Rails (un `Gemfile` con `rails` y `app/views/`) las arman en el servidor (SSR).
- **Sin framework**, una web con `index.html` es **HTML estático**.

Cómo arma las páginas decide si los buscadores ven el contenido: una web **CSR** es una mejora de visibilidad alta ([visibilidad.md](visibilidad.md#por-qué-importa-cómo-se-arman-las-páginas)).

## La visibilidad

`proyecto.md` trae la sección **«Visibilidad (ASO y SEO)»**:

- **Cada web:** su carpeta, el framework, cómo arma las páginas, si es PWA, lo que **tiene** y lo que **no se encontró**: el título, la meta description, Open Graph, `twitter:card`, la URL canónica, `hreflang`, JSON-LD, `<html lang>`, `robots.txt`, el sitemap y el favicon. Avisa con ⚠ si hay `noindex`. También dice si tiene el Smart App Banner, `assetlinks.json` y `apple-app-site-association`.
- **Las apps:** si piden reseñas con la API de la tienda, si tienen App Links verificados, enlaces https sin verificar, Universal Links, el ícono adaptativo y el `AppIcon` de iOS.
- **Los gráficos de fastlane:** las capturas por idioma y, en Google Play, si está el gráfico destacado.
- **Las mejoras `V-…`** abiertas, con su prioridad, su tema, la propuesta y su decisión (o «sin decidir»).

Cómo lo busca en la web:

- **En el código** (HTML, JS, TS, JSX, Vue, Svelte, Astro, Markdown y plantillas como Nunjucks, Liquid, ERB, PHP, Handlebars, EJS, Pug, Twig o Jinja): el título, la meta description, Open Graph, `twitter:card` y la canónica, solo en un archivo que arma el `<head>` (`<head>`, `<Head>`, `<svelte:head>`, Helmet, `metadata` o `generateMetadata` de Next, `useHead` o `useSeoMeta` de Nuxt, `{% seo %}` de Jekyll, NextSeo y otros). `hreflang`, JSON-LD, `<html lang>`, `noindex`, el Smart App Banner (`apple-itunes-app`) y el favicon, en cualquier archivo.
- **`robots.txt`**: el archivo (o `robots.ts`), un plugin de robots o `enableRobotsTXT` de Hugo. Si `robots.txt` le cierra todo el sitio a Google (`Disallow: /` o `/*` sin `Allow: /`, en el grupo de `Googlebot` o, si no lo hay, en el de `User-agent: *`), lo marca.
- **El sitemap**: el archivo (`sitemap.xml`, un índice o `sitemap.ts`), un plugin (`next-sitemap`, `@astrojs/sitemap`, `@nuxtjs/sitemap` y otros), Hugo (lo genera solo), `jekyll-sitemap`, `sitemap_generator` de Rails o `django.contrib.sitemaps`.
- **`.well-known/assetlinks.json` y `.well-known/apple-app-site-association`**, en la raíz de la web o en `public/`, `static/`, `src/`, `assets/`, `www/` o `app/`.
- **`related_applications`** en el manifiesto web.

Es una búsqueda de patrones: lo que arma una librería que no conoce, o lo que se publica fuera del repo, puede no aparecer. Si lo ves, léelo, regístralo con `fuente --tipo codigo` y descarta la mejora con ese motivo ([visibilidad.md](visibilidad.md#decidir-cada-mejora)).

## Lo que el código hace en la versión publicada

Además de los SDKs, `detectar` busca en el código de la versión publicada (sin las carpetas de test, debug y mock) lo que conviene corregir antes de publicar. Cada hallazgo es una brecha que la 1b cubre con una fila:

| Brecha | Qué busca |
| --- | --- |
| `codigo:registro-red` | Un registro de red con el nivel `BODY` o `HEADERS` (OkHttp, Ktor) sin una condición de depuración en el mismo archivo: en la versión publicada escribe en el log las URL, las cabeceras y los cuerpos, con la clave de la API si va en la URL |
| `codigo:copia-seguridad` | `android:allowBackup="true"` sin `dataExtractionRules` ni `fullBackupContent` |
| `codigo:orientacion-fija` | Una orientación fija con `targetSdk` 36 o más: Android 16 ignora esa restricción en pantallas grandes. El texto nombra la versión de Android del `targetSdk` y pide comprobar en la guía oficial si todavía vale la exclusión temporal |
| `codigo:boton-promete` | Un texto de botón que promete reproducir («Reproducir», «Ver ahora», «Play», «Watch now») en una app que abre URLs: hay que comprobar a dónde lleva |
| `codigo:assets-simulados` | Archivos de datos simulados en `src/main/assets` (con mock, fake, stub, fixture o dummy en su nombre o en el de una carpeta, como `assets/mocks/`): van en el paquete publicado |
| `sin-politica-en-app` | Ningún texto de la interfaz nombra la política de privacidad (en una app de Google Play o App Store): Google Play la pide en la consola y dentro de la app |
| `sin-atribucion:<servicio>` | La atribución que piden sus términos. En TMDB, el aviso en los textos de la interfaz y el logo entre los recursos gráficos, por separado. Si la interfaz ya nombra al servicio (por ejemplo, «Data provided by TheMovieDB» en `strings.xml`), la brecha lo dice: es una atribución parcial |

**Recibe datos o solo es una fuente.** Un servicio al que el código llama por su host (`https://api.themoviedb.org/…`) recibe datos de la app: al menos la IP en cada llamada. Por eso la política de privacidad lo nombra. Un servicio que solo aparece como fuente de los datos que la app muestra (JustWatch, a través de TMDB) no recibe nada: va en las atribuciones, no en la política. `proyecto.md` lo dice en cada servicio.

## Dónde termina cada dependencia

Una dependencia de Gradle tiene un **alcance**, según su configuración:

| Alcance | Configuraciones | Cuenta para la declaración |
| --- | --- | --- |
| **Publicada** | `implementation`, `api`, `runtimeOnly`, las de `release` y las de un sabor (`freeImplementation`, `freeReleaseImplementation`) | Sí |
| **Depuración** | Las de otro tipo de build, también de un sabor (`debugImplementation`, `freeDebugImplementation`, `stagingImplementation`…) | No; `proyecto.md` la muestra como «no (debugImplementation)» |
| **Pruebas** | `test…`, `androidTest…`, `testFixtures…` | No se lista |
| **Build** | `ksp`, `kapt`, `annotationProcessor`, `compileOnly`, `lintChecks` y otras | No se lista |

- Un sabor va en alguna versión publicada, así que cuenta como publicada; un sabor con un tipo de build que no es `release` (`freeDebug…`), como depuración.
- Un permiso de un manifiesto de `main` o de `release` es de la versión publicada.
- En iOS, Flutter y la web, toda dependencia declarada cuenta como publicada: si un pod es solo de `Debug`, compruébalo en el código y regístralo.
- Un SDK de desarrollo (depuración, respuestas simuladas o registro del tráfico de red) que va en la versión publicada es un **aviso** de la detección y una **brecha**: el líder técnico comprueba si se usa en la versión publicada (por ejemplo, el interceptor de registro de OkHttp tiene que quedar en `NONE`).

## Los catálogos

`lanzamiento.py` reconoce un catálogo fijo; lo que no está en él no se inventa.

- **SDKs:** por ecosistema (Maven, CocoaPods o Swift Package, npm y pub), cada uno con su categoría (anuncios, analítica, errores, pagos, cuentas, notificaciones, atribución, ubicación, mapas, backend, consentimiento, depuración, red, imágenes y almacenamiento) y los **datos que recoge o envía** (por ejemplo, un SDK de anuncios: identificadores del dispositivo, ubicación aproximada, actividad en la app y diagnósticos). Los de red, imágenes y almacenamiento se listan, pero no aportan datos.
- **Servicios de terceros:** por el host o una palabra del código (por ejemplo, una API de datos de películas, sus datos de plataformas de streaming, mapas, clima, IA o un backend), con la dirección de sus términos, la atribución que piden y qué verificar del uso comercial.
- **Almacenamiento local:** DataStore, SharedPreferences, Room, SQLite, UserDefaults, Core Data, SwiftData, localStorage, IndexedDB, Keychain y archivos.
- **Datos por permiso:** cada permiso que da acceso a un dato (ubicación, contactos, cámara, micrófono, calendario, salud, SMS, el ID de publicidad) suma su categoría a los datos esperados.

`proyecto.md` junta todo en **«Datos que el código recoge o envía»**: cada categoría con lo que la origina. Esa lista es la que se compara con la declaración y la política ([cumplimiento.md](cumplimiento.md)).

### Lo que no reconoce

La detección se queda corta a propósito: prefiere no afirmar a afirmar mal. Cuando algo no está en el catálogo:

1. **Un host sin identificar** aparece en «Servicios de terceros» como `Host sin identificar` y es una brecha (`host`): el líder técnico lee el código que lo llama y dice qué datos recibe y con qué términos.
2. **Un SDK que no reconoce** (por ejemplo, uno de analítica propio de una empresa) no aparece. Si lo ves en las dependencias, lee qué envía.
3. **Lo leído se registra** como fuente de tipo código, con la ruta del archivo, y se cita en la fila de la matriz:

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py fuente --sesion 1b --tipo codigo --url app/src/main/java/com/ejemplo/app/data/Api.kt --titulo "Llamadas a api.ejemplo.com" --resumen "Envía el id de usuario y la búsqueda; no envía la ubicación"
```

Nunca se supone lo que un SDK o un servicio hace: se lee en el código o en su documentación oficial, y se cita.

## Las fichas publicadas

`proyecto.md` trae **«Fichas a buscar»**: la dirección pública de cada app por su id (la página de Google Play por `applicationId` y la consulta de App Store por bundle id). El script no abre la red: las abre el agente. Si la app está publicada, regístrala:

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py tienda --tienda google-play --url "https://play.google.com/store/apps/details?id=com.ejemplo.app" --nota 4.3 --resenas 1200 --descargas "10 k+" --actualizada 2026-10-02 --privacidad "https://ejemplo.com/privacidad"
```

- **Mejor con la página guardada:** `tienda --html <archivo>` lee los datos estructurados de la página y, del HTML visible, las descargas, la fecha, el correo, la descripción completa y la política (el enlace de la ficha, no el pie de página de Google). Con `--idioma`, los textos quedan por idioma. Cómo guardarla y qué agregar a mano está en [ficha.md](ficha.md#leer-la-ficha-publicada).
- **Los demás campos:** `--titulo`, `--descripcion-corta`, `--descripcion`, `--categoria`, `--clasificacion`, `--web`, `--correo`, `--novedades` y `--seguridad-datos`. `proyecto.md` los muestra en «Ficha publicada en …».
- Registra la ficha como fuente (tipo `tienda`) y, con `--nota`, carga la nota como métrica de la ficha pública ([medicion.md](medicion.md)). Un rango («50+») no es una métrica: va en el resumen de la fuente.
- **Lo que la ficha dice del dueño** (el correo, la web, el país del desarrollador) va al encargo con su origen: `encargo --contacto … --fuente S-…`. En el modo autónomo, `--supuestos` toma de la ficha la URL de la política para `--documentos`, salvo que sea editable o privada: entonces deja «sin definir». `tienda --html` lee además las novedades de la última versión.
- `--sin-privacidad` dice que la ficha no enlaza ninguna política de privacidad: es una brecha. Una política en una URL editable o privada (un Google Doc `/edit`, un archivo de Drive) también lo es.
- Registrar una ficha cambia el punto de partida a **app publicada**.

**Lo que la política describe y el código no tiene.** Con la política registrada (`declaracion --politica`), la brecha `politica-de-mas:<clave>` avisa de lo que promete sin que el código lo haga: una base local, preferencias guardadas (DataStore cuenta como SharedPreferences), reglas de copia de seguridad, analítica o anuncios. Con la declaración registrada, `contradiccion:<tienda>` avisa si la declaración dice que no se recogen datos y la política dice que sí, y `receptores:<tienda>`, si dice eso y un servicio recibe la IP en cada llamada.

Si la ficha no se puede leer (la página no carga o pide una sesión), trabaja con lo que hay en el repo y anótalo como vacío: no detiene nada.

## Punto de partida

| Punto | Cuándo lo deduce | Qué omite |
| --- | --- | --- |
| **Primer lanzamiento** | Sin ficha registrada ni publicaciones | Nada |
| **App publicada** | Hay una ficha registrada con `tienda` | Nada: audita lo que hay |
| **Versión nueva** | Ya hay una publicación registrada (`publicar`) y la versión detectada es otra | La 1a y la 1c. La 1b revisa solo lo nuevo ([cumplimiento.md](cumplimiento.md#temas-por-tienda)) |
| **Medición** | Ya hay una publicación y la versión es la misma | Todo hasta la 2: va directo a la sesión 4 |

El dueño lo corrige con `encargo --punto primer-lanzamiento|publicada|version-nueva|medicion`. En **medición** sin umbrales de un ciclo anterior, regístralos con `umbral` antes de `medir`, porque la 1c no corre ([medicion.md](medicion.md#umbrales)).

## Una versión nueva: `ciclo`

Para una app que ya pasó por hb-launch:

1. `detectar` (después de `publicar`, con la versión nueva en el código): compara los permisos, los SDKs, los servicios y los hosts de la versión publicada con los de la última publicación, y deja «Cambios desde la última publicación» en `proyecto.md`.
2. `ciclo`: `siguiente` lo pide (en `--json`, `tipo: ciclo`) cuando detecta una versión distinta de la última publicada. Guarda el ciclo anterior y reabre las sesiones; conserva la matriz, las fuentes, las tareas, las métricas y el encargo. Cada novedad es una brecha (`nuevo`) que la 1b cubre. El ciclo sigue hasta su propia puerta 2 y vuelve a terminar en «listo para publicar» (o en la publicación por la API autorizada).

Para una pasada de la ficha sin versión nueva (lo que pide un «iterar» de la puerta 3), después de `ciclo` corre `encargo --punto publicada`: con la misma versión, el punto deducido sería medición.

## Lo que falta no detiene nada

- **Sin `AGENTS.md`:** la plataforma, el id y la versión salen de los archivos de build.
- **Sin carpeta de hb-product:** el producto se reconstruye desde el código, la ficha y el encargo. Sin PRD, los umbrales salen del encargo, de la línea base o de un supuesto.
- **Sin ficha legible:** se trabaja con el repo y queda como vacío.
- **Sin app reconocida:** es un aviso; revisa `--proyecto` o anota la plataforma en el encargo.
- **Una app iOS sin `PrivacyInfo.xcprivacy`:** es un aviso y una brecha, no un error de la detección.

Todo esto queda en «Avisos de la detección» y en los supuestos de `proyecto.md`, para que el dueño lo vea. Las preguntas del encargo y los supuestos del modo autónomo están en [SKILL.md](../SKILL.md) y en [orquestacion.md](orquestacion.md#autonomía).
