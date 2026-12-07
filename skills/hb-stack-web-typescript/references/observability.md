# Observabilidad

Cuando algo falla en producción, alguien tiene que poder responder qué pasó, a quién (qué tenant), desde cuándo y por qué, sin acceder a la máquina ni agregar logs y volver a desplegar. Cuatro señales: logs, métricas, errores y eventos, unidas por el id de la traza.

## Base común

- **OpenTelemetry** para trazas y métricas (en el SDK de JavaScript las dos son estables; los logs siguen en desarrollo, así que los logs van con un logger JSON y llevan el id de la traza). Propagación W3C Trace Context (`traceparent`) hacia y desde los servicios que se llaman.
- Atributos con las convenciones semánticas estables de HTTP: `http.request.method`, `http.route` (la plantilla, `/invoices/[invoiceId]`, nunca la URL con ids), `http.response.status_code`.
- Cada solicitud tiene un id; cada log, error y evento de esa solicitud lo lleva, junto con `trace_id`, `tenant_id`, la versión desplegada y el entorno.
- La instrumentación se inicia en el punto que da el framework ([variants/nextjs.md](variants/nextjs.md)) y vive en `shared/observability/`; los dominios reciben un logger y un medidor, no importan el SDK.

## Logs

- **JSON estructurado** (Pino o el logger del proyecto), a la salida estándar; la plataforma los recoge. Nada de `console.log` en el código de la app.
- Un mensaje fijo y los datos en campos: `logger.info({ invoiceId, durationMs }, 'invoice issued')`, no texto interpolado. Así se busca y se agrega.
- **Niveles:** `error` (algo falló y alguien debe mirarlo), `warn` (degradado pero atendido: un reintento, la caché caída), `info` (hechos de negocio y del ciclo de vida: arranque, despliegue, migración), `debug` (apagado en producción).
- **Nunca** contraseñas, tokens, cookies, cabeceras de autorización, cuerpos completos de solicitudes, ni datos personales (correo, nombre, documento). El logger tiene una lista de campos que se ocultan (*redact*), y un test que lo comprueba.
- `tenant_id` y el id del usuario como identificadores opacos, nunca nombres.

## Métricas

- **RED por ruta y por acción:** tasa de solicitudes, tasa de errores y duración (histograma, para ver p50, p95 y p99), etiquetadas por `http.route` y código de estado.
- **De recursos:** uso del pool de la base (conexiones en uso y en espera), aciertos y fallos de la caché, tamaño y antigüedad de las colas y del outbox, reintentos por `40001`.
- **De negocio:** las que importan al producto (facturas emitidas, pagos fallidos), por tenant solo si la cardinalidad lo permite.
- **Web Vitals reales:** el navegador envía LCP, INP y CLS por ruta ([performance.md](performance.md)); se miran en el p75.
- **Cardinalidad acotada:** nada de ids de objeto, URLs completas ni ids de usuario como etiqueta de una métrica. El tenant, solo si son pocos o en métricas pensadas para eso.

## Errores

- Todo error inesperado del servidor se reporta una vez, con su pila, el id de la traza, la ruta, el tenant y la versión: con el gancho de errores del framework (`onRequestError` en Next.js) y con los límites de error de la UI.
- Los errores del navegador también (un SDK como Sentry o el que use el proyecto), con *source maps* subidos al servicio y nunca servidos en público.
- **Un error esperado no es un error del sistema:** un rechazo de negocio o una validación fallida se cuenta como métrica, no se reporta como excepción. Si todo es error, nadie mira los errores.
- Agrupación por causa y una alerta por error nuevo o por aumento brusco, no por cada ocurrencia.
- El usuario ve un mensaje claro y un id de referencia (el de la traza) que soporte puede buscar, nunca la pila ni el mensaje interno.

## Eventos

- **Eventos de dominio** (`invoice.issued`) para que otros dominios reaccionen y para el análisis del producto: nombre en pasado, versión del esquema, `tenant_id`, el id del objeto y lo mínimo necesario. Salen por el outbox, en la misma transacción que el cambio ([data.md](data.md)).
- **Auditoría de seguridad:** inicio y cierre de sesión, intentos fallidos, cambios de permisos, de contraseña y de configuración del tenant, exportaciones de datos y accesos denegados. Quién (usuario y tenant), qué, sobre qué objeto, cuándo y desde dónde. Se guarda aparte, sin poder editarse desde la app, con la retención que fije `AGENTS.md`.
- Analytics de producto solo con el consentimiento que pida la ley aplicable y sin datos personales en los atributos.

## Alertas

- Sobre síntomas que ve el usuario (tasa de errores, latencia p95, readiness que falla, Web Vitals que empeoran), no sobre causas sueltas (CPU alta).
- Cada alerta tiene dueño, un umbral escrito y qué hacer cuando suena. Una alerta que nadie atiende se borra o se arregla.
- Durante un despliegue, las mismas señales deciden el retroceso ([deployment.md](deployment.md)).

## Tests

- El logger oculta los campos sensibles.
- Un error inesperado en un caso de uso llega al reporte con el tenant y la ruta, y la respuesta al cliente no lo expone.
- Las acciones de auditoría escriben su evento (también cuando se deniega el acceso).
