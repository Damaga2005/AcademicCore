# SPDX-License-Identifier: MIT
"""Espectro completo de Floquet en el dominio (gate CI9-51).

Hasta el CI9-50, `modelo="floquet"` seguía los exponentes desde los polos del
promediado y **no comprobaba** que no hubiera otros con Re λ > 0 (las
pruebas lo hacían con la matriz de Hill en cuatro puntos). Ahora
`_Floquet.espectro` da todos los ceros de `det` de la matriz de Hill
truncada (Aberth sobre la derivada logarítmica, coma flotante, sin numpy) y
comprueba que están todos (`P/Π(λ − zᵢ)` constante).

Oráculo independiente: `circuits_floquet_hill.exponentes` (QZ de scipy sobre
el problema generalizado del MNA), en los 9 circuitos del umbral lineal del
CI9-50 a ambos lados del umbral. Aberth y QZ comparten la formulación (las
matrices del MNA y los `g_n` de la órbita), no el algoritmo; la `H` del
dominio en Decimal se contrasta aparte (`h_hill` = `h_dominio`).

Que la comprobación sirve: un mutante que deja de seguir el par inestable
del Pierce a 39 nF daba `estable = True` con la lógica del CI9-50; con el
espectro completo el par aparece, el Newton en Decimal lo confirma y el
veredicto es `False`.
"""

from __future__ import annotations

import cmath
import importlib.util
import math
import sys
from decimal import Decimal
from pathlib import Path

import pytest

from academic_core.domain.engineering.circuits import osciladores_rf_real as R
from academic_core.domain.engineering.circuits.contrato import con_precision
from academic_core.domain.engineering.circuits.osciladores import (
    disena_colpitts,
    disena_cristal,
    disena_hartley,
)

sys.path.insert(0, str(Path(__file__).parent))

_FUENTE = Path(R.__file__)
_PIERCE = ("100e-12", "100e-12", "160")


def _osc(tipo):
    with con_precision():
        if tipo == "colpitts":
            return disena_colpitts("10e-6", "1e-9", "4e-9")
        if tipo == "hartley":
            return disena_hartley("10e-6", "5e-6", "1e-9", "2e-6")
        return disena_cristal("25e-3", "1e-12", "5e-12", "160")


def _fl(mod, tipo, r, i, ce, *, cb=None, r_base=None, re=None, cristal=None, n=6, m=128):
    """El `_Floquet` del módulo `mod` en la órbita del balance con este CE."""
    osc = _osc(tipo)
    with con_precision():
        vt = mod.tension_termica("300.15")
        crd = mod._cristal_dominio(cristal)
        tr = mod.Transistor()
        rb = None if r_base is None else Decimal(r_base)
        nb = mod._NucleoBalance(osc, Decimal(r), Decimal(i), vt, Decimal("1e5"), rb, tr,
                                None if cb is None else Decimal(cb), Decimal(ce),
                                None if re is None else Decimal(re), n, m, cristal=crd)
        if crd is None:
            a = mod.amplitud_estabilizada(osc, r, i, beta="1e5", r_base=r_base,
                                          temperatura="300.15")
            x, f = a.x, a.f
        else:
            x, f = mod._descriptiva_cristal(osc, Decimal(r), tr, rb, Decimal("1e5"),
                                            Decimal(i), crd)
        u = nb.resuelve(x, nb.pi2 * f, Decimal(i))
        return mod._Floquet(nb, u[0], u[1], u[2:], Decimal(i), n)


_COLPITTS = dict(cb="100e-9", r_base="1000")
# (nombre, tipo, R, I, (CE estable, CE inestable), kw). Umbrales de ngspice
# (CI9-49/50): 0,4726 µF, ~0,600 µF, 8,595 nF, 37,53 nF, 0,5170 µF,
# 0,4542 µF, 64,58 nF, 31,54 nF, 7,526 nF.
_CASOS = [
    ("colpitts_1mA", "colpitts", "1000", "1e-3", ("4.6e-7", "4.85e-7"), _COLPITTS),
    ("colpitts_re600", "colpitts", "1000", "5.15e-4", ("5.7e-7", "6.3e-7"),
     {**_COLPITTS, "re": "600"}),
    ("hartley_0.1mA", "hartley", "1000", "1e-4", ("8.3e-9", "8.6e-9"), dict(n=12, m=256)),
    ("pierce_40uA", "cristal", "2000", "4e-5", ("3.6e-8", "3.9e-8"),
     dict(r_base="1e6", cristal=_PIERCE)),
    ("colpitts_0.5mA", "colpitts", "1000", "5e-4", ("5.0e-7", "5.35e-7"), _COLPITTS),
    ("colpitts_2mA", "colpitts", "1000", "2e-3", ("4.4e-7", "4.7e-7"), {**_COLPITTS, "n": 10}),
    ("pierce_150pF", "cristal", "2000", "4e-5", ("6.3e-8", "6.6e-8"),
     dict(r_base="1e6", cristal=("150e-12", "150e-12", "160"))),
    ("pierce_60uA", "cristal", "2000", "6e-5", ("3.1e-8", "3.2e-8"),
     dict(r_base="1e6", cristal=_PIERCE, n=8)),
    ("hartley_0.13mA", "hartley", "1000", "1.3e-4", ("7.4e-9", "7.65e-9"), dict(n=12, m=256)),
]
_PARES = [(c[0], c[1], c[2], c[3], ce, c[5], j)
          for c in _CASOS for j, ce in enumerate(c[4])]


@pytest.mark.parametrize("nombre, tipo, r, i, ce, kw, lado", _PARES,
                         ids=[f"{p[0]}-{p[4]}" for p in _PARES])
def test_espectro_del_dominio_es_el_de_hill(nombre, tipo, r, i, ce, kw, lado):
    pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    import circuits_floquet_hill as HL
    fl = _fl(R, tipo, r, i, ce, **kw)
    w = float(fl.w)
    s_ = 0.013 * w + 0.71j * w
    assert abs(HL.h_hill(fl, s_) / HL.h_dominio(fl, s_) - 1) < 1e-12
    esp = fl.espectro()
    assert esp.convergio and esp.cociente < 1e-6, (esp.iteraciones, esp.cociente)
    assert esp.grado == len(esp.raices) == (2 * fl.k + 1) * esp.d
    dom = sorted(esp.central(), key=lambda z: (z.real, z.imag))
    hill = sorted(HL.exponentes(fl), key=lambda z: (z.real, z.imag))
    assert len(dom) == len(hill), (dom, hill)
    for z in hill:
        cerca = min(dom, key=lambda v: abs(v - z))
        assert abs(cerca - z) <= 1e-5 * abs(z) + 1e-9 * w, (z, cerca)
    tol = 1e-9 * w
    inestables = [z for z in dom if z.real > tol]
    assert len(inestables) == sum(1 for z in hill if z.real > tol)
    # a un lado del umbral, ninguno; al otro, el par que cruza
    assert len(inestables) == (0 if lado == 0 else 2), (nombre, ce, inestables)
    assert sum(1 for z in dom if abs(z) <= tol) == 1             # el modo de fase
    print(f"{nombre} {ce}: N = {esp.grado}, {esp.iteraciones} it., cociente "
          f"{esp.cociente:.1e}; banda central {[f'{z:.6g}' for z in dom if abs(z) < w]}")


def test_aberth_de_un_polinomio_conocido():
    # (u − 1)(u + 2)(u − 3j)(u + 0,5 + 0,25j): raíces bien separadas
    raices = [1, -2, 3j, -0.5 - 0.25j]
    coefs = [1 + 0j]
    for a in raices:
        coefs = [(coefs[k - 1] if k else 0) - a * (coefs[k] if k < len(coefs) else 0)
                 for k in range(len(coefs) + 1)]
    z = R._aberth_polinomio(coefs)
    assert len(z) == 4
    for a in raices:
        assert min(abs(v - a) for v in z) < 1e-12


def test_lu_flotante_da_el_log_del_determinante():
    np = pytest.importorskip("numpy")
    a = [[2 + 1j, 0.5, -1], [0, 1e-3j, 4], [3, 1 - 2j, 0.25]]
    fac = R._lu_flotante(a)
    assert abs(cmath.exp(fac[2]) / np.linalg.det(np.array(a)) - 1) < 1e-13
    b = [1, 2j, -3]
    x = R._sol_flotante(fac, b)
    assert max(abs(v) for v in np.array(a) @ np.array(x) - np.array(b)) < 1e-12


# -- Mutaciones -----------------------------------------------------------------

_N = 0


def _mutante(*cambios):
    global _N
    texto = _FUENTE.read_text(encoding="utf-8")
    for viejo, nuevo in cambios:
        assert texto.count(viejo) == 1, (texto.count(viejo), viejo)
        texto = texto.replace(viejo, nuevo)
    _N += 1
    nombre = f"academic_core.domain.engineering.circuits._mutante_ci9_51_{_N}"
    spec = importlib.util.spec_from_loader(nombre, loader=None)
    mod = importlib.util.module_from_spec(spec)
    mod.__package__ = "academic_core.domain.engineering.circuits"
    sys.modules[nombre] = mod
    try:
        exec(compile(texto, str(_FUENTE), "exec"), mod.__dict__)
    finally:
        sys.modules.pop(nombre, None)
    return mod


_MUTACIONES_ESPECTRO = {
    "sin los polos de la red en la derivada": (
        "            return traza + sum(1 / (lam + 1j * k * w - p) for k in ks for p in polos)",
        "            return traza"),
    "grado N − 1": ("        grado = m * len(polos)\n", "        grado = m * len(polos) - 1\n"),
    "H' con el signo cambiado": (
        "                xp = _sol_flotante(fac, [-sum(c[i][j] * x[j] for j in range(n)) "
        "for i in range(n)])",
        "                xp = _sol_flotante(fac, [sum(c[i][j] * x[j] for j in range(n)) "
        "for i in range(n)])"),
    "T traspuesta en M'": (
        "            traza = sum(_sol_flotante(fm, [-hp[i] * gn[i - j] for i in range(m)])[j]",
        "            traza = sum(_sol_flotante(fm, [-hp[i] * gn[j - i] for i in range(m)])[j]"),
    "el cociente sin det(I − D·T)": (
        "                    logs.append(log_a + fm[2] - sum(cmath.log(lam - zi) for zi in z))",
        "                    logs.append(log_a - sum(cmath.log(lam - zi) for zi in z))"),
}


@pytest.mark.parametrize("nombre", list(_MUTACIONES_ESPECTRO))
def test_mutaciones_del_espectro_se_detectan(nombre):
    mod = _mutante(_MUTACIONES_ESPECTRO[nombre])
    fl = _fl(mod, "cristal", "2000", "4e-5", "3.9e-8", r_base="1e6", cristal=_PIERCE)
    esp = fl.espectro()
    assert not esp.convergio or esp.cociente is None or esp.cociente > 1e-6, (
        nombre, esp.convergio, esp.cociente)


# Solo las semillas reales: el par complejo inestable (+613 ± j·20 087 1/s a
# 39 nF) deja de seguirse.
_SIN_EL_PAR = ("        semillas = representantes(bal.polos)\n",
               "        semillas = [p for p in representantes(bal.polos) if p.im == 0]\n")
_SIN_ESPECTRO = ("        raices = raices + confirmados\n",
                 "        verificacion = [v for v in verificacion if 'espectro completo' "
                 "not in v[0]]\n")


def _pierce(mod, ce):
    return mod.estabilidad_amplitud(_osc("cristal"), "2000", "4e-5", ce, beta="1e5",
                                    r_base="1e6", temperatura="300.15", modelo="floquet",
                                    cristal=_PIERCE)


def test_un_exponente_inestable_no_seguido_se_encuentra():
    e = _pierce(_mutante(_SIN_EL_PAR), "3.9e-8")
    filas = {t: ok for t, ok, _d in e.verificacion}
    assert all(filas.values()), [t for t, ok in filas.items() if not ok]
    assert e.estable is False
    p = max(e.polos, key=lambda z: (z.re, z.im))
    assert abs(float(p.re) / 613.230273 - 1) < 1e-6
    assert abs(float(p.im) / (2 * math.pi * 3196.961085) - 1) < 1e-8
    # La comprobación es lo que lo encuentra: sin las filas del espectro, la
    # lógica del CI9-50 con las mismas semillas daba «estable».
    ciega = _pierce(_mutante(_SIN_EL_PAR, _SIN_ESPECTRO), "3.9e-8")
    assert ciega.estable is True

