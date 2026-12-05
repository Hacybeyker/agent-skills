# Ingresos: cualquier forma, combinadas (1d y 2b)

La **1d** (analista de negocio) investiga todas las formas de ingreso posibles, no solo las que usan los competidores. La **2b** (analista de negocio con marketing de producto) diseña la mezcla y la calcula ([estrategia.md](estrategia.md)). **Legal** aprueba cada forma en cada tienda y cada país: la 1e la investiga y la 2c le da su estado ([legal.md](legal.md)).

La clave interna de la línea sigue siendo `monetizacion` (`S-MON-…`, `H-MON-…`): solo cambió el nombre de la sesión.

## El catálogo (`ingresos --familia`)

El ejemplo es inventado: una app para preparar un examen.

| `--familia` | Formas | Ejemplo |
| --- | --- | --- |
| `anuncios` | Banner, intersticial, recompensado, nativo y de apertura. Cada uno dice **dónde y cuándo** aparece | Un banner en el inicio, nunca durante la práctica |
| `atencion` | Valor a cambio de atención: un recompensado que desbloquea un contenido | Ver un anuncio para descargar el temario en PDF |
| `pagos` | Pago único, desbloqueo por función, pase por tiempo, suscripción y consumibles | Un pase de 30 días hasta la fecha del examen |
| `aportes` | Propina en la app, donación por un enlace externo y transferencias directas (una billetera móvil o una cuenta bancaria), **solo donde legal lo permite** | Una propina opcional después de aprobar |
| `terceros` | Afiliados, referidos y patrocinio | Una academia que patrocina los simulacros |
| `empresas` | Licencia, marca blanca y servicio | La misma app con la marca de una academia |

## Las reglas

- **Una mezcla, no un modelo.** La 2b combina varias formas y dice en qué momento del recorrido aparece cada una: la propina justo después de aprobar, no en la primera pantalla.
- **Legal aprueba cada forma en cada tienda y cada país.** Una forma no entra al diseño final sin su estado de la 2c, y una «no permitida» nunca entra al MVP. Si ninguna forma queda permitida, es el motivo de descarte K6 de la puerta 2 ([puertas.md](puertas.md)).
- **El encargo del dueño manda.** Las formas que vetó no se proponen (`ingresos` las recuerda al registrar una), y su situación legal (persona natural o empresa, país de residencia) decide cómo puede cobrar, recibir donaciones y pagar impuestos.
- **Una app de uso temporal** (se usa unas semanas y se borra, como la de un examen) se calcula por lo que deja cada usuario durante su ventana de uso, no por la retención: `dias_uso` en los escenarios ([estrategia.md](estrategia.md)).
- **Sin eCPM por país, un rango conservador.** Si el eCPM de un mercado no es público, usa un rango con su fuente, aunque sea de otra región, y dilo. La confianza queda baja, pero **la nota de ingresos no baja**: la falta de datos nunca baja una nota ([puntaje.md](puntaje.md)).
- **Los costos y el neto.** Los costos del dueño (cuenta de desarrollador, servidor, dominio, APIs) entran en los escenarios. Con ellos el script calcula el **ingreso neto** de cada caso. La puerta 2 pide neto en el caso base (P2-2), y un caso optimista negativo, con sus supuestos documentados, es el motivo K4.
- **La meta es referencial.** Un ingreso pequeño también es éxito si es lo que el dueño pidió. La meta nunca descarta.

## Qué investiga la 1d

**Rol:** analista de negocio. **Entregable:** `01-investigacion/ingresos.md`. El presupuesto y el método son los de toda línea ([investigacion.md](investigacion.md)).

| Qué buscar | Dónde |
| --- | --- |
| Las formas y los precios de los competidores y de los análogos | Fichas de las tiendas (compras dentro de la app), páginas de precios |
| Formas que nadie usa en la categoría y sí funcionan en otras | Análogos de otras categorías, casos publicados |
| eCPM por formato y región | Reportes públicos de redes de anuncios y de mediación |
| Conversión a pago, DAU/MAU, retención y días de uso | Reportes del sector, con su metodología |
| Afiliados, patrocinio y licencias | Páginas públicas de los programas |
| Propinas y donaciones | Las reglas de cada tienda y las comisiones de cada plataforma de pago |
| Costos de operación | Las páginas de precios de la cuenta de desarrollador y de cada servicio |

- Un hallazgo clave de esta línea necesita al menos una fuente de tipo `medido` ([evidencia.md](evidencia.md)).
- Cada hallazgo lleva `--implica` (por ejemplo, «el recompensado por contenido entra a la mezcla de la 2b») o `--sin-implicacion`.
- Deja en «Supuestos para los escenarios» cada valor con el ID de su fuente: la 2b los pasa a `escenarios.json`.
- Si no hay competencia, usa los análogos más cercanos y di de cuál sale cada dato.
- La 1d no decide qué forma está permitida: eso es de la 1e y de la 2c. Sí anota la duda para ellas.

## Qué diseña la 2b

Cada forma de la mezcla se registra con su momento del recorrido:

```bash
python3 -I <skill>/scripts/producto.py ingresos --forma "Propina después de aprobar" --familia aportes \
  --momento "Pantalla de felicitación, después de que el usuario dice que aprobó" --paises MX --fuentes S-MON-4
```

- Devuelve su ID (`I-1`). `--tiendas` y `--paises` dicen dónde se ofrece (sin ellos, en todo el objetivo) y `--fuentes`, de dónde salen el precio, el eCPM o la tasa.
- `ingresos` (sin opciones) lista la mezcla con el estado legal de cada forma. `ingresos --id I-2 --quitar` la saca.
- Solo con la 2b abierta. `cerrar --sesion 2b` pide al menos una forma registrada y los escenarios calculados.
- Cada forma va también a `escenarios.json`: los anuncios y el recompensado en `anuncios`, los pagos en `compras` (`pago-unico` o `suscripcion`), las propinas y las donaciones en `aportes`, y los terceros y las empresas en `otros`. Un pase por tiempo o un consumible se aproxima con la compra que más se le parezca, y dices cómo.
- El PRD dice qué funcionalidad implementa cada forma, en su columna Ingreso (`I-…`, [prd.md](prd.md)).

## Los límites de las tiendas: un ejemplo

Las reglas de cobro cambian seguido y dependen de la tienda y del país. Como ejemplo, al 2026-12-05:

- La ayuda de Google Play limitaba los enlaces externos de pago a algunos países (Estados Unidos, el Reino Unido, el Espacio Económico Europeo, Japón y Australia).
- Apple pedía compras dentro de la app para las propinas al desarrollador fuera de Estados Unidos.

Con eso, una donación por enlace externo en un país fuera de esa lista no entra al diseño sin pasar por la 2c. **No uses estos datos como vigentes:** léelos siempre en la fuente oficial de cada tienda y regístralos con `fuente --tipo oficial --version "<versión o fecha>"`.
