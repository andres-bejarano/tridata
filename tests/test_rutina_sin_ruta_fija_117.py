"""Unit 117: the daily routine works in any folder and on any computer (REC-56, G-76).

R1 (R-345, C-439) without LOG/EXPORTS_DIR the log and the exports stay in the routine's own folder ·
R2 (R-346, C-440, C-441) without TRIDATA it uses `.venv/bin/tridata` of its folder, then the one in the PATH;
with none it says so in the log, calls nothing and ends with an error · R3 (R-347, C-442) the README install
command writes the service with that folder and that `tridata` · R4 (R-348, C-443) neither the script nor
the service carry a user folder.

`daily_update.sh` is copied to an invented folder and runs with bash against fake `tridata` programs (they
only write down what they are asked) and a temporary HOME: nothing real is touched, Garmin is never called.
"""
from __future__ import annotations

import os
import re
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "daily_update.sh"
SERVICIO = REPO / ".config" / "systemd" / "user" / "tridata-sync.service"
README = REPO / "README.md"

FALSO = """#!/usr/bin/env bash
echo "{nombre} $*" >> "$LLAMADAS"
previo=""
for arg in "$@"; do
    if [ "$previo" = "--out" ]; then mkdir -p "$(dirname "$arg")" && : > "$arg"; fi
    previo="$arg"
done
exit 0
"""


def _path_sin_tridata() -> str:
    """The PATH of the tests without any folder that has a `tridata` (the dev venv has a real one)."""
    carpetas = os.environ.get("PATH", "").split(os.pathsep)
    return os.pathsep.join(c for c in carpetas if c and not (Path(c) / "tridata").exists())


def _falso(ruta: Path, nombre: str) -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(FALSO.replace("{nombre}", nombre), encoding="utf-8")
    ruta.chmod(ruta.stat().st_mode | stat.S_IEXEC)
    return ruta


def _carpeta(tmp_path: Path) -> Path:
    raiz = (tmp_path / "otra" / "carpeta" / "tridata").resolve()
    raiz.mkdir(parents=True)
    shutil.copy(SCRIPT, raiz / "daily_update.sh")
    return raiz


def _corre(raiz: Path, tmp_path: Path, extra_path: str = "", tridata: str | None = None):
    casa = tmp_path / "casa"
    casa.mkdir(exist_ok=True)
    llamadas = tmp_path / "llamadas.txt"
    path = _path_sin_tridata()
    entorno = {"PATH": f"{extra_path}{os.pathsep}{path}" if extra_path else path, "HOME": str(casa),
               "RETRY_DELAY_SECONDS": "0", "RATE_LIMIT_DELAY_SECONDS": "0", "LLAMADAS": str(llamadas)}
    if tridata is not None:
        entorno["TRIDATA"] = tridata
    r = subprocess.run(["bash", str(raiz / "daily_update.sh")], env=entorno, cwd=str(tmp_path),  # noqa: S603, S607
                       capture_output=True, text=True, check=False, timeout=60)
    lineas = llamadas.read_text(encoding="utf-8").splitlines() if llamadas.exists() else []
    return r, lineas


# -- R1 (load-bearing): the log and the exports in the routine's own folder ---------------------------------------

def test_r1_el_log_y_las_exportaciones_quedan_en_su_carpeta(tmp_path):  # R-345, C-439
    raiz = _carpeta(tmp_path)
    _falso(raiz / ".venv" / "bin" / "tridata", "venv")

    r, llamadas = _corre(raiz, tmp_path)

    assert r.returncode == 0, r.stderr
    log = raiz / "sync.log"
    assert log.is_file() and log.read_text(encoding="utf-8").rstrip().endswith("Done.")
    salidas = [Path(c.split("--out ", 1)[1].split()[0]) for c in llamadas if "--out " in c]
    assert salidas, llamadas
    assert all(s.parent == raiz / "exports" for s in salidas), salidas
    assert (raiz / "exports" / "nutricion.md").is_file() and (raiz / "exports" / "pmc.md").is_file()
    assert not (tmp_path / "casa" / "projects").exists()


# -- R2: which `tridata` it uses, and a clean stop without any --------------------------------------------------------

@pytest.mark.parametrize("caso", ["dado", "venv", "path", "ninguno", "vacio", "vacio_con_path"])
def test_r2_resuelve_tridata(tmp_path, caso):  # R-346, C-440, C-441
    raiz = _carpeta(tmp_path)
    en_path = tmp_path / "bin"
    tridata = None
    if caso in ("dado", "venv", "path", "vacio_con_path"):
        _falso(en_path / "tridata", "path")
    if caso in ("dado", "venv"):
        _falso(raiz / ".venv" / "bin" / "tridata", "venv")
    if caso == "dado":
        tridata = str(_falso(tmp_path / "otro" / "tridata", "dado"))
    if caso in ("vacio", "vacio_con_path"):
        tridata = ""  # an empty TRIDATA= (the service installed without one) counts as not given

    r, llamadas = _corre(raiz, tmp_path, extra_path=str(en_path), tridata=tridata)

    if caso in ("ninguno", "vacio"):
        assert r.returncode != 0
        assert llamadas == []
        log = (raiz / "sync.log").read_text(encoding="utf-8")
        assert "no encuentro tridata" in log.lower()
        assert "reinstala la rutina" in log.lower() and "entorno" in log.lower()
        assert "backup OK" not in log and "sync" not in log.lower().replace("sync.log", "")
        assert not (raiz / "exports").exists()
        assert not (tmp_path / "casa" / ".tridata" / "last_routine").exists()
    else:
        esperado = "path" if caso == "vacio_con_path" else caso
        assert r.returncode == 0, r.stderr
        assert llamadas and {c.split()[0] for c in llamadas} == {esperado}


# -- R3: the README install command writes the service with this folder and this `tridata` ----------------------------

def _orden_de_instalar() -> list[str]:
    texto = README.read_text(encoding="utf-8")
    seccion = texto.split("### 5.", 1)[1].split("\n### ", 1)[0]
    bloque = seccion.split("```bash", 1)[1].split("```", 1)[0]
    return [linea for linea in bloque.strip().splitlines() if linea.strip() and not linea.startswith("#")]


def test_r3_el_comando_del_readme_escribe_la_carpeta_y_el_tridata(tmp_path):  # R-347, C-442
    lineas = _orden_de_instalar()
    assert any("@RAIZ@" in linea and "@TRIDATA@" in linea for linea in lineas), lineas
    assert not re.search(r"[Ee]dita .*ExecStart", README.read_text(encoding="utf-8"))
    instalar = [linea for linea in lineas if not linea.lstrip().startswith("systemctl")]

    raiz = (tmp_path / "mi sitio" / "tridata").resolve()
    (raiz / ".config" / "systemd" / "user").mkdir(parents=True)
    for nombre in ("tridata-sync.service", "tridata-sync.timer"):
        shutil.copy(SERVICIO.parent / nombre, raiz / ".config" / "systemd" / "user" / nombre)
    casa = tmp_path / "casa"
    (casa / ".config" / "systemd" / "user").mkdir(parents=True)
    falso = _falso(tmp_path / "entorno" / "bin" / "tridata", "path")
    entorno = {"PATH": f"{falso.parent}{os.pathsep}{_path_sin_tridata()}", "HOME": str(casa)}

    r = subprocess.run(["bash", "-euo", "pipefail", "-c", "\n".join(instalar)], env=entorno,  # noqa: S603, S607
                       cwd=str(raiz), capture_output=True, text=True, check=False, timeout=30)

    assert r.returncode == 0, r.stderr
    instalado = (casa / ".config" / "systemd" / "user" / "tridata-sync.service").read_text(encoding="utf-8")
    assert f"ExecStart={raiz}/daily_update.sh" in instalado
    assert f"Environment=TRIDATA={falso}" in instalado
    assert "@" not in instalado
    assert (casa / ".config" / "systemd" / "user" / "tridata-sync.timer").is_file()


def test_r3_la_plantilla_lleva_los_dos_huecos():  # R-347, G-76
    servicio = SERVICIO.read_text(encoding="utf-8")
    assert "ExecStart=@RAIZ@/daily_update.sh" in servicio
    assert "Environment=TRIDATA=@TRIDATA@" in servicio


# -- R4: no user folder in the script or the service -----------------------------------------------------------------

@pytest.mark.parametrize("fichero", [SCRIPT, SERVICIO], ids=["daily_update.sh", "tridata-sync.service"])
def test_r4_sin_carpetas_de_usuario(fichero):  # R-348, C-443
    texto = fichero.read_text(encoding="utf-8")
    for prohibido in ("projects/tridata", "projects/ironman", "/home/", "anaconda3"):
        assert prohibido not in texto, prohibido
