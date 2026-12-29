# agent-skills

[![Validate](https://github.com/Hacybeyker/agent-skills/actions/workflows/validate.yml/badge.svg)](https://github.com/Hacybeyker/agent-skills/actions/workflows/validate.yml)

Skills para agentes de IA (Claude Code, Copilot, Gemini en Android Studio, Junie, Codex y otros compatibles con [Agent Skills](https://agentskills.io/)). Siguen los estándares de la industria: Conventional Commits, SemVer, Keep a Changelog, GitHub Flow y las guías oficiales de cada plataforma.

## Cómo está organizado

Cada pedido mezcla tres cosas, y cada una vive en un lugar distinto:

| Qué | Dónde | Ejemplo |
| --- | --- | --- |
| **La tarea** (qué hacer) | Skills de flujo, globales | `hb-implement`, `hb-review`, `hb-commit` |
| **El stack del proyecto** (con qué) | `AGENTS.md` de cada proyecto | `Perfil: hb-stack-mobile-kotlin`, `Variante: kmp`, comandos del DoD |
| **Cómo se hace en ese stack** | Perfiles de stack, globales | `hb-stack-mobile-kotlin`, `hb-stack-web-typescript` y `hb-stack-cli-bash`, con sus variantes |

No hace falta recordar nombres: las skills se activan por intención ("implementa la feature de perfil", "revisa el código", "haz commit"). Si no sabes por dónde empezar o quieres pedir algo puntual, [PROMPTS.md](PROMPTS.md) tiene un prompt listo para copiar por cada caso de cada skill.

## Skills

| Skill | Tipo | Versión | Qué hace |
| --- | --- | --- | --- |
| [`hb-setup`](skills/hb-setup) | Flujo | 1.9.0 | Detecta el stack, las convenciones y la estructura del proyecto (unidades, repos vecinos, excepciones al patrón, otros hosts, scripts de sincronización y variantes) y crea o migra su `AGENTS.md` al estándar, con el contexto de IA versionado, local o en una carpeta externa; el contexto que ya existía (un `AGENTS.md` antiguo o renombrado, `CLAUDE.md`, reglas de otros agentes) pasa con un inventario de traspaso: nada se pierde ni se inventa |
| [`hb-implement`](skills/hb-implement) | Flujo | 1.9.2 | Implementa features, bugfixes, mejoras y refactors por capas, con tests, DoD por unidad, previews de UI (Compose) y un reporte HTML agrupado por unidad, en tema claro y oscuro, con análisis y diagramas: una foto inicial le dice qué repos cambió la tarea, sin depender de que el agente lo recuerde; pasa a fuente y clona las unidades que toca; pregunta la rama de trabajo una sola vez y le dice a `hb-review` y `hb-commit` qué es de la tarea |
| [`hb-review`](skills/hb-review) | Flujo | 1.4.1 | Code review contra `AGENTS.md`, el perfil y la guía de Google, con Conventional Comments, de cada repo de la tarea; guarda el review en la carpeta de reportes; en una tarea de `hb-implement`, solo lo que es de la tarea, según su foto inicial |
| [`hb-performance`](skills/hb-performance) | Flujo | 0.21.0 | Investiga problemas de rendimiento en apps Android con cualquier stack (arranque en frío, jank, hilo principal, red, memoria): mide antes y después con scripts, arma el diagnóstico con consultas listas sobre las trazas, propone un plan que decides tú y demuestra la mejora con estadística, en sesiones cortas para gastar pocos tokens; con el modo orquestado, un solo chat la recorre entera con un subagente por sesión |
| [`hb-product`](skills/hb-product) | Flujo | 0.3.1 | Lleva una idea de app hasta un producto definido y sustentado con evidencia pública, con un equipo de roles: investiga en paralelo competencia, usuarios, demanda, ingresos, legal y factibilidad (por analogía si la idea es nueva), arma el caso de la oportunidad, diseña el valor agregado desde el recorrido del usuario, combina cualquier forma de ingreso permitida, revisa el diseño con legal, hace un pre-mortem y escribe el PRD y los documentos legales. Un revisor revisa cada sesión y un juez califica cada puerta: solo descarta con un motivo y su evidencia, nunca por falta de datos. Decides tú en cada puerta o, en el modo autónomo, el juez, sin paradas; cada idea tiene su reporte HTML y la cartera, su tablero |
| [`hb-launch`](skills/hb-launch) | Flujo | 0.3.2 | Lleva una app, nueva o publicada hace años, a su tienda o a la web y la mantiene bien ahí, con el mismo equipo de roles: detecta lo que el proyecto tiene (permisos, SDKs, servicios de terceros, datos que salen del dispositivo), revisa el cumplimiento de las políticas de cada tienda y de la ley con fuentes oficiales, compara el código con la declaración de datos y la política de privacidad, audita la visibilidad con el estándar vigente (ASO en Google Play y App Store, SEO en cualquier web: Next.js, Angular, Vite, Astro, Hugo…) y propone o, si lo autorizas, aplica las mejoras con `hb-implement` y las verifica, prepara la ficha por idioma, escribe los documentos legales y los formularios, deja las tareas de código para `hb-implement` y mide después del lanzamiento contra umbrales. Lo primero es que no haya ningún strike; nunca modifica la app ni publica sola |
| [`hb-design`](skills/hb-design) | Flujo | 0.1.1 | Lleva una app, nueva o con UI de hace años, del brief a un sistema de diseño aplicado y auditado, con el mismo equipo de roles: extrae principios de fuentes oficiales sin copiar ninguna marca, propone 2 o 3 direcciones visuales en un tablero comparable, escribe los tokens en formato DTCG con tema claro y oscuro y los traduce al stack (CSS, Compose, SwiftUI o Flutter), especifica cada componente con sus estados y cada pantalla celular primero, deja las tareas para `hb-implement` (o, si lo autorizas, se las manda y las verifica) y audita lo implementado: capturas en celular y escritorio, contraste WCAG 2.2 AA medido, heurísticas de Nielsen con su severidad, consistencia con los tokens y Core Web Vitals. Un revisor revisa los tokens y los componentes, y un juez califica la dirección y la auditoría; nunca modifica la app por sí sola ni instala nada |
| [`hb-commit`](skills/hb-commit) | Flujo | 1.2.0 | Commits (Conventional Commits), push, PRs y limpieza de ramas |
| [`hb-release`](skills/hb-release) | Flujo | 1.2.0 | Changelog, versión SemVer, tag, GitHub release y notas de tienda |
| [`hb-stack-mobile-kotlin`](skills/hb-stack-mobile-kotlin) | Perfil | 1.5.0 | Android y KMP con Clean Architecture + MVVM (UDF) por features |
| [`hb-stack-web-typescript`](skills/hb-stack-web-typescript) | Perfil | 1.1.0 | Web en TypeScript por dominios, también multi-tenant: render y caché entre réplicas, PostgreSQL con migraciones sin corte y operaciones atómicas, WCAG 2.2 AA, Core Web Vitals, OWASP ASVS, contenedores y observabilidad. Variante `nextjs` (App Router) |
| [`hb-stack-cli-bash`](skills/hb-stack-cli-bash) | Perfil | 1.1.0 | CLI e instaladores de shell para macOS y Linux que se instalan con una línea y sin `sudo`, no pisan nada ajeno y se pueden correr dos veces: cambios con simulación, respaldo y confirmación, Bash 3.2 y POSIX sh, clon fijado a un tag o release con SHA-256, y tests que no tocan la máquina. Variantes `cli` e `instalador`, con una plantilla que funciona tal cual |
| [`hb-coach`](skills/hb-coach) | Herramienta | 3.3.1 | Coach para aprender cualquier tema paso a paso (software y también estadística, idiomas o finanzas): curso por módulos con retos y examen, repasos espaciados y un cuaderno HTML |

Las skills externas y los plugins que las complementan están en [CATALOG.md](CATALOG.md).

## Convenciones

- **Prefijo `hb-`** en todo lo propio. Lo que no lo tiene es externo y lo mantiene su propio instalador.
- **Nombres:** `hb-<verbo>` para flujos, `hb-stack-<familia>` para perfiles, `hb-<herramienta>` para las herramientas.
- **Frontmatter** con `metadata.author: hacybeyker`, `metadata.version` (SemVer) y `metadata.category` (`flow`, `stack` o `tool`).
- Las skills siguen la [especificación de Agent Skills](https://agentskills.io/specification): `SKILL.md` corto y el detalle en `references/`.
- Un perfil nuevo se crea cuando hay un proyecto real en ese stack.
- **Sin atribución de IA:** `hb-commit` y `hb-release` nunca agregan `Co-Authored-By:` de agentes, enlaces de sesión ni líneas "Generated with" en commits, PRs, tags ni releases. Si usas Claude Code, desactívala también en `~/.claude/settings.json` para que no la agregue por su cuenta: `"attribution": { "commit": "", "pr": "", "sessionUrl": false }`.

## Instalación

**Requisitos:** macOS (principal) o Linux. En Windows, usa WSL: `install.sh` crea enlaces simbólicos.

- `git` y `bash`, para instalar con un clon. En macOS vienen con las Command Line Tools (`xcode-select --install`); en Linux, con el gestor de paquetes.
- Node.js y pnpm, para instalar sin clonar (detalle en esa sección).
- `python3`, solo con su librería estándar, para los scripts de `hb-setup`, `hb-implement`, `hb-performance`, `hb-product`, `hb-launch`, `hb-design` y `hb-coach` (`hb-review` y `hb-commit` usan el de `hb-implement`). En macOS viene con las Command Line Tools; en Linux, con la distribución.
- Para `hb-product`, además: un agente con búsqueda y lectura web; opcional, herramientas de navegador para las reseñas y los foros que se cargan con JavaScript (o un CSV de reseñas que aportes). No usa APIs de pago ni instala nada.
- Para `hb-launch`, además: un agente con búsqueda y lectura web, para las políticas de las tiendas, el estándar de ASO y SEO y la ficha publicada; opcional, las herramientas de Chrome DevTools para Lighthouse. Lee el proyecto sin modificarlo, cambia código solo a través de `hb-implement` si lo autorizas y no publica nada sin tu autorización.
- Para `hb-design`, además: un agente con búsqueda y lectura web, para los estándares y las fuentes de principios; opcional, herramientas de navegador (por ejemplo, Chrome DevTools) y Lighthouse para las capturas, el contraste medido y el rendimiento de la auditoría; en una app nativa, un emulador o simulador para las capturas. Detecta cuál falta y qué se pierde sin ella, pero no instala nada; cambia código solo a través de `hb-implement` si lo autorizas.
- Para `hb-performance`, además: `git`, `adb` (platform-tools del SDK de Android) y `trace_processor` de Perfetto; según el caso, Java 17 o superior; opcionales, `retrace` y Maestro. La skill las busca donde ya estén, también fuera del `PATH`, y dice cuál falta, pero no las instala ni cambia la configuración de tu shell.

Hay dos formas. Usa **una sola** por máquina.

### Con un clon (para editarlas o contribuir)

```bash
git clone https://github.com/Hacybeyker/agent-skills.git
./agent-skills/install.sh
```

Clónalo en la carpeta que prefieras. `install.sh` **no copia**: crea enlaces simbólicos hacia el clon, así que el clon tiene que quedarse en su lugar. Los enlaces van a:

- `~/.claude/skills/` → Claude Code
- `~/.agents/skills/` → Gemini en Android Studio, Copilot, Junie, Codex y otros agentes

Si tu agente solo lee su propia carpeta (por ejemplo, Kiro o Continue), usa la segunda forma: te deja elegir el agente.

Lo que edites en el clon se ve al instante, y `git pull` trae los cambios publicados en el repo. Solo hay que volver a correrlo al agregar o quitar una skill. Para deshacerlo: `./install.sh --uninstall`.

Para actualizar, y recoger también las skills nuevas o quitadas, desde la carpeta donde lo clonaste:

```bash
git -C agent-skills pull && ./agent-skills/install.sh
```

No pisa nada: si ya existe algo con el nombre de una skill (una carpeta, o un enlace a otro sitio como un clon anterior), lo deja como está y te avisa. Bórralo tú si ya no lo usas y vuelve a correrlo.

### Sin clonar (solo para usarlas)

Con la CLI de [skills.sh](https://skills.sh) y **pnpm**, sin clonar. Usa pnpm, no npm: por defecto no ejecuta los scripts de instalación de los paquetes, así que reduce el riesgo de ataques a la cadena de suministro.

Requisitos: Node.js y pnpm. Para instalar pnpm: `brew install pnpm` en macOS, o el script oficial en macOS y Linux, `curl -fsSL https://get.pnpm.io/install.sh | sh -` ([otras formas](https://pnpm.io/installation)). Node.js ya no trae Corepack desde la versión 25.

```bash
# Ver las skills disponibles, sin instalar nada
pnpm dlx skills add Hacybeyker/agent-skills --list

# Instalar todas
pnpm dlx skills add Hacybeyker/agent-skills -g -a claude-code universal --skill '*' -y

# Instalar solo algunas (los nombres van separados por espacio)
pnpm dlx skills add Hacybeyker/agent-skills -g -a claude-code universal --skill hb-implement hb-review -y

# Ver las instaladas
pnpm dlx skills ls -g

# Ver si hay cambios en el repo, sin instalar nada
pnpm dlx skills check -g

# Actualizar todas, o solo una
pnpm dlx skills update -g
pnpm dlx skills update -g hb-implement

# Quitar una, o todas las instaladas con la CLI (incluidas las de otros repos)
pnpm dlx skills remove -g --skill hb-implement -y
pnpm dlx skills remove -g --skill '*' -y
```

- `-g` instala para tu usuario (en todos tus proyectos). Sin `-g`, se instala solo en el proyecto actual.
- `-a claude-code universal` elige los agentes: `claude-code` → `~/.claude/skills`; `universal` → `~/.agents/skills` (Gemini en Android Studio, Copilot, Junie, Codex).
- **¿Usas otros agentes?** Quita `-a` y `-y`: la CLI detecta los agentes que tienes y te deja elegir. **No uses `-y` sin `-a`:** instala en todos los agentes que conoce, incluidos los que no usas.
- La CLI guarda **una copia** en `~/.agents/skills` y un enlace en `~/.claude/skills`. Los cambios del repo llegan con `pnpm dlx skills update -g`, no al instante. **Si instalaste con la CLI, actualiza siempre con ese comando:** no copies la carpeta de una skill a mano encima de la instalada, porque una copia a mano la saca del registro de la CLI. `check` compara una huella de cada skill con el repo, así que detecta cualquier cambio aunque la versión de la skill no haya subido.

### Qué no instala ninguna de las dos

Ni las skills externas, ni los plugins de Claude Code, ni ajustes de configuración: los recomendados están en [CATALOG.md](CATALOG.md), con cómo instalarlos.

## Validación

Cada push y cada PR pasan por el workflow `Validate`:

- `agentskills validate` (de [skills-ref](https://pypi.org/project/skills-ref/), la referencia oficial) contra la especificación de Agent Skills.
- `scripts/check_conventions.py` con las convenciones de este repo: prefijo `hb-`, metadata, SemVer, máximo de 500 líneas por `SKILL.md`, enlaces rotos, scripts ejecutables y con sintaxis válida, y que `README.md` y `CATALOG.md` estén al día, con la versión actual de cada skill.
- `scripts/check_version_bump.py`, en cada PR: toda skill cambiada sube su `metadata.version` (SemVer) respecto de la rama base.
- Tests de los scripts en `tests/`, con `unittest` de Python y sin dependencias (los de la plantilla de `hb-stack-cli-bash` usan `bats-core` y `shellcheck`, y se saltan si faltan): `contexto.py` y `dod.py` de `hb-setup`, `report.py` de `hb-implement`, `perf.py` de `hb-performance`, `producto.py` de `hb-product`, `lanzamiento.py` de `hb-launch`, `diseno.py` de `hb-design`, `coach.py` de `hb-coach`, `plantilla.py` de `hb-stack-cli-bash`, `check_conventions.py`, `check_version_bump.py` y `run_tests.py`. `scripts/run_tests.py` los reparte entre varios procesos (una clase de test por proceso) y da el mismo resultado que `python3 -m unittest discover -s tests` en menos tiempo.
- `scripts/test_install.sh`: test de contrato de `install.sh` en un `HOME` temporal (instala dos veces, desinstala y comprueba que no toca carpetas ni enlaces ajenos). Es la interfaz pública que usan los instaladores externos, así que no cambia.
- `shellcheck` sobre los scripts de shell, también los de las plantillas.

El CI corre en `ubuntu-26.04` con todas las herramientas en versiones fijas (actions por SHA, Python 3.13, `skills-ref` 0.1.1, ShellCheck 0.11.0, bats-core 1.14.0), así que no depende de lo que traiga la imagen. Corre además en `macos-26`, con el Bash 3.2 y el Python 3 del sistema, los de una Mac recién configurada, para probar `install.sh`, los scripts y las plantillas de `hb-stack-cli-bash`: en cada PR, solo los tests que puede afectar el cambio (`scripts/run_tests.py --desde`), porque esas máquinas son lentas y escasas; una vez por semana, o a pedido, todos. Si son muchos, se reparten en dos máquinas (`--parte`).

Para correrlo en local:

```bash
python3 -m venv .venv && .venv/bin/pip install skills-ref==0.1.1 shellcheck-py==0.11.0.1
export PATH="$PWD/.venv/bin:$PATH"
for skill in skills/*/; do agentskills validate "$skill"; done
python3 scripts/check_conventions.py
scripts/check_version_bump.py   # compara con origin/main: haz git fetch antes
scripts/run_tests.py
scripts/test_install.sh
git ls-files -z -co --exclude-standard '*.sh' '*.bash' '*.bats' 'skills/*/assets/cli/bin/*' | xargs -0 shellcheck
```

Son los mismos pasos del DoD de `AGENTS.md` y del workflow.

## Proyectos

Cada proyecto necesita un `AGENTS.md` con las secciones `Stack` y `DoD` (lo crea `hb-setup`) y, si usas Claude Code, un `CLAUDE.md` con la línea `@AGENTS.md`. El `AGENTS.md` puede versionarse con el código, quedarse local o vivir en una carpeta fuera del repo. Las skills no se copian dentro de los proyectos.

- **`## Estructura`** describe las unidades del proyecto (módulos, paquetes, carpetas de feature o repos vecinos): dónde está el fuente de cada una, cómo se consume y se pasa a fuente, su DoD, su repo y quién la publica. Todas las skills lo leen antes de tocar código. Cada unidad puede tener un **mapa del módulo** en `<carpeta de contexto>/modules/<identificador>.md`, fuera de git por defecto.
- **Reportes:** la línea `Carpeta de reportes:` es la base común. `hb-implement` escribe en `<base>/implementation/<fecha>-<slug>/`, `hb-performance` en `<base>/performance/` y `hb-review` en `<base>/review/<fecha>-<slug>/`, y cada una deja su fila en `<base>/INDEX.md`. Las tareas viejas en formato plano y una `Carpeta de investigaciones:` ya escrita siguen funcionando donde están.
- **Contexto que ya existía:** si el proyecto trae un `AGENTS.md` antiguo, una copia renombrada (`AGENTS-old.md`), un `CLAUDE.md` con instrucciones o las reglas de otro agente, `hb-setup` migra cada sección a `AGENTS.md`, a un doc referenciado o la descarta con motivo, conserva tal cual lo que mantienen otras skills y no agrega reglas que el proyecto no tenía escritas.
- **Ramas:** ninguna skill crea una rama por su cuenta ni hace `pull`, `merge` o `rebase` para prepararla. `hb-implement` (y `hb-performance`, al pasar una unidad a fuente) pregunta una sola vez si sigue en la rama actual de cada repo o crea una con el nombre que des; sin respuesta, sigue en la actual. `hb-commit` crea una cuando se lo pides. La línea `Repos vecinos:` de `## Estructura` lo ajusta por proyecto.

## Licencia

[MIT](LICENSE)
