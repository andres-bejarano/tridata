#!/usr/bin/env python3
"""Install TriData in the folder this script lives in, one step at a time (unit 136).

    python3 scripts/instalar.py comprobar [--python PY] [--puerto N]
        what this computer has and lacks, which keys of .env are missing or empty (never a value),
        and whether the web answers on http://127.0.0.1:8765
    python3 scripts/instalar.py entorno [--python PY] [--sin-pip]
        creates .venv, installs the app and the team's MCP server in it, and creates .env from
        .env.example (permissions 600) only when there is no .env yet
    python3 scripts/instalar.py servicios [--reemplazar] [--sin-activar] [--destino DIR]
        writes tridata-web.service and tridata-sync.service (+ the timer) for this folder into
        ~/.config/systemd/user, reloads systemd and turns on the web and the daily routine
    python3 scripts/instalar.py mcp
        prints how to connect the team (MCP server) in Claude Code, Gemini CLI and Claude Desktop

`INSTALL.md` tells an AI how to walk a person through these steps. The folder is always the one
of this script, never the current directory, so it works wherever the repository was cloned,
even if its path has spaces, `#`, `&`, `%`, quotes or `\\`.

Standard library only, and syntax that still runs on Python 3.6: it has to be able to say
"you need Python 3.10" with an old Python, before the environment exists.
"""
import argparse
import json
import os
import platform
import shlex
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PLANTILLAS = RAIZ / ".config" / "systemd" / "user"
SERVICIOS = ("tridata-web.service", "tridata-sync.service")
TEMPORIZADOR = "tridata-sync.timer"
MINIMO = (3, 10)
CANDIDATOS = ("python3.13", "python3.12", "python3.11", "python3.10")
CLAVES_ENV = ("GARMIN_EMAIL", "GARMIN_PASSWORD", "TRIDATA_HR_MAX", "TRIDATA_HR_REST")
PUERTO = 8765
MARCAS = ("@RAIZ@", "@TRIDATA@")


def _corre(orden, timeout=600):
    """Runs a command; returns (exit code, combined output). Never raises for a missing program."""
    try:
        r = subprocess.run(orden, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,  # noqa: S603
                           universal_newlines=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        return 127, str(error)
    return r.returncode, r.stdout or ""


def _es_linux():
    return sys.platform.startswith("linux")


# -- systemd quoting (the ONE place where paths become systemd values) ----------------------------------------------

def para_systemd(valor, comillas=True, argumento=False):
    """`valor` written so that systemd reads back exactly `valor`.

    Inside double quotes `\\` and `"` are escaped (systemd unquotes and C-unescapes ExecStart= and
    Environment=); `%` becomes `%%` everywhere (specifiers) and, in an ARGUMENT of ExecStart=, `$`
    becomes `$$` (variable expansion; the program itself is not expanded). WorkingDirectory= takes
    no quotes: the path goes as it is, with `%%`.
    """
    texto = valor.replace("%", "%%")
    if argumento:
        texto = texto.replace("$", "$$")
    if not comillas:
        return texto
    return '"' + texto.replace("\\", "\\\\").replace('"', '\\"') + '"'


# systemd refuses a program whose path has quotes, `\` or control characters ("Executable name contains
# special characters"). Such a path is passed as an ARGUMENT to /bin/sh, which runs it as it is.
TRAMPOLIN = ["/bin/sh", "-c", 'exec "$0" "$@"']


def _programa_seguro(ruta):
    return not any(c in ruta for c in "\"'\\") and all(ord(c) >= 32 and ord(c) != 127 for c in ruta)


def rellenar(plantilla, raiz, tridata):
    """The template with its markers filled in: only `Key=value` lines are touched, never comments."""
    valores = {"@RAIZ@": str(raiz), "@TRIDATA@": str(tridata)}

    def sustituye(texto):
        for marca, dato in valores.items():
            texto = texto.replace(marca, dato)
        return texto

    lineas = []
    for linea in plantilla.splitlines():
        if linea.startswith("#") or "=" not in linea or not any(m in linea for m in MARCAS):
            lineas.append(linea)
            continue
        clave, valor = linea.split("=", 1)
        if clave == "WorkingDirectory":
            lineas.append(clave + "=" + para_systemd(sustituye(valor), comillas=False))
            continue
        if clave != "ExecStart":
            palabras = [para_systemd(sustituye(p)) if any(m in p for m in MARCAS) else p for p in valor.split(" ")]
            lineas.append(clave + "=" + " ".join(palabras))
            continue
        palabras = [sustituye(p) for p in valor.split(" ")]
        if _programa_seguro(palabras[0]):
            escritas = [para_systemd(palabras[0])]
        else:
            escritas = [TRAMPOLIN[0], TRAMPOLIN[1], "'" + TRAMPOLIN[2].replace("$", "$$") + "'",
                        para_systemd(palabras[0], argumento=True)]
        escritas += [para_systemd(p, argumento=True) for p in palabras[1:]]
        lineas.append(clave + "=" + " ".join(escritas))
    return "\n".join(lineas) + "\n"


def _palabras_systemd(valor):
    """The words systemd reads in a value (unquoted and unescaped): enough to know where a unit points."""
    palabras, actual, comilla, i, hay = [], [], None, 0, False
    while i < len(valor):
        c = valor[i]
        if c == "\\" and i + 1 < len(valor):
            actual.append(valor[i + 1])
            i += 2
            hay = True
            continue
        if comilla:
            if c == comilla:
                comilla = None
            else:
                actual.append(c)
        elif c in "\"'":
            comilla, hay = c, True
        elif c.isspace():
            if hay:
                palabras.append("".join(actual))
            actual, hay = [], False
        else:
            actual.append(c)
            hay = True
        i += 1
    if hay:
        palabras.append("".join(actual))
    return [p.replace("%%", "%") for p in palabras]


def adonde_apunta(texto):
    """The program an installed unit launches (its ExecStart=), or None if it has none."""
    for linea in texto.splitlines():
        if linea.startswith("ExecStart="):
            palabras = _palabras_systemd(linea.split("=", 1)[1].lstrip("-@+!:"))
            if palabras[:3] == [TRAMPOLIN[0], TRAMPOLIN[1], TRAMPOLIN[2].replace("$", "$$")] and len(palabras) > 3:
                return palabras[3].replace("$$", "$")
            if palabras:
                return palabras[0]
    return None


def _dentro(ruta, carpeta):
    try:
        return os.path.commonpath([os.path.abspath(ruta), str(carpeta)]) == str(carpeta)
    except ValueError:
        return False


# -- what this computer has ------------------------------------------------------------------------------------------

def _version(python):
    codigo, salida = _corre([python, "-c", "import sys; print('%d.%d' % sys.version_info[:2])"], timeout=30)
    if codigo != 0:
        return None
    try:
        mayor, menor = salida.strip().splitlines()[-1].split(".")[:2]
        return int(mayor), int(menor)
    except (ValueError, IndexError):
        return None


def _sin_venv(python, version):
    """Why `python -m venv` cannot make a .venv with pip (no ensurepip: Debian/Ubuntu split it into
    python3.X-venv), or None. Asked before anything is written, so a half-made .venv is never left behind."""
    codigo, _ = _corre([python, "-c", "import venv, ensurepip"], timeout=30)
    if codigo == 0:
        return None
    return ("Python {0}.{1} (`{2}`) cannot create environments: its venv module (ensurepip) is missing. Fix: "
            "`sudo apt install python{0}.{1}-venv` (on Debian/Ubuntu), then run this step again."
            ).format(version[0], version[1], python)


def _propio():
    return sys.executable, tuple(sys.version_info[:2])


def elegir_python(pedido, con_venv=True):
    """(interpreter, version, problem): the one asked for; else this one or a newer python3.1x in the PATH,
    preferring one that can create environments (unless con_venv is False: no pip, no ensurepip needed)."""
    if pedido:
        ruta = shutil.which(pedido) or pedido
        version = _version(ruta)
        if version is None:
            return ruta, None, "Python: cannot run `{}`. Fix: pass a working interpreter with --python.".format(pedido)
        if version < MINIMO:
            return ruta, version, ("Python {}.{} (`{}`) is older than 3.10. Fix: install Python 3.10 or newer "
                                   "(e.g. `sudo apt install python3.11 python3.11-venv`) and pass it with --python."
                                   ).format(version[0], version[1], pedido)
        return ruta, version, _sin_venv(ruta, version) if con_venv else None
    propio, version_propia = _propio()
    validos = [(propio, version_propia)] if version_propia >= MINIMO else []
    for nombre in CANDIDATOS:
        ruta = shutil.which(nombre)
        version = _version(ruta) if ruta else None
        if version and version >= MINIMO and all(ruta != r for r, _ in validos):
            validos.append((ruta, version))
    if not validos:
        return propio, version_propia, ("Python {}.{} is older than 3.10 and there is no python3.10+ in the PATH. "
                                        "Fix: install one (e.g. `sudo apt install python3.11 python3.11-venv`) and "
                                        "pass it with --python.").format(version_propia[0], version_propia[1])
    if not con_venv:
        return validos[0][0], validos[0][1], None
    for ruta, version in validos:
        if _sin_venv(ruta, version) is None:
            return ruta, version, None
    ruta, version = validos[0]
    return ruta, version, _sin_venv(ruta, version)


def falta_git():
    if shutil.which("git"):
        return None
    return "git: not found. Fix: install it (e.g. `sudo apt install git`); TriData updates itself with `git pull`."


def falta_systemd():
    """Why the user's service manager is not usable, or None. Only asked on Linux."""
    if not shutil.which("systemctl"):
        return ("systemctl (the user's service manager): not found. Fix: TriData's services need systemd; on a "
                "Linux without it, start the web by hand with `.venv/bin/tridata web`.")
    codigo, _ = _corre(["systemctl", "--user", "show-environment"], timeout=15)
    if codigo != 0:
        return ("`systemctl --user` does not answer (no user session of systemd). Fix: run the installer from a "
                "normal login session of this user, not from root or a container.")
    return None


def _claves_env(env):
    """Names of the required keys missing or empty in .env. Reads names only; a value is never returned."""
    definidas = {}
    for linea in env.read_text(encoding="utf-8", errors="replace").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, valor = linea.split("=", 1)
        clave = clave.strip()
        if clave.startswith("export "):
            clave = clave[len("export "):].strip()
        definidas[clave] = bool(valor.split(" #", 1)[0].strip().strip("'\""))
    return [c for c in CLAVES_ENV if not definidas.get(c)]


def _web_responde(puerto):
    try:
        with urllib.request.urlopen("http://127.0.0.1:{}/".format(puerto), timeout=3):  # noqa: S310 - fixed local URL
            return True
    except urllib.error.HTTPError:
        return True  # it answered, even if not with a 200
    except (urllib.error.URLError, OSError, ValueError):
        return False


def _requisitos(python=None, con_python=True, con_git=True, con_venv=True):
    """(interpreter, problems): every missing prerequisite, one line each, before anything is written."""
    problemas = []
    ruta = None
    if con_python:
        ruta, _, problema = elegir_python(python, con_venv=con_venv)
        if problema:
            problemas.append(problema)
    if con_git:
        problema = falta_git()
        if problema:
            problemas.append(problema)
    if _es_linux():
        problema = falta_systemd()
        if problema:
            problemas.append(problema)
    return ruta, problemas


def _avisa(problemas):
    print("Missing (nothing has been written):")
    for problema in problemas:
        print("  - " + problema)
    return 1


# -- subcommands -----------------------------------------------------------------------------------------------------

def comprobar(args):
    print("TriData folder: {}".format(RAIZ))
    python, version, problema = elegir_python(args.python)
    problemas = [problema] if problema else []
    if not problema:
        print("ok   Python {}.{}: {}".format(version[0], version[1], python))
    problema = falta_git()
    if problema:
        problemas.append(problema)
    else:
        print("ok   git")
    if _es_linux():
        problema = falta_systemd()
        if problema:
            problemas.append(problema)
        else:
            print("ok   systemctl --user")
    else:
        print("info not Linux ({}): no services; start the web by hand with `.venv/bin/tridata web`".format(
            platform.system() or sys.platform))
    for problema in problemas:
        print("MISSING " + problema)
    venv = RAIZ / ".venv" / "bin" / "tridata"
    if venv.exists():
        print("ok   environment (.venv)")
    else:
        print("todo environment: run `python3 scripts/instalar.py entorno`")
    env = RAIZ / ".env"
    if not env.exists():
        print("todo .env does not exist yet: `entorno` creates it from .env.example")
    else:
        faltan = _claves_env(env)
        if faltan:
            print("todo .env: missing or empty: {} (the person writes them in .env; nobody else reads them)".format(
                ", ".join(faltan)))
        else:
            print("ok   .env: {} are filled in".format(", ".join(CLAVES_ENV)))
    url = "http://127.0.0.1:{}".format(args.puerto)
    if _web_responde(args.puerto):
        print("ok   the web answers on {}".format(url))
    else:
        print("todo the web does not answer on {}".format(url))
    return 1 if problemas else 0


def _aparta(venv):
    """Moves a half-made .venv into .venv-broken/<time> (ignored by git) instead of deleting it."""
    apartados = RAIZ / ".venv-broken"
    apartados.mkdir(exist_ok=True)
    ignorar = apartados / ".gitignore"
    if not ignorar.exists():
        ignorar.write_text("*\n", encoding="utf-8")
    destino = apartados / time.strftime("venv-%Y%m%d-%H%M%S")
    numero = 1
    while destino.exists():
        numero += 1
        destino = apartados / time.strftime("venv-%Y%m%d-%H%M%S-{}".format(numero))
    os.rename(str(venv), str(destino))
    return destino


def entorno(args):
    python, problemas = _requisitos(args.python, con_venv=not args.sin_pip)
    if problemas:
        return _avisa(problemas)
    venv = RAIZ / ".venv"
    venv_python = venv / "bin" / "python"
    if venv_python.exists() and not args.sin_pip and _corre([str(venv_python), "-m", "pip", "--version"],
                                                            timeout=60)[0] != 0:
        aparte = _aparta(venv)
        print("...  .venv was half-made (it has no pip): moved aside to {} (nothing deleted; remove it when you "
              "like) and creating it again".format(aparte))
    if venv_python.exists():
        print("ok   .venv already exists: reusing it")
    else:
        print("...  creating .venv with {}".format(python))
        orden = [python, "-m", "venv"] + (["--without-pip"] if args.sin_pip else []) + [str(venv)]
        codigo, salida = _corre(orden)
        if codigo != 0:
            print(salida.rstrip())
            version = _version(python) or (3, 10)
            print("FAILED creating .venv. Fix: install the venv module (on Debian/Ubuntu: `sudo apt install "
                  "python{}.{}-venv`) and run `entorno` again.".format(version[0], version[1]))
            return 1
    if args.sin_pip:
        print("skip pip (--sin-pip)")
    else:
        for paso, orden in (
            ("updating pip", [str(venv_python), "-m", "pip", "install", "--upgrade", "pip"]),
            ("installing TriData (app + MCP server); a few minutes", [str(venv_python), "-m", "pip", "install",
                                                                     "-e", str(RAIZ) + "[app,mcp]"]),
        ):
            print("...  " + paso)
            codigo, salida = _corre(orden, timeout=1800)
            if codigo != 0:
                print(salida.rstrip()[-3000:])
                print("FAILED {}. Fix: check the network and the error above, then run `entorno` again.".format(paso))
                return 1
    env = RAIZ / ".env"
    if env.exists():
        print("ok   .env already exists: left untouched")
    else:
        datos = (RAIZ / ".env.example").read_bytes()
        descriptor = os.open(str(env), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as fichero:
            fichero.write(datos)
        os.chmod(str(env), 0o600)
        print("ok   .env created from .env.example (permissions 600): the person fills it in")
    print("done environment in {}".format(venv))
    return 0


def servicios(args):
    if not _es_linux():
        print("Services: only on Linux (systemd); this is {}. Nothing has been written.".format(
            platform.system() or sys.platform))
        print("Start the web by hand, from the TriData folder: {} web".format(
            shlex.quote(str(RAIZ / ".venv" / "bin" / "tridata"))))
        print("and open http://127.0.0.1:{}".format(PUERTO))
        return 1
    tridata = RAIZ / ".venv" / "bin" / "tridata"
    _, problemas = _requisitos(con_python=False, con_git=False)
    if not tridata.exists():
        problemas.append("environment: {} does not exist. Fix: run `python3 scripts/instalar.py entorno` "
                         "first.".format(tridata))
    if problemas:
        return _avisa(problemas)
    destino = Path(os.path.expanduser(args.destino)) if args.destino else Path.home() / ".config" / "systemd" / "user"
    nuevos = {}
    for nombre in SERVICIOS:
        nuevos[nombre] = rellenar((PLANTILLAS / nombre).read_text(encoding="utf-8"), RAIZ, tridata)
    nuevos[TEMPORIZADOR] = (PLANTILLAS / TEMPORIZADOR).read_text(encoding="utf-8")
    ajenos = []
    for nombre in SERVICIOS:
        previo = destino / nombre
        if not previo.exists() or previo.read_text(encoding="utf-8", errors="replace") == nuevos[nombre]:
            continue
        apunta = adonde_apunta(previo.read_text(encoding="utf-8", errors="replace"))
        if apunta is None or not _dentro(apunta, RAIZ):
            ajenos.append((nombre, apunta))
    if ajenos and not args.reemplazar:
        print("Not replaced (nothing has been written): there are already TriData services for ANOTHER folder:")
        for nombre, apunta in ajenos:
            print("  - {} points to {}".format(destino / nombre, apunta or "(no ExecStart)"))
        print("To replace them with this folder ({}), run `servicios --reemplazar`.".format(RAIZ))
        return 1
    destino.mkdir(parents=True, exist_ok=True)
    cambiados = []
    for nombre, texto in nuevos.items():
        fichero = destino / nombre
        if fichero.exists() and fichero.read_text(encoding="utf-8", errors="replace") == texto:
            print("ok   {} already as it should be".format(fichero))
            continue
        fichero.write_text(texto, encoding="utf-8")
        cambiados.append(nombre)
        print("ok   {} written".format(fichero))
    if args.sin_activar:
        print("skip activation (--sin-activar)")
        return 0
    ordenes = [["systemctl", "--user", "daemon-reload"],
               ["systemctl", "--user", "enable", "--now", "tridata-web.service", TEMPORIZADOR]]
    if "tridata-web.service" in cambiados:
        ordenes.append(["systemctl", "--user", "restart", "tridata-web.service"])
    for orden in ordenes:
        codigo, salida = _corre(orden, timeout=60)
        if codigo != 0:
            print(salida.rstrip())
            print("FAILED `{}`. Fix: see `journalctl --user -u tridata-web` and run `servicios` again.".format(
                " ".join(orden)))
            return 1
        print("ok   " + " ".join(orden))
    print("done the web starts with the computer (http://127.0.0.1:{}) and the daily routine runs at 08:00".format(
        PUERTO))
    return 0


def mcp(args):
    programa = str(RAIZ / ".venv" / "bin" / "tridata-mcp")
    citado = shlex.quote(programa)
    print("Connect the team (MCP server `tridata-mcp` of this folder). Copy the line for your AI:")
    print()
    print("Claude Code (run it inside the folder of the coach's project: only its sessions see TriData):")
    print("  claude mcp add --scope project tridata -- {}".format(citado))
    print()
    print("Gemini CLI:")
    print("  gemini mcp add tridata {}".format(citado))
    print()
    print("Claude Desktop (claude_desktop_config.json, inside \"mcpServers\"):")
    print("  " + json.dumps({"tridata": {"command": programa}}, ensure_ascii=False))
    if not Path(programa).exists():
        print()
        print("note: {} does not exist yet: run `entorno` first.".format(programa))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="instalar.py", description="Install TriData in this folder, step by step.")
    sub = parser.add_subparsers(dest="orden")
    p = sub.add_parser("comprobar", help="what is there and what is missing")
    p.add_argument("--python", help="interpreter to check (default: this one, or a python3.10+ in the PATH)")
    p.add_argument("--puerto", type=int, default=PUERTO, help="port of the web (default: 8765)")
    p = sub.add_parser("entorno", help="create .venv, install TriData and create .env")
    p.add_argument("--python", help="interpreter for .venv (default: this one, or a python3.10+ in the PATH)")
    p.add_argument("--sin-pip", action="store_true", help="do not run pip (tests)")
    p = sub.add_parser("servicios", help="write and turn on the web and the daily routine")
    p.add_argument("--reemplazar", action="store_true", help="replace TriData services of another folder")
    p.add_argument("--sin-activar", action="store_true", help="only write the files; do not touch systemd")
    p.add_argument("--destino", help="folder for the unit files (default: ~/.config/systemd/user)")
    sub.add_parser("mcp", help="how to connect the team in your AI")
    args = parser.parse_args(argv)
    if args.orden is None:
        parser.print_help()
        return 2
    return {"comprobar": comprobar, "entorno": entorno, "servicios": servicios, "mcp": mcp}[args.orden](args)


if __name__ == "__main__":
    sys.exit(main())
