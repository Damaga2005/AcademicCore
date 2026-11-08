# SPDX-License-Identifier: MIT
"""L2 (2026-11-08): fasores con no lineales y fuentes sin frecuencia asignada.

Antes `solve_fasorial` rehusaba D, Q, M, J («va por pequeña señal (CI-9)») y
`solve_fasorial_multi` rehusaba una fuente sin frecuencia. Ahora:

* no lineales → pequeña señal alrededor del punto de trabajo (Newton de CI-9,
  numérico y rotulado), con segundo camino interno (la red incremental montada
  aparte y resuelta por `solve_ac`). Oráculos propios: el diodo por Lambert W
  (mpmath) y r_d = n·Vt/(I + Is); el BJT por un Newton propio sobre las ecuaciones
  de Ebers-Moll, su jacobiano propio y un MNA complejo propio;
* varias frecuencias con no lineales: un punto de trabajo y una pequeña señal por
  frecuencia (contra cada resolución suelta);
* una fuente sin frecuencia con onda `sine`, `sffm`, `am` o `dc`: sus frecuencias
  salen de la onda. Oráculo: el evaluador de ondas de `solve_transient` en un
  divisor resistivo y la forma cerrada del RC en régimen.

No cubre: gran señal con no lineales (es el transitorio, L10), la UI.
"""

from __future__ import annotations

from decimal import Decimal
from decimal import Decimal as D

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.fasores import (
    solve_fasorial, solve_fasorial_multi,
)
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.units import parse_quantity as q

mp.mp.dps = 50
IS, VT = mp.mpf("1e-14"), mp.mpf("0.0258649")


def _diodo(ref, a, k):
    return Component(ref, "D", None, {"A": a, "K": k},
                     {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("0.0258649 V")})


def _polar_a_mpc(mp_fase):
    m, f = mp_fase
    return mp.mpf(str(m)) * mp.expj(mp.mpf(str(f)))


def _red_diodo(con_c=True, ac="10 mV"):
    c = Circuit("d")
    c.add(Component("V1", "V", q("5 V"), {"+": "s", "-": "0"}, {"ac_mag": q(ac), "ac_phase": 0}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "s", "2": "k"}))
    c.add(_diodo("D1", "k", "0"))
    if con_c:
        c.add(Component("C1", "C", q("1 uF"), {"1": "k", "2": "0"}))
    return c


def _lambert():
    """I del diodo con R = 1 kΩ y 5 V: I = (nVt/R)·W(Is·R/(nVt)·e^((V + Is·R)/(nVt))) − Is."""
    R, V = mp.mpf(1000), mp.mpf(5)
    x = IS * R / VT * mp.exp((V + IS * R) / VT)
    return VT / R * mp.lambertw(x).real - IS


def test_diodo_pequena_senal_contra_lambert_w():
    inf = solve_fasorial(_red_diodo(), "1 kHz", "pico", Traza())
    i0 = _lambert()
    rd = VT / (i0 + IS)
    w = 2 * mp.pi * 1000
    zp = 1 / (1 / rd + mp.mpc(0, 1) * w * mp.mpf("1e-6"))
    vk = mp.mpf("0.01") * zp / (1000 + zp)
    assert abs(_polar_a_mpc(inf.tensiones["k"]) - vk) < mp.mpf("1e-12") * abs(vk)  # Newton
    assert inf.sello.veredicto == "numerico"
    assert any("r_d" in p.regla for p in inf.traza.pasos)


def test_bjt_emisor_comun_contra_ebers_moll_propio():
    """Polarización por RB desde VCC, RC al colector, C de paso a la base."""
    c = Circuit("ce")
    c.add(Component("V2", "V", q("12 V"), {"+": "vcc", "-": "0"}))
    c.add(Component("V3", "V", q("0 V"), {"+": "in", "-": "0"}, {"ac_mag": q("1 mV"), "ac_phase": 0}))
    c.add(Component("C1", "C", q("10 uF"), {"1": "in", "2": "b"}))
    c.add(Component("R1", "R", q("1 Mohm"), {"1": "vcc", "2": "b"}))
    c.add(Component("R2", "R", q("4.7 kohm"), {"1": "vcc", "2": "c"}))
    c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "0"},
                    {"polarity": "NPN", "Is": q("1e-14 A"), "Bf": q("100"), "Br": q("1"),
                     "Nf": q("1"), "Nr": q("1"), "Vt": q("0.0258649 V")}))
    inf = solve_fasorial(c, "1 kHz", "pico", Traza())
    # oráculo: Ebers-Moll (transporte) con Newton propio en (vb, vc)
    Bf, Br = mp.mpf(100), mp.mpf(1)

    def corrientes(vb, vc):
        ef, er = mp.exp(vb / VT) - 1, mp.exp((vb - vc) / VT) - 1
        ic = IS * (ef - er) - IS / Br * er
        ib = IS / Bf * ef + IS / Br * er
        return ic, ib

    def f(vb, vc):
        ic, ib = corrientes(vb, vc)
        return [(12 - vb) / 1e6 - ib, (12 - vc) / mp.mpf(4700) - ic]
    vb, vc = mp.findroot(lambda a, b: f(a, b), (mp.mpf("0.6"), mp.mpf(6)))
    # jacobiano propio (diferencias en mpmath con paso pequeño a 50 cifras)
    h = mp.mpf("1e-20")
    J = [[(corrientes(vb + h * (k == 0), vc + h * (k == 1))[r] - corrientes(vb, vc)[r]) / h
          for k in range(2)] for r in range(2)]       # [ic, ib] x [vb, vc]
    w = 2 * mp.pi * 1000
    ycin = mp.mpc(0, 1) * w * mp.mpf("1e-5")
    # nudos b, c (la entrada es la fuente de 1 mV):
    # b: ycin·(vb − vin) + vb/RB + ib = 0 ; c: vc/RC + ic = 0
    A = mp.matrix([[ycin + 1 / mp.mpf(1e6) + J[1][0], J[1][1]],
                   [J[0][0], 1 / mp.mpf(4700) + J[0][1]]])
    x = mp.lu_solve(A, mp.matrix([ycin * mp.mpf("0.001"), 0]))
    vcac = _polar_a_mpc(inf.tensiones["c"])
    assert abs(vcac - x[1]) < mp.mpf("1e-12") * abs(x[1]), (vcac, x[1])
    assert abs(vcac) > mp.mpf("0.1")          # ganancia ≈ −gm·RC, cientos de veces


def test_antes_se_rehusaba_ahora_la_traza_dice_numerico_y_pequena_senal():
    inf = solve_fasorial(_red_diodo(), "1 kHz", "pico", Traza())
    textos = " ".join(p.regla + " " + p.motivo for p in inf.traza.pasos)
    assert "pequeña señal" in textos and "Newton" in textos


def test_varias_frecuencias_con_no_lineales():
    c = Circuit("d2")
    c.add(Component("V1", "V", q("5 V"), {"+": "s", "-": "0"}, {"ac_mag": q("10 mV"), "ac_phase": 0}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "s", "2": "k"}))
    c.add(_diodo("D1", "k", "0"))
    c.add(Component("C1", "C", q("1 uF"), {"1": "k", "2": "0"}))
    c.add(Component("I1", "I", q("0 A"), {"+": "0", "-": "k"}, {"ac_mag": q("1 uA"), "ac_phase": 30}))
    out = solve_fasorial_multi(c, {"V1": "1 kHz", "I1": "3 kHz"})
    assert out.frecuencias == (Decimal(0), Decimal(1000), Decimal(3000))
    # 0 Hz: el punto de trabajo (Lambert W)
    vk0 = 5 - 1000 * _lambert()
    assert abs(mp.mpf(str(out.por_frecuencia[Decimal(0)].tensiones["k"][0])) - vk0) < mp.mpf("1e-14")
    # cada frecuencia como una pequeña señal suelta con solo su fuente
    import dataclasses
    for f, viva in ((Decimal(1000), "V1"), (Decimal(3000), "I1")):
        sub = Circuit("s")
        for x in c.components:
            if x.type in ("V", "I") and x.ref != viva:
                x = dataclasses.replace(x, parameters={})
            sub.add(x)
        sola = solve_fasorial(sub, f"{f} Hz", "pico", Traza())
        a = _polar_a_mpc(out.por_frecuencia[f].tensiones["k"])
        b = _polar_a_mpc(sola.tensiones["k"])
        assert abs(a - b) < mp.mpf("1e-30") * abs(b)
    with pytest.raises(EntradaInvalida, match="L10"):
        c2 = Circuit("w")
        for x in c.components:
            if x.ref == "V1":
                x = Component("V1", "V", q("5 V"), x.pins,
                              {"wave": {"type": "sine", "vo": q("5 V"), "va": q("1 V"),
                                        "freq": Decimal(50), "td": Decimal(0)}})
            c2.add(x)
        solve_fasorial_multi(c2, {"I1": "3 kHz"})


# ------------------------------------------------ fuentes sin frecuencia ---- #

def _divisor(onda):
    c = Circuit("div")
    c.add(Component("V1", "V", q("1 V"), {"+": "s", "-": "0"}, {"wave": onda}))
    c.add(Component("R1", "R", q("3 ohm"), {"1": "s", "2": "o"}))
    c.add(Component("R2", "R", q("1 ohm"), {"1": "o", "2": "0"}))
    return c


ONDAS = {
    "sine": {"type": "sine", "vo": q("2 V"), "va": q("3 V"), "freq": D("50"), "td": D("1e-3")},
    "sffm": {"type": "sffm", "vo": q("1 V"), "va": q("2 V"), "fc": D("100"),
             "mdi": Decimal("1.5"), "fs": D("10")},
    "am": {"type": "am", "va": q("2 V"), "oc": Decimal("0.5"), "fm": D("5"),
           "fc": D("40"), "td": D("2e-3")},
    "dc": {"type": "dc"},
}


@pytest.mark.parametrize("nombre", sorted(ONDAS))
def test_fuente_sin_frecuencia_la_onda_la_da_contra_el_evaluador_de_solve_transient(nombre):
    from academic_core.domain.circuits.circuits.transitorio_general import _spec_de
    from academic_core.domain.circuits.math.trig import make_context
    from academic_core.domain.circuits.mna.transient import _wave_value
    c = _divisor(ONDAS[nombre])
    out = solve_fasorial_multi(c, {})
    spec = _spec_de(c.components[0])
    assert not any(n.startswith("_") for f in out.frecuencias
                   for n in out.por_frecuencia[f].tensiones)
    for t in ("0", "0.0123", "0.31", "1.7"):
        fuente = _wave_value(spec, Decimal(1), Decimal(t), make_context())
        esperado = fuente / 4
        got = out.tension("o", Decimal(t))
        assert abs(got - esperado) < Decimal("1e-25"), (nombre, t, got, esperado)
        # y la corriente de la fuente original (con su nombre) en el tiempo
        i = out.corriente("V1", Decimal(t))
        assert abs(i + fuente / 4) < Decimal("1e-25"), (nombre, t, i)


def test_seno_sin_frecuencia_en_un_rc_contra_la_forma_cerrada():
    c = Circuit("rc")
    c.add(Component("V1", "V", q("1 V"), {"+": "s", "-": "0"}, {"wave": ONDAS["sine"]}))
    c.add(Component("R1", "R", q("100 ohm"), {"1": "s", "2": "o"}))
    c.add(Component("C1", "C", q("20 uF"), {"1": "o", "2": "0"}))
    out = solve_fasorial_multi(c, {})
    w = 2 * mp.pi * 50
    H = 1 / (1 + mp.mpc(0, 1) * w * 100 * mp.mpf("2e-5"))
    for t in ("0.004", "0.5"):
        tt = mp.mpf(t)
        v = 2 + 3 * abs(H) * mp.sin(w * (tt - mp.mpf("0.001")) + mp.arg(H))
        assert abs(mp.mpf(str(out.tension("o", Decimal(t)))) - v) < mp.mpf("1e-25")


@pytest.mark.parametrize("onda", [
    {"type": "pulse", "v1": q("0 V"), "v2": q("1 V"), "td": D("0"), "tr": D("1e-3"),
     "tf": D("1e-3"), "width": D("5e-3"), "period": D("20e-3")},
    {"type": "step", "v1": q("0 V"), "v2": q("1 V"), "t0": D("1e-3")},
])
def test_onda_que_no_es_suma_finita_de_senos_se_rehusa_con_motivo(onda):
    with pytest.raises(EntradaInvalida, match="suma finita de senos"):
        solve_fasorial_multi(_divisor(onda), {})


def test_sin_onda_y_sin_frecuencia_se_sigue_rehusando():
    c = _divisor(None)
    c2 = Circuit("x")
    for x in c.components:
        if x.ref == "V1":
            x = Component("V1", "V", q("1 V"), x.pins)
        c2.add(x)
    with pytest.raises(EntradaInvalida, match="sin frecuencia"):
        solve_fasorial_multi(c2, {})
