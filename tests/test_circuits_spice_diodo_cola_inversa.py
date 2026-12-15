# SPDX-License-Identifier: MIT
"""Región inversa de ngspice en el diodo importado de SPICE (`RevTail`, 2026-12-11).

Oráculo: **ngspice real**. Medido en barridos de ngspice 42, con error relativo ~1e-14:
- para −3·N·Vt ≤ V se usa Shockley (con ISR e IKF si los hay);
- por debajo, I = −Is·(1 + a³), con a = 3·N·Vt/(e·V);
- en ruptura (V < −xbv) solo −Is·e^{−(xbv+V)/(NBV·Vt)}.

Antes el motor usaba la exponencial pura en inversa: la diferencia es ≤ Is, y solo se ve en
circuitos de pA. Es opcional en el motor: la importación SPICE lo activa; los diodos del editor,
sin `RevTail`, siguen con la exponencial pura.

Se comparan las corrientes de un barrido de −8 a 0 V (inversa y ruptura) y las tensiones de nudo
de circuitos de alta impedancia, con `gmin=1e-30` en ngspice (el motor no tiene GMIN; con el de
defecto, 1e-12 S, manda GMIN con R = 1 GΩ). Residuo medido ≤ 5e-12 V; tolerancia 1e-9 V.
No prueba todo el modelo: valida estos casos.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
from decimal import Decimal as D
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuit import Component
from academic_core.domain.circuits.circuits.spice_modelos import _q, aplica
from academic_core.domain.circuits.math.trig import make_context
from academic_core.domain.circuits.mna import diode as DI

sys.path.insert(0, str(Path(__file__).parent))
from test_circuits_spice_temperatura import _lab, _ngspice  # noqa: E402

_ng = pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado")

CASOS = {  # (V1, R1, modelo)
    "inversa_1g": ("-5", "1g", "IS=1e-12"),
    "cerca_del_umbral_n2": ("-0.2", "10g", "IS=1e-9 N=2"),
    "ruptura": ("-20", "1k", "IS=1e-14 BV=5"),
    "ruptura_ibv_pequena": ("-6", "1meg", "IS=1e-12 BV=5 IBV=1u"),
    "inversa_con_isr": ("-1", "1g", "IS=1e-12 ISR=1e-10"),
}


@_ng
@pytest.mark.external
@pytest.mark.parametrize("caso", sorted(CASOS))
def test_circuito_de_alta_impedancia_coincide_con_ngspice(caso):
    v, r, m = CASOS[caso]
    net = f"t\nV1 a 0 {v}\nR1 a b {r}\nD1 b 0 DM\n.model DM D({m})\n.options gmin=1e-30\n.end"
    lab, _inf = _lab(net)
    ng = _ngspice(net, ["b"])
    assert abs(lab["b"] - ng["b"]) < 1e-9, (caso, lab["b"], ng["b"])


def _diodo(crudos):
    p, _s, _av = aplica("D", "D1", {"tipo": "D", "params": crudos}, {})
    comp = Component(ref="D1", type="D", value=None, pins={"A": "a", "K": "k"}, parameters=p)
    if "kind" in p:
        return DI.extract_diode_variant_params(comp), True
    return DI.extract_diode_params(comp), False


@_ng
@pytest.mark.external
@pytest.mark.parametrize("modelo", ["IS=1e-14 N=1.3 BV=5 IBV=1m NBV=2", "IS=1e-12", "IS=1e-9 N=2"])
def test_corriente_del_barrido_inverso_coincide_con_ngspice(modelo):
    crudos = dict(re.findall(r"(\w+)=(\S+)", modelo))
    net = (f"t\nV1 a 0 0\nD1 a 0 DM\n.model DM D({modelo})\n.options gmin=1e-30\n.control\n"
           "set numdgt=15\ndc V1 -8 -0.05 0.05\nprint i(V1)\n.endc\n.end\n")
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "c.cir").write_text(net, encoding="utf-8")
        exe = shutil.which("ngspice_con") or shutil.which("ngspice")
        out = subprocess.run([exe, "-b", "c.cir"], capture_output=True, text=True,
                             timeout=60, cwd=d, check=False).stdout
    filas = re.findall(r"^\d+\s+(\S+)\s+(\S+)\s*$", out, re.MULTILINE)
    assert len(filas) > 100, out
    p, variante = _diodo(crudos)
    ctx = make_context()
    for v, i in filas:
        v, i_ng = D(v), -D(i)
        i_lab = DI.variant_current(v, p, ctx) if variante else DI.shockley_current(v, p, ctx)
        # 2e-8 relativo: con ngspice 42 se midio ~1e-14; el 47 desplaza la
        # constante de la cola ~6e-9 (medido en el barrido a -7.95 V)
        assert abs(i_lab - i_ng) <= D("2e-8") * abs(i_ng), (v, i_lab, i_ng)


def _p(**kw):
    return DI.DiodeParams(D("1e-12"), D("1.5"), D("0.025"), RevTail=D(1), **kw)


@pytest.mark.parametrize("vd", [D("-0.2"), D("-1"), D("-7")])
def test_conductancia_de_la_cola_contra_diferencias_finitas(vd):
    ctx = make_context()
    p = _p()
    h = D("1e-9")
    fd = (DI.shockley_current(vd + h, p, ctx) - DI.shockley_current(vd - h, p, ctx)) / (2 * h)
    g = DI.shockley_conductance(vd, p, ctx)
    assert abs(fd - g) <= D("1e-6") * abs(g), (fd, g)


def test_la_cola_empalma_con_la_exponencial_en_menos_3_n_vt():
    ctx = make_context()
    p, sin = _p(), DI.DiodeParams(D("1e-12"), D("1.5"), D("0.025"))
    u = D(-3) * p.n * p.Vt
    e = D("1e-12")
    assert abs(DI.shockley_current(u - e, p, ctx) - DI.shockley_current(u + e, p, ctx)) < D("1e-22")
    # por encima del umbral es idéntica a la exponencial pura
    assert DI.shockley_current(u + e, p, ctx) == DI.shockley_current(u + e, sin, ctx)
    # y por debajo se aleja hacia −Is (la exponencial pura tiende a −Is antes)
    assert DI.shockley_current(D(-1), p, ctx) != DI.shockley_current(D(-1), sin, ctx)


def test_ruptura_en_modo_cola_solo_tiene_el_termino_de_ruptura():
    p, _v = _diodo({"IS": "1e-14", "BV": "5"})
    ctx = make_context()
    v = D(-6)
    nzv = p.nz * p.Vt
    esperado = -p.Iz * (-(v + p.Vz) / nzv).exp()
    assert abs(DI.variant_current(v, p, ctx) - esperado) < D("1e-25") * abs(esperado)
    h = D("1e-9")
    fd = (DI.variant_current(v + h, p, ctx) - DI.variant_current(v - h, p, ctx)) / (2 * h)
    g = DI.variant_conductance(v, p, ctx)
    assert abs(fd - g) <= D("1e-6") * abs(g)


def test_revtail_solo_admite_1_y_la_importacion_lo_activa():
    from academic_core.domain.circuits.mna.errors import InvalidCircuitError
    base = {"Is": _q(D("1e-14"), "A"), "n": _q(D(1), "1"), "Vt": _q(D("0.025"), "V")}
    with pytest.raises(InvalidCircuitError):
        DI.extract_diode_params(Component(ref="D1", type="D", value=None,
                                          pins={"A": "a", "K": "k"},
                                          parameters={**base, "RevTail": _q(D(2), "1")}))
    p, _v = _diodo({"IS": "1e-14"})
    assert p.RevTail == 1


def test_sensibilidad_en_la_cola():
    # hasta el 2026-12-11 fallaba cerrado en la cola; ahora dI/dIs = -(1 + a^3) allí
    # (contraste en test_circuits_sensibilidad_diodo_ngspice.py)
    from academic_core.domain.circuits.mna import sensitivity as S
    ctx = make_context()
    p = _p()
    a = 3 * p.n * p.Vt / (D(-1) * ctx.exp(D(1)))
    assert abs(S._diode_partial("Is", D(-1), p, ctx) + (1 + a ** 3)) < D("1e-25")  # la cuenta de la prueba va a 28 cifras
    assert S._diode_partial("Is", D("0.5"), _p(), ctx) == S._diode_partial(
        "Is", D("0.5"), DI.DiodeParams(D("1e-12"), D("1.5"), D("0.025")), ctx)
