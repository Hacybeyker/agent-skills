# 1a · Competencia y mercado · {{NOMBRE}}

> Analista de mercado · línea `competencia`. Fuentes y hallazgos en `competencia.json` (los escribe `producto.py`). Aquí van los IDs y la lectura, nunca páginas copiadas.

## Presupuesto usado

<por completar: búsquedas y lecturas hechas, de las que da `producto.py tipo`>

## Clasificación de la idea

- **Tipo:** <por completar: existente, variante o nueva, registrado con `producto.py tipo`>
- **Motivo:** <por completar: qué competidores directos con tracción hay, o por qué no hay>
- **Peldaño más cercano a lo directo con evidencia:** <por completar: 1 a 6>

## Matriz de competidores

Pega la salida de `producto.py matriz`. Si no hay directos, las filas son los análogos (peldaño 3) y los sustitutos (peldaño 4).

<por completar: la tabla de `producto.py matriz`>

## Sustitutos

Cómo se resuelve hoy la necesidad sin una app así (peldaño 4): la función que ya trae el sistema, una hoja de cálculo, un grupo de chat, papel. Cada uno va en la matriz con `--sustituto nativo|gratuito|pago` y `--resuelve si|parcial|no`. Si uno gratuito o nativo ya resuelve la necesidad, es la alternativa contra la que se posiciona el valor agregado de la 2a.

| Sustituto | Nativo, gratuito o de pago | ¿Resuelve la necesidad? | Por qué | Fuentes |
| --- | --- | --- | --- | --- |
| <por completar: C-…> | | | | |

## Rival de referencia

La alternativa gratis más fuerte, sea un sustituto o un competidor directo gratis y completo: la 2a compara sus diferenciadores con ella para el posicionamiento (igualarla no descarta nada). Se marca con `competidor --nombre "<…>" … --plataformas android,ios --rival`; si ninguna alternativa gratis resuelve la necesidad, `competidor --sin-rival "<por qué>"`. **Es por tienda del objetivo:** si en una tienda la más fuerte es otra (o la marcada no está en ella), `competidor … --rival --tienda <tienda>` o `--sin-rival "<por qué>" --tienda <tienda>`.

- **Rival:** <por completar: por cada tienda del objetivo, C-… y qué da gratis, o el motivo de `--sin-rival`>

## Distribución en las tiendas y en Google

Para la estrategia, no para la diferenciación: en qué países e idiomas del objetivo el rival no sale arriba en las búsquedas de las tiendas (y de Google, si la idea va a la web) con los términos del usuario. Cada consulta es una fuente `--tipo medido` con su fecha y sus etiquetas de mercado, idioma y tienda. No cuenta en el puntaje ni en la puerta 1; la sesión 2 lo usa para el canal de adquisición, y hb-launch, para el ASO y el SEO del lanzamiento.

| Tienda o buscador | País | Idioma | Términos | ¿El rival sale arriba? | Qué sale arriba (en Google: app, artículo o directorio) | Fuente y fecha de consulta | Hallazgo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| <por completar: una fila por tienda (y Google, si va a la web), país e idioma del objetivo> | | | | | | | |

## Hallazgos

| ID | Hallazgo | Fuentes | Peldaño | Confianza |
| --- | --- | --- | --- | --- |
| <por completar: H-COM-1> | | | | |

## Intentos anteriores

Qué se buscó (productos cerrados, post-mortems, lanzamientos abandonados) y qué apareció, registrado con `producto.py intento`.

<por completar: resultado de la búsqueda y en qué se parece o no a esta idea>

## Cobertura

Fuentes de cada mercado y cada tienda del objetivo, o el vacío registrado con su motivo (`producto.py vacio`). Un vacío por límite de las herramientas se dice así, no como falta de evidencia.

<por completar: la salida de `producto.py cobertura --linea competencia`>

## ⚠ Sin evidencia

- <por completar: lo que se afirma sin fuente, o "nada">

## Para el caso de la oportunidad

- <por completar: lo que la 1f y la 2a tienen que saber; los huecos donde atacar>
