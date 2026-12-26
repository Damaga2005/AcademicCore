"""Sensibilidad de continua del diodo con Ikf, Isr/Nr/Vj/M y la cola inversa (2026-12-11).

Hasta ahora ``solve_dc_sensitivity`` rechazaba (fallo cerrado) cualquier diodo con ``Ikf`` o
``Isr`` y cualquier punto en la región inversa de ngspice (``RevTail``). Como todo diodo
importado de SPICE lleva ``RevTail``, una sensibilidad en inversa de un diodo importado
fallaba siempre. Las derivadas parciales ``dI/dp`` de esas ramas son ahora analíticas
(``sensitivity._shockley_partial``).

Evidencia, de dos fuentes distintas de la derivada analítica:

1. diferencias finitas centradas del **propio motor** (se vuelve a resolver el punto con el
   parámetro perturbado ±h·p, h = 1e-6); tolerancia 1e-6 relativa sobre la derivada
   normalizada, porque el error de truncamiento es O(h²) ≈ 1e-12 y el de Newton, menor;
2. diferencias finitas centradas de **ngspice 42** (se perturba el parámetro de la tarjeta
   ``.model``, h = 1e-3); tolerancia 2e-4 relativa: el truncamiento es O(h²) ≈ 1e-6 y
   ngspice imprime 15 cifras con ``reltol = 1e-9``. En la cola inversa R1 es de 0,1-1 GΩ para
   que la caída en R1 (~1 V) haga medible el cambio; con 1 MΩ el cambio era ~1e-12 V sobre
   5 V, en el límite de resolución de ngspice (medido: 0,2 % de diferencia).

Las diferencias finitas solo están en la prueba: el motor no las usa
(``finite_differences_in_production = False``). Un acuerdo en estos circuitos no demuestra
la derivada en todo el dominio; los puntos de cambio de rama (V = -3·n·Vt, V = -Vz, I = 0
con la rodilla) no tienen derivada y no se prueban.
"""
from __future__ import annotations

import shutil
import sys
from dataclasses import replace
from decimal import Decimal as D
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from academic_core.domain.circuits.circuit import Circuit, Component  # noqa: E402
from academic_core.domain.circuits.circuits import spice as SP  # noqa: E402
from academic_core.domain.circuits.math.trig import make_context  # noqa: E402
from academic_core.domain.circuits.mna import diode as DI  # noqa: E402
from academic_core.domain.circuits.mna import sensitivity as S  # noqa: E402
from academic_core.domain.circuits.mna.analysis import (  # noqa: E402
    OBS_NODE_VOLTAGE, ObservableSpec, ParamAddress)
from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc  # noqa: E402
from academic_core.domain.circuits.units import Quantity  # noqa: E402
from test_circuits_spice_temperatura import _ngspice  # noqa: E402

_ng = pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado")


def _version_ngspice() -> int:
    import re
    import subprocess
    salida = subprocess.run(["ngspice", "--version"], capture_output=True, text=True, timeout=30).stdout
    m = re.search(r"ngspice-(\d+)", salida)
    return int(m[1]) if m else 0


# nombre -> (V1, R1, tarjeta .model, parámetros del motor, parámetros comparables con ngspice)
CASOS = {
    "ikf_directa": ("0.9", "100", "IS=1e-14 N=1.1 IKF=2m",
                    ("Is", "n", "Vt", "Ikf"), {"Is": "IS", "n": "N", "Ikf": "IKF"}),
    "isr_directa_baja": ("0.5", "100k", "IS=1e-16 N=1 ISR=1e-12 NR=2 VJ=0.8 M=0.4",
                         ("Is", "n", "Vt", "Isr", "Nr", "Vj", "M"),
                         {"Is": "IS", "n": "N", "Isr": "ISR", "Nr": "NR", "Vj": "VJ", "M": "M"}),
    "ikf_isr_directa": ("2", "200", "IS=1e-15 N=1.05 IKF=5m ISR=1e-11 NR=1.8 VJ=0.9 M=0.33",
                        ("Is", "n", "Vt", "Ikf", "Isr", "Nr", "Vj", "M"),
                        {"Is": "IS", "n": "N", "Ikf": "IKF", "Isr": "ISR", "Nr": "NR",
                         "Vj": "VJ", "M": "M"}),
    "isr_inversa_leve": ("-0.03", "1meg", "IS=1e-12 N=1 ISR=1e-9 NR=2 VJ=0.7 M=0.5",
                         ("Is", "n", "Vt", "Isr", "Nr", "Vj", "M"),
                         {"Is": "IS", "n": "N", "Isr": "ISR", "Nr": "NR", "Vj": "VJ", "M": "M"}),
    "cola_inversa": ("-5", "1e9", "IS=1e-9 N=1.3",
                     ("Is", "n", "Vt"), {"Is": "IS", "n": "N"}),
    "cola_inversa_ikf_isr": ("-3", "1e8", "IS=1e-8 N=1.2 IKF=1m ISR=1e-9 NR=2",
                             ("Is", "n", "Vt", "Ikf", "Isr", "Nr"),
                             {"Is": "IS", "n": "N", "Ikf": "IKF", "Isr": "ISR", "Nr": "NR"}),
    # zéner importado: Vz sale de BV/IBV/IS (xbv de ngspice), así que con ngspice solo N
    # es comparable sin rehacer esa cuenta; el resto, con las diferencias del motor
    "zener_ruptura": ("-8", "1k", "IS=1e-14 BV=5.1 IBV=1m",
                      ("Is", "n", "Vt", "Vz", "nz", "Iz"), {}),
    "zener_tramo_cola": ("-3", "1k", "IS=1e-10 N=1.4 BV=5.1 IBV=1m",
                         ("Is", "n", "Vt", "Vz", "nz", "Iz"), {}),
}


def _net(caso: str, extra: str = "") -> str:
    v, r, m, _p, _ng_map = CASOS[caso]
    return f"t\nV1 a 0 {v}\nR1 a b {r}\nD1 b 0 DM\n.model DM D({m}{extra})\n.end"


def _circuito(caso: str) -> Circuit:
    c, inf = SP.parse_spice(_net(caso))
    assert not inf.ignoradas, inf.ignoradas
    return c


def _vb(c: Circuit) -> D:
    r = solve_nonlinear_dc(c)
    assert r.status.name == "CONVERGED", r.status
    return next(nv.voltage.to_base() for nv in r.node_voltages if nv.node == "b")


def _perturbado(c: Circuit, campo: str, factor: D) -> Circuit:
    nuevo = Circuit(c.name)
    for comp in c.components:
        if comp.ref == "D1":
            q = comp.parameters[campo]
            params = dict(comp.parameters)
            params[campo] = Quantity(q.value * factor, q.unit)
            comp = Component(ref=comp.ref, type=comp.type, value=comp.value, pins=dict(comp.pins),
                             parameters=params, metadata=dict(comp.metadata))
        nuevo.add(comp)
    return nuevo


def _sens(c: Circuit, campos) -> dict:
    cfg = S.SensitivityConfig(tuple(ParamAddress("D1", f) for f in campos),
                              (ObservableSpec(OBS_NODE_VOLTAGE, "b"),))
    s = S.solve_dc_sensitivity(c, cfg)
    assert s.status.name == "COMPLETED", (s.status, s.diagnostics)
    sens = s.observables["V(b)"]["sensitivities"] if "V(b)" in s.observables else \
        next(iter(s.observables.values()))["sensitivities"]
    return {f: sens[ParamAddress("D1", f).key]["derivative"] for f in campos}


def _region(c: Circuit) -> str:
    vb = _vb(c)
    d = next(x for x in c.components if x.ref == "D1")
    n, vt = d.parameters["n"].to_base(), d.parameters["Vt"].to_base()
    return "cola" if vb < -3 * n * vt else ("inversa" if vb < 0 else "directa")


def test_los_casos_cubren_cada_rama():
    # las regiones se miden, no se suponen: si un caso cambiase de rama, la prueba lo diría
    regiones = {k: _region(_circuito(k)) for k in CASOS}
    assert regiones["cola_inversa"] == regiones["cola_inversa_ikf_isr"] == "cola"
    assert regiones["isr_inversa_leve"] == "inversa"
    assert regiones["ikf_directa"] == regiones["ikf_isr_directa"] == "directa"
    zr = _circuito("zener_ruptura")
    vz = next(x for x in zr.components if x.ref == "D1").parameters["Vz"].to_base()
    assert _vb(zr) < -vz  # más allá de -Vz: solo el término de ruptura
    zt = _circuito("zener_tramo_cola")
    vzt = next(x for x in zt.components if x.ref == "D1").parameters["Vz"].to_base()
    assert -vzt < _vb(zt) < -3 * D("1.4") * D("0.0258")  # cola, antes de la ruptura


@pytest.mark.parametrize("caso", sorted(CASOS))
def test_coincide_con_diferencias_finitas_del_motor(caso):
    c = _circuito(caso)
    campos = CASOS[caso][3]
    an = _sens(c, campos)
    h = D("1e-6")
    for f in campos:
        p0 = next(x for x in c.components if x.ref == "D1").parameters[f].to_base()
        dif = (_vb(_perturbado(c, f, 1 + h)) - _vb(_perturbado(c, f, 1 - h))) / (2 * h * p0)
        escala = max(abs(dif * p0), D("1e-12"))  # derivada normalizada, en voltios
        assert abs((an[f] - dif) * p0) <= D("1e-6") * escala, (caso, f, an[f], dif)


@_ng
@pytest.mark.parametrize("caso", sorted(k for k in CASOS if CASOS[k][4]))
def test_coincide_con_diferencias_finitas_de_ngspice(caso):
    if caso == "cola_inversa_ikf_isr" and _version_ngspice() < 47:
        # el motor sigue la cola inversa de ngspice 47, que conserva la recombinación; la 42 no la lleva
        # (medido: dV/dN = −1,3e-5 frente a 2,9e-2), así que ahí no es el mismo modelo
        pytest.skip("ISR en inversa: el motor sigue a ngspice 47 y hay una versión anterior")
    c = _circuito(caso)
    mapa = CASOS[caso][4]
    an = _sens(c, tuple(mapa))
    _v, _r, tarjeta, _p, _m = CASOS[caso]
    valores = dict(t.split("=") for t in tarjeta.split())
    h = 1e-3
    for f, clave in mapa.items():
        p0 = float(SP_valor(valores[clave]))
        def vb(factor):
            nueva = " ".join(f"{k}={(p0 * factor) if k == clave else val}"
                             for k, val in valores.items())
            # sin GMIN: ngspice pone 1e-12 S en cada unión, que con R1 = 1 GΩ cambia la
            # pendiente un 0,1 % (medido); el motor no tiene GMIN
            net = (f"t\nV1 a 0 {_v}\nR1 a b {_r}\nD1 b 0 DM\n.model DM D({nueva})\n"
                   ".options gmin=1e-30\n.end")
            return _ngspice(net, ["b"])["b"]
        dif = (vb(1 + h) - vb(1 - h)) / (2 * h * p0)
        escala = max(abs(dif * p0), 1e-12)
        assert abs((float(an[f]) - dif) * p0) <= 2e-4 * escala, (caso, f, float(an[f]), dif)


def SP_valor(texto: str) -> float:
    sufijos = {"meg": 1e6, "m": 1e-3, "k": 1e3, "u": 1e-6, "n": 1e-9, "p": 1e-12}
    t = texto.lower()
    for s in ("meg", "m", "k", "u", "n", "p"):
        if t.endswith(s) and not t.endswith("e"):
            return float(t[: -len(s)]) * sufijos[s]
    return float(t)


def test_revtail_es_un_modo_sin_derivada():
    p = DI.DiodeParams(D("1e-14"), D(1), D("0.025"), RevTail=D(1))
    ctx = make_context()
    for vd in (D("0.6"), D(-1)):
        with pytest.raises(S._Undefined):
            S._diode_partial("RevTail", vd, p, ctx)
    c = _circuito("cola_inversa")
    cfg = S.SensitivityConfig((ParamAddress("D1", "RevTail"),),
                              (ObservableSpec(OBS_NODE_VOLTAGE, "b"),))
    assert S.solve_dc_sensitivity(c, cfg).status.name == "UNSUPPORTED"


def test_ramas_que_no_actuan_dan_cero():
    ctx = make_context()
    p = DI.DiodeParams(D("1e-14"), D(1), D("0.025"), Ikf=D("1e-3"), Isr=D("1e-12"), Nr=D(2),
                       Vj=D(1), M=D("0.5"), RevTail=D(1))
    # en la cola de ngspice no hay rodilla; la recombinación sí sigue, fija en su valor en −3·n·Vt (ngspice 47, `diode._reverse_tail`)
    assert S._diode_partial("Ikf", D(-1), p, ctx) == 0
    for f in ("Isr", "Nr", "Vj", "M"):
        h = D("1e-12")
        x = getattr(p, f)
        dif = (DI.shockley_current(D(-1), replace(p, **{f: x * (1 + h)}), ctx) - DI.shockley_current(D(-1), replace(p, **{f: x * (1 - h)}), ctx)) / (2 * h * x)
        assert dif != 0 and abs(S._diode_partial(f, D(-1), p, ctx) / dif - 1) < D("1e-15")
    # en inversa leve la rodilla no actúa (corriente negativa) y dI/dIkf = 0
    assert S._diode_partial("Ikf", D("-0.01"), p, ctx) == 0
    # sin Ikf/Isr, el resultado es el de la exponencial de siempre
    q = DI.DiodeParams(D("1e-14"), D(1), D("0.025"))
    assert S._diode_partial("Is", D("0.5"), q, ctx) == ctx.subtract(
        ctx.exp(ctx.divide(D("0.5"), D("0.025"))), D(1))
    with pytest.raises(S._Undefined):
        S._diode_partial("Ikf", D("0.5"), q, ctx)
    with pytest.raises(S._Undefined):
        S._diode_partial("Isr", D("0.5"), q, ctx)
