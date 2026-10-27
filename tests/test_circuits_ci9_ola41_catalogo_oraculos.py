# SPDX-License-Identifier: MIT
"""CI-9 ola 41: un oráculo independiente para cada ficha CI-AN sin ejemplo.

La ola 36 reprodujo los 23 ejemplos numéricos del spec; las fichas sin
ejemplo solo tenían sus pruebas propias. Aquí cada una se contrasta con un
cálculo que **no** usa el código del dominio:

- **ngspice** (``external``) resuelve el circuito con su propio MNA;
- **sympy/mpmath** resuelven las ecuaciones escritas aquí desde su
  definición (no desde la fórmula del dominio);
- **numpy/scipy** dan raíces, integrales, ajustes y simulaciones por eventos.

Cuando la ficha usa una **aproximación** declarada, la prueba mide su error
frente al resultado exacto y lo acota (no se exige igualdad).
"""

from __future__ import annotations

import math
import os
import re
import shutil
import subprocess
import tempfile
from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.engineering.circuits import amplificadores_an as an
from academic_core.domain.engineering.circuits import analisis_biquad as AB
from academic_core.domain.engineering.circuits import analisis_filtros as AF
from academic_core.domain.engineering.circuits import calc_analogico as ca
from academic_core.domain.engineering.circuits import calc_dispositivos as cd
from academic_core.domain.engineering.circuits import convertidores as cv
from academic_core.domain.engineering.circuits import etapas as E
from academic_core.domain.engineering.circuits import no_lineales_an as nl
from academic_core.domain.engineering.circuits import polarizacion_bjt as pb
from academic_core.domain.engineering.circuits import sistemas_an as sa
from academic_core.domain.engineering.circuits.contrato import con_precision

np = pytest.importorskip("numpy")
sympy = pytest.importorskip("sympy")
mpmath = pytest.importorskip("mpmath")
scipy_signal = pytest.importorskip("scipy.signal")
scipy_integrate = pytest.importorskip("scipy.integrate")

_NGSPICE = shutil.which("ngspice_con") or shutil.which("ngspice")
_sin_ngspice = pytest.mark.skipif(_NGSPICE is None, reason="ngspice no está instalado")


def _temp_ng(t_kelvin: float) -> float:
    """°C para ngspice con la misma VT que el dominio a `t_kelvin`.

    ngspice 42 usa k = 1,38064852e-23 y q = 1,6021766208e-19 (CODATA 2014);
    el dominio, los exactos del SI: sin corregir, VT difiere en 3,5e-7.
    """
    return t_kelvin * 1.380649e-23 * 1.6021766208e-19 / (
        1.38064852e-23 * 1.602176634e-19) - 273.15


def _ok(r):
    assert r.sello.ok, r.sello.detalle


def _f(x) -> float:
    return float(x)


def _ng(texto: str) -> dict:
    """Ejecuta ngspice y recoge los `print nombre` (con `set numdgt=15`)."""
    with tempfile.TemporaryDirectory() as d:
        ruta = os.path.join(d, "o.cir")
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(texto)
        out = subprocess.run([_NGSPICE, "-b", ruta], capture_output=True, text=True,
                             timeout=600).stdout
    valores = {}
    for linea in out.splitlines():
        if " = " in linea:
            k, v = linea.split(" = ", 1)
            try:
                valores[k.strip().lower()] = float(v.split()[0].rstrip(","))
            except ValueError:
                pass
    return valores


# ---------------------------------------------------------------------------
# Etapas con transistores
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("tipo,valor", [("tension", "100"), ("transconductancia", "0.1"),
                                        ("transresistencia", "1e6"), ("corriente", "1000")])
def test_ci_an_03_conversion_contra_cuadripolo_sympy(tipo, valor):
    # Cuadripolo unilateral (Ri, Ro, fuente controlada) escrito aquí: las
    # cuatro ganancias en vacío/cortocircuito se calculan con las leyes de
    # Kirchhoff desde el modelo de partida.
    r = an.calc_conversion_amplificador(tipo, valor, "10 kohm", "1 kohm")
    _ok(r)
    ri, ro = sympy.Integer(10000), sympy.Integer(1000)
    v = sympy.Rational(valor)
    av0 = {"tension": v, "transconductancia": v * ro, "transresistencia": v / ri,
           "corriente": v * ro / ri}[tipo]
    vin = 1
    iin = vin / ri
    voc = av0 * vin
    isc = voc / ro
    assert sympy.Rational(str(r.valor["Av0"])) == av0
    assert abs(Decimal(str(sympy.N(isc / vin, 40))) - r.valor["Gm"]) < Decimal("1e-30")
    assert abs(Decimal(str(sympy.N(voc / iin, 40))) - r.valor["Rm"]) < Decimal("1e-20")
    assert abs(Decimal(str(sympy.N(isc / iin, 40))) - r.valor["Ais"]) < Decimal("1e-25")


@pytest.mark.external
@_sin_ngspice
def test_ci_an_05_emisor_comun_contra_ngspice():
    r = pb.calc_bjt_configuraciones("ec", "0.04", "100", "3 kohm", "500 ohm", "1 kohm",
                                    "5 kohm", "20 kohm")
    _ok(r)
    # Pequeña señal de libro: rπ = β/gm, re a masa, RB a masa, carga RL.
    v = _ng("""ec
VS s 0 dc 0 ac 1
RS s b 1000
RB b 0 20000
RPI b e 2500
G1 c e b e 0.04
RE e 0 500
RC c 0 3000
RL c 0 5000
.control
ac lin 1 1000 1000
set numdgt=15
print vr(c)
print vr(b)
.endc
.end
""")
    avs = v["vr(c)"]
    av = v["vr(c)"] / v["vr(b)"]
    # Rin en la base: v(b) entre la corriente que baja por RS.
    rin_total = v["vr(b)"] / ((1 - v["vr(b)"]) / 1000)
    assert abs(avs / _f(r.valor["Avs"]) - 1) < 1e-9
    assert abs(av / _f(r.valor["Av"]) - 1) < 1e-9
    assert abs(rin_total / _f(r.valor["Rin"]) - 1) < 1e-9


@pytest.mark.external
@_sin_ngspice
def test_ci_an_05_seguidor_de_fuente_contra_ngspice():
    r = E.calc_etapa_mos("puerta", "fuente", "5 mS", "1000", "2000")
    _ok(r)
    v = _ng("""cd
VG g 0 dc 0 ac 1
G1 d s g s 5e-3
VDD d 0 0
RS s 0 2000
.control
ac lin 1 1000 1000
set numdgt=15
print vr(s)
.endc
.end
""")
    assert abs(v["vr(s)"] / _f(r.valor["Av0"]) - 1) < 1e-9
    # Rout del seguidor: 1/gm ∥ RS.
    assert abs(_f(r.valor["Rout"]) - 1 / (5e-3 + 1 / 2000)) < 1e-9


@pytest.mark.external
@_sin_ngspice
def test_ci_an_06_cascodo_contra_ngspice():
    r = an.calc_cascode("bjt", "0.04", "50 kohm", "10 pF", "2 pF", "1 kohm", "5 kohm",
                        "2.5 kohm")
    _ok(r)
    net = """cas
VS s 0 dc 0 ac 1
RS s b1 1000
RPI1 b1 0 2500
CPI1 b1 0 10p
CMU1 b1 x 2p
G1 x 0 b1 0 0.04
RO1 x 0 50000
RPI2 0 x 2500
CPI2 0 x 10p
G2 c x 0 x 0.04
RO2 c x 50000
CMU2 c 0 2p
RL c 0 5000
"""
    v = _ng(net + """.control
ac lin 1 10 10
set numdgt=15
print vm(c)
.endc
.end
""")
    # El MNA del dominio coincide con ngspice; la fórmula de libro (alfa,
    # sin rπ del segundo transistor en Ro) difiere < 1e-3: se mide y se acota.
    assert abs(v["vm(c)"] / _f(r.valor["mna"]["Av_cascode"]) - 1) < 1e-6
    assert abs(abs(_f(r.valor["Av_cascode"])) / v["vm(c)"] - 1) < 1e-3
    # fH exacta de ngspice frente a la estimación del dominio (declarada como
    # aproximada por Miller, ~20 %): se mide y se acota.
    w = _ng(net + f""".control
ac dec 2000 1e3 1e10
meas ac fh when vm(c)={v['vm(c)'] / math.sqrt(2)} fall=1
.endc
.end
""")
    err = abs(_f(r.valor["fH_cascode"]) / w["fh"] - 1)
    assert err < 0.25, err


@pytest.mark.external
@_sin_ngspice
def test_ci_an_07_par_diferencial_contra_ngspice():
    r = an.calc_par_diferencial("1 mA", "100 kohm", "10 kohm", "100", "200 ohm")
    _ok(r)
    # Vos real: el Vd que anula la salida diferencial con ΔRC = 200 Ω, por el
    # Gummel-Poon de ngspice reducido a Ebers-Moll, a la VT del dominio.
    vt = _f(r.valor["re"]) * 0.5e-3           # re = VT/IC con IC = IEE/2
    temp = _temp_ng(vt * 1.602176634e-19 / 1.380649e-23)
    texto = f"""dp
.model qn npn(IS=1e-15 BF=100)
VCC vcc 0 10
VEE vee 0 -10
RC1 vcc c1 10000
RC2 vcc c2 10200
Q1 c1 b1 e qn
Q2 c2 b2 e qn
IEE e vee 1e-3
REE e vee 100000
VD b1 0 0
VB2 b2 0 0
.options temp={temp} tnom={temp} reltol=1e-12 abstol=1e-18 vntol=1e-15 gmin=1e-25
.control
dc VD -2e-3 2e-3 1e-6
let vdif = v(c1) - v(c2)
meas dc vos when vdif=0
.endc
.end
"""
    v = _ng(texto)
    assert abs(abs(v["vos"]) / _f(r.valor["Vos_newton"]) - 1) < 1e-3


@pytest.mark.external
@_sin_ngspice
def test_ci_an_08_espejo_contra_ngspice():
    r = ca.calc_espejo("1 mA", "100", "100 V", "5 V")
    _ok(r)
    # Sin Early (VAF = ∞): Iout = Iref/(1 + 2/β) exacto en Ebers-Moll.
    v = _ng("""esp
.model qn npn(IS=1e-15 BF=100)
IREF 0 a 1e-3
Q1 a a 0 qn
Q2 c a 0 qn
VC c 0 5
.options reltol=1e-12 abstol=1e-18 gmin=1e-25
.control
op
set numdgt=15
print i(VC)
.endc
.end
""")
    assert abs(-v["i(vc)"] / _f(r.valor["Iout"]) - 1) < 1e-6
    # Rout con Early: el dominio da VA/Iout; el exacto de ngspice con VAF =
    # 100 V es ≈ (VA + VCE − VBE)/IC: la aproximación se mide (< 5 %).
    corrientes = []
    for vc in (5.0, 5.01):
        w = _ng(f"""esp2
.model qn npn(IS=1e-15 BF=100 VAF=100)
IREF 0 a 1e-3
Q1 a a 0 qn
Q2 c a 0 qn
VC c 0 {vc}
.options reltol=1e-12 abstol=1e-18 gmin=1e-25
.control
op
set numdgt=15
print i(VC)
.endc
.end
""")
        corrientes.append(-w["i(vc)"])
    ro_ng = 0.01 / (corrientes[1] - corrientes[0])
    assert abs(_f(r.valor["Rout"]) / ro_ng - 1) < 0.05


def test_ci_an_09_clase_b_contra_integral_numerica():
    r = an.calc_etapa_potencia("B", "12 V", "8 ohm", "10 V")
    _ok(r)
    vcc, rl, vp = 12.0, 8.0, 10.0
    th = np.linspace(0, 2 * np.pi, 200001)
    vo = vp * np.sin(th)
    io = vo / rl
    pout = np.trapezoid(vo * io, th) / (2 * np.pi)
    # Cada fuente entrega |io| media vez por periodo (clase B, push-pull).
    pdc = np.trapezoid(vcc * np.abs(io), th) / (2 * np.pi)
    assert abs(pout / _f(r.valor["Pout"]) - 1) < 1e-8
    assert abs(pdc / _f(r.valor["Pdc"]) - 1) < 1e-8
    # Disipación máxima por transistor: máximo numérico en Vp.
    vps = np.linspace(0.01, 12, 120001)
    pdis = (2 * vcc * vps / (np.pi * rl) - vps ** 2 / (2 * rl)) / 2
    k = int(np.argmax(pdis))
    assert abs(vps[k] / _f(r.valor["Vp_peor_disipacion"]) - 1) < 1e-4
    assert abs(pdis[k] / _f(r.valor["Pdis_max_por_transistor"]) - 1) < 1e-8


def test_ci_an_10_margen_dinamico_contra_recta_de_carga():
    r = E.calc_margen_dinamico_bjt("2 mA", "6 V", "3300", "10000", vcesat="0.1 V")
    _ok(r)
    # Recta de carga de alterna por el punto Q con pendiente −1/(RC∥RL),
    # cortada con IC = 0 y con VCE = VCEsat (numpy, geometría).
    rac = 3300 * 10000 / 13300
    icq, vceq = 2e-3, 6.0
    v_corte = vceq + icq * rac
    i_sat = icq + (vceq - 0.1) / rac
    excursion = min(v_corte - vceq, vceq - 0.1)
    assert abs(_f(r.valor["V_corte"]) / v_corte - 1) < 1e-12
    assert abs(_f(r.valor["I_sat"]) / i_sat - 1) < 1e-12
    assert abs(_f(r.valor["Vo_pico"]) / excursion - 1) < 1e-12


@pytest.mark.external
@_sin_ngspice
def test_ci_an_11_polos_inferiores_contra_ngspice():
    from academic_core.domain.engineering.circuit import Circuit, Component
    from academic_core.domain.engineering.units import Quantity, parse_unit
    q = lambda v, u: Quantity(Decimal(v), parse_unit(u))  # noqa: E731
    c = Circuit("ec-cap")
    c.add(Component("V1", "V", q("1", "V"), {"+": "s", "-": "0"}))
    c.add(Component("C1", "C", q("1e-6", "F"), {"1": "s", "2": "b"}))
    c.add(Component("R1", "R", q("2500", "ohm"), {"1": "b", "2": "0"}))
    c.add(Component("G1", "G", q("0.04", "S"), {"+": "0", "-": "c"}, {"cp": "b", "cn": "0"}))
    c.add(Component("R2", "R", q("3000", "ohm"), {"1": "c", "2": "0"}))
    c.add(Component("C2", "C", q("1e-6", "F"), {"1": "c", "2": "o"}))
    c.add(Component("R3", "R", q("5000", "ohm"), {"1": "o", "2": "0"}))
    r = an.calc_polos_inferiores(c, "V1", "o")
    _ok(r)
    f_dom = _f(r.valor["fL_exacta"])
    v = _ng("""pl
VS s 0 dc 0 ac 1
C1 s b 1u
R1 b 0 2500
G1 c 0 b 0 0.04
R2 c 0 3000
C2 c o 1u
R3 o 0 5000
.control
ac lin 1 1e6 1e6
set numdgt=15
print vm(o)
.endc
.end
""")
    w = _ng(f"""pl2
VS s 0 dc 0 ac 1
C1 s b 1u
R1 b 0 2500
G1 c 0 b 0 0.04
R2 c 0 3000
C2 c o 1u
R3 o 0 5000
.control
ac dec 4000 0.1 1e5
meas ac fl when vm(o)={v['vm(o)'] / math.sqrt(2)} rise=1
.endc
.end
""")
    assert abs(f_dom / w["fl"] - 1) < 1e-4
    # La estimación Σ1/(RC) se declara aproximada: su error es el que da.
    assert abs(_f(r.valor["fL_estimada"]) / w["fl"] - 1 - _f(r.valor["error_relativo"])) < 1e-3


def test_ci_an_13_ft_frente_a_la_exacta():
    r = cd.calc_parasitas("40 mS", "10 pF", "2 pF", "100")
    _ok(r)
    # Exacta: |h21| = |gm − jωCμ|/(ω(Cπ + Cμ)) = 1 (sin rπ); el dominio da
    # gm/(2π(Cπ + Cμ)), que desprecia el cero de Cμ: se acota su error.
    gm, cp, cm = 40e-3, 10e-12, 2e-12
    w = gm / math.sqrt((cp + cm) ** 2 - cm ** 2)
    err = abs(_f(r.valor["fT"]) / (w / (2 * math.pi)) - 1)
    assert err < (cm / (cp + cm)) ** 2
    assert abs(_f(r.valor["C_miller"]) - cm * (1 + 100)) < 1e-24


def test_ci_an_14_bode_real_contra_evaluacion_compleja():
    from academic_core.domain.engineering.circuits import bode as B
    h = B.FormaBode(Fraction(10), (B.Esquina(Fraction(100)), B.Esquina(Fraction(10), cero=True)))
    for w in (Fraction(1), Fraction(10), Fraction(100), Fraction(1000), Fraction(31, 7)):
        mag, fase = B.magnitud_real(h, w)
        s = 1j * float(w)
        hc = 10 * (1 + s / 10) / (1 + s / 100)
        assert abs(_f(mag) - 20 * math.log10(abs(hc))) < 1e-12
        assert abs(_f(fase) - math.degrees(np.angle(hc))) < 1e-10


def test_ci_an_15_primer_orden_contra_mpmath():
    from academic_core.domain.engineering.control import response as R
    m = R.first_order_metrics(2, 1)
    mpmath.mp.dps = 50
    t10 = mpmath.findroot(lambda t: 1 - mpmath.e ** (-t) - mpmath.mpf("0.1"), 0.1)
    t90 = mpmath.findroot(lambda t: 1 - mpmath.e ** (-t) - mpmath.mpf("0.9"), 2)
    ts = mpmath.findroot(lambda t: mpmath.e ** (-t) - mpmath.mpf("0.02"), 4)
    assert abs(Decimal(m.rise_time_10_90) - Decimal(mpmath.nstr(t90 - t10, 40))) < Decimal("1e-35")
    assert abs(Decimal(m.settling_2pct) - Decimal(mpmath.nstr(ts, 40))) < Decimal("1e-35")


@pytest.mark.external
@_sin_ngspice
def test_ci_an_19_howland_contra_ngspice():
    r = an.calc_howland("10 kohm", "100 kohm", "100 kohm", "10 kohm", "1 V", "1 kohm", "12 V")
    _ok(r)
    v = _ng("""how
VIN i 0 1
R1 i n 10000
R2 n o 100000
R3 o p 100000
R4 p x 10000
VX x 0 0
RL p 0 1000
EOP o 0 p n 1e9
.options reltol=1e-12 abstol=1e-18
.control
op
set numdgt=15
print i(VX) v(o) v(p)
.endc
.end
""")
    # Io: corriente por RL (la VX = 0 V sensa la rama de R4).
    io_rl = v["v(p)"] / 1000
    assert abs(abs(io_rl) / abs(_f(r.valor["Io"])) - 1) < 1e-6
    assert abs(v["v(o)"] / _f(r.valor["Vo"]) - 1) < 1e-6


@pytest.mark.external
@_sin_ngspice
def test_ci_an_20_23_opamp_real_contra_ngspice():
    r = ca.calc_opamp_real("100000", "1 MHz", "500000", vos="1 mV", ib="100 nA",
                           rf="100k", acl="10")
    _ok(r)
    # Ancho de banda en lazo cerrado del no inversor de ganancia 10 con el
    # macromodelo de un polo (ngspice) frente a GBW/Acl.
    fa = 1e6 / 1e5
    v = _ng(f"""cl
VIN i 0 dc 0 ac 1
R1 n 0 11111.111111111111
RF n o 100000
EA x 0 i n 1e5
RP x y 1000
CP y 0 {1 / (2 * math.pi * fa * 1000)}
EB o 0 y 0 1
.control
ac dec 4000 1e3 1e7
meas ac f3 when vm(o)={10 / (1 + 10 / 1e5) / math.sqrt(2)} fall=1
.endc
.end
""")
    # La fórmula GBW/Acl desprecia Acl/A0 (1e-4): se acota.
    assert abs(_f(r.valor["f_cl"]) / v["f3"] - 1) < 2e-4
    assert abs(_f(r.valor["fmax_sr"]) - 500000 / (2 * math.pi * 1.0)) < 1e-9


@pytest.mark.external
@_sin_ngspice
def test_ci_an_24_ota_contra_par_bjt_de_ngspice():
    r = an.calc_ota_cfa("100 uA", "10 mV", "1 nF")
    _ok(r)
    # OTA = par diferencial con cola Iabc: Io = I_abc·tanh(Vd/2VT) (ngspice,
    # β alta para que IC = IE), a la VT del dominio.
    vt = 100e-6 / (2 * _f(r.valor["gm"]))      # gm = Iabc/(2VT)
    temp = _temp_ng(vt * 1.602176634e-19 / 1.380649e-23)
    v = _ng(f"""ota
.model qn npn(IS=1e-15 BF=1e9)
VCC vcc 0 5
V1 vcc c1 0
V2 vcc c2 0
Q1 c1 b1 e qn
Q2 c2 b2 e qn
I1 e 0 100e-6
VB1 b1 0 0.01
VB2 b2 0 0
.options temp={temp} tnom={temp} reltol=1e-12 abstol=1e-18 gmin=1e-25
.control
op
set numdgt=15
print i(V1)
print i(V2)
.endc
.end
""")
    io = v["i(v1)"] - v["i(v2)"]
    assert abs(abs(io) / _f(r.valor["Io"]) - 1) < 1e-6


@pytest.mark.external
@_sin_ngspice
def test_ci_an_26_realimentacion_contra_ngspice():
    from academic_core.domain.engineering.circuits.realimentacion import solve_realimentacion
    r = solve_realimentacion(Decimal("1e5"), Decimal("0.01"), "serie", "tension",
                             ri=Decimal("1e4"), ro=Decimal("100"))
    # Serie-paralelo con cuadripolos ideales en ngspice: amplificador con Ri,
    # A·vi y Ro; red β que muestrea vo (VCVS) y se resta en serie con la
    # entrada. Af con la salida en vacío, Rif por la corriente de entrada y
    # Rof con una corriente de prueba en la salida.
    base = """fb
RI p q 10000
EB q 0 o 0 0.01
EA x 0 p q 1e5
RO x o 100
"""
    a = _ng(base + """VS p 0 1
.control
op
set numdgt=15
print v(o)
print i(VS)
.endc
.end
""")
    b = _ng(base + """VS p 0 0
IT 0 o 1
.control
op
set numdgt=15
print v(o)
.endc
.end
""")
    assert abs(a["v(o)"] / _f(r.af) - 1) < 1e-9
    assert abs((1 / -a["i(vs)"]) / _f(r.rif) - 1) < 1e-9
    assert abs(b["v(o)"] / _f(r.rof) - 1) < 1e-9


def test_ci_an_27_routh_contra_raices_numpy():
    from academic_core.domain.engineering.control import poly as P
    from academic_core.domain.engineering.control import stability as S
    for coefs in ((1, 2, 3, 4, 5), (1, 1, 1, 1), (1, 6, 11, 6), (1, -1, 2, 3, 1), (2, 3, -1, 5, 1, 7)):
        res = S.routh_of_poly(P.make_polynomial(tuple(Decimal(c) for c in coefs)))
        derecha = sum(1 for z in np.roots(coefs) if z.real > 1e-9)
        n_rhp = getattr(res, "rhp_count", None)
        if n_rhp is None:
            n_rhp = getattr(res, "sign_changes", None)
        assert n_rhp == derecha, (coefs, res)


def test_ci_an_28_lugar_de_raices_contra_numpy():
    from academic_core.domain.engineering.control import locus as L
    from academic_core.domain.engineering.control.tf import make_tf
    pasos = {s.regla: s.datos for s in L.locus_steps(make_tf((1,), (1, 3, 2, 0))).steps}
    # Ruptura: raíces de d/ds[D(s)/N(s)] = 3s² + 6s + 2 en el tramo del eje.
    rup = [z for z in np.roots([3, 6, 2]) if -1 < z < 0]
    assert abs(float(pasos["ruptura"]["validos"][0][0]) - rup[0]) < 1e-12
    # Cruce con jω: 1 + K/(s³ + 3s² + 2s) con s = jω ⇒ ω² = 2, K = 6.
    w, k = pasos["cruce_jw"]["cruces"][0]
    assert abs(float(w) - math.sqrt(2)) < 1e-9 and abs(float(k) - 6) < 1e-9
    assert float(pasos["asintotas"]["centroide_re"]) == pytest.approx(-1.0, abs=1e-15)


def test_ci_an_30_adelanto_contra_barrido_numpy():
    from academic_core.domain.engineering.circuits.compensacion import disena_adelanto
    red = disena_adelanto("45", "1000", "10e-9")
    filas = {n: v for n, v, _u, _f in red.filas}
    r1, r2, c = _f(filas["R1"]), _f(filas["R2"]), _f(filas["C"])
    # Red de adelanto R1∥C en serie con R2 a masa: H = R2/(R2 + R1/(1 + sR1C)).
    f = np.logspace(1, 5, 400001)
    s = 2j * np.pi * f
    h = r2 / (r2 + r1 / (1 + s * r1 * c))
    fase = np.degrees(np.angle(h))
    k = int(np.argmax(fase))
    assert abs(fase[k] - 45) < 1e-6
    assert abs(f[k] / 1000 - 1) < 1e-4


def test_ci_an_31_mason_contra_sistema_lineal_sympy():
    from academic_core.domain.engineering.circuit import Circuit, Component
    from academic_core.domain.engineering.circuits.diagrama_bloques import (
        construye_bloques, mason_terminos)
    from academic_core.domain.engineering.circuits.simbolico import evalua
    from academic_core.domain.engineering.units import Quantity, parse_unit
    q = lambda v, u: Quantity(Decimal(v), parse_unit(u))  # noqa: E731
    # Escalera de dos secciones: tres lazos en el grafo de flujo.
    valores = {"R1": 1000, "R2": 3000, "R3": 2000, "R4": 4000}
    c = Circuit("escalera")
    c.add(Component("V1", "V", q("10", "V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1000", "ohm"), {"1": "in", "2": "n1"}))
    c.add(Component("R3", "R", q("2000", "ohm"), {"1": "n1", "2": "0"}))
    c.add(Component("R2", "R", q("3000", "ohm"), {"1": "n1", "2": "n2"}))
    c.add(Component("R4", "R", q("4000", "ohm"), {"1": "n2", "2": "0"}))
    t = mason_terminos(construye_bloques(c, entrada="in", salida="n2"), "in", "n2")
    assert t.estado == "SOLVED" and len(t.lazos) >= 2
    dominio = evalua(t.funcion(), {k: Fraction(v) for k, v in valores.items()})
    # Oráculo: nodales en sympy de la misma escalera, con símbolos.
    R1, R2, R3, R4, v1, v2 = sympy.symbols("R1 R2 R3 R4 v1 v2")
    sol = sympy.solve([(1 - v1) / R1 - v1 / R3 + (v2 - v1) / R2,
                       (v1 - v2) / R2 - v2 / R4], [v1, v2], dict=True)[0]
    ref = sympy.simplify(sol[v2]).subs(valores)
    assert sympy.Rational(dominio.numerator, dominio.denominator) == ref


def test_ci_an_32_carga_capacitiva_contra_barrido_numpy():
    from academic_core.domain.engineering.circuits.compensacion import disena_carga_capacitiva
    red = disena_carga_capacitiva("10e6", "50", "1e-9", "0", "45")
    filas = {n: v for n, v, _u, _f in red.filas}
    wt, rc = 2 * np.pi * 10e6, 50 * 1e-9
    w = np.logspace(5, 10, 2000001)
    t = wt / (1j * w * (1 + 1j * w * rc))
    k = int(np.argmin(np.abs(np.abs(t) - 1)))
    pm = 180 + np.degrees(np.angle(t[k]))
    assert abs(pm - _f(filas["MF con realimentación en la carga"])) < 1e-3


@pytest.mark.external
@_sin_ngspice
def test_ci_an_34_rectificador_precision_contra_ngspice():
    vi = [-5, -2, -0.5, 0.5, 2, 5]
    r = nl.calc_rectificador_precision("media", "10 kohm", "20 kohm", vi)
    _ok(r)
    for (x_d, vo), x in zip(r.valor["curva"], vi):
        assert float(x_d) == x
        # Inversor de media onda: R1 de vi a n, RF de n a la salida o; D1
        # de n a la salida del op-amp x (conduce con vi > 0) y D2 de x a o.
        v = _ng(f"""rec
.model dd d(IS=1e-14 N=1)
VIN i 0 {x}
R1 i n 10000
RF n o 20000
D1 n x dd
D2 x o dd
EOP x 0 0 n 1e7
.options reltol=1e-12 abstol=1e-18 gmin=1e-25
.control
op
set numdgt=15
print v(o)
.endc
.end
""")
        assert abs(v["v(o)"] - _f(vo)) < 1e-4, (x, vo, v)


@pytest.mark.external
@_sin_ngspice
def test_ci_an_35_log_contra_ngspice():
    r = nl.calc_log_antilog("log", "10 kohm", "1e-14 A", vi="1 V", t="300")
    _ok(r)
    temp = _temp_ng(300)
    v = _ng(f"""log
.model dd d(IS=1e-14 N=1)
VIN i 0 1
R1 i n 10000
D1 n o dd
EOP o 0 0 n 1e9
.options temp={temp} tnom={temp} reltol=1e-12 abstol=1e-20 gmin=1e-25
.control
op
set numdgt=15
print v(o)
.endc
.end
""")
    assert abs(v["v(o)"] / _f(r.valor["Vo"]) - 1) < 1e-7


def _relajacion(r, c, r1, r2, vsat, triangular=False):
    """Periodo por simulación por eventos (scipy) del oscilador ideal."""
    beta = r1 / (r1 + r2)
    if not triangular:
        # Comparador con histéresis ±β·Vsat y red RC desde la salida.
        def f(t, v, s):
            return [(s * vsat - v[0]) / (r * c)]
        estado, v0, t, cruces = 1, -beta * vsat, 0.0, []
        for _ in range(8):
            ev = lambda t, v, s=estado: v[0] - s * beta * vsat  # noqa: E731
            ev.terminal = True
            sol = scipy_integrate.solve_ivp(f, (t, t + 10 * r * c), [v0], args=(estado,),
                                            events=ev, rtol=1e-12, atol=1e-15)
            t = sol.t_events[0][0]
            v0 = sol.y_events[0][0][0]
            cruces.append(t)
            estado = -estado
        return cruces[-1] - cruces[-3]
    # Triangular: integrador −1/RC de ±Vsat y Schmitt no inversor (umbrales
    # ±Vsat·R1/R2).
    umbral = vsat * r1 / r2
    pendiente = vsat / (r * c)
    return 4 * umbral / pendiente


def test_ci_an_38_schmitt_rc_contra_simulacion_por_eventos():
    from academic_core.domain.engineering.circuits.osciladores import disena_schmitt
    osc = disena_schmitt("10000", "10e-9", "10000", "20000", "10", "1e6")
    periodo = _relajacion(1e4, 10e-9, 1e4, 2e4, 10.0)
    assert abs(_f(osc.f0) * periodo - 1) < 1e-8


def test_ci_an_40_triangular_contra_integracion():
    from academic_core.domain.engineering.circuits.osciladores import disena_triangular
    osc = disena_triangular("10000", "10e-9", "10000", "20000", "10", "1e5")
    # Integración numérica de la rampa (scipy) entre umbrales.
    umbral, pendiente = 10 * 1e4 / 2e4, 10 / (1e4 * 10e-9)
    sol = scipy_integrate.solve_ivp(lambda t, v: [-pendiente], (0, 1), [umbral],
                                    events=lambda t, v: v[0] + umbral, rtol=1e-13, atol=1e-15)
    medio = sol.t_events[0][0]
    assert abs(_f(osc.f0) * 2 * medio - 1) < 1e-8


def test_ci_an_44_mfb_y_variables_de_estado_contra_nodales_sympy():
    s = sympy.symbols("s")
    # MFB paso banda: R1 de la entrada a x, C1 de x a −, C2 de x a la salida,
    # R2 de − a la salida, R3 de x a masa (op-amp ideal, V− = 0).
    r1, r2, r3, c1, c2 = (sympy.Rational(v) for v in ("10000", "100000", "1000", "1e-8", "1e-8"))
    vx, vo = sympy.symbols("vx vo")
    # V− = 0: la corriente de C1 (de x a −) va por R2 a la salida.
    sol = sympy.solve([(1 - vx) / r1 - vx / r3 - vx * s * c1 + (vo - vx) * s * c2,
                       vx * s * c1 + vo / r2], [vx, vo], dict=True)[0]
    h = sympy.cancel(sol[vo])
    num, den = sympy.fraction(h)
    den_p = sympy.Poly(den, s)
    a2, a1, a0 = den_p.all_coeffs()
    w0 = sympy.sqrt(a0 / a2)
    q = w0 / (a1 / a2)
    r = AB.calc_mfb_pasabanda("10k", "100k", "1k", "10n", "10n")
    _ok(r)
    assert abs(r.valor["w0"] - Decimal(str(sympy.N(w0, 45)))) < Decimal("1e-35")
    assert abs(r.valor["Q"] - Decimal(str(sympy.N(q, 45)))) < Decimal("1e-35")
    assert abs(r.valor["BW"] - Decimal(str(sympy.N(a1 / a2, 45)))) < Decimal("1e-30")


def test_ci_an_45_twin_t_contra_nodales_sympy():
    s = sympy.symbols("s")
    R, C = sympy.Integer(1000), sympy.Rational(1, 10 ** 7)
    va, vb, vo = sympy.symbols("va vb vo")
    # Twin-T sin carga: rama T de R–R con 2C a masa y rama T de C–C con R/2.
    eqs = [(1 - va) / R + (vo - va) / R - va * 2 * s * C,
           (1 - vb) * s * C + (vo - vb) * s * C - vb * 2 / R,
           (va - vo) / R + (vb - vo) * s * C]
    sol = sympy.solve(eqs, [va, vb, vo], dict=True)[0]
    num, den = sympy.fraction(sympy.cancel(sol[vo]))
    ceros = sympy.Poly(num, s).nroots(n=40)
    r = AF.calc_twin_t("1k", "100n")
    _ok(r)
    wz = max(abs(complex(z)) for z in ceros)
    assert abs(_f(r.valor["wn"]) / wz - 1) < 1e-12
    dp = sympy.Poly(den, s).all_coeffs()
    w0 = sympy.sqrt(dp[2] / dp[0])
    q = w0 / (dp[1] / dp[0])
    assert abs(r.valor["Q"] - Decimal(str(sympy.N(q, 40)))) < Decimal("1e-30")


def test_ci_an_47_figura_de_ruido_contra_mpmath():
    r = nl.calc_figura_ruido("5e-9", "1e-12", "1 kohm", "290")
    _ok(r)
    mpmath.mp.dps = 50
    k, t, rs = mpmath.mpf("1.380649e-23"), 290, 1000
    en, i_n = mpmath.mpf("5e-9"), mpmath.mpf("1e-12")
    f = 1 + (en ** 2 + (i_n * rs) ** 2) / (4 * k * t * rs)
    assert abs(r.valor["F"] - Decimal(mpmath.nstr(f, 40))) < Decimal("1e-30")
    # Rs óptima por minimización numérica (mpmath).
    rs_opt = mpmath.findroot(lambda x: mpmath.diff(
        lambda y: 1 + (en ** 2 + (i_n * y) ** 2) / (4 * k * t * y), x), 3000)
    assert abs(r.valor["Rs_opt"] - Decimal(mpmath.nstr(rs_opt, 30))) < Decimal("1e-20")


def test_ci_an_49_regulador_lineal_contra_balance_de_potencias():
    r = cv.calc_regulador_lineal("12 V", "5 V", "0.5 A", "5 mA", "1 V", "50", "25", "125")
    _ok(r)
    pin = Fraction(12) * (Fraction(1, 2) + Fraction(5, 1000))
    po = Fraction(5) * Fraction(1, 2)
    pd = pin - po
    assert Fraction(str(r.valor["Pd"])) == pd
    assert Fraction(str(r.valor["Tj"])) == 25 + 50 * pd
    # Io máx térmica: (Tjmax − Ta)/θ = Pd(Io) despejada aquí.
    io = (Fraction(125 - 25, 50) - 12 * Fraction(5, 1000)) / (12 - 5)
    assert abs(Fraction(str(r.valor["Io_max_termica"])) - io) < Fraction(1, 10 ** 40)


def test_ci_an_54_inl_dnl_contra_numpy():
    tab = ["0", "1.02", "1.95", "3.1", "3.9", "5.2", "5.9", "7.1"]
    for ajuste in ("extremos", "minimos_cuadrados"):
        r = sa.calc_inl_dnl("dac", tab, ajuste)
        _ok(r)
        y = np.array([float(x) for x in tab])
        x = np.arange(len(y))
        if ajuste == "extremos":
            b, a = (y[-1] - y[0]) / (len(y) - 1), y[0]
        else:
            b, a = np.polyfit(x, y, 1)
        inl = (y - (a + b * x)) / b
        dnl = np.diff(y) / b - 1
        inl_d = [float(v) for v in r.valor["INL"]]
        dnl_d = [float(v) for v in r.valor["DNL"]]
        assert np.max(np.abs(np.array(inl_d) - inl)) < 1e-12
        assert np.max(np.abs(np.array(dnl_d) - dnl)) < 1e-12


def test_ci_an_55_antialias_contra_scipy_buttord():
    r = sa.calc_antialias("48 kHz", "20 kHz", "60", "3.0103", "30 kHz")
    _ok(r)
    n, _wn = scipy_signal.buttord(2 * np.pi * 20e3, 2 * np.pi * 28e3, 3.0103, 60, analog=True)
    assert n == r.valor["n"]
    # Atenuación en fs − fB con el orden elegido (Butterworth analógico).
    b, a = scipy_signal.butter(int(r.valor["n"]), 2 * np.pi * _f(r.valor["fc"]), analog=True)
    _w, hh = scipy_signal.freqs(b, a, [2 * np.pi * 28e3])
    assert abs(-20 * np.log10(abs(hh[0])) - _f(r.valor["atenuacion_fs_fB"])) < 1e-6


@pytest.mark.external
@_sin_ngspice
def test_ci_an_56_muestreo_y_retencion_contra_ngspice():
    r = sa.calc_interruptor_sh("100 ohm", "10 kohm", "1 nF", "1 kohm", "10 pA", "12", "5 V",
                               "1 ms", "5 pC", "0.1 pF", "1 MHz")
    _ok(r)
    # Adquisición: el condensador de retención carga desde 0 hacia 5 V por
    # Rs + Ron; ngspice mide cuándo queda a LSB/2.
    lsb = 5 / 2 ** 12
    v = _ng(f"""sh
VS s 0 5
RS s x 1000
RON x h 100
CH h 0 1n ic=0
.options reltol=1e-9 abstol=1e-18
.control
tran 1n 30u uic
meas tran tacq when v(h)={5 - lsb / 2} rise=1
.endc
.end
""")
    assert abs(v["tacq"] / _f(r.valor["t_adquisicion"]) - 1) < 1e-3
    # droop es la pendiente dV/dt = Ileak/Ch; en t_hold cae Ileak·t_hold/Ch.
    assert abs(_f(r.valor["droop"]) - 10e-12 / 1e-9) < 1e-15
    assert abs(_f(r.valor["error_hold"]) - 10e-12 * 1e-3 / 1e-9) < 1e-18
    assert abs(_f(r.valor["feedthrough"]) - 0.1e-12 / (0.1e-12 + 1e-9)) < 1e-15


@pytest.mark.external
@_sin_ngspice
def test_ci_an_57_informe_contra_ngspice():
    from academic_core.domain.engineering.circuit import Circuit, Component
    from academic_core.domain.engineering.circuits.salidas import informe_practica
    from academic_core.domain.engineering.units import Quantity, parse_unit
    q = lambda v, u: Quantity(Decimal(v), parse_unit(u))  # noqa: E731
    c = Circuit("div")
    c.add(Component("V1", "V", q("10", "V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1000", "ohm"), {"1": "a", "2": "b"}))
    c.add(Component("R2", "R", q("3000", "ohm"), {"1": "b", "2": "0"}))
    doc = informe_practica(c, {}, titulo="divisor")
    texto = str(doc)
    # El informe lleva el netlist SPICE del circuito: se extrae y se simula
    # en ngspice; tiene que dar el divisor de 10 V con 1 k y 3 k (7,5 V).
    m = re.search(r"'code': '(.*?\\n\.end\\n)'", texto) or re.search(r"(\* .*?\\n\.end\\n)", texto)
    netlist = texto[texto.index("R1 a b"):texto.index(".end") + 4].replace("\\n", "\n")
    cuerpo = "inf\n" + netlist.replace(".end", "") + "\n.control\nop\nset numdgt=15\nprint v(b)\n.endc\n.end\n"
    v = _ng(cuerpo.replace("ohm", "").replace("10V", "10"))
    assert abs(v["v(b)"] - 7.5) < 1e-12
