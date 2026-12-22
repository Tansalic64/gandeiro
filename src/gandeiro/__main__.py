"""Punto de entrada: `uv run gandeiro` o `python -m gandeiro`."""

import argparse
import os
import sys


def _dpi_windows() -> None:
    """Evita que Windows 11 emborrone la ventana con el escalado al 125-150 %."""
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass


def main() -> None:
    ap = argparse.ArgumentParser(description="Gandeiro — O Relevo")
    ap.add_argument("--semilla", type=int, default=2026)
    ap.add_argument("--captura", help="guardar una captura PNG y salir (sin ventana)")
    ap.add_argument("--semanas", type=int, default=0, help="semanas a simular antes de mostrar")
    ap.add_argument("--libre", action="store_true", help="partida en modo libre (sin campaña)")
    ap.add_argument("--cargar", metavar="RANURA", choices=("auto", "1", "2", "3"),
                    help="empezar cargando una partida guardada")
    args = ap.parse_args()
    if args.captura:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        # las capturas no deben tocar las partidas reales del jugador
        import tempfile
        os.environ.setdefault("GANDEIRO_PARTIDAS", tempfile.mkdtemp(prefix="gandeiro-captura-"))
    else:
        _dpi_windows()
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

    from gandeiro.interfaz.app import App
    from gandeiro.motor.granja import Granja

    if args.cargar:
        from gandeiro import partidas
        from gandeiro.motor.persistencia import ErrorPartida
        try:
            granja = partidas.cargar(args.cargar)
        except (OSError, ErrorPartida) as exc:
            sys.exit(f"No se pudo cargar la ranura {args.cargar}: {exc}")
    else:
        granja = Granja.nueva_partida(args.semilla, modo="libre" if args.libre else "campana")
    app = App(granja)
    for _ in range(args.semanas):
        app.avanzar()
    app.ejecutar(captura=args.captura)


if __name__ == "__main__":
    main()
