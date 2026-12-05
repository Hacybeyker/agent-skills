# PRD · {{NOMBRE}}

> Sesión 4 · Jefe de producto con el líder técnico. Cada funcionalidad enlaza a su evidencia. La construcción no es parte de hb-product: se pide a `hb-implement` una funcionalidad a la vez, citando su ID.

## Resumen

<por completar: qué es el producto, para quién, su diferenciador principal y la hipótesis más riesgosa que el MVP pone a prueba, en 5 líneas>

## Funcionalidades

`producto.py trazabilidad` lee esta tabla y calcula el RICE: respeta las columnas.

- **MVP:** "sí" o "no". El MVP incluye siempre el diferenciador principal, las funcionalidades básicas (Kano) y las fallas básicas de los competidores (`--basica`). Nada «no permitida» por legal entra al MVP.
- **Hallazgos:** los IDs que la justifican (`H-…`). **Diferenciador:** su ID (`D-…`) o un guion.
- **Métrica:** el ID de su métrica HEART (`M-…`).
- **Alcance:** usuarios al mes a los que les llega. **Impacto:** 0,25, 0,5, 1, 2 o 3. **Semanas:** el esfuerzo.
- **Hipótesis:** el ID de la hipótesis que pone a prueba (`HIP-…`) o un guion.
- **Ingreso:** el ID de la forma de ingreso que implementa (`I-…`) o un guion.

| ID | Funcionalidad | MVP | Hallazgos | Diferenciador | Métrica | Alcance | Impacto | Semanas | Hipótesis | Ingreso |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F-01 | <por completar: funcionalidad> | <por completar: sí o no> | <por completar: H-…> | <por completar: D-… o —> | <por completar: M-…> | <por completar: número> | <por completar: número> | <por completar: número> | <por completar: HIP-… o —> | <por completar: I-… o —> |

## Historias de usuario

### F-01

- **Historia:** <por completar: como <usuario>, quiero <acción>, para <beneficio>>
- **Criterios de aceptación:**
  - <por completar: dado …, cuando …, entonces …>

## Métricas HEART

Si una métrica pone a prueba una hipótesis o la monetización, su columna Métrica lo nombra: «Mide HIP-…» o «Mide la monetización». Así el juez de la puerta 3 ve dónde quedó cada riesgo aceptado en las puertas 1 y 2; la columna Hipótesis de una funcionalidad no basta.

| ID | Dimensión | Métrica | Meta |
| --- | --- | --- | --- |
| M-01 | <por completar: Felicidad, Interacción, Adopción, Retención o Tarea> | <por completar: qué se mide y cómo; «Mide HIP-…» o «Mide la monetización» si pone a prueba un riesgo> | <por completar: valor y plazo> |

## Plan de eventos de analítica

| Evento | Cuándo se envía | Parámetros | Métrica que alimenta |
| --- | --- | --- | --- |
| <por completar: nombre_del_evento> | | | |

## Ingresos

<por completar: la mezcla de la 2b: dónde y cuándo aparece cada forma (anuncio, compra, propina, aporte), qué queda siempre gratis y su estado legal de la 2c>

## Datos y SDKs

Cada dato que la app recoge y cada SDK que integra (anuncios, analítica, pagos), por su nombre: la política de privacidad de la 4b tiene que nombrarlos todos (`producto.py cumplimiento --privacidad`). Si no recoge nada, una fila «ninguno».

| Dato o SDK | Para qué | Funcionalidad |
| --- | --- | --- |
| <por completar: por ejemplo, «fecha del examen» o «Google Mobile Ads SDK»> | | <por completar: F-…> |

## Checklist legal

Estado: cumple, pendiente, no aplica o bloqueo. Cada condición de la 2c es un requisito. Los documentos de la 4b (términos, privacidad, declaraciones) nombran cada dato y cada SDK de este PRD.

| Requisito | Estado | Nota |
| --- | --- | --- |
| <por completar: requisito de la 1e o de la 2c> | <por completar: estado> | |

## Estimación

<por completar: semanas del MVP según `producto.py trazabilidad`, frente al presupuesto, y los supuestos de la estimación>

## Fuera del MVP

- <por completar: lo que se deja para después y por qué, o "nada">
