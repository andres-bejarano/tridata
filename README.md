<p align="center"><sub><b>English</b> · <a href="README.es.md">Español</a></sub></p>

<p align="center"><img src="src/tridata/web/static/icono-app-192.png" width="120" alt="TriData icon"></p>

<h1 align="center">TriData</h1>

<p align="center">
  <b>Your training, your food and your recovery in one place, with an AI team that sees it all at once.</b><br>
  Garmin data · daily calories · training load · coach, nutritionist and physio with the AI you choose · phone app.<br>
  <sub>Local, private, no subscriptions: everything lives on your computer.</sub>
</p>

<p align="center">
  <img src="docs/screenshots/today.png" width="200" alt="Today: how you arrive, today's training and the calories left">
  <img src="docs/screenshots/nutrition.png" width="200" alt="Nutrition: the day's target and meals by section">
  <img src="docs/screenshots/fitness.png" width="200" alt="Fitness: your form and your weeks">
</p>
<p align="center"><sub>Real screenshots of the app, taken by <code>scripts/capturas_readme.py</code> over made-up data. The app speaks Spanish.</sub></p>

---

## What it is

Your watch knows how you train. Your food app knows what you eat. Your blood test is in a drawer.
**None of them sees the whole picture**, so the advice you get is generic.

TriData brings it all together on your computer and puts a **team** on top: a coach, a nutritionist
and a physio. The team reads your workouts, your meals, your sleep and your tests **at the same
time**, and reasons with you using your real numbers.

> "I want to break 45 minutes in a 10K in six weeks, but this week I slept badly and I'm in a calorie deficit."
>
> With TriData that plan is negotiated, not handed to you.

Three pieces work together:

| Piece | Where it lives | What it does |
|---|---|---|
| 🖥️ **The app** | On your PC | Pulls your Garmin data every day, stores what you eat and works out your load and your calories. |
| 📱 **The phone** | On your home screen | The same app, installed like any other. Log your food and check how you're doing from anywhere. |
| 🤖 **The team** | Your AI app, on your PC | Coach, nutritionist and physio. They see your whole context and change things **only when you say "yes"**. Works with any app that speaks MCP (see which ones below). |

## Highlights

- **All your context, at once.** Workouts with laps and weather, load (CTL / ATL / TSB), heart-rate
  zones, sleep, HRV, resting heart rate, meals, weight, blood tests and stress test. No copying and
  pasting between apps.
- **Real calorie counting.** Your daily target comes from your basal expenditure, your Garmin steps
  and the deficit level you choose. Log by meal, with macros, recipes with versions, pot tare and
  more than 80 common foods preloaded. Balance and weight between any two dates.
- **Analyse your training.** **Your form**: fitness, fatigue and freshness over time, with the formula
  one tap away. **Your weeks**: hours, km, load or zones by sport, compared with the previous period
  or with a year ago. **The heart rate of each session**, second by second over your zones (in
  Garmin's colours) and against what the plan asked for.
- **A team that acts, not just talks.** It logs food, weight, coffees and supplements. It changes the
  plan, imports a plan written in Markdown, reads the PDF of your latest blood test and prepares a
  race over the real course profile. It always shows you what it will save first and waits for your "yes".
- **Plan, watch and calendar.** Follows your plan week by week, sends the sessions to your Garmin
  watch and, if you want, puts them in your Google Calendar.
- **Light or dark.** Built for the phone, with a dark theme in Settings.
- **Truly private, no subscriptions.** A single SQLite file on your PC, with a verified copy before
  every sync. No cloud of ours, no account, no telemetry. The app calls no paid AI and needs no API
  key: the team uses the AI app you already have.

## Screenshots

| | | |
|:---:|:---:|:---:|
| <img src="docs/screenshots/weeks.png" width="180" alt="Your weeks"><br><sub>**Your weeks** — hours, km and zones, compared with any period</sub> | <img src="docs/screenshots/heart-rate.png" width="180" alt="Heart-rate analysis, dark theme"><br><sub>**Heart-rate analysis** — your pulse against the plan, by time or km</sub> | <img src="docs/screenshots/form.png" width="180" alt="Your form"><br><sub>**Your form** — fitness, fatigue and freshness, with the formula one tap away</sub> |
| <img src="docs/screenshots/settings.png" width="180" alt="Settings, dark theme"><br><sub>**Settings** — your data, your team and Google Calendar, light or dark</sub> | <img src="docs/screenshots/today.png" width="180" alt="Today"><br><sub>**Today** — how you arrive, the day's training and food</sub> | <img src="docs/screenshots/nutrition.png" width="180" alt="Nutrition"><br><sub>**Nutrition** — your calorie target and meals by section</sub> |

## Is it for me?

Yes, if you have a **Garmin watch**, train seriously (triathlon, running, cycling or swimming) and
want someone to look at **everything** together with you. **Garmin is required**: it's where the
workouts, sleep, HRV and steps come from.

> ⚠️ **To be honest:** you clone a repository and your AI does the rest (or you follow six steps by
> hand), but you fill in a configuration file yourself and the app runs on your PC. Plan for **an hour**. It is tested on
> **Linux**. On macOS it should work with small changes (the services), and on Windows, with WSL.

You need:

- A **PC that is on** whenever you want to use the app (it is the server).
- **Python 3.10 or later** and `git`.
- Your **Garmin Connect** account.
- **Tailscale** (free), to see the app on your phone, Android or iPhone, also away from home.
- For the team: an **AI app that supports local MCP servers**, for example Claude Code
  (see [Use it with your AI](#use-it-with-your-ai)).
- Optional: a **Google** account, for the calendar.

## Install

### With your AI (the easy way)

Clone the repository:

```bash
git clone <this repository's URL>   # GitHub's green "Code" button
cd tridata
```

Open your AI in that folder (Claude Code with `claude`, or Codex, Gemini CLI…) and tell it:

> Install TriData following INSTALL.md

[`INSTALL.md`](INSTALL.md) is written for the AI: it checks your computer, creates the environment,
brings in your Garmin history and leaves the app and the daily sync running, telling you each step
before it takes it. **It never asks for your Garmin password in the chat**: you write it yourself in
the `.env` file when it tells you. It works in any folder, even if its path has spaces or symbols.

### By hand, step by step

The same steps, with the repository's installer, `scripts/instalar.py` (it only needs Python 3.10
or later and git). From the TriData folder:

1. **Check the computer.** It says what is missing and how to fix it:
   ```bash
   python3 scripts/instalar.py comprobar
   ```
   If your `python3` is older than 3.10, pass a newer one: `--python python3.11`.
2. **Create the environment.** It creates `.venv`, installs the app and the team's MCP server in it,
   and creates `.env` from [`.env.example`](.env.example) (only if there is none yet). Inside `.venv` it is
   `pip install -e ".[app]"` (the app) and `pip install -e ".[mcp]"` (the team's MCP server):
   ```bash
   python3 scripts/instalar.py entorno
   ```
3. **Connect Garmin and your data.** Open `.env` and fill in what it asks for. `.env` never goes into git.
   - `GARMIN_EMAIL` and `GARMIN_PASSWORD`: your Garmin Connect account. Only used to talk to Garmin.
   - `TRIDATA_HR_MAX` and `TRIDATA_HR_REST`: your maximum and resting heart rate. The load is computed from them.
   - `TRIDATA_BASAL_KCAL` and `TRIDATA_KCAL_POR_PASO`: your basal expenditure and calories per step. Only
     read on the first day; after that you change them in **Settings**.
   - Optional, `TRIDATA_DOCS`: your folder of sport papers, outside the repository (for example, a cloud
     folder synced to your PC). The PDFs of your blood tests go in its `health/` (read there, never
     copied) and the GPX files of your races, e.g., in its `routes/`: the team reads no file outside it.
     `tridata backup` leaves a compressed copy a day in its `tridata-backup/` (the last 14), and no
     credential goes into it.

   `python3 scripts/instalar.py comprobar` tells you which keys are still empty (never their values).
4. **Bring in your Garmin history**, from the date you want. The first time takes a while: Garmin
   rate-limits requests and TriData waits when it has to.
   ```bash
   .venv/bin/tridata sync --since 2026-01-01
   ```
5. **Start the app and the daily sync** (Linux). It writes two services of your user, for this folder:
   the app, which starts with your PC, and the daily sync (`daily_update.sh`: a backup, what's new from
   Garmin with laps and weather, and the exports), every hour from 08:00 to 14:00 until it succeeds,
   and also when the PC starts if it was off:
   ```bash
   python3 scripts/instalar.py servicios
   ```
   If there are already TriData services for another folder, it tells you and leaves them alone
   (`--reemplazar` replaces them). If you move the folder, run it again. On macOS or Windows (WSL
   without systemd), start the app by hand with `.venv/bin/tridata web`.
6. **Open it.** `python3 scripts/instalar.py comprobar` says whether the app answers; open
   <http://127.0.0.1:8765> in your PC's browser. The log (`sync.log`) and the exports (`exports/`)
   stay in this folder.

## On your phone, with Tailscale

Your PC serves the app. To see it on your phone, also away from home, without opening ports or
exposing it to the internet, use **Tailscale**: a private network between your devices. **Android
or iPhone, it doesn't matter**: the steps are the same.

1. Install Tailscale on the PC (<https://tailscale.com/download>) and sign in.
2. On the PC, publish the app **only inside your Tailscale network**:
   ```bash
   sudo tailscale serve --bg 8765
   ```
   It gives you an address like `https://your-pc.your-tailnet.ts.net`.
3. Install the **Tailscale** app on your phone and sign in with **the same account**.
4. Open that address on the phone and add it to the home screen:

| 📱 iPhone | 🤖 Android |
|---|---|
| Open it in **Safari**. | Open it in **Chrome**. |
| Tap **Share** (the square with the arrow pointing up). | Tap the **⋮** menu at the top right. |
| Scroll down and choose **Add to Home Screen**. | Choose **Install app** (or **Add to Home screen**). |
| Tap **Add**. | Confirm with **Install**. |

The TriData icon appears. It opens full screen, like any other app.

> If the icon changes and the phone still shows the old one, remove the shortcut and add it again.

## Google Calendar (optional)

If you want, your plan's sessions and the workouts you've done show up in a «TriData» calendar in your
Google account. Without setting it up, **Ajustes › Google Calendar** (Settings) says «sin conectar» (not connected) and
nothing talks to Google.

1. At <https://console.cloud.google.com>, create a project and, in the **Library**, enable the
   **Google Calendar API** (a new project doesn't have it enabled).
2. An **External** consent screen, with yourself as a test user. You don't type the permission in: the
   app asks for it when it connects, and only over the calendars it creates.
3. Create **OAuth credentials of type "Desktop app"** and download the JSON **outside** the repository.
4. In `.env`, set `TRIDATA_GOOGLE_CLIENTE=/path/to/client.json`, restart `tridata web` and, **from the PC**,
   tap **Ajustes › Google Calendar › Conectar Google Calendar** (Settings › Connect). The permission is saved in `~/.tridata/google-token.json`.

> In **Testing** mode, Google expires the permission after **7 days** and you have to connect again. To
> stop that, **publish the app** ("In production") without asking for verification: it asks for a home page
> and a privacy policy, and when connecting it warns about an "unverified app" (accept it: it's yours).
> «Desconectar» (Disconnect) in Settings revokes the permission and deletes it from the PC.

## Use it with your AI

The team isn't tied to one model. TriData ships an **MCP server** (`tridata-mcp`), and MCP is an open
standard: any AI app that speaks it can read your training, food and recovery and, with your "yes",
write to it. The server runs **on your PC** and connects over *stdio*: the AI app starts it as a local
process. So it works with any app that supports **local MCP servers**.

`python3 scripts/instalar.py mcp` prints these lines with your folder already in place.

What each one's official documentation says today (checked on **2 December 2026**):

| App | Local MCP server? | How to connect TriData | Source |
|---|---|---|---|
| **Claude Code** | ✅ Yes | `claude mcp add --scope user tridata -- /path/to/tridata/.venv/bin/tridata-mcp` | [Claude Code · MCP](https://code.claude.com/docs/en/mcp) |
| **Claude Desktop** (macOS, Windows, Linux) | ✅ Yes | In `claude_desktop_config.json`, under `mcpServers`: `"tridata": {"command": "/path/to/tridata/.venv/bin/tridata-mcp"}` | [Connect to local MCP servers](https://modelcontextprotocol.io/docs/develop/connect-local-servers) |
| **ChatGPT** | ⚠️ Not directly | ChatGPT connects to **remote** servers by URL (SSE or streaming HTTP). For one on your PC, OpenAI offers **Secure MCP Tunnel**: a `tunnel-client` that runs next to it and can launch a stdio command. It depends on your account's or workspace's permissions. | [Developer mode](https://developers.openai.com/api/docs/guides/developer-mode) · [Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels) |
| **Gemini CLI** | ✅ Yes | `gemini mcp add tridata /path/to/tridata/.venv/bin/tridata-mcp` | [Gemini CLI · MCP servers](https://geminicli.com/docs/tools/mcp-server/) |
| **VS Code** (GitHub Copilot) | ✅ Yes | **MCP: Add Server** → **Command (stdio)** → the path of `tridata-mcp` | [VS Code · MCP servers](https://code.visualstudio.com/docs/copilot/customization/mcp-servers) |

### Your team, step by step (with Claude Code)

1. Install Claude Code (<https://claude.com/claude-code>) and connect TriData with the line in the table.
2. Create a folder for your team, for example `~/coach`, with an `AGENTS.md` saying who you are and
   how you want to be spoken to. A starting point (the app speaks Spanish, so does this one; write
   yours in your language):
   ```markdown
   # Mi equipo: entrenador, nutricionista y fisio

   Aquí no se programa: eres mi equipo. Responde como 🏃 Entrenador, 🥗 Nutricionista o
   🩺 Fisio según lo que pregunte, con mis números de TriData (empieza por `get_contexto`).
   Antes de juzgar una sesión, abre sus vueltas. Para cambiar algo, enséñame lo que vas a
   guardar y espera mi «sí». Respuestas cortas: te escribo desde el móvil.

   Sobre mí: objetivo, próxima carrera, molestias…
   ```
   Also add a `CLAUDE.md` with a single line, `@AGENTS.md`. With another app, put that same text
   wherever that app reads its instructions.
3. Open it: `cd ~/coach && claude`. Try: *"how am I doing this week?"*.
4. **From your phone:** turn on **Remote Control** in that Claude Code session (see the Claude Code
   documentation) and talk to it from the Claude app.

The team's tools:

- **Read only:** `get_contexto`, `list_activities`, `get_activity`, `get_daily_metrics`,
  `get_training_load`, `get_weekly_summary`, `get_records`, `get_recetas`, `get_rutas`,
  `get_perfil_ruta`, `get_analiticas_pendientes`, `preparar_cambio`, `preparar_plan` and
  `preparar_transcripcion`.
- **Write, always after your "yes":** `hacer_cambio`, `apuntar_comida`, `apuntar_peso`,
  `apuntar_toma`, `apuntar_leche_cafes`, `importar_plan` and `guardar_transcripcion`.

Every change leaves a note in **Ajustes › Lo que ha hecho el coach** (Settings › What the coach has done).

## What's in the app

| Screen | What you see |
|---|---|
| **Today** (Hoy) | At a glance: how you arrive (sleep, HRV, freshness and resting HR), today's training, the food with its macros, the week by sport, your next race and your weight. |
| **Nutrition** (Nutrición) | The day's target, meals by section, balance and weight between two dates, your recipes and supplements. |
| **Fitness** | Your form (fitness, fatigue and freshness, with its formula), your weeks by sport, the heart-rate analysis of each session and your plan. |
| **Settings** (Ajustes) | Your data, basal expenditure, calories per step, deficit level, heart rate and zones (with their source), races, dark theme, Google Calendar and what the coach has done. |

The load is **Banister TRIMP computed from heart rate** (with your maximum and resting HR), not
power-based TSS. CTL and ATL are 42- and 7-day exponential averages.

## Privacy

- Everything lives in `~/.tridata/data.sqlite3`, on your PC, with a verified copy before every
  sync (in `tridata-backup/` of `TRIDATA_DOCS`, compressed; without it, in `~/.tridata/backups/`).
- The app calls no AI. What you ask the team goes through **your** AI app, and its provider
  receives what the team reads to answer you.
- With Tailscale, the app is only visible from your devices: nothing is left open to the internet.
- `tridata comprobar-privados` checks the code, the git history and the logs for the values of your
  blood tests. It only prints how many times they appear, never the values.
- The project's privacy policy, including what it does with your Google account: [docs/privacy.html](docs/privacy.html).

## Commands

| Command | Does |
|---|---|
| `tridata web` | Starts the app (`--host` and `--port` to change where it listens). |
| `tridata sync` | Pulls what's new from Garmin (`--since` to backfill history, `--revalidate-days` to recheck recent days). |
| `tridata backup` | Verified copy of the data: a `.tar.gz` in `tridata-backup/` of `TRIDATA_DOCS` (without it, in `~/.tridata/backups/`). |
| `tridata export` and `export-*` | Markdown or JSON exports: metrics, running, cycling, swimming, strength, load and nutrition. |
| `tridata show-laps` | The laps of an activity. |
| `tridata comprobar-privados` | Looks for your health values where they shouldn't be. |
| `tridata-mcp` | The team's MCP server. |

## Development

```bash
pip install -e ".[dev]"
scripts/check.sh        # ruff + mypy, the whole test suite, gitleaks and pip-audit
```

Tests are written before the code, run with a temporary `HOME`, call no paid services and never use
real health data. The phone screens have their own tests in a real Chromium:
`pip install -e ".[dev,e2e]" && python -m playwright install chromium`, then `pytest tests/e2e`.
The screenshots of this README are rebuilt with `PYTHONPATH=src python scripts/capturas_readme.py`
(made-up data, never yours).

```
src/tridata/
├── cli.py                # the `tridata` command
├── garmin_client.py      # Garmin Connect
├── sync.py               # incremental sync, retries and rechecks
├── storage.py            # the local SQLite store
├── metrics.py            # heart-rate TRIMP, CTL / ATL / TSB
├── fitness.py · hoy.py   # what Fitness and Today show
├── nutricion/            # meals, calorie target, balance, weight and recipes
├── plan/ · calendario/   # the plan, the watch and Google Calendar
├── conversaciones/       # the team's context and what it does from the PC
├── mcp_server.py         # `tridata-mcp`
└── web/                  # the app (Starlette + HTML, CSS and JS, no frameworks)
```

## Roadmap

- [x] Garmin data, food and calories, recipes, balance and weight
- [x] Today and Fitness: load, weeks by sport and recovery
- [x] The team on the PC: coach, nutritionist and physio, with your "yes"
- [x] Plan, Garmin watch and Google Calendar
- [x] Analysis by period: pick weeks or months and compare them
- [x] Heart rate second by second inside each session
- [x] Macros in the day's food
- [ ] Micronutrients
- [ ] Desktop version for analysing on a big screen
- [x] Simpler install for anyone: clone it and ask your AI

## License

MIT. See [LICENSE](LICENSE).
