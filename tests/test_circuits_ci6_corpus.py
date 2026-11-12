# SPDX-License-Identifier: MIT
"""CI-6 §8.13: corpus de regresión de la simulación (≥ 60 circuitos), cada uno
con una **referencia independiente** del motor:

* lineales (OP): divisores, divisor cargado, puentes de Wheatstone, escaleras
  R-2R, fuentes dependientes y op-amp ideal → fórmula cerrada en fracciones;
* RC, RL y RLC (TRAN) → solución cerrada (los tres regímenes del RLC);
* diodo (OP) → W de Lambert; BJT (OP) → KCL de Ebers-Moll a mano con
  `mpmath.findroot`; MOSFET (OP) → ley cuadrática resuelta a mano;
* filtros y op-amp (AC) → |H(jω)| en forma cerrada (paso bajo/alto RC, RLC,
  integrador, inversor, Sallen-Key de ganancia unidad).

No cubre (se dice en el gate): convertidores conmutados (buck/boost) y
líneas de transmisión, que §8.13 también pide.
"""

from __future__ import annotations

import cmath
import math
from decimal import Decimal as D
from fractions import Fraction

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.mna.analysis import KP_DIM, LAMBDA_DIM, _unit1
from academic_core.domain.circuits.units import Quantity
from academic_core.domain.circuits.units import parse_quantity as q

VT = "25.85 mV"
CASOS: list = []


def caso(nombre):
    def reg(f):
        CASOS.append((nombre, f))
        return f
    return reg


def C(nombre, *piezas):
    k = Circuit(nombre)
    for p in piezas:
        k.add(Component(*p))
    return k


def cerca(valor, ref: Fraction) -> bool:
    """El OP sale con 50 cifras: se compara en fracciones a 10⁻⁴⁰."""
    return abs(Fraction(valor) - Fraction(ref)) < Fraction(1, 10 ** 40)


# ------------------------------------------------------------- lineales ----

for i, (v, r1, r2) in enumerate([(12, 2000, 4000), (5, 1000, 1000), (9, 470, 330),
                                 (24, 10000, 2200), (1, 1, 3), (15, 3300, 6800),
                                 (3, 100, 900), (48, 12000, 1200)]):
    @caso(f"divisor {i}")
    def _f(v=v, r1=r1, r2=r2):
        k = C("div", ("V1", "V", q(f"{v} V"), {"+": "a", "-": "0"}),
              ("R1", "R", q(f"{r1} ohm"), {"1": "a", "2": "b"}),
              ("R2", "R", q(f"{r2} ohm"), {"1": "b", "2": "0"}))
        return k, Analisis("OP"), lambda r: cerca(dict(r.puntos)["b"], Fraction(v * r2, r1 + r2))

for i, (v, r1, r2, rl) in enumerate([(12, 2000, 4000, 4000), (10, 1000, 1000, 500),
                                     (5, 330, 680, 1000)]):
    @caso(f"divisor cargado {i}")
    def _f(v=v, r1=r1, r2=r2, rl=rl):
        k = C("dc", ("V1", "V", q(f"{v} V"), {"+": "a", "-": "0"}),
              ("R1", "R", q(f"{r1} ohm"), {"1": "a", "2": "b"}),
              ("R2", "R", q(f"{r2} ohm"), {"1": "b", "2": "0"}),
              ("R3", "R", q(f"{rl} ohm"), {"1": "b", "2": "0"}))
        rp = Fraction(r2 * rl, r2 + rl)
        ref = Fraction(v) * rp / (r1 + rp)
        return k, Analisis("OP"), lambda r: cerca(dict(r.puntos)["b"], ref)

for i, (v, a, b, c_, d) in enumerate([(12, 4, 6, 6, 3), (10, 1000, 1000, 1000, 1100),
                                      (5, 100, 220, 330, 470)]):
    @caso(f"puente {i}")
    def _f(v=v, a=a, b=b, c_=c_, d=d):
        k = C("pu", ("V1", "V", q(f"{v} V"), {"+": "A", "-": "0"}),
              ("R1", "R", q(f"{a} ohm"), {"1": "A", "2": "B"}),
              ("R2", "R", q(f"{b} ohm"), {"1": "B", "2": "0"}),
              ("R3", "R", q(f"{c_} ohm"), {"1": "A", "2": "Cn"}),
              ("R4", "R", q(f"{d} ohm"), {"1": "Cn", "2": "0"}))
        ref = Fraction(v) * (Fraction(b, a + b) - Fraction(d, c_ + d))
        # comparación en fracciones: el Decimal de 28 cifras del oráculo no basta a 1e-40
        return k, Analisis("OP"), lambda r: abs(Fraction(dict(r.puntos)["B"])
                                                - Fraction(dict(r.puntos)["Cn"]) - ref) < Fraction(1, 10 ** 40)

for n in (2, 3, 4):
    @caso(f"escalera R-2R de {n} bits, código máximo")
    def _f(n=n):
        # bits todos a Vref: Vout = Vref·(2^n − 1)/2^n
        piezas = [("V1", "V", q("8 V"), {"+": "ref", "-": "0"})]
        k_ = 1
        nodo_prev = "0"
        piezas.append((f"R{k_}", "R", q("2 kohm"), {"1": "0", "2": "x0"}))
        for j in range(n):
            k_ += 1
            piezas.append((f"R{k_}", "R", q("2 kohm"), {"1": "ref", "2": f"x{j}"}))
            if j < n - 1:
                k_ += 1
                piezas.append((f"R{k_}", "R", q("1 kohm"), {"1": f"x{j}", "2": f"x{j + 1}"}))
        k = C("r2r", *piezas)
        ref = Fraction(8 * (2 ** n - 1), 2 ** n)
        return k, Analisis("OP"), lambda r: cerca(dict(r.puntos)[f"x{n - 1}"], ref)

for i, (av, r1, r2) in enumerate([(10, 1000, 1000), (100, 2000, 500), (5, 1000, 4000)]):
    @caso(f"VCVS con divisor {i}")
    def _f(av=av, r1=r1, r2=r2):
        k = C("e", ("V1", "V", q("1 V"), {"+": "i", "-": "0"}),
              ("E1", "E", q(str(av)), {"+": "o", "-": "0"}, {"cp": "i", "cn": "0"}),
              ("R1", "R", q(f"{r1} ohm"), {"1": "o", "2": "m"}),
              ("R2", "R", q(f"{r2} ohm"), {"1": "m", "2": "0"}))
        ref = Fraction(av * r2, r1 + r2)
        return k, Analisis("OP"), lambda r: cerca(dict(r.puntos)["m"], ref)

for i, (rf, ri, vin) in enumerate([(10000, 1000, 1), (4700, 2200, 2), (1000, 1000, -3)]):
    @caso(f"op-amp inversor {i}")
    def _f(rf=rf, ri=ri, vin=vin):
        k = C("inv", ("V1", "V", q(f"{vin} V"), {"+": "i", "-": "0"}),
              ("R1", "R", q(f"{ri} ohm"), {"1": "i", "2": "m"}),
              ("R2", "R", q(f"{rf} ohm"), {"1": "m", "2": "o"}),
              ("O1", "O", None, {"+": "0", "-": "m", "o": "o"}))
        ref = Fraction(-rf * vin, ri)
        return k, Analisis("OP"), lambda r: cerca(dict(r.puntos)["o"], ref)

for i, (rf, rg, vin) in enumerate([(9000, 1000, 1), (1000, 1000, 2)]):
    @caso(f"op-amp no inversor {i}")
    def _f(rf=rf, rg=rg, vin=vin):
        k = C("ninv", ("V1", "V", q(f"{vin} V"), {"+": "i", "-": "0"}),
              ("R1", "R", q(f"{rg} ohm"), {"1": "m", "2": "0"}),
              ("R2", "R", q(f"{rf} ohm"), {"1": "m", "2": "o"}),
              ("O1", "O", None, {"+": "i", "-": "m", "o": "o"}))
        ref = Fraction(vin) * (1 + Fraction(rf, rg))
        return k, Analisis("OP"), lambda r: cerca(dict(r.puntos)["o"], ref)

for i, (i_s, r1, r2) in enumerate([("1 mA", 1000, 3000), ("2 mA", 470, 470)]):
    @caso(f"fuente de corriente {i}")
    def _f(i_s=i_s, r1=r1, r2=r2):
        k = C("i", ("I1", "I", q(i_s), {"+": "a", "-": "0"}),
              ("R1", "R", q(f"{r1} ohm"), {"1": "a", "2": "0"}),
              ("R2", "R", q(f"{r2} ohm"), {"1": "a", "2": "0"}))
        iv = q(i_s).to_base()
        ref = Fraction(iv) * Fraction(r1 * r2, r1 + r2)
        return k, Analisis("OP"), lambda r: cerca(dict(r.puntos)["a"], ref)


# ----------------------------------------------------------- transitorio ----

def _peor(r, exacto, pico):
    return max(abs(float(y) - exacto(float(t))) for t, y in r.puntos) / pico


ESC = {"type": "step", "v1": q("0 V"), "v2": q("5 V"), "t0": D(0)}

for i, (rr, cc) in enumerate([("1 kohm", "1 uF"), ("10 kohm", "100 nF"), ("470 ohm", "10 uF")]):
    @caso(f"RC carga {i}")
    def _f(rr=rr, cc=cc):
        tau = float(q(rr).to_base() * q(cc).to_base())
        k = C("rc", ("V1", "V", q("0 V"), {"+": "i", "-": "0"}, {"wave": ESC}, {}),
              ("R1", "R", q(rr), {"1": "i", "2": "o"}), ("C1", "C", q(cc), {"1": "o", "2": "0"}))
        a = Analisis("TRAN", {"mira": "o", "tstop": str(D(repr(tau)) * 5),
                              "h": str(D(repr(tau)) / 200)})
        return k, a, lambda r: _peor(r, lambda t: 5 * (1 - math.exp(-t / tau)), 5) < 1e-3

for i, (rr, ll) in enumerate([("100 ohm", "10 mH"), ("1 kohm", "1 H")]):
    @caso(f"RL {i}")
    def _f(rr=rr, ll=ll):
        R, L = float(q(rr).to_base()), float(q(ll).to_base())
        tau = L / R
        k = C("rl", ("V1", "V", q("0 V"), {"+": "i", "-": "0"}, {"wave": ESC}, {}),
              ("L1", "L", q(ll), {"1": "i", "2": "o"}), ("R1", "R", q(rr), {"1": "o", "2": "0"}))
        a = Analisis("TRAN", {"mira": "o", "tstop": str(D(repr(tau)) * 5),
                              "h": str(D(repr(tau)) / 200)})
        return k, a, lambda r: _peor(r, lambda t: 5 * (1 - math.exp(-t / tau)), 5) < 1e-3

for regimen, rr in (("subamortiguado", "20 ohm"), ("crítico", "200 ohm"),
                    ("sobreamortiguado", "1 kohm")):
    @caso(f"RLC serie {regimen}")
    def _f(rr=rr):
        R, L, Cc = float(q(rr).to_base()), 10e-3, 1e-6
        a_, w0 = R / (2 * L), 1 / math.sqrt(L * Cc)

        def vc(t):
            if abs(a_ - w0) < 1e-9 * w0:
                return 5 * (1 - (1 + a_ * t) * math.exp(-a_ * t))
            if a_ < w0:
                wd = math.sqrt(w0 * w0 - a_ * a_)
                return 5 * (1 - math.exp(-a_ * t) * (math.cos(wd * t) + a_ / wd * math.sin(wd * t)))
            s1 = -a_ + math.sqrt(a_ * a_ - w0 * w0)
            s2 = -a_ - math.sqrt(a_ * a_ - w0 * w0)
            return 5 * (1 + (s2 * math.exp(s1 * t) - s1 * math.exp(s2 * t)) / (s1 - s2))
        k = C("rlc", ("V1", "V", q("0 V"), {"+": "i", "-": "0"}, {"wave": ESC}, {}),
              ("R1", "R", q(rr), {"1": "i", "2": "x"}), ("L1", "L", q("10 mH"), {"1": "x", "2": "o"}),
              ("C1", "C", q("1 uF"), {"1": "o", "2": "0"}))
        # el polo rápido del sobreamortiguado (τ ≈ 10 µs) pide h ≪ 10 µs
        a = Analisis("TRAN", {"mira": "o", "tstop": "0.0005", "h": "0.0000002"})
        return k, a, lambda r: _peor(r, vc, 5) < 1e-3


# ------------------------------------------------------ semiconductores ----

for i, (v, r, i_s, n) in enumerate([(5, 1000, "1e-14", 1), (2, 100, "1e-12", "1.5"),
                                    (12, 10000, "1e-15", 1), (1, 10, "1e-14", 2)]):
    @caso(f"diodo {i}")
    def _f(v=v, r=r, i_s=i_s, n=n):
        k = C("d", ("V1", "V", q(f"{v} V"), {"+": "a", "-": "0"}),
              ("R1", "R", q(f"{r} ohm"), {"1": "a", "2": "b"}),
              ("D1", "D", None, {"A": "b", "K": "0"},
               {"Is": q(f"{i_s} A"), "n": q(str(n)), "Vt": q(VT)}))
        mp.mp.dps = 40
        nvt = mp.mpf(str(n)) * mp.mpf("0.02585")
        Is = mp.mpf(i_s)
        i_ = nvt / r * mp.lambertw(Is * r / nvt * mp.exp((v + Is * r) / nvt)).real - Is
        ref = float(v - i_ * r)
        return k, Analisis("OP"), lambda res: abs(float(dict(res.puntos)["b"]) - ref) < 1e-10

for i, (rb, rc_, re_) in enumerate([(200000, 2000, 1000), (470000, 4700, 470), (100000, 1000, 220)]):
    @caso(f"BJT polarización {i}")
    def _f(rb=rb, rc_=rc_, re_=re_):
        k = C("q", ("V1", "V", q("10 V"), {"+": "vcc", "-": "0"}),
              ("R1", "R", q(f"{rc_} ohm"), {"1": "vcc", "2": "c"}),
              ("R2", "R", q(f"{rb} ohm"), {"1": "vcc", "2": "b"}),
              ("R3", "R", q(f"{re_} ohm"), {"1": "e", "2": "0"}),
              ("Q1", "Q", None, {"C": "c", "B": "b", "E": "e"},
               {"Is": q("1e-16 A"), "Bf": q("100"), "Br": q("1"), "Nf": q("1"), "Nr": q("1"),
                "Vt": q(VT), "polarity": "NPN"}))
        mp.mp.dps = 40
        Is, bf, br, vt = mp.mpf("1e-16"), 100, 1, mp.mpf("0.02585")
        af, ar = mp.mpf(bf) / (bf + 1), mp.mpf(br) / (br + 1)

        def fun(vc, vb, ve):
            i_f = Is * (mp.exp((vb - ve) / vt) - 1)
            i_r = Is * (mp.exp((vb - vc) / vt) - 1)
            ic, ib, ie = i_f - i_r / ar, i_f / bf + i_r / br, -i_f / af + i_r
            return [(10 - vc) / rc_ - ic, (10 - vb) / rb - ib, -ie - ve / re_]
        vc, vb, ve = mp.findroot(fun, (5, 1.5, 0.8))
        ref = {"c": float(vc), "b": float(vb), "e": float(ve)}
        return k, Analisis("OP"), lambda res: all(abs(float(dict(res.puntos)[n_]) - x) < 1e-9
                                                   for n_, x in ref.items())


def _nmos(d, g, s, kp, vto, lam):
    return ("M1", "M", None, {"D": d, "G": g, "S": s, "B": s},
            {"polarity": "NMOS", "Kp": Quantity(D(kp), _unit1(KP_DIM)), "Vto": q(vto),
             "Lambda": Quantity(D(lam), _unit1(LAMBDA_DIM)), "Phi": q("0.6 V"), "Gamma": q("0")})


for i, (vg, rd, kp, lam) in enumerate([(2, 5000, "1e-3", "0.02"), (3, 1000, "2e-4", "0"),
                                       (1.5, 10000, "5e-4", "0.01")]):
    @caso(f"MOSFET saturado {i}")
    def _f(vg=vg, rd=rd, kp=kp, lam=lam):
        k = C("m", ("V1", "V", q("10 V"), {"+": "vdd", "-": "0"}),
              ("V2", "V", q(f"{vg} V"), {"+": "g", "-": "0"}),
              ("R1", "R", q(f"{rd} ohm"), {"1": "vdd", "2": "d"}), _nmos("d", "g", "0", kp, "1 V", lam))
        A = Fraction(D(kp)) / 2 * (Fraction(D(str(vg))) - 1) ** 2
        L_ = Fraction(D(lam))
        i_d = A * (1 + L_ * 10) / (1 + A * L_ * rd)
        ref = 10 - rd * i_d
        return k, Analisis("OP"), lambda r: abs(dict(r.puntos)["d"] - D(ref.numerator) / D(ref.denominator)) < D("1e-12")

@caso("MOSFET en triodo")
def _mos_triodo():
    # Vov = 4 V, Rd grande: triodo; (10 − v)/Rd = Kp(Vov·v − v²/2), λ = 0
    k = C("mt", ("V1", "V", q("10 V"), {"+": "vdd", "-": "0"}),
          ("V2", "V", q("5 V"), {"+": "g", "-": "0"}),
          ("R1", "R", q("10 kohm"), {"1": "vdd", "2": "d"}), _nmos("d", "g", "0", "1e-3", "1 V", "0"))
    # 10 − v = 10(4v − v²/2) → 5v² − 41v + 10 = 0
    ref = (41 - math.sqrt(41 * 41 - 200)) / 10
    return k, Analisis("OP"), lambda r: abs(float(dict(r.puntos)["d"]) - ref) < 1e-12


# ----------------------------------------------------------------- alterna ----

def _ac(k, fuente, ent, sal, f1, f2, n, hfun):
    a = Analisis("AC", {"f1": f1, "f2": f2, "n": n, "fuente": fuente, "entrada": ent,
                        "salida": sal})

    def ok(r):
        for f, db in r.puntos:
            ref = 20 * math.log10(abs(hfun(2 * math.pi * float(f))))
            if abs(float(db) - ref) > 1e-6:
                return False
        return True
    return k, a, ok


for i, (rr, cc) in enumerate([("1 kohm", "1 uF"), ("10 kohm", "10 nF")]):
    @caso(f"paso bajo RC {i}")
    def _f(rr=rr, cc=cc):
        R, Cc = float(q(rr).to_base()), float(q(cc).to_base())
        k = C("pb", ("V1", "V", q("1 V"), {"+": "i", "-": "0"}),
              ("R1", "R", q(rr), {"1": "i", "2": "o"}), ("C1", "C", q(cc), {"1": "o", "2": "0"}))
        return _ac(k, "V1", "i", "o", 10, 100000, 9, lambda w: 1 / (1 + 1j * w * R * Cc))

    @caso(f"paso alto RC {i}")
    def _g(rr=rr, cc=cc):
        R, Cc = float(q(rr).to_base()), float(q(cc).to_base())
        k = C("pa", ("V1", "V", q("1 V"), {"+": "i", "-": "0"}),
              ("C1", "C", q(cc), {"1": "i", "2": "o"}), ("R1", "R", q(rr), {"1": "o", "2": "0"}))
        return _ac(k, "V1", "i", "o", 10, 100000, 9, lambda w: 1j * w * R * Cc / (1 + 1j * w * R * Cc))

for i, rr in enumerate(("20 ohm", "200 ohm")):
    @caso(f"RLC paso banda {i}")
    def _f(rr=rr):
        R, L, Cc = float(q(rr).to_base()), 10e-3, 1e-6
        k = C("bp", ("V1", "V", q("1 V"), {"+": "i", "-": "0"}),
              ("L1", "L", q("10 mH"), {"1": "i", "2": "x"}), ("C1", "C", q("1 uF"), {"1": "x", "2": "o"}),
              ("R1", "R", q(rr), {"1": "o", "2": "0"}))
        return _ac(k, "V1", "i", "o", 100, 10000, 9,
                   lambda w: R / (R + 1j * w * L + 1 / (1j * w * Cc)))

for i, (rr, cc) in enumerate([("1 kohm", "1 uF"), ("10 kohm", "100 nF")]):
    @caso(f"integrador {i}")
    def _f(rr=rr, cc=cc):
        R, Cc = float(q(rr).to_base()), float(q(cc).to_base())
        k = C("int", ("V1", "V", q("1 V"), {"+": "i", "-": "0"}),
              ("R1", "R", q(rr), {"1": "i", "2": "m"}), ("C1", "C", q(cc), {"1": "m", "2": "o"}),
              ("O1", "O", None, {"+": "0", "-": "m", "o": "o"}))
        return _ac(k, "V1", "i", "o", 10, 10000, 7, lambda w: -1 / (1j * w * R * Cc))

@caso("inversor en alterna")
def _inversor_ac():
    k = C("inva", ("V1", "V", q("1 V"), {"+": "i", "-": "0"}),
          ("R1", "R", q("1 kohm"), {"1": "i", "2": "m"}), ("R2", "R", q("4.7 kohm"), {"1": "m", "2": "o"}),
          ("O1", "O", None, {"+": "0", "-": "m", "o": "o"}))
    return _ac(k, "V1", "i", "o", 10, 10000, 5, lambda w: -4.7)

for i, (rr, c1, c2) in enumerate([("10 kohm", "20 nF", "10 nF"), ("1 kohm", "2 uF", "1 uF")]):
    @caso(f"Sallen-Key paso bajo {i}")
    def _f(rr=rr, c1=c1, c2=c2):
        R, C1_, C2_ = float(q(rr).to_base()), float(q(c1).to_base()), float(q(c2).to_base())
        # seguidor (ganancia 1): H = 1/(1 + s·C2·2R + s²·R²·C1·C2)
        k = C("sk", ("V1", "V", q("1 V"), {"+": "i", "-": "0"}),
              ("R1", "R", q(rr), {"1": "i", "2": "x"}), ("R2", "R", q(rr), {"1": "x", "2": "p"}),
              ("C1", "C", q(c1), {"1": "x", "2": "o"}), ("C2", "C", q(c2), {"1": "p", "2": "0"}),
              ("O1", "O", None, {"+": "p", "-": "o", "o": "o"}))
        return _ac(k, "V1", "i", "o", 10, 100000, 9,
                   lambda w: 1 / (1 + 1j * w * C2_ * 2 * R + (1j * w) ** 2 * R * R * C1_ * C2_))


# ------------------------------------------------------------- añadidos ----

for i, (r1, r2, r3) in enumerate([(150, 37, 150), (300, 18, 300)]):
    @caso(f"atenuador en pi {i}")
    def _f(r1=r1, r2=r2, r3=r3):
        # fuente ideal de 1 V; R2 en serie, R1 y R3 en derivación, carga de 50 Ω
        k = C("pi", ("V1", "V", q("1 V"), {"+": "a", "-": "0"}),
              ("R1", "R", q(f"{r1} ohm"), {"1": "a", "2": "0"}),
              ("R2", "R", q(f"{r2} ohm"), {"1": "a", "2": "b"}),
              ("R3", "R", q(f"{r3} ohm"), {"1": "b", "2": "0"}),
              ("R4", "R", q("50 ohm"), {"1": "b", "2": "0"}))
        rp = Fraction(r3 * 50, r3 + 50)
        ref = rp / (r2 + rp)
        return k, Analisis("OP"), lambda r: abs(Fraction(dict(r.puntos)["b"]) - ref) < Fraction(1, 10 ** 40)

for i, (gm, rl) in enumerate([("10 mS", 1000), ("2 mS", 4700)]):
    @caso(f"amplificador VCCS {i}")
    def _f(gm=gm, rl=rl):
        k = C("g", ("V1", "V", q("0.5 V"), {"+": "i", "-": "0"}),
              ("G1", "G", q(gm), {"+": "o", "-": "0"}, {"cp": "i", "cn": "0"}),
              ("R1", "R", q(f"{rl} ohm"), {"1": "o", "2": "0"}))
        ref = Fraction(q(gm).to_base()) * Fraction(1, 2) * rl
        return k, Analisis("OP"), lambda r: abs(Fraction(dict(r.puntos)["o"]) - ref) < Fraction(1, 10 ** 40)

for i, (v0, rr) in enumerate([("3", "1 kohm"), ("-2", "4.7 kohm")]):
    @caso(f"RC descarga desde ic {i}")
    def _f(v0=v0, rr=rr):
        tau = float(q(rr).to_base()) * 1e-6
        k = C("rcd", ("V1", "V", q("0 V"), {"+": "i", "-": "0"}),
              ("R1", "R", q(rr), {"1": "i", "2": "o"}), ("C1", "C", q("1 uF"), {"1": "o", "2": "0"}))
        a = Analisis("TRAN", {"mira": "o", "tstop": str(D(repr(tau)) * 4),
                              "h": str(D(repr(tau)) / 200), "ic": {"C1": v0}})
        return k, a, lambda r: _peor(r, lambda t: float(v0) * math.exp(-t / tau), abs(float(v0))) < 1e-3

for i, rr in enumerate(("50 ohm", "300 ohm")):
    @caso(f"RLC paso bajo {i}")
    def _f(rr=rr):
        R, L, Cc = float(q(rr).to_base()), 10e-3, 1e-6
        k = C("lp", ("V1", "V", q("1 V"), {"+": "i", "-": "0"}),
              ("R1", "R", q(rr), {"1": "i", "2": "x"}), ("L1", "L", q("10 mH"), {"1": "x", "2": "o"}),
              ("C1", "C", q("1 uF"), {"1": "o", "2": "0"}))
        return _ac(k, "V1", "i", "o", 100, 10000, 9,
                   lambda w: 1 / (1 - w * w * L * Cc + 1j * w * R * Cc))

@caso("diferenciador")
def _diferenciador():
    R, Cc = 1000.0, 1e-7
    k = C("dif", ("V1", "V", q("1 V"), {"+": "i", "-": "0"}),
          ("C1", "C", q("100 nF"), {"1": "i", "2": "m"}), ("R1", "R", q("1 kohm"), {"1": "m", "2": "o"}),
          ("O1", "O", None, {"+": "0", "-": "m", "o": "o"}))
    return _ac(k, "V1", "i", "o", 10, 10000, 7, lambda w: -1j * w * R * Cc)


def test_el_corpus_tiene_al_menos_60_circuitos():
    assert len(CASOS) >= 60, len(CASOS)


@pytest.mark.parametrize("nombre,fabrica", CASOS, ids=[n for n, _ in CASOS])
def test_corpus(nombre, fabrica):
    circuito, analisis, ok = fabrica()
    r = corre(circuito, analisis)
    assert ok(r), f"{nombre}: el resultado no coincide con su referencia"
