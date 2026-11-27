# SPDX-License-Identifier: MIT
"""CI-9 ola 40 contra **ngspice 42 y 47** (``external``).

- Ruido de un emisor común con **BJT real** (Gummel-Poon con `KF`, `AF`) y de
  una fuente común con **MOS de nivel 1**: el `.noise` de ngspice frente a
  `analiza_ruido` con el punto de trabajo que da el propio `.op` de ngspice
  (gm, gπ, IC, IB, ID): el dominio recibe el circuito de pequeña señal y las
  corrientes, y ngspice resuelve el circuito real.
- Ruido **correlado**: una resistencia de ruido cuya corriente se reparte en
  `en` (fuente H) e `in` (fuente F), más fuentes independientes; ρ conocida.
- **LDO**: PSRR en alterna y el transitorio de carga (rampa) del mismo modelo
  de pequeña señal escrito aquí como netlist.
"""

from __future__ import annotations

import math
import os
import shutil
import subprocess
import tempfile
from decimal import Decimal

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import ldo
from academic_core.domain.circuits.circuits.contrato import con_precision
from academic_core.domain.circuits.circuits.ruido_circuito import analiza_ruido
from academic_core.domain.circuits.units import Quantity, parse_unit

_NGSPICE = shutil.which("ngspice_con") or shutil.which("ngspice")
pytestmark = [pytest.mark.external,
              pytest.mark.skipif(_NGSPICE is None, reason="ngspice no está instalado")]


def _q(v, u):
    return Quantity(Decimal(str(v)), parse_unit(u))


def _ng(texto: str) -> dict:
    """Ejecuta y devuelve los `print` con `nombre = valor`."""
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
                valores[k.strip()] = float(v.split()[0])
            except ValueError:
                pass
    return valores


def test_ruido_bjt_real_contra_ngspice():
    v = _ng("""ce
.model qn npn(IS=1e-15 BF=100 KF=1e-14 AF=1)
VCC vcc 0 10
VS vs 0 dc 0 ac 1
RS vs m 1000
CB m b 1
VBB bb 0 1.4
RB bb b 70000
RC vcc c 5000
Q1 c b 0 qn
.options temp=27 tnom=27
.control
op
set numdgt=15
print @q1[ic] @q1[ib] @q1[gm] @q1[gpi]
noise v(c) VS dec 40 10 1e6
setplot noise2
print onoise_total
.endc
.end
""")
    c = Circuit("ce")
    c.add(Component("V1", "V", _q(0, "V"), {"+": "vs", "-": "0"}))
    c.add(Component("R1", "R", _q(1000, "ohm"), {"1": "vs", "2": "m"}))
    c.add(Component("C1", "C", _q(1, "F"), {"1": "m", "2": "b"}))
    c.add(Component("R2", "R", _q(70000, "ohm"), {"1": "b", "2": "0"}))
    c.add(Component("R3", "R", _q(repr(1 / v["@q1[gpi]"]), "ohm"), {"1": "b", "2": "0"}))
    c.add(Component("G1", "G", _q(repr(v["@q1[gm]"]), "S"), {"+": "c", "-": "0"},
                    {"cp": "b", "cn": "0"}))
    c.add(Component("R4", "R", _q(5000, "ohm"), {"1": "c", "2": "0"}))
    with con_precision():
        a = analiza_ruido(c, "c", "10", "1e6", temperatura="300.15", transistores={
            "G1": {"tipo": "bjt", "ic": repr(v["@q1[ic]"]), "ib": repr(v["@q1[ib]"]),
                   "kf": "1e-14", "af": "1"}}, sin_termico=("R3",))
    assert a.certificado
    assert abs(float(a.total_rms) / v["onoise_total"] - 1) < 1e-5


def _version_ngspice() -> int:
    out = subprocess.run([_NGSPICE, "-v"], capture_output=True, text=True, timeout=60).stdout
    import re
    m = re.search(r"ngspice-(\d+)", out)
    return int(m.group(1)) if m else 0


#: NLEV del MOS1 de ngspice 47 → forma de `analiza_ruido` (medido el 2026-11-27 con ngspice 47:
#: sin NLEV, ngspice 47 hace lo de NLEV=2; la forma de ngspice 42, «wl_cox2», ya no existe en él)
NLEV_47 = {"NLEV=0": "cox_l2", "NLEV=1": "wl_cox", "NLEV=2": "gm2_wl_cox", "NLEV=3": "gm2_wl_cox",
           "": "gm2_wl_cox"}


@pytest.mark.parametrize("nlev", ["", "NLEV=0", "NLEV=1", "NLEV=2", "NLEV=3"], ids=lambda x: x or "defecto")
def test_ruido_mos_real_contra_ngspice(nlev):
    version = _version_ngspice()
    if 42 < version < 47:
        pytest.skip(f"ngspice {version}: solo se midieron la 42 y la 47")
    if version < 47 and nlev:
        pytest.skip(f"NLEV es de ngspice 47 (aquí ngspice {version})")
    forma = NLEV_47[nlev] if version >= 47 else "wl_cox2"
    v = _ng(f"""cs
.model nm nmos(level=1 VTO=1 KP=50e-6 KF=1e-25 AF=1 TOX=1e-8 LAMBDA=0 {nlev})
VDD vdd 0 10
VS vs 0 dc 0 ac 1
RS vs m 1000
CG m g 1
VG gg 0 2
RG gg g 1e6
RD vdd d 10000
M1 d g 0 0 nm L=2u W=20u
.options temp=27 tnom=27
.control
op
set numdgt=15
print @m1[id] @m1[gm]
noise v(d) VS dec 40 10 1e6
setplot noise2
print onoise_total
.endc
.end
""")
    c = Circuit("cs")
    c.add(Component("V1", "V", _q(0, "V"), {"+": "vs", "-": "0"}))
    c.add(Component("R1", "R", _q(1000, "ohm"), {"1": "vs", "2": "m"}))
    c.add(Component("C1", "C", _q(1, "F"), {"1": "m", "2": "g"}))
    c.add(Component("R2", "R", _q("1e6", "ohm"), {"1": "g", "2": "0"}))
    c.add(Component("G1", "G", _q(repr(v["@m1[gm]"]), "S"), {"+": "d", "-": "0"},
                    {"cp": "g", "cn": "0"}))
    c.add(Component("R4", "R", _q(10000, "ohm"), {"1": "d", "2": "0"}))
    # Cox = ε_ox/t_ox con la ε del SiO2 de ngspice (3,9·ε0).
    cox = Decimal("3.9") * Decimal("8.854214871e-12") / Decimal("1e-8")
    with con_precision():
        a = analiza_ruido(c, "d", "10", "1e6", temperatura="300.15", transistores={
            "G1": {"tipo": "mos", "gm": repr(v["@m1[gm]"]), "id": repr(v["@m1[id]"]),
                   "kf": "1e-25", "af": "1", "cox": cox, "l": "2e-6", "w": "20e-6",
                   "flicker": forma}})
    assert abs(float(a.total_rms) / v["onoise_total"] - 1) < 1e-5


@pytest.mark.parametrize("signo", [1, -1])
def test_ruido_correlado_contra_ngspice(signo):
    # i_n de RN (4kT/RN) reparte: en_c = ke·i_n (H en serie con +) e
    # in_c = ki·i_n (F que saca corriente del nudo +); más en, in propios.
    rs, rn = 10000.0, 1000.0
    ke, ki = 2e3, signo * 2e-3
    kt = 1.380649e-23 * 300.15
    sn = 4 * kt / rn                                   # A²/Hz de RN
    en_i, in_i = 5e-9, 0.5e-12                         # partes independientes
    en = math.sqrt(ke * ke * sn + en_i ** 2)
    i_n = math.sqrt(ki * ki * sn + in_i ** 2)
    rho = ke * ki * sn / (en * i_n)
    # Fuentes independientes con resistencias de ruido equivalentes:
    re = en_i ** 2 / (4 * kt)                          # e² = 4kT·Re
    ri = 4 * kt / in_i ** 2                            # i² = 4kT/Ri
    # Orden del dominio: Rs hasta el nudo p (con in y RI a masa) y en en
    # serie con la entrada del op-amp, por donde no circula corriente.
    v = _ng(f"""cor
VS s 0 dc 0 ac 1
RS s p {rs}
RI p 0 {ri}
F1 p 0 VN {ki}
VN n 0 0
RN n 0 {rn}
RE p b {re}
H1 q b VN {ke}
EO o 0 q o 1e9
.options temp=27 tnom=27
.control
noise v(o) VS lin 201 1 1001
setplot noise2
print onoise_total
.endc
.end
""")
    # La RI (in independiente como resistencia de ruido, 4kT/RI = in_i²) está
    # en los dos circuitos: carga el nudo p igual.
    c = Circuit("seg")
    c.add(Component("V1", "V", _q(0, "V"), {"+": "s", "-": "0"}))
    c.add(Component("R1", "R", _q(rs, "ohm"), {"1": "s", "2": "p"}))
    c.add(Component("R9", "R", _q(repr(ri), "ohm"), {"1": "p", "2": "0"}))
    c.add(Component("O1", "O", None, {"+": "p", "-": "o", "o": "o"}))
    with con_precision():
        a = analiza_ruido(c, "o", "1", "1001", temperatura="300.15",
                          opamps={"O1": {"en": repr(math.sqrt(ke * ke * sn)),
                                         "in": repr(math.sqrt(ki * ki * sn)),
                                         "rho": str(signo)}},
                          sin_termico=())
        b = analiza_ruido(c, "o", "1", "1001", temperatura="300.15",
                          opamps={"O1": {"en": repr(en_i)}})
    # Total del dominio: parte correlada (ρ = ±1) + parte independiente (en_i
    # y la RI como térmica) sin doble cuenta del térmico de Rs y RI.
    termicos = sum(v2 for n, v2, _p in a.contribuciones if "térmico" in n)
    dom = math.sqrt(float(a.total_rms) ** 2 + float(b.total_rms) ** 2 - float(termicos))
    assert abs(dom / v["onoise_total"] - 1) < 1e-4
    assert abs(rho) <= 1


DATOS = ("1000", "10e3", "0.1", "10000", "100", "1e-6", "1", "10000", "10000", "1e6")


def _netlist_ldo(extra: str, rizado: bool) -> str:
    A, fa, g, rop, RL, C, E, R1, R2, f2 = (float(x) for x in DATOS)
    return f"""ldo
VIN vin 0 dc 0 {'ac 1' if rizado else ''}
GM vin o vin g {g}
RO vin o {rop}
RL o 0 {RL}
RESR o k {E}
CO k 0 {C}
R1 o fb {R1}
R2 fb 0 {R2}
EA x 0 fb 0 {A}
RA x y 1000
CA y 0 {1 / (2 * math.pi * fa * 1000)}
EB z 0 y 0 1
RG z g 1000
CG g 0 {1 / (2 * math.pi * f2 * 1000)}
{extra}
.options reltol=1e-9 abstol=1e-18 vntol=1e-15
"""
# (En SPICE la corriente de «G n+ n−» sale de n+: GM vin o inyecta en o.)


def test_psrr_ldo_contra_ngspice():
    r = ldo.psrr_ldo(*DATOS)
    for f, psrr, _m in r["PSRR"]:
        v = _ng(_netlist_ldo("", True) + f""".control
ac lin 1 {float(f)} {float(f)}
set numdgt=15
print vdb(o)
.endc
.end
""")
        assert abs(-v["vdb(o)"] - float(psrr)) < 1e-6


def test_transitorio_carga_ldo_contra_ngspice():
    r = ldo.transitorio_carga_ldo(*DATOS, por_paso=1500)
    _lazo, info = ldo.lazo_ldo(*DATOS)
    tau = 1 / (2 * math.pi * min(float(DATOS[1]), float(info["f_salida"])))
    tf = 5 * tau
    h = tf / 1500
    t0, tsub = 10 * h, 4 * h
    filas = _ng(_netlist_ldo(f"IL o 0 pulse(0 0.01 {t0} {tsub} {tsub} 1 0)", False) + f""".control
tran {h / 4} {tf + t0} 0 {h / 4}
meas tran vmin min v(o)
meas tran tmin when v(o)=vmin
meas tran vfin find v(o) at={tf + t0}
.endc
.end
""")
    assert abs(filas["vmin"] / float(r["caida_max"]) - 1) < 1e-4
    assert abs(filas["vfin"] / float(r["valor_final"]) - 1) < 1e-3
