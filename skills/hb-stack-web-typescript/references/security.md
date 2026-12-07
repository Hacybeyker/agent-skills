# Seguridad web

Supón que cualquiera puede llamar a cualquier endpoint con cualquier dato, leer todo lo que llega al navegador y reintentar mil veces. La referencia de requisitos es **[OWASP ASVS 5.0.0](https://asvs.owasp.org/)** (mayo de 2025) y la de riesgos, el **[OWASP Top 10:2025](https://top10.owasp.org/2025)**. La seguridad se aplica desde el primer commit.

## Nivel objetivo

- **ASVS nivel 2** para toda app con cuentas de usuario, datos personales o varios tenants; es el que OWASP recomienda para la mayoría. El nivel 1 solo para sitios públicos sin cuentas; el 3, si el proyecto lo pide (salud, finanzas).
- Un requisito se cita con su versión: `v5.0.0-8.2.1` (capítulo, sección, requisito), en el review y en los comentarios que justifican una decisión.

| Capítulo de ASVS 5.0.0 | Dónde se aplica en este perfil |
| --- | --- |
| V1 Encoding and Sanitization · V2 Validation and Business Logic | Validación en el borde y consultas parametrizadas (abajo; [architecture.md](architecture.md)) |
| V3 Web Frontend Security | Cabeceras, CSP y cookies (abajo) |
| V4 API and Web Service · V5 File Handling | Route handlers, webhooks y archivos subidos (abajo) |
| V6 Authentication · V7 Session Management | Sesiones (abajo) |
| V9 Self-contained Tokens · V10 OAuth and OIDC | Tokens firmados de sesión y el proveedor de identidad: los configura la librería de autenticación del proyecto, y se revisan contra estos capítulos |
| V8 Authorization | Autorización por objeto y por tenant (abajo; [architecture.md](architecture.md)) |
| V11 Cryptography · V12 Secure Communication · V14 Data Protection | Secretos, TLS y datos sensibles (abajo) |
| V13 Configuration · V15 Secure Coding and Architecture | Dependencias, configuración y límites entre capas |
| V16 Security Logging and Error Handling | [observability.md](observability.md) |

## Top 10:2025 en este stack

| Riesgo | Defensa principal |
| --- | --- |
| A01 Broken Access Control | Autorización en el servidor en cada página, acción y route handler, por objeto y por tenant; `TenantContext` obligatorio y RLS |
| A02 Security Misconfiguration | Cabeceras, CSP, nada de modo debug ni de mensajes internos en producción, configuración validada al arrancar |
| A03 Software Supply Chain Failures | Lockfile versionado, instalación congelada en el CI, versiones estables, auditoría de dependencias, actions fijadas |
| A04 Cryptographic Failures | TLS siempre, contraseñas con Argon2id, secretos fuera del código, nada de criptografía propia |
| A05 Injection | Consultas parametrizadas, esquemas en el borde, React escapa por defecto, sin `dangerouslySetInnerHTML` sin sanear |
| A06 Insecure Design | Casos de uso con sus invariantes, límites por tenant, operaciones atómicas ([data.md](data.md)) |
| A07 Authentication Failures | Sesiones bien configuradas, límite de intentos, MFA donde el riesgo lo pide |
| A08 Software or Data Integrity Failures | Firma de webhooks verificada, imágenes de contenedor de origen conocido, nada de deserializar datos sin esquema |
| A09 Security Logging and Alerting Failures | Eventos de seguridad registrados por tenant y con alertas ([observability.md](observability.md)) |
| A10 Mishandling of Exceptional Conditions | Errores esperados como valores, excepciones atrapadas en el borde, ningún fallo que deje un permiso abierto (*fail closed*) |

## Autorización

- **Cada adaptador de entrada autoriza**: la página, la acción de servidor y el route handler, aunque el layout o el proxy ya lo hicieran. El proxy solo hace redirecciones optimistas.
- **Por objeto:** que el usuario pueda "ver facturas" no le permite ver la factura `123`: el repositorio la busca dentro de su tenant y el caso de uso comprueba el permiso sobre ese objeto. Un id de otro tenant responde como "no existe". Cuando comprobar y escribir deben ser atómicos ("solo quien creó el borrador lo descarta"), la condición va en la misma sentencia del repositorio (`where id = $1 and created_by = $2`) y el caso de uso decide con lo que devuelve: así no hay una lectura, una decisión y una escritura separadas ([data.md](data.md)).
- Los permisos se comprueban con una función del dominio (`can(ctx, 'invoices:issue', invoice)`), no con `if (user.role === 'admin')` repartidos por la UI. Ocultar un botón no es autorizar.
- Denegar por defecto: una ruta o acción nueva sin regla de permisos no responde.

## Sesiones y autenticación

- **Usa una librería de autenticación mantenida o el proveedor de identidad del proyecto.** No implementes el flujo de contraseñas, tokens o OAuth a mano.
- **Cookie de sesión:** `__Host-` como prefijo, `HttpOnly`, `Secure`, `SameSite=Lax` (o `Strict` si no hay enlaces entrantes que deban llegar logueados) y `Path=/`, sin `Domain`. Contenido opaco (un id aleatorio con la sesión guardada en el servidor) o un token firmado y cifrado de vida corta; nunca datos del usuario legibles.
- **El id de sesión se regenera** al iniciar sesión y en cada cambio de privilegio (cambio de contraseña, de rol, de tenant), y el anterior se invalida.
- **Expiración en el servidor** por inactividad y absoluta, con valores escritos en `AGENTS.md` según el riesgo (OWASP da como referencia 15 a 30 minutos de inactividad en apps de bajo riesgo). Cerrar sesión invalida la sesión en el servidor, no solo borra la cookie.
- **Contraseñas** (si la app las guarda): Argon2id con al menos 19 MiB de memoria, 2 iteraciones y paralelismo 1, o la configuración equivalente que publica OWASP; scrypt o bcrypt solo en sistemas que ya los usan.
- Límite de intentos por cuenta y por IP en el login, el registro y la recuperación; mensajes que no revelan si la cuenta existe.
- Tokens de un solo uso (verificar correo, recuperar contraseña, invitaciones) aleatorios, con expiración corta y guardados como hash.

## CSRF

- Las cookies con `SameSite` son defensa en profundidad, no la defensa.
- Toda solicitud que cambia estado verifica el origen: `Sec-Fetch-Site` (Fetch Metadata) con respaldo en `Origin`. Las acciones de servidor del framework ya comparan `Origin` con `Host` ([variants/nextjs.md](variants/nextjs.md)); los route handlers que cambian estado y aceptan cookies lo hacen ellos.
- Nunca se cambia estado con `GET`.

## Validación de entrada y salida

- **Todo lo que entra se parsea con un esquema** en el borde: formularios, parámetros de URL, cuerpos, cabeceras que se usan, webhooks, archivos y respuestas de terceros ([architecture.md](architecture.md)). Límites de longitud y de tamaño en cada campo.
- **Consultas siempre parametrizadas.** SQL armado con plantillas solo con la API segura del query builder; nunca concatenando texto del usuario, tampoco en `ORDER BY` (una lista blanca de columnas).
- **HTML:** React escapa por defecto. `dangerouslySetInnerHTML` solo con HTML saneado en el servidor; los `href` que vienen del usuario se validan (`https:` o rutas internas, nunca `javascript:`).
- **Redirecciones** a una URL de la solicitud (`?next=`): solo rutas internas o una lista blanca de orígenes.
- **SSRF:** el servidor no hace `fetch` a una URL que da el usuario sin una lista blanca de destinos; nunca a direcciones internas ni a metadatos de la nube.
- **Archivos subidos:** tipo comprobado por contenido (no por extensión), tamaño máximo, nombre generado por el servidor con el tenant en la ruta, guardados fuera del sitio público y servidos con `Content-Disposition` y `X-Content-Type-Options: nosniff`.

## Cabeceras

| Cabecera | Valor de partida |
| --- | --- |
| `Content-Security-Policy` | Estricta con nonce y `'strict-dynamic'` donde el render lo permite; `object-src 'none'`, `base-uri 'none'` (o `'self'`) y `frame-ancestors 'none'` siempre ([variants/nextjs.md](variants/nextjs.md)) |
| `Strict-Transport-Security` | `max-age=63072000; includeSubDomains` (y `preload` cuando el dominio entero está listo) |
| `X-Content-Type-Options` | `nosniff` |
| `Referrer-Policy` | `strict-origin-when-cross-origin` |
| `Permissions-Policy` | Apaga lo que no se usa: `camera=(), microphone=(), geolocation=()` |
| `Cross-Origin-Opener-Policy` | `same-origin` |

- `frame-ancestors` de la CSP reemplaza a `X-Frame-Options`; si se envía también, `DENY`. `X-XSS-Protection` no se envía (o se envía `0`): está obsoleta.
- La CSP se prueba primero en `Content-Security-Policy-Report-Only` con un endpoint de reportes, y se endurece con los reportes.

## Secretos y configuración

- **Ningún secreto en el código, en el repo ni en el bundle del cliente.** Llegan por variables de entorno o por el gestor de secretos de la plataforma, y `shared/config` los valida con un esquema al arrancar (no al importar el módulo: el build también lo importa; [variants/nextjs.md](variants/nextjs.md)): si falta uno, el proceso no arranca.
- Los módulos que leen secretos importan `server-only`. Ninguna variable pública del framework (las que se incrustan en el bundle) lleva un secreto.
- `.env*` locales fuera del repo; un `.env.example` versionado con los nombres y sin valores.
- `gitleaks` (o similar) en el CI.
- Rotación: cada secreto puede cambiarse sin desplegar código, y las claves que se comparten entre réplicas admiten dos valores durante la rotación cuando la herramienta lo permite.

## Datos sensibles

- TLS en todo, también entre la app y la base. Nada de datos personales en URLs (quedan en logs y en el `Referer`).
- Los logs, las métricas, los errores y los eventos de analytics no llevan contraseñas, tokens, cookies, cuerpos completos ni datos personales ([observability.md](observability.md)).
- Lo que el usuario borra se borra (o se anonimiza) también en las copias derivadas, con la política de retención escrita en `AGENTS.md`.

## Dependencias

- Lockfile versionado e instalación congelada en el CI (`pnpm install --frozen-lockfile`). Solo versiones estables.
- `pnpm audit` (o el escáner del proyecto) en el CI; una vulnerabilidad alta o crítica con parche se corrige antes de integrar.
- pnpm no ejecuta los scripts de instalación de las dependencias salvo los aprobados. Cuando una dependencia nueva trae uno, pnpm avisa (builds ignorados) y lo deja para decidir en `allowBuilds` de `pnpm-workspace.yaml`: en `false` salvo que el paquete no funcione sin él y hayas revisado qué hace. Ese archivo y la decisión van a "Para revisar".

## Checklist antes de cada release

- [ ] Cada página, acción y route handler nuevo autentica y autoriza en el servidor, por objeto y por tenant.
- [ ] Todo lo que entra pasa por un esquema; ninguna consulta concatena texto.
- [ ] Los tests de aislamiento entre tenants pasan ([testing.md](testing.md)).
- [ ] Cookies de sesión con `__Host-`, `HttpOnly`, `Secure` y `SameSite`; el id se regenera al iniciar sesión.
- [ ] Cabeceras y CSP presentes en producción (revisadas con las herramientas del navegador o un escáner).
- [ ] Cero secretos en el código, el repo y el bundle (busca `apiKey`, `secret`, `token`, `password` y las variables públicas del framework).
- [ ] Dependencias sin vulnerabilidades altas o críticas con parche disponible.
- [ ] Logs y errores sin datos sensibles; los errores del cliente no muestran pilas ni mensajes internos.
