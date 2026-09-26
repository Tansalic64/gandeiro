"""Explotación y bucle semanal de simulación (MP1274, MP1275, MP1279)."""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from importlib import resources

from gandeiro.motor.animal import EstadoReproductivo, Salud, Vaca
from gandeiro.motor.eventos import EventoSimulacion
from gandeiro.motor.infraestructura import (
    Instalacion,
    Inventario,
    Parcela,
    instalaciones_iniciales,
    inventario_inicial,
    parcelas_iniciales,
)

NOMBRES = ["Marela", "Bonita", "Moura", "Xoana", "Estrela", "Pinta", "Carballa",
           "Loura", "Tuxa", "Rosiña", "Garza", "Bela", "Neva", "Chousa", "Fermosa",
           "Airiña", "Lúa", "Rula", "Toxa", "Barcia"]


def cargar_parametros(nombre: str = "vacuno_leche.json") -> dict:
    """Lee los parámetros técnicos empaquetados en gandeiro/datos."""
    texto = resources.files("gandeiro.datos").joinpath(nombre).read_text(encoding="utf-8")
    return json.loads(texto)


@dataclass
class ResumenSemana:
    semana: int
    litros: float
    ingresos: float
    gastos: float
    eventos: list[EventoSimulacion] = field(default_factory=list)

    @property
    def balance(self) -> float:
        return self.ingresos - self.gastos


@dataclass
class Granja:
    params: dict
    rebano: list[Vaca]
    dinero: float = 30_000.0
    semana: int = 0
    fecha_inicio: date = date(2026, 10, 5)
    racion_alta: bool = False
    precio_leche: float = 0.53
    historial: list[ResumenSemana] = field(default_factory=list)
    rng: random.Random = field(default_factory=lambda: random.Random(2026))
    parcelas: list[Parcela] = field(default_factory=parcelas_iniciales)
    instalaciones: list[Instalacion] = field(default_factory=instalaciones_iniciales)
    inventario: Inventario = field(default_factory=inventario_inicial)
    _pendientes_gasto: float = 0.0
    _pendientes_eventos: list[EventoSimulacion] = field(default_factory=list)

    # ---- construcción ----------------------------------------------------
    @classmethod
    def nueva_partida(cls, semilla: int = 2026, n_vacas: int = 20) -> "Granja":
        rng = random.Random(semilla)
        params = cargar_parametros()
        rebano: list[Vaca] = []
        for i in range(n_vacas):
            crotal = f"ES0310{rng.randint(10_000_000, 99_999_999)}"
            raza = "Frisona" if i % 4 else "Rubia Galega"
            if i >= n_vacas - 3:
                v = Vaca(crotal, NOMBRES[i], raza, edad_dias=rng.randint(400, 600),
                         estado=EstadoReproductivo.NOVILLA)
            else:
                v = Vaca(crotal, NOMBRES[i], raza, edad_dias=rng.randint(900, 2500),
                         partos=rng.randint(1, 4))
                v.en_lactacion = rng.random() < 0.85
                v.dias_en_leche = rng.randint(5, 280) if v.en_lactacion else 0
                if v.dias_en_leche > 110 or not v.en_lactacion:
                    v.estado = EstadoReproductivo.GESTANTE
                    v.dias_gestacion = rng.randint(20, 200)
            rebano.append(v)
        return cls(params=params, rebano=rebano, rng=rng,
                   precio_leche=params["precio_leche_eur_litro"])

    # ---- consultas -------------------------------------------------------
    @property
    def fecha(self) -> date:
        return self.fecha_inicio + timedelta(weeks=self.semana)

    def buscar(self, crotal: str) -> Vaca:
        return next(v for v in self.rebano if v.crotal == crotal)

    def indicadores(self) -> dict:
        lact = [v for v in self.rebano if v.en_lactacion]
        litros_dia = sum(v.leche_diaria(self.params["produccion_305d_kg"], self.racion_alta)
                         for v in lact)
        return {
            "vacas": len(self.rebano),
            "en_ordeno": len(lact),
            "gestantes": sum(v.estado is EstadoReproductivo.GESTANTE for v in self.rebano),
            "enfermas": sum(v.salud is not Salud.SANA for v in self.rebano),
            "litros_dia": litros_dia,
            "media_vaca": litros_dia / len(lact) if lact else 0.0,
        }

    def comprar_parcela(self, parcela_id: str) -> str:
        parcela = next(p for p in self.parcelas if p.id == parcela_id)
        if parcela.comprada:
            return f"{parcela.nombre} ya forma parte de la granja."
        if self.dinero < parcela.precio:
            return f"No hay dinero suficiente para comprar {parcela.nombre}."
        self.dinero -= parcela.precio
        parcela.comprada = True
        return f"Comprada {parcela.nombre} por {parcela.precio:.0f} €."

    def construir(self, tipo: str, parcela_id: str) -> str:
        costes = {"corral": 8_000.0, "pasto": 4_000.0, "almacen": 6_000.0, "bebedero": 1_500.0}
        capacidades = {"corral": 20.0, "pasto": 20.0, "almacen": 2_000.0, "bebedero": 5_000.0}
        parcela = next(p for p in self.parcelas if p.id == parcela_id)
        if tipo not in costes:
            return "Tipo de instalación no válido."
        if not parcela.comprada:
            return f"Primero debes comprar {parcela.nombre}."
        if any(i.parcela_id == parcela_id and i.tipo == tipo for i in self.instalaciones):
            return f"Ya hay un {tipo} en {parcela.nombre}."
        if self.dinero < costes[tipo]:
            return f"No hay dinero suficiente para construir el {tipo}."
        self.dinero -= costes[tipo]
        instalacion = Instalacion(tipo, tipo.capitalize(), parcela_id, capacidades[tipo])
        self.instalaciones.append(instalacion)
        parcela.instalaciones.append(tipo)
        if tipo == "almacen":
            self.inventario.capacidades["pienso"] += instalacion.capacidad
            self.inventario.capacidades["heno"] += instalacion.capacidad
        elif tipo == "bebedero":
            self.inventario.capacidades["agua"] += instalacion.capacidad
        return f"Construido {instalacion.nombre} en {parcela.nombre}."

    def comprar_recurso(self, recurso: str, cantidad: float, precio_unidad: float = 0.35) -> str:
        if recurso not in self.inventario.cantidades or cantidad <= 0:
            return "Recurso o cantidad no válidos."
        coste = cantidad * precio_unidad
        if self.dinero < coste:
            return "No hay dinero suficiente para comprar ese recurso."
        sobrante = self.inventario.almacenar(recurso, cantidad)
        comprada = cantidad - sobrante
        self.dinero -= comprada * precio_unidad
        if sobrante:
            return f"Almacén lleno: solo se han comprado {comprada:.1f} unidades de {recurso}."
        return f"Compradas {comprada:.1f} unidades de {recurso}."

    # ---- decisiones del jugador -----------------------------------------
    def puede_inseminar(self, crotal: str) -> bool:
        v = self.buscar(crotal)
        return v.puede_inseminarse(self.params["periodo_espera_voluntario_dias"])

    def inseminar(self, crotal: str) -> str:
        v = self.buscar(crotal)
        if not self.puede_inseminar(crotal):
            return f"{v.nombre} no está lista para inseminar."
        v.inseminar()
        self._pendientes_gasto += self.params["coste_ia"]
        return f"{v.nombre} inseminada."

    def secar(self, crotal: str) -> str:
        v = self.buscar(crotal)
        if not v.en_lactacion:
            return f"{v.nombre} ya está seca."
        v.secar()
        return f"{v.nombre} pasa al lote de secas."

    def llamar_veterinario(self, crotal: str) -> str:
        v = self.buscar(crotal)
        self._pendientes_gasto += self.params["coste_veterinario"]
        if v.salud is Salud.MASTITIS:
            v.salud = Salud.EN_TRATAMIENTO
            v.dias_supresion = self.params["supresion_antibiotico_dias"]
            return f"Veterinaria trata a {v.nombre}: leche retirada {v.dias_supresion} días."
        return f"Revisión de {v.nombre}: sin hallazgos."

    def cambiar_racion(self) -> str:
        self.racion_alta = not self.racion_alta
        return "Ración de alta producción" if self.racion_alta else "Ración estándar"

    # ---- simulación ------------------------------------------------------
    def _fase_ordenanza_y_produccion(self, p: dict, eventos: list[EventoSimulacion]) -> tuple[float, float]:
        gastos = self._pendientes_gasto
        litros_vendidos = 0.0
        necesidades = {"pienso": 0.0, "heno": 0.0, "agua": float(len(self.rebano) * 25 * 7)}
        for v in self.rebano:
            necesidades["pienso"] += 7 * (1.0 if v.en_lactacion else 0.7 if v.partos else 0.6)
            necesidades["heno"] += 7 * (0.5 if v.en_lactacion else 1.0 if v.partos else 0.8)
        faltas = {recurso: self.inventario.consumir(recurso, cantidad)
                  for recurso, cantidad in necesidades.items()}
        penalizacion = 1.0
        for recurso, falta in faltas.items():
            if falta > 0:
                penalizacion *= {"pienso": 0.75, "heno": 0.85, "agua": 0.65}[recurso]
                eventos.append(
                    EventoSimulacion(
                        tipo="falta_recurso",
                        categoria="produccion",
                        mensaje=f"Falta {recurso}: la producción se verá afectada esta semana.",
                        impacto_economico=0.0,
                        metadata={"recurso": recurso, "cantidad": falta},
                    )
                )

        for _ in range(7):
            for v in self.rebano:
                litros = v.leche_diaria(p["produccion_305d_kg"], self.racion_alta) * penalizacion
                if v.leche_vendible():
                    litros_vendidos += litros
                if v.en_lactacion:
                    gastos += p["coste_racion_dia"]["lactacion"]
                    if self.racion_alta:
                        gastos += p["extra_racion_alta_dia"]
                elif v.estado is EstadoReproductivo.NOVILLA and v.partos == 0:
                    gastos += p["coste_racion_dia"]["novilla"]
                else:
                    gastos += p["coste_racion_dia"]["seca"]
                v.avanzar_dias(1)

        self._pendientes_gasto = 0.0
        return gastos, litros_vendidos

    def _fase_reproduccion(self, p: dict, eventos: list[EventoSimulacion]) -> float:
        ingresos = 0.0
        for v in self.rebano:
            if v.estado is EstadoReproductivo.INSEMINADA and v.dias_desde_ia >= p["ciclo_estral_dias"]:
                if self.rng.random() < p["fertilidad_ia"]:
                    v.estado, v.dias_gestacion = EstadoReproductivo.GESTANTE, v.dias_desde_ia
                    eventos.append(
                        EventoSimulacion(
                            tipo="gestacion",
                            categoria="reproduccion",
                            mensaje=f"{v.nombre}: diagnóstico de gestación positivo.",
                            vaca=v.nombre,
                            impacto_economico=0.0,
                        )
                    )
                else:
                    v.estado = EstadoReproductivo.VACIA if v.partos else EstadoReproductivo.NOVILLA
                    eventos.append(
                        EventoSimulacion(
                            tipo="celo",
                            categoria="reproduccion",
                            mensaje=f"{v.nombre} repite celo: la IA no ha funcionado.",
                            vaca=v.nombre,
                            impacto_economico=0.0,
                        )
                    )

            restante = p["gestacion_dias"] - v.dias_gestacion
            if v.estado is EstadoReproductivo.GESTANTE and v.en_lactacion and restante <= 45:
                v.secar()
                eventos.append(
                    EventoSimulacion(
                        tipo="secado",
                        categoria="reproduccion",
                        mensaje=f"{v.nombre} secada tarde: próxima lactación resentida.",
                        vaca=v.nombre,
                        impacto_economico=-10.0,
                    )
                )

            if v.estado is EstadoReproductivo.GESTANTE and v.dias_gestacion >= p["gestacion_dias"]:
                v.parir()
                ingresos += p["precio_ternero"]
                if self.rng.random() < 0.08:
                    eventos.append(
                        EventoSimulacion(
                            tipo="parto",
                            categoria="reproduccion",
                            mensaje=f"Parto distócico de {v.nombre}: hubo que llamar a la veterinaria.",
                            vaca=v.nombre,
                            impacto_economico=0.0,
                        )
                    )
                else:
                    eventos.append(
                        EventoSimulacion(
                            tipo="parto",
                            categoria="reproduccion",
                            mensaje=f"¡{v.nombre} ha parido! Ternero vendido.",
                            vaca=v.nombre,
                            impacto_economico=p["precio_ternero"],
                        )
                    )
        return ingresos

    def _fase_salud(self, p: dict, eventos: list[EventoSimulacion]) -> None:
        for v in self.rebano:
            if v.en_lactacion and v.salud is Salud.SANA and self.rng.random() < p["riesgo_mastitis_semana"]:
                v.salud = Salud.MASTITIS
                eventos.append(
                    EventoSimulacion(
                        tipo="mastitis",
                        categoria="salud",
                        mensaje=f"Mastitis en {v.nombre}: su leche no se puede vender.",
                        vaca=v.nombre,
                        impacto_economico=-25.0,
                    )
                )

    def avanzar_semana(self) -> ResumenSemana:
        p = self.params
        eventos = list(self._pendientes_eventos)
        gastos, litros_vendidos = self._fase_ordenanza_y_produccion(p, eventos)
        ingresos = self._fase_reproduccion(p, eventos)
        self._fase_salud(p, eventos)

        self.precio_leche = min(0.62, max(0.44, self.precio_leche + self.rng.uniform(-0.006, 0.006)))
        ingresos += litros_vendidos * self.precio_leche
        self.dinero += ingresos - gastos
        self.semana += 1
        self._pendientes_eventos = []
        resumen = ResumenSemana(self.semana, litros_vendidos, ingresos, gastos, eventos)
        self.historial.append(resumen)
        return resumen
