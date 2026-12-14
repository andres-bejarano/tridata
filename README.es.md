<p align="center"><sub><a href="README.md">English</a> · <b>Español</b></sub></p>

<h1 align="center"><img src="src/tridata/web/static/icono-app-192.png" width="96" alt="Icono de TriData"><br>TriData</h1>

<p align="center">
  <b>Tu entrenamiento, tu comida y tu recuperación en un solo sitio, con un equipo de IA que lo ve todo a la vez.</b><br>
  <sub>Datos de Garmin · kcal del día · carga de entrenamiento · coach, nutricionista y fisio con la IA que elijas · en el móvil y en el ordenador. Local, privado y sin cuotas.</sub>
</p>

<p align="center"><img src="docs/screenshots/desktop.png" width="820" alt="La versión de ordenador: una sesión de umbral con su pulso y su ritmo, repetición a repetición"><br><sub>La versión de ordenador y, abajo, la del móvil. Capturas reales sacadas con <code>scripts/capturas_readme.py</code> sobre datos inventados.</sub></p>

## Qué es

Tu reloj sabe cómo entrenas, tu app de comida sabe lo que comes y tu analítica está en un cajón:
**ninguno ve el cuadro completo**. TriData lo junta todo en tu ordenador y le pone encima un
**equipo** (entrenador, nutricionista y fisio) que lee tus entrenos, comidas, sueño y análisis a la vez y razona contigo con tus números de verdad. Cambia cosas **solo cuando dices «sí»**.

| Pieza | Dónde vive | Qué hace |
|---|---|---|
| 🖥️ **La app** | En tu PC | Se trae cada día tus datos de Garmin, guarda lo que comes y calcula tu carga y tus kcal. Una versión de ordenador, ancha, para analizar sesiones, tendencias y predicciones de carrera. |
| 📱 **El móvil** | En tu pantalla de inicio | La misma app, instalada como una más: apuntas la comida y miras cómo vas desde cualquier sitio. |
| 🤖 **El equipo** | Tu programa de IA, en tu PC | Coach, nutricionista y fisio sobre todo tu contexto, con cualquier programa de IA que hable MCP. Apuntan comida, peso, cafés y suplementos, cambian o importan tu plan (Markdown), leen los PDF de tus analíticas y preparan una carrera sobre el recorrido real. |

## Capturas

| | | | |
|:---:|:---:|:---:|:---:|
| <img src="docs/screenshots/today.png" width="170" alt="Hoy"><br><sub>**Hoy**: cómo llegas, el entreno y la comida del día</sub> | <img src="docs/screenshots/nutrition.png" width="170" alt="Nutrición"><br><sub>**Nutrición**: tu objetivo de kcal y las comidas por secciones</sub> | <img src="docs/screenshots/fitness.png" width="170" alt="Fitness: tus semanas en horas por zonas de pulso"><br><sub>**Fitness**: tus semanas en horas, por zonas</sub> | <img src="docs/screenshots/weeks.png" width="170" alt="Tus semanas comparadas"><br><sub>**Tus semanas**: horas, km y zonas frente a cualquier periodo</sub> |
| <img src="docs/screenshots/heart-rate.png" width="170" alt="Análisis del pulso, en oscuro"><br><sub>**El pulso** de cada sesión frente al plan</sub> | <img src="docs/screenshots/form.png" width="170" alt="Tu forma"><br><sub>**Tu forma**: forma física, fatiga y frescura</sub> | <img src="docs/screenshots/settings.png" width="170" alt="Ajustes, en oscuro"><br><sub>**Ajustes**: tus datos, tu equipo, en claro u oscuro</sub> | |

## ¿Es para mí?

Sí, si tienes un **reloj Garmin** (obligatorio: de ahí salen los entrenos, el sueño, la VFC y los pasos),
entrenas en serio (triatlón, carrera, bici o natación) y quieres que alguien mire **todo** junto contigo.
Necesitas un **PC encendido** cuando uses la app, **Python 3.10+** y `git`, tu cuenta de **Garmin Connect**,
**Tailscale** (gratis) para el móvil, un **programa de IA que admita servidores MCP locales** (por ejemplo
Claude Code) para el equipo y, si quieres, una cuenta de **Google** para el calendario. Calcula **una hora**. Probado en **Linux**; en macOS debería ir con pequeños cambios (los servicios), y en Windows, con WSL.

## Instalación

### Con tu IA

Clona el repositorio con `git clone` (la dirección está en el botón verde «Code» de GitHub), abre tu IA en esa carpeta (Claude Code con
`claude`, o Codex, Gemini CLI…) y dile:

> Instala TriData siguiendo INSTALL.md

[`INSTALL.md`](INSTALL.md) está escrito para la IA: comprueba tu ordenador, crea el entorno, trae tu
historia de Garmin y deja en marcha la app y la sincronización diaria, contándote cada paso antes de darlo. **Nunca te pide la contraseña de Garmin en el chat**: la escribes tú en `.env`. Sirve cualquier carpeta, aunque su ruta lleve espacios o símbolos.

<details>
<summary><b>Instalar a mano, paso a paso</b></summary>

Con el instalador del repositorio, `scripts/instalar.py` (Python 3.10+ y git), desde la carpeta de TriData:

1. **Comprobar el ordenador** (qué falta y cómo arreglarlo): `python3 scripts/instalar.py comprobar`. Si tu `python3` es anterior a 3.10, añade `--python python3.11`.
2. **Crear el entorno**: `python3 scripts/instalar.py entorno` crea `.venv` con la app (`pip install -e ".[app]"`) y el servidor MCP del equipo (`pip install -e ".[mcp]"`), y `.env` a partir de [`.env.example`](.env.example) si no hay uno.
3. **Rellenar `.env`** (no se sube nunca a git): `GARMIN_EMAIL` y `GARMIN_PASSWORD` (solo para hablar con Garmin); `TRIDATA_HR_MAX` y `TRIDATA_HR_REST` (con ellos se calcula la carga); `TRIDATA_BASAL_KCAL` y `TRIDATA_KCAL_POR_PASO` (solo se leen el primer día; después se cambian en Ajustes). Opcional, `TRIDATA_DOCS`: tu carpeta de papeles de deporte, fuera del repositorio; los PDF de tus analíticas van en su `health/` (se leen ahí y nunca se copian), los GPX de tus carreras, p. ej., en su `routes/` (el equipo no lee ningún fichero fuera de ella), y `tridata backup` deja en su `tridata-backup/` una copia comprimida al día (las 14 últimas, sin credenciales). `comprobar` dice qué claves siguen vacías (nunca sus valores).
4. **Traer tu historia de Garmin**: `.venv/bin/tridata sync --since 2026-01-01`. La primera vez tarda: Garmin limita las peticiones y TriData espera.
5. **Arrancar la app y la sincronización diaria** (Linux): `python3 scripts/instalar.py servicios` escribe dos servicios de tu usuario para esta carpeta: la app, que arranca con el PC, y la sincronización diaria (`daily_update.sh`: copia de seguridad, lo nuevo de Garmin con vueltas y clima, y las exportaciones), cada hora de 08:00 a 14:00 hasta que sale bien y también al encender. Los servicios de otra carpeta no se tocan (`--reemplazar` los sustituye); si mueves la carpeta, vuelve a lanzarlo. En macOS o WSL sin systemd: `.venv/bin/tridata web`.
6. **Abrirla** en <http://127.0.0.1:8765>; `comprobar` dice si responde. El log (`sync.log`) y `exports/` quedan en esta carpeta.
</details>
<details>
<summary><b>En el móvil, con Tailscale</b></summary>

Tailscale es una red privada entre tus dispositivos: sin abrir puertos, nada expuesto a internet, igual en Android que en iPhone.

1. Instala Tailscale en el PC (<https://tailscale.com/download>) y entra con tu cuenta.
2. Publica la app solo dentro de tu red: `sudo tailscale serve --bg 8765`. Te da una dirección del tipo `https://tu-pc.tu-red.ts.net`.
3. Instala la app de Tailscale en el móvil, con **la misma cuenta**, y abre esa dirección.
4. Añádela a la pantalla de inicio. **iPhone**: Safari › **Compartir** › **Añadir a pantalla de inicio** › **Añadir**. **Android**: Chrome › **⋮** › **Instalar aplicación** (o **Añadir a pantalla de inicio**) › **Instalar**. Se abre a pantalla completa, como una app más; si cambia el icono y el móvil sigue enseñando el viejo, borra el acceso directo y vuelve a añadirlo.
</details>
<details>
<summary><b>Google Calendar (opcional)</b></summary>

Las sesiones de tu plan y tus entrenos pueden aparecer en un calendario «TriData» de tu cuenta de Google. Sin esto, Ajustes › Google Calendar dice «sin conectar» y nada habla con Google.

1. En <https://console.cloud.google.com>, crea un proyecto y, en su **Biblioteca**, activa la **Google Calendar API**.
2. Pantalla de consentimiento **Externa**, contigo como usuario de prueba. El permiso lo pide la app al conectar, y solo sobre los calendarios que crea ella.
3. **Credenciales OAuth** de tipo **App de escritorio**; descarga el JSON **fuera** del repositorio.
4. En `.env`, `TRIDATA_GOOGLE_CLIENTE=` y la ruta de ese JSON; reinicia `tridata web` y, **desde el PC**, Ajustes › Google Calendar › **Conectar Google Calendar**. El permiso se guarda en `~/.tridata/google-token.json`.
5. En modo **Prueba**, Google caduca el permiso a los **7 días**. Para evitarlo, **publica la app** («En producción») sin verificación: pide una página principal y una política de privacidad, y avisa de «app no verificada» (se acepta: es la tuya). **Desconectar** en Ajustes retira el permiso y lo borra del PC.
</details>

## Úsalo con tu IA

TriData trae un **servidor MCP**, `tridata-mcp`, que corre en tu PC por *stdio*: cualquier programa de
IA que admita servidores MCP locales puede leer tus entrenos, tu comida y tu recuperación y, con tu «sí», escribir.

<details>
<summary><b>Qué programas de IA se conectan (MCP)</b>, según su documentación oficial a 2 de diciembre de 2026</summary>

`python3 scripts/instalar.py mcp` te imprime la línea de tu programa con tu carpeta ya puesta.

| Programa | ¿MCP local? | Cómo se conecta TriData | Fuente |
|---|---|---|---|
| **Claude Code** | ✅ | `claude mcp add --scope project tridata -- /ruta/a/tridata/.venv/bin/tridata-mcp` (en la carpeta del proyecto de tu coach) | [Claude Code · MCP](https://code.claude.com/docs/en/mcp) |
| **Claude Desktop** | ✅ | En `claude_desktop_config.json`, dentro de `mcpServers`: `"tridata": {"command": "/ruta/a/tridata/.venv/bin/tridata-mcp"}` | [Connect to local MCP servers](https://modelcontextprotocol.io/docs/develop/connect-local-servers) |
| **ChatGPT** | ⚠️ No directamente | Se conecta a servidores **remotos** por URL; para uno de tu PC, OpenAI ofrece **Secure MCP Tunnel** (un `tunnel-client` que puede lanzar un comando stdio), según los permisos de tu cuenta. | [Developer mode](https://developers.openai.com/api/docs/guides/developer-mode) · [Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels) |
| **Gemini CLI** | ✅ | `gemini mcp add tridata /ruta/a/tridata/.venv/bin/tridata-mcp` | [Gemini CLI · MCP servers](https://geminicli.com/docs/tools/mcp-server/) |
| **VS Code** (Copilot) | ✅ | **MCP: Add Server** → **Command (stdio)** → la ruta de `tridata-mcp` | [VS Code · MCP servers](https://code.visualstudio.com/docs/copilot/customization/mcp-servers) |
</details>
<details>
<summary><b>Tu equipo, paso a paso (con Claude Code)</b></summary>

1. Instala Claude Code (<https://claude.com/claude-code>) y conéctale TriData con su línea de arriba.
2. Crea una carpeta para tu equipo, p. ej. `~/coach`, con un `AGENTS.md` que diga quién eres y cómo quieres que te hable, y un `CLAUDE.md` con una sola línea, `@AGENTS.md` (con otro programa, pon el texto donde lea sus instrucciones). Una base para empezar:
   ```markdown
   # Mi equipo: entrenador, nutricionista y fisio

   Aquí no se programa: eres mi equipo. Responde como 🏃 Entrenador, 🥗 Nutricionista o
   🩺 Fisio según lo que pregunte, con mis números de TriData (empieza por `get_contexto`).
   Antes de juzgar una sesión, abre sus vueltas. Para cambiar algo, enséñame lo que vas a
   guardar y espera mi «sí». Respuestas cortas: te escribo desde el móvil.

   Sobre mí: objetivo, próxima carrera, molestias…
   ```
3. `cd ~/coach && claude` y prueba *«¿cómo voy esta semana?»*. **Desde el móvil:** activa **Remote Control** en esa sesión y háblale desde la app de Claude.
4. **Solo leen:** `get_contexto`, `list_activities`, `get_activity`, `get_daily_metrics`, `get_training_load`, `get_weekly_summary`, `get_records`, `get_recetas`, `get_rutas`, `get_perfil_ruta`, `get_analiticas_pendientes`, `preparar_cambio`, `preparar_plan`, `preparar_transcripcion`. **Escriben, siempre tras tu «sí»:** `hacer_cambio`, `apuntar_comida`, `apuntar_peso`, `apuntar_toma`, `apuntar_leche_cafes`, `importar_plan`, `guardar_transcripcion`. Cada cambio deja una nota en Ajustes › Lo que ha hecho el coach.
</details>

## Qué hay en la app

| Pantalla | Qué ves |
|---|---|
| **Hoy** | Cómo llegas (sueño, VFC, frescura, pulso en reposo), el entreno del día, la comida con sus macros, la semana por deporte, tu próxima carrera y tu peso. |
| **Nutrición** | Objetivo a partir de tu gasto basal, tus pasos de Garmin y el déficit elegido; comidas por secciones con macros, recetas con versiones, tara de la olla, más de 80 alimentos comunes; balance y peso entre dos fechas cualesquiera; suplementación. |
| **Fitness** | Tu forma (forma física, fatiga y frescura, con su fórmula), tus semanas en horas, km, carga o zonas por deporte comparadas con cualquier periodo, el pulso de cada sesión segundo a segundo sobre tus zonas, y tu plan, que va a tu reloj Garmin y, si quieres, a Google Calendar. |
| **Ajustes** | Tus datos, gasto basal, kcal por paso, déficit, pulso y zonas (con su origen), carreras, tema oscuro, Google Calendar y lo que ha hecho el coach. |
| **Ordenador** | En pantalla grande: sesiones con la deriva del pulso y repetición a repetición, tendencias, predicción de carrera y nutrición por semanas. |

La carga es **TRIMP de Banister calculado con el pulso** (máximo y reposo), no el TSS de potencia; CTL y ATL son medias exponenciales de 42 y 7 días.

## Privacidad

- Todo vive en `~/.tridata/data.sqlite3`, en tu PC, con copia verificada antes de cada sincronización (en `tridata-backup/` de `TRIDATA_DOCS`, comprimida; sin ella, en `~/.tridata/backups/`). Sin nube nuestra, sin cuenta y sin telemetría.
- La app no llama a ninguna IA ni necesita clave de API. Lo que preguntas al equipo pasa por **tu** programa de IA, y su proveedor recibe lo que el equipo lee para contestarte.
- Con Tailscale, la app solo se ve desde tus dispositivos. `tridata comprobar-privados` busca los valores de tus analíticas en el código, el historial de git y los logs, y solo imprime cuántas veces aparecen.
- La política de privacidad del proyecto, con lo que hace con tu cuenta de Google: [docs/privacy.html](docs/privacy.html).

<details>
<summary><b>Comandos</b></summary>

| Comando | Hace |
|---|---|
| `tridata web` | Arranca la app (`--host` y `--port` para cambiar dónde escucha). |
| `tridata sync` | Trae lo nuevo de Garmin (`--since` para rellenar historia, `--revalidate-days` para revisar días recientes). |
| `tridata backup` | Copia verificada en `.tar.gz` en `tridata-backup/` de `TRIDATA_DOCS` (sin ella, `~/.tridata/backups/`). |
| `tridata export` y `export-*` | En Markdown o JSON: métricas, carrera, bici, natación, fuerza, carga y nutrición. |
| `tridata show-laps` | Las vueltas de una actividad. |
| `tridata comprobar-privados` | Busca tus valores de salud donde no deben estar. |
| `tridata-mcp` | El servidor MCP del equipo. |
</details>
<details>
<summary><b>Para desarrollar</b></summary>

`pip install -e ".[dev]"` y `scripts/check.sh` (ruff + mypy, toda la batería de tests, gitleaks y pip-audit). Los tests se escriben antes que el código, corren con un `HOME` temporal, no llaman a servicios de pago y nunca usan datos de salud reales. Las pantallas tienen sus propias pruebas en un Chromium de verdad: `pip install -e ".[dev,e2e]" && python -m playwright install chromium`, y después `pytest tests/e2e`. Estas capturas: `PYTHONPATH=src python scripts/capturas_readme.py` (datos inventados).

`src/tridata/`: `cli.py` (el comando `tridata`) · `garmin_client.py` y `sync.py` (Garmin Connect, reintentos y revisión) · `storage.py` (SQLite) · `metrics.py` (TRIMP, CTL / ATL / TSB) · `fitness.py` · `hoy.py` · `nutricion/` · `plan/` · `calendario/` · `conversaciones/` (el contexto del equipo) · `mcp_server.py` · `web/` (Starlette + HTML, CSS y JS sin frameworks).
</details>

## Lo que viene

- [x] Datos de Garmin, comida, kcal y macros · Hoy y Fitness · el equipo con tu «sí» · plan, reloj y Google Calendar
- [x] Análisis por periodos, el pulso segundo a segundo, instalación con tu IA y la versión de ordenador
- [ ] Micronutrientes

## Licencia

MIT. Mira [LICENSE](LICENSE).
