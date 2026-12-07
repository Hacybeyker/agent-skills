# Contenedores y despliegue sin corte

La app se empaqueta en una imagen inmutable, se despliega en varias réplicas sin estado y se reemplaza de a poco, con una vuelta atrás que no rompe nada.

## Imagen

```dockerfile
# Dockerfile (variante nextjs con output: 'standalone')
FROM node:<lts>-slim AS deps
WORKDIR /app
RUN npm install --global pnpm@<versión de packageManager>
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile

FROM node:<lts>-slim AS build
WORKDIR /app
RUN npm install --global pnpm@<versión de packageManager>
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN pnpm build

FROM node:<lts>-slim AS runtime
WORKDIR /app
ENV NODE_ENV=production PORT=3000 HOSTNAME=0.0.0.0
COPY --from=build --chown=node:node /app/.next/standalone ./
COPY --from=build --chown=node:node /app/.next/static ./.next/static
COPY --from=build --chown=node:node /app/public ./public
USER node
EXPOSE 3000
HEALTHCHECK --interval=10s --timeout=3s --start-period=20s --retries=3 \
  CMD node -e "fetch('http://127.0.0.1:3000/api/health/live').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"
CMD ["node", "server.js"]
```

- **Multi-stage:** las dependencias de build y el código fuente no llegan a la imagen final.
- **Usuario sin privilegios** (`USER node`), sistema de archivos de la app de solo lectura cuando la plataforma lo permite.
- **Imagen base fijada** (versión LTS de Node.js y, en producción, por digest) y actualizada por un bot de dependencias, no a mano.
- `.dockerignore` excluye `.git`, `node_modules`, `.env*`, tests y reportes.
- `pnpm-workspace.yaml` (con las decisiones de `allowBuilds`) y `.npmrc`, si existe, se copian junto al lockfile: sin ellos, la instalación de la imagen no respeta lo decidido.
- pnpm se instala en la versión que fija `packageManager` de `package.json` (Node.js ya no trae Corepack desde la 25).
- **Una imagen por versión, la misma en todos los entornos:** la configuración llega por variables de entorno al arrancar. Lo que se incrusta en el build (las variables públicas del framework) se decide sabiendo que obliga a una imagen por entorno.
- Sin estado en el contenedor: sesiones, archivos subidos y caché compartida viven fuera (base, almacenamiento de objetos, almacén de caché).

## Salud

| Endpoint | Responde 200 cuando… | Lo usa |
| --- | --- | --- |
| `/api/health/live` | El proceso responde. **No consulta dependencias** | La liveness: si falla, el orquestador reinicia el contenedor |
| `/api/health/ready` | Puede atender: la base responde (`select 1` con timeout corto) y terminó de arrancar | La readiness: si falla, sale del balanceador sin reiniciarse |

- La liveness **nunca** depende de la base ni de terceros: si la base cae, reiniciar todas las réplicas a la vez no la arregla y provoca una caída en cascada.
- Si el arranque es lento, una `startupProbe` evita que la liveness lo mate antes de tiempo.
- Las dos rutas no tienen caché, no exigen sesión y no devuelven detalles internos (versiones, errores, nombres de host).
- En `docker compose`, el `healthcheck` del servicio y `depends_on: { db: { condition: service_healthy } }` para arrancar en orden en desarrollo y en los e2e.

## Apagado ordenado

1. **Primero sale del balanceador, después recibe la señal.** En Kubernetes, un `preStop` de unos segundos (`lifecycle: { preStop: { sleep: { seconds: 5 } } }`) da tiempo a que los endpoints se actualicen; fuera de Kubernetes, el retraso de desregistro del balanceador. Sin esa espera hay errores: el servidor cierra el puerto en cuanto recibe `SIGTERM` ([variants/nextjs.md](variants/nextjs.md)), mientras algunas solicitudes todavía le llegan.
2. El orquestador envía `SIGTERM`.
3. El servidor deja de aceptar conexiones y termina las solicitudes en curso (el servidor del framework lo hace al recibir la señal).
4. **El pool de la base no hace falta cerrarlo a mano:** el servidor sale solo cuando terminan las solicitudes en curso, y la base ve una desconexión limpia, sin transacciones cortadas. En un listener de `SIGTERM` no cierres lo que las solicitudes en curso todavía usan (el pool, un productor de colas, el SDK de trazas): una solicitud que pide una conexión después de `pool.end()` falla. Ahí, como mucho, un vaciado que no cierra (el `forceFlush` del SDK de trazas), y nunca terminar el proceso por tu cuenta: el servidor sale cuando drena.
5. Todo dentro del plazo del orquestador (`terminationGracePeriodSeconds`, 30 s por defecto en Kubernetes, que incluye el `preStop`).

## Despliegue sin corte

- **Actualización progresiva** (*rolling update*): réplicas nuevas que entran solo cuando su readiness pasa, y viejas que salen de a una. En Kubernetes, `maxUnavailable: 0` y `maxSurge` de al menos 1 para no perder capacidad, con el `preStop` del apagado ordenado.
- **Réplicas en nodos distintos:** `topologySpreadConstraints` por `kubernetes.io/hostname` con `whenUnsatisfiable: DoNotSchedule` y `matchLabelKeys: [pod-template-hash]`. Sin `matchLabelKeys`, el reparto cuenta también los pods de la versión que sale y se pierde en cada actualización: las réplicas terminan juntas en un nodo. Con `ScheduleAnyway`, el reparto es solo una preferencia.
- **Un `PodDisruptionBudget`** (`minAvailable: 1`, o `maxUnavailable: 1`) para que vaciar un nodo (mantenimiento, escalado) no saque todas las réplicas a la vez.
- **Durante el despliegue conviven dos versiones**, contra la misma base y la misma caché:
  - El esquema es compatible con las dos ([data.md](data.md)).
  - Los contratos entre cliente y servidor también: un navegador con la versión vieja puede llamar al servidor nuevo. El framework lo detecta con el id del despliegue ([variants/nextjs.md](variants/nextjs.md)); los route handlers públicos versionan su contrato.
  - La caché no mezcla formatos de las dos versiones ([rendering.md](rendering.md)).
  - Los mensajes en cola y los eventos del outbox los entiende la versión vieja y la nueva.
- **Migraciones antes del código:** una tarea del pipeline aplica las migraciones (solo las de *expand*) y, si terminan bien, se despliega el código. Las de *contract* van en un despliegue posterior, cuando ninguna versión viva usa lo que se borra.
- **Funciones nuevas detrás de un flag** cuando el cambio es grande: se despliega apagado, se enciende por tenant y se apaga sin desplegar.

## Retroceso

- **Volver atrás es desplegar la imagen anterior** (en Kubernetes, `kubectl rollout undo`), sin compilar nada. Por eso la imagen anterior y su configuración se conservan.
- **El esquema no se revierte en una emergencia:** como cada migración es compatible con la versión anterior, la imagen vieja funciona con el esquema nuevo. Las migraciones de bajada existen para desarrollo, no para producción.
- Criterios de retroceso escritos de antemano (tasa de errores, latencia, readiness que no pasa) y vigilados durante el despliegue ([observability.md](observability.md)); con un despliegue progresivo por porcentaje (*canary*), el retroceso puede ser automático.
- Después de un retroceso, el despliegue siguiente vuelve a pasar por todas las puertas: no se "arregla en caliente" la imagen.

## Configuración

- Variables de entorno validadas al arrancar ([security.md](security.md)): el proceso no arranca con una configuración inválida, y la readiness nunca pasa.
- Los secretos llegan del gestor de secretos de la plataforma, nunca dentro de la imagen ni en el repositorio de despliegue en texto plano.
- Los valores que deben ser iguales en todas las réplicas (claves de cifrado del framework, id del despliegue) se fijan por despliegue, no por contenedor.
