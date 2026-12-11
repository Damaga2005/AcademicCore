# SPDX-License-Identifier: MIT
"""Rodilla de alta inyección del diodo (`IKF`, alias `IK`, de ngspice) en el motor (2026-12-10).

Oráculo: **ngspice real**. Antes la importación solo avisaba de `IKF`. Ahora el motor tiene
`Ikf` opcional: I = Ib/(1 + √(Ib/Ikf)) para Ib > 0. Se comparan las tensiones de nudo con N ≠ 1,
AREA, RS, ruptura y `.temp`. Además: conductancia contra diferencias finitas, rechazos, exportación
y fallo cerrado de la sensibilidad. No prueba todo el modelo: valida estos casos.

El mismo día se midió que ngspice 42 usa kT/q con las constantes CODATA 2014
(`spice_modelos.VT_TNOM`). Con ellas el residuo medido es ≤ 3e-11 V; la tolerancia es 1e-8 V.
"""
from __future__ import annotations

import shutil
import sys
from decimal import Decimal as D
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.circuits.spice_modelos import VT_TNOM, EntradaInvalida, aplica
from academic_core.domain.circuits.math.trig import make_context
from academic_core.domain.circuits.mna import diode as DI

sys.path.insert(0, str(Path(__file__).parent))
from test_circuits_spice_temperatura import _lab, _ngspice  # noqa: E402

_ng = pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado")

CASOS = {  # (V1, R1, modelo, instancia, cola)
    "ikf_1m": ("5", "100", "IKF=1m", "", ""),
    "ikf_10m": ("5", "100", "IKF=10m", "", ""),
    "ikf_n15": ("2", "10", "IKF=5m N=1.5", "", ""),
    "ik_alias_area": ("5", "100", "IK=1m", " area=2", ""),
    "ikf_rs": ("5", "100", "IKF=1m RS=10", "", ""),
    "ikf_ruptura": ("-10", "1k", "IKF=1m BV=5", "", ""),
    "ikf_temp_100": ("5", "100", "IKF=1m", "", "\n.temp 100"),
    "sin_ikf": ("5", "100", "", "", ""),
}


def _net(caso):
    v, r, m, inst, cola = CASOS[caso]
    return f"t\nV1 a 0 {v}\nR1 a b {r}\nD1 b 0 DM{inst}\n.model DM D(IS=1e-14 {m}){cola}\n.end"


@_ng
@pytest.mark.external
@pytest.mark.parametrize("caso", sorted(CASOS))
def test_punto_de_trabajo_coincide_con_ngspice(caso):
    net = _net(caso)
    lab, inf = _lab(net)
    ng = _ngspice(net, ["b"])
    assert abs(lab["b"] - ng["b"]) < 1e-8, (caso, lab["b"], ng["b"])
    assert not any("IKF" in a or "IK " in a for a in inf.avisos), inf.avisos


@_ng
@pytest.mark.external
def test_lo_exportado_con_ikf_simula_igual_en_ngspice():
    net = _net("ikf_rs")
    c, _ = SP.parse_spice(net)
    texto = SP.genera_spice(c)
    assert "IKF=" in texto.upper()
    a, b = _ngspice(net, ["b"]), _ngspice(texto, ["b"])
    assert abs(a["b"] - b["b"]) < 1e-8, (a, b, texto)


def test_vt_de_la_importacion_es_el_medido_en_ngspice():
    # 0,02586491700 V: invertido de V e I impresos por ngspice 42 con 15 cifras (diodo sin IKF)
    assert abs(VT_TNOM - D("0.0258649170071574")) < D("1e-15")


@pytest.mark.parametrize("vd", [D("-0.3"), D("0.3"), D("0.6"), D("0.75"), D("0.9")])
@pytest.mark.parametrize("ikf", [D("1e-6"), D("1e-3"), D("1")])
def test_conductancia_contra_diferencias_finitas(vd, ikf):
    ctx = make_context()
    p = DI.DiodeParams(D("1e-14"), D("1.2"), D("0.025"), ikf)
    h = D("1e-9")
    fd = (DI.shockley_current(vd + h, p, ctx) - DI.shockley_current(vd - h, p, ctx)) / (2 * h)
    g = DI.shockley_conductance(vd, p, ctx)
    # 1e-6 relativo: error O(h²) de la diferencia central
    assert abs(fd - g) <= D("1e-6") * (abs(g) + D("1e-30")), (fd, g)


def test_limites_de_la_rodilla():
    ctx = make_context()
    sin = DI.DiodeParams(D("1e-14"), D(1), D("0.025"))
    con = DI.DiodeParams(D("1e-14"), D(1), D("0.025"), D("1e-3"))
    # baja inyección: igual que sin rodilla salvo el factor 1/(1+√(Ib/Ikf)) ≈ 1 − √(Ib/Ikf)
    ib = DI.shockley_current(D("0.1"), sin, ctx)
    rel = 1 - DI.shockley_current(D("0.1"), con, ctx) / ib
    assert abs(rel / (ib / D("1e-3")).sqrt() - 1) < D("1e-4")
    # alta inyección: I → √(Ib·Ikf), la pendiente pasa a 2·n·Vt por década·ln10
    ib = DI.shockley_current(D("1.2"), sin, ctx)
    assert abs(DI.shockley_current(D("1.2"), con, ctx) / (ib * D("1e-3")).sqrt() - 1) < D("1e-3")
    # inversa: sin cambio
    assert DI.shockley_current(D("-1"), con, ctx) == DI.shockley_current(D("-1"), sin, ctx)


def test_variante_zener_hereda_la_rodilla_solo_en_directa():
    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.circuits.spice_modelos import _q
    base = {"kind": "ZENER", "Is": _q(D("1e-14"), "A"), "n": _q(D(1), "1"),
            "Vt": _q(D("0.025"), "V"), "Vz": _q(D("5"), "V"), "nz": _q(D(1), "1"),
            "Iz": _q(D("1e-14"), "A")}
    ctx = make_context()
    mk = lambda **e: DI.extract_diode_variant_params(Component(  # noqa: E731
        ref="D1", type="D", value=None, pins={"A": "a", "K": "k"}, parameters={**base, **e}))
    sin, con = mk(), mk(Ikf=_q(D("1e-3"), "A"))
    assert DI.variant_current(D("0.9"), con, ctx) < DI.variant_current(D("0.9"), sin, ctx)
    assert DI.variant_current(D("-5.5"), con, ctx) == DI.variant_current(D("-5.5"), sin, ctx)


def test_extraccion_rechaza_ikf_malo():
    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.circuits.spice_modelos import _q
    from academic_core.domain.circuits.mna.errors import InvalidCircuitError
    base = {"Is": _q(D("1e-14"), "A"), "n": _q(D(1), "1"), "Vt": _q(D("0.025"), "V")}
    for malo in (_q(D(0), "A"), _q(D(-1), "A"), _q(D(1), "V")):
        with pytest.raises(InvalidCircuitError):
            DI.extract_diode_params(Component(ref="D1", type="D", value=None,
                                              pins={"A": "a", "K": "k"},
                                              parameters={**base, "Ikf": malo}))


def test_tarjeta_ikf_area_alias_y_rechazos():
    p, _s, av = aplica("D", "D1", {"tipo": "D", "params": {"IKF": "2m"}}, {"AREA": "3"})
    assert p["Ikf"].to_base() == D("6e-3") and not av
    p, _s, _av = aplica("D", "D1", {"tipo": "D", "params": {"IKF": "0"}}, {})
    assert "Ikf" not in p  # 0 = sin rodilla, como ngspice
    for malo in ({"IKF": "-1m"}, {"IKF": "1m", "IK": "2m"}):
        with pytest.raises(EntradaInvalida):
            aplica("D", "D1", {"tipo": "D", "params": malo}, {})


def test_sensibilidad_con_ikf_ya_no_se_rechaza():
    # hasta el 2026-12-11 fallaba cerrado; contraste en test_circuits_sensibilidad_diodo_ngspice.py
    from academic_core.domain.circuits.mna import sensitivity as S
    ctx = make_context()
    con = S._diode_partial("Is", D("0.7"), DI.DiodeParams(D("1e-14"), D(1), D("0.025"), D("1e-3")),
                           ctx)
    sin = S._diode_partial("Is", D("0.7"), DI.DiodeParams(D("1e-14"), D(1), D("0.025")), ctx)
    assert 0 < con < sin  # la rodilla reduce la sensibilidad a Is
