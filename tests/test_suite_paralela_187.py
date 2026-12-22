"""Unit 187: `scripts/ci/full-suite` spreads the suite over several processes, by file (pytest-xdist).

R1: by default `full-suite` passes `-n <processes> --dist loadfile` to pytest, with the processes bounded by the
machine (never more than its CPUs). R5: `TRIDATA_SUITE_PROCESOS=1` runs it in ONE process, as before. And
`pytest-xdist` is in the `dev` extra (GitHub installs `.[dev]`).

The script is run for real, with a fake `python` first in the PATH that only writes down its arguments: so the test
checks what `full-suite` would ask pytest for, without running the suite inside the suite.
"""
from __future__ import annotations

import os
import re
import stat
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
FULL_SUITE = RAIZ / "scripts" / "ci" / "full-suite"


def _correr_full_suite(tmp_path: Path, procesos: str | None) -> tuple[int, list[str], str]:
    """Runs `full-suite` with a fake `python`; returns its exit code, the args of `python -m pytest` and stderr."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    registro = tmp_path / "args.txt"
    falso = bin_dir / "python"
    falso.write_text(
        "#!/usr/bin/env bash\n"
        'if [ "${1:-}" = "-m" ] && [ "${2:-}" = "pytest" ]; then\n'
        f'  printf "%s\\n" "$@" > "{registro}"\n'
        "fi\n"
        "exit 0\n"
    )
    falso.chmod(falso.stat().st_mode | stat.S_IEXEC)
    entorno = {k: v for k, v in os.environ.items() if k != "TRIDATA_SUITE_PROCESOS"}
    entorno["PATH"] = f"{bin_dir}{os.pathsep}{entorno.get('PATH', '')}"
    if procesos is not None:
        entorno["TRIDATA_SUITE_PROCESOS"] = procesos
    hecho = subprocess.run(["bash", str(FULL_SUITE)],  # noqa: S603, S607 - our own script, fixed args
                           env=entorno, capture_output=True, text=True, timeout=60)
    args = registro.read_text().split("\n")[:-1] if registro.exists() else []
    return hecho.returncode, args, hecho.stderr


def _procesos(args: list[str]) -> int:
    assert "-n" in args, f"full-suite no reparte la suite en procesos (falta `-n`): {args}"
    return int(args[args.index("-n") + 1])


def test_por_defecto_reparte_por_fichero_en_varios_procesos_acotados(tmp_path: Path) -> None:
    rc, args, err = _correr_full_suite(tmp_path, None)
    assert rc == 0, err
    n = _procesos(args)
    assert 1 <= n <= (os.cpu_count() or 1), f"procesos por defecto fuera de la máquina: {n}"
    assert "--dist" in args and args[args.index("--dist") + 1] == "loadfile", f"no reparte por fichero: {args}"
    if (os.cpu_count() or 1) >= 4:
        assert n >= 2, f"en una máquina de {os.cpu_count()} CPU la suite debería ir en varios procesos: {n}"


def test_la_variable_fija_los_procesos(tmp_path: Path) -> None:
    rc, args, err = _correr_full_suite(tmp_path, "3")
    assert rc == 0, err
    assert _procesos(args) == 3
    assert args[args.index("--dist") + 1] == "loadfile"


def test_con_un_proceso_corre_en_serie_como_antes(tmp_path: Path) -> None:
    rc, args, err = _correr_full_suite(tmp_path, "1")
    assert rc == 0, err
    # `-n 0` is xdist's «no workers»: the suite runs in the same process, as before unit 187
    assert _procesos(args) == 0


@pytest.mark.parametrize("valor", ["0", "-2", "muchos", ""])
def test_un_valor_raro_para_la_suite_con_un_mensaje(tmp_path: Path, valor: str) -> None:
    rc, args, err = _correr_full_suite(tmp_path, valor)
    assert rc != 0 and args == []
    assert "TRIDATA_SUITE_PROCESOS" in err


def test_full_suite_sigue_siendo_una_sola_orden_de_pytest_estricta() -> None:
    texto = FULL_SUITE.read_text()
    assert "set -euo pipefail" in texto
    assert "|| true" not in texto
    assert len(re.findall(r"python -m pytest", texto)) == 1


def test_pytest_xdist_esta_en_dev() -> None:
    # no tomllib: GitHub also runs Python 3.10
    bloque = re.search(r"^dev = \[(.*?)^\]", (RAIZ / "pyproject.toml").read_text(), re.S | re.M)
    assert bloque, "no hay extra `dev` en pyproject.toml"
    assert re.search(r'"pytest-xdist\b', bloque.group(1)), bloque.group(1)
