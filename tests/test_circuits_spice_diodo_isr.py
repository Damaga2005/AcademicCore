# SPDX-License-Identifier: MIT
"""Corriente de recombinación del diodo (`ISR`, `NR`, `VJ`, `M` de ngspice) en el motor (2026-12-10).

Oráculo: **ngspice real**. La fórmula se identificó en barridos de ngspice 42, con error relativo
~1e-13:

    I = K·(Is(e^{V/(N·Vt)} − 1) + ISR(e^{V/(NR·Vt)} − 1)·((1 − V/VJ)² + 0,005)^{M/2})

con la rodilla IKF (K) sobre la suma. El término ISR solo se aplica para V ≥ −3·N·Vt; por
debajo, ngspice pasa a su cola inversa sin él (salto de ~ISR, reproducido a propósito).

Se comparan las corrientes del barrido I(V) de ngspice, punto a punto, y las tensiones de nudo de
8 circuitos (NR, VJ/M y sus alias, IKF, AREA, ruptura). Además: conductancia contra diferencias
finitas, umbral, rechazos, exportación, `.temp` (12 casos) y fallo cerrado de la sensibilidad. No prueba
todo el modelo: valida estos casos.

Residuo medido en los circuitos ≤ 5e-8 V; es GMIN × R (1e-12 S·V·R, con R hasta 1 MΩ).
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

from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.circuits.spice_modelos import VT_TNOM, EntradaInvalida, aplica
from academic_core.domain.circuits.math.trig import make_context
from academic_core.domain.circuits.mna import diode as DI

sys.path.insert(0, str(Path(__file__).parent))
from test_circuits_spice_temperatura import _lab, _ngspice  # noqa: E402

_ng = pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado")

CASOS = {  # (V1, R1, modelo, instancia)
    "isr": ("1", "100k", "ISR=1e-10", ""),
    "isr_nr3": ("0.5", "10k", "ISR=1e-9 NR=3", ""),
    "isr_vj_m": ("1", "100k", "ISR=1e-10 VJ=0.7 M=0.33", ""),
    "isr_alias_pb_mj": ("1", "100k", "ISR=1e-10 PB=0.6 MJ=0.4", ""),
    "isr_ikf": ("5", "100", "ISR=1e-10 IKF=1m", ""),
    "isr_area": ("1", "100k", "ISR=1e-10", " area=3"),
    "isr_inversa_cerca_de_0": ("-0.05", "1meg", "ISR=1e-9", ""),
    "isr_ruptura": ("-10", "1k", "ISR=1e-10 BV=5", ""),
}


def _net(caso):
    v, r, m, inst = CASOS[caso]
    return f"t\nV1 a 0 {v}\nR1 a b {r}\nD1 b 0 DM{inst}\n.model DM D(IS=1e-14 {m})\n.end"


@_ng
@pytest.mark.external
@pytest.mark.parametrize("caso", sorted(CASOS))
def test_punto_de_trabajo_coincide_con_ngspice(caso):
    net = _net(caso)
    lab, inf = _lab(net)
    ng = _ngspice(net, ["b"])
    # 1e-7 V: residuo medido ≤ 5e-8 V = GMIN·|V|·R de ngspice con R = 1 MΩ
    assert abs(lab["b"] - ng["b"]) < 1e-7, (caso, lab["b"], ng["b"])
    assert not any("ISR" in a or "desconocid" in a for a in inf.avisos), inf.avisos


MODELOS_BARRIDO = ["ISR=1e-10", "ISR=1e-10 NR=3", "ISR=1e-10 VJ=0.7 M=0.33", "ISR=1e-10 IKF=1m",
                   "ISR=1e-10 N=1.5"]


def _barrido_ngspice(modelo):
    net = (f"t\nV1 a 0 0\nD1 a 0 DM\n.model DM D(IS=1e-14 {modelo})\n.options gmin=1e-30\n"
           ".control\nset numdgt=15\ndc V1 -0.3 0.9 0.025\nprint i(V1)\n.endc\n.end\n")
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "c.cir").write_text(net, encoding="utf-8")
        exe = shutil.which("ngspice_con") or shutil.which("ngspice")
        out = subprocess.run([exe, "-b", "c.cir"], capture_output=True, text=True,
                             timeout=60, cwd=d, check=False).stdout
    filas = re.findall(r"^\d+\s+(\S+)\s+(\S+)\s*$", out, re.MULTILINE)
    assert len(filas) > 40, out
    return [(D(v), -D(i)) for v, i in filas]


@_ng
@pytest.mark.external
@pytest.mark.parametrize("modelo", MODELOS_BARRIDO)
def test_corriente_del_barrido_coincide_con_ngspice(modelo):
    p_sp, _s, _av = aplica("D", "D1", {"tipo": "D", "params": dict(
        re.findall(r"(\w+)=(\S+)", f"IS=1e-14 {modelo}"))}, {})
    comp_params = {k: v for k, v in p_sp.items()}
    from academic_core.domain.circuits.circuit import Component
    p = DI.extract_diode_params(Component(ref="D1", type="D", value=None,
                                          pins={"A": "a", "K": "k"}, parameters=comp_params))
    ctx = make_context()
    umbral = -3 * p.n * p.Vt
    for v, i_ng in _barrido_ngspice(modelo):
        i = DI.shockley_current(v, p, ctx)
        if v < umbral:
            # cola inversa de ngspice (−Is·(1 + (3·N·Vt/(e·V))³)), no modelada: |ΔI| ≤ Is
            assert abs(i - i_ng) <= D("1e-14"), (v, i, i_ng)
        else:
            # 1e-9 relativo + 1e-24 A absoluto: lo medido es ~1e-13 relativo
            assert abs(i - i_ng) <= D("1e-9") * abs(i_ng) + D("1e-24"), (v, i, i_ng)


@_ng
@pytest.mark.external
def test_lo_exportado_con_isr_simula_igual_en_ngspice():
    net = _net("isr_vj_m")
    c, _ = SP.parse_spice(net)
    texto = SP.genera_spice(c)
    assert "ISR=" in texto.upper()
    a, b = _ngspice(net, ["b"]), _ngspice(texto, ["b"])
    assert abs(a["b"] - b["b"]) < 1e-9, (a, b, texto)


def _p(**kw):
    base = dict(Is=D("1e-14"), n=D("1.2"), Vt=D("0.025"), Isr=D("1e-10"), Nr=D(2), Vj=D("0.8"),
                M=D("0.4"))
    base.update(kw)
    return DI.DiodeParams(**base)


@pytest.mark.parametrize("vd", [D("-0.05"), D("0.1"), D("0.4"), D("0.7"), D("0.79"), D("0.9")])
@pytest.mark.parametrize("ikf", [None, D("1e-3")])
def test_conductancia_contra_diferencias_finitas(vd, ikf):
    ctx = make_context()
    p = _p(Ikf=ikf)
    h = D("1e-9")
    fd = (DI.shockley_current(vd + h, p, ctx) - DI.shockley_current(vd - h, p, ctx)) / (2 * h)
    g = DI.shockley_conductance(vd, p, ctx)
    assert abs(fd - g) <= D("1e-6") * (abs(g) + D("1e-30")), (fd, g)


def test_umbral_de_ngspice_en_menos_3_n_vt():
    ctx = make_context()
    p = _p()
    sin = DI.DiodeParams(D("1e-14"), D("1.2"), D("0.025"))
    u = -3 * p.n * p.Vt
    e = D("1e-9")
    assert DI.shockley_current(u - e, p, ctx) == DI.shockley_current(u - e, sin, ctx)
    salto = DI.shockley_current(u + e, p, ctx) - DI.shockley_current(u + e, sin, ctx)
    assert salto < -D("5e-11")  # el término ISR (negativo) entra justo en el umbral


def test_extraccion_exige_los_cuatro_y_positivos():
    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.circuits.spice_modelos import _q
    from academic_core.domain.circuits.mna.errors import InvalidCircuitError
    base = {"Is": _q(D("1e-14"), "A"), "n": _q(D(1), "1"), "Vt": _q(D("0.025"), "V")}
    rec = {"Isr": _q(D("1e-10"), "A"), "Nr": _q(D(2), "1"), "Vj": _q(D(1), "V"),
           "M": _q(D("0.5"), "1")}
    mk = lambda e: Component(ref="D1", type="D", value=None,  # noqa: E731
                             pins={"A": "a", "K": "k"}, parameters={**base, **e})
    assert DI.extract_diode_params(mk(rec)).Isr == D("1e-10")
    for malo in ({"Isr": rec["Isr"]}, {**rec, "Nr": _q(D(0), "1")},
                 {**rec, "Vj": _q(D(-1), "V")}, {**rec, "M": _q(D(1), "V")}):
        with pytest.raises(InvalidCircuitError):
            DI.extract_diode_params(mk(malo))


def test_tarjeta_isr_defectos_alias_y_rechazos():
    p, _s, av = aplica("D", "D1", {"tipo": "D", "params": {"ISR": "1e-10"}}, {"AREA": "2"})
    assert p["Isr"].to_base() == D("2e-10") and p["Nr"].to_base() == 2
    assert p["Vj"].to_base() == 1 and p["M"].to_base() == D("0.5")
    p, _s, _av = aplica("D", "D1", {"tipo": "D", "params": {"ISR": "0"}}, {})
    assert "Isr" not in p
    for malo in ({"ISR": "-1"}, {"ISR": "1e-10", "VJ": "0.7", "PB": "0.8"},
                 {"ISR": "1e-10", "M": "0.3", "MJ": "0.4"}, {"ISR": "1e-10", "NR": "0"}):
        with pytest.raises(EntradaInvalida):
            aplica("D", "D1", {"tipo": "D", "params": malo}, {})
    assert VT_TNOM > 0


TEMPS = {f"{t}_{e}": (t, m) for t in ("-40", "85", "150") for e, m in (
    ("defecto", "ISR=1e-10"), ("nr3_vj_m", "ISR=1e-9 NR=3 VJ=0.7 M=0.33"),
    ("eg_xti", "ISR=1e-10 EG=1.2 XTI=2"), ("tnom50", "ISR=1e-10 TNOM=50"))}


@_ng
@pytest.mark.external
@pytest.mark.parametrize("caso", sorted(TEMPS))
def test_temperatura_con_isr_coincide_con_ngspice(caso):
    # ISR(T) como Is(T) con NR en vez de N; VJ(T) con Eg(T) y pbfact, como PHI(T) del MOS
    t, m = TEMPS[caso]
    net = f"t\nV1 a 0 0.5\nR1 a b 100k\nD1 b 0 DM\n.model DM D(IS=1e-16 {m})\n.temp {t}\n.end"
    lab, _inf = _lab(net)
    ng = _ngspice(net, ["b"])
    # 1e-7 V: residuo medido ≤ 5e-8 V (GMIN·V·R con R = 100 kΩ)
    assert abs(lab["b"] - ng["b"]) < 1e-7, (caso, lab["b"], ng["b"])


def test_sensibilidad_con_isr_ya_no_se_rechaza():
    # hasta el 2026-12-11 fallaba cerrado; las derivadas analíticas se contrastan con
    # diferencias finitas del motor y de ngspice en test_circuits_sensibilidad_diodo_ngspice.py
    from academic_core.domain.circuits.mna import sensitivity as S
    d = S._diode_partial("Is", D("0.7"), _p(), make_context())
    assert d.is_finite() and d > 0
