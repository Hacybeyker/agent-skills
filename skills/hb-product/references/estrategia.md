# Ingresos y posicionamiento (sesión 2b)

La hace el **analista de negocio con marketing de producto**, después de la puerta 1 y en paralelo con la 2a. Convierte el caso de la oportunidad en un negocio: la mezcla de ingresos con sus escenarios y su ingreso neto, el posicionamiento, el canal, el Lean Canvas y el PR/FAQ. Lee también [ingresos.md](ingresos.md): el catálogo y las reglas de las formas de ingreso.

## Presupuesto y lista de tareas

**Cuándo:** con la puerta 1 decidida como «seguir». **Presupuesto:** 15 búsquedas y 10 lecturas (20 y 12 en una idea nueva), para los supuestos que la 1d no dejó con fuente. Lo nuevo va en la línea `estrategia` (`S-EST-…`, `H-EST-…`).

1. Primera línea: `Sesión 2b · Ingresos y posicionamiento · Analista de negocio (<motivo>)`.
2. `producto.py estado`, `tipo` y `encargo`. Lee `00-idea.md`, `01-sintesis.md`, `01-investigacion/ingresos.md`, `01-investigacion/legal.md` (cada forma por tienda y país) y la sección Distribución de `competencia.md`.
3. Usuario objetivo y Jobs To Be Done.
4. La mezcla: cada forma con `producto.py ingresos --forma … --familia … --momento …` ([ingresos.md](ingresos.md)).
5. Completa `escenarios.json` y corre `producto.py escenarios --entrada escenarios.json`.
6. Propuesta de valor, posicionamiento y canal, con lo que la 2a lleva registrado (`diferenciador` sin opciones).
7. Lean Canvas y PR/FAQ.
8. Completa `02-estrategia.md` con la tabla y los rótulos que imprime el script. Cada hallazgo nuevo lleva `--implica` o `--sin-implicacion`; un dato que falta va como supuesto, y sigues.
9. `producto.py cerrar --sesion 2b --busquedas <n> --lecturas <n>` (lo de **esta pasada**). No cierra sin la mezcla ni los escenarios. Después la revisa el revisor ([equipo.md](equipo.md)), y con la 2a y la 2b revisadas empieza la 2c ([legal.md](legal.md)).

La 2a corre al mismo tiempo: si su diferenciador principal todavía no está, escribe la propuesta de valor con lo registrado y dilo en «Para la 2c y la puerta 2». Tus notas van ahí, no en `estado.md`. Un cambio a una sesión cerrada va como `producto.py propuesta --texto "…" --ajustar <sesión>`.

## Usuario objetivo y Jobs To Be Done

Un «trabajo» es el progreso que una persona quiere lograr en una situación: «cuando <situación>, quiero <motivación>, para <resultado>». No nombra el producto. Anota el trabajo principal, los relacionados (funcionales, emocionales y sociales) y cómo se resuelve hoy, con los hallazgos que lo respaldan. El usuario objetivo es un segmento, nunca una persona real.

## Propuesta de valor y posicionamiento

Una frase: *para <usuario> que <necesidad>, <producto> es <categoría> que <beneficio>; a diferencia de <alternativa>, <diferenciador principal>*. La alternativa se nombra por su tipo («las apps por suscripción», «la guía en papel»), no por su marca. En una idea nueva, la alternativa es el sustituto: por qué alguien dejaría lo que usa hoy.

El posicionamiento es el lugar libre del mapa de la 2a y la frase con la que la app se presenta en la ficha. Las comparaciones con el rival (`frente`) dicen dónde la app supera, iguala o no: **la paridad no descarta**. Una app que iguala al rival, con un canal y valor agregado diseñado, puede ser viable.

## Canal y distribución

Salir arriba en las búsquedas de las tiendas de un país o un idioma donde el rival no aparece (ASO) consigue las primeras instalaciones; en una idea que va a la web, lo mismo vale para Google (SEO). No es un diferenciador, pero **sí cuenta**: en el acceso al mercado de la puerta 1 y en el canal de esta sesión. Su evidencia son los hallazgos de distribución de la 1a; si falta un país, un idioma o, en la web, la búsqueda en Google, búscalo con el presupuesto de esta sesión. Las ventajas del dueño (clientes, audiencia, otras apps) también son canal.

La fila «Canales» del Lean Canvas deja, por tienda (o Google), país e idioma, **las palabras que el rival deja libres y quién sale arriba**, con sus hallazgos. hb-launch la toma en su sesión 1a como punto de partida del ASO y del SEO, y solo vuelve a buscar para confirmar que sigue vigente.

## Lean Canvas

Nueve bloques en una tabla: problema, segmentos de clientes, propuesta única de valor, solución, canales, fuentes de ingresos, estructura de costos, métricas clave y ventaja injusta. Cada bloque cita su evidencia; el que no la tiene va como **⚠ Sin evidencia**. «Ventaja injusta» puede ser «ninguna todavía»: es mejor que inventarla.

## PR/FAQ

Se escribe primero el comunicado del lanzamiento, como si el producto ya existiera, y después las preguntas.

- **Comunicado:** media página con el título, a quién le sirve, qué problema resuelve, cómo, y una cita **inventada y rotulada como tal** de un usuario del segmento.
- **Preguntas de los usuarios:** las que haría quien lee la ficha (precio, datos, en qué se diferencia de lo que usa).
- **Preguntas internas:** las incómodas (por qué ahora, por qué no lo hizo un competidor, qué pasa si nadie paga), respondidas con evidencia.

Si el comunicado no se puede escribir sin exagerar, la propuesta de valor todavía no está clara.

## Escenarios de ingresos

Los calcula `producto.py escenarios` con los supuestos de `escenarios.json`. El ejemplo es inventado: una app para preparar un examen, que se usa unas semanas y se borra.

```json
{
  "moneda": "USD",
  "analogia": false,
  "mercados": [
    {
      "mercado": "MX",
      "instalaciones_mes": {"pesimista": 800, "base": 2000, "optimista": 5000, "fuente": "S-DEM-3"},
      "dias_uso": {"pesimista": 6, "base": 10, "optimista": 15, "fuente": "S-MON-6"},
      "anuncios": [
        {"formato": "banner",
         "impresiones_por_dau": {"pesimista": 3, "base": 5, "optimista": 8, "fuente": "S-MON-1"},
         "ecpm": {"pesimista": 0.1, "base": 0.2, "optimista": 0.4, "fuente": ["S-MON-1", "S-MON-2"]}}
      ],
      "compras": [
        {"nombre": "Pase hasta el examen", "tipo": "pago-unico",
         "conversion": {"pesimista": 0.005, "base": 0.01, "optimista": 0.02, "fuente": "S-MON-3"},
         "precio": 2.99, "comision": 0.15}
      ],
      "aportes": [
        {"nombre": "Propina después de aprobar",
         "conversion": {"pesimista": 0.002, "base": 0.005, "optimista": 0.01, "fuente": "S-MON-7"},
         "monto": 2, "comision": 0.15}
      ],
      "otros": [
        {"nombre": "Patrocinio de una academia",
         "ingreso_mes": {"pesimista": 0, "base": 40, "optimista": 100, "fuente": "S-EST-2"}}
      ]
    }
  ]
}
```

| Supuesto | Qué es |
| --- | --- |
| `instalaciones_mes` | Instalaciones nuevas de cada mes. Hace falta con `dias_uso`, `retencion`, un pago único o un aporte |
| `dias_uso` | En una app de uso temporal, los días que la usa cada instalación en su mes (de 1 a 30). Usuarios activos diarios = instalaciones × días de uso ÷ 30 |
| `retencion` | En una app de uso continuo, en vez de `dias_uso`: `d1`, `d7` y `d30`, la proporción que vuelve ese día (entre 0 y 1, sin subir con los días). El script deriva los usuarios activos de sus primeros 30 días |
| `dau` | Usuarios activos diarios medidos, en vez de los dos anteriores. Tomados de un comparable que ya está en la tienda, inflan el caso base y `escenarios` lo avisa |
| `dau_mau` | Proporción de los usuarios del mes que entra cada día (entre 0 y 1). Solo con una suscripción |
| `impresiones_por_dau` y `ecpm` | De cada formato de anuncio: cuántos ve cada usuario activo por día y el ingreso por cada 1 000 impresiones en ese mercado. Sin eCPM del país, un rango conservador de otra región, con su fuente |
| `compras` | Cada una con `tipo` (`pago-unico` o `suscripcion`, con `periodo` `mes` o `anio`), `conversion`, `precio` (tu decisión: no lleva fuente) y `comision` |
| `aportes` | Propinas y donaciones: `conversion` (la proporción de las instalaciones nuevas que aporta), `monto` (tu decisión) y `comision` (0 si va fuera de la tienda, que es lo que por defecto supone el script) |
| `otros` | Afiliados, patrocinio o licencias: `ingreso_mes`, con su fuente |
| `costos_mes` | Opcional, en la raíz: los costos del dueño al mes, como número o por caso. Sin él, el script usa los costos fijos del encargo (`encargo --costos-fijos`) más los de operación de la 1h (`factibilidad --costos`) |

- **Uno de tres** para los usuarios activos: `dias_uso`, `retencion` o `dau`. El script rechaza la mezcla.
- **Cómo se calcula.** Anuncios: `dau × impresiones × 30 × eCPM ÷ 1000`. Pago único: `instalaciones × conversión × precio × (1 − comisión)`. Suscripción: `dau ÷ dau_mau × conversión × precio al mes × (1 − comisión)`. Aporte: `instalaciones × conversión × monto × (1 − comisión)`. Otros: `ingreso_mes`. Se suman las formas y los mercados.
- **Ingreso neto = ingresos − costos del dueño**, en cada caso. La salida dice de dónde salieron los costos. Si ni el caso optimista los cubre, lo avisa: es el motivo K4 de la puerta 2 si los supuestos están documentados. Antes, prueba otra mezcla o menos costos.
- **La comisión** depende del programa de la tienda y del mercado: usa la tasa que aplica, con su fuente oficial citada en `_leeme`; si aplican varias, la más alta.
- **Cada supuesto lleva su fuente** (`"fuente": "S-…"`), varias en una lista o una por caso (`{"pesimista": "S-…", "base": "S-…", "optimista": "S-…"}`). Sin fuente, el escenario sale rotulado *estimación*: es confianza baja, no descarta.
- **Por analogía.** En una idea nueva, con `"analogia": true` o si un caso solo tiene fuentes de los peldaños 3 a 6, el escenario sale rotulado *por analogía* y el rango se abre: pesimista × 0,5 y optimista × 1,5.
- **Mercado saturado.** Las instalaciones del caso base parten del lugar que ocuparía la app (un competidor de media tabla, con su fuente), no del líder.
- **Las formas de la mezcla.** La salida lista cada forma con lo que deja en el caso base, con ✔ si todos sus supuestos citan su fuente. La puerta 2 pide que la mezcla tenga escenarios y deje ingreso neto en el caso base (P2-2).
- **La meta** es opcional y referencial: si existe, la salida dice cuántos usuarios activos hacen falta para llegar. Nunca decide una puerta.

No ajustes los supuestos para llegar a la meta ni para que el neto salga positivo: si no llega, se dice, y la mezcla se rediseña.
