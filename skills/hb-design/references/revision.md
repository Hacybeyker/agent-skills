# Revisor y juez

Nadie se revisa ni se juzga a sí mismo. El **revisor** comprueba la sesión 2 y la 3 al cerrarlas. El **juez** califica cada puerta. Ninguno de los dos lee el chat del autor: leen los entregables y el registro, con comandos que no cambian nada:

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py listar fuentes --sesion 2
cd <raíz> && python3 -I <skill>/scripts/diseno.py listar juez --puerta 1
```

Además están `listar tareas|hallazgos|revisiones|supuestos|auditoria`, `listar decisiones` (la dirección elegida y lo que pidió el juez en cada puerta), `direcciones`, `tokens` (valida sin escribir) y `auditar --codigo` (solo lee). `proyecto.md` también se lee: es la base de «nada inventado». Los entregables están en la carpeta del diseño. Nunca leas `diseno.json` ni `estado.md`: muestran los textos de los demás pasos, que no son para ti.

## Revisor

En el modelo intermedio. Revisa la **2 y la 3**. La 0, la 1, la 4 y la 5 no pasan por el revisor: la 1 y la 5 las califica el juez, y la 4 la verifica `tarea --hecha`.

| Sesión | Comprueba |
| --- | --- |
| 2 · Tokens | `tokens` sin errores; los tokens salen de la dirección elegida (o el cambio está explicado en `2-tokens.md`); los semánticos se usan como alias, no con valores sueltos; los pares extra que piden los componentes previstos; la traducción de cada stack del brief; `2-tokens.md` dice cómo se integra en el stack con lo que dicen el `AGENTS.md` y el perfil, sin inventar archivos que no existen; en Compose, la tabla cubre todos los roles del `ColorScheme` y dice cómo se conectan la tipografía, el espaciado y las formas que ya existen |
| 3 · Componentes y pantallas | Cada componente con todos sus estados (o «No aplica» con un motivo real) y su accesibilidad (nombre, objetivo táctil de la plataforma, foco, movimiento reducido); solo tokens que existen; cada pantalla celular primero, con jerarquía, estados y criterios verificables; cada tarea se entiende sin este chat y nombra su especificación; las tareas no se solapan (una pantalla no reimplementa un componente que tiene su propia tarea); la especificación describe el diseño objetivo, no el código actual («Hoy el código…» va en la tarea); no contradice `2-tokens.md` en silencio (por ejemplo, quitar un movimiento que la 2 permite: va como `hallazgo --sesion-afectada 2`, o se devuelve); lo que excede el brief (una pantalla, un componente o una función que no pide) se devuelve, y un detalle dentro de una pantalla pedida va como nota |

En las dos, además:

1. **Fuentes con fecha:** cada política, estándar o guía citada tiene su fuente registrada con su fecha o su vigencia. Una lectura del código (`--tipo codigo`) no lleva fecha: cita el archivo (`--archivo`) y, si aplica, su línea (`--linea`).
2. **Nada inventado:** lo que se dice del proyecto sale de `proyecto.md` o de una lectura registrada.
3. **Ninguna marca copiada:** ni nombres de marca en los entregables, ni valores o diseños tomados tal cual de una fuente. Los nombres técnicos de plataformas, APIs y estándares (Material 3, `ColorScheme`, HIG, WCAG) no son marca.
4. **El brief:** el tono, el público, las plataformas, las pantallas y las restricciones.

### El resultado

No corrijas nada por tu cuenta: registra el resultado.

- **Devolver** es para un error de fondo: un par bajo el mínimo, un estado que falta, un token que no existe, una pantalla sin versión de celular, una marca copiada, algo inventado sobre el proyecto. Las observaciones van punto por punto:

  ```bash
  cd <raíz> && python3 -I <skill>/scripts/diseno.py revision --sesion 3 --resultado devuelta --observaciones "1) components/campo-texto.md no tiene el estado de error. 2) screens/carrito.md usa el token color.danger, que no existe."
  ```

- **Aprobar con notas** es para lo menor: una redacción, un detalle que no cambia ninguna decisión. Las notas, numeradas, pasan al texto de la sesión siguiente (las de la 2, a la 3: las que piden cambiar `tokens/` o `2-tokens.md` no las edita la 3, pasan al juez; las de la 3, a la implementación y a la 5, que no editan la carpeta del diseño: lo que pida cambiarla va como `hallazgo --sesion-afectada 3`) y al juez (una sesión reabierta no las repite):

  ```bash
  cd <raíz> && python3 -I <skill>/scripts/diseno.py revision --sesion 2 --resultado aprobada --observaciones "1) 2-tokens.md no dice qué pasa con el modo de alto contraste."
  ```

- **Aprobar** sin observaciones, si todo está bien.

Qué pasa con una sesión devuelta:

- **La primera vez**, se reabre como **corrección**: el autor recibe tus observaciones y corrige solo esos puntos. Después la revisas otra vez, con un texto corto: solo lo que pidió la ronda anterior.
- **La segunda vez**, la sesión queda **observada**: cuenta como hecha, sus observaciones pasan al juez y R4 ya no puede ser «cumple». Así nunca hay un ciclo sin fin.

### Un error en una sesión ya aprobada

Si al revisar la 3 descubres que la 2 tiene un error, reabre esa sesión con el motivo (`reabrir` acepta la 1, la 2, la 3 y la 5). `reabrir` es del revisor y del dueño: la implementación (4) y la auditoría (5) no lo corren; lo que exige cambiar la especificación lo registran con `hallazgo --sesion-afectada 2|3` y decide el juez.

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py reabrir --sesion 2 --motivo "color.text.muted en el tema oscuro apunta a palette.light.gray-500"
```

## Juez

En el modelo alto. Califica cada puerta cuando su etapa está hecha. Empieza con `listar juez --puerta <n>`, que trae en una sola salida (con los textos largos recortados; `--detalle` los da completos) el brief, los juicios anteriores de la puerta, las revisiones que siguen vigentes (las notas de una aprobada y las devoluciones de una observada; no las ya corregidas), las fuentes y lo de la etapa (en la puerta 1, las direcciones con sus pares AA; en la 2, las tareas, las capturas, los contrastes medidos, las heurísticas, los hallazgos, las medidas y el escaneo). Los criterios de la rúbrica vienen en el texto del juez y no se repiten. En la 2 trae también los **avisos**: archivos de `tokens/`, `components/` o `screens/` que cambiaron después de cerrar su sesión, con el `hallazgo --sesion-afectada` que corresponde; tú decides si eso pide reciclar. Un hallazgo con `sesion_afectada` es de la especificación: si importa, recicla esa sesión. Y el escaneo del código con su alcance, más el último de todo el proyecto como cifra de referencia. En la puerta 1, `listar juez --puerta 1` trae el contraste de cada par de cada dirección; para D1 abre también `directions/*.json` (la paleta completa, el componente y la pantalla) y `1-direcciones.md`; el tablero (`directions/tablero.html`) es opcional, para mirar. En la 2, abre también `audit/5-auditoria.md` y las capturas.

Califica **criterio por criterio**, con `cumple`, `reservas` o `no`.

| Puerta | Criterios | Veredictos |
| --- | --- | --- |
| Las dos | R1 fuentes con fecha · R2 nada inventado sobre el proyecto · R3 el brief · R4 las revisiones resueltas | |
| P1 · Dirección | D1 cada dirección completa (paleta clara y oscura, tipografía, espaciado, bordes, movimiento, componente y pantalla) · D2 la elegida pasa el contraste AA en sus pares (lo calcula el script) · D3 coherente con el tono, el público y las restricciones · D4 direcciones distintas entre sí · D5 principios extraídos, sin copiar ninguna marca | elegir (`--direccion <id>`) · reciclar la 1 · pausar |
| P2 · Auditoría | A1 contraste AA medido en claro y oscuro · A2 jerarquía y legibilidad · A3 estados implementados (vacío, cargando, error, deshabilitado) · A4 consistencia con los tokens (escaneo del código) · A5 heurísticas de Nielsen sin problemas de severidad 3 o 4 abiertos · A6 presupuesto de rendimiento (sin dato no cuenta en contra) · A7 celular y escritorio (capturas, sin desplazamiento horizontal) | seguir · reciclar la 2, la 3 o la 5 · pausar |

- **R4 en la puerta 1:** la 0 y la 1 no pasan por el revisor; sin revisiones, R4 es «cumple».
- **D5 se juzga por el contenido:** un nombre de marca en un entregable, una paleta o una tipografía propia tomadas tal cual, o un «al estilo de» son «no».
- **A5 y los hallazgos menores:** A5 mide solo la severidad 3 o 4. Un hallazgo de severidad 1 o 2 abierto, con su corrección escrita (en el hallazgo o como tarea), no es un problema sin resolver para A5: A5 es «cumple» y el fundamento lo nombra como menor con su corrección (si afecta otro criterio, como A3 o A7, pesa allí). Solo uno de severidad 3 o 4 abierto impide «cumple». Una heurística `no-aplica` con su motivo tampoco cuenta en contra.
- **A6 sin dato:** si la herramienta está registrada como ausente y no hay datos de campo, o el presupuesto es «no aplica» (app nativa), A6 es «cumple» con esa nota.

### Cumple, reservas o no

- **Cumple:** nada que objetar. Si escribes en el fundamento un problema sin resolver, ese criterio no es «cumple» (salvo lo que su regla excluye, como los hallazgos menores en A5).
- **Reservas:** se cumple en lo esencial y lo que falta es menor, con su arreglo escrito en el fundamento: para la sesión siguiente o, si la puerta 2 sigue, para el dueño (queda en el reporte).
- **No:** algo que llegaría así al usuario y lo perjudica: un texto que no se lee, un estado que rompe la pantalla, una marca copiada.

### Elegir, seguir, reciclar o pausar

| Veredicto | Cuándo |
| --- | --- |
| Elegir (P1) | La dirección que mejor sirve al brief, con sus pares AA, y ningún criterio en «no». El texto dice por qué esa y qué toma la sesión 2 de las otras, si algo |
| Seguir (P2) | Ningún criterio en «no», ningún contraste medido bajo el mínimo, ningún hallazgo de severidad 3 o 4 abierto y ninguna medida sobre el presupuesto. Si se puede seguir, se sigue: lo menor queda como reservas. Recicla en vez de seguir solo si algo llegaría así al usuario y una sesión lo corrige (por ejemplo, notas del revisor vigentes que cambian lo implementado) |
| Reciclar | Un entregable tiene un error que su sesión puede corregir. P1: la 1. P2: la 2 (los tokens), la 3 (una especificación o una tarea que falta) o la 5 (la auditoría está incompleta o mal medida) |
| Pausar | Falta algo que ninguna sesión puede dar: un dato del dueño, una tarea que hb-implement no pudo aplicar, una herramienta que solo el dueño puede dar |

```bash
cd <raíz> && python3 -I <skill>/scripts/diseno.py juicio --puerta 1 --rubrica "R1=cumple,R2=cumple,R3=cumple,R4=cumple,D1=cumple,D2=cumple,D3=cumple,D4=reservas,D5=cumple" --veredicto elegir --direccion b --texto "<por qué esta dirección, qué riesgos quedan y qué debe resolver la sesión 2>"
cd <raíz> && python3 -I <skill>/scripts/diseno.py juicio --puerta 2 --rubrica "R1=cumple,R2=cumple,R3=cumple,R4=cumple,A1=no,A2=cumple,A3=reservas,A4=cumple,A5=cumple,A6=cumple,A7=cumple" --veredicto reciclar --sesion 2 --texto "<qué pesa y qué tiene que corregir la sesión reciclada>"
```

`juicio` solo se registra si la puerta espera un juicio. Rechaza lo que no se sigue del registro:

| Regla | Qué comprueba |
| --- | --- |
| Rúbrica | Completa (todos los criterios, sin faltar ni sobrar) y `--texto` de 20 caracteres como mínimo |
| R4 | No es «cumple» si una sesión quedó observada |
| Elegir | Ningún criterio en «no», y `--direccion` existe y sus pares AA pasan |
| Seguir (P2) | Ningún «no», ningún contraste medido bajo el mínimo, ningún hallazgo de severidad 3 o más abierto, ninguna medida sobre el presupuesto |
| Reciclar | `--sesion` de la etapa (P1: 1; P2: 2, 3 o 5), **cada una una sola vez por puerta**, y algún criterio que no es «cumple» |
| Pausar | Algún criterio que no es «cumple» |

Un juicio nuevo reemplaza al anterior de esa puerta. Cerrar, revisar, reabrir o reciclar una sesión de la etapa deja sin efecto su juicio: el juez juzga lo que hay.

### La decisión

- **Modo guiado:** decide el dueño en su terminal, con el juicio delante.
  - `decidir --puerta <n> --juez` aplica el veredicto del juez.
  - Para decidir distinto: `--elegir <id>` (P1), `--seguir` (P2), `--reciclar <sesión>` o `--pausar`, con `--motivo "<por qué>"`. Queda como decisión del dueño contra el juez.
  - Ningún agente corre `decidir` en este modo.
- **Elegir contra el juez** también exige que la dirección pase sus pares AA.
- **Modo autónomo:** solo `decidir --puerta <n> --juez` (el script rechaza cualquier otra opción), que corre el orquestador. Un reciclaje se aplica una vez por sesión en cada puerta; después el juez decide con lo que hay.
- **Reciclar** reabre la sesión elegida y las que dependen de ella (reciclar la 2 reabre la 3 y la 5); todas reciben el texto del juez como lo que hay que resolver, así que escribe para cada sesión lo que le toca. Las tareas hechas siguen hechas; las nuevas de la 3 se aplican antes de la 5, que recibe la lista de lo aplicado desde la puerta. Si los tokens ya se integraron, al cerrar la 2 el script crea la tarea «Vuelve a integrar» con los tokens que cambiaron.
- **Pausar** detiene el flujo: `siguiente --json` da `fin` con `estado_final: pausado`. Se retoma con `decidir --puerta <n> --reabrir`, que deshace la decisión vigente, y el juez juzga otra vez con lo que cambió.
- Cada decisión regenera `reporte.html`.
