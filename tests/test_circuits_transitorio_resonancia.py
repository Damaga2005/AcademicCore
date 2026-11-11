# SPDX-License-Identifier: MIT
"""L6 (2026-11-10, decimonovena tanda): el rechazo en falso cerca de una resonancia de Q alto.

Un RLC serie (L = 10 mH, C = 1 µF, f₀ = 1591,549… Hz) excitado a 0,1 % o a 0,003 %
de su resonancia, con Q = 100, 1 000 y 10 000: antes el contraste interno con el
TR de paso fijo se apartaba 4,4·10⁻³ y **se rehusaba una respuesta correcta**.

Oráculo: v_C(t) por residuos a mano en mpmath (los cuatro polos de
V_C(s) = ω/(s² + ω²)·1/(LC·s² + RC·s + 1)); nada del motor.

Además: una respuesta mal (en todo el tramo o solo al final) se sigue rehusando,
porque las dos corridas del TR coinciden entre sí y no con ella.

No prueba: resonancias de Q > 10⁴, tramos largos donde ni la ventana más corta
converge (se rehúsa: sigue fallando cerrado), ni los circuitos con diodos.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction as F

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import transitorio_general as TG
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.circuits.transitorio import (
    EstadoInicial, Tramo, solve_transitorio,
)
from academic_core.domain.circuits.units import parse_quantity as q


@pytest.fixture(autouse=True)
def _precision_mp():
    previo = mp.mp.dps
    mp.mp.dps = 70
    yield
    mp.mp.dps = previo


def _rlc(r: str, f: str) -> Circuit:
    c = Circuit("rlc")
    c.add(Component("V1", "V", q("1 V"), {"+": "n1", "-": "0"},
                    {"wave": {"type": "sine", "vo": q("0 V"), "va": q("1 V"),
                              "freq": Decimal(f)}}))
    c.add(Component("R1", "R", q(r), {"1": "n1", "2": "n2"}))
    c.add(Component("L1", "L", q("10 mH"), {"1": "n2", "2": "n3"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "n3", "2": "0"}))
    return c


def _vc_mano(r_ohm, f, t):
    """v_C(t) por residuos: polos ±jω (régimen) y las dos raíces de LC·s² + RC·s + 1."""
    L, C, R = mp.mpf("0.01"), mp.mpf("1e-6"), mp.mpf(r_ohm)
    w = 2 * mp.pi * mp.mpf(f)
    a, b, c = L * C, R * C, mp.mpf(1)
    disc = mp.sqrt(mp.mpc(b * b - 4 * a * c))
    p1, p2 = (-b + disc) / (2 * a), (-b - disc) / (2 * a)
    polos = [mp.mpc(0, w), mp.mpc(0, -w), p1, p2]

    def residuo(p):
        num = w * mp.exp(p * t)
        den = mp.mpf(1)
        for o in polos:
            if o != p:
                den *= (p - o)
        return num / (a * den)
    return sum(residuo(p) for p in polos).real


CASOS = [("1 ohm", "1", "1590"),        # Q = 100, a 0,1 %
         ("0.1 ohm", "0.1", "1590"),    # Q = 1 000
         ("0.1 ohm", "0.1", "1591.5"),  # Q = 1 000, a 0,003 %
         ("0.01 ohm", "0.01", "1591.5")]  # Q = 10 000


@pytest.mark.parametrize("r, r_ohm, f", CASOS)
def test_cerca_de_la_resonancia_ya_no_se_rehusa_y_cuadra_con_los_residuos(r, r_ohm, f):
    tz = Traza()
    sol = solve_transitorio([Tramo(_rlc(r, f), F(0), None)], "C1",
                            EstadoInicial("valores", valores={"C1": F(0), "L1": F(0)}), tz)
    assert any("Richardson" in (p.motivo or "") for p in tz.pasos), "el camino nuevo no se usó"
    for t in ("0.0001", "0.001", "0.00629", "0.05", "0.5"):
        esperado = _vc_mano(r_ohm, f, mp.mpf(t))
        got = mp.mpf(str(sol.evalua(Decimal(t))))
        # el pico crece hasta Q: tolerancia relativa a max(1, |v|)
        assert abs(got - esperado) < mp.mpf(10) ** -38 * max(1, abs(esperado)), (t, got, esperado)


def test_con_final_tampoco_se_rehusa():
    sol = solve_transitorio([Tramo(_rlc("0.1 ohm", "1591.5"), F(0), F(1, 2))], "C1",
                            EstadoInicial("valores", valores={"C1": F(0), "L1": F(0)}), Traza())
    esperado = _vc_mano("0.1", "1591.5", mp.mpf("0.3"))
    assert abs(mp.mpf(str(sol.evalua(Decimal("0.3")))) - esperado) < mp.mpf(10) ** -38 * abs(esperado)


# --------------------------------------------------------------------------- #
# El contraste sigue fallando cerrado
# --------------------------------------------------------------------------- #

def _contraste(evalua, dur="0.00629", pasos_min=1500, traza=None):
    return TG.contrasta_numerico(
        _rlc("0.1 ohm", "1590"), Decimal(0), Decimal(dur),
        {"C1": Decimal(0), "L1": Decimal(0)}, "C1", evalua, Traza() if traza is None else traza, "prueba",
        pasos_min=pasos_min)


def _exacta(t):
    with mp.workdps(40):
        return Decimal(mp.nstr(_vc_mano("0.1", "1590", mp.mpf(str(t))), 35))


def test_la_respuesta_buena_pasa_por_richardson():
    tz = Traza()
    assert _contraste(_exacta, traza=tz) is True
    assert "Richardson" in tz.pasos[-1].motivo


def test_una_respuesta_mal_en_todo_el_tramo_se_rehusa():
    with pytest.raises(InvarianteRota, match="coincide consigo mismo"):
        _contraste(lambda t: _exacta(t) * Decimal("1.03"))


def test_una_respuesta_mal_solo_al_final_se_rehusa():
    """La ventana corta no la salva: el TR ha convergido y no cuadra con ella."""
    def torcida(t):
        x = _exacta(t)
        return x * Decimal("1.03") if t > Decimal("0.004") else x
    with pytest.raises(InvarianteRota, match="coincide consigo mismo"):
        _contraste(torcida)


def test_una_respuesta_con_el_error_de_fase_del_tr_no_cuela():
    """Una respuesta desfasada como el propio TR grueso (que baja al doblar pasos
    pero no como h²) no se da por buena: Richardson no cuadra con ella."""
    def desfasada(t):
        return _exacta(t + Decimal("3e-7"))
    with pytest.raises(InvarianteRota):
        _contraste(desfasada)


def test_ventana_parcial_si_el_numerico_no_converge(monkeypatch):
    """Si el TR no converge en el tramo entero (se inyecta un error que crece como
    t⁴ y no baja al doblar pasos), se contrasta el principio y la traza lo dice."""
    from academic_core.domain.circuits.mna import transient as MT
    real = MT.solve_transient

    def sucio(circ, cfg, **kw):
        num = real(circ, cfg, **kw)
        if kw:
            return num          # la sonda BE interna del arranque de TR
        tray = num.node_trajectory("n3")

        class _Sucio:
            status = num.status
            times = num.times

            def node_trajectory(self, n):
                if n != "n3":
                    return num.node_trajectory(n)
                h = float(cfg.h_init)
                # un error que NO baja con el paso y crece con t: numérico sin converger
                return tuple(x + Decimal(repr(8e7 * float(t) ** 4 * (1 + 2e3 * h)))
                             for x, t in zip(tray, num.times))

            def inductor_current(self, r):
                return num.inductor_current(r)
        return _Sucio()
    monkeypatch.setattr(MT, "solve_transient", sucio)
    tz = Traza()
    assert _contraste(_exacta, traza=tz) is True
    assert any("parcial" in p.regla for p in tz.pasos)
