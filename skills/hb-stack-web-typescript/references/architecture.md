# Arquitectura

Monolito modular en TypeScript, organizado por **dominios** (las features del negocio), con capas dentro de cada dominio y límites que se pueden comprobar con el linter. Un dominio crece hasta ser un módulo aparte sin reescribirse.

## Capas de un dominio

| Capa | Contiene | Depende de |
| --- | --- | --- |
| `domain` | Modelos de negocio inmutables, reglas e invariantes, errores de dominio. **TypeScript puro**: ni framework, ni base de datos, ni `fetch` | Nada |
| `application` | Casos de uso (comandos y consultas) y los **puertos** que necesitan (interfaces de repositorio, reloj, generador de ids, servicios externos) | `domain` |
| `infrastructure` | Implementaciones de los puertos: repositorios PostgreSQL, clientes HTTP de terceros, colas; filas y DTO; mappers | `application`, `domain` |
| `ui` | Componentes de la UI del dominio y sus **adaptadores de entrada** (acciones de servidor, route handlers): validan, autentican, autorizan y delegan en un caso de uso | `application`, `domain` |

- **Regla de dependencia:** `ui → application → domain ← infrastructure`. La UI nunca importa `infrastructure`: recibe los casos de uso ya armados desde la composición del dominio (abajo).
- **La capa `application` siempre existe**, aunque un caso de uso solo delegue en el repositorio: así la UI no depende de la base de datos y la lógica tiene un lugar fijo cuando crece. Es el equivalente web del "dominio siempre existe" del perfil móvil.
- Las filas de la base y los DTO de terceros no salen de `infrastructure`: siempre se mapean a modelos de dominio.

## Estructura

```
src/
├── app/                         rutas del framework: solo componen y delegan (variante)
├── domains/
│   └── invoices/
│       ├── domain/              invoice.ts, invoice-errors.ts, money.ts
│       ├── application/         issue-invoice.ts, list-invoices.ts, ports.ts
│       ├── infrastructure/      pg-invoice-repository.ts, invoice-row.ts, invoice-mappers.ts
│       ├── ui/                  invoice-list.tsx, issue-invoice-form.tsx, issue-invoice-action.ts
│       ├── testing/             fake-invoice-repository.ts (fakes del dominio)
│       ├── server.ts            composición: arma los casos de uso con sus implementaciones (solo servidor)
│       └── index.ts             API pública: tipos y lo que otros dominios pueden usar
└── shared/                      solo lo que usan 2 o más dominios
    ├── design-system/           tokens y componentes ([ui.md](ui.md))
    ├── db/                      pool, transacciones, `withTenant` ([data.md](data.md))
    ├── auth/                    sesión y contexto de la solicitud ([security.md](security.md))
    ├── observability/           logger, métricas, errores ([observability.md](observability.md))
    ├── config/                  variables de entorno validadas al arrancar
    └── kernel/                  Result, ids tipados, errores base
```

- **Nombres de archivo en kebab-case**, un concepto por archivo. Los componentes se exportan en PascalCase; nada de `export default` salvo donde el framework lo exige (páginas, layouts).
- **Promueve a `shared/` solo cuando 2 o más dominios lo necesitan.** Antes, la duplicación es más barata que el acoplamiento.
- `server.ts` importa `server-only` (o el equivalente de la variante): si un componente de cliente lo importa por error, el build falla en vez de mandar código de servidor al navegador.

### Límites entre dominios

- Un dominio solo importa de otro lo que exporta su `index.ts` (tipos, ids, eventos) o su `server.ts` (casos de uso que el otro necesita). Nunca su interior.
- `app/` importa de un dominio su `index.ts`, su `server.ts` y los componentes y adaptadores de su `ui/`; nunca `domain/`, `application/` ni `infrastructure/` directamente.
- Los límites se comprueban en el lint, no en el review: `no-restricted-imports` de ESLint con patrones por capa y por dominio, o la herramienta de límites que ya use el proyecto. Una regla que nadie comprueba se rompe en el primer apuro.
- Si dos dominios se llaman mutuamente, falta un tercero o un evento: un ciclo entre dominios bloquea el merge.
- Lo que cruza dominios en una misma transacción lo coordina un caso de uso del dominio dueño de la operación, que recibe los puertos de los otros.

### Cuándo separar

Empieza con un paquete y carpetas. Pasa a paquetes de un monorepo (workspaces del gestor de paquetes) cuando aparezca alguna señal: equipos que se pisan, builds o tests lentos, un dominio que se despliega o escala aparte. Como los límites ya existen, cada dominio pasa a su paquete sin cambiar su API pública.

## Composición e inyección

- **Sin contenedor de DI.** Cada caso de uso es una función fábrica que recibe sus puertos: `makeIssueInvoice({ invoices, clock })`. `server.ts` la arma con las implementaciones reales; los tests, con fakes.
- Nada de singletons de módulo con estado mutable (un `let cache = …` a nivel de archivo): en un servidor se comparte entre solicitudes y entre tenants. Lo que vive por proceso (el pool de la base, el logger) se crea una vez en `shared/` y se inyecta.
- El contexto de la solicitud (usuario, tenant, id de traza) se pasa como argumento (`ctx`), no se lee de un global.

```ts
// domains/invoices/application/issue-invoice.ts
export function makeIssueInvoice(deps: { invoices: InvoiceRepository; clock: Clock }) {
  return async function issueInvoice(
    ctx: TenantContext,
    input: IssueInvoiceInput,
  ): Promise<Result<Invoice, IssueInvoiceError>> {
    const draft = Invoice.issue({ ...input, issuedAt: deps.clock.now() });
    if (!draft.ok) return draft;
    return deps.invoices.create(ctx.scope, draft.value);
  };
}
```

## Multi-tenant

Cuando la app sirve a varias organizaciones (tenants) con la misma base, **ninguna consulta llega a la base sin pasar por una capa que exige el tenant**. Una sola consulta sin filtro es una fuga entre clientes.

1. **El tenant sale del servidor, nunca del cliente.** Se resuelve de la sesión (o del subdominio, validado contra la sesión) en el adaptador de entrada y viaja como `TenantContext`. Un `tenantId` que llega en un formulario, en la URL o en un JSON solo sirve para comprobar que coincide con la sesión.
2. **El tipo lo exige.** `shared/auth` crea dos tipos con marca (*branded*), y solo después de validar la sesión: `TenantContext` (tenant, usuario y permisos: lo reciben los casos de uso, que autorizan sobre el objeto) y `TenantScope` (solo el tenant, `ctx.scope`: lo reciben los repositorios y las consultas que se cachean, para que el usuario no entre en la clave de caché; quien las llama ya autorizó). Sin uno de ellos, no compila.
3. **La capa de datos lo exige.** Toda consulta de una tabla con tenant pasa por `withTenant(scope, tx => …)` de `shared/db`, que abre la transacción y fija el tenant para la base. El cliente de la base sin tenant no se exporta fuera de `shared/db` (lo usan solo las migraciones y las tareas de plataforma, que lo declaran).
4. **La base lo exige también** (defensa en profundidad): Row Level Security con una política por tabla que compara la columna `tenant_id` con el tenant de la transacción, y la app conectada con un rol que no es dueño de las tablas ni salta RLS. Detalle en [data.md](data.md).
5. **Todo lo derivado lleva el tenant:** claves de caché ([rendering.md](rendering.md)), nombres de archivos subidos, trabajos en cola, eventos, logs y métricas ([observability.md](observability.md)). Un trabajo en segundo plano recibe el tenant en su carga y vuelve a entrar por `withTenant`.
6. **Las claves únicas son por tenant** (`UNIQUE (tenant_id, number)`), y las claves foráneas incluyen el tenant cuando la relación no debe cruzarlo.
7. **Se prueba** con dos tenants en cada repositorio y en cada caso de uso que lee o escribe datos de tenant ([testing.md](testing.md)).

Si el proyecto no es multi-tenant, el mismo patrón vale para el dueño de los datos (el usuario): la autorización por objeto no se delega en la UI.

## Errores

- **Errores esperados como valores**, errores inesperados como excepciones. Un caso de uso devuelve `Result<T, E>` con `E` como unión discriminada de errores de dominio (`{ type: 'invoice-already-issued' }`); una caída de la base o un bug lanza y lo atrapa el borde. Una consulta sin errores de negocio devuelve el valor directo (`Invoice[]`, o `Invoice | null` si puede no existir): `Result` es para lo que puede rechazarse.
- `Result` vive en `shared/kernel`: `{ ok: true; value: T } | { ok: false; error: E }`, con `ok()` y `err()`. Sin librerías de mónadas salvo que el proyecto ya use una.
- El adaptador de entrada traduce cada error de dominio a lo que entiende la UI (un mensaje, un estado del formulario, un código HTTP) con un `switch` exhaustivo (`satisfies never` en el `default`). Una excepción nunca llega al cliente con su mensaje ni su pila.
- `catch (e)` recibe `unknown`: se estrecha antes de usarlo. Nunca un `catch` vacío ni un `catch` que solo hace `console.log`.

## Validación

- **Parsea en el borde, confía adentro.** Todo lo que entra (formularios, parámetros de URL, cuerpos de route handlers, webhooks, variables de entorno, respuestas de terceros) se parsea con un esquema (Zod o la librería del proyecto) en el adaptador de entrada o en `infrastructure`. Adentro solo circulan tipos ya validados.
- El esquema de entrada no es el modelo de dominio: el caso de uso recibe un `IssueInvoiceInput` y el dominio aplica sus invariantes (que el total no sea negativo, que la factura no esté emitida).
- Nunca `as` para convencer al compilador de que un dato externo tiene una forma: eso es un esquema que falta. Las filas de la propia base no son dato externo: las tipa el query builder (o el genérico de la consulta), y el mapper puede marcar con `as` un id que la base ya garantiza (`row.id as InvoiceId`).

## TypeScript

- `strict: true`, `noUncheckedIndexedAccess: true` y `noImplicitOverride: true` como mínimo, o lo que fije el proyecto.
- Nada de `any`: `unknown` y estrechar. `// @ts-expect-error` solo con el motivo en la misma línea; nunca `@ts-ignore`.
- Ids con marca (`type InvoiceId = Brand<string, 'InvoiceId'>`) para que un `TenantId` no pase por un `UserId`.
- Uniones discriminadas y `switch` exhaustivo antes que jerarquías de clases. Modelos como tipos y funciones puras; clases solo donde encapsulan un invariante.
- Dinero en enteros (centavos) o en un tipo decimal, nunca `number` con decimales. Fechas en UTC en la base y en el dominio; la zona horaria se aplica al mostrar.

## Repositorios

- Una interfaz por agregado en `application/ports.ts`; su implementación en `infrastructure/`. Son la única puerta a los datos de ese agregado.
- Nombres por lo que respalda la implementación: `PgInvoiceRepository`, `InMemoryInvoiceRepository`. **Nunca el sufijo `Impl`.** Los dobles de test: `FakeInvoiceRepository`.
- Métodos con intención de negocio (`findIssuedBetween`, `markPaid`), no un `query(sql)` genérico.

## Comentarios

Por defecto, ninguno: los nombres explican el qué. Comenta solo el porqué, una decisión o una advertencia. TSDoc en la API pública de un dominio o paquete que otros consumen.

## Principios y patrones de diseño

Aplica un patrón cuando resuelve un problema presente. Agregar estructura "por si acaso" va contra KISS y YAGNI. En el code review, nombra el patrón que usaste y por qué.

### Principios generales

| Principio | En este stack |
| --- | --- |
| **KISS** | La solución más simple que cumple. Una función y un `switch` sobre una unión discriminada suelen bastar antes que una jerarquía de clases. |
| **YAGNI** | Nada de abstracciones, parámetros, paquetes ni microservicios para necesidades futuras supuestas. |
| **DRY** | Una sola fuente para cada conocimiento (reglas de negocio, esquemas, tokens, versiones). Para código, la regla de tres: duplica una vez, abstrae a la tercera. |
| **Separación de responsabilidades** | Cada capa y cada módulo con un propósito; la ruta compone, el caso de uso decide, el repositorio persiste. |
| **Ley de Deméter** | Un módulo habla con sus colaboradores directos (`a.b.c.doIt()` es una señal). |
| **Composición sobre herencia** | Funciones y objetos que se combinan, no jerarquías de clases. |

### SOLID

| Principio | Aplicación |
| --- | --- |
| **S** Responsabilidad única | Un caso de uso = una acción. Un mapper = una transformación. Un componente = una pieza de UI. |
| **O** Abierto/cerrado | Comportamiento nuevo con implementaciones nuevas de un puerto, sin modificar las existentes. |
| **L** Sustitución de Liskov | Los fakes cumplen el mismo contrato que la implementación real, incluido el aislamiento por tenant. |
| **I** Segregación de interfaces | Puertos pequeños y por dominio, sin un "DatabaseService" que lo hace todo. |
| **D** Inversión de dependencias | `application` define los puertos, `infrastructure` los implementa y `server.ts` los une. |

### GRASP

| Patrón | Dónde aparece |
| --- | --- |
| **Experto en información** | La lógica va donde están los datos (calcular el total es una función del modelo `Invoice`). |
| **Creador** | `server.ts` crea los casos de uso con sus dependencias. Nadie hace `new PgInvoiceRepository()` fuera de la composición y de los tests de integración. |
| **Controlador** | El adaptador de entrada (acción de servidor, route handler) recibe la solicitud y la delega en un caso de uso. |
| **Bajo acoplamiento / Alta cohesión** | Dominios aislados con API pública; capas con dependencias en una sola dirección. |
| **Polimorfismo** | Uniones discriminadas con `switch` exhaustivo, o puertos con varias implementaciones. |
| **Fabricación pura** | Repositorios, mappers y casos de uso no son conceptos de negocio: existen para mantener cohesión y bajo acoplamiento. |
| **Indirección** | Los puertos desacoplan los casos de uso de la base y de los terceros. |
| **Variaciones protegidas** | Puertos en los bordes inestables: proveedores de pago, correo, almacenamiento, el propio framework. |

### GoF y patrones de arquitectura

| Patrón | Dónde aparece | Úsalo cuando… |
| --- | --- | --- |
| **Repository** (Fowler) | `infrastructure/` | Siempre: es la puerta a los datos |
| **Unit of Work** | Puerto `UnitOfWork` implementado con un solo `withTenant(scope, tx => …)` ([data.md](data.md)) | Varias escrituras deben confirmarse o descartarse juntas |
| **Adapter** | Mappers, clientes de terceros, adaptadores de entrada | Un formato externo no encaja con el modelo de dominio |
| **Facade** | Cliente de un proveedor con una API simple para el dominio | Hay que ocultar complejidad detrás de una API simple |
| **Factory** | `makeX(deps)`; constructores de modelos que validan invariantes | La creación tiene lógica o dependencias |
| **Strategy** | Políticas intercambiables: cálculo de impuestos, proveedores de pago | Hay variantes de un algoritmo elegidas en runtime |
| **Decorator** | Repositorio con caché que envuelve a otro; envoltorio que mide o traza | Hay que sumar comportamiento sin tocar el original |
| **Chain of Responsibility** | Proxy o middleware de la variante; validaciones encadenadas | Una solicitud pasa por pasos independientes |
| **Observer / eventos de dominio** | Eventos que un dominio publica y otro consume ([observability.md](observability.md)) | Un dominio reacciona a otro sin conocerlo |
| **Outbox transaccional** | Tabla de eventos escrita en la misma transacción que el cambio | Un evento debe salir si y solo si el cambio se confirmó |
| **Composite** | Árbol de componentes | La UI compone piezas pequeñas |
| **Singleton** | Solo para recursos de proceso (pool, logger), creados en `shared/` e inyectados | Nunca con estado de solicitud o de tenant |
