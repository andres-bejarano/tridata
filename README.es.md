<p align="center"><sub><a href="README.md">English</a> · <b>Español</b></sub></p>

<p align="center"><img src="src/tridata/web/static/icono-app-192.png" width="120" alt="Icono de TriData"></p>

<h1 align="center">TriData</h1>

<p align="center">
  <b>Tu entrenamiento, tu comida y tu recuperación en un solo sitio, con un equipo de IA que lo ve todo a la vez.</b><br>
  Datos de Garmin · kcal del día · carga de entrenamiento · coach, nutricionista y fisio con la IA que elijas · app en el móvil.<br>
  <sub>Local, privado y sin cuotas: todo vive en tu ordenador.</sub>
</p>

<p align="center">
  <img src="docs/screenshots/today.png" width="200" alt="Hoy: cómo llegas, el entreno del día y las kcal que te quedan">
  <img src="docs/screenshots/nutrition.png" width="200" alt="Nutrición: el objetivo del día y las comidas por secciones">
  <img src="docs/screenshots/fitness.png" width="200" alt="Fitness: tu forma y tus semanas">
</p>
<p align="center"><sub>Capturas reales de la app, sacadas con <code>scripts/capturas_readme.py</code> sobre datos inventados.</sub></p>

---

## Qué es

Tu reloj sabe cómo entrenas. Tu app de comida sabe lo que comes. Tu analítica está en un cajón.
**Ninguno ve el cuadro completo**, y por eso los consejos que recibes son genéricos.

TriData lo junta todo en tu ordenador y le pone encima un **equipo**: entrenador, nutricionista y
fisio. El equipo lee tus entrenos, tus comidas, tu sueño y tus análisis **a la vez**, y razona
contigo con tus números de verdad.

> «Quiero bajar de 45 minutos en 10K dentro de seis semanas, pero esta semana he dormido mal y estoy en déficit.»
>
> Con TriData ese plan se negocia, no se recibe.

Son tres piezas que trabajan juntas:

| Pieza | Dónde vive | Qué hace |
|---|---|---|
| 🖥️ **La app** | En tu PC | Se trae cada día tus datos de Garmin, guarda lo que comes y calcula tu carga y tus kcal. |
| 📱 **El móvil** | En tu pantalla de inicio | La misma app, instalada como una más. Apuntas la comida y miras cómo vas desde cualquier sitio. |
| 🤖 **El equipo** | Tu programa de IA, en tu PC | Coach, nutricionista y fisio. Ven todo tu contexto y cambian cosas **solo cuando dices «sí»**. Funciona con cualquier programa que admita MCP (abajo, cuáles). |

## Puntos fuertes

- **Todo tu contexto, de una vez.** Entrenos con vueltas y clima, carga (CTL / ATL / TSB), zonas
  de pulso, sueño, VFC, pulso en reposo, comidas, peso, analíticas y prueba de esfuerzo. Nada de
  copiar y pegar entre apps.
- **Cuenta calorías de verdad.** Tu objetivo del día sale de tu gasto basal, tus pasos de Garmin y
  el nivel de déficit que elijas. Apuntas por secciones, con macros, recetas con versiones, tara de
  la olla y más de 80 alimentos comunes ya cargados. El balance y el peso se ven entre las fechas que quieras.
- **Analiza tu entrenamiento.** **Tu forma**: forma física, fatiga y frescura en el tiempo, con la
  fórmula a un toque. **Tus semanas**: horas, km, carga o zonas por deporte, comparadas con el periodo
  anterior o con hace un año. **El pulso de cada sesión**, segundo a segundo sobre tus zonas (con los
  colores de Garmin) y frente a lo que pedía el plan.
- **Un equipo que actúa, no solo opina.** Apunta comida, peso, cafés y suplementos. Cambia el plan,
  importa un plan en Markdown, lee el PDF de tu última analítica y prepara una carrera sobre el
  perfil real del recorrido. Siempre te enseña antes lo que va a guardar y espera tu «sí».
- **Plan, reloj y calendario.** Lleva tu plan semana a semana, manda las sesiones a tu reloj
  Garmin y, si quieres, las pone en tu Google Calendar.
- **Claro u oscuro.** Hecha para el móvil, con tema oscuro desde Ajustes.
- **Privado de verdad y sin cuotas.** Un único fichero SQLite en tu PC, con copia verificada antes
  de cada sincronización. Sin nube nuestra, sin cuenta y sin telemetría. La app no llama a ninguna
  IA de pago ni necesita clave de API: el equipo usa el programa de IA que ya tengas.

## Capturas

| | | |
|:---:|:---:|:---:|
| <img src="docs/screenshots/weeks.png" width="180" alt="Tus semanas"><br><sub>**Tus semanas** — horas, km y zonas, comparadas con cualquier periodo</sub> | <img src="docs/screenshots/heart-rate.png" width="180" alt="Análisis del pulso, en oscuro"><br><sub>**Análisis del pulso** — tu pulso frente al plan, por tiempo o por km</sub> | <img src="docs/screenshots/form.png" width="180" alt="Tu forma"><br><sub>**Tu forma** — forma física, fatiga y frescura, con la fórmula a un toque</sub> |
| <img src="docs/screenshots/settings.png" width="180" alt="Ajustes, en oscuro"><br><sub>**Ajustes** — tus datos, tu equipo y Google Calendar, en claro u oscuro</sub> | <img src="docs/screenshots/today.png" width="180" alt="Hoy"><br><sub>**Hoy** — cómo llegas, el entreno y la comida del día</sub> | <img src="docs/screenshots/nutrition.png" width="180" alt="Nutrición"><br><sub>**Nutrición** — tu objetivo de kcal y las comidas por secciones</sub> |

## ¿Es para mí?

Sí, si tienes un **reloj Garmin**, entrenas en serio (triatlón, carrera, bici o natación) y quieres
que alguien mire **todo** junto contigo. **Garmin es obligatorio**: de ahí salen los entrenos, el
sueño, la VFC y los pasos.

> ⚠️ **Siendo sinceros:** clonas un repositorio y tu IA hace el resto (o sigues seis pasos a mano),
> pero el fichero de configuración lo rellenas tú y la app corre en tu PC. Calcula **una hora**. Está
> probado en **Linux**. En macOS debería funcionar con pequeños cambios (los servicios), y en
> Windows, con WSL.

Necesitas:

- Un **PC que esté encendido** cuando quieras usar la app (es el servidor).
- **Python 3.10 o superior** y `git`.
- Tu cuenta de **Garmin Connect**.
- **Tailscale** (gratis), para ver la app en el móvil, Android o iPhone, también fuera de casa.
- Para el equipo: un **programa de IA que admita servidores MCP locales**, por ejemplo Claude Code
  (mira [Úsalo con tu IA](#úsalo-con-tu-ia)).
- Opcional: una cuenta de **Google**, para el calendario.

## Instalación

### Con tu IA (lo fácil)

Clona el repositorio:

```bash
git clone <la dirección de este repositorio>   # el botón verde «Code» de GitHub
cd tridata
```

Abre tu IA en esa carpeta (Claude Code con `claude`, o Codex, Gemini CLI…) y dile:

> Instala TriData siguiendo INSTALL.md

[`INSTALL.md`](INSTALL.md) está escrito para la IA: comprueba tu ordenador, crea el entorno, trae tu
historia de Garmin y deja en marcha la app y la sincronización diaria, contándote cada paso antes de
darlo. **Nunca te pide la contraseña de Garmin en el chat**: la escribes tú en el fichero `.env`
cuando te lo diga. Funciona en cualquier carpeta, aunque su ruta lleve espacios o símbolos.

### A mano, paso a paso

Los mismos pasos, con el instalador del repositorio, `scripts/instalar.py` (solo necesita Python
3.10 o superior y git). Desde la carpeta de TriData:

1. **Comprobar el ordenador.** Dice qué falta y cómo arreglarlo:
   ```bash
   python3 scripts/instalar.py comprobar
   ```
   Si tu `python3` es anterior a 3.10, pásale uno más nuevo: `--python python3.11`.
2. **Crear el entorno.** Crea `.venv`, instala en él la app y el servidor MCP del equipo, y crea
   `.env` a partir de [`.env.example`](.env.example) (solo si aún no hay uno). Dentro de `.venv` es
   `pip install -e ".[app]"` (la app) y `pip install -e ".[mcp]"` (el servidor MCP del equipo):
   ```bash
   python3 scripts/instalar.py entorno
   ```
3. **Conectar Garmin y tus datos.** Abre `.env` y rellena lo que pide. `.env` no se sube nunca a git.
   - `GARMIN_EMAIL` y `GARMIN_PASSWORD`: tu cuenta de Garmin Connect. Solo se usan para hablar con Garmin.
   - `TRIDATA_HR_MAX` y `TRIDATA_HR_REST`: tu pulso máximo y en reposo. Con ellos se calcula la carga.
   - `TRIDATA_BASAL_KCAL` y `TRIDATA_KCAL_POR_PASO`: tu gasto basal y las kcal por paso. Solo se leen
     el primer día; después se cambian en **Ajustes**.
   - Opcional, `TRIDATA_DOCS`: tu carpeta de papeles de deporte, fuera del repositorio (por ejemplo, una carpeta
     de tu nube sincronizada en el PC). Los PDF de tus analíticas van en su `health/` (se leen ahí y nunca se
     copian) y los GPX de tus carreras, p. ej., en su `routes/`: el equipo no lee ningún fichero fuera de ella.
     `tridata backup` deja en su `tridata-backup/` una copia comprimida al día (las 14 últimas) y ninguna
     credencial entra en ella.

   `python3 scripts/instalar.py comprobar` te dice qué claves siguen vacías (nunca sus valores).
4. **Traer tu historia de Garmin**, desde la fecha que quieras. La primera vez tarda: Garmin limita
   las peticiones y TriData espera cuando hace falta.
   ```bash
   .venv/bin/tridata sync --since 2026-01-01
   ```
5. **Arrancar la app y la sincronización diaria** (Linux). Escribe dos servicios de tu usuario, para
   esta carpeta: la app, que arranca con el PC, y la sincronización diaria (`daily_update.sh`: copia de
   seguridad, lo nuevo de Garmin con vueltas y clima, y las exportaciones), cada hora de 08:00 a 14:00
   hasta que sale bien, y también al encender el PC si estaba apagado:
   ```bash
   python3 scripts/instalar.py servicios
   ```
   Si ya hay servicios de TriData de otra carpeta, te lo dice y no los toca (`--reemplazar` los
   sustituye). Si mueves la carpeta, vuelve a lanzarlo. En macOS o Windows (WSL sin systemd), arranca
   la app a mano con `.venv/bin/tridata web`.
6. **Abrirla.** `python3 scripts/instalar.py comprobar` dice si la app responde; abre
   <http://127.0.0.1:8765> en el navegador del PC. El log (`sync.log`) y las exportaciones
   (`exports/`) quedan en esta carpeta.

## En el móvil, con Tailscale

La app la sirve tu PC. Para verla desde el móvil, también fuera de casa, sin abrir puertos ni
exponerla a internet, usa **Tailscale**: una red privada entre tus dispositivos. **Da igual que tu
móvil sea Android o iPhone**: los pasos son los mismos.

1. Instala Tailscale en el PC (<https://tailscale.com/download>) y entra con tu cuenta.
2. En el PC, publica la app **solo dentro de tu red de Tailscale**:
   ```bash
   sudo tailscale serve --bg 8765
   ```
   Te dará una dirección del tipo `https://tu-pc.tu-red.ts.net`.
3. Instala la app de **Tailscale** en el móvil y entra con **la misma cuenta**.
4. Abre esa dirección en el móvil y añádela a la pantalla de inicio:

| 📱 iPhone | 🤖 Android |
|---|---|
| Ábrela en **Safari**. | Ábrela en **Chrome**. |
| Toca **Compartir** (el cuadrado con la flecha hacia arriba). | Toca el menú **⋮** de arriba a la derecha. |
| Baja y elige **Añadir a pantalla de inicio**. | Elige **Instalar aplicación** (o **Añadir a pantalla de inicio**). |
| Toca **Añadir**. | Confirma con **Instalar**. |

Aparece el icono de TriData. Se abre a pantalla completa, como una app más.

> Si cambia el icono y en el móvil sigue saliendo el viejo, borra el acceso directo y vuelve a añadirlo.

## Google Calendar (opcional)

Si quieres, las sesiones de tu plan y los entrenos hechos aparecen en un calendario «TriData» de tu
cuenta de Google. Sin configurarlo, **Ajustes › Google Calendar** dice «sin conectar» y nada habla con Google.

1. En <https://console.cloud.google.com>, crea un proyecto y, en la **Biblioteca**, activa la
   **Google Calendar API** (un proyecto nuevo no la trae activada).
2. Pantalla de consentimiento **Externa**, contigo como usuario de prueba. El permiso no se escribe a
   mano: la app lo pide al conectar, y solo sobre los calendarios que crea ella.
3. Crea unas credenciales **OAuth de tipo «App de escritorio»** y descarga el JSON **fuera** del repositorio.
4. En `.env`, apunta `TRIDATA_GOOGLE_CLIENTE=/ruta/al/client.json`, reinicia `tridata web` y, **desde el PC**,
   toca **Ajustes › Google Calendar › Conectar Google Calendar**. El permiso se guarda en `~/.tridata/google-token.json`.

> En modo **Prueba**, Google caduca el permiso a los **7 días** y hay que volver a conectar. Para que no
> caduque, **publica la app** («En producción») sin pedir verificación: te pedirá una página principal y una
> política de privacidad, y al conectar avisará de «app no verificada» (se acepta: es la tuya).
> «Desconectar» en Ajustes retira el permiso y lo borra del PC.

## Úsalo con tu IA

El equipo no está atado a un modelo. TriData trae un **servidor MCP** (`tridata-mcp`), y MCP es un
estándar abierto: cualquier programa de IA que lo hable puede leer tus entrenos, tu comida y tu
recuperación y, con tu «sí», escribir. El servidor corre **en tu PC** y se conecta por *stdio*: el
programa de IA lo arranca como un proceso local. Por eso sirve cualquier programa que admita
**servidores MCP locales**.

`python3 scripts/instalar.py mcp` te imprime estas líneas con tu carpeta ya puesta.

Lo que dice hoy la documentación oficial de cada uno (consultada el **2 de diciembre de 2026**):

| Programa | ¿Servidor MCP local? | Cómo se conecta TriData | Fuente |
|---|---|---|---|
| **Claude Code** | ✅ Sí | `claude mcp add --scope user tridata -- /ruta/a/tridata/.venv/bin/tridata-mcp` | [Claude Code · MCP](https://code.claude.com/docs/en/mcp) |
| **Claude Desktop** (macOS, Windows, Linux) | ✅ Sí | En `claude_desktop_config.json`, dentro de `mcpServers`: `"tridata": {"command": "/ruta/a/tridata/.venv/bin/tridata-mcp"}` | [Connect to local MCP servers](https://modelcontextprotocol.io/docs/develop/connect-local-servers) |
| **ChatGPT** | ⚠️ No directamente | ChatGPT se conecta a servidores **remotos** por URL (SSE o HTTP en streaming). Para uno de tu PC, OpenAI ofrece **Secure MCP Tunnel**: un `tunnel-client` que corre a su lado y puede lanzar un comando stdio. Depende de los permisos de tu cuenta o de tu espacio de trabajo. | [Developer mode](https://developers.openai.com/api/docs/guides/developer-mode) · [Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels) |
| **Gemini CLI** | ✅ Sí | `gemini mcp add tridata /ruta/a/tridata/.venv/bin/tridata-mcp` | [Gemini CLI · MCP servers](https://geminicli.com/docs/tools/mcp-server/) |
| **VS Code** (GitHub Copilot) | ✅ Sí | **MCP: Add Server** → **Command (stdio)** → la ruta de `tridata-mcp` | [VS Code · MCP servers](https://code.visualstudio.com/docs/copilot/customization/mcp-servers) |

### Tu equipo, paso a paso (con Claude Code)

1. Instala Claude Code (<https://claude.com/claude-code>) y conéctale TriData con la línea de la tabla.
2. Crea una carpeta para tu equipo, por ejemplo `~/coach`, con un `AGENTS.md` que diga quién eres
   y cómo quieres que te hable. Una base para empezar:
   ```markdown
   # Mi equipo: entrenador, nutricionista y fisio

   Aquí no se programa: eres mi equipo. Responde como 🏃 Entrenador, 🥗 Nutricionista o
   🩺 Fisio según lo que pregunte, con mis números de TriData (empieza por `get_contexto`).
   Antes de juzgar una sesión, abre sus vueltas. Para cambiar algo, enséñame lo que vas a
   guardar y espera mi «sí». Respuestas cortas: te escribo desde el móvil.

   Sobre mí: objetivo, próxima carrera, molestias…
   ```
   Añade también `CLAUDE.md` con una sola línea, `@AGENTS.md`. Con otro programa, pon ese mismo texto
   donde ese programa lea sus instrucciones.
3. Ábrelo: `cd ~/coach && claude`. Prueba: *«¿cómo voy esta semana?»*.
4. **Desde el móvil:** activa **Remote Control** en esa sesión de Claude Code (mira la
   documentación de Claude Code) y háblale desde la app de Claude.

Herramientas del equipo:

- **Solo leen:** `get_contexto`, `list_activities`, `get_activity`, `get_daily_metrics`,
  `get_training_load`, `get_weekly_summary`, `get_records`, `get_recetas`, `get_rutas`,
  `get_perfil_ruta`, `get_analiticas_pendientes`, `preparar_cambio`, `preparar_plan` y
  `preparar_transcripcion`.
- **Escriben, siempre tras tu «sí»:** `hacer_cambio`, `apuntar_comida`, `apuntar_peso`,
  `apuntar_toma`, `apuntar_leche_cafes`, `importar_plan` y `guardar_transcripcion`.

Cada cambio deja una nota en **Ajustes › Lo que ha hecho el coach**.

## Qué hay en la app

| Pantalla | Qué ves |
|---|---|
| **Hoy** | De un vistazo: cómo llegas (sueño, VFC, frescura y pulso en reposo), el entreno del día, la comida con sus macros, la semana por deporte, tu próxima carrera y tu peso. |
| **Nutrición** | El objetivo del día, las comidas por secciones, el balance y el peso entre dos fechas, tus recetas y la suplementación. |
| **Fitness** | Tu forma (forma física, fatiga y frescura, con su fórmula), tus semanas por deporte, el análisis del pulso de cada sesión y tu plan. |
| **Ajustes** | Tus datos, gasto basal, kcal por paso, nivel de déficit, pulso y zonas (con su origen), carreras, tema oscuro, Google Calendar y lo que ha hecho el coach. |

La carga es **TRIMP de Banister calculado con el pulso** (con tu máximo y tu reposo), no el TSS
de potencia. CTL y ATL son medias exponenciales de 42 y 7 días.

## Privacidad

- Todo vive en `~/.tridata/data.sqlite3`, en tu PC, con copia verificada antes de cada
  sincronización (en `tridata-backup/` de `TRIDATA_DOCS`, comprimida; sin ella, en `~/.tridata/backups/`).
- La app no llama a ninguna IA. Lo que preguntas al equipo pasa por **tu** programa de IA, y su
  proveedor recibe lo que el equipo lee para contestarte.
- Con Tailscale, la app solo se ve desde tus dispositivos: nada queda abierto a internet.
- `tridata comprobar-privados` revisa el código, el historial de git y los logs buscando los
  valores de tus analíticas. Solo imprime cuántas veces aparecen, nunca los valores.
- La política de privacidad del proyecto, con lo que hace con tu cuenta de Google: [docs/privacy.html](docs/privacy.html).

## Comandos

| Comando | Hace |
|---|---|
| `tridata web` | Arranca la app (`--host` y `--port` para cambiar dónde escucha). |
| `tridata sync` | Trae lo nuevo de Garmin (`--since` para rellenar historia, `--revalidate-days` para revisar días recientes). |
| `tridata backup` | Copia verificada de los datos: un `.tar.gz` en `tridata-backup/` de `TRIDATA_DOCS` (sin ella, en `~/.tridata/backups/`). |
| `tridata export` y `export-*` | Exportaciones en Markdown o JSON: métricas, carrera, bici, natación, fuerza, carga y nutrición. |
| `tridata show-laps` | Las vueltas de una actividad. |
| `tridata comprobar-privados` | Busca tus valores de salud donde no deben estar. |
| `tridata-mcp` | El servidor MCP del equipo. |

## Para desarrollar

```bash
pip install -e ".[dev]"
scripts/check.sh        # ruff + mypy, toda la batería de tests, gitleaks y pip-audit
```

Los tests se escriben antes que el código, corren con un `HOME` temporal, no llaman a servicios
de pago y nunca usan datos de salud reales. Las pantallas del móvil tienen sus propias pruebas en
un Chromium de verdad: `pip install -e ".[dev,e2e]" && python -m playwright install chromium`,
y después `pytest tests/e2e`. Las capturas de este README se rehacen con
`PYTHONPATH=src python scripts/capturas_readme.py` (datos inventados, nunca los tuyos).

```
src/tridata/
├── cli.py                # el comando `tridata`
├── garmin_client.py      # Garmin Connect
├── sync.py               # sincronización incremental, reintentos y revisión
├── storage.py            # el almacén SQLite local
├── metrics.py            # TRIMP por pulso, CTL / ATL / TSB
├── fitness.py · hoy.py   # lo que enseñan Fitness y Hoy
├── nutricion/            # comidas, objetivo de kcal, balance, peso y recetas
├── plan/ · calendario/   # el plan, el reloj y Google Calendar
├── conversaciones/       # el contexto del equipo y lo que hace desde el PC
├── mcp_server.py         # `tridata-mcp`
└── web/                  # la app (Starlette + HTML, CSS y JS sin frameworks)
```

## Lo que viene

- [x] Datos de Garmin, comida y kcal, recetas, balance y peso
- [x] Hoy y Fitness: carga, semanas por deporte y recuperación
- [x] El equipo en el PC: entrenador, nutricionista y fisio, con tu «sí»
- [x] Plan, reloj Garmin y Google Calendar
- [x] Análisis por periodos: elegir semanas o meses y compararlos
- [x] El pulso segundo a segundo dentro de cada sesión
- [x] Macros en la comida del día
- [ ] Micronutrientes
- [ ] Versión de escritorio para analizar en pantalla grande
- [x] Instalación más sencilla para cualquiera: clónalo y pídeselo a tu IA

## Licencia

MIT. Mira [LICENSE](LICENSE).
