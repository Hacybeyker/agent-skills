# Puertas: decisiones, descartes y cartera

Una puerta cierra cada etapa. El juez la califica con su rúbrica y da un veredicto ([equipo.md](equipo.md#juez)); quién lo aplica depende del modo. **Descartar es el último recurso:** solo con un motivo K1 a K6 y su evidencia.

## Qué evalúa cada puerta

| Puerta | Pregunta | Llega después de | Motivos de descarte |
| --- | --- | --- | --- |
| 1 · Oportunidad | ¿El problema y el mercado son reales para este dueño? | 1a a 1e, 1h y 1f | K1, K2 y K3 |
| 2 · Producto y negocio | ¿El producto tiene valor agregado y un negocio permitido? | 2a, 2b, 2c y 3 | K1, K4, K5 y K6 |
| 3 · Alcance | ¿El primer producto está bien definido, cabe en el tiempo y está blindado? | 4 y 4b | K1 y K3 |

Las puertas van en orden: ninguna se decide sin la de seguir en la anterior, y ninguna sin el juicio vigente. `producto.py puerta --n <n>` muestra lo que el registro dice para el juez y no escribe nada.

## La decisión

**Modo guiado (por defecto):** decide el dueño en su terminal, con el juicio delante. `siguiente` imprime el banner del veredicto, la rúbrica y el fundamento, y los comandos, **el del juez primero**:

```bash
cd <raíz> && python3 -I <skill>/scripts/producto.py decidir --puerta 1 --juez --carpeta product
cd <raíz> && python3 -I <skill>/scripts/producto.py decidir --puerta 1 --seguir --motivo "<por qué decides distinto del juez>" --carpeta product
```

Las demás opciones son `--reciclar <sesión>`, `--pausar` y `--descartar "<motivo completo>"`. Decidir distinto del juez pide `--motivo` (10 caracteres como mínimo) y queda como **decisión del dueño contra el juez**. Ningún agente corre `decidir` en el modo guiado.

**Modo autónomo:** se aplica el veredicto del juez con `decidir --puerta <n> --juez`, que corre el orquestador ([orquestacion.md](orquestacion.md)). `--juez` no lleva `--motivo`, y `decidir` sin `--juez` se rechaza: para decidir tú una puerta, pasa antes al guiado (`criterio --clave modo --valor guiado --motivo "…"`). Con `confirmar_descartes` en `si` (`nuevo --confirmar-descartes`), un descarte del juez deja la idea **pausada a la espera de tu revisión**, con el motivo K del juez.

`decisiones.json` guarda cada decisión con su fecha, quién la tomó (el juez o el dueño), si fue contra el juez y el juicio de ese momento.

## Motivos de descarte

Son los únicos. `juicio` rechaza un descarte sin el motivo de su puerta o sin la evidencia que pide (`evidencia_descarte`):

| ID | Motivo | Puertas | Evidencia que pide |
| --- | --- | --- | --- |
| K1 | Prohibido: las tiendas o la ley del objetivo prohíben la categoría o el modelo, sin mitigación | 1, 2 y 3 | `--hallazgos` de legal o cumplimiento en confianza media o alta (una fuente oficial basta) y la prohibición (`hallazgo --bloquea`) en **todas** las tiendas del objetivo: no lanzar en las demás es la mitigación |
| K2 | Sin demanda: evidencia medida de que no hay demanda, o intentos que fracasaron por demanda | 1 | La demanda bajo 3 en el puntaje con su evidencia en contra (`puntaje --bajo demanda=H-…`, con una fuente de tipo medido), citada en `--hallazgos`, o un intento registrado con `intento --resultado fracaso-demanda` |
| K3 | No se puede construir: no cabe en el presupuesto ni con el MVP mínimo, o depende de algo inaccesible | 1 y 3 | Las semanas de la 1h por encima del presupuesto, algo inaccesible registrado (`factibilidad --inaccesible`) o, en la puerta 3, el MVP del PRD por encima del presupuesto |
| K4 | Los números no dan: el caso optimista no cubre los costos fijos del dueño | 2 | Los escenarios con el ingreso neto del caso optimista negativo (`escenarios` con los costos fijos) |
| K5 | Hipótesis crítica refutada, sin una corrección en el pre-mortem | 2 | Una hipótesis refutada en `03-validacion.md` con la columna Corrección vacía, y evidencia en contra triangulada en `--hallazgos` |
| K6 | Ninguna forma de ingreso permitida en las tiendas y los países del objetivo | 2 | La mezcla registrada (`ingresos`) con cada forma «no permitida» por legal |

**Nunca son motivo de descarte:** la falta de datos, un vacío de herramienta, la confianza baja, quedar por debajo de un puntaje, la cantidad de competidores, no superar al rival, un diferenciador fácil de copiar ni una meta de ingresos no obligatoria.

## Prioridad baja: pausar, no descartar

El total del puntaje de la puerta 1 ordena la cartera ([puntaje.md](puntaje.md)). Por debajo de `prioridad_baja` (12/25 por defecto; `criterio` la cambia entre 5 y 25), la prioridad es baja y el juez puede **pausar**, nunca descartar por eso. También pausa con un criterio en «no» que reciclar no arregla. Una idea pausada se archiva y queda en la cartera, ordenada por puntaje.

## Reciclar

Reciclar reabre sesiones de la etapa de esa puerta (puerta 1: 1a a 1e, 1h y 1f; puerta 2: 2a, 2b, 2c y 3; puerta 3: 4 y 4b) y las que dependen de ellas. Lo ya escrito se conserva, cada sesión reabierta tiene el presupuesto de una reapertura (la mitad del original) y su texto dice qué pidió el juez. El juez recicla **una vez cada sesión por puerta**: si después sigue igual, decide con lo que hay. Al cerrar, las que pasan por el revisor vuelven a él, y la puerta vuelve al juez.

Lo cerrado no se edita por fuera de ese camino: una sesión deja un cambio a lo ya cerrado con `propuesta --texto "…" [--ajustar <sesión>] [--hallazgos H-…]`, que `puerta --n <N>` y el reporte listan para el juez. Al decidir la puerta queda resuelta: «aplicada» si se recicló su sesión, «no aplicada» si no.

## Reabrir, archivar y recuperar

- **`decidir --puerta <n> --reabrir`** deshace la decisión vigente de esa puerta y la de las posteriores: la puerta vuelve a quedar pendiente, con el juicio vigente.
- **Pausar y descartar archivan la idea** en `archivo/<idea>/`, con su motivo; `archivar --motivo "…"` lo hace a mano. Nada se borra.
- **`reabrir --idea <carpeta>`** la recupera (sin otra idea activa en la carpeta) y deja sin efecto la pausa o el descarte y el juicio de esa puerta: el juez la vuelve a juzgar, con lo ya investigado. **Una decisión se juzga con las reglas de su momento;** las reglas de hoy solo se aplican al reabrir, nunca en silencio.

## Migración

Las ideas de hb-product 0.2.0 pasan al formato de 0.3.0 con `migrar`: sin opciones, la idea activa de la carpeta y sus archivadas; con `--raiz <carpeta>`, cada `producto.json` debajo de ella. Una idea ya migrada no cambia. Por cada idea (`migrar_idea`):

- Renombra `01-investigacion/monetizacion.md` a `ingresos.md` y `politicas.md` a `legal.md`, sin pisar nada, y crea las plantillas de las sesiones nuevas.
- Guarda en `producto.json` (`migracion`) los criterios de 0.2.0 (`puntaje_minimo` y los demás), las sesiones 1g y 2 y el puntaje, y suma los criterios nuevos (`prioridad_baja`, `modo`, `confirmar_descartes`). Los diferenciadores de la 1g se conservan como insumo de la 2a.
- Las líneas 1a a 1e cerradas pasan por el revisor, la 1h es nueva y la 1f, la 3 y la 4 vuelven a correr: la 1f puntúa con los criterios nuevos.
- El historial de decisiones se conserva tal cual, con las reglas de su momento, pero ya no está vigente: cada puerta decidida queda reabierta («migración a 0.3.0»).
- Falta el encargo del dueño: `encargo … --motivo "migración"`.

Una idea archivada migrada sigue en `archivo/` y el tablero la muestra como **Por reevaluar**: no es un descarte de hoy. `reabrir` la reevalúa desde la puerta 1 con lo ya investigado, y migra sola una idea de 0.2.0 que no pasó por `migrar`.

## Reporte y tablero

- **`reporte.html`**, en la carpeta de la idea: arriba, el estado final con el recorrido por las puertas, o el juicio de la puerta que toca con su rúbrica; después, cada puerta con quién la decidió (el juez o el dueño, y si fue contra el juez) y los riesgos a medir. Se regenera al decidir, archivar y reabrir; `reporte [--idea <archivada>]` lo hace a mano.
- **Estados de una idea:** en curso, lista para construir (la puerta 3 siguió), pausada (prioridad baja, un descarte a confirmar o archivada a mano), descartada (con un motivo K1 a K6) y, para las archivadas con reglas de 0.2.0, por reevaluar.
- **El tablero** (`index.html` en la raíz de tus ideas) reúne todas las ideas, en curso y archivadas, con el enlace a cada reporte. Ordena la cartera **por estado** (en curso, lista, pausada y descartada) y, dentro de cada uno, **por puntaje y luego por confianza**. Se regenera solo en la raíz que fijas con `--raiz` (en `nuevo`, `cerrar`, `decidir`, `archivar` o `reabrir`) o en la carpeta más cercana hacia arriba que ya tenga un tablero; `tablero --raiz <carpeta>` lo arma a mano. Nunca pisa un `index.html` que no generó la skill.
