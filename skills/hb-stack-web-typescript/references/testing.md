# Testing

## Qué se testea (mínimo)

| Qué | Cómo | Dónde |
| --- | --- | --- |
| Modelos y reglas de `domain` | Unitario, TypeScript puro | Junto al archivo: `invoice.test.ts` |
| Casos de uso de `application` | Unitario con fakes de los puertos | Junto al archivo |
| Esquemas de entrada y mappers | Unitario: casos válidos, inválidos y límites | Junto al archivo |
| Adaptadores de entrada (acciones, route handlers) | Unitario con el contexto y los casos de uso falsos: autenticación, autorización, validación y traducción de errores | Junto al archivo |
| Repositorios y migraciones | **Integración contra PostgreSQL real** en un contenedor | `*.int.test.ts` |
| Aislamiento entre tenants | Integración: cada repositorio con dos tenants, también con RLS y el rol de la app | `*.int.test.ts` |
| Concurrencia | Integración: operaciones en paralelo y el invariante | `*.int.test.ts` |
| Componentes de cliente | Testing Library: lo que el usuario ve y hace | Junto al componente |
| Flujos principales, páginas con Server Components async | E2E con Playwright contra el build de producción | `e2e/` |
| Accesibilidad | axe en cada página del e2e, más revisión manual de los flujos principales | `e2e/` |

- Herramientas de partida: **Vitest** para unitarios e integración, **Testing Library** para componentes, **Playwright** para e2e, **`@axe-core/playwright`** para accesibilidad y **Testcontainers** (`@testcontainers/postgresql`) para la base. Las que fije `AGENTS.md` mandan.
- Unitarios e integración van en configuraciones separadas del runner (los de integración necesitan Docker y tardan más). En un proyecto que sigue el perfil, los dos están en el DoD; si el DoD de `AGENTS.md` no corre integración, el test se escribe igual con su script (`test:int`) y se propone sumarlo, sin cambiar el DoD por cuenta propia.
- Sin Docker en la máquina, los tests de integración se escriben igual y se declaran "sin correr" en la entrega, con el comando para correrlos: nunca se reemplazan por un fake ni se marcan como pasados.
- **En el review**, un test de integración que no corrió no cuenta como verificado. Si corre en el CI del PR, se anota y no es hallazgo. Si no corre en ningún lado y cubre aislamiento, concurrencia o una migración, es un `issue` (no bloqueante por sí solo) hasta que alguien lo corra y lo diga; el veredicto nombra el riesgo que queda abierto.

## Fakes, no mocks

- Un fake implementa el puerto real con datos en memoria (`FakeInvoiceRepository`) y **respeta el tenant**: lo que guarda un tenant no lo devuelve a otro. Así los tests de los casos de uso también cuidan el aislamiento.
- Los fakes viven en `testing/` del dominio; los compartidos, en `shared/testing/`.
- Reloj, generador de ids y aleatoriedad son puertos: el test fija la hora y los ids. Los ids fijos son UUID válidos (versión y variante correctas): `z.uuid()` de Zod 4 rechaza ids como `00000000-0000-0000-0000-00000000000a`, y el test fallaría por el dato, no por el código.
- Un mock (`vi.mock`, `vi.fn`) solo para lo que no se puede falsear desde fuera: módulos del framework (`next/cache`, `next/navigation`), los módulos propios que solo lo envuelven (la sesión de `shared/auth/server`, que lee cookies, y la composición `server.ts` en el test de un adaptador de entrada) o un SDK de terceros. Las llamadas HTTP a terceros, con MSW o un fake del puerto.

## Estructura

- Un comportamiento por test, con un nombre que describe el caso: `it('rechaza emitir una factura ya emitida')`.
- Given / When / Then.

```ts
it('no devuelve facturas de otro tenant', async () => {
  // Given
  const invoices = new FakeInvoiceRepository();
  const listInvoices = makeListInvoices({ invoices });
  await invoices.create(scopeOf('tenant-a'), anInvoice({ number: 'A-1' }));

  // When
  const result = await listInvoices(contextOf('tenant-b'), {});

  // Then
  expect(result).toEqual([]);
});
```

## Integración con PostgreSQL

- Un contenedor por corrida del runner (no por test), con todas las migraciones aplicadas al arrancar: así se prueban también las migraciones.
- Cada test en su propio tenant (ids aleatorios) o dentro de una transacción que se revierte al terminar: los tests no dependen del orden ni se pisan en paralelo.
- La app de test se conecta con **el mismo rol que producción** (sin `BYPASSRLS` ni propiedad de las tablas), para que RLS se pruebe de verdad.
- Nunca una base compartida de desarrollo ni SQLite en lugar de PostgreSQL: los bloqueos, RLS y los errores de concurrencia no son los mismos.

## Aislamiento entre tenants

Por cada repositorio y por cada caso de uso que lee o escribe datos de tenant:

- [ ] Lo que crea el tenant A no aparece en las lecturas del tenant B (listas, búsquedas, conteos, exportaciones).
- [ ] B no puede leer, actualizar ni borrar un objeto de A **aunque conozca su id**: responde como "no existe".
- [ ] Con RLS: una consulta del rol de la app **sin** tenant fijado no devuelve filas (en una conexión nueva y en una que ya pasó por `withTenant`), y un `insert` con el `tenant_id` de otro tenant falla.
- [ ] Una entrada de caché de A nunca se sirve a B ([rendering.md](rendering.md)).
- [ ] Un adaptador de entrada ignora el `tenantId` que llega en la solicitud y usa el de la sesión.

## Concurrencia

```ts
it('nunca vende más stock del disponible', async () => {
  const scope = await givenProductWithStock({ qty: 5 });

  const results = await Promise.allSettled(
    Array.from({ length: 20 }, () => reserveStock(scope, { productId, qty: 1 })),
  );

  expect(results.filter(isOk)).toHaveLength(5);
  expect(await stockOf(scope, productId)).toBe(0);
});
```

- Contra PostgreSQL real, con más operaciones en paralelo que el recurso disponible.
- Comprueba el **invariante** (stock nunca negativo, un solo cobro por clave de idempotencia, un solo registro por clave única), no el orden.
- Con `serializable`: un test que fuerza el conflicto y comprueba que el reintento termina bien.
- Las claves de idempotencia: la misma solicitud dos veces en paralelo produce un solo efecto y la misma respuesta.

## Configuración del runner

- **`server-only`** lanza un error al importarse fuera del servidor de React, y Vitest no lo es: en la configuración de Vitest, `resolve.alias` lo apunta a un módulo vacío. Así los tests de los casos de uso, los repositorios y las acciones pueden importar módulos de servidor.
- **Testing Library con Vitest sin `globals: true`** no limpia el DOM entre tests: `afterEach(cleanup)` en el archivo de setup. Los matchers de DOM (`toBeInTheDocument`, `toHaveAccessibleName`) vienen de `@testing-library/jest-dom/vitest`, importado en ese setup.
- Los tests de integración (`*.int.test.ts`) quedan fuera de la configuración de los unitarios y tienen la suya, con el setup global que levanta PostgreSQL.

## Componentes

- Testing Library con consultas por rol y nombre accesible (`getByRole('button', { name: 'Emitir' })`): si no se encuentra así, tampoco lo encuentra un lector de pantalla.
- Interacción con `user-event`, no disparando eventos a mano.
- Cada estado de la vista: carga, contenido, vacío, error y sin permiso.
- Los Server Components `async` no se renderizan en Vitest: su lógica está en casos de uso con tests unitarios, y la página se prueba en el e2e ([variants/nextjs.md](variants/nextjs.md)).

## E2E

- Contra el build de producción (no el servidor de desarrollo), con una base de datos efímera sembrada por el propio test.
- Selectores por rol y texto visible; `data-testid` solo cuando no hay otra forma.
- Cada test crea sus datos y su sesión (un estado de autenticación preparado por la API, no el formulario de login en cada test).
- Los flujos principales, el login y un flujo con dos tenants (B no ve lo de A navegando ni cambiando ids en la URL).
- **Estado que sobrevive:** en cada vista con estado (filtros, un formulario a medio llenar, un paso de un flujo), un test recarga la página y vuelve atrás, y comprueba que lo que debe sobrevivir sigue (en la URL, el servidor o `sessionStorage`, según [rendering.md](rendering.md)) y que lo que no, se reinició.
- Un chequeo de axe por página sin violaciones de WCAG 2.2 A y AA (`withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'])`).
- Nada de esperas fijas (`waitForTimeout`): aserciones que esperan solas.

## Cobertura

- La que fije el proyecto como gate en el CI. Se mide sobre `domain`, `application`, `infrastructure` y los adaptadores de entrada; se excluye el código generado y la composición (`server.ts`).
- La cobertura no reemplaza a los tests de aislamiento ni de concurrencia: un 100% sin ellos no prueba lo que más importa.
