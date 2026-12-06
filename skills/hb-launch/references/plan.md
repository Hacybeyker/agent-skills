# Plan priorizado (1d)

La **1d** la hace el jefe de producto, con el modelo alto. No investiga: ordena lo que dejaron la 1a, la 1b y la 1c. Sí registra una lectura del código (`fuente --sesion 1d --tipo codigo`) cuando el plan afirma algo del código que nadie leyó, y si dos lecturas no coinciden, lee el código y corrige la equivocada.

1. **Primera línea** de la respuesta (no del entregable): `Sesión 1d · Plan priorizado · Jefe de producto (<motivo>)`.
2. **Lee** `1-ficha.md`, `1-cumplimiento.md` y `1-medicion.md`, y también lo registrado:
   - `cumplimiento`: la matriz, con sus fuentes;
   - `visibilidad`;
   - `listar hallazgos`, con los que otras sesiones dejaron para la 1d (`--para 1d`), que también trae el texto de tu paso.
3. **Escribe `2-plan.md`** con la plantilla, en este orden:
   1. **Bloqueantes.** Cada `C-…` bloqueante abierto, con:
      - su corrección;
      - su urgencia;
      - **quién la hace**: hb-implement (`T-…`), la ficha, la consola, los documentos, el dueño o un abogado.
   2. **Riesgos.** Cada `C-…` de riesgo abierto, con los mismos tres datos: corrección, urgencia y quién.
   3. **Hallazgos.** Cada `H-…` vigente, con lo que se hace con él o por qué nada. Los marcados `--obsoleto` no cuentan.
   4. **Ficha y visibilidad.** Cada mejora `V-…` decidida, las altas primero, y los cambios de la ficha por idioma, en orden de impacto ([visibilidad.md](visibilidad.md)).
   5. **Medición.** Qué se mide, cuándo y con qué umbral (`U-…`).
4. **Si una urgencia de la matriz no se sostiene** (por ejemplo, un riesgo que ya incumple una política), cámbiala con su motivo:

   ```bash
   cd <raíz> && python3 -I <skill>/scripts/lanzamiento.py cumplimiento --id C-4 --urgencia alta --nota "La política vigente (S-33) ya lo exige: no es un riesgo a futuro"
   ```

   No cambies el estado que dio legal. Si una fila está mal clasificada, dilo en el plan: el juez puede reciclar la 1b.
5. **Lo que corrijas de otra sesión** va por su comando, y el plan lo dice:
   - una tarea: `tarea --id T-… --texto|--urgencia`;
   - una tarea que falta para un hallazgo: `tarea --texto "…" --motivo H-…`;
   - la propuesta de una mejora: `visibilidad --id V-… --propuesta "…"`;
   - un texto del borrador de la ficha: en la sección «Correcciones a la etapa 1» del plan. **El plan manda sobre los entregables de la etapa 1**: la sesión 2 sigue el plan donde corrige a `1-ficha.md`.
   - las notas que los revisores dejaron en las sesiones aprobadas (`listar revisiones`): resuélvelas aquí o di quién las resuelve, para que no lleguen sin dueño al juez.
6. **Una tarea que agrega una biblioteca** (por ejemplo, In-App Review) puede cambiar la declaración de datos. Anótalo en el plan. `tarea --hecha` avisa si la tarea sumó un SDK o un permiso.
7. **`cerrar --sesion 1d` comprueba tres cosas** y, si algo falla, dice qué falta o qué quedó tarde:
   - cada fila bloqueante y de riesgo abierta aparece por su ID;
   - cada bloqueante aparece antes que el primer riesgo (cuenta la primera vez que aparece cada ID: si nombras un riesgo en la introducción o dentro de la sección de bloqueantes, `cerrar` lo toma como fuera de orden; escribe allí lo que dice, no su ID);
   - cada hallazgo vigente aparece por su ID.

La 1d no pasa por el revisor: termina en la puerta 1, que califica el juez ([revision.md](revision.md#juez)).
