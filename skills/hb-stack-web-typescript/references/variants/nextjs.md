# Variante: Next.js (App Router)

Verificado contra la documentación oficial de Next.js 16 (16.5, diciembre de 2026). **Los hechos técnicos de la versión instalada mandan:** Next.js trae su documentación en `node_modules/next/dist/docs/` (desde la 16.2); léela antes de usar una API que aquí no esté o que el proyecto tenga en otra versión.

## Stack

| Área | Elección |
| --- | --- |
| Framework | Next.js 16 con App Router y Cache Components (`cacheComponents: true`) |
| UI | React 19: Server Components por defecto, Client Components como hojas |
| Lenguaje y runtime | TypeScript en modo estricto sobre Node.js LTS (Next.js 16 pide Node.js 20.9 o superior) |
| Gestor de paquetes | pnpm, con el lockfile versionado |
| Mutaciones | Server Actions con `useActionState`; route handlers solo para clientes externos y webhooks |
| Validación | Zod (o la librería de esquemas del proyecto) |
| Datos | PostgreSQL con el acceso de [data.md](../data.md) |
| Estilos | Tokens en propiedades CSS con Tailwind CSS o CSS Modules ([ui.md](../ui.md)) |
| Tests | Vitest y Testing Library; Playwright con axe para e2e y accesibilidad; PostgreSQL real en contenedor para integración ([testing.md](../testing.md)) |
| Lint | ESLint con `eslint-config-next` (`core-web-vitals` y `typescript`) o Biome; `tsc --noEmit` |
| Observabilidad | `instrumentation.ts` con OpenTelemetry y logs JSON ([observability.md](../observability.md)) |
| Despliegue | `output: 'standalone'` en una imagen de contenedor ([deployment.md](../deployment.md)) |

## Estructura

```
src/
├── app/
│   ├── layout.tsx                 layout raíz: <html lang>, fuentes, proveedores mínimos
│   ├── global-error.tsx           error del layout raíz (Client Component, con <html> y <body>)
│   ├── not-found.tsx
│   ├── (public)/                  páginas públicas: prerenderizables
│   ├── (app)/                     área autenticada
│   │   ├── layout.tsx             exige sesión (redirige si falta) y arma el contexto
│   │   └── invoices/
│   │       ├── page.tsx           Server Component: compone y delega
│   │       ├── loading.tsx        esqueleto del mismo tamaño que el contenido
│   │       ├── error.tsx          Client Component: mensaje y reintento
│   │       └── [invoiceId]/page.tsx
│   └── api/
│       ├── health/live/route.ts   liveness
│       ├── health/ready/route.ts  readiness
│       └── webhooks/<proveedor>/route.ts
├── domains/<dominio>/             architecture.md
├── shared/
├── instrumentation.ts             register() y onRequestError()
└── proxy.ts                       enrutado, redirecciones, cabeceras y nonce de CSP
```

- **`app/` solo compone:** una `page.tsx` lee los parámetros, obtiene el contexto, llama a los casos de uso del dominio y pasa el resultado a componentes del dominio. Nada de SQL, reglas de negocio ni `fetch` a la propia API en `app/`.
- Los grupos de rutas `(public)` y `(app)` separan lo prerenderizable de lo que depende de la sesión.
- `server.ts` de cada dominio empieza con `import 'server-only'`.

## Configuración

```ts
// next.config.ts
import type { NextConfig } from 'next';

const nextConfig: NextConfig = {
  output: 'standalone',
  cacheComponents: true,
  partialPrefetching: true,                  // va junto a cacheComponents; sin ella, Next.js avisa
  typedRoutes: true,
  deploymentId: process.env.DEPLOYMENT_ID,   // el mismo en todas las réplicas de un despliegue
  images: {
    remotePatterns: [new URL('https://images.example.com/**')],
    qualities: [75],
  },
};

export default nextConfig;
```

- **Turbopack** es el bundler por defecto de `next dev` y `next build`; `--webpack` vuelve a webpack solo si una dependencia lo exige, y se anota en `AGENTS.md`.
- **`next lint` ya no existe y `next build` no corre el linter:** el DoD invoca ESLint (o Biome) por su CLI. `next build` sí comprueba tipos.
- **Tipos de rutas antes de `tsc`:** el DoD corre `next typegen && tsc --noEmit`. Sin `next typegen`, en un checkout limpio `tsc` pasa sin validar las rutas (un `redirect('/login')` a una ruta que no existe) y falla recién después del build.
- **`next build` puede reescribir `tsconfig.json`** (agrega las rutas de `.next/…/types` y opciones que necesita): ese cambio se revisa y se commitea una vez, no se revierte en cada build.
- **React Compiler** (`reactCompiler: true`, con `babel-plugin-react-compiler`): solo si el proyecto lo activa. Con él, no agregues `useMemo` ni `useCallback` a mano salvo que una medición lo pida.
- **Nada experimental:** las opciones bajo `experimental` (por ejemplo `authInterrupts` para `forbidden()`, `taint`, `sri`) no se activan sin una decisión en `## Modernización`.

## Páginas y datos

```tsx
// app/(app)/invoices/page.tsx
import { Suspense } from 'react';
import { requireTenantContext } from '@/shared/auth/server';
import { InvoiceList, InvoiceListSkeleton } from '@/domains/invoices/ui/invoice-list';
import { parseInvoiceFilters } from '@/domains/invoices/ui/invoice-filters';

export default async function InvoicesPage({ searchParams }: PageProps<'/invoices'>) {
  const ctx = await requireTenantContext({ permission: 'invoices:read' });
  const filters = parseInvoiceFilters(await searchParams);   // esquema: la URL es entrada externa
  return (
    <Suspense fallback={<InvoiceListSkeleton />}>
      <InvoiceList scope={ctx.scope} filters={filters} />
    </Suspense>
  );
}
```

- `params`, `searchParams`, `cookies()`, `headers()` y `draftMode()` son asíncronos: siempre con `await`.
- Los tipos globales `PageProps<'/ruta'>`, `LayoutProps<'/ruta'>` y `RouteContext<'/ruta'>` los genera `next dev`, `next build` o `next typegen`; con `typedRoutes`, un `href` que no existe no compila.
- **Autorización en cada página y cada acción**, no solo en el layout: un layout no se vuelve a ejecutar en cada navegación y no protege una acción de servidor.
- `loading.tsx` y `Suspense` para lo lento; `error.tsx` por segmento para que un fallo no tumbe la página entera; `notFound()` cuando el recurso no existe **o pertenece a otro tenant** (no se revela que existe).

## Caché con Cache Components

```ts
// domains/invoices/ui/invoice-reads.ts
import 'server-only';
import { cacheLife, cacheTag } from 'next/cache';
import { listInvoiceSummaries } from '../server';
import { invoicesTag } from './invoice-tags';

export async function getInvoiceSummaries(scope: TenantScope, filters: InvoiceFilters) {
  'use cache';
  cacheTag(invoicesTag(scope.tenantId));
  cacheLife('minutes');
  return listInvoiceSummaries(scope, filters);
}
```

- **`'use cache'`** (archivo, componente o función `async`): los argumentos forman parte de la clave. Por eso las consultas que se cachean (como `listInvoiceSummaries` de `server.ts`) reciben el `TenantScope`, no el `TenantContext`. Por eso el tenant entra como argumento y la autorización se hace **antes**, fuera de la función cacheada. Dentro no se puede leer `cookies()`, `headers()` ni `searchParams`.
- **`cacheLife`** con perfiles (`'seconds'`, `'minutes'`, `'hours'`, `'days'`, `'weeks'`, `'max'`) o uno propio definido en la configuración. **`cacheTag`** con las etiquetas de [rendering.md](../rendering.md).
- **`'use cache: private'`** para resultados de un usuario que pueden leer cookies: no se comparte entre usuarios. **`'use cache: remote'`** para entradas en el almacén compartido configurado.
- **Invalidación:**
  - En una acción de servidor, **`updateTag(tag)`**: la respuesta ya trae el dato nuevo (quien escribe ve lo que escribió).
  - En un route handler o un webhook, **`revalidateTag(tag, 'max')`**: marca la entrada como vieja y la regenera en segundo plano. La forma de un solo argumento está deprecada.
  - **`refresh()`** en una acción vuelve a renderizar lo dinámico sin tocar la caché.
  - `revalidatePath` solo cuando no hay etiqueta que alcance: invalida más de lo necesario.
- **Lo dinámico sin caché** (lo que depende de la sesión o de la hora) va dentro de un `Suspense`; `connection()` de `next/server` marca que una parte debe esperar a la solicitud.
- Con Cache Components, las opciones de segmento `dynamic`, `revalidate`, `fetchCache` y `dynamicParams` **ya no existen**: no las agregues; se expresan con `'use cache'`, `cacheLife` y `Suspense`.

## Mutaciones: Server Actions

```ts
// domains/invoices/ui/issue-invoice-action.ts
'use server';

import { updateTag } from 'next/cache';
import * as z from 'zod';
import { requireTenantContext } from '@/shared/auth/server';
import { issueInvoice } from '../server';
import { issueInvoiceSchema } from './issue-invoice-schema';
import { invoicesTag } from './invoice-tags';

export type IssueInvoiceState =
  | { status: 'idle' }
  | { status: 'invalid'; fieldErrors: Partial<Record<string, string[]>> }
  | { status: 'rejected'; reason: 'already-issued' | 'customer-blocked' }
  | { status: 'issued'; invoiceId: string };

export async function issueInvoiceAction(
  _prev: IssueInvoiceState,
  formData: FormData,
): Promise<IssueInvoiceState> {
  // Una acción es un endpoint público: autentica y autoriza aquí, aunque la página ya lo hizo.
  const ctx = await requireTenantContext({ permission: 'invoices:issue' });
  const parsed = issueInvoiceSchema.safeParse(Object.fromEntries(formData));
  if (!parsed.success) return { status: 'invalid', fieldErrors: z.flattenError(parsed.error).fieldErrors };

  const tag = invoicesTag(ctx.scope.tenantId);
  const result = await issueInvoice(ctx, parsed.data).catch((error: unknown) => {
    updateTag(tag);   // resultado incierto: pudo haberse aplicado
    throw error;
  });
  if (!result.ok) {
    switch (result.error.type) {
      case 'invoice-already-issued': return { status: 'rejected', reason: 'already-issued' };
      case 'customer-blocked': return { status: 'rejected', reason: 'customer-blocked' };
      default: return result.error satisfies never;
    }
  }
  updateTag(tag);
  return { status: 'issued', invoiceId: result.value.id };
}
```

- **Cada acción exportada es invocable por POST directo**, con cualquier argumento: valida con un esquema, autentica, autoriza por objeto y por tenant dentro de la acción. Next.js compara `Origin` con `Host` contra CSRF; `allowedOrigins` (si hay un proxy que cambia el host) y `bodySizeLimit` (1 MB por defecto) siguen bajo `experimental.serverActions`: como toda opción experimental, se activan solo con una decisión en `## Modernización`.
- El estado que devuelve es un **tipo de vista**, no un error de dominio ni una excepción: el formulario lo pinta con `useActionState`, y `useFormStatus` (de `react-dom`) da el envío en curso a un botón hijo. `useOptimistic` para mostrar el cambio antes de la respuesta.
- Los mensajes que ve el usuario los resuelve la UI a partir de `reason`, no la acción.
- **Estado del cliente al navegar:** con Cache Components, Next.js oculta la ruta anterior con `<Activity>` en vez de desmontarla: el estado del cliente (un formulario a medio llenar, una confirmación abierta, el mensaje de `useActionState`) sigue ahí al volver, y los efectos se limpian al ocultarse y se vuelven a crear al mostrarse. Decide qué estado debe reiniciarse al volver, o cuando cambia el dato que lo originó (por ejemplo con una `key` que depende de ese dato), y pruébalo.
- Navegar después de mutar: `redirect()` dentro de la acción (después de invalidar), o la UI reacciona al estado `issued`.
- **`after()`** de `next/server` para trabajo que no debe demorar la respuesta (registrar una métrica, avisar a un servicio). Lo que **debe** ocurrir (un correo de factura, un evento para otro dominio) va al outbox en la misma transacción ([data.md](../data.md)), no a `after()`.

## Route handlers

- Para clientes externos, webhooks y salud. Cada uno valida el cuerpo con un esquema, autentica (sesión, token o la firma del webhook verificada con comparación de tiempo constante) y responde con un código y un cuerpo que no filtran detalles internos.
- Un webhook es idempotente: guarda el id del evento con una clave única y responde 200 si ya lo procesó ([data.md](../data.md)).
- `Cache-Control: private, no-store` en toda respuesta que dependa de la sesión o del tenant.

## Proxy

`proxy.ts` (antes `middleware.ts`, renombrado en la 16; exporta `proxy` y corre en Node.js) solo **enruta, redirige y pone cabeceras**: el nonce de la CSP, una redirección optimista al login si falta la cookie. No es una barrera de seguridad: la autorización real vuelve a hacerse en la página, la acción o el route handler, junto a los datos.

## Seguridad propia de Next.js

- **Variables de entorno:** las `NEXT_PUBLIC_*` se incrustan en el bundle del navegador durante el build. Nunca un secreto con ese prefijo. Las demás se leen solo en el servidor, desde `shared/config`, validadas con un esquema.
- **La validación no va al importar el módulo:** `next build` importa las páginas para recolectar sus datos, sin las variables de producción, y un `parse(process.env)` a nivel de archivo rompe el build. `shared/config` expone `getEnv()`, que valida en la primera llamada y guarda el resultado; lo que depende de ella (el pool de la base) también se crea en la primera llamada. Para que el servidor no arranque con una configuración inválida, `register()` de `instrumentation.ts` llama a `getEnv()` (con `if (process.env.NEXT_RUNTIME === 'nodejs')` y un `import()` dinámico).
- **`server-only`** en todo módulo con secretos, acceso a datos o composición de casos de uso.
- **CSP:** con nonce (generado en `proxy.ts`), la página se renderiza en cada solicitud: sin prerender ni caché estática, y la documentación la marca incompatible con el prerender parcial. Úsala en el área autenticada, que ya es dinámica. En las páginas públicas prerenderizadas, una CSP sin nonce que fije al menos `default-src 'self'`, `object-src 'none'`, `base-uri 'self'` y `frame-ancestors 'none'`, con la política de scripts que permita la guía oficial vigente (la alternativa con hashes, `experimental.sri`, sigue siendo experimental). El resto de cabeceras, en `headers()` de `next.config.ts` ([security.md](../security.md)).
- `dangerouslySetInnerHTML` solo con HTML saneado en el servidor y con un comentario del porqué.

## Imágenes y fuentes

- `next/image` con `width` y `height` (o `fill` con un contenedor de tamaño fijo) y `sizes` cuando el ancho depende del viewport.
- La imagen LCP lleva **`preload`** (`priority` está deprecado desde la 16) y nunca carga diferida.
- Orígenes remotos en `images.remotePatterns` (no `images.domains`, deprecado) y calidades permitidas en `images.qualities`.
- Fuentes con `next/font` (`next/font/google` o `next/font/local`): se sirven desde el propio sitio, sin peticiones del navegador a terceros, y evitan el salto de layout.

## Varias réplicas y despliegue

Lo general está en [rendering.md](../rendering.md) y [deployment.md](../deployment.md). Lo propio de Next.js:

- **`cacheHandlers`** (nivel superior de la configuración) apunta `'use cache'` (`default`) y `'use cache: remote'` (`remote`) a un almacén compartido; con varias instancias, el handler coordina las etiquetas entre ellas. Si el proyecto usa además la caché de ISR o de `fetch`, `cacheHandler` (singular) con `cacheMaxMemorySize: 0`.
- **`NEXT_SERVER_ACTIONS_ENCRYPTION_KEY`** igual en todas las réplicas (y entre versiones que conviven), y **`deploymentId`** por despliegue para que un cliente con la versión vieja haga una navegación completa en vez de llamar a acciones que ya no existen.
- **`generateBuildId`** si se compila una vez por entorno.
- **`output: 'standalone'`** no copia `public/` ni `.next/static`: el Dockerfile los copia ([deployment.md](../deployment.md)).
- Detrás de nginx, la cabecera `X-Accel-Buffering: no` para que el streaming no quede en el buffer.
- Al recibir `SIGTERM`, `next start` deja terminar las solicitudes en curso y los `after()` pendientes: el orquestador le da ese margen.

## Observabilidad

- `instrumentation.ts`: `register()` inicia OpenTelemetry (`@vercel/otel` con `registerOTel`, o el SDK de Node en `instrumentation.node.ts`) y `onRequestError(error, request, context)` reporta los errores del servidor con la ruta y el tipo de render.
- `instrumentation-client.ts` para iniciar el monitoreo del navegador; `useReportWebVitals` (de `next/web-vitals`, en un Client Component) para mandar las Core Web Vitals reales ([observability.md](../observability.md)).

## Tests propios de Next.js

- Vitest no soporta los Server Components `async`: la lógica que llaman (casos de uso, mappers, esquemas) se prueba en unitarios, y la página, en un e2e con Playwright.
- Las acciones de servidor se prueban como funciones: `vi.mock` de `@/shared/auth/server` (la sesión) y del `server.ts` del dominio (para darle el caso de uso armado con fakes), un `FormData` y `vi.mock('next/cache')` y `vi.mock('next/navigation')` para `updateTag`, `refresh` y `redirect`. Cubren sin sesión, sin el permiso que pide la acción, la entrada inválida y cada error de dominio, no solo el camino feliz.
- El e2e corre contra `next build && next start`, no contra `next dev`.

## Herramientas para agentes

- La documentación incluida en `node_modules/next/dist/docs/` es la referencia de la versión instalada.
- `next-devtools-mcp` (servidor MCP oficial) expone los errores, las rutas y los logs de `next dev` al agente, si el proyecto lo usa.
- `next upgrade` para subir de versión con los codemods oficiales (`@next/codemod`), siempre por decisión de `## Modernización`.
- `next analyze` (o `next build --analyze`) para ver el peso de cada ruta: `next build` ya no imprime el "First Load JS" ([performance.md](../performance.md)).
