#!/usr/bin/env python3
"""Unit 156 (R6, S10): the daily routine must run with the same Python environment that `scripts/ci/security` audits.

Reads the routine's systemd service (by default `$HOME/.config/systemd/user/tridata-sync.service`), takes the
`tridata` it runs (`Environment=TRIDATA=…`; empty or missing: `.venv/bin/tridata` next to its `ExecStart`), and
compares that environment (the folder above `bin/`) with the audited one (`sys.prefix` of the Python that runs this,
or `--prefijo`). Exit 0 when they match or when there is no service (GitHub Actions, another machine); exit 1, with
what to do, when the routine runs an environment nobody audits. Standard library only.
"""
from __future__ import annotations

import argparse
import os
import shlex
import sys
from pathlib import Path

SERVICIO = Path(".config") / "systemd" / "user" / "tridata-sync.service"


def _expandir(valor: str) -> str:
    """The systemd specifiers that a hand-written service uses for the home folder (`%h`, and `%%` for a «%»)."""
    return valor.replace("%%", "\0").replace("%h", str(Path.home())).replace("\0", "%")


def _claves(servicio: Path) -> tuple[str | None, str | None]:
    """`(TRIDATA, first word of ExecStart)` of the `[Service]` section; the last assignment wins, as in systemd."""
    tridata: str | None = None
    exec_start: str | None = None
    seccion = ""
    for cruda in servicio.read_text(encoding="utf-8").splitlines():
        linea = cruda.strip()
        if not linea or linea.startswith(("#", ";")):
            continue
        if linea.startswith("[") and linea.endswith("]"):
            seccion = linea
            continue
        if seccion != "[Service]" or "=" not in linea:
            continue
        clave, valor = (p.strip() for p in linea.split("=", 1))
        if clave == "Environment":
            try:
                partes = shlex.split(valor)
            except ValueError:
                partes = valor.split()
            for parte in partes:
                nombre, _, dato = parte.partition("=")
                if nombre == "TRIDATA":
                    tridata = _expandir(dato)
        elif clave == "ExecStart" and valor:
            try:
                palabras = shlex.split(valor)
            except ValueError:
                palabras = valor.split()
            if palabras:
                exec_start = _expandir(palabras[0].lstrip("@-:+!"))
    return tridata, exec_start


def entorno_de_la_rutina(servicio: Path) -> Path | None:
    """The environment folder the routine runs `tridata` from, or None if the service names none."""
    tridata, exec_start = _claves(servicio)
    if tridata:
        return Path(tridata).parent.parent
    if exec_start:
        return Path(exec_start).parent / ".venv"
    return None


def _real(ruta: Path) -> Path:
    return Path(os.path.realpath(ruta))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--servicio", type=Path, default=None, help="the routine's service (default: the user's)")
    parser.add_argument("--prefijo", type=Path, default=None, help="the audited environment (default: sys.prefix)")
    args = parser.parse_args(argv)
    servicio = args.servicio or Path.home() / SERVICIO
    auditado = _real(args.prefijo or Path(sys.prefix))
    if not servicio.is_file():
        print(f"entorno de la rutina: no hay servicio de la rutina en esta máquina ({servicio.name}); nada que comparar.")
        return 0
    entorno = entorno_de_la_rutina(servicio)
    if entorno is None:
        print(f"entorno de la rutina: {servicio} no dice qué tridata corre (ni TRIDATA= ni ExecStart=): no se audita. "
              f"Pon Environment=TRIDATA={auditado}/bin/tridata y haz systemctl --user daemon-reload.", file=sys.stderr)
        return 1
    if _real(entorno) == auditado:
        print(f"entorno de la rutina: mismo entorno que el auditado ({auditado}).")
        return 0
    print(f"entorno de la rutina: la rutina diaria corre con {entorno} ({servicio}), que no se audita: el entorno "
          f"que revisa esta comprobación es {auditado}. Arreglo: en el servicio, "
          f"Environment=TRIDATA={auditado}/bin/tridata (y ExecStart= al daily_update.sh de este checkout), luego "
          "systemctl --user daemon-reload.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
