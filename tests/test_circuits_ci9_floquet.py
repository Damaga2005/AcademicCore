# SPDX-License-Identifier: MIT
"""Squegging por exponentes de Floquet y squegging del Pierce (gate CI9-50).

`estabilidad_amplitud(..., modelo="floquet")` linealiza la órbita periódica
del balance armónico sin promediar la envolvente: `det(I − D(λ)·T) = 0`.
Segundo camino independiente (en las pruebas, con numpy/scipy): los
autovalores de la matriz de Hill construida con las matrices del MNA
(`circuits_floquet_hill`), que dan **todos** los exponentes de la banda
central, no solo los que el Newton sigue desde el promediado.

Causa del desfase de las tasas del Hartley (CI9-49 §2): el promediado de
primer orden. Floquet da −7190,4 1/s a 8,3 nF; el promediado, −8233 1/s
(ngspice: −7194 1/s con 3200 puntos por ciclo, `_ngspice`).
"""

from __future__ import annotations

import math
import sys
from decimal import Decimal
from pathlib import Path

import pytest

from academic_core.domain.engineering.circuits import osciladores_rf_real as R
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.engineering.circuits.osciladores import (
    disena_colpitts,
    disena_cristal,
    disena_hartley,
)

sys.path.insert(0, str(Path(__file__).parent))

_PIERCE = dict(beta="1e5", r_base="1e6", temperatura="300.15",
               cristal=("100e-12", "100e-12", "160"))


def _hartley():
    with con_precision():
        return disena_hartley("10e-6", "5e-6", "1e-9", "2e-6")


def _cristal():
    with con_precision():
        return disena_cristal("25e-3", "1e-12", "5e-12", "160")


def _eh(ce, modelo="floquet"):
    return R.estabilidad_amplitud(_hartley(), "1000", "1e-4", ce, beta="1e5",
                                  temperatura="300.15", modelo=modelo,
                                  barrido_ce=("1e-9", "1e-7"), armonicos=12, puntos=256)


def _ep(ce, modelo="floquet", **kw):
    return R.estabilidad_amplitud(_cristal(), "2000", "4e-5", ce, modelo=modelo,
                                  **{**_PIERCE, **kw})


def _filas(e):
    return {t: ok for t, ok, _d in e.verificacion}


def _fl(osc, r, i, ce, *, beta, r_base=None, cristal=None, n=6, m=128):
    """El `_Floquet` del dominio en la órbita del balance con este CE."""
    with con_precision():
        vt = R.tension_termica("300.15")
        crd = R._cristal_dominio(cristal)
        tr = R.Transistor()
        rb = None if r_base is None else Decimal(r_base)
        nb = R._NucleoBalance(osc, Decimal(r), Decimal(i), vt, Decimal(beta), rb, tr, None,
                              Decimal(ce), None, n, m, cristal=crd)
        if crd is None:
            a = R.amplitud_estabilizada(osc, r, i, beta=beta, r_base=r_base,
                                        temperatura="300.15")
            x, f = a.x, a.f
        else:
            x, f = R._descriptiva_cristal(osc, Decimal(r), tr, rb, Decimal(beta), Decimal(i), crd)
        u = nb.resuelve(x, nb.pi2 * f, Decimal(i))
        return R._Floquet(nb, u[0], u[1], u[2:], Decimal(i), n)


def _par(e):
    p = max((p for p in e.polos if p.im > 0), key=lambda z: z.re)
    return float(p.re), float(p.im) / (2 * math.pi)


# -- Hartley: la causa del desfase de las tasas -----------------------------

def test_hartley_floquet_y_la_causa_del_desfase():
    e = _eh("8.3e-9")
    filas = _filas(e)
    assert all(filas.values()), [t for t, ok in filas.items() if not ok]
    assert e.estable is True and len(e.polos) == 2
    s, f = _par(e)
    assert abs(s / -7190.4413750547 - 1) < 1e-8 and abs(f / 42701.809751 - 1) < 1e-8
    assert abs(float(e.ce_critica) / 8.59246005903160e-9 - 1) < 1e-9
    # el promediado (CI9-49) da 8,6307 nF y −8233 1/s: el desfase de las tasas
    # (~1000 1/s) y el +0,45 % del umbral son del promediado de primer orden.
    assert abs(float(e.ce_critica_promediado) / 8.63068336546e-9 - 1) < 1e-9
    pb = max((p for p in e.polos_promediado if p.im > 0), key=lambda z: z.re)
    sb, fb = float(pb.re), float(pb.im) / (2 * math.pi)
    assert -1100 < sb - s < -950 and 200 < fb - f < 260


def test_hartley_hill_da_los_mismos_exponentes_y_ninguno_mas():
    pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    import circuits_floquet_hill as HL
    for ce, inestables in (("8.3e-9", 0), ("8.6e-9", 2)):
        fl = _fl(_hartley(), "1000", "1e-4", ce, beta="1e5", n=12, m=256)
        s = 12345 + 2.2e5j
        assert abs(HL.h_hill(fl, s) / HL.h_dominio(fl, s) - 1) < 1e-12
        lam = HL.exponentes(fl)
        lento = [z for z in lam if 1 < abs(z) < 1e6]
        fase = [z for z in lam if abs(z) <= 1]
        assert len(fase) == 1 and abs(fase[0]) < 1e-6
        assert sum(1 for z in lam if z.real > 1e-6) == inestables
        with con_precision():
            from academic_core.domain.engineering.math.decimal_complex import DecimalComplex as DC
            semilla = DC(Decimal(repr(float(lento[0].real))), Decimal(repr(float(abs(lento[0].imag)))))
            z = fl.raiz(semilla)
        assert all(abs(abs(complex(float(z.re), float(z.im))) / abs(w) - 1) < 1e-8
                   for w in lento), (z, lento)
        # los demás exponentes de la banda son rápidos y estables
        assert all(w.real < -1e7 for w in lam if abs(w) >= 1e6)


# -- Pierce --------------------------------------------------------------------

def test_pierce_floquet_se_comprueba():
    e = _ep("3.6e-8")
    filas = _filas(e)
    assert all(filas.values()), [t for t, ok in filas.items() if not ok]
    assert e.estable is True
    s, f = _par(e)
    assert abs(s / -682.886408 - 1) < 1e-6 and abs(f / 3326.887166 - 1) < 1e-8
    assert abs(float(e.ce_critica) / 3.75207798678433e-8 - 1) < 1e-9
    # el promediado da un umbral un 2 % más alto (38,33 nF) …
    assert abs(float(e.ce_critica_promediado) / 3.833000059337e-8 - 1) < 1e-9
    otro = _ep("3.9e-8")
    assert otro.estable is False
    assert abs(otro.ce_critica / e.ce_critica - 1) < 1e-9


def test_pierce_el_promediado_falla_cerrado():
    # … pero no da veredicto: el polo rápido del colector (−5,5e6 1/s) no es
    # lento frente a la portadora y la rama del cristal no es Cs en banda base.
    b = _ep("1e-8", "balance")
    assert b.estable is None
    malas = sorted(t for t, ok, _d in b.verificacion if not ok)
    assert malas == [
        "banda base: la rama del cristal es Cs (|λ|·Rs·Cs y |λ|²·Ls·Cs ≤ 1e-3)",
        "los polos del promediado son lentos frente a la portadora (|λ| ≤ ω/10)",
    ]
    assert _filas(b)["balance: c_v, c_x y ∂G son los de la continua fija (otra formulación)"]


def test_pierce_hill_cuenta_los_inestables():
    pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    import circuits_floquet_hill as HL
    for ce, inestables, par in (("3.6e-8", 0, (-682.886408, 3326.887166)),
                                ("3.9e-8", 2, (613.230273, 3196.961085))):
        fl = _fl(_cristal(), "2000", "4e-5", ce, beta="1e5", r_base="1e6",
                 cristal=("100e-12", "100e-12", "160"))
        lam = HL.exponentes(fl)
        assert sum(1 for z in lam if z.real > 1e-3) == inestables
        cerca = min(lam, key=lambda z: abs(z - complex(par[0], 2 * math.pi * par[1])))
        assert abs(cerca.real / par[0] - 1) < 1e-5 and abs(cerca.imag / (2 * math.pi * par[1]) - 1) < 1e-7
        assert min(abs(z) for z in lam) < 1e-3          # el modo de fase (coma flotante)


# -- Fallo cerrado y dominio -----------------------------------------------------

def test_colpitts_con_armonicos_fuertes_falla_cerrado():
    # C1 = C2 = 2 nF, 1 mA: con 6 armónicos la truncación de Floquet no basta.
    with con_precision():
        osc = disena_colpitts("10e-6", "2e-9", "2e-9")
    e = R.estabilidad_amplitud(osc, "1000", "1e-3", "4e-7", cb="100e-9", r_base="1000",
                               beta="1e5", temperatura="300.15", modelo="floquet")
    assert e.estable is None
    assert not _filas(e)["Floquet: con 4 armónicos más y el doble de puntos, |Δλ|/|λ| ≤ 1e-4"]


def test_dominio():
    with pytest.raises(EntradaInvalida):                 # Pierce con la descriptiva
        _ep("1e-8", "descriptiva")
    with pytest.raises(EntradaInvalida):                 # Pierce con CB
        _ep("1e-8", cb="1e-6")
    with pytest.raises(EntradaInvalida):                 # cristal sin (C1, C2, Rs)
        R.estabilidad_amplitud(_cristal(), "2000", "4e-5", "1e-8", modelo="floquet")
    with pytest.raises(EntradaInvalida):                 # (C1, C2, Rs) sin cristal
        R.estabilidad_amplitud(_hartley(), "1000", "1e-4", "8e-9", modelo="floquet",
                               cristal=("1e-10", "1e-10", "160"))
    with pytest.raises(EntradaInvalida):
        _ep("1e-8", cristal=("1e-10", "1e-10"))
    with pytest.raises(EntradaInvalida):
        _eh("8e-9", "otro")
