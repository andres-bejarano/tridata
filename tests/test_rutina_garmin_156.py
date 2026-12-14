"""Unit 156: the 08:00 routine runs with the same audited environment as the app, and a written plan if Garmin changes.

R1 garminconnect/garth pinned (==), certifi/urllib3 with a floor · R2 (R-460, C-580) more than 48 h failing: the
warning of today adds that Garmin may have changed something · R3 (C-581) the PC was off, or less than 48 h, or no
good sync: the usual warning (C-124..C-127) · R4 the failing `tridata sync` says it in sync.log too · R5 (R-461,
C-582) DATOS_DIR for the log, the exports and the deficit diary · R6 (load-bearing) `scripts/ci/security` goes red
when the routine's service runs another environment than the audited one · R7 the recipe «Si Garmin cambia» in
AGENTS.md.

Garmin is NEVER called: `GarminClient` is a double. The routine runs with bash against a fake `tridata` (it only
writes down what it is asked) and a temporary HOME. Services and environments are invented, in `tmp_path`.
Every value is invented.
"""
from __future__ import annotations

import os
import re
import shutil
import stat
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import pytest

from tridata import cli
from tridata.garmin_client import GarminAuthError
from tridata.storage import DataStore
from tridata.sync import aviso_sync

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10 (GitHub runs the suite there too)
    tomllib = None  # type: ignore[assignment]

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "daily_update.sh"
ENTORNO = REPO / "scripts" / "ci" / "entorno_rutina.py"
SECURITY = REPO / "scripts" / "ci" / "security"
EMAIL = "persona.inventada@ejemplo.invalid"
CLAVE = "clave-inventada-156"

FRASE = ("Lleva más de 2 días fallando: puede que Garmin haya cambiado algo y haya que actualizar TriData "
         "(pídeselo a tu IA: «Si Garmin cambia», en AGENTS.md).")


# -- R1: pins and floors ------------------------------------------------------------------------------------------

def _dependencias() -> list[str]:
    texto = (REPO / "pyproject.toml").read_text(encoding="utf-8")
    if tomllib is not None:
        return list(tomllib.loads(texto)["project"]["dependencies"])
    bloque = re.search(r"^dependencies = \[(.*?)^\]", texto, re.MULTILINE | re.DOTALL)
    assert bloque
    return re.findall(r'^\s*"([^"]+)"', bloque.group(1), re.MULTILINE)


def test_r1_garmin_fijo_y_suelos_de_certifi_y_urllib3():  # R1
    deps = [d.replace(" ", "") for d in _dependencias()]
    assert "garminconnect==0.3.2" in deps
    assert "garth==0.8.0" in deps
    assert "certifi>=2026.10.18" in deps
    assert "urllib3>=2.8.0" in deps
    for nombre in ("garminconnect", "garth"):
        assert [d for d in deps if re.match(rf"{nombre}\b", d)] == [f"{nombre}=={'0.3.2' if nombre == 'garminconnect' else '0.8.0'}"]


# -- R2 / R3: the warning of today --------------------------------------------------------------------------------

def _estado(ok_en=None, fallo_en=None, motivo=None):
    return {"ok_en": ok_en, "fallo_en": fallo_en, "fallo_motivo": motivo}


OK_LUNES = "2026-10-12T08:01:00"  # Monday 12


@pytest.mark.parametrize(("estado", "ahora", "cambia", "texto"), [
    # R2: last good Monday 12 08:01, a failure Wednesday 14 08:03 (48 h 02 min after it)
    (_estado(OK_LUNES, "2026-10-14T08:03:00", "sesion"), datetime(2026, 10, 14, 10, 0), True,
     f"Garmin no se ha sincronizado desde el lunes 12 a las 08:01. {FRASE} Se vuelve a intentar sola cada hora "
     "hasta las 14:00."),
    # R2, late in the day: the retry sentence says tomorrow
    (_estado(OK_LUNES, "2026-10-14T14:00:00", "conexion"), datetime(2026, 10, 14, 15, 0), True,
     f"Garmin no se ha sincronizado desde el lunes 12 a las 08:01. {FRASE} Se vuelve a intentar mañana a las "
     "08:00."),
    # R3: a failure 47 h after the good one: the usual warning
    (_estado(OK_LUNES, "2026-10-14T07:01:00", "sesion"), datetime(2026, 10, 14, 7, 30), False,
     "Garmin no se ha sincronizado desde el lunes 12 a las 08:01. Se vuelve a intentar sola cada hora hasta las "
     "14:00."),
    # R3: 72 h without a good sync and no failure written down (the PC was off): the usual warning
    (_estado(OK_LUNES), datetime(2026, 10, 15, 8, 1), False,
     "Garmin no se ha sincronizado desde el lunes 12 a las 08:01. Se vuelve a intentar sola cada hora hasta las "
     "14:00."),
    # R3: no good sync ever, only failures: the usual warning with its motive
    (_estado(None, "2026-10-14T08:03:00", "sesion"), datetime(2026, 10, 14, 10, 0), False,
     "Garmin no se ha sincronizado: el último intento, hoy a las 08:03, Garmin no dejó iniciar sesión. Se vuelve "
     "a intentar sola cada hora hasta las 14:00."),
    # R3: an older failure than the good one does not count
    (_estado(OK_LUNES, "2026-10-11T08:03:00", "sesion"), datetime(2026, 10, 15, 8, 1), False,
     "Garmin no se ha sincronizado desde el lunes 12 a las 08:01. Se vuelve a intentar sola cada hora hasta las "
     "14:00."),
])
def test_r2_r3_frase_de_garmin_ha_cambiado(estado, ahora, cambia, texto):  # R2, R3 · R-91, C-124..C-127
    r = aviso_sync(estado, ahora)
    assert r["garmin_cambia"] is cambia
    assert r["aviso"] is True
    assert r["texto"] == texto
    assert (FRASE in r["texto"]) is cambia


def test_r3_sin_registro_ni_aviso_garmin_cambia_es_false():  # R3
    for estado in (None, _estado("2026-10-14T08:01:00")):
        r = aviso_sync(estado, datetime(2026, 10, 14, 10, 0))
        assert r["aviso"] is False and r["texto"] is None and r["garmin_cambia"] is False


# -- R4: the line in sync.log -------------------------------------------------------------------------------------

class _ClienteQueNoEntra:
    def __init__(self, *a, **k) -> None:
        pass

    def login(self) -> None:
        raise GarminAuthError(f"Could not authenticate with Garmin Connect: {EMAIL}: Failed to retrieve social "
                              'profile {"token": "inventado"}')


@pytest.fixture
def sync(tmp_path, monkeypatch):
    db = tmp_path / "data.sqlite3"
    store = DataStore(db)
    monkeypatch.setenv("GARMIN_EMAIL", EMAIL)
    monkeypatch.setenv("GARMIN_PASSWORD", CLAVE)
    monkeypatch.setattr(cli, "DEFAULT_DB_PATH", db)
    monkeypatch.setattr(cli, "DataStore", lambda *a, **k: store)
    monkeypatch.setattr(cli, "load_dotenv", lambda *a, **k: None)
    monkeypatch.setattr(cli, "_ahora", lambda: datetime(2026, 10, 21, 8, 3))
    monkeypatch.setattr(cli, "_cerrar_dias", lambda store: None)
    return store


@pytest.mark.parametrize(("ok", "sale"), [
    (datetime(2026, 10, 18, 8, 1), True),   # three days ago
    (datetime(2026, 10, 20, 8, 1), False),  # yesterday
])
def test_r4_linea_aviso_en_la_salida_del_sync_que_falla(sync, capsys, ok, sale):  # R4
    sync.marcar_sync_ok(ok)
    with patch("tridata.cli.GarminClient", _ClienteQueNoEntra):
        assert cli.main(["sync"]) == 1
    err = capsys.readouterr().err
    avisos = [linea for linea in err.splitlines() if linea.startswith("AVISO: más de 2 días sin sincronizar con Garmin")]
    if sale:
        assert len(avisos) == 1
        assert "«Si Garmin cambia»" in avisos[0] and "AGENTS.md" in avisos[0]
    else:
        assert avisos == []
    for fuera in (EMAIL, CLAVE, "token", "{"):
        assert fuera not in err


def test_r4_el_aviso_del_web_tampoco_lleva_nada_personal():  # R4
    r = aviso_sync(_estado(OK_LUNES, "2026-10-14T08:03:00", "sesion"), datetime(2026, 10, 14, 10, 0))
    for fuera in (EMAIL, CLAVE, "token", "{"):
        assert fuera not in r["texto"]


# -- R5: DATOS_DIR in daily_update.sh -----------------------------------------------------------------------------

FALSO = """#!/usr/bin/env bash
echo "tridata $*" >> "$LLAMADAS"
previo=""
for arg in "$@"; do
    if [ "$previo" = "--out" ]; then mkdir -p "$(dirname "$arg")" && : > "$arg"; fi
    previo="$arg"
done
exit 0
"""


def _path_sin_tridata() -> str:
    carpetas = os.environ.get("PATH", "").split(os.pathsep)
    return os.pathsep.join(c for c in carpetas if c and not (Path(c) / "tridata").exists())


def _rutina(tmp_path: Path, **extra: str):
    raiz = (tmp_path / "codigo").resolve()
    raiz.mkdir()
    shutil.copy(SCRIPT, raiz / "daily_update.sh")
    falso = tmp_path / "bin" / "tridata"
    falso.parent.mkdir()
    falso.write_text(FALSO, encoding="utf-8")
    falso.chmod(falso.stat().st_mode | stat.S_IEXEC)
    casa = tmp_path / "casa"
    casa.mkdir()
    llamadas = tmp_path / "llamadas.txt"
    entorno = {"PATH": _path_sin_tridata(), "HOME": str(casa), "TRIDATA": str(falso), "RETRY_DELAY_SECONDS": "0",
               "RATE_LIMIT_DELAY_SECONDS": "0", "LLAMADAS": str(llamadas), **extra}
    r = subprocess.run(["bash", str(raiz / "daily_update.sh")], env=entorno, cwd=str(tmp_path),  # noqa: S603, S607
                       capture_output=True, text=True, check=False, timeout=60)
    return r, raiz, llamadas.read_text(encoding="utf-8").splitlines() if llamadas.exists() else []


def _datos(tmp_path: Path) -> Path:
    datos = (tmp_path / "mis datos").resolve()
    (datos / "deficit").mkdir(parents=True)
    (datos / "deficit" / "deficit.md").write_text("diario inventado\n", encoding="utf-8")
    (datos / "deficit" / "grafica_peso_deficit.html").write_text("<p>inventada</p>\n", encoding="utf-8")
    return datos


def test_r5_datos_dir_lleva_log_exportaciones_y_diario(tmp_path):  # R5 · R-461, C-582
    datos = _datos(tmp_path)
    r, raiz, llamadas = _rutina(tmp_path, DATOS_DIR=str(datos))
    assert r.returncode == 0, r.stderr
    log = (datos / "sync.log").read_text(encoding="utf-8")
    assert "Done." in log
    assert (datos / "exports" / "garmin_export.md").exists() and (datos / "exports" / "nutricion.md").exists()
    assert not (raiz / "sync.log").exists() and not (raiz / "exports").exists()
    backup = [linea for linea in llamadas if linea.startswith("tridata backup")]
    assert backup == [f"tridata backup --extra {datos}/deficit/deficit.md "
                      f"--extra {datos}/deficit/grafica_peso_deficit.html"]


def test_r5_log_y_exports_explicitos_mandan_sobre_datos_dir(tmp_path):  # R5
    datos = _datos(tmp_path)
    otro_log = tmp_path / "otro.log"
    otros_exports = tmp_path / "otros exports"
    r, _, llamadas = _rutina(tmp_path, DATOS_DIR=str(datos), LOG=str(otro_log), EXPORTS_DIR=str(otros_exports))
    assert r.returncode == 0, r.stderr
    assert "Done." in otro_log.read_text(encoding="utf-8")
    assert (otros_exports / "garmin_export.md").exists()
    assert not (datos / "sync.log").exists() and not (datos / "exports").exists()
    assert any(f"--extra {datos}/deficit/deficit.md" in linea for linea in llamadas)


def test_r5_sin_diario_no_hay_extras(tmp_path):  # R5: missing files are not passed
    datos = (tmp_path / "vacia").resolve()
    datos.mkdir()
    r, _, llamadas = _rutina(tmp_path, DATOS_DIR=str(datos))
    assert r.returncode == 0, r.stderr
    assert [linea for linea in llamadas if linea.startswith("tridata backup")] == ["tridata backup"]


# -- R6 (load-bearing): the routine's environment is the audited one ----------------------------------------------

def _servicio(tmp_path: Path, *lineas: str) -> Path:
    ruta = tmp_path / "systemd" / "tridata-sync.service"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text("[Unit]\nDescription=inventado\n\n[Service]\nType=oneshot\n" + "\n".join(lineas) + "\n",
                    encoding="utf-8")
    return ruta


def _entorno(tmp_path: Path, nombre: str) -> Path:
    prefijo = (tmp_path / "entornos" / nombre).resolve()
    (prefijo / "bin").mkdir(parents=True)
    tridata = prefijo / "bin" / "tridata"
    tridata.write_text("#!/bin/sh\n", encoding="utf-8")
    tridata.chmod(0o755)
    return prefijo


def _comprueba(servicio: Path, prefijo: Path, casa: Path | None = None):
    env = {**os.environ, "HOME": str(casa)} if casa else dict(os.environ)
    return subprocess.run([sys.executable, str(ENTORNO), "--servicio", str(servicio), "--prefijo", str(prefijo)],  # noqa: S603
                          capture_output=True, text=True, check=False, timeout=30, env=env)


def test_r6_entorno_distinto_sale_en_rojo(tmp_path):  # R6
    conda = _entorno(tmp_path, "conda-viejo")
    venv = _entorno(tmp_path, "venv-auditado")
    servicio = _servicio(tmp_path, "ExecStart=/inventado/daily_update.sh", f"Environment=TRIDATA={conda}/bin/tridata")
    r = _comprueba(servicio, venv)
    salida = r.stdout + r.stderr
    assert r.returncode == 1, salida
    assert str(conda) in salida
    assert "no se audita" in salida
    assert "TRIDATA=" in salida and "daemon-reload" in salida  # how to fix it


def test_r6_mismo_entorno_en_verde(tmp_path):  # R6
    venv = _entorno(tmp_path, "venv-auditado")
    servicio = _servicio(tmp_path, "ExecStart=/inventado/daily_update.sh", f"Environment=TRIDATA={venv}/bin/tridata")
    r = _comprueba(servicio, venv)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "mismo entorno" in r.stdout


def test_r6_con_comillas_y_porcentaje_h(tmp_path):  # R6: how systemd writes it
    casa = (tmp_path / "casa con espacio").resolve()
    venv = casa / ".venvs" / "dev"
    (venv / "bin").mkdir(parents=True)
    servicio = _servicio(tmp_path, "ExecStart=%h/codigo/daily_update.sh",
                         'Environment="TRIDATA=%h/.venvs/dev/bin/tridata" "OTRA=1"')
    r = _comprueba(servicio, venv, casa=casa)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "mismo entorno" in r.stdout
    otro = _entorno(tmp_path, "otro")
    assert _comprueba(servicio, otro, casa=casa).returncode == 1


def test_r6_sin_tridata_mira_el_venv_junto_al_execstart(tmp_path):  # R6
    raiz = (tmp_path / "carpeta").resolve()
    (raiz / ".venv" / "bin").mkdir(parents=True)
    servicio = _servicio(tmp_path, f"ExecStart={raiz}/daily_update.sh", "Environment=TRIDATA=")
    assert _comprueba(servicio, raiz / ".venv").returncode == 0
    r = _comprueba(servicio, _entorno(tmp_path, "auditado"))
    assert r.returncode == 1 and str(raiz / ".venv") in r.stdout + r.stderr


def test_r6_sin_servicio_lo_dice_y_sigue(tmp_path):  # R6: GitHub Actions, another machine
    r = _comprueba(tmp_path / "no-existe.service", _entorno(tmp_path, "auditado"))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "no hay servicio" in r.stdout
    assert len(r.stdout.strip().splitlines()) == 1


def test_r6_sin_argumentos_lee_el_servicio_de_home(tmp_path):  # R6: the default path is $HOME/.config/...
    casa = (tmp_path / "casa").resolve()
    otro = _entorno(tmp_path, "otro")
    servicio = casa / ".config" / "systemd" / "user" / "tridata-sync.service"
    servicio.parent.mkdir(parents=True)
    servicio.write_text(f"[Service]\nExecStart=/x/daily_update.sh\nEnvironment=TRIDATA={otro}/bin/tridata\n",
                        encoding="utf-8")
    r = subprocess.run([sys.executable, str(ENTORNO)], capture_output=True, text=True, check=False,  # noqa: S603
                       timeout=30, env={**os.environ, "HOME": str(casa)})
    assert r.returncode == 1 and str(otro) in r.stdout + r.stderr


def test_r6_security_lo_llama_antes_de_pip_audit_y_sin_tapar_el_rojo():  # R6
    texto = SECURITY.read_text(encoding="utf-8")
    lineas = [linea for linea in texto.splitlines() if "entorno_rutina.py" in linea and not linea.lstrip().startswith("#")]
    assert lineas, "scripts/ci/security does not call entorno_rutina.py"
    assert all("|| true" not in linea for linea in lineas)
    assert all(re.match(r"\s*python\s", linea) for linea in lineas)  # the same python that audits
    assert texto.index("entorno_rutina.py") < texto.index("python -m pip_audit")


# -- R7: the recipe in AGENTS.md ----------------------------------------------------------------------------------

def _seccion(texto: str, titulo: str) -> str:
    m = re.search(rf"^## {re.escape(titulo)}\s*$(.*?)(?=^## |\Z)", texto, re.MULTILINE | re.DOTALL)
    assert m, titulo
    return " ".join(m.group(1).split())


def test_r7_receta_si_garmin_cambia():  # R7
    seccion = _seccion((REPO / "AGENTS.md").read_text(encoding="utf-8"), "Si Garmin cambia")
    for cosa in ("garminconnect", "garth", "scripts/ci/full-suite", "scripts/ci/security", "tridata sync",
                 "Actualizar Garmin", "45", "FIT", "tridata importar-strava", "GPX", "TCX",
                 "P-20261203-911be41c", "P-20261113-c5045f83", "logfire", "opentelemetry"):
        assert cosa in seccion, cosa
    assert "NO importa" in seccion


def test_r7_la_maquina_ya_no_dice_que_conda_corre_la_rutina():  # R7
    seccion = _seccion((REPO / "AGENTS.md").read_text(encoding="utf-8"), "Qué necesita esta máquina")
    assert "corre la rutina diaria de las 08:00 (`daily_update.sh`, timer `tridata-sync`) y el MCP" not in seccion
    assert not re.search(r"entorno corre la rutina", seccion)
    assert "solo como base del venv" in seccion
    assert "~/.venvs/tridata-dev" in seccion and "tridata-sync" in seccion and "DATOS_DIR" in seccion
