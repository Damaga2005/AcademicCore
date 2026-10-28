# SPDX-License-Identifier: MIT
"""rbb pequeña y rbb en el promediado (gate CI9-53).

1. **rbb ≲ 0,1 Ω.** El polo `−1/(rbb·Cπ)` separa los módulos de las raíces
   de `det(G + sC)` muchos órdenes de magnitud y Durand-Kerner (desde una
   circunferencia) se quedaba sin pasos: el balance fallaba cerrado.
   Ahora, si DK no converge, Aberth desde el polígono de Newton
   (`filtros_mna_s._aberth_poligono`, con la puerta del error hacia atrás
   componente a componente). En Floquet, el espectro en coma flotante
   perdía precisión con 1/rbb ≫ s·C: el MNA se pasa a coma flotante tras el
   cambio de variables del supernudo (`_Floquet._mna_flotante`).
   Oráculos: raíces conocidas y `mpmath.polyroots`; el QZ de scipy de
   `(G, C)`; la continuidad lineal en rbb → 0 hasta 1e-12 Ω.
2. **rbb en la descriptiva y en el promediado** («descriptiva», «balance»):
   la descriptiva con rbb es la red de `_circuito_hb` (eliminación y
   bisección); en banda base `δI = (c_v·(δvb − δve) + c_x·δx)/(1 + c_v·rbb/β)`.
   Oráculos: el balance de un armónico (otra formulación: Newton sobre la
   `H` del puerto); Floquet (rbb en toda la red, sin promediar); ngspice
   (valores medidos del CI9-52); un mutante sin el factor de banda base.
"""

from __future__ import annotations

import importlib.util
import sys
from decimal import Decimal
from pathlib import Path

import pytest

from academic_core.domain.engineering.circuits import filtros_mna_s as F
from academic_core.domain.engineering.circuits import osciladores_rf_real as R
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.engineering.circuits.osciladores import (
    disena_colpitts,
    disena_cristal,
    disena_hartley,
)
from academic_core.domain.engineering.control.poly import durand_kerner_roots, make_polynomial

_PIERCE = ("100e-12", "100e-12", "160")
# Umbral lineal de ngspice (CI9-52, 100 ppc; `test_circuits_ci9_floquet_rbb_ngspice.py`).
_NG_COLPITTS_RBB = 4.777688e-7


def _colpitts():
    with con_precision():
        return disena_colpitts("10e-6", "1e-9", "4e-9")


def _cristal():
    with con_precision():
        return disena_cristal("25e-3", "1e-12", "5e-12", "160")


# -- 1. Aberth desde el polígono de Newton -------------------------------------------------

def _coefs(raices):
    """Coeficientes ascendentes de Π(u − r) (Decimal, raíces reales)."""
    c = [Decimal(1)]
    for r in raices:
        nuevo = [Decimal(0)] * (len(c) + 1)
        for i, a in enumerate(c):
            nuevo[i + 1] += a
            nuevo[i] -= a * r
        c = nuevo
    return c


@pytest.mark.parametrize("raices", [
    [Decimal("-1e-6"), Decimal("-3e-3"), Decimal("-2"), Decimal("-7e2"), Decimal("-4e6")],
    [Decimal("-2e-4"), Decimal("-5e-4"), Decimal("1.5"), Decimal("-4e4"), Decimal("-9e8"),
     Decimal("-1e12")],
])
def test_aberth_poligono_con_raices_conocidas(raices):
    with con_precision():
        c = _coefs(raices)
        z = F._aberth_poligono(c)
    assert z is not None
    for r in raices:
        mejor = min(z, key=lambda v: (v.re - r) ** 2 + v.im ** 2)
        assert abs(mejor.re / r - 1) < Decimal("1e-25") and abs(mejor.im) < Decimal("1e-25") * abs(r)


def test_aberth_poligono_contra_mpmath_y_dk():
    mp = pytest.importorskip("mpmath")
    # Coeficientes del det del Colpitts con rbb = 0,1 Ω (CI9-52 §1, el caso que fallaba).
    with con_precision():
        tr = R.Transistor(cpi=Decimal("20e-12"), cmu=Decimal("2e-12"))
        lin, _e = R._circuito_hb(_colpitts(), Decimal(1000), tr, Decimal(1000), Decimal("100e-9"),
                                 Decimal("4.7e-7"), gm=Decimal("0.0385"), bd=Decimal("1e5"),
                                 rbb=Decimal("0.1"))
        red = F.MnaS(lin)
        w = Decimal("11216862.855")
        c = red.coeficientes_det(w)
        mayor = max(abs(x) for x in c)
        c = [x if abs(x) > Decimal("1e-30") * mayor else Decimal(0) for x in c]
        while c[-1] == 0:
            c.pop()
        assert durand_kerner_roots(make_polynomial(tuple(reversed(c)))).status != "completed"
        z = F._aberth_poligono(c)
        polos = red.polos(w)
    assert z is not None
    mp.mp.dps = 50
    ref = mp.polyroots([mp.mpf(str(x)) for x in reversed(c)], maxsteps=400, extraprec=400)
    for r in ref:
        assert min(abs(complex(float(v.re), float(v.im)) - complex(r)) for v in z) \
            <= 1e-20 * abs(complex(r))
    # El polo rápido es el de rbb·Cπ (con Cπ en serie con CE·C2 por la base interna).
    rapido = min(polos, key=lambda p: p.re)
    assert -5e11 < float(rapido.re) < -4e11


def test_aberth_poligono_falla_cerrado():
    with con_precision():
        c = _coefs([Decimal("-1e-3"), Decimal("-1e3")])
        assert F._aberth_poligono(c, pasos=0) is None          # sin pasos no pasa la puerta
        assert F._aberth_poligono([Decimal(0)] + c[1:]) is None
        assert F._aberth_poligono([Decimal(1)]) is None


def test_polos_con_rbb_pequena_son_los_de_qz():
    pytest.importorskip("scipy")
    import numpy as np
    from scipy.linalg import eig
    with con_precision():
        tr = R.Transistor(cpi=Decimal("20e-12"), cmu=Decimal("2e-12"))
        lin, _e = R._circuito_hb(_colpitts(), Decimal(1000), tr, Decimal(1000), Decimal("100e-9"),
                                 Decimal("4.7e-7"), gm=Decimal("0.0385"), bd=Decimal("1e5"),
                                 rbb=Decimal("0.001"))
        red = F.MnaS(lin)
        polos = [complex(float(p.re), float(p.im)) for p in red.polos(Decimal("1.12e7"))]
    g = np.array([[float(x) for x in fila] for fila in red.g])
    c = np.array([[float(x) for x in fila] for fila in red.cap])
    lam = eig(-g, c, right=False)
    lam = lam[np.isfinite(lam)]
    lam = lam[np.abs(lam) < 1e20]
    assert len(lam) == len(polos)
    for p in polos:
        assert min(abs(lam - p)) <= 1e-7 * abs(p) + 1e-6, p


def test_balance_con_rbb_pequena_es_lineal_hasta_1e_12():
    osc = _colpitts()
    kw = dict(beta="1e5", r_base="1000", cb="100e-9", ce="4.7e-7", cpi="20e-12", cmu="2e-12",
              temperatura="300.15", armonicos=6, puntos=128, verifica_truncacion=False)
    sin = R.amplitud_balance_armonico(osc, "1000", "1e-3", **kw)
    d = {}
    for rb in ("0.1", "1e-6", "1e-9", "1e-12"):
        a = R.amplitud_balance_armonico(osc, "1000", "1e-3", r_bb=rb, **kw)
        assert all(ok for _t, ok, _d in a.verificacion), (rb, a.verificacion)
        d[rb] = (a.x / sin.x - 1, a.f / sin.f - 1)
    for grande, chica in (("1e-6", "1e-9"), ("1e-9", "1e-12")):
        assert abs(d[chica][1] / d[grande][1] - Decimal("1e-3")) < Decimal("1e-5")
        assert abs(d[chica][0] / d[grande][0] - Decimal("1e-3")) < Decimal("1e-4")
    assert abs(d["1e-12"][0]) < Decimal("1e-15") and abs(d["1e-12"][1]) < Decimal("1e-15")


@pytest.mark.parametrize("rbb", ["1e-3", "1e-6", "1e-9"])
def test_espectro_de_floquet_con_rbb_pequena(rbb):
    # Sin el supernudo: con 1e-3 Ω Aberth no convergía y con 1e-9 Ω el cociente era 2,8e-4.
    with con_precision():
        tr = R.Transistor(cpi=Decimal("10e-12"), cmu=Decimal("1e-12"))
        cr = _cristal()
        nb = R._NucleoBalance(cr, Decimal(2000), Decimal("4e-5"), R.tension_termica("300.15"),
                              Decimal("1e5"), Decimal("1e6"), tr, None, Decimal("3.6e-8"), None,
                              6, 128, cristal=R._cristal_dominio(_PIERCE), rbb=Decimal(rbb))
        x, f = R._descriptiva_cristal(cr, Decimal(2000), tr, Decimal("1e6"), Decimal("1e5"),
                                      Decimal("4e-5"), R._cristal_dominio(_PIERCE),
                                      rbb=Decimal(rbb))
        u = nb.resuelve(x, nb.pi2 * f, Decimal("4e-5"))
        esp = R._Floquet(nb, u[0], u[1], u[2:], Decimal("4e-5"), 6).espectro()
    assert esp.convergio and esp.cociente < 1e-11, (esp.iteraciones, esp.cociente)


def test_supernudo_no_cambia_h_ni_el_espectro():
    # Con rbb = 200 Ω el espectro con y sin la transformación coincide (coma flotante).
    with con_precision():
        tr = R.Transistor(cpi=Decimal("10e-12"), cmu=Decimal("1e-12"))
        cr = _cristal()
        nb = R._NucleoBalance(cr, Decimal(2000), Decimal("4e-5"), R.tension_termica("300.15"),
                              Decimal("1e5"), Decimal("1e6"), tr, None, Decimal("4.3e-8"), None,
                              6, 128, cristal=R._cristal_dominio(_PIERCE), rbb=Decimal(200))
        x, f = R._descriptiva_cristal(cr, Decimal(2000), tr, Decimal("1e6"), Decimal("1e5"),
                                      Decimal("4e-5"), R._cristal_dominio(_PIERCE),
                                      rbb=Decimal(200))
        u = nb.resuelve(x, nb.pi2 * f, Decimal("4e-5"))
        fl = R._Floquet(nb, u[0], u[1], u[2:], Decimal("4e-5"), 6)
    import numpy as np
    g, c, q, r = fl._mna_flotante()
    for s in (0.3j * float(fl.w), 1234.5 + 2.2j * float(fl.w)):
        h = complex(np.array(r) @ np.linalg.solve(np.array(g) + s * np.array(c), -np.array(q)))
        with con_precision():
            from academic_core.domain.engineering.math.decimal_complex import DecimalComplex as DC
            z = nb.h(DC(Decimal(repr(s.real)), Decimal(repr(s.imag))), None)
        assert abs(h / complex(float(z.re), float(z.im)) - 1) < 1e-12


# -- 2. rbb en la descriptiva y en el promediado -------------------------------------------

def test_descriptiva_con_rbb_es_el_balance_de_un_armonico():
    osc = _colpitts()
    kw = dict(beta="1e5", r_base="1000", cpi="20e-12", cmu="2e-12")
    sin = R.amplitud_estabilizada(osc, "1000", "1e-3", **kw)
    casi = R.amplitud_estabilizada(osc, "1000", "1e-3", r_bb="1e-9", **kw)
    assert abs(casi.x / sin.x - 1) < Decimal("1e-12") and abs(casi.f / sin.f - 1) < Decimal("1e-12")
    a = R.amplitud_estabilizada(osc, "1000", "1e-3", r_bb="100", **kw)
    assert all(ok for _t, ok, _d in a.verificacion), a.verificacion
    assert any("eliminación coincide con la bisección" in t for t, _ok, _d in a.verificacion)
    h = R.amplitud_balance_armonico(osc, "1000", "1e-3", armonicos=1, puntos=64, r_bb="100",
                                    temperatura="300.15", **kw)
    fila = [f for f in h.verificacion if f[0] == "un armónico sin CB ni CE: es la función descriptiva"]
    assert fila and fila[0][1], h.verificacion
    assert abs(h.x / a.x - 1) < Decimal("1e-30") and abs(h.f / a.f - 1) < Decimal("1e-30")
    assert abs(a.f / sin.f - 1) > Decimal("1e-3")          # rbb = 100 Ω sí mueve f


def test_descriptiva_del_hartley_con_rbb():
    with con_precision():
        osc = disena_hartley("10e-6", "5e-6", "1e-9", "2e-6")
    a = R.amplitud_estabilizada(osc, "1000", "1e-4", beta="1e5", r_bb="50")
    assert all(ok for t, ok, _d in a.verificacion if not t.startswith("la aproximación")), \
        a.verificacion
    casi = R.amplitud_estabilizada(osc, "1000", "1e-4", beta="1e5", r_bb="1e-9")
    sin = R.amplitud_estabilizada(osc, "1000", "1e-4", beta="1e5")
    assert abs(casi.x / sin.x - 1) < Decimal("1e-12")


def test_promediado_con_rbb_colpitts():
    kw = dict(cb="100e-9", r_base="1000", beta="1e5", temperatura="300.15", r_bb="100",
              cpi="20e-12", cmu="2e-12")
    d = R.estabilidad_amplitud(_colpitts(), "1000", "1e-3", "4.7e-7", **kw)
    assert all(ok for _t, ok, _d in d.verificacion), [t for t, ok, _d in d.verificacion if not ok]
    assert d.estable is True
    assert abs(float(d.ce_critica) / 4.75893202011783e-7 - 1) < 1e-9
    assert abs(float(d.ce_critica) / _NG_COLPITTS_RBB - 1) < 5e-3            # −0,39 %
    assert any("rbb = 100" in s for s in d.supuestos)


@pytest.mark.slow
def test_promediado_del_balance_con_rbb_colpitts():
    kw = dict(cb="100e-9", r_base="1000", beta="1e5", temperatura="300.15", r_bb="100",
              cpi="20e-12", cmu="2e-12", modelo="balance", armonicos=12, puntos=256)
    b = R.estabilidad_amplitud(_colpitts(), "1000", "1e-3", "4.7e-7", **kw)
    assert all(ok for _t, ok, _d in b.verificacion), [t for t, ok, _d in b.verificacion if not ok]
    assert abs(float(b.ce_critica) / 4.77364402691529e-7 - 1) < 1e-9
    # Más cerca de ngspice (−0,085 %) y de Floquet con rbb (0,477632 µF) que la descriptiva.
    assert abs(float(b.ce_critica) / _NG_COLPITTS_RBB - 1) < 1e-3
    assert abs(float(b.ce_critica) / 4.77632135190028e-7 - 1) < 1e-3


def _mutante_sin_factor():
    fuente = Path(R.__file__)
    texto = fuente.read_text(encoding="utf-8")
    viejo = '            fac = _UNO + k["c_v"] * rbbd / bd\n'
    assert texto.count(viejo) == 1
    nombre = "academic_core.domain.engineering.circuits._mutante_ci9_53_rbb"
    spec = importlib.util.spec_from_loader(nombre, loader=None)
    mod = importlib.util.module_from_spec(spec)
    mod.__package__ = "academic_core.domain.engineering.circuits"
    sys.modules[nombre] = mod
    try:
        exec(compile(texto.replace(viejo, "            fac = _UNO\n"), str(fuente), "exec"),
             mod.__dict__)
    finally:
        sys.modules.pop(nombre, None)
    return mod


def test_factor_de_banda_base_con_beta_100():
    # Con β = 100 el factor 1 + c_v·rbb/β ≈ 1,04 se nota (con β = 1e5 es 1 + 4e-5
    # y ninguna prueba lo vería). Oráculo: el umbral lineal de ngspice con RB y
    # CJE, CJC constantes (MJ = 0), 0,509856 µF (test_circuits_ci9_53_ngspice).
    kw = dict(cb="100e-9", r_base="1000", beta="100", temperatura="300.15", r_bb="100",
              cpi="20e-12", cmu="2e-12")
    bien = R.estabilidad_amplitud(_colpitts(), "1000", "1e-3", "4.7e-7", **kw)
    mal = _mutante_sin_factor().estabilidad_amplitud(_colpitts(), "1000", "1e-3", "4.7e-7", **kw)
    assert abs(float(bien.ce_critica) / 4.97023872524681e-7 - 1) < 1e-9
    assert float(bien.ce_critica) > float(mal.ce_critica) * (1 + 1e-3)
    ngspice = 5.098557696850872e-7
    assert abs(float(bien.ce_critica) - ngspice) < abs(float(mal.ce_critica) - ngspice)


def test_entradas_invalidas_de_rbb():
    with pytest.raises(EntradaInvalida):
        R.amplitud_balance_armonico(_colpitts(), "1000", "1e-3", beta="1e5", r_bb="-5")
    with pytest.raises(EntradaInvalida):
        R.amplitud_estabilizada(_colpitts(), "1000", "1e-3", beta="1e5", r_bb="0")
    with pytest.raises(EntradaInvalida):                 # el cristal: «balance» o «floquet»
        R.estabilidad_amplitud(_cristal(), "2000", "4e-5", "3.6e-8", r_base="1e6", beta="1e5",
                               cristal=_PIERCE, r_bb="200")
