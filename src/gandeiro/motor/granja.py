"""Explotación y bucle semanal de simulación (MP1274, MP1275, MP1279)."""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from importlib import resources

from gandeiro.motor import biologia as bio
from gandeiro.motor import campana, campo, clima, economia, sanidad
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
    patrimonio: float = 0.0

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
    racion_secas_controlada: bool = False
    crias_pendientes: list[bio.Cria] = field(default_factory=list)
    # fase 3: tiempo de la semana en curso, manejo del pasto y mercado
    tiempo: str = "nubes"
    pastoreo: bool = True
    compra_automatica: bool = True
    precios: dict[str, float] = field(default_factory=lambda: dict(campo.PRECIO_BASE))
    ultimo_consumo: dict[str, float] = field(default_factory=dict)
    # fase 4: sanidad, higiene del ordeño y calidad de la leche
    rutina_completa: bool = False
    plan_vacunal: bool = False
    bioseguridad: list[str] = field(default_factory=list)
    sanidad: sanidad.EstadoSanitario = field(default_factory=sanidad.EstadoSanitario)
    calidad: list[sanidad.Calidad] = field(default_factory=list)
    # fase 5: economía, trabajo y campaña
    modo: str = "libre"                     # libre | campana
    inversiones: list[str] = field(default_factory=list)
    prestamos: list[economia.Prestamo] = field(default_factory=list)
    persoal: list[str] = field(default_factory=list)
    horas_extra: float = 0.0                # trabajo de campo de la semana en curso
    campana: campana.EstadoCampana = field(default_factory=campana.EstadoCampana)
    game_over: str = ""
    _pendientes_gasto: float = 0.0
    _pendientes_eventos: list[EventoSimulacion] = field(default_factory=list)

    # ---- construcción ----------------------------------------------------
    @classmethod
    def nueva_partida(cls, semilla: int = 2026, n_vacas: int = 20, modo: str = "libre") -> "Granja":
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
            v.cc = round(rng.uniform(2.75, 3.5) * 4) / 4
            v.dias_ciclo = rng.randint(0, 20)
            rebano.append(v)
        granja = cls(params=params, rebano=rebano, rng=rng,
                     precio_leche=params["precio_leche_eur_litro"])
        for v in rebano:   # celos de la primera semana
            bio.avanzar_ciclo(v, params, rng)
        granja.tiempo = clima.sortear_tiempo(granja.fecha, rng)
        campo.actualizar_precios(granja)
        for v in rebano:
            v.rcs = sanidad.rcs_base(v) + rng.uniform(0, 80)
        for v in rng.sample([v for v in rebano if v.en_lactacion], 2):   # dos mastitis ocultas heredadas
            v.subclinica, v.rcs = True, rng.uniform(700, 1300)
        granja.sanidad.proxima_campana = sanidad.primera_campana(granja)
        granja.modo = modo
        return granja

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

    def capacidad_corrales(self) -> int:
        return int(sum(i.capacidad for i in self.instalaciones if i.tipo == "corral"))

    def plazas_libres(self) -> int:
        return self.capacidad_corrales() - len(self.rebano)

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
            self.inventario.capacidades["pienso"] += 4_000.0
            self.inventario.capacidades["heno"] += 10_000.0
            self.inventario.capacidades["silo"] = self.inventario.capacidad("silo") + 40_000.0
        elif tipo == "bebedero":
            self.inventario.capacidades["agua"] += instalacion.capacidad
        return f"Construido {instalacion.nombre} en {parcela.nombre}."

    def comprar_recurso(self, recurso: str, cantidad: float, precio_unidad: float | None = None) -> str:
        if recurso not in self.inventario.cantidades or cantidad <= 0:
            return "Recurso o cantidad no válidos."
        if recurso == "silo":
            return "El silo no se compra: se llena ensilando hierba o maíz de tus parcelas."
        if precio_unidad is None:   # precio de mercado de esta semana
            precio_unidad = self.precios.get(recurso, campo.PRECIO_BASE.get(recurso, 0.35))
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
        """Solo se insemina a una vaca apta que está en celo y se ha detectado."""
        v = self.buscar(crotal)
        return v.puede_inseminarse(self.params["periodo_espera_voluntario_dias"]) and v.celo_detectado()

    def inseminar(self, crotal: str) -> str:
        v = self.buscar(crotal)
        if not self.puede_inseminar(crotal):
            if v.puede_inseminarse(self.params["periodo_espera_voluntario_dias"]):
                return f"{v.nombre} no está en celo: espera a detectarlo."
            return f"{v.nombre} no está lista para inseminar."
        v.inseminar()
        self._pendientes_gasto += self.params["coste_ia"]
        return f"{v.nombre} inseminada."

    def secar(self, crotal: str) -> str:
        v = self.buscar(crotal)
        if not v.en_lactacion:
            return f"{v.nombre} ya está seca."
        v.secar()
        return f"{v.nombre} pasa al lote de secas." + sanidad.tratamiento_secado(self, v)

    def llamar_veterinario(self, crotal: str) -> str:
        v = self.buscar(crotal)
        self._pendientes_gasto += self.params["coste_veterinario"]
        if v.salud is Salud.MASTITIS:
            v.salud = Salud.EN_TRATAMIENTO
            v.dias_supresion = self.params["supresion_antibiotico_dias"]
            return f"Veterinaria trata a {v.nombre}: leche retirada {v.dias_supresion} días."
        if v.cronica:
            return f"{v.nombre} ya se trató sin éxito: un nuevo tratamiento no servirá. Sécala o véndela."
        if v.subclinica and v.rcs_conocida is not None and v.salud is Salud.SANA:
            return sanidad.tratar_subclinica(self, v)
        if v.subclinica:
            return f"Revisión de {v.nombre}: no se ve nada. Un control lechero diría si tiene células altas."
        if (v.rcs_conocida or 0) >= sanidad.LIMITE_RCS:
            v.rcs_conocida = None
            return (f"Revisión de {v.nombre}: no hay infección; la ubre se recupera de una mastitis anterior "
                    "y las células bajarán solas.")
        return f"Revisión de {v.nombre}: sin hallazgos."

    def cambiar_racion(self) -> str:
        self.racion_alta = not self.racion_alta
        return "Ración de alta producción" if self.racion_alta else "Ración estándar"

    def cambiar_racion_secas(self, _ref: str | None = None) -> str:
        self.racion_secas_controlada = not self.racion_secas_controlada
        if self.racion_secas_controlada:
            return "Secas con ración controlada: no engordarán antes del parto."
        return "Secas con ración libre: cuidado, engordan."

    # ---- campo ------------------------------------------------------------
    def ensilar(self, parcela_id: str) -> str:
        return campo.ensilar(self, parcela_id)

    def sembrar_maiz(self, parcela_id: str) -> str:
        return campo.sembrar_maiz(self, parcela_id)

    def cambiar_pastoreo(self, _ref: str | None = None) -> str:
        self.pastoreo = not self.pastoreo
        return "Las vacas salen a pastar cuando el tiempo lo permite." if self.pastoreo \
            else "Las vacas se quedan en la nave: todo el forraje sale del silo y del heno."

    def cambiar_compra_automatica(self, _ref: str | None = None) -> str:
        self.compra_automatica = not self.compra_automatica
        return ("Compra automática activada: si falta comida se compra con un 20 % de recargo."
                if self.compra_automatica else "Compra automática desactivada: si falta comida, el rebaño lo notará.")

    # ---- sanidad -----------------------------------------------------------
    def control_lechero(self, _ref: str | None = None) -> str:
        return sanidad.control_lechero(self)

    def cambiar_rutina(self, _ref: str | None = None) -> str:
        self.rutina_completa = not self.rutina_completa
        return ("Rutina de ordeño completa: predipping, secado con papel y postdipping. Menos mastitis y bacterias."
                if self.rutina_completa else "Rutina de ordeño básica: más barata, pero más riesgo de mastitis.")

    def cambiar_plan_vacunal(self, _ref: str | None = None) -> str:
        self.plan_vacunal = not self.plan_vacunal
        return ("Plan vacunal IBR/BVD activado (12 € por animal y año)."
                if self.plan_vacunal else "Plan vacunal desactivado.")

    def comprar_bioseguridad(self, clave: str) -> str:
        nombre, coste, _ = sanidad.BIOSEGURIDAD[clave]
        if clave in self.bioseguridad:
            return f"Ya tienes {nombre.lower()}."
        if self.dinero < coste:
            return f"No hay dinero para {nombre.lower()} ({coste:.0f} €)."
        self.dinero -= coste
        self.bioseguridad.append(clave)
        return f"Instalado: {nombre} ({coste:.0f} €)."

    def vender_vaca(self, crotal: str) -> str:
        v = self.buscar(crotal)
        precio = sanidad.precio_venta(self, v)
        self.rebano.remove(v)
        self.dinero += precio
        destino = "a matadero" if sanidad.inmovilizada(self) or v.partos >= 4 or v.subclinica else "para vida"
        return f"Vendida {v.nombre} {destino} por {precio:.0f} €."

    # ---- economía ----------------------------------------------------------
    def comprar_inversion(self, clave: str) -> str:
        return economia.comprar_inversion(self, clave)

    def pedir_prestamo(self, oferta: str) -> str:
        capital, anos = economia.OFERTAS_PRESTAMO[int(oferta)]
        return economia.pedir_prestamo(self, capital, anos)

    def amortizar_prestamo(self, indice: str) -> str:
        return economia.amortizar(self, int(indice))

    def contratar(self, tipo: str) -> str:
        return economia.contratar(self, tipo)

    def despedir(self, tipo: str) -> str:
        return economia.despedir(self, tipo)

    def responder_pregunta(self, opcion: int) -> tuple[bool, str]:
        return campana.responder(self, opcion)

    # ---- crías -----------------------------------------------------------
    def _cria(self, cria_id: str) -> bio.Cria | None:
        return next((c for c in self.crias_pendientes if c.id == cria_id), None)

    def criar_ternera(self, cria_id: str) -> str:
        cria = self._cria(cria_id)
        if cria is None:
            return "Esa ternera ya no está pendiente."
        if self.plazas_libres() <= 0:
            return "No hay plazas libres en los corrales: construye otro corral o vende la ternera."
        usados_n = {v.nombre for v in self.rebano}
        usados_c = {v.crotal for v in self.rebano}
        edad = 7 * (self.semana - cria.semana) + 3
        nueva = bio.nueva_novilla(cria, bio.nombre_libre(usados_n, self.rng),
                                  bio.crotal_libre(usados_c, self.rng), self.rng, edad)
        self.rebano.append(nueva)
        self.crias_pendientes.remove(cria)
        return f"La ternera de {cria.madre} se queda en la recría: se llamará {nueva.nombre}."

    def vender_ternera(self, cria_id: str) -> str:
        cria = self._cria(cria_id)
        if cria is None:
            return "Esa ternera ya no está pendiente."
        self.crias_pendientes.remove(cria)
        precio = self.params.get("precio_ternera", 140.0)
        if sanidad.inmovilizada(self):
            precio = 60.0
        self.dinero += precio
        return f"Vendida la ternera de {cria.madre} por {precio:.0f} €."

    # ---- simulación ------------------------------------------------------
    def _fase_ordenanza_y_produccion(self, p: dict, eventos: list[EventoSimulacion]) -> tuple[float, float]:
        gastos = self._pendientes_gasto
        litros_vendidos = 0.0
        necesidades = {"pienso": 0.0, "heno": 0.0, "agua": float(len(self.rebano) * 25 * 7)}
        # traída de agua: los bebederos se rellenan solos durante la semana; el límite es
        # su capacidad (renovación semanal). Más vacas de las que cubren -> falta agua.
        capacidad_agua = self.inventario.capacidad("agua")
        disponible = capacidad_agua * p.get("agua_renovacion_semanal", 1.5)
        bebida = min(necesidades["agua"], disponible)
        gastos += bebida / 1000 * p.get("coste_agua_m3", 0.6)
        self.inventario.cantidades["agua"] = max(0.0, disponible - bebida)
        self.inventario.cantidades["agua"] = min(capacidad_agua, self.inventario.cantidades["agua"])
        necesidades["agua"] = max(0.0, necesidades["agua"] - bebida)
        # ---- alimentación en kg: pasto -> silo -> heno, y pienso aparte
        nec = campo.necesidades_semana(self)
        pasto = 0.0
        if self.pastoreo and clima.se_puede_pastar(self.fecha, self.tiempo):
            pasto = campo.pastar(self, nec.forraje_pastable)
        resto = nec.forraje - pasto
        silo_antes = self.inventario.cantidad("silo")
        falta_forraje = self.inventario.consumir("silo", resto)
        de_silo = silo_antes - self.inventario.cantidad("silo")
        falta_forraje = self.inventario.consumir("heno", falta_forraje)
        de_heno = resto - de_silo - falta_forraje
        falta_pienso = self.inventario.consumir("pienso", nec.pienso)
        faltas = {"pienso": falta_pienso, "heno": falta_forraje, "agua": necesidades["agua"]}
        compras = []
        if self.compra_automatica:
            recargo = p.get("recargo_compra_urgente", 1.2)
            for recurso in ("heno", "pienso"):
                if faltas[recurso] > 0:
                    coste = faltas[recurso] * self.precios[recurso] * recargo
                    if self.dinero - gastos >= coste:
                        gastos += coste
                        compras.append((recurso, faltas[recurso], coste))
                        faltas[recurso] = 0.0
        if compras:
            texto = " y ".join(f"{kg / 1000:.1f} t de {r}" for r, kg, _ in compras)
            total = sum(c for *_, c in compras)
            eventos.append(EventoSimulacion(
                tipo="compra", categoria="financiero", impacto_economico=-total,
                mensaje=f"Compra urgente de {texto} con recargo ({total:.0f} €).",
                metadata={"compras": [[r, kg] for r, kg, _ in compras]}))
        self.ultimo_consumo = {"pasto": pasto, "silo": de_silo, "heno": de_heno,
                               "pienso": nec.pienso - falta_pienso,
                               "compra": sum(kg for _, kg, _ in compras)}

        penalizacion = clima.factor_leche(self.tiempo) * economia.factor_leche(self)
        falta_comida = False
        nombres = {"pienso": "pienso", "heno": "forraje", "agua": "agua"}
        for recurso, falta in faltas.items():
            if falta > 0:
                penalizacion *= {"pienso": 0.75, "heno": 0.85, "agua": 0.65}[recurso]
                if recurso in ("pienso", "heno"):
                    falta_comida = True
                eventos.append(EventoSimulacion(
                    tipo="falta_recurso", categoria="produccion", impacto_economico=0.0,
                    mensaje=f"Falta {nombres[recurso]}: la producción se verá afectada esta semana.",
                    metadata={"recurso": recurso, "cantidad": falta}))

        for _ in range(7):
            for v in self.rebano:
                litros = v.leche_diaria(p["produccion_305d_kg"], self.racion_alta) * penalizacion
                if v.leche_vendible():
                    litros_vendidos += litros
                # cama, minerales, luz, gasóleo...: la comida ya se pagó al comprarla
                otros = p.get("otros_costes_dia", {"lactacion": 1.4, "seca": 0.8, "novilla": 0.6})
                if v.en_lactacion:
                    gastos += otros["lactacion"]
                elif v.partos == 0:
                    gastos += otros["novilla"]
                else:
                    gastos += otros["seca"]
                v.avanzar_dias(1)

        for v in self.rebano:
            bio.aplicar_cc(v, bio.variacion_cc(v, self.racion_alta, self.racion_secas_controlada, falta_comida))
        self._pendientes_gasto = 0.0
        return gastos, litros_vendidos

    def _fase_reproduccion(self, p: dict, eventos: list[EventoSimulacion]) -> float:
        ingresos = 0.0
        for v in self.rebano:
            if v.estado is EstadoReproductivo.INSEMINADA and v.dias_desde_ia >= p["ciclo_estral_dias"]:
                if self.rng.random() < p["fertilidad_ia"] * bio.factor_fertilidad(v.cc):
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
                    v.dias_ciclo = p["ciclo_estral_dias"] - 7   # vuelve a salir en celo a los ~21 días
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
                cc_parto = v.cc
                v.parir()
                v.dias_ciclo = self.rng.randint(0, 20)
                distocico = self.rng.random() < bio.riesgo_distocia(cc_parto, p)
                hembra = self.rng.random() < 0.5
                if distocico:
                    gastos_vet = p["coste_veterinario"]
                    ingresos -= gastos_vet
                    causa = " Llegó demasiado gorda al parto." if cc_parto >= bio.CC_GORDA else ""
                    eventos.append(EventoSimulacion(
                        tipo="parto", categoria="reproduccion", vaca=v.nombre,
                        mensaje=f"Parto distócico de {v.nombre}: hubo que llamar a la veterinaria.{causa}",
                        impacto_economico=-gastos_vet, metadata={"cc": cc_parto}))
                if hembra:
                    cria = bio.Cria(f"{v.crotal}-{self.semana + 1}", v.nombre, v.crotal, v.raza, self.semana + 1)
                    self.crias_pendientes.append(cria)
                    eventos.append(EventoSimulacion(
                        tipo="ternera", categoria="reproduccion", vaca=v.nombre,
                        mensaje=f"¡{v.nombre} ha parido una ternera! Decide si criarla o venderla.",
                        metadata={"cria": cria.id}))
                else:
                    ingresos += p["precio_ternero"]
                    eventos.append(EventoSimulacion(
                        tipo="parto", categoria="reproduccion", vaca=v.nombre,
                        mensaje=f"¡{v.nombre} ha parido un ternero! Vendido por {p['precio_ternero']:.0f} €.",
                        impacto_economico=p["precio_ternero"]))
        return ingresos

    def _fase_salud(self, p: dict, eventos: list[EventoSimulacion]) -> None:
        for v in self.rebano:
            riesgo = (p["riesgo_mastitis_semana"] * clima.factor_mastitis(self.tiempo)
                      * sanidad.factor_higiene(self) * economia.factor_cansancio_ubres(self))
            if v.en_lactacion and v.salud is Salud.SANA and self.rng.random() < riesgo:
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

    def _fase_crias_sin_decidir(self, p: dict, eventos: list[EventoSimulacion]) -> float:
        """Las terneras sin decisión al acabar la semana se venden solas."""
        ingresos = 0.0
        for cria in list(self.crias_pendientes):
            if cria.semana <= self.semana:
                self.crias_pendientes.remove(cria)
                ingresos += 60.0 if sanidad.inmovilizada(self) else p.get("precio_ternera", 140.0)
                eventos.append(EventoSimulacion(
                    tipo="ternera", categoria="reproduccion", vaca=cria.madre,
                    mensaje=f"Nadie decidió sobre la ternera de {cria.madre}: se ha vendido.",
                    impacto_economico=p.get("precio_ternera", 140.0)))
        return ingresos

    def _fase_celos_perdidos(self, eventos: list[EventoSimulacion]) -> None:
        for v in self.rebano:
            if v.celo_detectado():
                eventos.append(EventoSimulacion(
                    tipo="celo", categoria="reproduccion", vaca=v.nombre,
                    mensaje=f"Se pasó el celo de {v.nombre} sin inseminar: 21 días perdidos."))

    def _fase_celos(self, p: dict, eventos: list[EventoSimulacion]) -> None:
        """Celos de la semana que empieza: el jugador los verá en el próximo turno."""
        vigilancia = economia.factor_cansancio_celo(self)
        for v in self.rebano:
            resultado = bio.avanzar_ciclo(v, p, self.rng, vigilancia=vigilancia)
            if resultado == "visible":
                eventos.append(EventoSimulacion(
                    tipo="celo", categoria="reproduccion", vaca=v.nombre,
                    mensaje=f"Celo detectado en {v.nombre}: insemínala esta semana."))
            elif resultado == "anestro" and not self._avisado_hace_poco(v.nombre, "condicion", 6):
                eventos.append(EventoSimulacion(
                    tipo="condicion", categoria="reproduccion", vaca=v.nombre,
                    mensaje=f"{v.nombre} no sale en celo: está demasiado delgada (CC {v.cc_texto}).",
                    metadata={"cc": v.cc}))

    def _avisado_hace_poco(self, vaca: str | None, tipo: str, semanas: int) -> bool:
        return any(e.vaca == vaca and e.tipo == tipo
                   for r in self.historial[-semanas:] for e in r.eventos)

    def _fase_sanidad(self, p: dict, eventos: list[EventoSimulacion],
                      litros: float) -> tuple[float, float, float]:
        """Ubres, analítica del tanque, límites legales, brotes, saneamiento e inspecciones."""
        ing = gas = 0.0
        S = sanidad
        est = self.sanidad
        # costes de higiene y vacunas
        gas += 7 * 0.12 * sum(v.en_lactacion for v in self.rebano) if self.rutina_completa else 0.0
        gas += len(self.rebano) * 12.0 / 52 if self.plan_vacunal else 0.0
        for aviso in S.evolucionar_ubres(self):
            eventos.append(EventoSimulacion(tipo="mastitis", categoria="salud", mensaje=aviso))
        # brote activo
        if est.brote_semanas > 0:
            litros *= 0.88
            est.brote_semanas -= 1
        elif self.rng.random() < S.riesgo_brote(self):
            for aviso in S.iniciar_brote(self):
                eventos.append(EventoSimulacion(tipo="veterinaria", categoria="salud", mensaje=aviso,
                                                impacto_economico=-300.0))
            gas += 300.0
            litros *= 0.88
        # analítica del tanque y límites legales
        c = S.calidad_tanque(self)
        self.calidad = (self.calidad + [c])[-104:]
        if est.sin_recogida:
            eventos.append(EventoSimulacion(
                tipo="general", categoria="financiero", impacto_economico=-litros * self.precio_leche,
                mensaje="La industria no ha recogido la leche esta semana por incumplir los límites de calidad."))
            litros = 0.0
            est.sin_recogida = False
            est.semanas_fuera_limite = 0
        media_rcs, media_ufc = S.medias_movil(self)
        if len(self.calidad) >= 4 and (media_rcs > S.LIMITE_RCS or media_ufc > S.LIMITE_UFC):
            est.semanas_fuera_limite += 1
            que = "células somáticas" if media_rcs > S.LIMITE_RCS else "bacterias"
            if est.semanas_fuera_limite >= 4:
                est.sin_recogida = True
                eventos.append(EventoSimulacion(
                    tipo="general", categoria="financiero",
                    mensaje=f"Aviso final de la industria: la media de {que} sigue fuera del límite legal. "
                            "La semana que viene no recogerán la leche."))
            else:
                eventos.append(EventoSimulacion(
                    tipo="general", categoria="financiero",
                    mensaje=f"Aviso de la industria: la media de {que} supera el límite legal "
                            f"({est.semanas_fuera_limite}/4 semanas)."))
        else:
            est.semanas_fuera_limite = 0
        # campaña oficial de saneamiento
        if 0 < est.proxima_campana <= self.semana + 1:
            avisos, neto = S.campana_saneamiento(self)
            ing += max(0.0, neto)
            gas += max(0.0, -neto)
            for aviso in avisos:
                eventos.append(EventoSimulacion(tipo="veterinaria", categoria="salud", mensaje=aviso,
                                                impacto_economico=neto))
        # inspección por sorpresa
        if self.rng.random() < p.get("probabilidad_inspeccion_semana", 0.025):
            hambre = any(e.tipo == "falta_recurso" and e.metadata.get("recurso") in ("pienso", "heno")
                         for e in eventos)
            texto, multa = S.inspeccion(self, hambre)
            gas += multa
            eventos.append(EventoSimulacion(tipo="general", categoria="sistema", mensaje=texto,
                                            impacto_economico=-multa))
        return litros, ing, gas

    def _fase_economia(self, eventos: list[EventoSimulacion]) -> tuple[float, float]:
        """Personal, mantenimiento, banco, PAC y horas de trabajo."""
        ing = 0.0
        gas = economia.costes_fijos_semana(self)
        cuotas, avisos = economia.pagar_banco(self)
        gas += cuotas
        for aviso in avisos:
            eventos.append(EventoSimulacion(tipo="general", categoria="financiero", mensaje=aviso))
        if economia.toca_pac(self):
            importe, texto = economia.cobrar_pac(self)
            ing += importe
            eventos.append(EventoSimulacion(tipo="general", categoria="financiero", mensaje=texto,
                                            impacto_economico=importe))
        exceso = economia.sobrecarga(self)
        if exceso > 0:
            self.campana.semanas_sobrecarga += 1
            if not self._avisado_hace_poco(None, "trabajo", 4):
                h = economia.horas_necesarias(self)["total"]
                eventos.append(EventoSimulacion(
                    tipo="trabajo", categoria="sistema",
                    mensaje=f"Demasiado trabajo: {h:.0f} h de {economia.horas_disponibles(self):.0f} posibles. "
                            "Se escapan celos y aumentan las mastitis."))
        self.horas_extra = 0.0
        return ing, gas

    def _fase_campana(self, resumen: ResumenSemana) -> None:
        """Seguimiento de objetivos, cierre de capítulos, preguntas y bancarrota."""
        c = self.campana
        for e in resumen.eventos:
            if "no ha recogido" in e.mensaje:
                c.semanas_sin_recogida += 1
            if e.mensaje.startswith("Inspección") and "grave" in e.mensaje:
                c.multas_graves += 1
            if "positivo a tuberculosis" in e.mensaje:
                c.positivos += 1
        if self.modo == "campana":
            avisos, ingreso = campana.cerrar_capitulo(self)
            if ingreso:
                self.dinero += ingreso
                resumen.ingresos += ingreso
            for aviso in avisos:
                resumen.eventos.append(EventoSimulacion(tipo="campana", categoria="sistema", mensaje=aviso,
                                                        impacto_economico=ingreso if "Xunta" in aviso else 0.0))
            pid = campana.elegir_pregunta(self, resumen.eventos)
            if pid:
                c.pregunta_pendiente = pid
        if economia.en_bancarrota(self) and not self.game_over:
            self.game_over = (f"Bancarrota: la caja llegó a {self.dinero:,.0f} € y el banco ha embargado "
                              "la explotación.").replace(",", ".")
            resumen.eventos.append(EventoSimulacion(tipo="general", categoria="financiero", mensaje=self.game_over))

    def avanzar_semana(self) -> ResumenSemana:
        p = self.params
        eventos = list(self._pendientes_eventos)
        ingresos = self._fase_crias_sin_decidir(p, eventos)
        self._fase_celos_perdidos(eventos)
        gastos, litros_vendidos = self._fase_ordenanza_y_produccion(p, eventos)
        ingresos += self._fase_reproduccion(p, eventos)
        self._fase_salud(p, eventos)
        self._fase_celos(p, eventos)

        for aviso in campo.crecer_campo(self, self.fecha, self.tiempo):
            eventos.append(EventoSimulacion(tipo="campo", categoria="produccion", mensaje=aviso))

        litros_vendidos, extra_ing, extra_gas = self._fase_sanidad(p, eventos, litros_vendidos)
        ingresos += extra_ing
        gastos += extra_gas
        extra_ing, extra_gas = self._fase_economia(eventos)
        ingresos += extra_ing
        gastos += extra_gas
        self.precio_leche = min(0.62, max(0.44, self.precio_leche + self.rng.uniform(-0.006, 0.006)))
        prima = self.calidad[-1].prima if self.calidad else 0.0
        ingresos += litros_vendidos * (self.precio_leche + prima)
        self.dinero += ingresos - gastos
        self.semana += 1
        # tiempo y precios de la semana que empieza
        self.tiempo = clima.sortear_tiempo(self.fecha, self.rng)
        campo.actualizar_precios(self)
        if self.tiempo == "calor":
            eventos.append(EventoSimulacion(tipo="clima", categoria="produccion",
                                            mensaje="Previsión: onda de calor. Bajará la leche y el maíz sufre."))
        elif self.tiempo == "xeada":
            eventos.append(EventoSimulacion(tipo="clima", categoria="produccion",
                                            mensaje="Previsión: xeadas. El prado no crece y no se puede pastar."))
        self._pendientes_eventos = []
        resumen = ResumenSemana(self.semana, litros_vendidos, ingresos, gastos, eventos,
                                sanidad.patrimonio(self)["total"])
        self.historial.append(resumen)
        self._fase_campana(resumen)
        return resumen
