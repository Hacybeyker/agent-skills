# Rendimiento

Se mide con usuarios reales y se protege con presupuestos en el CI. Una mejora sin medición antes y después no se da por buena.

## Core Web Vitals

| Métrica | Bueno | Qué mide |
| --- | --- | --- |
| LCP (Largest Contentful Paint) | ≤ 2.5 s | Cuándo se ve el contenido principal |
| INP (Interaction to Next Paint) | ≤ 200 ms | Cuánto tarda la página en responder a una interacción |
| CLS (Cumulative Layout Shift) | ≤ 0.1 | Cuánto se mueve el layout mientras carga |

- Se evalúan en el **percentil 75** de las visitas reales, por separado en móvil y en escritorio. Una página cumple si las tres están en "bueno".
- Métricas de apoyo para diagnosticar: TTFB (≤ 0.8 s como guía) y FCP (≤ 1.8 s). TBT es solo de laboratorio y sirve como aproximación a INP.
- **Datos de campo primero:** la app envía sus Web Vitals reales al sistema de métricas ([observability.md](observability.md)). Lighthouse y el laboratorio sirven para reproducir y para el CI, no para decidir si los usuarios están bien.

## Presupuesto

El presupuesto vive en `AGENTS.md` (o en la configuración del CI que este nombra) y un cambio que lo rompe no se integra sin una decisión escrita. Si el proyecto no tiene uno, el perfil propone este punto de partida, que se ajusta con la primera medición:

| Qué | Presupuesto inicial |
| --- | --- |
| Core Web Vitals de campo, p75 | Las tres en "bueno" |
| JavaScript de la primera carga de cada ruta, comprimido | La base del framework (medida en una página sin componentes de cliente propios) más 50 kB, y nunca más que antes del cambio sin motivo. Con Next.js 16.5 y React 19.3, la base ya ronda los 140 kB: un límite absoluto de 150 kB no deja margen |
| Imagen LCP | ≤ 200 kB en el formato servido |
| Fuentes | Dos familias como máximo, con subconjunto y `font-display` adecuado (lo hace el cargador de fuentes del framework) |
| Lighthouse de laboratorio (móvil) en las rutas principales | Rendimiento y accesibilidad ≥ 90 |

- **Cómo se aplica:** Lighthouse CI con aserciones (`assert` con `lighthouse:recommended` o aserciones por auditoría, y `resource-summary:script:size` para el peso). Lighthouse 12 quitó los `budgets` (`budget.json`) del propio Lighthouse: no los configures ahí. Lighthouse CI todavía acepta `assert.budgetsFile` y lo traduce a aserciones de `resource-summary` (comprobado con LHCI 0.16.1, que corre Lighthouse 13), pero las aserciones son la forma directa.
- El peso por ruta se revisa con el analizador del framework ([variants/nextjs.md](variants/nextjs.md)) en cada dependencia nueva del cliente.

## JavaScript del cliente

- Lo que no necesita interacción se queda en el servidor: un componente de cliente arrastra todo lo que importa.
- **Cada dependencia del cliente se justifica por su peso.** Antes de agregar una, mira si la plataforma ya lo hace (`Intl` para formatos, `<dialog>`, `fetch`, CSS para animaciones) y su peso en el analizador.
- Carga diferida (`import()` dinámico, `lazy`) para lo que no se ve al inicio: editores, gráficos, modales pesados.
- Scripts de terceros (analytics, chat, etiquetas) con la estrategia de carga diferida del framework, y cada uno con dueño y motivo en `AGENTS.md`: son la causa más común de un INP malo.

## INP

- Nada de trabajo largo en un manejador de eventos: el estado se actualiza primero (para que la UI responda) y el trabajo pesado va después, en una transición (`startTransition`) o fuera del hilo principal.
- Listas largas virtualizadas; nada de re-renderizar miles de nodos por cada tecla.
- Entrada que dispara búsquedas: con espera (*debounce*) o transición, y cancelando la anterior.

## Imágenes

- **La imagen LCP nunca carga diferida** y lleva prioridad alta (`fetchpriority="high"`; en Next.js, `preload` en `next/image`). Solo una o dos imágenes por página la llevan.
- Siempre `width` y `height` (o `aspect-ratio` reservado) para no mover el layout.
- AVIF o WebP, con `srcset` y `sizes` para no servir una imagen de escritorio a un móvil; lo hace el componente de imagen del framework o el CDN de imágenes.
- Las imágenes fuera de la primera pantalla cargan diferidas (`loading="lazy"`).

## CLS

- Espacio reservado para todo lo que llega tarde: imágenes, anuncios, banners, contenido que se transmite por streaming (el esqueleto tiene el tamaño del contenido).
- Fuentes con el cargador del framework, que ajusta las métricas de la fuente de respaldo.
- Nada se inserta encima del contenido ya visible, salvo como respuesta a una acción del usuario.

## Servidor

- TTFB: las consultas de una página corren en paralelo (`Promise.all`) cuando no dependen entre sí, y lo lento va detrás de un `Suspense` para no bloquear el resto.
- Ninguna consulta N+1: una lista se carga con una consulta, no con una por fila ([data.md](data.md)).
- Lo cacheable se cachea con las reglas de [rendering.md](rendering.md); lo demás se mide con trazas ([observability.md](observability.md)).
