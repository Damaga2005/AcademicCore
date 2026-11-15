# SPDX-License-Identifier: MIT
"""Plantilla ``bjt-polarizacion``: punto Q de un BJT con divisor y R_E (§15.3).

Modelo de la clave: V_BE = 0,7 V (dato), Thevenin de la base, I_C = β·I_B y
V_CE = V_CC − I_C·R_C − (1+β)·I_B·R_E; activa si V_CE > 0,2 V. Segundo camino:
el Newton del laboratorio con **Ebers-Moll** (`rangos_generador._bjt_q`, que no
supone región): la clave debe coincidir en I_C al 10 % y en la región.
Trampa ``saturacion-escondida``: con los datos el modelo «activa» da V_CE < 0,2 V;
la región correcta es saturación y I_C = (V_CC − V_CE,sat)/(R_C + R_E) (re-hipótesis).
El nivel sube el número de β posibles y estrecha el margen a la saturación.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuits.rangos_generador import _bjt_q
from academic_core.domain.circuits.exercises.templates import Plantilla, e12, registra, texto

BETAS = {1: [100], 2: [100, 150], 3: [100, 150, 200], 4: [100, 150, 200, 300],
         5: [50, 100, 150, 200, 300, 400]}
VCCS = [9, 12, 15, 18]
VBE = Fraction(7, 10)
VCESAT = Fraction(1, 5)


def _modelo(vcc, r1, r2, rc, re, beta):
    vth = vcc * r2 / (r1 + r2)
    rth = r1 * r2 / (r1 + r2)
    ib = (vth - VBE) / (rth + (1 + beta) * re)
    ic = beta * ib
    vce = vcc - ic * rc - (1 + beta) * ib * re
    return vth, rth, ib, ic, vce


def _newton(vcc, r1, r2, rc, re, beta):
    p = {"VCC": Decimal(int(vcc)), "R1": Decimal(int(r1)), "R2": Decimal(int(r2)),
         "RC": Decimal(int(rc)), "RE": Decimal(int(re)), "beta": Decimal(int(beta))}
    return _bjt_q(p)


def _genera(rng, nivel, trampas):
    satura = "saturacion-escondida" in trampas
    for _ in range(2000):
        vcc = Fraction(rng.choice(VCCS))
        beta = Fraction(rng.choice(BETAS[nivel]))
        r1, r2 = e12(rng, 3, 3), e12(rng, 3, 3)
        rc = e12(rng, 2, 2)
        re = e12(rng, 1, 2)
        vth, rth, ib, ic, vce = _modelo(vcc, r1, r2, rc, re, beta)
        if ib <= 0:
            continue
        q = _newton(vcc, r1, r2, rc, re, beta)
        if q is None:
            continue
        ic_n, vce_n = Fraction(q[0]), Fraction(q[1])
        if satura:
            if vce < VCESAT and vce_n < Fraction(3, 10) and ic_n > Fraction(1, 10 ** 4):
                ic_sat = (vcc - VCESAT) / (rc + re)
                if abs(ic_sat - ic_n) <= Fraction(8, 100) * ic_n:
                    break
        else:
            margen = Fraction(1, 2) if nivel >= 4 else Fraction(3, 2)
            if vce > margen and ic > 0 and abs(ic - ic_n) <= Fraction(8, 100) * ic_n \
                    and vce_n > Fraction(3, 10):
                break
    else:                                                       # pragma: no cover
        raise ValueError("sin parámetros válidos")
    datos = {"VCC": texto(vcc, "V"), "R1": texto(r1, "ohm"), "R2": texto(r2, "ohm"),
             "RC": texto(rc, "ohm"), "RE": texto(re, "ohm"), "beta": str(int(beta)),
             "VBE": "0.7 V"}
    base = [
        {"id": "vth", "magnitud": "Vth", "unidad": "V", "puntos": 1, "formula": "Vth = VCC*R2/(R1+R2)",
         "tipo_magnitud": "modelo", "pista": "Thevenin de la base."},
        {"id": "rth", "magnitud": "Rth", "unidad": "ohm", "puntos": 1,
         "formula": "Rth = R1*R2/(R1+R2)", "tipo_magnitud": "modelo"},
        {"id": "ib", "magnitud": "IB", "unidad": "uA", "puntos": 2, "arrastre": True,
         "formula": "IB = (Vth-VBE)/(Rth+(1+beta)*RE)", "tipo_magnitud": "modelo",
         "pista": "Malla de base: Vth = Rth·IB + VBE + (1+β)·IB·RE."},
    ]
    if not satura:
        objetivos = base + [
            {"id": "ic", "magnitud": "IC", "unidad": "mA", "puntos": 2, "arrastre": True,
             "formula": "IC = beta*IB", "tipo_magnitud": "modelo"},
            {"id": "vce", "magnitud": "VCE", "unidad": "V", "puntos": 2, "arrastre": True,
             "formula": "VCE = VCC-IC*RC-(1+beta)*IB*RE", "tipo_magnitud": "modelo",
             "pista": "Malla de colector."},
            {"id": "region", "tipo": "region-de-trabajo", "puntos": 2,
             "dispositivos": {"Q1": {"clase": "bjt", "estado": "activa"}}},
        ]
        errores = [{"id": "sin-re", "objetivo": "ib", "formula": "x = (Vth-VBE)/(Rth+RE)",
                    "mensaje": "has olvidado el factor (1+β) en la resistencia de emisor"}]
    else:
        datos["VCEsat"] = "0.2 V"
        objetivos = base + [
            {"id": "region", "tipo": "region-de-trabajo", "puntos": 3,
             "dispositivos": {"Q1": {"clase": "bjt", "estado": "saturacion"}},
             "pista": "Con IC = β·IB, VCE sale menor que VCE,sat: la hipótesis activa es falsa."},
            {"id": "ic", "magnitud": "ICsat", "unidad": "mA", "puntos": 3, "arrastre": False,
             "formula": "ICsat = (VCC-VCEsat)/(RC+RE)", "tipo_magnitud": "modelo",
             "pista": "En saturación VCE = VCE,sat y IC ≈ IE."},
            {"id": "act", "tipo": "verdadero-falso-justificado", "puntos": 2,
             "afirmacion": "Con estos datos el transistor está en zona activa.", "verdadera": False,
             "razones": {"a": "β·IB daría VCE < VCE,sat: la hipótesis activa se contradice",
                         "b": "IB > 0 basta para estar en activa",
                         "c": "VBE = 0,7 V implica activa",
                         "d": "en saturación IC = β·IB"},
             "validas": ["a"]}]
        errores = []
    return {"enunciado": "Un BJT NPN se polariza con divisor de base y resistencia de emisor. "
                         "Calcula el punto de trabajo (modelo VBE = 0,7 V) y la región.",
            "datos": datos, "objetivos": objetivos, "errores_tipicos": errores, "arrastre": True,
            "solucion": {"satura": satura}, "dificultad": nivel, "bloque": "CI-DE-BJT"}


def _verifica(ej, crudo):
    d = {k: Fraction(q.to_base()) if hasattr(q, "to_base") else q for k, q in ej.datos.items()}
    satura = crudo["solucion"]["satura"]
    beta = Fraction(str(ej.datos["beta"].to_base()))
    q = _newton(d["VCC"], d["R1"], d["R2"], d["RC"], d["RE"], beta)
    assert q is not None, "el Newton de Ebers-Moll no converge"
    ic_n, vce_n = Fraction(q[0]), Fraction(q[1])
    ic = Fraction(ej.objetivo("ic").referencia)
    if satura:
        assert vce_n < Fraction(3, 10), f"el Newton no da saturación (VCE = {float(vce_n)})"
        assert abs(ic - ic_n) <= Fraction(10, 100) * ic_n, f"ICsat: clave {float(ic)}, Newton {float(ic_n)}"
    else:
        assert vce_n > Fraction(3, 10), f"el Newton no da activa (VCE = {float(vce_n)})"
        assert abs(ic - ic_n) <= Fraction(10, 100) * ic_n, f"IC: clave {float(ic)}, Newton {float(ic_n)}"
        vce = Fraction(ej.objetivo("vce").referencia)
        assert abs(vce - vce_n) <= Fraction(10, 100) * vce_n + Fraction(1, 10), \
            f"VCE: clave {float(vce)}, Newton {float(vce_n)}"


registra(Plantilla("bjt-polarizacion", 1, ("saturacion-escondida",), _genera, _verifica,
                   "n.º de β posibles (1 a 6) y margen de VCE a la saturación (1,5 V; 0,5 V desde el nivel 4)"))
