"""Guardar y cargar partidas en JSON (sin dependencias de la interfaz).

El formato incluye el estado del generador aleatorio, de modo que una partida
cargada continúa exactamente igual que si no se hubiera interrumpido.
"""

from __future__ import annotations

import json
import os
import random
import tempfile
from dataclasses import asdict, fields
from datetime import date, datetime
from pathlib import Path

from gandeiro import __version__
from gandeiro.motor.animal import EstadoReproductivo, Salud, Vaca
from gandeiro.motor.biologia import Cria
from gandeiro.motor.campana import EstadoCampana
from gandeiro.motor.economia import Prestamo
from gandeiro.motor.eventos import EventoSimulacion
from gandeiro.motor.granja import Granja, ResumenSemana, cargar_parametros
from gandeiro.motor.infraestructura import Instalacion, Inventario, Parcela
from gandeiro.motor.sanidad import Calidad, EstadoSanitario, primera_campana

FORMATO = 5   # 2: celo y crías · 3: campo y clima · 4: sanidad · 5: economía y campaña


class ErrorPartida(Exception):
    """El archivo no es una partida válida o es de un formato no soportado."""


# ------------------------------------------------------------------ a dict
def _vaca_a_dict(v: Vaca) -> dict:
    d = asdict(v)
    d["estado"] = v.estado.name
    d["salud"] = v.salud.name
    return d


def _evento_a_dict(e: EventoSimulacion) -> dict:
    return {"tipo": e.tipo, "categoria": e.categoria, "mensaje": e.mensaje, "vaca": e.vaca,
            "impacto_economico": e.impacto_economico, "metadata": dict(e.metadata)}


def granja_a_dict(g: Granja) -> dict:
    version, estado, gauss = g.rng.getstate()
    return {
        "formato": FORMATO,
        "version_juego": __version__,
        "guardada": datetime.now().isoformat(timespec="seconds"),
        "dinero": g.dinero,
        "semana": g.semana,
        "fecha_inicio": g.fecha_inicio.isoformat(),
        "racion_alta": g.racion_alta,
        "precio_leche": g.precio_leche,
        "params": g.params,
        "rebano": [_vaca_a_dict(v) for v in g.rebano],
        "historial": [
            {"semana": r.semana, "litros": r.litros, "ingresos": r.ingresos, "gastos": r.gastos,
             "eventos": [_evento_a_dict(e) for e in r.eventos], "patrimonio": r.patrimonio}
            for r in g.historial
        ],
        "parcelas": [asdict(p) for p in g.parcelas],
        "instalaciones": [asdict(i) for i in g.instalaciones],
        "inventario": asdict(g.inventario),
        "racion_secas_controlada": g.racion_secas_controlada,
        "crias_pendientes": [asdict(c) for c in g.crias_pendientes],
        "tiempo": g.tiempo,
        "pastoreo": g.pastoreo,
        "compra_automatica": g.compra_automatica,
        "precios": dict(g.precios),
        "rutina_completa": g.rutina_completa,
        "plan_vacunal": g.plan_vacunal,
        "bioseguridad": list(g.bioseguridad),
        "sanidad": asdict(g.sanidad),
        "calidad": [asdict(c) for c in g.calidad],
        "modo": g.modo,
        "inversiones": list(g.inversiones),
        "prestamos": [asdict(x) for x in g.prestamos],
        "persoal": list(g.persoal),
        "horas_extra": g.horas_extra,
        "campana": asdict(g.campana),
        "game_over": g.game_over,
        "pendientes_gasto": g._pendientes_gasto,
        "pendientes_eventos": [_evento_a_dict(e) for e in g._pendientes_eventos],
        "rng": {"version": version, "estado": list(estado), "gauss": gauss},
    }


# ---------------------------------------------------------------- de dict
def _solo_campos(cls, d: dict) -> dict:
    """Ignora claves desconocidas: permite abrir partidas de versiones más nuevas sin romper."""
    nombres = {f.name for f in fields(cls)}
    return {k: v for k, v in d.items() if k in nombres}


def _vaca_desde_dict(d: dict) -> Vaca:
    d = _solo_campos(Vaca, d)
    d["estado"] = EstadoReproductivo[d.get("estado", "VACIA")]
    d["salud"] = Salud[d.get("salud", "SANA")]
    return Vaca(**d)


def _evento_desde_dict(d: dict) -> EventoSimulacion:
    return EventoSimulacion(**_solo_campos(EventoSimulacion, d))


def granja_desde_dict(d: dict) -> Granja:
    if not isinstance(d, dict) or "rebano" not in d:
        raise ErrorPartida("El archivo no contiene una partida de Gandeiro.")
    if d.get("formato", 0) > FORMATO:
        raise ErrorPartida("La partida se guardó con una versión más nueva del juego.")
    try:
        rng = random.Random()
        r = d["rng"]
        rng.setstate((r["version"], tuple(r["estado"]), r["gauss"]))
        # parámetros nuevos de versiones posteriores con su valor por defecto
        params = {**cargar_parametros(), **d["params"]}
        g = Granja(
            params=params,
            rebano=[_vaca_desde_dict(v) for v in d["rebano"]],
            dinero=d["dinero"],
            semana=d["semana"],
            fecha_inicio=date.fromisoformat(d["fecha_inicio"]),
            racion_alta=d["racion_alta"],
            precio_leche=d["precio_leche"],
            historial=[ResumenSemana(h["semana"], h["litros"], h["ingresos"], h["gastos"],
                                     [_evento_desde_dict(e) for e in h["eventos"]], h.get("patrimonio", 0.0))
                       for h in d["historial"]],
            rng=rng,
            parcelas=[Parcela(**_solo_campos(Parcela, p)) for p in d["parcelas"]],
            instalaciones=[Instalacion(**_solo_campos(Instalacion, i)) for i in d["instalaciones"]],
            inventario=Inventario(**_solo_campos(Inventario, d["inventario"])),
            racion_secas_controlada=d.get("racion_secas_controlada", False),
            crias_pendientes=[Cria(**_solo_campos(Cria, c)) for c in d.get("crias_pendientes", [])],
            tiempo=d.get("tiempo", "nubes"),
            pastoreo=d.get("pastoreo", True),
            compra_automatica=d.get("compra_automatica", True),
            rutina_completa=d.get("rutina_completa", False),
            plan_vacunal=d.get("plan_vacunal", False),
            bioseguridad=list(d.get("bioseguridad", [])),
            sanidad=EstadoSanitario(**_solo_campos(EstadoSanitario, d.get("sanidad", {}))),
            calidad=[Calidad(**_solo_campos(Calidad, c)) for c in d.get("calidad", [])],
            modo=d.get("modo", "libre"),
            inversiones=list(d.get("inversiones", [])),
            prestamos=[Prestamo(**_solo_campos(Prestamo, x)) for x in d.get("prestamos", [])],
            persoal=list(d.get("persoal", [])),
            horas_extra=d.get("horas_extra", 0.0),
            campana=EstadoCampana(**_solo_campos(EstadoCampana, d.get("campana", {}))),
            game_over=d.get("game_over", ""),
        )
        if g.sanidad.proxima_campana < 0:   # partidas anteriores a la fase 4
            g.sanidad.proxima_campana = primera_campana(g)
        g.precios.update(d.get("precios", {}))
        # partidas anteriores a la fase 3: no tenían silo
        g.inventario.cantidades.setdefault("silo", 0.0)
        g.inventario.capacidades.setdefault("silo", 60_000.0)
        g._pendientes_gasto = d.get("pendientes_gasto", 0.0)
        g._pendientes_eventos = [_evento_desde_dict(e) for e in d.get("pendientes_eventos", [])]
    except (KeyError, TypeError, ValueError) as exc:
        raise ErrorPartida(f"Partida dañada o incompleta ({exc}).") from exc
    return g


# ------------------------------------------------------------- archivos
def guardar(g: Granja, ruta: Path) -> Path:
    """Escritura atómica: si el juego se cierra a mitad, la partida anterior no se pierde."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    datos = json.dumps(granja_a_dict(g), ensure_ascii=False, indent=1)
    fd, tmp = tempfile.mkstemp(dir=ruta.parent, prefix=".guardando-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(datos)
        os.replace(tmp, ruta)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return ruta


def cargar(ruta: Path) -> Granja:
    try:
        texto = Path(ruta).read_text(encoding="utf-8")
        return granja_desde_dict(json.loads(texto))
    except json.JSONDecodeError as exc:
        raise ErrorPartida("El archivo de partida no es JSON válido.") from exc


def resumen(ruta: Path) -> dict | None:
    """Datos para mostrar una ranura sin reconstruir toda la granja."""
    try:
        d = json.loads(Path(ruta).read_text(encoding="utf-8"))
        return {"semana": d["semana"], "dinero": d["dinero"], "vacas": len(d["rebano"]),
                "guardada": d.get("guardada", ""), "fecha_inicio": d["fecha_inicio"],
                "modo": d.get("modo", "libre")}
    except (OSError, ValueError, KeyError, TypeError):
        return None
