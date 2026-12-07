# Proyectos con otro stack: Pages Router, JavaScript sin tipos, CSS suelto, otros gestores de estado

El perfil describe el objetivo para código nuevo. Muchos proyectos en producción usan otra cosa, y funcionan. Aquí va cómo aplicar las mismas reglas de calidad sin cambiar de stack, y cómo migrar cuando el usuario lo decide.

## Regla general

- `AGENTS.md` (`## Stack`, `## Arquitectura`) dice qué hay; `## Modernización` dice qué se cambia y hasta dónde. Todo lo demás se mantiene.
- Código nuevo dentro de un dominio existente: en el estilo de ese dominio. Un dominio o una ruta nueva: en el estilo del proyecto, salvo que `## Modernización` diga otra cosa para lo nuevo.
- Las reglas que no dependen del stack siguen valiendo: capas y límites entre dominios, el tenant que exige la capa de datos, validación en el borde, autorización en el servidor, migraciones compatibles hacia atrás, tests de la lógica nueva, nada de secretos en el cliente, dependencias estables con el lockfile versionado.
- Sugerir una migración: una línea al final del entregable, solo si la oportunidad es clara ("esta página nueva podría ir en el App Router si se decide en Modernización"). Nunca un plan ni código migrado sin pedirlo.

## Pages Router

| Perfil (App Router) | En el proyecto (Pages Router) | Qué cuidar |
| --- | --- | --- |
| Server Component que llama a un caso de uso | `getServerSideProps` | Llama al caso de uso de `server.ts`, no a un route handler propio por HTTP. Devuelve solo lo que la página pinta: todo lo que retorna viaja serializado al navegador. Autentica y resuelve el tenant ahí |
| Contenido cacheado e invalidado por etiqueta | `getStaticProps` con `revalidate` (ISR) y `res.revalidate(ruta)` en un API route | Nunca datos de un tenant o de un usuario en una página estática. La invalidación bajo demanda debe llegar a todas las réplicas ([rendering.md](rendering.md)) |
| `generateStaticParams` | `getStaticPaths` con `fallback` | `fallback: 'blocking'` o `true` para lo que no se generó en el build; nunca rutas que dependen del tenant |
| Acción de servidor o route handler | API route en `pages/api/` | Mismo contrato que un adaptador de entrada: valida con un esquema, autentica, autoriza por objeto, delega en un caso de uso y responde con un error que no filtra detalles. Comprueba el método HTTP y el `Origin` en las que cambian estado |
| `layout.tsx` y `error.tsx` | `_app.tsx`, `_document.tsx` y `pages/_error.tsx` / `404.tsx` | El layout común en `_app`; nada de lógica de datos en `_document` |
| `next/navigation` | `next/router` (`useRouter`) | No mezcles los dos en la misma página. Estado de filtros y paginación en la query de la URL |
| Proxy o middleware | `middleware.ts` | Solo enruta, redirige y pone cabeceras: la autorización real vuelve a hacerse en el servidor de cada página y API route |

- **Conviven:** el App Router y el Pages Router funcionan en el mismo proyecto. Una ruta vive en uno de los dos, nunca en ambos.
- **Migración decidida:** por rutas, empezando por las hojas (páginas sin dependientes), con su test e2e antes y después. Los casos de uso de `server.ts` sirven a las dos sin cambios: por eso la lógica nunca vive en `getServerSideProps`.

## JavaScript sin tipos

- Código nuevo de un proyecto en JavaScript: en JavaScript, con tipos en **JSDoc** y `// @ts-check` al inicio del archivo, o `checkJs` en el `jsconfig.json`/`tsconfig.json` si el proyecto ya lo activa. Así el editor y `tsc --noEmit` detectan errores sin cambiar de lenguaje.
- Los esquemas de validación (Zod o el del proyecto) dan los tipos de lo que entra: `/** @typedef {import('zod').infer<typeof schema>} Input */`.
- **Migración decidida:** `allowJs: true` y archivos `.ts` nuevos conviviendo con los `.js`; se convierte un archivo cuando se toca, con `strict` activo para los archivos nuevos. Nunca un renombrado masivo de `.js` a `.ts` con `any` para que compile.
- Sin tipos, los tests cubren lo que el compilador no ve: formas de los datos que entran y salen de cada capa.

## CSS suelto

| Perfil | En el proyecto | Qué cuidar |
| --- | --- | --- |
| Tokens del design system como propiedades CSS ([ui.md](ui.md)) | CSS global, Sass con variables, colores y tamaños escritos en cada regla | Lo nuevo usa variables (`var(--color-…)` o las de Sass del proyecto); ningún color ni tamaño literal nuevo. Si no hay variables, créalas para lo que tocas, en el archivo de variables del proyecto |
| Estilos con alcance (CSS Modules o utilidades) | Clases globales con nombres genéricos | Prefijo o BEM propio de la feature para no pisar otras pantallas; nada de `!important` nuevo |
| CSS que funciona en Server Components | CSS-in-JS con runtime (styled-components, Emotion) | Esas librerías necesitan componentes de cliente y su configuración para el render en servidor. Mantén lo que hay en las rutas existentes; una ruta nueva sigue el estilo del proyecto salvo que `## Modernización` diga otra cosa |

- Accesibilidad y modo oscuro siguen valiendo: contraste, foco visible y tamaño de objetivo ([ui.md](ui.md)), aunque los valores vivan en Sass o en CSS global.

## Otros gestores de estado

El perfil pide: datos del servidor en el servidor (o en la caché del framework), estado de la URL en la URL, estado de UI local en el componente. Lo demás se adapta:

| En el proyecto | Qué cuidar |
| --- | --- |
| **Redux / Redux Toolkit** | Sin datos del servidor duplicados en el store si ya hay otra caché (RTK Query sí es una caché de servidor: úsala como tal). Un store **por solicitud** en el servidor, nunca uno global de módulo: se compartiría entre usuarios y tenants. Reducers puros con tests |
| **Zustand, Jotai, MobX** | Igual: un store creado por solicitud o solo en el cliente, nunca un singleton de módulo con datos de un usuario en el servidor. Sin lógica de negocio en el store: llama a casos de uso |
| **Context de React como store global** | Separar los contextos por frecuencia de cambio para no repintar el árbol entero. Nada de datos del servidor que ya puede leer un Server Component |
| **SWR, TanStack Query** | Son la caché del cliente: claves que incluyen el tenant y el usuario, invalidación tras cada mutación (también con resultado incierto) y limpieza total al cerrar sesión ([rendering.md](rendering.md)) |

## Otros ORM y acceso a datos

- Prisma, TypeORM, Sequelize, Knex o SQL a mano: el repositorio de `infrastructure` sigue siendo la única puerta, el tenant se exige igual (`withTenant`) y las migraciones siguen las reglas de [data.md](data.md) con la herramienta del proyecto.
- Si el ORM no permite fijar una variable de sesión por transacción para RLS, el filtro por tenant vive en el repositorio con un test de aislamiento por método, y se anota en `## Arquitectura`.

## Cuando el usuario decide modernizar

1. Queda escrito en `## Modernización` con alcance ("las rutas nuevas van en el App Router", "el dominio X pasa a TypeScript", "al tocar un archivo") y fecha.
2. Por partes y conviviendo: una ruta, un dominio, un archivo. Cada parte con sus tests y el DoD en verde.
3. Sin mezclar en el mismo archivo lo viejo y lo nuevo, y sin tocar lo que la decisión no cubre.
4. Los pasos concretos de una migración de versión (codemods, APIs que cambian) salen de la guía oficial de actualización del framework, verificada en su documentación vigente; este perfil pone el orden y los límites.
