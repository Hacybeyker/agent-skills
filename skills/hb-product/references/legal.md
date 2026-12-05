# Legal y cumplimiento (1e, 2c y 4b)

El rol de **legal y cumplimiento** trabaja en las tres etapas, con el modelo alto. Su objetivo: ningún strike en las tiendas, ninguna infracción, y nada que pueda provocarlos entra al producto sin su mitigación.

**La IA no reemplaza a un abogado.** Lee las normas en su fuente oficial, reduce el riesgo y dice dónde queda; no garantiza que nunca haya un reclamo. Donde hace falta un abogado, lo dice (abajo).

| Etapa | Qué hace | Entregable |
| --- | --- | --- |
| 1e · Investigar | Políticas de cada tienda, leyes de cada país, términos de las APIs y de los contenidos de terceros, requisitos de la cuenta de desarrollador y cada forma de ingreso por tienda y país | `01-investigacion/legal.md` |
| 2c · Revisar el diseño | Cada diferenciador y cada forma de ingreso queda como permitida, con condiciones o no permitida, con su fuente oficial | `02-cumplimiento.md` |
| 4b · Documentos | Términos, política de privacidad y declaraciones de las tiendas, en lenguaje claro y coherentes con el PRD | `04-legal/` |

## 1e · Investigar

Es una línea de la etapa B, en paralelo con las demás, con su presupuesto, su cobertura (cada mercado y cada tienda del objetivo) y su método ([investigacion.md](investigacion.md)). La clave interna sigue siendo `politicas` (`S-POL-…`, `H-POL-…`).

| Qué buscar | Dónde |
| --- | --- |
| Políticas de las tiendas que tocan la idea | [Políticas para desarrolladores de Google Play](https://play.google.com/about/developer-content-policy/) y [App Store Review Guidelines](https://developer.apple.com/app-store/review/guidelines/) |
| Leyes de cada país: datos personales, propiedad intelectual de los contenidos, publicidad, menores, consumo, salud y finanzas | Las páginas oficiales del regulador y el texto de cada ley |
| Términos de las APIs y de los contenidos de terceros | Los términos de uso y las licencias de cada proveedor |
| Requisitos de la cuenta de desarrollador y de la publicación | La documentación oficial de cada tienda |
| Cada forma de ingreso por tienda y país (propinas, donaciones, enlaces de pago) | La ayuda oficial de cada tienda sobre pagos ([ingresos.md](ingresos.md)) |

- **Una fuente oficial basta.** Lee la norma en su página y regístrala con `fuente --tipo oficial --version "<versión o fecha de su última actualización>"`. Un hallazgo de esta línea con una fuente oficial vigente queda triangulado y en confianza alta. Un blog que la resume es `terceros` y no alcanza; una norma vista solo en un extracto del buscador no basta sola ([evidencia.md](evidencia.md)).
- **`--bloquea <tienda>`.** Si una tienda del objetivo nombra la categoría o la rechaza, registra el hallazgo con `hallazgo … --bloquea google-play`. En esa tienda el riesgo legal es 1, salvo una mitigación escrita (por ejemplo, no lanzar en esa tienda), que va en `puntaje --mitigacion`. Solo la prohibición en **todas** las tiendas del objetivo, sin mitigación, es el motivo K1 (abajo).
- Propón el ancla de riesgo legal según [puntaje.md](puntaje.md): necesitar un abogado o una licencia de costo alto es un 2, no un descarte.
- Cada hallazgo lleva `--implica` (por ejemplo, «la propina va dentro de la app en este país») o `--sin-implicacion`.
- Si una página oficial no se puede leer, regístrala como vacío por límite de las herramientas y sigue con lo que hay: el vacío no detiene la sesión.

## 2c · Revisar el diseño

**Cuándo:** con la 2a y la 2b cerradas y revisadas. **Presupuesto:** 15 búsquedas y 10 lecturas (20 y 12 en una idea nueva). Lo nuevo va en la línea `cumplimiento` (`S-CUM-…`, `H-CUM-…`), donde una fuente oficial también basta.

1. Primera línea: `Sesión 2c · Revisión legal del diseño · Legal y cumplimiento (<motivo>)`.
2. `producto.py cumplimiento` (sin opciones) lista cada diferenciador (`D-…`) y cada forma de ingreso (`I-…`) con su estado o «sin revisar».
3. Lee `02-valor.md`, `02-estrategia.md` y `01-investigacion/legal.md`.
4. Da el estado de cada elemento, con su fuente oficial:

```bash
python3 -I <skill>/scripts/producto.py cumplimiento --elemento I-3 --estado condiciones \
  --condicion "Solo como compra dentro de la app; el enlace externo no está permitido en este país" \
  --tiendas app-store --paises MX --fuentes S-POL-4 --abogado
```

5. Completa `02-cumplimiento.md`: la matriz, los datos personales y los SDKs del diseño, los avisos de abogado y lo que el pre-mortem tiene que mirar.
6. `producto.py cerrar --sesion 2c --busquedas <n> --lecturas <n>`. **No cierra hasta que cada diferenciador y cada forma de ingreso tienen su estado.** Después la revisa el revisor y sigue el pre-mortem ([validacion.md](validacion.md)).

| `--estado` | Qué pide | Consecuencia |
| --- | --- | --- |
| `permitida` | `--fuentes` | Entra al diseño sin más |
| `condiciones` | `--fuentes` y `--condicion`: la condición o la mitigación | Entra al MVP con su condición como requisito del PRD (checklist legal) |
| `no` | `--fuentes` y `--condicion`: qué lo prohíbe y dónde | **No entra al MVP**: `cerrar --sesion 4` rechaza una funcionalidad del MVP que la use |

- **`--elemento`** es un `D-…`, un `I-…` o una funcionalidad en texto («notificaciones push»). Los textos son opcionales; los `D-…` y los `I-…` son los que la sesión exige.
- **Un estado por elemento.** Repetir `cumplimiento` con el mismo elemento reemplaza su fila. Si una forma vale en un país y no en otro, la 2b la registra como dos formas, una por país (`ingresos --paises`), o va con condiciones que dicen dónde no vale.
- Con un `I-…`, el estado queda también en la mezcla: `ingresos` lo muestra.
- **Si ninguna forma de ingreso queda permitida**, es el motivo K6 de la puerta 2. Antes, la 2b busca otra forma.
- La puerta 2 pide que la matriz no tenga ningún «no permitida» dentro del MVP (P2-3, [puertas.md](puertas.md)).

## Documentos

La sesión **4b**, después de que el PRD (sesión 4) cierra y pasa por el revisor: la política de privacidad tiene que nombrar lo que el PRD usa. No busca: escribe con lo registrado. Termina en la puerta 3, así que la califica el juez, no el revisor.

1. Primera línea: `Sesión 4b · Documentos legales · Legal y cumplimiento (<motivo>)`.
2. Lee `04-prd.md` (sobre todo «Datos y SDKs», «Ingresos» y «Checklist legal»), `02-cumplimiento.md` y `00-idea.md` (persona natural o empresa, país de residencia).
3. Escribe los tres documentos de `04-legal/`:
   - **`terminos.md`:** quién ofrece la app, qué hace y qué no, los pagos, los aportes y los anuncios, los contenidos y sus licencias, la responsabilidad, los cambios y el contacto.
   - **`privacidad.md`:** cada dato que se recoge y cada SDK, **por su nombre**: para qué, dónde se guarda, cuánto tiempo, con quién se comparte y cómo se pide borrarlo; los derechos del usuario y los menores.
   - **`declaraciones.md`:** los borradores de la declaración de seguridad de los datos de Google Play y de la etiqueta de privacidad de App Store, coherentes con la política, y las atribuciones y licencias de terceros.
4. `producto.py cumplimiento --privacidad` comprueba que cada dato y cada SDK de la tabla «Datos y SDKs» del PRD aparece en `04-legal/privacidad.md` (una fila «ninguno» no se busca). Si falta alguno, lo nombra.
5. `producto.py cerrar --sesion 4b`: exige lo mismo que `cumplimiento --privacidad` y ningún texto de plantilla.

**En lenguaje claro y sin letra chica:** qué datos, para qué y con quién, dicho como lo entendería el usuario. Nada que la app no haga ni que el PRD no diga. Los datos del dueño (nombre, contacto) se completan en su copia: no van en un repo público ni en las plantillas. La puerta 3 pide los documentos listos (P3-4) y los avisos de abogado listados (P3-5).

## Revisión de un abogado recomendada

Estos temas llevan el aviso **«revisión de un abogado recomendada»**: salud, finanzas, menores, pagos fuera de la tienda, contenido de terceros con licencia dudosa y publicidad dirigida.

- Márcalo en la matriz con `cumplimiento … --abogado`, y escríbelo en `01-investigacion/legal.md`, en `02-cumplimiento.md` y al final de `terminos.md`.
- **No detiene nada:** en el modo autónomo, la idea sigue y el aviso va a los entregables para que el dueño lo vea.
- Necesitar un abogado no es motivo de descarte: es un 2 en el riesgo legal, o una condición.

## Motivos de descarte de legal

Solo estos dos, con su evidencia ([puertas.md](puertas.md)):

- **K1 · Prohibido** (puertas 1, 2 y 3): las tiendas o la ley prohíben la categoría o el modelo **en todas las tiendas del objetivo**, sin mitigación. El juicio cita hallazgos de `politicas` o de `cumplimiento` en confianza media o alta (una fuente oficial basta), y cada tienda del objetivo tiene su hallazgo con `--bloquea`. Si una tienda queda libre, no lanzar en las demás es la mitigación.
- **K6 · Ninguna forma de ingreso permitida** (puerta 2): la mezcla registrada (`ingresos`) tiene cada forma como «no permitida» en la 2c.

## Otras herramientas

`play-policy-insights` es una skill externa opcional (listada en el `CATALOG.md` del repo) que audita una app Android contra las políticas de Google Play. Si está instalada y ya hay código (una app existente o lo que construya `hb-implement`), úsala para contrastar el código con las declaraciones de la 4b. Sin ella, todo lo de esta página se hace igual.
