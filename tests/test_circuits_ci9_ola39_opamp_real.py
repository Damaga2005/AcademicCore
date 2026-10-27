# SPDX-License-Identifier: MIT
"""CI-9 ola 39: op-amp real — deriva térmica, CMRR/PSRR(f), dos polos y CL.

Oráculos independientes:

- **sympy**: las ecuaciones nodales del op-amp ideal con `Vos`, `IB±` como
  fuentes (deriva) y el error de rechazo a una frecuencia.
- **mpmath** (60 cifras): la función de lazo cerrado `A(s)/(1 + A(s)β)` con
  dos polos y el lazo con la carga `Ro`–`CL`–(`R1 + Rf`) escritos aquí; el
  corte de −3 dB y el cruce de `|T| = 1` por barrido y bisección propios
  (`nroots` de sympy no converge con estos coeficientes).
- **ngspice** (``external``): el macromodelo en alterna (dos polos, lazo
  abierto con `CL`, fuente de error de CMRR con `E`/`H`/`C`) y el punto de
  trabajo con `Vos` e `IB` como fuentes.
- **hojas**: las filas de `OPAMPS` dicen su fuente y lo contrastado; aquí se
  fija el valor de lo contrastado (las cifras de los fragmentos de las hojas
  de TI/ST/onsemi/Burr-Brown citadas en el gate). No es una prueba de que la
  hoja diga eso: es la regresión de lo que se contrastó.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits import opamp_real_ext as X
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.opamp_lab import OPAMPS

sympy = pytest.importorskip("sympy")
_NGSPICE = shutil.which("ngspice_con") or shutil.which("ngspice")


def _todas(v):
    fallos = [(t, d) for t, ok, d in v.verificacion if not ok]
    assert not fallos, fallos


def _R(x):
    return sympy.Rational(str(x))


def _D(x):
    return Decimal(str(sympy.N(x, 60)))


# ---------------------------------------------------------------------------
# Tabla de hojas
# ---------------------------------------------------------------------------

def test_tabla_dice_su_fuente_y_lo_contrastado():
    for nombre, fila in OPAMPS.items():
        assert fila.get("_fuente"), nombre
        assert set(fila["_contrastado"]) <= {k for k in fila if not k.startswith("_")}
    # Valores contrastados (gate CI9-39 §1): TI LM741, LM358; ST/TI TL081;
    # Burr-Brown/TI OPA277.
    assert OPAMPS["741"]["psrr_db"] == "96" and OPAMPS["741"]["ib"] == "80e-9"
    assert OPAMPS["LM358"]["gbw"] == "0.7e6" and OPAMPS["LM358"]["ib"] == "20e-9"
    assert OPAMPS["LM358"]["cmrr_db"] == "80" and OPAMPS["LM358"]["vos"] == "3e-3"
    assert abs(Decimal(OPAMPS["OPA277"]["a0"]) / Decimal(10) ** (Decimal(134) / 20) - 1) < Decimal("1e-4")
    assert OPAMPS["TL081"]["gbw"] == "3e6" and OPAMPS["TL081"]["sr"] == "13e6"


def test_tabla_no_deja_campos_sin_clasificar():
    # Cierre de CI-9: cada dato está contrastado o declarado «la hoja no lo
    # da»; nunca las dos cosas, y toda condición se refiere a un contrastado.
    for nombre, fila in OPAMPS.items():
        datos = {k for k in fila if not k.startswith("_")}
        contrastado, libro = set(fila["_contrastado"]), set(fila["_no_en_hoja"])
        assert not contrastado & libro, nombre
        assert contrastado | libro == datos, (nombre, datos - contrastado - libro)
        assert set(fila.get("_condicion", {})) <= contrastado, nombre
    # Valores fijados en el cierre (fragmentos de las hojas): OPA277 Ri
    # diferencial 100 MΩ (antes 1e11, que no es ni el diferencial ni el de
    # modo común); TL081 A0 200 V/mV y swing ±13,5 V; LM358 V+ − 1,5 V a 5 V.
    assert OPAMPS["OPA277"]["ri"] == "1e8"
    assert OPAMPS["TL081"]["a0"] == "2e5" and OPAMPS["TL081"]["vsat"] == "13.5"
    assert OPAMPS["LM358"]["vsat"] == "3.5"
    assert OPAMPS["741"]["sr"] == "0.5e6" and OPAMPS["741"]["ri"] == "2e6"


def test_el_informe_separa_lo_que_la_hoja_no_da():
    from academic_core.domain.engineering.circuits.opamp_lab import analiza_opamp_real
    r = analiza_opamp_real("no_inversor", "1000", "9000", opamp="LM358")
    assert "sin contrastar: ninguno" in r.origen
    assert "la hoja no lo da (valor de libro): ri, ro" in r.origen


# ---------------------------------------------------------------------------
# Deriva térmica
# ---------------------------------------------------------------------------

def _deriva_sympy(r1, rf, rm, vos, ibm, ibp):
    vn, vo = sympy.symbols("vn vo")
    vp = vos - ibp * rm                       # V+ = Vos − IB+·R+ (op-amp ideal)
    sol = sympy.solve([vn - vp, -vn / r1 + (vo - vn) / rf - ibm], [vn, vo], dict=True)[0]
    return sol[vo]


@pytest.mark.parametrize("op,t,rm", [("741", "85", "0"), ("TL081", "85", "990"),
                                     ("TL081", "-40", "0"), ("OPA277", "125", "1000"),
                                     ("LM358", "0", "0")])
def test_deriva_contra_sympy(op, t, rm):
    d = X.deriva_termica(op, "no_inversor", "1000", "99000", rm, t)
    _todas(d)
    f = OPAMPS[op]
    dt = abs(_R(t) - 25)
    vos = _R(f["vos"]) + _R(f.get("tcvos", "0")) * dt
    if f.get("ib_dobla_c"):
        k = 2 ** ((_R(t) - 25) / _R(f["ib_dobla_c"]))
        ib, ios = _R(f["ib"]) * k, _R(f["ios"]) * k
    else:
        ib, ios = _R(f["ib"]), _R(f["ios"])
        assert not d.ib_modelada
    ref = _deriva_sympy(_R(1000), _R(99000), _R(rm), vos, ib - ios / 2, ib + ios / 2)
    assert abs(d.error_salida - _D(ref)) <= Decimal("1e-25") * max(abs(_D(ref)), Decimal(1))


def test_deriva_entradas_invalidas():
    with pytest.raises(EntradaInvalida):
        X.deriva_termica("741", temperatura="300")
    with pytest.raises(EntradaInvalida):
        X.deriva_termica("741", r1="0")


# ---------------------------------------------------------------------------
# CMRR y PSRR en frecuencia
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("op,f", [("741", "10"), ("741", "1000"), ("TL081", "50000"),
                                  ("OPA277", "100"), ("LM358", "20000")])
def test_rechazo_contra_sympy(op, f):
    r = X.rechazo_en_frecuencia(op, "1000", "9000", f=f, vc="1", rizado="0.1")
    _todas(r)
    d = OPAMPS[op]
    a0, gbw = _R(d["a0"]), _R(d["gbw"])
    fa = gbw / a0
    ff = _R(f)
    a = a0 / (1 + sympy.I * ff / fa)
    gr = 10
    g = a / (1 + a / gr)
    cm0 = 10 ** (_R(d["cmrr_db"]) / 20)
    ps0 = 10 ** (_R(d["psrr_db"]) / 20)
    e_cm = abs(sympy.N((1 + sympy.I * ff / fa) / cm0 * g, 60))
    e_ps = abs(sympy.N(sympy.Rational(1, 10) * (1 + sympy.I * ff / fa) / ps0 * g, 60))
    assert abs(r.error_vc / _D(e_cm) - 1) < Decimal("1e-25")
    assert abs(r.error_rizado / _D(e_ps) - 1) < Decimal("1e-25")
    # El CMRR en f cae a 20 dB/déc desde fa.
    cm_f = 20 * sympy.log(cm0 / abs(1 + sympy.I * ff / fa), 10)
    assert abs(r.cmrr_db_f - _D(cm_f)) < Decimal("1e-25")


# ---------------------------------------------------------------------------
# Dos polos
# ---------------------------------------------------------------------------

mpm = pytest.importorskip("mpmath")


def _raiz_ultima(g, lo, hi, puntos=4000):
    """Última raíz de `g` en [lo, hi] (barrido logarítmico + bisección, mpmath)."""
    mpm.mp.dps = 60
    xs = [lo * (hi / lo) ** (mpm.mpf(k) / puntos) for k in range(puntos + 1)]
    ultima = None
    for a, b in zip(xs, xs[1:]):
        if g(a) * g(b) <= 0:
            ultima = (a, b)
    a, b = ultima
    for _ in range(300):
        c = (a + b) / 2
        if g(a) * g(c) <= 0:
            b = c
        else:
            a = c
    return (a + b) / 2


def _dos_polos_mpmath(a0, gbw, f2, gr):
    """fH y margen de fase con la expresión del lazo cerrado escrita aquí."""
    mpm.mp.dps = 60
    a0, gbw, f2, gr = (mpm.mpf(str(x)) for x in (a0, gbw, f2, gr))
    fa = gbw / a0

    def a(f):
        return a0 / ((1 + 1j * f / fa) * (1 + 1j * f / f2))
    h0 = a0 / (1 + a0 / gr)
    fh = _raiz_ultima(lambda f: abs(a(f) / (1 + a(f) / gr)) - h0 / mpm.sqrt(2),
                      fa, gbw * 1000)
    fc = _raiz_ultima(lambda f: abs(a(f) / gr) - 1, fa, gbw * 1000)
    pm = 180 + mpm.degrees(mpm.arg(a(fc) / gr))
    return fh, pm


@pytest.mark.parametrize("op,r1,rf,f2", [("741", "1000", "1000", "2e6"),
                                         ("741", "1000", "0.001", "1.2e6"),
                                         ("TL081", "1000", "9000", "8e6"),
                                         ("OPA277", "1000", "1000", "1.5e6")])
def test_dos_polos_contra_sympy(op, r1, rf, f2):
    p = X.respuesta_dos_polos(op, r1, rf, f2=f2)
    _todas(p)
    d = OPAMPS[op]
    gr = 1 + _R(rf) / _R(r1)
    fh, pm = _dos_polos_mpmath(d["a0"], d["gbw"], f2, gr)
    assert abs(p.fh / Decimal(mpm.nstr(fh, 50)) - 1) < Decimal("1e-25")
    assert abs(p.margen_fase - Decimal(mpm.nstr(pm, 50))) < Decimal("1e-20")


def test_dos_polos_con_poco_margen_tiene_pico():
    # Seguidor con f2 = 1,2·GBW: margen ~ 50° y pico en lazo cerrado.
    p = X.respuesta_dos_polos("741", "1000", "0.001", f2="1.2e6")
    assert p.margen_fase < 60 and p.pico_db > Decimal("0.1")
    q = X.respuesta_dos_polos("741", "1000", "99000", f2="1.2e6")
    assert q.margen_fase > 85 and q.pico_db == 0


# ---------------------------------------------------------------------------
# Carga capacitiva
# ---------------------------------------------------------------------------

def _pm_cl_mpmath(a0, gbw, ro, cl, r1, rf):
    mpm.mp.dps = 60
    a0, gbw, ro, cl, r1, rf = (mpm.mpf(str(x)) for x in (a0, gbw, ro, cl, r1, rf))
    fa = gbw / a0

    def t(f):
        s_ = 2j * mpm.pi * f
        a = a0 / (1 + 1j * f / fa)
        z = 1 / (s_ * cl + 1 / (r1 + rf))
        return a * z / (z + ro) * r1 / (r1 + rf)
    fc = _raiz_ultima(lambda f: abs(t(f)) - 1, fa, gbw * 1000)
    return 180 + mpm.degrees(mpm.arg(t(fc)))


@pytest.mark.parametrize("op,cl", [("741", "1e-9"), ("741", "1e-7"), ("TL081", "1e-8"),
                                   ("LM358", "1e-6")])
def test_carga_capacitiva_contra_sympy(op, cl):
    c = X.carga_capacitiva(op, "1000", "0", cl=cl)
    _todas(c)
    d = OPAMPS[op]
    pm = _pm_cl_mpmath(d["a0"], d["gbw"], d["ro"], cl, 1000, "0.001")
    assert abs(c.margen_fase - Decimal(mpm.nstr(pm, 50))) < Decimal("1e-20")
    assert c.margen_fase < c.margen_fase_sin_cl


# ---------------------------------------------------------------------------
# ngspice
# ---------------------------------------------------------------------------

def _corre(texto, vectores):
    with tempfile.TemporaryDirectory() as dd:
        ruta, datos = os.path.join(dd, "o.cir"), os.path.join(dd, "o.dat")
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(texto.replace("@DATOS@", f"wrdata {datos} {vectores}"))
        subprocess.run([_NGSPICE, "-b", ruta], capture_output=True, text=True, timeout=600)
        with open(datos, encoding="utf-8") as fh:
            return [tuple(float(x) for x in l.split()) for l in fh if l.strip()]


def _macro(a0, gbw, f2=None, mas="p", menos="n", sal="o", ro=0.0):
    import math
    fa = gbw / a0
    t = [f"EA x 0 {mas} {menos} {a0}", "RP x y 1000", f"CP y 0 {1 / (2 * math.pi * fa * 1000)}"]
    ult = "y"
    if f2:
        t += ["EB2 x2 0 y 0 1", "RP2 x2 y2 1000", f"CP2 y2 0 {1 / (2 * math.pi * f2 * 1000)}"]
        ult = "y2"
    if ro:
        t += [f"EB z 0 {ult} 0 1", f"RO z {sal} {ro}"]
    else:
        t += [f"EB {sal} 0 {ult} 0 1"]
    return "\n".join(t)


externo = [pytest.mark.external,
           pytest.mark.skipif(_NGSPICE is None, reason="ngspice no está instalado")]


@pytest.mark.parametrize("op,r1,rf,f2", [("741", "1000", "1000", "2e6"),
                                         ("TL081", "1000", "9000", "8e6")])
@pytest.mark.external
@pytest.mark.skipif(_NGSPICE is None, reason="ngspice no está instalado")
def test_dos_polos_contra_ngspice(op, r1, rf, f2):
    p = X.respuesta_dos_polos(op, r1, rf, f2=f2)
    d = OPAMPS[op]
    a0, gbw = float(d["a0"]), float(d["gbw"])
    fh = float(p.fh)
    filas = _corre(f"""dp
VIN i 0 dc 0 ac 1
R1 n 0 {r1}
RF n o {rf}
{_macro(a0, gbw, float(f2), mas="i")}
.control
ac lin 2001 {fh * 0.98} {fh * 1.02}
@DATOS@
.endc
.end
""", "vm(o)")
    h0 = float(d["a0"]) / (1 + float(d["a0"]) / (1 + float(rf) / float(r1)))
    objetivo = h0 / 2 ** 0.5
    cruce = None
    for (f0, m0), (f1, m1) in zip(filas, filas[1:]):
        if m0 >= objetivo > m1:
            cruce = f0 + (m0 - objetivo) * (f1 - f0) / (m0 - m1)
    assert cruce is not None
    assert abs(cruce / fh - 1) < 1e-6


@pytest.mark.parametrize("op,cl", [("741", "1e-7"), ("TL081", "1e-8")])
@pytest.mark.external
@pytest.mark.skipif(_NGSPICE is None, reason="ngspice no está instalado")
def test_carga_capacitiva_contra_ngspice(op, cl):
    import math
    c = X.carga_capacitiva(op, "1000", "0", cl=cl)
    d = OPAMPS[op]
    fc = float(c.f_cruce)
    filas = _corre(f"""cl
VT t 0 dc 0 ac 1
R1 n 0 1000
RF n o 0.001
CL o 0 {cl}
{_macro(float(d["a0"]), float(d["gbw"]), mas="t", menos="0", ro=float(d["ro"]))}
.control
ac lin 1 {fc} {fc}
@DATOS@
.endc
.end
""", "vr(n) vi(n)")
    re_, im_ = filas[0][1], filas[0][3]
    assert abs(math.hypot(re_, im_) - 1) < 1e-6
    pm = 180 + math.degrees(math.atan2(im_, re_))
    assert abs(pm - float(c.margen_fase)) < 1e-4


@pytest.mark.parametrize("op,f", [("741", "1000"), ("TL081", "50000")])
@pytest.mark.external
@pytest.mark.skipif(_NGSPICE is None, reason="ngspice no está instalado")
def test_rechazo_contra_ngspice(op, f):
    import math
    r = X.rechazo_en_frecuencia(op, "1000", "9000", f=f, vc="1", rizado="0")
    d = OPAMPS[op]
    a0, gbw = float(d["a0"]), float(d["gbw"])
    fa = gbw / a0
    cm0 = 10 ** (float(d["cmrr_db"]) / 20)
    cx = 1e-9
    filas = _corre(f"""rec
VS s 0 dc 0 ac 1
E0 u 0 s 0 {1 / cm0}
VM s w 0
CX w 0 {cx}
H1 p u VM {1 / (cm0 * 2 * math.pi * fa * cx)}
R1 n 0 1000
RF n o 9000
{_macro(a0, gbw)}
.control
ac lin 1 {f} {f}
@DATOS@
.endc
.end
""", "vm(o)")
    assert abs(filas[0][1] / float(r.error_vc) - 1) < 1e-6


@pytest.mark.external
@pytest.mark.skipif(_NGSPICE is None, reason="ngspice no está instalado")
def test_deriva_contra_ngspice_op():
    d = X.deriva_termica("TL081", "no_inversor", "1000", "99000", "990", "85")
    f = OPAMPS["TL081"]
    k = 2 ** (60 / 10)
    ib, ios = float(f["ib"]) * k, float(f["ios"]) * k
    vos = float(f["vos"]) + float(f["tcvos"]) * 60
    filas = _corre(f"""dr
RM p 0 990
VOS q p {vos}
IBM n 0 {ib - ios / 2}
IBP p 0 {ib + ios / 2}
R1 n 0 1000
RF n o 99000
EOP o 0 q n 1e9
.options reltol=1e-12 abstol=1e-20 vntol=1e-15
.control
op
@DATOS@
.endc
.end
""", "v(o)")
    # Ganancia 1e9 (con 1e12 el redondeo de v(n), ~1e-18 V, ya pesa 1e-6 en la
    # salida): el error de ganancia finita, G_ruido/A = 1e-7, se corrige.
    esperado = float(d.error_salida) / (1 + 100 / 1e9)
    assert abs(filas[0][1] / esperado - 1) < 5e-8          # wrdata da 8 cifras
