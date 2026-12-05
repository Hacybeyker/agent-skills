# Detección y punto de partida (sesión 0)

Lo primero es entender qué hay, sin suponer nada. `lanzamiento.py detectar` lee el proyecto **sin modificarlo** y deja todo en `proyecto.md`: las apps, los permisos, los SDKs, los servicios de terceros, lo que se guarda en el dispositivo, los idiomas y el historial. Con eso, y con la ficha publicada si existe, se elige el punto de partida.

```bash
cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py detectar --proyecto <raíz de la app>
```

- La carpeta del lanzamiento es `launch/` en la raíz del proyecto, o la que diga la línea `Carpeta:` de la sección `## Lanzamiento` de `AGENTS.md`. `--carpeta` la cambia en cada comando.
- `proyecto.md` lo regenera el script en cada comando: **no lo edites**. Lo que falte o esté mal se corrige leyendo el código y registrándolo (abajo).
- Correr `detectar` otra vez es seguro: muestra qué cambió desde la detección anterior y recalcula las brechas ([cumplimiento.md](cumplimiento.md#brechas)).

## Qué lee

| Fuente | Qué saca |
| --- | --- |
| `AGENTS.md` | El título, el perfil (`Perfil:`), si tiene `## Producto` (la carpeta de hb-product) y `## Lanzamiento` (la carpeta del lanzamiento) |
| Gradle (`build.gradle` y `build.gradle.kts`, hasta 4 niveles) y `libs.versions.toml` | El módulo de la app (`com.android.application` o `applicationId`), el id (`applicationId` o `namespace`), `versionName`, `versionCode`, `minSdk`, `targetSdk` y los tipos de build. Lee valores literales, constantes del archivo y `libs.versions.<clave>` |
| `AndroidManifest.xml` | Los permisos (`uses-permission`, también los quitados con `tools:node="remove"`), si hay `<queries>` (consultas a otras apps) y los hosts de los enlaces profundos |
| Xcode: `project.pbxproj`, `Info.plist`, `Podfile`, `Package.resolved`, `PrivacyInfo.xcprivacy` | El bundle id (sin los de pruebas), `MARKETING_VERSION`, `CURRENT_PROJECT_VERSION`, `IPHONEOS_DEPLOYMENT_TARGET`, las configuraciones, las claves `NS…UsageDescription` (los permisos de iOS), los pods y los Swift Packages, y si existe el manifiesto de privacidad |
| `package.json`, el manifiesto web y el service worker | Las `dependencies` (no las `devDependencies`), el nombre y el `short_name` del manifiesto (`manifest.webmanifest`, `manifest.json` o `site.webmanifest`), si hay service worker (`sw.js`, `service-worker.js` o un plugin de PWA) y si es React Native o Expo. Es una app web si hay un manifiesto web, un framework web (React DOM, Next, Vue, Svelte, Angular, Vite, Astro…) o un `index.html`: un `package.json` solo de herramientas no cuenta |
| `pubspec.yaml` | Las dependencias de Flutter y la versión |
| El código (`.kt`, `.java`, `.swift`, `.dart`, `.js`, `.ts`, `.xml`, `.json`, `.plist` y otros) | Los servicios de terceros conocidos, los hosts que no reconoce, lo que guarda en el dispositivo y dónde se muestra cada servicio en la interfaz |
| `res/values-*/strings.xml` y `*.lproj` | Los idiomas de la app; en Android, si `values/` tiene traducciones al lado, supone que el predeterminado es inglés |
| `CHANGELOG.md` y los tags de git | Las versiones con su fecha y los 20 tags más recientes |
| La carpeta de hb-product | La de `Carpeta:` en `## Producto` de `AGENTS.md`, o `product/` con su `producto.json`: si hay PRD (`04-prd.md`), documentos legales de la 4b (`04-legal/`) y validación (`03-validacion.md`) |
| `fastlane/metadata` | Los textos de la ficha guardados en el repo: título y descripciones de Google Play, y nombre, subtítulo, descripción, palabras clave y texto promocional de App Store, por idioma |

No entra en las carpetas de build, dependencias, pruebas ni depuración (`build`, `node_modules`, `Pods`, `test`, `androidTest`, `debug`, `mocks`, `fixtures`, `generated` y otras), ni en `launch/`, `product/`, `reports/` y `docs/` de la raíz.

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

- Registra la ficha como fuente (tipo `tienda`) y, con `--nota`, carga la nota como métrica de la ficha pública ([medicion.md](medicion.md)).
- `--sin-privacidad` dice que la ficha no enlaza ninguna política de privacidad: es una brecha.
- Registrar una ficha cambia el punto de partida a **app publicada**.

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
