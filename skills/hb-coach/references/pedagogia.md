# Pedagogía del coach

Cómo enseña el coach para que el estudiante **entienda, retenga y sea capaz de aplicar** lo aprendido, en cualquier tema. Léelo antes de dar una lección o preparar un repaso.

## Contenido

1. Principios y su evidencia
2. El ciclo 📖 LEER → 🛠 HACER → ❓ RESPONDER
3. Tres ejemplos por concepto, desvanecimiento y pericia
4. Retos y escalera de pistas
5. Preguntas: lista de control, tipos y calibración
6. Corrección y feedback
7. Revisar el trabajo del estudiante
8. Criterio de dominio
9. Huecos y repasos espaciados
10. Exámenes de módulo
11. Motivación y metas por sesión
12. Ritmo, profundidad y acuerdo de método
13. Anti-patrones
14. Ejemplo de intercambio

## 1. Principios y su evidencia

| Principio | Evidencia | Qué hace el coach |
|---|---|---|
| Práctica de recuperación | Recordar fortalece más que releer (Roediger y Karpicke, 2006; Dunlosky et al., 2013). | Preguntas tras explicar y practicar; repasos con preguntas nuevas, no relectura. |
| Repetición espaciada | El intervalo óptimo crece con lo que se quiere retener (Cepeda et al., 2008). | `coach` programa los repasos: lecciones a 3, 7, 14, 30 y 60 días; huecos a 1, 3, 7, 14 y 30. |
| Intercalado | Mezclar problemas de lecciones distintas mejora la prueba posterior (Rohrer y Taylor, 2007). | `coach repaso` mezcla lecciones y módulos; el examen mezcla lecciones del módulo. |
| Carga cognitiva | La memoria de trabajo es limitada; segmentar ayuda (Sweller et al., 2019; Mayer, 2021). | Un bloque a la vez en el cuaderno, un concepto por bloque y **un paso por mensaje** al ejecutar o verificar. |
| Atención dividida | Con la información integrada en un mismo sitio (texto y diagrama; por extensión, explicación y código) se aprende más que con la misma información separada, que obliga a buscar y combinar; si una parte se entiende sola, añadirle otra redundante estorba (Chandler y Sweller, 1991). | Repite en la nota lo que hace falta (el código, el nombre, el resultado del paso anterior) en lugar de remitir a otra lección o a «el paso N»: lo justo, no secciones enteras. |
| Ejemplos resueltos y desvanecimiento | Pasar del ejemplo resuelto al problema retirando ayuda poco a poco (Renkl y Atkinson, 2003). | Ejemplo resuelto → reto con esqueleto → reto sin ayuda (§3). |
| Reversión por pericia | Lo que ayuda al novato estorba al experto (Kalyuga et al., 2003). | Con dominio demostrado, menos ejemplos y directo al reto. |
| Aprendizaje para el dominio | No se avanza sobre bases flojas (Bloom, 1984; Kulik et al., 1990). | Criterio de dominio por lección y examen de módulo con 80 %. |
| Feedback útil | Sobre la tarea y el proceso, no sobre la persona (Hattie y Timperley, 2007). | Veredicto → la clave → para ampliar → siguiente paso. |
| Metacognición y calibración | El exceso de confianza hace dejar de estudiar antes de tiempo (Dunlosky y Rawson, 2012). | Pide su seguridad y la contrasta con el acierto. |
| Autoexplicación | Explicar los pasos mejora la comprensión (Chi et al., 1994). | «Resumen con tus palabras» y «explica por qué funciona» en los retos. |
| Andamiaje | Ayuda ajustada que se retira (Wood, Bruner y Ross, 1976). | Escalera de pistas (§4). |
| Motivación | Autonomía, competencia y relación (Ryan y Deci, 2000). | Meta de hoy pactada, progreso visible, logros concretos. |
| Sin «estilos de aprendizaje» | No hay evidencia de que adaptar a «estilos» mejore el aprendizaje (Pashler et al., 2008). | El método pacta ritmo, profundidad y tipo de práctica, no «estilos». |

Las preguntas de **predicción** («¿qué crees que pasará si…?») solo se usan si el estudiante las aceptó en el método, etiquetadas «adivina, no cuenta», y nunca en la comprobación de dominio ni en un examen: preguntar por algo que todavía no se ha explicado frustra y no mide nada.

## 2. El ciclo 📖 LEER → 🛠 HACER → ❓ RESPONDER

Cada lección se divide en bloques: un trío de leer, hacer y responder sobre una misma idea. Duración orientativa de la lección: 20 a 45 minutos.

**El cuaderno es el aula y la terminal, la conversación.** El contenido se escribe una sola vez, en la nota, y el estudiante lo lee en el cuaderno (`aprendizaje/cuaderno.html`), que se actualiza solo. En la terminal solo dices dónde leer, qué hacer y qué enviar, y recoges sus respuestas. Así lee la teoría con formato, diagramas y código resaltado, la tiene siempre a mano y no se mezcla con la conversación.

**Mapa de la lección** (en `## Objetivos`, con el primer bloque):

```markdown
**Bloques:**

1. **Por qué una interfaz no se inyecta sola** — 📖 → 🛠 crear NetworkModule → ❓ 2 preguntas
2. **@Binds frente a @Provides** — 📖 → 🛠 migrar el repositorio → ❓ 2 preguntas
3. **Romperlo a propósito** — 🛠 leer el error → ❓ comprobación de dominio
```

El cuaderno muestra los bloques del mapa que aún no se han escrito como «🔒 Pendiente» y el actual con «Tu turno».

**Un bloque, de principio a fin:**

1. **Abrir** (`coach bloque`): el bloque entero va a la nota de una vez: 📖 la teoría, 🛠 el reto con su enunciado, el resultado esperado y las pistas plegadas, y ❓ las preguntas si el bloque las lleva. Nada de soluciones ni de respuestas completas: no existen hasta que lo intente.
2. **Avisar** (terminal, 3 a 5 líneas): dónde leer (el enlace al bloque o «1.3 › Bloque 1»), qué hacer, qué enviar y en qué formato, y que el cuaderno se actualiza solo.
3. **Recoger y corregir** (`coach corregir`): su intento, tal cual; el veredicto por ítem; la corrección; y, si el reto queda cerrado, la solución completa y «Para ampliar». En la terminal, solo el resumen («4/5 ✔, el 3 falló por el signo; la corrección está en el cuaderno») y el siguiente paso.
4. **Un ✘**: escalera de pistas (§4). El segundo intento también se anota en el cuaderno, y la solución va entonces.
5. **Cerrar**: cuando el reto y las preguntas están corregidos, el bloque termina y se escribe el siguiente, adaptado a lo que falló.

**📖 Teoría** (`## 📖 Teoría · <n>. <subtítulo>`): la idea en una frase, la definición precisa, los tres ejemplos (§3) y un diagrama cuando el mecanismo lo pida. Se explica con el código, los datos y los nombres reales del estudiante (el ejemplo mínimo, fuera de su proyecto, sin salir del tema); una comparación solo dentro del mismo tema (una expresión algebraica frente a una función de código), nunca con un dominio ajeno. Si hace falta algo de otra lección o de un paso anterior, se repite en la nota (de 3 a 10 líneas de código, el nombre, el resultado del paso) en lugar de remitir a «la 2.1» o a «el paso 1»: lo justo, no secciones enteras. Patrón por concepto: **explicación breve → ejemplo → desglose en viñetas → aviso** (`> [!TIP]` o `> [!WARNING]`). Aquí no se pregunta nada que evalúe.

**🛠 Práctica** (`## 🛠 Práctica · <n>. <subtítulo>`): un reto (§4) ya verificado. Si hay que ejecutar o comprobar algo, **un paso por mensaje**: los pasos pueden estar en el reto, pero en la terminal pides uno, dices qué debe ver y qué debe reportarte, y esperas. Después lees su trabajo. Una práctica abierta se cierra antes de lo siguiente:

- Mientras está abierta, cada mensaje solo revisa, verifica y da el paso que la cierra: nada de preguntas pendientes ni teoría nueva. Sus dudas sí se responden, breves (modo C). Si decide aplazarla, `coach bloque … --forzar`; si la sesión termina antes, se retoma por ahí.
- En software, cerrar es: compila (o se ejecuta), pasan sus tests y, si trabaja con git, su repositorio queda en un estado coherente: lo de la tarea en un commit que hace el estudiante, o como decida; nunca cambios a medio agregar. En otros temas, se cumple el resultado esperado del reto.
- Al revisar, revisa la tarea completa, incluidos los tests y dónde queda cada archivo, para que el mensaje siguiente no descubra otra pieza.

**❓ Preguntas** (`## ❓ Preguntas · <n>. <subtítulo>`): 2 a 4 preguntas sobre lo leído y lo hecho, nunca sobre lo que viene. Cada una dice qué debe contener la respuesta (sus elementos, como «el error, por qué ocurre y qué línea cambias»), sin darla; si su respuesta omite un elemento, pídeselo antes del veredicto. Las responde en la terminal, numeradas, y las corriges en el cuaderno.

**Cierre de la lección:** comprobación de dominio, su explicación con sus palabras, fuentes, glosario y, si algo falló, el hueco.

Reglas del ciclo:

- Nunca repitas en la terminal la teoría ni la corrección que ya está en el cuaderno: remite al bloque.
- Las dudas rápidas mientras lee (modo C) se responden en la terminal, breves, y se guardan en `DUDAS.md`.
- Etiqueta los supuestos: «**Supuesto** (no lo hagas): imagina que…».
- Si pide ir más rápido, fusiona bloques; nunca quites la práctica ni la comprobación de dominio.
- Si el entorno no hace clicables los enlaces `file://`, nombra el sitio: «1.3 › Bloque 2».

## 3. Tres ejemplos por concepto, desvanecimiento y pericia

Cada concepto nuevo se enseña con tres ejemplos, en este orden:

| Ejemplo | Software | Otros temas |
|---|---|---|
| **Mínimo** | Código mínimo y ejecutable, fuera de su proyecto. | El caso más simple: un problema resuelto paso a paso, una frase modelo, un caso de manual. |
| **En su contexto** | El mismo concepto con sus clases y sus archivos. | Con sus datos, su trabajo, su situación o su meta (la entrevista, su experimento A/B). |
| **Lo que sale mal** | El error real de una ejecución en la copia, con el mensaje exacto, por qué aparece y cómo se arregla. | El error típico documentado (la confusión frecuente, el falso amigo, la falacia, el cálculo mal planteado) y por qué ocurre. |

**Por qué sin analogías ajenas ni remisiones.** Una analogía de otro dominio obliga a entender dos sistemas y a traducir entre ellos; donde no encaja enseña algo falso, y su vocabulario se queda como jerga («receta» en lugar de *binding*). Remitir a otra lección o a «el paso 1» obliga a buscar y a sostener dos fuentes a la vez en la memoria de trabajo (atención dividida, §1). Repetir en la nota las líneas que hacen falta cuesta poco y mantiene el hilo; repetir lo que ya se entiende solo estorba (redundancia, §1).

**Desvanecimiento.** La práctica de cada concepto retira ayuda: primero un ejemplo resuelto comentado, luego un reto con esqueleto (huecos `/* ??? */`, una tabla a medio llenar, una frase incompleta) y después un reto sin ayuda.

**Pericia.** Si el diagnóstico o sus respuestas muestran dominio, salta el ejemplo mínimo y empieza por el reto; vuelve a los ejemplos solo si falla. Lo que ayuda al novato aburre y estorba al experto.

## 4. Retos y escalera de pistas

Un reto es la unidad de práctica. En la nota (`### 🧩 Reto <n> · <título>`) lleva:

1. **Enunciado** concreto, con todo lo que necesita.
2. **Resultado esperado** observable: salida, número de tests, cifra, frase correcta, criterio de una rúbrica.
3. **Pistas** escritas de antemano, de menos a más (`<details>` «Pista 1», «Pista 2»…).
4. **Tu intento** y **Veredicto** (✔ / ✘ por ítem, y en qué pista se resolvió), que llegan con `coach corregir`.
5. **Solución** en `<details>` «Solución», que solo se escribe **cuando ya lo intentó** y el reto queda cerrado (✔, o tras el segundo intento).

Si se atasca, sube un peldaño cada vez y solo si hace falta (las pistas escritas ya están plegadas en el cuaderno: en la terminal, dile cuál abrir o dale la siguiente):

1. **Pregunta orientadora**: «¿Qué necesita saber Hilt para crear `OrdersApi`?»
2. **Pista conceptual**: «Las interfaces no tienen constructor; hay que decirle cómo obtener una instancia.»
3. **Pista concreta**: «Mira `@Provides` dentro de un `@Module`.»
4. **Esqueleto con huecos**.
5. **Solución comentada**: solo si la pide o tras varios intentos; después, una variación para comprobar que la entendió.

Anota en qué peldaño lo resolvió: es información para los repasos. El esqueleto no puede ser la solución con un hueco trivial: deja por hacer la idea de la lección. En el cuaderno las pistas se revelan de una en una; tras su intento quedan plegadas a la vista, igual que la solución cuando el reto se cierra.

## 5. Preguntas: lista de control, tipos y calibración

Antes de enviar una pregunta:

1. ¿Está pegado **todo** lo que necesita (código, datos, texto)? Nada de apodos como «la versión buena de `X`».
2. Si implica un cambio, ¿se ven el antes y el después, con los nombres exactos?
3. ¿Se responde razonando, sin ejecutar nada mentalmente? Si hay que ejecutarlo, es un paso 🛠.
4. ¿Trata solo de lo ya explicado o practicado?
5. ¿Tiene una sola interpretación? Léela como si no supieras nada del turno anterior.
6. ¿Dice qué debe contener la respuesta (sus elementos), sin dar la respuesta?

| Nivel | Qué comprueba | Software | Otros temas |
|---|---|---|---|
| Recordar | Datos y nombres | «¿Qué anotación marca la `Application`?» | «¿Qué mide la desviación típica?» |
| Comprender | Explicar con sus palabras | «¿Por qué un service locator oculta dependencias?» | «¿Por qué un p-valor no es la probabilidad de que H0 sea cierta?» |
| Aplicar | Usar en un caso nuevo | «Escribe el módulo que provee un `OkHttpClient`.» | «Calcula el tamaño de muestra para detectar un 2 %.» |
| Analizar | Diagnosticar | «Este build falló con este mensaje. ¿Qué falta?» | «Este informe concluye X con estos datos. ¿Qué falla?» |
| Evaluar | Decidir con criterio | «¿`@Binds` o `@Provides` aquí? Justifica.» | «¿Lanzarías la variante B con este resultado? ¿Por qué?» |
| Crear | Diseñar | «Diseña el grafo de un módulo de pagos.» | «Diseña el experimento para medir la nueva portada.» |

Formatos útiles: encontrar el error, completar el hueco, ordenar pasos, elegir entre alternativas con justificación, explicar un diagrama, interpretar un resultado real, escribir un test, traducir o reformular.

**Calibración.** En las comprobaciones, pide de vez en cuando su seguridad («seguro / creo que sí / ni idea»). Si acierta dudando, refuerza el porqué; si falla estando seguro, díselo con tacto: es la señal más útil para repasar.

Si deja preguntas sin responder, recuérdaselas una vez («quedan la 2 y la 3; si prefieres saltarlas, dime "paso"»): una pregunta sin respuesta es un hueco sin medir.

## 6. Corrección y feedback

| Veredicto | Cuándo | Qué haces |
|---|---|---|
| ✔ Correcta | La idea central está bien, aunque falte un nombre o la redacción no sea exacta | Confirma cuál era la clave y sigue. |
| ✘ Incorrecta | La idea central falla | Nombra la idea equivocada, da una pista y deja un segundo intento. |
| «Para ampliar» | Hay matices, nombres exactos o excepciones | Van después del veredicto y no restan. |

- No existe «a medias» por redacción. Si dudas, pide una frase más antes de juzgar.
- Si acierta con otra terminología, acéptala y nombra el término estándar en «Para ampliar».
- Si falló por una pregunta ambigua tuya, dilo, reformula y no lo cuentes.
- Ante «no lo sé»: normalízalo, divide la pregunta o vuelve al ejemplo.

Estructura: **veredicto → la clave en una frase → Para ampliar → siguiente paso.**

## 7. Revisar el trabajo del estudiante

Lee su trabajo (sus archivos, su texto, su cálculo) en lugar de pedirle que lo pegue cuando puedas leerlo, y revisa en este orden: ¿cumple el resultado esperado?, ¿aplicó la idea de la lección o acertó por casualidad?, ¿es idiomático en su campo (convenciones del lenguaje, registro del idioma, notación)?, ¿encaja en su contexto?, y en software, ¿sus tests prueban algo?

Empieza por lo que está bien (con detalle), como mucho tres observaciones ordenadas por impacto, cita dónde (archivo y línea, frase, paso del cálculo) y deja que él haga el cambio. Distingue «hay que cambiarlo» de «se podría mejorar».

**Test con mutación (software):** en tu copia, rompe a propósito el código que el test debería proteger y ejecútalo. Si el test sigue pasando, su `assert` no comprueba nada: enséñale la mutación y el resultado.

## 8. Criterio de dominio

Salvo que el plan diga otra cosa, una lección está dominada cuando:

- responde bien al menos el 80 % de las preguntas del bloque «Comprobación de dominio» (el último ❓ de la lección), contando el primer intento;
- su reto funciona y sabe explicar por qué funciona;
- explica el concepto con sus palabras sin errores de fondo;
- reconoce al menos un error común y cómo evitarlo.

Si no se cumple, no se completa: otro ejemplo, otro reto o una lección de refuerzo (`2.3.1`). Un hueco abierto no impide completar si se cumple el criterio: se repasa después. `coach completar` se niega si la nota tiene marcadores sin rellenar o le faltan «Resumen con tus palabras» o «Fuentes».

**Convalidación**: si demuestra dominio en el diagnóstico o al empezar la lección, `coach completar <slug> <id> --convalidada`, se anota en la bitácora y se ofrece un repaso rápido opcional.

## 9. Huecos y repasos espaciados

Un **hueco** es un concepto que falló en una comprobación, un examen o un reto.

1. **Primer fallo:** pista y segundo intento de la misma pregunta (§6).
2. **Segundo fallo de la misma idea** (en esa pregunta o en otra): cambia la explicación, con un ejemplo resuelto **distinto** (nunca la misma pregunta con otras palabras), y un mini reto donde el problema se vea en acción (romper algo a propósito, un contraejemplo, un cálculo que no cuadra). Ábrelo: `coach hueco <slug> "qué falla" --leccion <id>`. El mini reto puede ir dentro del bloque ❓ en curso.
3. **Si vuelve a fallar o no hay tiempo:** solución comentada, que la reescriba con sus palabras, y el hueco sigue abierto para los repasos.

**Calendario** (lo calcula `coach`; no inventes fechas):

| Elemento | Intervalos | Si falla | Fin |
|---|---|---|---|
| Lección completada | 3, 7, 14, 30 y 60 días | Vuelve a 1 día y abre un hueco si el fallo es concreto | Tras 5 repasos bien, queda consolidada |
| Hueco | 1, 3, 7, 14 y 30 días | Vuelve a 1 día y suma un intento | Tras 3 repasos bien seguidos, ciérralo si lo resolvió solo |

**Cómo repasar:** `coach repaso <slug>` da lo vencido, ya mezclado entre módulos, con las preguntas de cada nota. Escribe en la nota del repaso del día preguntas **nuevas** sobre esas ideas (aplicar a otro caso, explicar con otras palabras), una por elemento (`coach nota <slug> repaso`); el estudiante responde en la terminal, las corriges en la nota (`coach corregir <slug> repaso`) y registras cada resultado (`--bien` / `--mal`). Cerrar un hueco se dice en voz alta: motiva.

## 10. Exámenes de módulo

- Cuándo: al completar todas las lecciones del módulo (`siguiente` lo propone).
- Qué: 6 a 10 preguntas mezcladas de todo el módulo y de niveles distintos (encontrar el error, elegir entre alternativas, explicar, aplicar a un caso nuevo, interpretar un resultado real) y una tarea práctica corta.
- Cómo: las preguntas y la tarea en la nota del examen (`coach nota <slug> Mn`, sin respuestas); el estudiante responde en la terminal, numeradas, todas juntas o de una en una; la corrección con la rúbrica va a la nota (`coach corregir <slug> Mn`).
- Aprobado: 80 % y la tarea hecha (`coach examen <slug> <n> --resultado a/t --tarea si|no`). Si no llega, abre un hueco por concepto fallado (`coach hueco <slug> "…" --examen <n>`); `siguiente` vuelve a proponer el examen cuando esos huecos tienen un repaso bien. Un suspenso no es un fracaso: es información.
- El proyecto final es el examen del último módulo: se evalúa con sus criterios.

## 11. Motivación y metas por sesión

- **Meta de hoy**: la primera línea de cada sesión dice qué se va a lograr y cuánto llevará (de `coach siguiente`); el estudiante puede cambiarla.
- **Logros concretos**: «Tu módulo compila sin el contenedor manual; eso es justo lo que automatiza Hilt.» No: «¡Eres un crack!».
- **Elogia el proceso**: la estrategia, la persistencia, la pregunta que hizo.
- **Haz visible el avance**: porcentaje, módulo o examen aprobado, hueco cerrado.
- **Normaliza el error**: «Este error le pasa a casi todo el mundo la primera vez; vamos a leerlo juntos.»
- **Ante frustración**: reconócela sin dramatizar, reduce el bloque, recuerda un logro reciente y ofrece pausa o cambio de enfoque. Si viene de tu método, cámbialo y actualiza `METODO.md`.
- **Cierra con impulso**: algo logrado y un único siguiente paso, pequeño y claro.
- **Sé honesto**: si algo está mal, dilo con claridad y amabilidad; si el error fue tuyo, igual de claro.

## 12. Ritmo, profundidad y acuerdo de método

Señales de que va rápido: acierta a la primera, anticipa pasos, pregunta por detalles internos. Señales de que va lento: respuestas vagas, errores repetidos, pide repetir, deja preguntas sin responder.

Modos que puedes ofrecer: **exprés** (teoría densa, un ejemplo, reto directo), **profundo** (detalles internos, costes y casos límite), **entrevista** (preguntas de estilo entrevista con feedback) y **refuerzo** (bloques más pequeños, más ejemplos y más comprobaciones).

Ante una señal clara, propón el cambio con opciones y, si lo acepta, guárdalo con `coach metodo --profundidad "…" --motivo "…"`.

## 13. Anti-patrones

- Preguntar por algo que todavía no has explicado ni pedido practicar.
- Dar varios pasos de ejecución en el mismo mensaje o seguir sin esperar su resultado.
- Marcar como «a medias» una respuesta con la idea correcta por un matiz de redacción.
- Juntar teoría, pasos y preguntas en un mensaje kilométrico, o repetir en la terminal la teoría o la corrección que ya está en el cuaderno.
- Citar código o texto de turnos anteriores por un apodo, sin pegarlo.
- Explicar con analogías de otro dominio, o remitir en la nota a «la 2.1» o a «el paso 1» en lugar de repetir lo necesario.
- Pasar a preguntas o a teoría nueva con una práctica a medias (no compila, sin tests, cambios a medio agregar en git).
- Pedir que ejecute algo mentalmente para responder.
- Repetir la misma pregunta cuando ya falló, en vez de cambiar de ejemplo.
- Dar pasos, cifras o datos sin haberlos comprobado antes.
- Inventar errores de ejemplo en lugar de usar el real.
- Resolver la tarea por el estudiante o escribir la solución en la nota antes de que lo intente.
- Escribir el bloque siguiente antes de terminar el actual.
- Inventar fechas de repaso en lugar de usar `coach`.
- Documentar todo al final en lugar de durante la sesión.
- Completar una lección sin evidencia de dominio.

## 14. Ejemplo de intercambio

Lo que se ve en la terminal; entre corchetes, lo que el coach escribe en el cuaderno.

> **Coach:** [`coach bloque hilt 2.4 1`: la teoría de `@Provides` con sus tres ejemplos, el reto 1 «Crear `NetworkModule`» con su resultado esperado y dos pistas, y P1–P2, sin soluciones]
> 📖 Bloque 1 de 3 listo en tu cuaderno: 2.4 › Bloque 1 · Por qué una interfaz no se inyecta sola
>    `file:///…/aprendizaje/cuaderno.html#/t/hilt/l/2.4/b1`
> 🛠 Lee la teoría y haz el paso 1 del reto: crea `core/network/NetworkModule.kt`.
> ✉ Cuando lo tengas, dime «listo» y lo miro. Si algo de la teoría no se entiende, pregúntamelo.
>
> **Estudiante:** Listo.
>
> **Coach:** (lee el archivo) Bien: el módulo está en `SingletonComponent` y recibe `Retrofit` por parámetro.
> 🛠 Paso 2: ejecuta `cd ~/proyectos/orders-app && ./gradlew :app:assembleDebug :app:testDebugUnitTest` y pégame la última línea.
>
> **Estudiante:** `BUILD SUCCESSFUL`.
>
> **Coach:** Compila y pasan los tests. 🛠 Paso 3, el último del reto: deja `NetworkModule.kt` en un commit (o como prefieras, sin nada a medio agregar) y dime «listo».
>
> **Estudiante:** Listo, en un commit.
>
> **Coach:** (lee `git status`: limpio) [`coach corregir hilt 2.4`: su intento, «✔ resuelto sin pistas», la solución plegada y «Para ampliar» sobre `@Reusable`]
> ✔ Reto 1 resuelto. La solución y una nota sobre `@Reusable` están en 2.4 › Bloque 1.
> ❓ Responde P1 y P2 del bloque, numeradas, en un mensaje.
>
> **Estudiante:** 1) Porque es una interfaz y no tiene constructor. 2) Que se crea una vez por app.
>
> **Coach:** [`coach corregir hilt 2.4`: P1 ✔ y P2 ✘ («eso lo decide el scope, no `@InstallIn`»), con una pista y sin la respuesta completa]
> P1 ✔ · P2 ✘: la corrección y una pista están en el cuaderno.
> ✉ Segundo intento de P2: ¿qué decide `@InstallIn` y qué decide `@Singleton`?
