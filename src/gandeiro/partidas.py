"""Ranuras de guardado en la carpeta de datos del usuario.

Windows: %APPDATA%\\Gandeiro\\partidas
Linux:   ~/.local/share/gandeiro/partidas  (o $XDG_DATA_HOME)
macOS:   ~/Library/Application Support/Gandeiro/partidas
Se puede forzar otra carpeta con la variable GANDEIRO_PARTIDAS.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from gandeiro.motor import persistencia
from gandeiro.motor.granja import Granja

RANURAS = ("auto", "1", "2", "3")
NOMBRES = {"auto": "Autoguardado", "1": "Partida 1", "2": "Partida 2", "3": "Partida 3"}
CADA_SEMANAS = 4   # autoguardado


def carpeta() -> Path:
    if os.environ.get("GANDEIRO_PARTIDAS"):
        return Path(os.environ["GANDEIRO_PARTIDAS"])
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / "Gandeiro"
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / "Gandeiro"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "gandeiro"
    return base / "partidas"


def ruta(ranura: str) -> Path:
    if ranura not in RANURAS:
        raise ValueError(f"Ranura desconocida: {ranura}")
    return carpeta() / f"{ranura}.json"


def guardar(granja: Granja, ranura: str) -> Path:
    return persistencia.guardar(granja, ruta(ranura))


def cargar(ranura: str) -> Granja:
    return persistencia.cargar(ruta(ranura))


def listar() -> dict[str, dict | None]:
    return {r: persistencia.resumen(ruta(r)) for r in RANURAS}
