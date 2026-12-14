<p align="center"><sub><b>English</b> · <a href="README.es.md">Español</a></sub></p>

<h1 align="center"><img src="src/tridata/web/static/icono-app-192.png" width="96" alt="TriData icon"><br>TriData</h1>

<p align="center">
  <b>Your training, your food and your recovery in one place, with an AI team that sees it all at once.</b><br>
  <sub>Garmin data · daily calories · training load · coach, nutritionist and physio with the AI you choose · on your phone and on your computer. Local, private, no subscriptions.</sub>
</p>

<p align="center"><img src="docs/screenshots/desktop.png" width="820" alt="The desktop version: a threshold session with its heart rate and pace, rep by rep"><br><sub>The desktop version and, below, the phone. Real screenshots taken by <code>scripts/capturas_readme.py</code> over made-up data. The app speaks Spanish for now.</sub></p>

## What it is

Your watch knows how you train, your food app knows what you eat and your blood test is in a drawer:
**none of them sees the whole picture**. TriData brings it all together on your computer and puts a
**team** on top (coach, nutritionist and physio) that reads your workouts, meals, sleep and tests at the same time and reasons with you using your real numbers. It changes things **only when you say "yes"**.

| Piece | Where it lives | What it does |
|---|---|---|
| 🖥️ **The app** | On your PC | Pulls your Garmin data every day, stores what you eat and works out your load and calories. A wide desktop version for analysing sessions, trends and race predictions. |
| 📱 **The phone** | On your home screen | The same app, installed like any other: log your food and check how you're doing from anywhere. |
| 🤖 **The team** | Your AI app, on your PC | Coach, nutritionist and physio over your whole context, through any AI app that speaks MCP. They log food, weight, coffees and supplements, change or import your plan (Markdown), read your blood-test PDFs and prepare a race over the real course. |

## Screenshots

| | | | |
|:---:|:---:|:---:|:---:|
| <img src="docs/screenshots/today.png" width="170" alt="Today"><br><sub>**Today**: how you arrive, the day's training and food</sub> | <img src="docs/screenshots/nutrition.png" width="170" alt="Nutrition"><br><sub>**Nutrition**: your calorie target and meals by section</sub> | <img src="docs/screenshots/fitness.png" width="170" alt="Fitness: your weeks in hours by heart-rate zone"><br><sub>**Fitness**: your weeks in hours, by zone</sub> | <img src="docs/screenshots/weeks.png" width="170" alt="Your weeks compared"><br><sub>**Your weeks**: hours, km and zones against any period</sub> |
| <img src="docs/screenshots/heart-rate.png" width="170" alt="Heart-rate analysis, dark theme"><br><sub>**Heart rate** of each session against the plan</sub> | <img src="docs/screenshots/form.png" width="170" alt="Your form"><br><sub>**Your form**: fitness, fatigue and freshness</sub> | <img src="docs/screenshots/settings.png" width="170" alt="Settings, dark theme"><br><sub>**Settings**: your data, your team, light or dark</sub> | |

## Is it for me?

Yes, if you have a **Garmin watch** (required: workouts, sleep, HRV and steps come from it), train
seriously (triathlon, running, cycling or swimming) and want someone to look at **everything** with you.
You need a **PC that is on** whenever you use the app, **Python 3.10+** and `git`, your **Garmin Connect**
account, **Tailscale** (free) for your phone, an **AI app that supports local MCP servers** (for example
Claude Code) for the team and, optionally, a **Google** account for the calendar. Plan for **an hour**. Tested on **Linux**; macOS should work with small changes (the services), Windows with WSL.

## Install

### With your AI

Clone the repository with `git clone` (the address is under GitHub's green "Code" button), open your AI in that folder (Claude Code with
`claude`, or Codex, Gemini CLI…) and tell it:

> Install TriData following INSTALL.md

[`INSTALL.md`](INSTALL.md) is written for the AI: it checks your computer, creates the environment,
brings in your Garmin history and leaves the app and the daily sync running, telling you each step first. **It never asks for your Garmin password in the chat**: you write it yourself in `.env`. Any folder works, even with spaces or symbols in its path.

<details>
<summary><b>Install by hand, step by step</b></summary>

With the repository's installer, `scripts/instalar.py` (Python 3.10+ and git), from the TriData folder:

1. **Check the computer** (what is missing and how to fix it): `python3 scripts/instalar.py comprobar`. If your `python3` is older than 3.10, add `--python python3.11`.
2. **Create the environment**: `python3 scripts/instalar.py entorno` creates `.venv` with the app (`pip install -e ".[app]"`) and the team's MCP server (`pip install -e ".[mcp]"`), and `.env` from [`.env.example`](.env.example) if there is none.
3. **Fill in `.env`** (it never goes into git): `GARMIN_EMAIL` and `GARMIN_PASSWORD` (only used to talk to Garmin); `TRIDATA_HR_MAX` and `TRIDATA_HR_REST` (the load is computed from them); `TRIDATA_BASAL_KCAL` and `TRIDATA_KCAL_POR_PASO` (read on the first day only, then changed in Settings). Optional, `TRIDATA_DOCS`: your folder of sport papers outside the repository; blood-test PDFs go in its `health/` (read there, never copied), race GPX files in, e.g., its `routes/` (the team reads no file outside it), and `tridata backup` keeps a compressed copy a day in its `tridata-backup/` (the last 14, no credentials). `comprobar` tells you which keys are still empty (never their values).
4. **Bring in your Garmin history**: `.venv/bin/tridata sync --since 2026-01-01`. The first time takes a while: Garmin rate-limits and TriData waits.
5. **Start the app and the daily sync** (Linux): `python3 scripts/instalar.py servicios` writes two user services for this folder: the app, which starts with your PC, and the daily sync (`daily_update.sh`: a backup, what's new from Garmin with laps and weather, and the exports), every hour from 08:00 to 14:00 until it succeeds and also at boot. Services of another folder are left alone (`--reemplazar` replaces them); if you move the folder, run it again. On macOS or WSL without systemd: `.venv/bin/tridata web`.
6. **Open it** at <http://127.0.0.1:8765>; `comprobar` says whether it answers. The log (`sync.log`) and `exports/` stay in this folder.
</details>
<details>
<summary><b>On your phone, with Tailscale</b></summary>

Tailscale is a private network between your devices: no open ports, nothing exposed to the internet, Android or iPhone alike.

1. Install Tailscale on the PC (<https://tailscale.com/download>) and sign in.
2. Publish the app only inside your network: `sudo tailscale serve --bg 8765`. You get an address like `https://your-pc.your-tailnet.ts.net`.
3. Install the Tailscale app on your phone, with **the same account**, and open that address.
4. Add it to the home screen. **iPhone**: Safari › **Share** › **Add to Home Screen** › **Add**. **Android**: Chrome › **⋮** › **Install app** (or **Add to Home screen**) › **Install**. It opens full screen, like any other app; if the icon changes and the phone shows the old one, remove the shortcut and add it again.
</details>
<details>
<summary><b>Google Calendar (optional)</b></summary>

Your plan's sessions and your workouts can appear in a "TriData" calendar of your Google account. Without this, Settings › Google Calendar says "not connected" and nothing talks to Google.

1. At <https://console.cloud.google.com>, create a project and, in its **Library**, enable the **Google Calendar API**.
2. An **External** consent screen, with yourself as a test user. The permission is asked for by the app when it connects, only over the calendars it creates.
3. **OAuth credentials** of type **Desktop app**; download the JSON **outside** the repository.
4. In `.env`, `TRIDATA_GOOGLE_CLIENTE=` and the path of that JSON; restart `tridata web` and, **from the PC**, Settings › Google Calendar › **Connect**. The permission is saved in `~/.tridata/google-token.json`.
5. In **Testing** mode Google expires the permission after **7 days**. To avoid it, **publish the app** ("In production") without verification: it asks for a home page and a privacy policy, and warns about an "unverified app" (accept it: it's yours). **Disconnect** in Settings revokes the permission and deletes it from the PC.
</details>

## Use it with your AI

TriData ships an **MCP server**, `tridata-mcp`, that runs on your PC over *stdio*: any AI app that
supports local MCP servers can read your training, food and recovery and, with your "yes", write to it.

<details>
<summary><b>Which AI apps can connect (MCP)</b>, as their official documentation says on 2 December 2026</summary>

`python3 scripts/instalar.py mcp` prints the line for your app with your folder already in place.

| App | Local MCP? | How to connect TriData | Source |
|---|---|---|---|
| **Claude Code** | ✅ | `claude mcp add --scope project tridata -- /path/to/tridata/.venv/bin/tridata-mcp` (in the folder of your coach's project) | [Claude Code · MCP](https://code.claude.com/docs/en/mcp) |
| **Claude Desktop** | ✅ | In `claude_desktop_config.json`, under `mcpServers`: `"tridata": {"command": "/path/to/tridata/.venv/bin/tridata-mcp"}` | [Connect to local MCP servers](https://modelcontextprotocol.io/docs/develop/connect-local-servers) |
| **ChatGPT** | ⚠️ Not directly | It connects to **remote** servers by URL; for one on your PC, OpenAI offers **Secure MCP Tunnel** (a `tunnel-client` that can launch a stdio command), depending on your account's permissions. | [Developer mode](https://developers.openai.com/api/docs/guides/developer-mode) · [Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels) |
| **Gemini CLI** | ✅ | `gemini mcp add tridata /path/to/tridata/.venv/bin/tridata-mcp` | [Gemini CLI · MCP servers](https://geminicli.com/docs/tools/mcp-server/) |
| **VS Code** (Copilot) | ✅ | **MCP: Add Server** → **Command (stdio)** → the path of `tridata-mcp` | [VS Code · MCP servers](https://code.visualstudio.com/docs/copilot/customization/mcp-servers) |
</details>
<details>
<summary><b>Your team, step by step (with Claude Code)</b></summary>

1. Install Claude Code (<https://claude.com/claude-code>) and connect TriData with its line above.
2. Create a folder for your team, e.g. `~/coach`, with an `AGENTS.md` saying who you are and how you want to be spoken to, and a `CLAUDE.md` with one line, `@AGENTS.md` (another app: put the text wherever it reads its instructions). A starting point:
   ```markdown
   # My team: coach, nutritionist and physio

   No programming here: you are my team. Answer as 🏃 Coach, 🥗 Nutritionist or 🩺 Physio
   depending on what I ask, with my TriData numbers (start with `get_contexto`).
   Before judging a session, open its laps. To change something, show me what you will
   save and wait for my "yes". Short answers: I write from my phone.

   About me: goal, next race, niggles…
   ```
3. `cd ~/coach && claude` and try *"how am I doing this week?"*. **From your phone:** turn on **Remote Control** in that session and talk to it from the Claude app.
4. **Read only:** `get_contexto`, `list_activities`, `get_activity`, `get_daily_metrics`, `get_training_load`, `get_weekly_summary`, `get_records`, `get_recetas`, `get_rutas`, `get_perfil_ruta`, `get_analiticas_pendientes`, `preparar_cambio`, `preparar_plan`, `preparar_transcripcion`. **Write, always after your "yes":** `hacer_cambio`, `apuntar_comida`, `apuntar_peso`, `apuntar_toma`, `apuntar_leche_cafes`, `importar_plan`, `guardar_transcripcion`. Every change leaves a note in Settings › What the coach has done.
</details>

## What's in the app

| Screen | What you see |
|---|---|
| **Today** | How you arrive (sleep, HRV, freshness, resting HR), today's training, food with macros, the week by sport, your next race and your weight. |
| **Nutrition** | Target from your basal expenditure, Garmin steps and chosen deficit; meals by section with macros, recipes with versions, pot tare, 80+ common foods; balance and weight between any two dates; supplements. |
| **Fitness** | Your form (fitness, fatigue and freshness, with its formula), your weeks in hours, km, load or zones by sport compared with any period, each session's heart rate second by second over your zones, and your plan, sent to your Garmin watch and, if you want, to Google Calendar. |
| **Settings** | Your data, basal expenditure, calories per step, deficit, heart rate and zones (with their source), races, dark theme, Google Calendar and what the coach has done. |
| **Desktop** | On a big screen: sessions with heart-rate drift and rep by rep, trends, race prediction and nutrition by week. |

The load is **Banister TRIMP from heart rate** (maximum and resting HR), not power-based TSS; CTL and ATL are 42- and 7-day exponential averages.

## Privacy

- Everything lives in `~/.tridata/data.sqlite3` on your PC, with a verified copy before every sync (in `tridata-backup/` of `TRIDATA_DOCS`, compressed; without it, in `~/.tridata/backups/`). No cloud of ours, no account, no telemetry.
- The app calls no AI and needs no API key. What you ask the team goes through **your** AI app, whose provider receives what the team reads to answer you.
- With Tailscale the app is only visible from your devices. `tridata comprobar-privados` looks for your blood-test values in the code, git history and logs, printing only how many times they appear.
- The project's privacy policy, including your Google account: [docs/privacy.html](docs/privacy.html).

<details>
<summary><b>Commands</b></summary>

| Command | Does |
|---|---|
| `tridata web` | Starts the app (`--host` and `--port` to change where it listens). |
| `tridata sync` | Pulls what's new from Garmin (`--since` to backfill, `--revalidate-days` to recheck recent days). |
| `tridata backup` | Verified `.tar.gz` copy in `tridata-backup/` of `TRIDATA_DOCS` (without it, `~/.tridata/backups/`). |
| `tridata export` and `export-*` | Markdown or JSON: metrics, running, cycling, swimming, strength, load and nutrition. |
| `tridata show-laps` | The laps of an activity. |
| `tridata comprobar-privados` | Looks for your health values where they shouldn't be. |
| `tridata-mcp` | The team's MCP server. |
</details>
<details>
<summary><b>Development</b></summary>

`pip install -e ".[dev]"` and `scripts/check.sh` (ruff + mypy, the whole suite, gitleaks and pip-audit). Tests are written before the code, run with a temporary `HOME`, call no paid services and never use real health data. The screens have their own tests in a real Chromium: `pip install -e ".[dev,e2e]" && python -m playwright install chromium`, then `pytest tests/e2e`. These screenshots: `PYTHONPATH=src python scripts/capturas_readme.py` (made-up data).

`src/tridata/`: `cli.py` (the `tridata` command) · `garmin_client.py` and `sync.py` (Garmin Connect, retries and rechecks) · `storage.py` (SQLite) · `metrics.py` (TRIMP, CTL / ATL / TSB) · `fitness.py` · `hoy.py` · `nutricion/` · `plan/` · `calendario/` · `conversaciones/` (the team's context) · `mcp_server.py` · `web/` (Starlette + HTML, CSS and JS, no frameworks).
</details>

## Roadmap

- [x] Garmin data, food, calories and macros · Today and Fitness · the team with your "yes" · plan, watch and Google Calendar
- [x] Analysis by period, heart rate second by second, install with your AI and the desktop version
- [ ] Micronutrients

## License

MIT. See [LICENSE](LICENSE).
