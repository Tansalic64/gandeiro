"""Modo campaña «O Relevo» (fase 5): capítulos con objetivos y preguntas del temario SAGA03."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from importlib import resources
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from gandeiro.motor.granja import Granja


# ------------------------------------------------------------------ estado
@dataclass
class EstadoCampana:
    capitulo: int = 0                       # índice del capítulo en curso
    estrellas: list[int] = field(default_factory=list)   # estrellas de los capítulos cerrados
    resultados: list[list[bool]] = field(default_factory=list)   # objetivos cumplidos por capítulo
    correctas: int = 0                      # respuestas correctas en toda la campaña
    respondidas: int = 0
    preguntas_hechas: list[str] = field(default_factory=list)
    pregunta_pendiente: str | None = None   # id de la pregunta que espera respuesta
    ultima_pregunta: int = -10              # semana de la última pregunta
    ensilado_kg: float = 0.0                # forraje propio ensilado en el capítulo
    multas_graves: int = 0                  # en el capítulo
    semanas_sin_recogida: int = 0           # en el capítulo
    positivos: int = 0                      # en el capítulo
    semanas_sobrecarga: int = 0             # en el capítulo
    terminada: bool = False
    intro_vista: bool = False


@dataclass(frozen=True)
class Objetivo:
    texto: str
    cumple: Callable[[Granja], bool]
    progreso: Callable[[Granja], str]


@dataclass(frozen=True)
class Capitulo:
    titulo: str
    semana_fin: int
    intro: str
    objetivos: tuple[Objetivo, ...]
    recompensa: str = ""


def _patrimonio(g):
    from gandeiro.motor import sanidad
    return sanidad.patrimonio(g)["total"]


def _media_rcs(g):
    from gandeiro.motor import sanidad
    return sanidad.medias_movil(g)[0]


def _prima_media(g):
    ult = g.calidad[-52:]
    return sum(c.prima for c in ult) / len(ult) if ult else 0.0


def _gestantes(g):
    return sum(v.estado.name == "GESTANTE" for v in g.rebano)


def _euros(x):
    return f"{x:,.0f} €".replace(",", ".")


CAPITULOS: tuple[Capitulo, ...] = (
    Capitulo(
        "O primeiro inverno", 26,
        "Tu abuela te deja la explotación familiar de Tomiño: veinte vacas, dos hectáreas y un hórreo. "
        "El banco y la Xunta miran con lupa a los nuevos titulares: si pasas el primer invierno con las "
        "cuentas sanas y el rebaño en orden, te concederán la ayuda a la incorporación de jóvenes ganaderos.",
        (
            Objetivo("Tener al menos 25.000 € en caja", lambda g: g.dinero >= 25_000,
                     lambda g: _euros(g.dinero)),
            Objetivo("Que la industria no deje ninguna semana sin recoger la leche",
                     lambda g: g.campana.semanas_sin_recogida == 0,
                     lambda g: f"{g.campana.semanas_sin_recogida} semana"
                               f"{'s' if g.campana.semanas_sin_recogida != 1 else ''} sin recogida"),
            Objetivo("Llegar con 10 vacas gestantes o más", lambda g: _gestantes(g) >= 10,
                     lambda g: f"{_gestantes(g)} gestantes"),
            Objetivo("Acertar 3 preguntas del temario", lambda g: g.campana.correctas >= 3,
                     lambda g: f"{g.campana.correctas} acertadas"),
        ),
        "Con 3 objetivos o más: ayuda de 20.000 € a la incorporación de jóvenes ganaderos.",
    ),
    Capitulo(
        "Terra e forraxe", 52,
        "Ya conoces el rebaño; ahora toca la tierra. El forraje comprado se come el margen y el silo no se "
        "llena solo. Además, en marzo llega la veterinaria oficial: la calificación sanitaria es el "
        "pasaporte de la granja.",
        (
            Objetivo("Ensilar 40 t de forraje propio en el año", lambda g: g.campana.ensilado_kg >= 40_000,
                     lambda g: f"{g.campana.ensilado_kg / 1000:.0f} t ensiladas"),
            Objetivo("Media de células por debajo de 300.000", lambda g: 0 < _media_rcs(g) < 300,
                     lambda g: f"media {_media_rcs(g):.0f} mil/ml"),
            Objetivo("Superar el saneamiento sin positivos", lambda g: g.campana.positivos == 0
                     and g.sanidad.calificacion == "indemne", lambda g: g.sanidad.calificacion),
            Objetivo("Patrimonio de 160.000 € o más", lambda g: _patrimonio(g) >= 160_000,
                     lambda g: _euros(_patrimonio(g))),
        ),
    ),
    Capitulo(
        "Medrar con cabeza", 104,
        "La cooperativa busca socios que crezcan sin perder calidad. Más vacas significan más trabajo: "
        "piensa si te compensa contratar, invertir en máquinas o pedir un préstamo.",
        (
            Objetivo("Tener 28 animales o más", lambda g: len(g.rebano) >= 28,
                     lambda g: f"{len(g.rebano)} animales"),
            Objetivo("Hacer al menos una inversión (robot, carro mezclador o placas)",
                     lambda g: bool(g.inversiones), lambda g: f"{len(g.inversiones)} inversiones"),
            Objetivo("Ninguna multa grave en el capítulo", lambda g: g.campana.multas_graves == 0,
                     lambda g: f"{g.campana.multas_graves} multas graves"),
            Objetivo("Patrimonio de 205.000 € o más", lambda g: _patrimonio(g) >= 205_000,
                     lambda g: _euros(_patrimonio(g))),
        ),
    ),
    Capitulo(
        "O relevo", 156,
        "Tres años después, la explotación es tuya de verdad. Demuestra que es viable para la próxima "
        "generación: buen patrimonio, leche de calidad y un trabajo que se pueda sostener.",
        (
            Objetivo("Patrimonio de 255.000 € o más", lambda g: _patrimonio(g) >= 255_000,
                     lambda g: _euros(_patrimonio(g))),
            Objetivo("Prima de calidad media positiva en el último año", lambda g: _prima_media(g) > 0,
                     lambda g: f"{_prima_media(g) * 100:+.2f} céntimos/l".replace(".", ",")),
            Objetivo("Menos de 6 semanas con exceso de trabajo en el capítulo",
                     lambda g: g.campana.semanas_sobrecarga < 6,
                     lambda g: f"{g.campana.semanas_sobrecarga} semanas"),
            Objetivo("Acertar 15 preguntas del temario en total", lambda g: g.campana.correctas >= 15,
                     lambda g: f"{g.campana.correctas} acertadas"),
        ),
    ),
)


def capitulo_actual(g: Granja) -> Capitulo | None:
    c = g.campana
    return None if c.terminada or c.capitulo >= len(CAPITULOS) else CAPITULOS[c.capitulo]


def estrellas_por_objetivos(n: int) -> int:
    return {4: 3, 3: 2, 2: 1, 1: 1}.get(n, 0)


def cerrar_capitulo(g: Granja) -> tuple[list[str], float]:
    """Evalúa el capítulo que termina esta semana. Devuelve avisos e ingreso de la recompensa."""
    cap = capitulo_actual(g)
    if cap is None or g.semana + 1 < cap.semana_fin:
        return [], 0.0
    hechos = [bool(o.cumple(g)) for o in cap.objetivos]
    cumplidos = sum(hechos)
    estrellas = estrellas_por_objetivos(cumplidos)
    c = g.campana
    c.estrellas.append(estrellas)
    c.resultados.append(hechos)
    avisos = [f"Fin del capítulo «{cap.titulo}»: {cumplidos}/4 objetivos, "
              f"{'★' * estrellas}{'☆' * (3 - estrellas)}."]
    ingreso = 0.0
    if c.capitulo == 0:
        if cumplidos >= 3:
            ingreso = 20_000.0
            avisos.append("La Xunta aprueba la ayuda a la incorporación de jóvenes ganaderos: 20.000 €.")
        else:
            avisos.append("No se cumplió el plan del primer invierno: la ayuda a la incorporación se deniega.")
    c.capitulo += 1
    c.ensilado_kg = 0.0
    c.multas_graves = c.semanas_sin_recogida = c.positivos = c.semanas_sobrecarga = 0
    if c.capitulo >= len(CAPITULOS):
        c.terminada = True
        total = sum(c.estrellas)
        avisos.append(f"Campaña terminada: {total} de 12 estrellas. {veredicto(total)}")
    else:
        avisos.append(f"Empieza el capítulo «{CAPITULOS[c.capitulo].titulo}».")
    return avisos, ingreso


def veredicto(estrellas: int) -> str:
    if estrellas >= 11:
        return "Explotación modelo: la cooperativa te propone para su consejo rector."
    if estrellas >= 8:
        return "Una granja sólida y con futuro. El relevo está asegurado."
    if estrellas >= 5:
        return "Sigues en pie, que no es poco. Hay margen de mejora."
    return "Ha sido duro. La granja sobrevive, pero el relevo está en el aire."


# -------------------------------------------------------------- preguntas
_BANCO: dict[str, dict] | None = None


def banco() -> dict[str, dict]:
    global _BANCO
    if _BANCO is None:
        texto = resources.files("gandeiro.datos").joinpath("preguntas_saga03.json").read_text(encoding="utf-8")
        _BANCO = {p["id"]: p for p in json.loads(texto)["preguntas"]}
    return _BANCO


TEMA_DE_EVENTO = {"parto": "parto", "ternera": "parto", "celo": "reproduccion", "gestacion": "reproduccion",
                  "condicion": "reproduccion", "mastitis": "calidad", "veterinaria": "saneamiento",
                  "campo": "campo", "clima": "campo", "compra": "empresa", "falta_recurso": "campo"}


def elegir_pregunta(g: Granja, eventos) -> str | None:
    """Tras algunos sucesos, la campaña plantea una pregunta del temario relacionada."""
    c = g.campana
    if c.terminada or c.pregunta_pendiente or g.semana - c.ultima_pregunta < 3:
        return None
    temas = [TEMA_DE_EVENTO[e.tipo] for e in eventos if e.tipo in TEMA_DE_EVENTO]
    if any("saneamiento" in e.mensaje.lower() for e in eventos):
        temas.insert(0, "saneamiento")
    if any("brote" in e.mensaje.lower() for e in eventos):
        temas.insert(0, "bioseguridad")
    if any(e.tipo == "general" and "industria" in e.mensaje for e in eventos):
        temas.insert(0, "calidad")
    if not temas or g.rng.random() > 0.45:
        return None
    for tema in dict.fromkeys(temas):
        libres = [i for i, p in banco().items() if p["tema"] == tema and i not in c.preguntas_hechas]
        if libres:
            return g.rng.choice(sorted(libres))
    return None


def opciones_barajadas(g: Granja, pid: str) -> list[tuple[int, str]]:
    """Orden de las opciones estable para una partida (la respuesta no siempre es la primera)."""
    p = banco()[pid]
    orden = list(range(len(p["opciones"])))
    semilla = sum(ord(ch) for ch in pid)
    orden.sort(key=lambda i: (i * 2654435761 + semilla) % 97)
    return [(i, p["opciones"][i]) for i in orden]


def responder(g: Granja, opcion: int) -> tuple[bool, str]:
    c = g.campana
    pid = c.pregunta_pendiente
    if pid is None:
        return False, ""
    p = banco()[pid]
    correcta = opcion == p["correcta"]
    c.respondidas += 1
    c.preguntas_hechas.append(pid)
    c.pregunta_pendiente = None
    c.ultima_pregunta = g.semana
    if correcta:
        c.correctas += 1
    return correcta, p["explicacion"]
