# Render y caché

Dónde se dibuja cada parte de la página, qué se guarda y quién lo invalida. Las APIs concretas de cada framework están en su variante ([variants/nextjs.md](variants/nextjs.md)); aquí van las decisiones que no cambian.

## Servidor primero

- **Se renderiza en el servidor por defecto.** Un componente pasa al cliente solo si necesita interacción (estado, eventos, efectos, APIs del navegador), y entonces es una **hoja**: lo más abajo posible del árbol, con props pequeñas y serializables.
- **Los datos se leen en el servidor llamando a los casos de uso**, no haciendo `fetch` a una API propia. Un route handler propio existe para clientes externos (otra app, un webhook), no para que la app se hable a sí misma.
- **Al cliente viaja solo lo que pinta.** Todo lo que se pasa de un componente de servidor a uno de cliente termina en el HTML o en el payload, visible para el usuario: nunca el modelo completo de la base, tokens, ids internos que no necesita ni datos de otros usuarios. Mapea a un modelo de vista.
- **Lo lento no bloquea lo rápido:** el contenido que depende de datos lentos se transmite por streaming detrás de un límite de carga (`Suspense`), con un esqueleto del mismo tamaño para no mover el layout ([performance.md](performance.md)).
- **Mutaciones por un adaptador de entrada** (acción de servidor, route handler) que valida, autentica, autoriza, delega en un caso de uso e invalida la caché que toca. Los formularios funcionan también antes de que cargue el JavaScript, cuando el framework lo permite.

## Estado de la UI

| Estado | Dónde |
| --- | --- |
| Datos del negocio | En el servidor: casos de uso y su caché. El cliente no guarda copias que alguien deba sincronizar |
| Filtros, orden, página, pestaña, búsqueda | En la URL (parámetros de búsqueda): se comparte, se recarga y vuelve con el botón atrás |
| Lo que el usuario escribe y no envió | En el formulario (estado local); si debe sobrevivir a recargar, en `sessionStorage`, nunca con datos sensibles |
| Estado visual efímero (abierto, hover, foco) | Estado local del componente |
| Estado optimista de una mutación | En el componente, con la primitiva del framework, y se descarta con la respuesta del servidor |

Una librería de estado global (Redux, Zustand) o de caché de cliente (TanStack Query, SWR) entra solo si una pantalla muy interactiva lo pide y queda escrito en `AGENTS.md`; si ya está, se usa con las reglas de [legacy.md](legacy.md).

## Qué se puede cachear

| Dato | Caché |
| --- | --- |
| Público e igual para todos (catálogo, contenido, páginas de marketing) | Prerenderizado o cacheado en el servidor y en el CDN, con invalidación por etiqueta |
| De un tenant, igual para todos sus usuarios | Caché del servidor con el **tenant en la clave**, nunca en el CDN ni en una página estática |
| De un usuario (su perfil, sus permisos, su carrito) | Sin caché compartida: por solicitud, o en una caché privada que el framework ate a la sesión |
| Secretos, tokens, datos sensibles | Nunca |

- **La clave de caché incluye todo lo que cambia el resultado:** tenant, idioma, rol o plan si cambia lo que se ve. Un dato que no está en la clave se filtra entre quienes comparten la entrada.
- **Dentro de una función cacheada no se leen cookies, cabeceras ni la sesión:** se leen fuera, se valida el tenant y se pasa como argumento, para que forme parte de la clave.
- **Cada entrada cacheada lleva etiquetas** por entidad y por tenant (`tenant:<id>:invoices`, `tenant:<id>:invoice:<id>`), y la mutación invalida las suyas. Una caché sin forma de invalidarla es un bug programado.
- **El tiempo de vida es un respaldo, no la estrategia:** se elige por cuánto tiempo es aceptable un dato viejo si otra vía (otro servicio, una tarea) lo cambia sin invalidar.

## Invalidación

Las mismas reglas que en el resto de los perfiles: una caché que nadie invalida muestra datos viejos justo después de que el usuario los cambió.

- **Toda escritura que toca un dato cacheado lo invalida, también cuando el resultado es incierto.** Tras un timeout, un error de red o un 5xx de un tercero, el cambio pudo haberse aplicado: se invalida. Solo un rechazo de negocio explícito (la validación, un 4xx) deja la caché intacta.
- **Quien escribe ve lo que escribió:** tras una mutación, la respuesta muestra el dato nuevo, no el cacheado (en Next.js, `updateTag` dentro de la acción; [variants/nextjs.md](variants/nextjs.md)).
- **Invalida lo mínimo:** etiquetas de lo que cambió, no la ruta entera ni toda la caché.
- **Una vista sin caché también se vuelve a pintar** después de una mutación (en Next.js, `refresh()` dentro de la acción), y también tras un rechazo que significa que el dato cambió por otra vía ("ya la reservó otro"): quien perdió la carrera ve el estado real.
- **Al cerrar sesión o cambiar de tenant** se descarta toda caché del cliente (router, librerías de cliente, `sessionStorage`).
- **Tests:** una segunda lectura no vuelve a la fuente; una escritura exitosa invalida; una con resultado incierto invalida; un rechazo de negocio no invalida; un tenant nunca recibe la entrada de otro ([testing.md](testing.md)).

## Varias réplicas

Con más de una instancia del servidor, una caché en la memoria de cada proceso diverge: la réplica A invalida y la B sigue sirviendo el dato viejo.

- **La caché del servidor es compartida** (Redis, Valkey o el almacén que elija el proyecto) o se acepta por escrito que cada réplica tenga la suya con un tiempo de vida corto. La invalidación debe llegar a todas.
- **Las claves y los secretos que el framework usa entre solicitudes son iguales en todas las réplicas** (en Next.js, la clave de cifrado de las acciones de servidor y el id del despliegue; [variants/nextjs.md](variants/nextjs.md)).
- **Si el almacén compartido cae, la app sigue sirviendo** sin caché (más lenta) y lo registra: una caché nunca es la fuente de verdad.
- **Durante un despliegue conviven versiones** (A sigue viva mientras arranca B): la caché no debe servir a una versión entradas con la forma de la otra. Versiona la clave o el espacio de nombres por despliegue cuando el formato cambia ([deployment.md](deployment.md)).
- **Regenerar en segundo plano** (stale-while-revalidate) está bien para datos públicos; para datos de tenant, el tiempo de vida máximo se decide con el dueño del producto.

## Caché HTTP y CDN

| Respuesta | `Cache-Control` |
| --- | --- |
| Recursos estáticos con hash en el nombre | `public, max-age=31536000, immutable` (lo pone el framework) |
| Páginas públicas iguales para todos | La que decida el framework según su revalidación, o `public, s-maxage=…, stale-while-revalidate=…` |
| Cualquier respuesta que dependa de la sesión, el tenant o una cookie | `private, no-store` |

- Nunca cachees en un CDN una respuesta que lee cookies o cabeceras de autenticación. Si el CDN cachea por URL, la URL de un tenant debe ser distinta o la respuesta, privada.
- `Vary` solo con cabeceras que de verdad cambian la respuesta: un `Vary: Cookie` hace inútil la caché compartida.
