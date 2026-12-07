// Handler compartido de 'use cache' para Next.js (cacheHandlers), sobre Redis o Valkey con el cliente `redis`.
// Plantilla del perfil hb-stack-web-typescript: cópiala al proyecto (por ejemplo, cache-handlers/shared.mjs) y
// apúntala desde next.config.ts:
//
//   cacheHandlers: { default: path.resolve('cache-handlers/shared.mjs') },
//
// Qué resuelve:
// - Las réplicas comparten las entradas y las invalidaciones: updateTags() escribe en el almacén y refreshTags() lo lee
//   al inicio de cada solicitud, así que un updateTag() o revalidateTag() en una réplica llega a todas.
// - Las entradas van separadas por despliegue (DEPLOYMENT_ID): dos versiones que conviven no leen el formato de la
//   otra. Las etiquetas son comunes a todos los despliegues: una invalidación en la versión nueva también llega a la
//   vieja mientras conviven.
// - Si el almacén no responde (también si está caído al arrancar), funciona como un fallo de caché: get() devuelve
//   undefined al instante y la app sirve desde la fuente. Nunca espera a que el almacén vuelva.
//
// Variables al ejecutar: CACHE_URL (redis://…) y DEPLOYMENT_ID (el mismo valor que deploymentId en el build).
import { createClient } from 'redis';

const deployment = process.env.DEPLOYMENT_ID;
if (!deployment) {
  console.warn(JSON.stringify({ level: 'warn', msg: 'DEPLOYMENT_ID no está definido: las versiones comparten entradas' }));
}
const entryKey = (cacheKey) => `next:${deployment ?? 'local'}:entry:${cacheKey}`;
const tagsKey = 'next:tags';

const client = createClient({
  url: process.env.CACHE_URL,
  disableOfflineQueue: true, // sin conexión, un comando falla al instante en vez de esperar
  socket: { connectTimeout: 500, reconnectStrategy: (retries) => Math.min(retries * 200, 2000) },
});

// Un aviso por cambio de estado, no uno por operación.
let available = false;
const log = (level, msg, error) =>
  console[level === 'warn' ? 'warn' : 'info'](JSON.stringify({ level, msg, ...(error ? { error: String(error) } : {}) }));
client.on('ready', () => {
  available = true;
  log('info', 'cache store ready');
});
client.on('error', (error) => {
  if (available) log('warn', 'cache store unavailable', error);
  available = false;
});
// connect() no se espera: con el almacén caído no termina hasta que vuelve, y mientras tanto se sirve sin caché.
client.connect().catch((error) => log('warn', 'cache store unavailable', error));

async function safe(operation, fallback) {
  if (!client.isReady) return fallback;
  try {
    return await operation();
  } catch (error) {
    log('warn', 'cache store operation failed', error);
    return fallback;
  }
}

// tag -> { stale, expired } (marcas de tiempo en ms), sincronizado desde el almacén en refreshTags().
const tags = new Map();

const streamOf = (bytes) =>
  new ReadableStream({
    start(controller) {
      controller.enqueue(bytes);
      controller.close();
    },
  });

export default {
  async get(cacheKey) {
    const entry = await safe(async () => {
      const stored = await client.get(entryKey(cacheKey));
      return stored ? JSON.parse(stored) : undefined; // una entrada ilegible cuenta como fallo de caché
    }, undefined);
    if (!entry) return undefined;
    // Next.js compara timestamp con expire; aquí solo se aplican las invalidaciones por etiqueta.
    let revalidate = entry.revalidate;
    for (const tag of entry.tags) {
      const { stale = 0, expired = 0 } = tags.get(tag) ?? {};
      if (expired > entry.timestamp && expired <= Date.now()) return undefined; // vencida: se regenera ya
      if (stale > entry.timestamp) revalidate = -1; // se sirve y se regenera en segundo plano
    }
    return { ...entry, revalidate, value: streamOf(Buffer.from(entry.value, 'base64')) };
  },

  async set(cacheKey, pendingEntry) {
    const entry = await pendingEntry;
    // El stream se lee una sola vez y no se guarda: se guardan sus bytes.
    const bytes = Buffer.from(await new Response(entry.value).arrayBuffer());
    const payload = JSON.stringify({ ...entry, value: bytes.toString('base64') });
    // Desalojo: la entrada vive en el almacén lo que permite su expire (Infinity: sin TTL).
    const options = Number.isFinite(entry.expire) ? { EX: Math.max(1, Math.ceil(entry.expire)) } : {};
    await safe(() => client.set(entryKey(cacheKey), payload, options), undefined);
  },

  async refreshTags() {
    // Sin almacén se conserva lo último que se supo. El hash crece con las etiquetas distintas (por ejemplo, una por
    // tenant y tipo de dato), no con cada invalidación.
    const all = await safe(() => client.hGetAll(tagsKey), null);
    if (!all) return;
    for (const [tag, json] of Object.entries(all)) tags.set(tag, JSON.parse(json));
  },

  async getExpiration(softTags) {
    return Math.max(...softTags.map((tag) => tags.get(tag)?.expired ?? 0), 0);
  },

  async updateTags(updated, durations) {
    const now = Date.now();
    const fields = {};
    for (const tag of updated) {
      const state = { ...(tags.get(tag) ?? {}) };
      if (durations) {
        // revalidateTag(tag, 'max'): obsoleta ahora, vencida cuando pase el expire del perfil.
        state.stale = now;
        if (durations.expire !== undefined) state.expired = now + durations.expire * 1000;
      } else {
        // updateTag(tag): vencida ya; la próxima lectura de quien escribió no la sirve.
        state.expired = now;
      }
      tags.set(tag, state);
      fields[tag] = JSON.stringify(state);
    }
    await safe(() => client.hSet(tagsKey, fields), undefined);
  },
};
