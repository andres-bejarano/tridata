# AGENTS.md — tridata

Repo de código de «TriData: datos de entrenamiento de triatlón desde Garmin». Se orquesta
desde su meta-repo (la carpeta padre; ver `repos.yaml` allí). Aquí solo vive el código de la
aplicación. **El repo es público.**

> **To install TriData or start using it, follow [`INSTALL.md`](INSTALL.md)** (if the person wants to
> install it, that file is for you, the AI: step by step, telling them each step first, never asking for
> their passwords). Lo que sigue es para desarrollar TriData.

## Comandos (literales, probados; los usa el método en cada cierre)

Todos se lanzan desde la raíz del checkout (`main/` o tu worktree) con el entorno de
desarrollo activo: `source ~/.venvs/tridata-dev/bin/activate`. Los scripts de `scripts/ci/`
usan el `python` activo y ponen el `src/` de ese checkout por delante, así que cada worktree
se comprueba a sí mismo.

| Para… | Comando |
|---|---|
| Levantar el entorno desde cero | `~/anaconda3/envs/tridata/bin/python -m venv ~/.venvs/tridata-dev && ~/.venvs/tridata-dev/bin/python -m pip install --upgrade pip && ~/.venvs/tridata-dev/bin/python -m pip install -e ".[dev]"` (y gitleaks, ver abajo) |
| Correr la suite completa: en varios procesos a la vez, por fichero (pytest-xdist, unidad 187); por defecto tantos como CPU, sin pasar de lo que cabe en la memoria libre (~700 MB cada uno: un Chromium y su servidor) ni de 8 — aquí, 8: ~5 min en vez de ~26 en serie | `scripts/ci/full-suite` · en serie, un solo proceso como antes (para depurar): `TRIDATA_SUITE_PROCESOS=1 scripts/ci/full-suite` · `TRIDATA_SUITE_PROCESOS=<n>` fija cuántos |
| Correr los linters | `scripts/ci/lint` |
| Lanzar una instancia para que la use el usuario (solo lectura: la carga de entreno CTL/ATL/TSB) | `tridata export-pmc --out /tmp/tridata-pmc.md` → se abre con `less /tmp/tridata-pmc.md` |
| Instalar y correr el E2E de la pantalla del móvil (extra `e2e`, fuera de `dev` y del CI; sin él `tests/e2e/` se salta) | `python -m pip install -e ".[dev,e2e]" && python -m playwright install chromium`, y luego `TRIDATA_CAPTURAS=../../.runtime/<unidad>/capturas PYTHONPATH=src python -m pytest -q tests/e2e` (las capturas solo si se pone `TRIDATA_CAPTURAS`) |
| Comprobación de seguridad | `scripts/ci/security` |
| Todo seguido (lint, suite, seguridad) | `scripts/check.sh` |
| Activar el hook de pre-commit (una vez por clon): rechaza el commit si lleva PDFs, GPX reales, `inscripciones/`, `deficit*`, `.env*` o un secreto que vea gitleaks (sin gitleaks, también rechaza); `scripts/ci/lint` repite lo de los ficheros sobre todo el árbol | `git config core.hooksPath scripts/hooks` |
| Parar / limpiar | `rm -f /tmp/tridata-pmc.md && deactivate` (el entorno entero: `rm -rf ~/.venvs/tridata-dev`) |

Instalar gitleaks (versión fijada y suma SHA-256 comprobada; es la misma que usa GitHub):

```bash
V=8.30.1; SHA=551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb
cd "$(mktemp -d)"
curl -fsSLO "https://github.com/gitleaks/gitleaks/releases/download/v$V/gitleaks_${V}_linux_x64.tar.gz"
echo "$SHA  gitleaks_${V}_linux_x64.tar.gz" | sha256sum -c -
tar -xzf "gitleaks_${V}_linux_x64.tar.gz" gitleaks
install -m 0755 gitleaks ~/.local/bin/gitleaks
gitleaks version
```

GitHub Actions corre los mismos tres scripts: `.github/workflows/tests.yml` (suite, Python
3.10 y 3.11) y `.github/workflows/quality-security.yml` (lint y seguridad en paralelo, en cada
PR, al entrar en `master` y cada lunes). Dependabot propone las actualizaciones.

## Qué necesita esta máquina

- Python 3.11 del entorno conda `~/anaconda3/envs/tridata` **solo como base del venv**: no corre
  nada ni se instala nada en él. `python3` del sistema es 3.8 y no sirve.
- El venv `~/.venvs/tridata-dev` con el extra `dev` (pytest, ruff, mypy, pip-audit, mcp, starlette).
  Instalado en editable, apunta al checkout desde el que se instaló: si ese worktree se
  borra, se reinstala con `~/.venvs/tridata-dev/bin/python -m pip install -e ".[dev]"`. Es el
  **único entorno que corre TriData** en esta máquina: la web (`tridata-web.service`), el MCP
  (`tridata-mcp`) y la rutina diaria de las 08:00 (unidad 156: `tridata-sync.service` + timer
  `tridata-sync`, que corre el `daily_update.sh` de `main/` con `TRIDATA=` el `tridata` de este
  venv y `DATOS_DIR=` la carpeta donde siguen `sync.log`, `exports/` y `deficit/`).
  `scripts/ci/security` sale en rojo si el servicio de la rutina apunta a otro entorno
  (`scripts/ci/entorno_rutina.py`): ese no lo audita nadie.
- `gitleaks` 8.30.1 en `~/.local/bin` (que está en el `PATH`). Sin él, `scripts/ci/security`
  sale en rojo y dice qué instalar.
- **Google Calendar (opcional)**: las sesiones del plan y los entrenos hechos van al calendario
  «TriData» de la cuenta de Google del usuario (`calendario/`). Sin configurarlo, Ajustes dice
  «sin conectar» y nada habla con Google. Para montarlo en una máquina nueva:
  1. En Google Cloud Console, un proyecto propio; en la **Biblioteca**, activar «Google Calendar
     API» (un proyecto nuevo no la trae habilitada).
  2. Pantalla de consentimiento **Externa**, con el propio usuario como usuario de prueba. El
     permiso (`calendar.app.created`: solo los calendarios que crea la app) no se declara a mano:
     la app lo pide al conectar.
  3. **Publicar la app** («En producción») sin pedir verificación: en «Prueba» el permiso caduca
     a los 7 días. Pide página principal y política de privacidad; sin logo no hay verificación
     que esperar, y al conectar Google avisa de «app no verificada» (se acepta, es la propia).
  4. Credenciales → cliente OAuth de tipo **App de escritorio** → descargar su JSON a un sitio
     fuera de este repo y poner su ruta en `TRIDATA_GOOGLE_CLIENTE` del `.env` que encuentra
     `load_dotenv()`.
  5. Reiniciar `tridata web` (la variable se lee al arrancar) y, **desde el PC que corre la app**,
     Ajustes › Google Calendar › «Conectar Google Calendar»: la página de permiso se abre en el
     navegador de esa máquina. El permiso se guarda en `~/.tridata/google-token.json` (600).
  «Desconectar» en Ajustes retira el permiso en Google y lo borra del PC; el calendario «TriData»
  se queda en Google y al volver a conectar se reutiliza. Los tests doblan Google siempre.

## Si Garmin cambia

Garmin Connect no tiene API pública: TriData entra con `garminconnect` y `garth`, que imitan la
app de Garmin. Si Garmin cambia algo, el `tridata sync` de la rutina empieza a fallar; pasados
2 días (más de 48 h entre el último sync bueno y el fallo), el aviso de Hoy y `sync.log`
(«AVISO: más de 2 días sin sincronizar con Garmin») mandan aquí. Las dos librerías van con
versión fija (`==` en `pyproject.toml`) y solo se suben a propósito.

**Receta** (en una rama, nunca directo en `main/`):

1. Mirar si `garminconnect` o `garth` publicaron arreglo (PyPI y sus issues en GitHub; el PR de
   Dependabot suele llegar antes). Sin versión nueva, saltar al plan B.
2. Subir el pin en `pyproject.toml` en una rama de unidad e instalarla en el venv del worktree.
3. `scripts/ci/full-suite` y `scripts/ci/security` en verde (si la versión nueva trae avisos de
   pip-audit, se leen; un `--ignore-vuln` solo con su motivo).
4. Fusionar y reinstalar en el venv que corre todo:
   `~/.venvs/tridata-dev/bin/python -m pip install -e ".[dev]"` desde `main/`.
5. `tridata sync` a mano (con el venv activo) y ver «Sync complete.».
6. En la app, «Actualizar Garmin» trae los días que faltan (hasta 45 hacia atrás).

**Plan B** (Garmin sin arreglo pronto): hoy TriData **NO importa** la exportación de Garmin Connect
(los ficheros FIT). Lo que sí hay es `tridata importar-strava`, que importa el zip de exportación de
Strava (GPX/TCX) si el reloj sube también a Strava. Subir FIT/GPX a mano es la petición
P-20261203-911be41c, sin construir. Mientras tanto, comidas, peso y plan se siguen apuntando.

**Bloqueo conocido**: `garth` 0.8.0 exige `logfire < 5`, y eso deja `opentelemetry-api` en una
versión con dos avisos ignorados en `scripts/ci/security` (P-20261113-c5045f83). No hay arreglo
mientras `garth` no lo permita: subir `garth` puede destrabarlo, pero no se promete.

## Estructura

- `src/tridata/`: un módulo por pieza — `cli.py` (comando `tridata`), `garmin_client.py` y
  `sync.py` (Garmin Connect → SQLite), `storage.py` (`~/.tridata/data.sqlite3`),
  `metrics.py` (TSS/CTL/ATL/TSB), `exporters.py` (Markdown/JSON), `mcp_server.py`
  (`tridata-mcp`: las herramientas de Garmin, de solo lectura, y las del equipo del PC, ver
  abajo), `calendario/` (Google Calendar: `__init__.py` el permiso y la
  API, `sincronizar.py` qué se crea, cambia o borra) y `web/` (`tridata web`; `web/calendario.py`
  Ajustes › Google Calendar y el hilo que lo actualiza).
- **El MCP y el equipo del PC (unidades 065, 066, 081, 082)**: además de `list_activities`, `get_activity`,
  `get_daily_metrics`, `get_training_load`, `get_weekly_summary` y `get_records`, `tridata-mcp`
  da al equipo del PC (el coach) `get_contexto` (todo su contexto, de `conversaciones.contexto.montar`;
  solo lectura, con las transcripciones médicas ya hechas) y los cambios con el «sí» de Andrés:
  `preparar_cambio` (solo lectura: el `cambio` con la forma de `conversaciones/cambios.py::CambioInterpretado`
  → lo que se haría y su `Huella`), `hacer_cambio` (`papel` entrenador, nutricionista o fisio, el
  mismo `cambio` y esa `huella`: lo aplica con `proponer` + `confirmar`, Google Calendar y el reloj
  incluidos; si la base cambió desde que se preparó, no hace nada), `apuntar_comida`, `apuntar_toma`,
  `apuntar_leche_cafes` y `apuntar_peso`; y, desde la 081, `preparar_plan`/`importar_plan` (el plan
  y sus fases en una sola escritura), `get_analiticas_pendientes`/`preparar_transcripcion`/
  `guardar_transcripcion`, `get_recetas`, `get_rutas` y `get_perfil_ruta`. Lo que escribe deja un
  mensaje de su papel en la conversación «Desde el PC», que la app enseña en Ajustes › «Lo que ha
  hecho el coach». La pieza vive en `conversaciones/desde_pc.py` y lee la carpeta médica de
  `health/` de `TRIDATA_DOCS` (unidad 104: la carpeta de papeles de deporte; sustituye a `TRIDATA_MEDICOS_DIR`, y
  ningún fichero que pida el equipo —PDF o GPX— se lee fuera de ella: `sync.dentro_de`). `tridata backup` sin
  `--dest` deja ahí, en `tridata-backup/`, un `.tar.gz` verificado (600; 14 últimas, como mucho un borrado al día;
  lista negra de credenciales). El equipo solo necesita el extra `mcp` en el entorno del MCP
  (`pip install -e ".[mcp]"`): desde la 083 no hay IA de pago en el código (ni su librería ni dictado).
- `tests/` con `tests/fixtures/` (datos inventados); `scripts/ci/` las comprobaciones;
  `daily_update.sh` y `.config/systemd/user/` la rutina diaria.

## Reglas de este repo

- Los secretos van en `.env` (fuera de git; plantilla en `.env.example`). El `.env` no se
  lee, no se copia ni se pega en ningún sitio. Si algún día hay imagen Docker, el `.env` va en
  `.dockerignore`: un secreto horneado en una imagen es un secreto publicado.
- **Nada de datos de salud reales** (FC, sueño, HRV, peso, actividades) ni credenciales en
  tests, fixtures, commits, PRs ni logs: el repo es público. Los fixtures son inventados.
- Los tests no tocan `~/.tridata/`: `scripts/ci/full-suite` corre con un `HOME` temporal.
- Las dependencias de desarrollo y test están separadas de las de producción (extra `dev`
  de `pyproject.toml`).
- Los tests se escriben antes que el código y no se debilitan para que pase la suite.
- Los scripts obligatorios de `scripts/ci/` preparan su entorno, usan herramientas fijadas y
  propagan cualquier rojo (`set -euo pipefail`). Prohibido `|| true` o dar verde por no
  encontrar tests o una herramienta.
- La suite, el lint y la seguridad se ejecutan en local antes de fusionar; GitHub los repite.
- Las Actions externas van fijadas por SHA de 40 caracteres; los workflows propagan
  cualquier fallo.
- Un aviso de pip-audit se ignora solo con `--ignore-vuln` y su motivo escrito al lado en
  `scripts/ci/security`, con la condición para quitarlo.
