"""Conversión de eventos del dominio a texto para la interfaz."""

from gandeiro.motor.eventos import EventoSimulacion

_ETIQUETAS_CATEGORIA = {
    "reproduccion": "Reproducción",
    "salud": "Salud",
    "produccion": "Producción",
    "financiero": "Finanzas",
    "sistema": "Sistema",
}


def formatear_evento(evento: EventoSimulacion) -> str:
    """Devuelve la representación de un evento para el diario."""
    categoria = _ETIQUETAS_CATEGORIA.get(evento.categoria, evento.categoria.title())
    return f"{categoria}: {evento.mensaje}"