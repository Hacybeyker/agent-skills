---
name: hb-stack-web-typescript
description: 'Perfil de stack para apps web en TypeScript, organizadas por dominios con capas y límites comprobables, incluido multi-tenant: render y caché (servidor, cliente, varias réplicas), PostgreSQL (migraciones compatibles hacia atrás, operaciones atómicas bajo concurrencia), UI con tokens y WCAG 2.2 AA, Core Web Vitals, testing (aislamiento entre tenants y concurrencia), seguridad (OWASP ASVS y Top 10), contenedores con despliegue sin corte y observabilidad. Variante: nextjs (App Router, Cache Components, Server Actions). Úsala al implementar, revisar o diseñar código de una app web TypeScript o Next.js: páginas, componentes, acciones de servidor, route handlers, casos de uso, repositorios, migraciones, caché, tests, seguridad o despliegue. Respeta el stack que el proyecto ya tiene (también Pages Router, JavaScript sin tipos, CSS suelto, Redux u otros gestores de estado) y solo moderniza lo que el usuario decidió.'
license: MIT
metadata:
  author: hacybeyker
  version: "1.1.0"
  category: stack
---

# hb-stack-web-typescript

Cómo se construye una app web en TypeScript. Se basa en la documentación oficial de Next.js y React, la de PostgreSQL, WCAG 2.2, las Core Web Vitals, OWASP ASVS 5.0.0 y el Top 10:2025, y OpenTelemetry.

Es el **objetivo** para código nuevo en proyectos que ya siguen este stack. En un proyecto con otro stack (Pages Router, JavaScript sin tipos, CSS suelto, Redux, otro ORM), lo que manda es `AGENTS.md`: se trabaja con lo que hay, con las equivalencias de [legacy.md](references/legacy.md), y se moderniza **solo lo decidido en `## Modernización`**.

## 1. Antes de escribir código

1. Lee `AGENTS.md`. **Lo que diga el proyecto prevalece** sobre este perfil: stack, arquitectura, excepciones y comandos del DoD. Si `## Stack` describe algo distinto a este perfil, ese es el stack con el que trabajas; no lo trates como un desvío.
2. Elige la variante: la que indique `AGENTS.md` (`Variante: nextjs`). Si no lo indica, es `nextjs` cuando `package.json` depende de `next`. Una web sin Next.js (React con otro framework, Angular, Vue) no tiene variante todavía y `hb-setup` le escribe `Perfil: ninguno`; si aun así `AGENTS.md` declara este perfil sin `Variante`, usa solo su núcleo (secciones 2 a 4 y las referencias que no son de variante).
3. Lee **solo** las referencias que la tarea necesita (tabla de la sección 5).
4. Si el código existente del dominio sigue otro patrón (otra forma de validar, otro manejo de errores, un store global), mantén la coherencia dentro de ese dominio: no mezcles dos estilos en el mismo archivo ni en el mismo dominio.
5. **No migres ni propongas migrar** salvo que el usuario lo pida o `## Modernización` de `AGENTS.md` lo haya decidido para ese alcance. Si ves una oportunidad clara, una línea al final del entregable, sin plan ni código. Una migración decidida se hace por partes (una ruta, un dominio), con sus tests, y conviviendo con lo viejo mientras dure.

### Precedencia frente a otras fuentes

| Tipo de conocimiento | Orden |
| --- | --- |
| **Decisiones:** arquitectura, convenciones, estrategia de testing, política de dependencias | `AGENTS.md` > este perfil > skills externas |
| **Hechos técnicos actuales:** APIs, opciones de configuración, versiones, pasos de migración | La documentación oficial de la versión instalada (en Next.js, la que trae el paquete en `node_modules/next/dist/docs/`), siempre que no contradiga una decisión |

Si la documentación de la versión instalada muestra que un dato técnico de este perfil quedó viejo, sigue la documentación y avisa para actualizar el perfil.

## 2. Arquitectura

**Monolito modular organizado por dominios**, con capas dentro de cada dominio y límites que comprueba el linter, para proyectos que la siguen o que la adoptaron en `## Modernización`. Para los demás, la estructura es la que describe `## Arquitectura` de `AGENTS.md`.

```
src/
├── app/                   rutas del framework: solo componen y delegan
├── domains/<dominio>/
│   ├── domain/            modelos, reglas e invariantes, errores (TypeScript puro)
│   ├── application/       casos de uso y puertos (interfaces de repositorio, reloj, terceros)
│   ├── infrastructure/    repositorios PostgreSQL, clientes de terceros, mappers
│   ├── ui/                componentes y adaptadores de entrada (acciones de servidor, route handlers)
│   ├── server.ts          composición: arma los casos de uso (solo servidor)
│   └── index.ts           API pública del dominio
└── shared/                solo lo que usan 2 o más dominios: design-system, db, auth, observability, config, kernel
```

- **Regla de dependencia:** `ui → application → domain ← infrastructure`. El dominio es TypeScript puro: no conoce el framework, la base de datos ni `fetch`.
- **La capa `application` siempre existe**, en proyectos chicos y grandes: la UI solo habla con casos de uso, nunca con repositorios ni con la base.
- **Un dominio no importa el interior de otro:** solo su `index.ts` o su `server.ts`.
- **Multi-tenant:** ninguna consulta llega a la base sin pasar por `withTenant(scope, …)`, que exige el tenant validado de la sesión; RLS en PostgreSQL como segunda barrera. El tenant nunca sale del cliente.

Detalle en [architecture.md](references/architecture.md).

## 3. Contrato de entrada y salida

```ts
// Un caso de uso: recibe el contexto validado y la entrada ya parseada, devuelve un Result.
export function makeIssueInvoice(deps: { invoices: InvoiceRepository; clock: Clock }) {
  return async (ctx: TenantContext, input: IssueInvoiceInput): Promise<Result<Invoice, IssueInvoiceError>> => {
    const draft = Invoice.issue({ ...input, issuedAt: deps.clock.now() });
    return draft.ok ? deps.invoices.create(ctx.scope, draft.value) : draft;
  };
}
```

- **Servidor primero:** se renderiza en el servidor y se leen los datos llamando a casos de uso, no a la API propia por HTTP. Un componente pasa al cliente solo para la interacción, como hoja, y recibe solo lo que pinta.
- **Cada adaptador de entrada** (página, acción de servidor, route handler) hace, en este orden: autentica, comprueba el permiso general de la operación y obtiene el `TenantContext`; parsea la entrada con un esquema; llama a **un** caso de uso, que autoriza sobre el objeto (o lo hace el repositorio en la misma sentencia que escribe); invalida la caché que tocó y traduce el `Result` a lo que la UI entiende. No contiene reglas de negocio.
- **Errores esperados como valores** (`Result` con una unión discriminada de errores de dominio) y excepciones solo para lo inesperado, atrapadas en el borde. Ninguna pila ni mensaje interno llega al cliente.
- **Estado:** datos del negocio en el servidor, filtros y paginación en la URL, estado efímero en el componente.

Detalle en [rendering.md](references/rendering.md) y, con el código del framework, en [variants/nextjs.md](references/variants/nextjs.md).

## 4. Reglas que bloquean el merge

- Dependencias **solo en versiones estables** (sin `alpha`, `beta` ni `rc`, ni las etiquetas de npm `canary` o `next`), con el lockfile versionado e instalación congelada en el CI. Ninguna opción `experimental` del framework sin una decisión en `## Modernización`.
- TypeScript estricto: nada de `any`, ni `@ts-ignore`, ni `as` para dar forma a un dato externo (eso es un esquema que falta).
- El dominio no importa frameworks. Las filas y los DTO no salen de `infrastructure`: siempre se mapean a modelos de dominio.
- Un dominio no importa el interior de otro; los límites se comprueban en el lint.
- **Toda consulta de datos de tenant pasa por `withTenant`**, y el tenant sale de la sesión, nunca de la solicitud.
- **Autorización en el servidor en cada página, acción y route handler**, por objeto. Ocultar un botón no es autorizar.
- Todo lo que entra se parsea con un esquema en el borde; ninguna consulta concatena texto.
- Migraciones compatibles con la versión anterior del código ([data.md](references/data.md)); nada de leer, decidir y escribir sin una operación atómica cuando hay concurrencia.
- Nada de lógica de negocio en componentes. Nada de colores, tamaños ni tipografías fijos: tokens del design system.
- Ningún secreto en el código, en el repo ni en el bundle del cliente ([security.md](references/security.md)).
- Toda lógica nueva llega con tests que usan fakes; todo repositorio nuevo, con su test de integración y de aislamiento entre tenants ([testing.md](references/testing.md)). Si la estrategia de tests de `AGENTS.md` no tiene integración, el test se escribe igual con su propio script, no se suma al DoD por cuenta propia y se anota en "Para revisar".

## 5. Referencias

| Necesitas… | Lee |
| --- | --- |
| Dominios, capas, límites, composición, multi-tenant, errores, validación, TypeScript, principios y patrones (SOLID, GRASP, GoF, KISS, YAGNI, DRY) | [architecture.md](references/architecture.md) |
| Servidor o cliente, estado de la UI, qué se cachea, invalidación, caché compartida entre réplicas, caché HTTP y CDN | [rendering.md](references/rendering.md) |
| PostgreSQL: acceso, tenant y RLS, esquema, migraciones sin corte, operaciones atómicas, transacciones | [data.md](references/data.md) |
| Tokens del design system, temas, componentes, formularios, WCAG 2.2 AA | [ui.md](references/ui.md) |
| Core Web Vitals, presupuesto de peso, JavaScript del cliente, imágenes, CLS, servidor | [performance.md](references/performance.md) |
| Tests unitarios, de integración, de componentes y e2e; aislamiento entre tenants; concurrencia; accesibilidad | [testing.md](references/testing.md) |
| OWASP ASVS y Top 10, autorización, sesiones, CSRF, validación, cabeceras, secretos, dependencias | [security.md](references/security.md) |
| Imagen de contenedor, healthcheck, apagado ordenado, despliegue progresivo, retroceso | [deployment.md](references/deployment.md) |
| Logs, métricas, errores, eventos de dominio y de auditoría, alertas | [observability.md](references/observability.md) |
| Variante Next.js: estructura, configuración, páginas, Cache Components, Server Actions, proxy, CSP, imágenes, varias réplicas | [variants/nextjs.md](references/variants/nextjs.md) |
| Plantilla del handler de caché compartido (`cacheHandlers` sobre Redis o Valkey) | [assets/cache-handler-redis.mjs](assets/cache-handler-redis.mjs) |
| El proyecto usa Pages Router, JavaScript sin tipos, CSS suelto, Redux u otro gestor de estado u otro ORM: cómo aplicar las reglas ahí y cómo migrar solo lo decidido | [legacy.md](references/legacy.md) |

## 6. Herramientas complementarias

Si el proyecto las tiene, úsalas (con la precedencia de la sección 1):

| Tarea | Herramienta |
| --- | --- |
| APIs y opciones de la versión de Next.js instalada | `node_modules/next/dist/docs/` |
| Errores, rutas y logs de `next dev` desde el agente | El servidor MCP `next-devtools-mcp` |
| Documentación vigente de cualquier librería por versión | El MCP `context7` ([CATALOG.md](https://github.com/Hacybeyker/agent-skills/blob/main/CATALOG.md)) |
| Diagnósticos y navegación del código TypeScript | El plugin `typescript-lsp` |
| SEO, políticas y lanzamiento de la web | `hb-launch` |

## 7. Checklist de calidad

- [ ] Pasa el DoD del proyecto (por ejemplo lint, `next typegen && tsc --noEmit`, tests unitarios y de integración, build y e2e).
- [ ] Se trabajó con el stack y la arquitectura de `AGENTS.md`; ninguna migración fuera de `## Modernización`.
- [ ] Cada caso de uso, esquema, mapper y adaptador de entrada nuevo tiene sus tests con fakes; cada repositorio, su test de integración con PostgreSQL y de aislamiento entre tenants.
- [ ] Cada operación que puede correr en paralelo es atómica y tiene su test de concurrencia.
- [ ] Toda migración nueva es compatible con la versión anterior del código.
- [ ] Toda caché nueva lleva el tenant en la clave, etiquetas para invalidarla y tests de invalidación.
- [ ] Cada vista nueva cumple WCAG 2.2 AA (axe sin violaciones y revisión con teclado), funciona en los temas que tenga el proyecto y tiene sus estados de carga, vacío y error.
- [ ] El presupuesto de rendimiento sigue en verde.
- [ ] Se aplicaron los patrones que el problema pedía, sin agregar los que no (KISS, YAGNI).
- [ ] Toda dependencia nueva es estable y justificada.
- [ ] Se cumple el checklist de [security.md](references/security.md) si la tarea toca autenticación, autorización, entrada de datos, secretos o datos sensibles.
