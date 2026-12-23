# SPDX-License-Identifier: MIT
"""DL-18 (§22.8 y §22.9): plantilla común de ejercicio con gráfica, generador sembrado y
corrector por eventos (en español, D12).

Toda gráfica esperada se genera a partir de los motores de dominio (nunca escrita a mano,
criterio §22.11 #8). La corrección de gráficas dibujadas compara eventos ``(instante, señal,
valor)`` con tolerancia temporal configurable (``Decimal``), no píxeles.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.digital.boolean.truth import TruthTable
from academic_core.domain.digital.cmos import FAMILIAS_LOGICAS, margenes_ruido, potencia_cmos
from academic_core.domain.digital.msi_diseno import sintetizar_con_mux
from academic_core.domain.digital.temporizacion_avanzada import analizar_camino_sincrono
from academic_core.errors import ValidationError

TEMAS_VALIDOS = (1, 2, 3, 4)


@dataclass(frozen=True)
class EventoGrafica:
    """Un evento discreto de una gráfica o cronograma (instante exacto Decimal)."""

    instante: Decimal
    senal: str
    valor: str


@dataclass(frozen=True)
class EjercicioConGrafica:
    """Plantilla común §22.8 para ejercicios con gráfica esperada."""

    tema: int
    competencias: tuple[str, ...]
    semilla: int
    enunciado: str
    datos: tuple[tuple[str, str], ...]
    entregable: str
    solucion_pasos: tuple[str, ...]
    grafica_esperada: tuple[EventoGrafica, ...]
    verificacion: str


@dataclass(frozen=True)
class ResultadoCorreccionGrafica:
    correcto: bool
    coincidencias: int
    total_esperados: int
    faltantes: tuple[EventoGrafica, ...]
    sobrantes: tuple[EventoGrafica, ...]
    discrepancias: tuple[str, ...]


def corregir_grafica_por_eventos(
    esperada: Sequence[EventoGrafica],
    alumno: Sequence[EventoGrafica],
    *,
    tolerancia_tiempo: Decimal | str = Decimal("0"),
) -> ResultadoCorreccionGrafica:
    """Corrige una gráfica del alumno por comparación de eventos con tolerancia configurable."""
    tol = Decimal(str(tolerancia_tiempo))
    if tol < 0:
        raise ValidationError("INVALID_GRADER: tolerancia_tiempo no puede ser negativa")

    esp = sorted(esperada, key=lambda e: (e.senal, e.instante, e.valor))
    alu = list(sorted(alumno, key=lambda e: (e.senal, e.instante, e.valor)))
    usados: set[int] = set()
    faltantes: list[EventoGrafica] = []
    discrepancias: list[str] = []
    coinc = 0

    for ev in esp:
        match_idx = None
        for idx, cand in enumerate(alu):
            if idx in usados or cand.senal != ev.senal:
                continue
            if abs(cand.instante - ev.instante) <= tol:
                match_idx = idx
                break
        if match_idx is None:
            faltantes.append(ev)
            discrepancias.append(
                f"Falta evento en señal {ev.senal} en t={ev.instante} (valor esperado {ev.valor})"
            )
            continue
        usados.add(match_idx)
        cand = alu[match_idx]
        if cand.valor != ev.valor:
            discrepancias.append(
                f"Señal {ev.senal} en t={cand.instante}: valor {cand.valor!r} != esperado {ev.valor!r}"
            )
        else:
            coinc += 1

    sobrantes = tuple(alu[i] for i in range(len(alu)) if i not in usados)
    for s in sobrantes:
        discrepancias.append(f"Evento sobrante en señal {s.senal} en t={s.instante} ({s.valor})")

    return ResultadoCorreccionGrafica(
        correcto=(len(discrepancias) == 0),
        coincidencias=coinc,
        total_esperados=len(esp),
        faltantes=tuple(faltantes),
        sobrantes=sobrantes,
        discrepancias=tuple(discrepancias),
    )


def generar_ejercicio_tema(tema: int, semilla: int) -> EjercicioConGrafica:
    """Genera un ejercicio determinista para el tema indicado (§22.9, temas 1 a 4)."""
    if tema not in TEMAS_VALIDOS:
        raise ValidationError(f"INVALID_EXERCISE: tema debe estar en {TEMAS_VALIDOS}")
    rng = random.Random(semilla)

    if tema == 1:
        fam_key = rng.choice(tuple(FAMILIAS_LOGICAS))
        fam = FAMILIAS_LOGICAS[fam_key]
        m = margenes_ruido(fam)
        grafica = (
            EventoGrafica(Decimal("0"), "V_OL", str(fam.v_ol)),
            EventoGrafica(Decimal("1"), "V_IL", str(fam.v_il)),
            EventoGrafica(Decimal("2"), "V_IH", str(fam.v_ih)),
            EventoGrafica(Decimal("3"), "V_OH", str(fam.v_oh)),
        )
        return EjercicioConGrafica(
            tema=1,
            competencias=("CE14",),
            semilla=semilla,
            enunciado=f"Calcula los márgenes de ruido NM_H y NM_L para la familia {fam.nombre}.",
            datos=(("V_OL", str(fam.v_ol)), ("V_IL", str(fam.v_il)),
                   ("V_IH", str(fam.v_ih)), ("V_OH", str(fam.v_oh))),
            entregable="Gráfica de niveles lógicos y valores de NM_H y NM_L.",
            solucion_pasos=(
                f"NM_H = V_OH - V_IH = {fam.v_oh} - {fam.v_ih} = {m.nm_h} V.",
                f"NM_L = V_IL - V_OL = {fam.v_il} - {fam.v_ol} = {m.nm_l} V.",
            ),
            grafica_esperada=grafica,
            verificacion="Cálculo exacto Decimal en domain.digital.cmos.margenes_ruido.",
        )

    if tema == 2:
        mask = rng.randint(1, 254)
        tt = TruthTable(("A", "B", "C"), ("F",), (mask,), (0,))
        mux = sintetizar_con_mux(tt, ("A", "B"))
        grafica = tuple(
            EventoGrafica(Decimal(i), "F", str((mask >> i) & 1))
            for i in range(8)
        )
        return EjercicioConGrafica(
            tema=2,
            competencias=("CE14", "CE15"),
            semilla=semilla,
            enunciado=f"Implementa F(A,B,C) con máscara {mask} usando un MUX 4:1 con control (A,B).",
            datos=(("variables", "A,B,C"), ("control", "A,B"), ("mascara", str(mask))),
            entregable="Entradas I0..I3 del MUX y tabla/cronograma de salida F.",
            solucion_pasos=mux.pasos,
            grafica_esperada=grafica,
            verificacion="Verificación exhaustiva sobre las 8 combinaciones en msi_diseno.sintetizar_con_mux.",
        )

    if tema == 3:
        t_per = Decimal(rng.choice((10, 12, 15, 20)))
        t_log = Decimal(rng.randint(3, 8))
        an = analizar_camino_sincrono(t_per, Decimal("1"), Decimal("2"), Decimal("1"), t_log, Decimal("1"), Decimal("0.5"))
        grafica = (
            EventoGrafica(Decimal("0"), "CLK", "1"),
            EventoGrafica(Decimal("2"), "Q", "1"),
            EventoGrafica(Decimal("2") + t_log, "D_next", "1"),
            EventoGrafica(t_per, "CLK", "1"),
        )
        return EjercicioConGrafica(
            tema=3,
            competencias=("CE15", "CE25"),
            semilla=semilla,
            enunciado=f"Comprueba setup y hold para T={t_per} ns con t_log_max={t_log} ns.",
            datos=(("T", str(t_per)), ("t_cq_max", "2"), ("t_log_max", str(t_log)), ("t_su", "1")),
            entregable="Holgura de setup, holgura de hold y cronograma del camino crítico.",
            solucion_pasos=(
                f"T_min = 2 + {t_log} + 1 = {an.t_min} ns.",
                f"Holgura setup = {an.holgura_setup} ns; holgura hold = {an.holgura_hold} ns.",
            ),
            grafica_esperada=grafica,
            verificacion="Análisis exacto Decimal en temporizacion_avanzada.analizar_camino_sincrono.",
        )

    # Tema 4: curva potencia CMOS frente a frecuencia
    vdd = rng.choice((Decimal("3.3"), Decimal("5.0")))
    c_load = Decimal("10e-12")
    freqs = (Decimal("10e6"), Decimal("20e6"), Decimal("50e6"), Decimal("100e6"))
    grafica = tuple(
        EventoGrafica(f, "P_din", str(potencia_cmos(Decimal("0.5"), c_load, vdd, f).dinamica))
        for f in freqs
    )
    return EjercicioConGrafica(
        tema=4,
        competencias=("CE14", "CE25"),
        semilla=semilla,
        enunciado=f"Traza la potencia dinámica P_din(f) para V_DD={vdd} V, C=10 pF, α=0,5.",
        datos=(("V_DD", str(vdd)), ("C", "10e-12"), ("alpha", "0.5")),
        entregable="Curva P_din frente a frecuencia en 10, 20, 50 y 100 MHz.",
        solucion_pasos=tuple(
            f"f={ev.instante} Hz -> P_din={ev.valor} W." for ev in grafica
        ),
        grafica_esperada=grafica,
        verificacion="Cálculo exacto Decimal en cmos.potencia_cmos.",
    )
