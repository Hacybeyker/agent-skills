# Datos: PostgreSQL

PostgreSQL es la fuente de verdad. Se llega a él solo desde `infrastructure/` de cada dominio, a través de `shared/db`, con SQL tipado y migraciones versionadas.

## Acceso

- **Herramienta:** la que fije `AGENTS.md`. Para un proyecto nuevo, un query builder u ORM tipado que deje ver el SQL (Drizzle ORM o Kysely) sobre el driver `pg`, en su versión estable (Drizzle 1.0 sigue en *release candidate*: no la uses hasta que sea estable).
- **Un pool por proceso**, creado en `shared/db` e inyectado; nunca una conexión por solicitud. Su tamaño por réplica, multiplicado por el número de réplicas, cabe en `max_connections` con margen (o detrás de un pooler).
- **Ninguna consulta fuera de un repositorio.** Las lecturas para pantallas pueden ser consultas de lectura propias (proyecciones que devuelven exactamente lo que la vista pinta), pero viven igual en `infrastructure/` y pasan por `withTenant`.
- **Sin N+1:** una lista se trae con una consulta (join o `IN`), no con una por fila. Toda consulta de una lista tiene `LIMIT` y paginación por cursor (`WHERE (created_at, id) < ($1, $2) ORDER BY created_at DESC, id DESC LIMIT $3`) cuando puede crecer.
- Las filas se mapean a modelos de dominio en el repositorio; los tipos de la base no salen de `infrastructure/`.

## Tenant en la base

`withTenant(scope, fn)` abre una transacción, fija el tenant y ejecuta `fn(tx)`:

```ts
// shared/db/with-tenant.ts
export async function withTenant<T>(scope: TenantScope, fn: (tx: Tx) => Promise<T>): Promise<T> {
  return db.transaction(async (tx) => {
    await tx.execute(sql`select set_config('app.tenant_id', ${scope.tenantId}, true)`);
    return fn(tx);
  });
}
```

```sql
-- migración de la tabla
alter table invoices enable row level security;
alter table invoices force row level security;
create policy tenant_isolation on invoices
  using (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid);
```

- **`set_config(…, true)` vale solo hasta el final de la transacción**, igual que `SET LOCAL`: el tenant nunca queda pegado a una conexión del pool que luego usa otra solicitud. Por eso todo pasa dentro de la transacción de `withTenant`. Un `SET` sin `LOCAL` está prohibido.
- **Con RLS activo y sin políticas, la tabla no devuelve nada.** Si el tenant no está fijado, `current_setting('app.tenant_id', true)` devuelve `NULL` en una conexión que nunca lo fijó, pero `''` en una conexión del pool que ya pasó por `withTenant`: el `::uuid` de `''` falla con `22P02`. El `nullif(…, '')` deja los dos casos en `NULL`, y la política no deja pasar filas. Falla cerrada, igual en cualquier conexión.
- **Los superusuarios, los roles con `BYPASSRLS` y el dueño de la tabla saltan RLS** (el dueño, salvo con `FORCE ROW LEVEL SECURITY`). La app se conecta con un rol propio, sin esos privilegios ni la propiedad de las tablas; las migraciones corren con otro rol, que sí es dueño.
- Una política con solo `USING` aplica la misma condición como `WITH CHECK` en las escrituras: no se puede insertar una fila de otro tenant.
- **Detrás de un pooler en modo transacción** (PgBouncer), no se usan `SET` de sesión, advisory locks de sesión, `LISTEN` ni sentencias preparadas con nombre. `set_config(…, true)` aísla bien por transacción (comprobado con PgBouncer en modo transacción y una sola conexión al servidor), mientras que un `SET` de sesión se filtra al siguiente cliente que recibe esa conexión. Igual se comprueba con un test de integración en el entorno del proyecto antes de confiar en él.
- RLS es la segunda barrera: la primera sigue siendo el repositorio, que filtra por `tenant_id` en cada consulta y tiene su test de aislamiento.

## Esquema

- Toda tabla con datos de tenant lleva `tenant_id` no nulo, en la clave primaria compuesta o en un índice que empieza por él, y en las claves únicas (`unique (tenant_id, number)`).
- Ids generados por el servidor (UUID, preferiblemente ordenables por tiempo, o `bigint` identity); nunca un id que elige el cliente.
- Dinero en `numeric` o en centavos `bigint`; fechas en `timestamptz`; textos con `check` de longitud cuando el dominio la limita.
- Restricciones en la base para los invariantes que deben valer siempre (`not null`, `check`, `unique`, claves foráneas): el código puede tener un bug, la base no lo deja pasar.

## Migraciones compatibles hacia atrás

Durante un despliegue convive el código viejo con el esquema nuevo, y si se vuelve atrás, el código viejo debe seguir funcionando con él ([deployment.md](deployment.md)). Por eso **toda migración es compatible con la versión anterior del código**, y los cambios que rompen se hacen en pasos (el patrón *expand / contract*, o *Parallel Change*).

| Cambio | Cómo, sin corte |
| --- | --- |
| Agregar una columna | Nullable, o con un `DEFAULT` no volátil (no reescribe la tabla). El código viejo la ignora |
| Columna obligatoria nueva | 1) agregarla nullable; 2) el código escribe en ella; 3) rellenar por lotes; 4) `check (col is not null) not valid` + `validate constraint`; 5) `set not null` (aprovecha el `check` validado y no recorre la tabla) |
| Renombrar una columna o tabla | Nunca de una vez: columna nueva, escribir en las dos, rellenar, leer de la nueva, y en un despliegue posterior dejar de escribir y borrar la vieja |
| Borrar una columna | Primero un despliegue donde ningún código la lee ni la escribe; después, la migración que la borra |
| Cambiar el tipo | Columna nueva con el tipo nuevo, como un renombrado |
| Índice | `create index concurrently` (no puede ir dentro de una transacción; si falla, queda un índice inválido que se borra y se vuelve a crear) |
| Clave foránea o `check` | `add constraint … not valid` y, en otra sentencia, `validate constraint` (no bloquea escrituras mientras valida) |

- **Cada migración fija `lock_timeout`** (unos segundos) y, si aplica, `statement_timeout`: mejor que la migración falle y se reintente a que bloquee la tabla y tumbe la app esperando un lock. Va con `set local` dentro de la transacción de la migración, o con `set` en su propia sesión si la migración no puede ir en una transacción (`create index concurrently`): la prohibición de `SET` sin `LOCAL` es para las conexiones del pool de la app.
- **Una tabla nueva y vacía** no necesita los pasos de la tabla: sus índices, claves foráneas y `check` van en la misma migración que el `create table`, sin `concurrently` ni `not valid`. Esos pasos son para tablas que ya tienen datos y tráfico.
- **Datos grandes, por lotes** y fuera de la migración de esquema (una tarea que se puede reanudar), nunca un `update` de toda la tabla en una sola transacción.
- **Las migraciones son archivos SQL versionados** (generados por la herramienta y revisados, o escritos a mano), con un orden fijo, aplicados una sola vez por una tarea del despliegue, nunca al arrancar cada réplica. Una migración ya aplicada no se edita: se escribe otra.
- **Se prueban:** el CI aplica todas las migraciones sobre una base vacía y sobre una copia del esquema anterior, y corre los tests de integración de la versión anterior contra el esquema nuevo cuando el cambio es delicado.

## Operaciones atómicas bajo concurrencia

Dos solicitudes iguales llegan a la vez más seguido de lo que parece (doble clic, reintentos, varias réplicas). Leer, decidir en el código y escribir después es una condición de carrera.

| Necesitas | Usa |
| --- | --- |
| Restar stock o saldo sin bajar de cero | Una sola sentencia condicionada: `update stock set qty = qty - $1 where id = $2 and qty >= $1 returning qty`. Sin fila devuelta, no alcanzaba |
| Crear si no existe, o actualizar | `insert … on conflict (tenant_id, key) do update set … returning *` (o `do nothing`): atómico aunque haya concurrencia |
| Que algo pase una sola vez (pagos, webhooks, envíos que crean algo) | **Clave de idempotencia** con `unique`: `insert into idempotency_keys … on conflict do nothing`; si ya existía, devuelve el resultado guardado. Si la operación ya es una sola sentencia condicionada que repetida no cambia nada (`update invoices set voided_at = now() where id = $1 and voided_at is null`), eso basta: no agregues la tabla |
| Leer y luego escribir la misma fila con lógica en el código | `select … for update` dentro de la transacción; `nowait` si es mejor fallar que esperar |
| Una cola de trabajos en la base | `select … for update skip locked limit n` |
| Serializar una operación por clave que no es una fila (por tenant, por cliente) | `pg_advisory_xact_lock(hashtext(…))`: se libera al terminar la transacción |
| Evitar actualizaciones perdidas en una edición larga (un formulario abierto minutos) | Bloqueo optimista: columna `version`, `update … where id = $1 and version = $2`; sin fila actualizada, conflicto que se muestra al usuario |
| Invariantes entre varias filas | Nivel `serializable` en esa transacción, con reintento |

- **El nivel por defecto es `read committed`.** En `repeatable read` y `serializable` una transacción puede fallar con `40001` (`serialization_failure`): **se reintenta la transacción completa**, con un número máximo de intentos y espera aleatoria. Un `40P01` (deadlock) también se puede reintentar. PostgreSQL no reintenta solo.
- Un `23505` (`unique_violation`) es un resultado de negocio ("ya existe"), no un error inesperado: el repositorio lo traduce a un error de dominio (cómo, sin romper la transacción, en "Transacciones" abajo).
- **Efectos externos (correo, cobro, llamar a otro servicio) nunca dentro de la transacción:** se escribe un evento en una tabla **outbox** en la misma transacción, y un proceso aparte lo envía con reintentos y el id del evento como clave de idempotencia.
- **Se prueba con concurrencia real** ([testing.md](testing.md)): N operaciones en paralelo contra PostgreSQL y una comprobación del invariante (el stock nunca negativo, un solo cobro por clave).

## Transacciones

- **Una operación de un solo repositorio:** el método recibe el `TenantScope` y abre su propio `withTenant` (una transacción corta). Es el caso común, y el de los ejemplos del perfil.
- **Varias escrituras que deben confirmarse juntas** (dos agregados, o un cambio y su evento en el outbox): el caso de uso recibe un puerto `UnitOfWork` (`uow.run(scope, (repos) => …)`) que `infrastructure` implementa con un solo `withTenant` y repositorios atados a esa transacción (*Unit of Work*). El caso de uso no importa `shared/db`.
- Corta siempre: nada de esperar a un tercero ni al usuario con la transacción abierta.
- **Un error de la base aborta la transacción:** después de un `23505`, cualquier otra consulta en ella falla. Para "ya existe", prefiere `insert … on conflict do nothing returning id` (sin fila devuelta, ya existía, y la transacción sigue viva); si atrapas el error, hazlo fuera de `withTenant` (después del rollback) o con un `savepoint`.
