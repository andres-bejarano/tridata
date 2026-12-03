# INSTALL.md — installing TriData, for the AI that does it

You are an AI assistant (Claude Code, Codex, Gemini CLI or similar) opened in a fresh clone of
TriData, and the person wants to install it or start using it. This file tells you how. Follow it
in order. Every step is a subcommand of `scripts/instalar.py`, which works in this folder wherever
it is, even if its path has spaces, `#`, `&`, `%` or quotes: **never write service files, paths or
quoting by hand**, the installer does it.

## Rules (read before step 1)

- **Speak to the person in their language**, short and plain, without jargon. This file is in
  English; your messages need not be.
- **Before each step, tell the person** what you are about to do, why, and roughly how long it
  takes. After it, tell them what happened in one or two lines. Never run several steps in silence.
- **Secrets: never ask for, read, show or repeat the Garmin password or any other secret.** Never ask
  the person to paste them in the chat, never `cat`, `grep` or open `.env`, never print its values.
  The person writes them in `.env` with their own editor; you only run
  `python3 scripts/instalar.py comprobar`, which names the keys that are missing and never prints a
  value. If the person pastes a secret in the chat anyway, do not repeat it and tell them to change
  that password later.
- **`sudo` is typed by the person**, never by you: give them the exact command and wait.
- **Do not touch other TriData installs.** If `servicios` says there are services for ANOTHER
  folder, stop and ask the person: only with their explicit «yes» run it again with `--reemplazar`.
- **If it fails:** read the installer's message (it says what is missing and how to fix it in one
  line), tell the person, fix it (or ask them to, if it needs `sudo`) and run the same step again.
  Every step can be repeated safely. If the same step fails twice, stop and explain.
- Run everything from the TriData folder (the one with this file). The installer itself works from
  anywhere: it always uses its own folder, never the current directory.

## The steps

Start by telling the person the plan: about eight steps, 15–30 minutes in total (most of it is
step 5, bringing in the Garmin history, which can take longer for years of data), and that they
will have to write their Garmin account in a file themselves at step 4.

### 1. Check the computer

Tell the person: you are going to check that the computer has what TriData needs (Python 3.10 or
newer, git and, on Linux, the user's service manager).

```bash
python3 scripts/instalar.py comprobar
```

Lines starting with `MISSING` must be fixed before going on (each says how). Lines starting with
`todo` are normal at this point: later steps do them. If Python is too old and the person
installs a newer one (e.g. `python3.11`), pass it on with `--python python3.11`.

**If it fails:** give the person the fix from the message (with `sudo`, they type it), then run
`comprobar` again.

### 2. Create the environment

Tell the person: you are going to create a private Python environment inside the folder (`.venv`)
and install TriData and the team's server in it; it downloads packages and takes a few minutes. It
also creates the `.env` file from the template, with permissions only for them, and never touches
an `.env` that already exists.

```bash
python3 scripts/instalar.py entorno
```

(add `--python python3.11` if step 1 needed it).

**If it fails:** usually the network or a missing `python3.x-venv` package; the message says which.
Fix it and run `entorno` again.

### 3. Nothing to do here if `entorno` ended with `done`

### 4. The person fills in `.env`

Tell the person to open the file `.env` of this folder with their editor and write, after each `=`:

- `GARMIN_EMAIL` and `GARMIN_PASSWORD`: their Garmin Connect account (only used to talk to Garmin).
- `TRIDATA_HR_MAX` and `TRIDATA_HR_REST`: their maximum and resting heart rate, in bpm.
- Optional: `TRIDATA_BASAL_KCAL` and `TRIDATA_KCAL_POR_PASO` (basal kcal and kcal per step; later
  they change them in the app), and `TRIDATA_DOCS` (their folder of sport papers, see the README).

Tell them explicitly: **do not paste any of it in the chat; you will not read the file.** When they
say it is done, check:

```bash
python3 scripts/instalar.py comprobar
```

If it still says `.env: missing or empty: …`, tell them which keys (only the names) and wait.

### 5. Bring in the Garmin history

Ask the person from which date they want their data (for example the start of this year). Tell them
the first time takes a while: Garmin limits the requests and TriData waits when it has to.

```bash
.venv/bin/tridata sync --since 2026-01-01
```

(with their date). **If it fails** with a login error, the Garmin email or password in `.env` is
wrong: ask the person to check it (do not read it yourself) and run it again.

### 6. Start the web and the daily routine

Linux only. Tell the person: you are going to install two services of their user: the web, which
starts with the computer on <http://127.0.0.1:8765>, and the daily routine, which brings what is new
from Garmin every day at 08:00 (retrying every hour until 14:00, and when the computer starts if it
was off).

```bash
python3 scripts/instalar.py servicios
```

- If it says there are services for **another folder**, stop and ask the person (see the rules).
- Outside Linux it says so and how to start the web by hand: `.venv/bin/tridata web`, from this
  folder, and open <http://127.0.0.1:8765>.

### 7. Check that the web answers

```bash
python3 scripts/instalar.py comprobar
```

The last line must be `ok   the web answers on http://127.0.0.1:8765`. Give the person that address
to open in the computer's browser. If it does not answer, run
`journalctl --user -u tridata-web -n 30` and explain what it says.

### 8. Optional extras (ask the person which ones they want)

- **On the phone, with Tailscale:** follow the README section «On your phone, with Tailscale». The
  `sudo tailscale serve --bg 8765` command is typed by the person.
- **Google Calendar:** follow the README section «Google Calendar (optional)». It needs the person
  in Google's console; you only explain.
- **The AI team (MCP server):**

  ```bash
  python3 scripts/instalar.py mcp
  ```

  prints, already quoted for this folder, the line for Claude Code, Gemini CLI and Claude Desktop.
  You may run the one for the person's AI only with their «yes». Then follow the README section
  «Use it with your AI».

## When it is done

Tell the person, in two or three lines: the web address, that the routine runs every day at 08:00,
that to update TriData later it is `git pull` and `python3 scripts/instalar.py entorno` in this
folder, and that if they move the folder they run `python3 scripts/instalar.py servicios` again.
