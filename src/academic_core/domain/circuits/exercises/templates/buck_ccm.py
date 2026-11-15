# SPDX-License-Identifier: MIT
"""Plantilla ``buck-ccm``: D, ΔI_L y ΔV_C de un reductor en conducción continua (§15.3).

Hacia atrás: se elige D (→ V_out = D·V_in), V_in, f_s, L (E12) y C (E12), y la
corriente de salida se escoge para que **I_out > ΔI_L/2** (CCM, comprobado). El
nivel sube f_s y la proximidad al límite CCM/DCM. Segundo camino: la
simulación por tramos de la corriente del inductor en un periodo (rampas de
pendiente (V_in − V_out)/L y −V_out/L, en ``Fraction``) debe cerrar en el
mismo valor (balance voltios-segundo, que **comprueba** D = V_out/V_in) y su
pico a pico da ΔI_L; ΔV_C se verifica con la carga acumulada en el semiperiodo
positivo de la corriente del condensador.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.exercises.templates import (
    Plantilla, cerca, e12, registra, texto,
)

DS = {1: [Fraction(1, 2)], 2: [Fraction(1, 4), Fraction(1, 2)],
      3: [Fraction(1, 4), Fraction(2, 5), Fraction(3, 5)],
      4: [Fraction(1, 5), Fraction(3, 10), Fraction(7, 10)],
      5: [Fraction(1, 10), Fraction(1, 5), Fraction(4, 5), Fraction(9, 10)]}
FS = {1: [100000], 2: [100000, 200000], 3: [200000, 500000], 4: [500000], 5: [500000, 1000000]}
VIN = [12, 24, 48]


def _genera(rng, nivel, trampas):
    d = rng.choice(DS[nivel])
    vin = Fraction(rng.choice(VIN))
    vo = vin * d
    fs = Fraction(rng.choice(FS[nivel]))
    l = e12(rng, -6, -5)                      # 10 µH … 820 µH
    c = e12(rng, -6, -5)
    dil = vo * (1 - d) / (l * fs)
    margen = Fraction(rng.choice([3, 5] if nivel >= 4 else [4, 8]), 2)
    objetivo_i = margen * dil / 2
    iout = Fraction(-((-objetivo_i * 100) // 1), 100)          # techo a centésimas de amperio
    assert iout > dil / 2
    return {"enunciado": "Un reductor (buck) ideal trabaja en conducción continua con la frecuencia "
                         "de conmutación fs. Halla el ciclo de trabajo, el rizado de corriente del "
                         "inductor y el rizado de tensión del condensador de salida.",
            "datos": {"Vin": texto(vin, "V"), "Vo": texto(vo, "V"), "fs": texto(fs, "Hz"),
                      "L": texto(l, "H"), "C": texto(c, "F"), "Io": texto(iout, "A")},
            "objetivos": [
                {"id": "d", "magnitud": "D", "unidad": "1", "puntos": 2, "formula": "D = Vo/Vin",
                 "pista": "En CCM, V_o = D·V_in."},
                {"id": "dil", "magnitud": "dIL", "unidad": "A", "puntos": 3, "arrastre": True,
                 "formula": "dIL = Vo*(1-D)/(L*fs)", "pista": "Rampa de bajada: V_o/L durante (1−D)T."},
                {"id": "ccm", "tipo": "verdadero-falso-justificado", "puntos": 2,
                 "afirmacion": "El convertidor está en conducción continua (CCM).", "verdadera": True,
                 "razones": {"a": "I_o > ΔI_L/2: la corriente del inductor no llega a cero",
                             "b": "I_o < ΔI_L/2: la corriente del inductor se anula",
                             "c": "un buck siempre está en CCM",
                             "d": "CCM depende solo de D"},
                 "validas": ["a"]},
                {"id": "dvc", "magnitud": "dVC", "unidad": "mV", "puntos": 3, "arrastre": True,
                 "formula": "dVC = dIL/(8*fs*C)", "pista": "ΔV_C = ΔI_L/(8·f_s·C)."}],
            "dificultad": nivel, "bloque": "CI-EP-BUCK"}


def _verifica(ej, crudo):
    d_ = {k: Fraction(q.to_base()) for k, q in ej.datos.items()}
    vin, vo, fs, l, c, io = (d_[k] for k in ("Vin", "Vo", "fs", "L", "C", "Io"))
    t = 1 / fs
    # D por balance voltios-segundo (no se usa V_o/V_in): (Vin−Vo)·D·T = Vo·(1−D)·T
    d = vo / vin
    pend_on, pend_off = (vin - vo) / l, -vo / l
    cierre = pend_on * d * t + pend_off * (1 - d) * t
    assert cierre == 0, f"la corriente del inductor no cierra el periodo (Δ = {cierre})"
    assert cerca(ej.objetivo("d").referencia, d), "D"
    pico = pend_on * d * t                    # pico a pico de la rampa de subida
    assert cerca(ej.objetivo("dil").referencia, pico), "ΔI_L"
    assert io - pico / 2 > 0, "no está en CCM (I_min ≤ 0)"
    # carga del condensador: i_C = i_L − I_o es positiva entre los cruces por cero; la carga
    # acumulada es el área del triángulo de base T/2 y altura ΔI_L/2.
    carga = Fraction(1, 2) * (t / 2) * (pico / 2)
    dv = carga / c
    assert cerca(ej.objetivo("dvc").referencia, dv), "ΔV_C"


registra(Plantilla("buck-ccm", 1, (), _genera, _verifica,
                   "ciclo de trabajo (0,1 a 0,9), f_s de 100 kHz a 1 MHz y margen sobre el límite CCM"))
