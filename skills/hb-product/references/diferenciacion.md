# Valor agregado (sesión 2a)

La hace el **diseñador de producto con el jefe de producto**, después de la puerta 1: primero se entienden el problema y el mercado, después se diseña. La pregunta es **¿qué hace que esta app valga la pena?** El valor agregado se diseña sobre el recorrido completo del usuario, no solo sobre las quejas. Saturado no es lo mismo que cerrado.

## Presupuesto y lista de tareas

**Cuándo:** con la puerta 1 decidida como «seguir» (antes, `diferenciador` se niega). **Presupuesto:** 15 búsquedas y 10 lecturas (20 y 12 en una idea nueva); casi todo sale de lo ya registrado. Lo nuevo va en la línea `diferenciacion` (`S-DIF-…`, `H-DIF-…`).

1. Primera línea: `Sesión 2a · Valor agregado · Diseñador de producto (<motivo>)`.
2. `producto.py estado`, `tipo` y `matriz`. Lee `00-idea.md` (el encargo y las ventajas del dueño), `01-sintesis.md`, `competencia.md` y `voz-del-usuario.md`.
3. Dibuja el recorrido del usuario (antes, durante y después del uso) y sus momentos emocionales en `02-valor.md`.
4. Recorre las siete fuentes del valor agregado (abajo) y anota qué sale de cada una, o «nada».
5. Arma el cuadro ERRC, la clasificación Kano y el mapa de posicionamiento.
6. Registra cada diferenciador con `producto.py diferenciador`: con evidencia o como apuesta de diseño, con su `--origen`. Marca las fallas básicas con `--basica` y elige el principal.
7. Compara los que importan con el rival (`frente`): es insumo del posicionamiento de la 2b.
8. Cada hallazgo nuevo lleva `--implica` o `--sin-implicacion`. Si te falta un dato, no te detengas: anótalo como supuesto en el entregable.
9. Completa `02-valor.md` y `producto.py cerrar --sesion 2a --busquedas <n> --lecturas <n>` (lo de **esta pasada**). No cierra sin al menos un diferenciador o una apuesta registrados. Después la revisa el revisor ([equipo.md](equipo.md)).

En una idea migrada de 0.2.0, los diferenciadores de la antigua 1g siguen registrados: son el insumo de esta sesión.

## Las fuentes del valor agregado (`--origen`)

Las quejas son una fuente más, no la única. El ejemplo es inventado: una app para preparar un examen.

| `--origen` | Qué se busca | Ejemplo |
| --- | --- | --- |
| `recorrido` | Pasos antes, durante y después del uso que nadie acompaña | Registrar la fecha del examen y armar el plan de repaso hasta ese día |
| `momento` | Alegría, ansiedad o alivio, y qué hace la app en cada uno | Aliento la víspera; felicitar después de aprobar |
| `sin-competencia` | Lo que ninguna app tiene: las columnas vacías de la matriz de la 1a | Explicar cada respuesta con su fuente oficial |
| `queja` | Lo que molesta de lo que hay (1b) | Los anuncios cortan la práctica; el progreso se pierde |
| `otra-categoria` | Patrones probados en apps de otras categorías | Rachas y recordatorios de las apps de idiomas |
| `segmento` | Mercados, idiomas o perfiles sin una buena opción | Un país donde ninguna app tiene el temario local |
| `ventaja` | Lo que el dueño tiene y otros no (`encargo --ventajas`) | Una comunidad propia donde anunciar la app |

## Dos tipos de diferenciador

- **Con evidencia** (`--hallazgos`): lo sostienen hallazgos (quejas, la matriz, análogos). El script calcula su estado: **con evidencia** si sus hallazgos están en confianza media o alta, y **con evidencia en confianza baja** si no. La confianza baja no lo descarta: dice cuánto se sabe.
- **Apuesta de diseño** (`--apuesta --metrica --umbral`): nadie lo pidió todavía porque ninguna app lo tiene. Lleva su métrica, su umbral y sus semanas, y se mide después del lanzamiento. Si cuesta poco construirla, su riesgo es bajo.

**Proponer se puede; afirmar que los usuarios lo piden, no.** Sin `--hallazgos` ni `--apuesta`, el script rechaza el diferenciador. Una apuesta no se presenta como un pedido de los usuarios.

```bash
python3 -I <skill>/scripts/producto.py diferenciador --origen queja --vector anuncios \
  --texto "Sin anuncios durante la práctica: solo al terminar cada bloque" --hallazgos H-VOZ-2,H-COM-3 \
  --se-ve ficha --copiable media --motivo "Les cuesta impresiones a quienes viven de los anuncios" --semanas 1
```

Siempre van `--origen`, `--texto`, `--se-ve ficha|uso`, `--copiable baja|media|alta`, `--motivo` (por qué es fácil o difícil de copiar) y `--semanas`. `--vector` es opcional (abajo).

### Ejemplo: el acompañamiento hasta el examen

Ninguna app de la categoría acompaña el recorrido completo. Son apuestas de diseño, cada una con su métrica:

| Apuesta | `--origen` | Métrica | Umbral |
| --- | --- | --- | --- |
| Registrar la fecha del examen y armar el plan | `recorrido` | Usuarios nuevos que registran la fecha | 40 % en la primera semana |
| Recordatorios de repaso según los días que faltan | `otra-categoria` | Usuarios con 3 sesiones o más por semana | 25 % a los 30 días |
| Aliento la víspera del examen | `momento` | Aperturas del aviso de la víspera | 50 % |
| Preguntar cómo le fue y reprogramar si no aprobó | `recorrido` | Respuestas al aviso del día siguiente | 30 % |
| Felicitar y pedir la reseña después de aprobar | `momento` | Reseñas nuevas por cada 100 que aprueban | 5 o más |

```bash
python3 -I <skill>/scripts/producto.py diferenciador --apuesta --origen momento \
  --texto "Felicitar y pedir la reseña justo después de aprobar" \
  --metrica "Reseñas nuevas por cada 100 usuarios que dicen haber aprobado" --umbral "5 o más a los 60 días" \
  --se-ve uso --copiable alta --motivo "Es un aviso: cualquiera lo agrega" --semanas 0.5
```

El momento de pedir la reseña es también donde la 2b puede ubicar una propina ([ingresos.md](ingresos.md)).

## Las fallas básicas de los competidores (`--basica`)

Lo que los competidores hacen mal en lo básico (Kano: básicas) entra al MVP: la app es mejor desde el primer día, aunque sea fácil de copiar. Se registra con `--basica`, con su evidencia. Entra al PRD, pero no suma a la nota del valor agregado: no distingue, iguala lo que debería existir.

## La comparación con el rival (`frente`)

Es **informativa**: sirve para el posicionamiento de la 2b, no para descartar. El rival por defecto es la alternativa gratis más fuerte que marcó la 1a; con `--rival C-…`, cualquier fila de la matriz.

```bash
python3 -I <skill>/scripts/producto.py frente --id D-1 --rival C-2 --resultado supera|iguala|no \
  --hallazgos H-VOZ-2 --texto "En qué lo supera o lo iguala, en una frase"
```

Cada comparación cita sus hallazgos. **Igualar es paridad y no descarta:** si es una falla básica de los competidores, va al MVP con `--basica`, y la posición la dan el valor agregado y el canal. No hace falta comparar todos los diferenciadores para cerrar la sesión.

## Vectores (`--vector`, opcional)

Clasifican el diferenciador para el mapa y el reporte: `usabilidad`, `rendimiento`, `precio`, `anuncios`, `funcionalidades`, `idioma`, `privacidad`, `sin-conexion`, `accesibilidad`, `diseno`, `segmento` y `plataforma`. **La distribución no es un vector** (`--vector distribucion` se rechaza): salir arriba en las búsquedas de un país o un idioma desatendido (en las tiendas o, en la web, en Google) es el canal, y lo trabaja la 2b ([estrategia.md](estrategia.md)).

## Herramientas estándar

- **Cuadro ERRC** (océano azul): qué **eliminar**, **reducir**, **aumentar** y **crear** respecto de la competencia. Obliga a decidir también qué no hacer.
- **Modelo Kano:** lo **básico** (sin eso la app no compite: va al MVP), lo que **suma** (más es mejor) y lo que **sorprende** (un diferenciador fuerte).
- **Mapa de posicionamiento:** dos ejes que le importan al usuario, los competidores ubicados y el lugar libre. Si no hay lugar libre, se dice.

## Dónde se ve y copiabilidad

- **`--se-ve ficha`:** se nota en la ficha de la tienda (precio, idioma, sin anuncios, diseño) y consigue descargas. **`--se-ve uso`:** se nota al usarla (rendimiento, el acompañamiento) y consigue retención y reseñas. Lo ideal es tener de los dos.
- **`--copiable`** con `--motivo`: uno fácil de copiar sirve para entrar, pero no sostiene la posición. Fácil de copiar **no descarta**: pesa solo en la nota.

## La nota del valor agregado

`producto.py diferenciador` (sin opciones) y `cerrar --sesion 2a` la imprimen. Sirve para **ordenar la cartera en la puerta 2; nunca descarta**. Cuenta los diferenciadores propios, sin las fallas básicas:

| Nota | Cuándo |
| --- | --- |
| 1 | Ninguno propio: solo lo básico |
| 2 | Solo diferenciadores con evidencia en confianza baja |
| 3 | Al menos uno con evidencia o una apuesta de diseño |
| 4 | Dos o más, y alguno con evidencia o como apuesta |
| 5 | Dos o más, y alguno visible en la ficha y difícil de copiar (`--se-ve ficha --copiable baja`) |

El juez mira además el criterio P2-1: que el valor agregado esté diseñado sobre el recorrido completo ([puertas.md](puertas.md)).

## El diferenciador principal

Sostiene la propuesta de valor de la 2b, el pre-mortem le dedica una hipótesis (la sesión 3) y el PRD lo incluye en el MVP (`trazabilidad` lo comprueba). Puede ser una apuesta. Solo hay uno: `--principal` al registrarlo, o `producto.py principal --id D-2`, reemplaza al anterior.

## Corregir y cambiar

- Con la 2a abierta, `diferenciador --id D-1 [--motivo "…"] [--copiable …] [--se-ve …] [--semanas <n>] [--metrica "…"] [--umbral "…"]` corrige sin cambiar el ID y deja la traza.
- Si cambia lo que el diferenciador es (el texto, el origen o la evidencia), anúlalo (`anular --id D-1 --motivo "…"`) y regístralo de nuevo.
- Con la 2a cerrada, `diferenciador`, `principal`, `frente` y `anular D-…` se niegan: el cambio va como `propuesta --texto "…" --ajustar 2a`, y el juez de la puerta 2 decide si la recicla.

## Diferenciarse no es copiar

Nada de marcas, nombres, textos, íconos, capturas ni diseños de la competencia, ni «como <app>, pero…» en la ficha. Se compite con un valor propio, no con el parecido.
