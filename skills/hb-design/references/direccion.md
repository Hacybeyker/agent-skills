# Dirección visual (sesión 1)

**Director de arte**, en el modelo alto. Propone **2 o 3 direcciones distintas**, cada una completa y comparable, para que la puerta 1 elija una con argumentos. No pasa por el revisor: la califica el juez en la puerta 1.

Lee primero el brief en `proyecto.md` (producto, público, tono, referencias, plataformas, pantallas y restricciones).

## 1 · Principios de las fuentes

Elige de 2 a 4 fuentes del catálogo ([fuentes.md](fuentes.md)) según las plataformas y el tipo de producto: por ejemplo, la guía de la plataforma (Material Design 3 para Android, Apple HIG para iOS) y un sistema que trate bien lo que el producto necesita (formularios, datos, estados vacíos). Lee **la página concreta** que sostiene cada principio, no la portada, y regístrala:

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py fuente --sesion 1 --tipo principios --url "<url de la página>" --titulo "<título>" --vigencia "vigente al AAAA-MM-DD" --resumen "<el principio, con sus condiciones, en 3 líneas como máximo>"
```

Los estándares (WCAG 2.2, DTCG) van con `--tipo oficial` y su fecha ([estandares.md](estandares.md)). Una referencia del dueño que se estudió va con `--tipo referencia`. Una fuente mal registrada se corrige con `fuente --id S-… --resumen "…"` (`--sesion` es por defecto la abierta).

### Extraer, nunca copiar

Un principio es un **criterio** que se puede aplicar con valores propios:

| Se extrae (principio) | Nunca se copia |
| --- | --- |
| «Un solo color para la acción principal; el resto, neutros» | La paleta de esa marca |
| «Los títulos se distinguen por tamaño antes que por color» | Su tipografía propia o su escala exacta |
| «Los objetivos táctiles miden al menos 48×48 dp» | El diseño de sus botones |
| «Los roles de color van en pares con su color de texto encima» | Sus nombres de marca o sus tokens |
| «Los estados vacíos explican qué falta y ofrecen la acción» | Sus ilustraciones, íconos o textos |

En `principios` de cada dirección y en `1-direcciones.md` va el principio con el ID de su fuente (`"S-2: jerarquía por tamaño antes que por color"`). **Ningún entregable nombra una marca:** la fuente se nombra solo en el registro. Los nombres técnicos de plataformas, APIs y estándares (Android, iOS, Material 3, `ColorScheme`, HIG, WCAG) sí van: lo que no va es una marca como referencia de estilo ni su identidad. Si el dueño dio una referencia, se anota qué principio se tomó de ella, nunca «al estilo de».

## 2 · Las direcciones

Cada dirección es un archivo `directions/<id>.json` (`a`, `b` y, si hace falta, `c`), con este formato (el ejemplo completo, para un producto inventado, está en [direccion.json](../assets/plantillas/direccion.json)):

| Campo | Qué lleva |
| --- | --- |
| `id`, `nombre`, `idea` | El ID, un nombre corto propio y una frase: qué sensación busca y para quién |
| `principios` | Los principios extraídos, cada uno con su `S-…` |
| `paleta.claro` y `paleta.oscuro` | Los mismos 11 roles en cada tema: `fondo`, `superficie`, `texto`, `texto-suave`, `primario`, `sobre-primario`, `acento`, `borde`, `error`, `exito`, `foco` (`#rrggbb`) |
| `tipografia` | `titulos` y `texto` (pilas de familias con su respaldo genérico), `base` (px), `razon` de la escala, `pesos` e `interlineado` |
| `espaciado` | `base` (px): todo el espaciado sale en múltiplos |
| `bordes` | `radios` (px) y `grosor` |
| `movimiento` | `duraciones` (ms), `curva` (cubic-bezier de 4 números) y `reducido`: qué pasa con `prefers-reduced-motion` |
| `componente` | El componente de muestra: `nombre` y `texto` |
| `pantalla` | La pantalla de ejemplo: `titulo`, `texto`, `accion` y `elementos` |
| `objetivo_tactil` | Opcional: el tamaño mínimo de lo que se toca, con su unidad (`"48dp"`, `"44pt"`, `"24px"`); el tablero lo muestra y `direcciones` avisa si baja de 24 (WCAG 2.5.8) |

### Distintas de verdad (D4)

Dos direcciones que solo cambian el color primario son una sola. Cada una se distingue en **al menos dos ejes**:

- **Color:** cálido o frío, saturado o neutro, un acento o varios.
- **Tipografía:** la razón de la escala (más contraste entre títulos y texto, o menos), los pesos, una familia con serifa o sin ella.
- **Densidad:** la base del espaciado y el interlineado (compacta para datos, amplia para lectura).
- **Forma:** los radios (rectos, suaves o redondos) y el grosor del borde.
- **Movimiento:** rápido y sobrio, o más expresivo (siempre con su versión reducida).

Las tres responden al mismo brief: ninguna ignora el tono, el público ni las restricciones (D3). Si el brief trae colores o un logotipo que no se cambian, todas los respetan.

### Tipografía con licencia

Las familias son las del sistema o una con licencia abierta verificada y registrada (`fuente --tipo referencia` con la página de su licencia). Nunca la tipografía propia de una marca. Cada pila termina con su respaldo genérico (`system-ui, sans-serif`).

### Calcular, no estimar

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py contraste --colores "#55524d" "#ffffff"
cd <raíz> && python3 -I <skill>/scripts/diseno.py escala --tipo --base 16 --razon 1.25
cd <raíz> && python3 -I <skill>/scripts/diseno.py escala --espacio --base 4
```

El script calcula en cada tema estos pares (mínimo entre paréntesis): texto/fondo (4.5) · texto/superficie (4.5) · texto-suave/fondo (4.5) · sobre-primario/primario (4.5) · error/fondo (4.5) · primario/fondo (3) · borde/fondo (3) · foco/fondo (3) · foco/superficie (3) · acento/fondo (3). También avisa (⚠) si primario y error, éxito y error o éxito y primario quedan casi iguales: un estado tiene que distinguirse a la vista. Los mínimos son los de WCAG 2.2 para texto (1.4.3) y para componentes y estados (1.4.11) ([estandares.md](estandares.md#wcag-22)). Ajusta el color hasta que pase: **cada dirección pasa sus pares**, no solo la que crees que ganará (la elegida tiene que pasarlos para D2).

## 3 · Validar y el tablero

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py direcciones
cd <raíz> && python3 -I <skill>/scripts/diseno.py tablero
```

`direcciones` valida los campos, los colores y los pares AA de cada tema, y lista el resumen con el contraste de cada par en cada tema (una línea por par y tema; `--json` para leerlo como datos). `tablero` escribe `directions/tablero.html`: cada dirección en una columna, con la paleta y su contraste, la tipografía, el espaciado, los bordes, el movimiento (con `prefers-reduced-motion`), el componente en sus estados y la pantalla de ejemplo en claro y oscuro. Es lo que mira el dueño en la puerta 1; nunca se edita a mano (si falta, lo genera `cerrar`).

## 4 · `1-direcciones.md`

Completa la plantilla ([1-direcciones.md](../assets/plantillas/1-direcciones.md)): los principios extraídos con sus fuentes, el porqué de cada dirección frente al brief, en qué se distinguen, sus riesgos y lo que respeta de las restricciones. Sin marcas `<por completar: …>`.

## 5 · Cerrar

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py cerrar --sesion 1
```

Exige 2 o 3 direcciones válidas, `1-direcciones.md` completo, al menos una fuente de principios y el tablero. Después viene la **puerta 1**.

## Puerta 1 · Elegir la dirección

El juez la califica con R1–R4 y D1–D5 ([revision.md](revision.md#juez)) y propone `elegir` (con la dirección), `reciclar` la 1 o `pausar`.

- **Modo guiado:** decide el dueño en su terminal, con el tablero y el juicio delante: `decidir --puerta 1 --juez` aplica el veredicto; `decidir --puerta 1 --elegir <id> --motivo "…"` elige otra, siempre que pase sus pares AA.
- **Modo autónomo:** el orquestador corre `decidir --puerta 1 --juez`; en este modo `decidir` no acepta otra opción.
- **Reciclar la 1** la reabre con el texto del juez: se corrige lo que pidió (una dirección incompleta, dos que se parecen, un principio copiado) sin rehacer lo que estaba bien.

Con la dirección elegida, la sesión 2 parte los tokens de ella con `tokens --semilla` ([tokens.md](tokens.md)).
