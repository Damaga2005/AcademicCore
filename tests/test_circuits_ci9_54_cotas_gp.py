# SPDX-License-Identifier: MIT
"""Cotas rigurosas del espectro del motor de Gummel–Poon (gate CI9-54, `cotas_espectro_gp`).

`P(λ) = Π_k det A(λ + jkω)·det(I − M(λ))` del GP se evalúa **exactamente** (fracciones) en
D + 2 nodos racionales y se interpola; el grado es el del último coeficiente no nulo y los
discos de Gerschgorin–Weierstrass salen de `P` por Horner en bolas.

Oráculos independientes:
* los **ceros del polinomio exacto** con `mpmath.polyroots` (otro método, 150 cifras) caen
  dentro de los discos; cada disco es una componente de un solo cero;
* el espectro del propio motor (Aberth en coma flotante) tiene el **mismo grado** y sus
  raíces están dentro de sus discos;
* `det Ĥ(λ)` del pencil afín (numpy) = `P(λ)` exacto (10⁻⁹): la cota D = n·L + g·L del grado;
* **mutaciones**: un coeficiente guardado cambiado en 10⁻⁶ ensancha los discos ≥ 10³ veces;
  un polinomio de grado mayor que D lo detecta el nodo de control; aproximaciones de menos
  hacen fallar cerrado.

Alcance: la matriz de Hill **guardada**, K = 1 y 2 armónicos del Colpitts del squegging con el
GP de CI9-53 §3; ni la truncación, ni la órbita, ni el redondeo al guardar (CI9-54 §3).
"""

from __future__ import annotations

import sys
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest

mp = pytest.importorskip("mpmath")

from academic_core.domain.engineering.circuits import cotas_espectro_gp as CG  # noqa: E402
from academic_core.domain.engineering.circuits import osciladores_rf_gp as G  # noqa: E402
from academic_core.domain.engineering.circuits.contrato import con_precision  # noqa: E402
from academic_core.domain.engineering.circuits.osciladores import disena_colpitts  # noqa: E402
from academic_core.domain.engineering.math.decimal_complex import DecimalComplex as DC  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))

_P = dict(is_="1e-15", tf="0.4e-9", cje="20e-12", cjc="8e-12", rb="100", rbm="10", irb="1e-4")


def _floquet(k: int):
    modelo = G.ModeloGP(vcb="14.01", **_P)
    with con_precision():
        osc = disena_colpitts("10e-6", "1e-9", "4e-9")
        ent = G._entradas(osc, "1000", "1e-3", modelo, "100", "1000", None, "100e-9", "2e-7",
                          None, "300.15", None)
        nb = G._nucleo(osc, ent, k, 128)
        u = nb.resuelve(G._semilla(osc, ent, k, 128, nb))
        fl = G._FloquetGP(nb, u, k)
        esp = fl.espectro(G._polos_equivalente(osc, ent, fl.w))
    return fl, esp


@pytest.fixture(scope="module")
def k2():
    fl, esp = _floquet(2)
    return fl, esp, CG.cotas_espectro_gp(fl, esp.raices)


@pytest.fixture(scope="module")
def k1():
    fl, esp = _floquet(1)
    return fl, esp, CG.cotas_espectro_gp(fl, esp.raices)


def _ceros_exactos(fl):
    coefs, _g = CG.polinomio_exacto_gp(fl)
    mp.mp.dps = 150
    c = [mp.mpc(mp.mpf(q.re.numerator) / q.re.denominator,
                mp.mpf(q.im.numerator) / q.im.denominator) for q in coefs]
    fase = c[-1] / abs(c[-1])
    return mp.polyroots([x / fase for x in c][::-1], maxsteps=3000, extraprec=3000)


def test_grado_exacto_es_el_del_motor_y_los_discos_son_validos(k2):
    fl, esp, cot = k2
    assert esp.convergio and cot.valido, cot.motivo
    assert cot.grado == esp.grado == 30            # (2K + 1)·d con d = 6 (nudo interno de base)
    assert len(cot.discos) == 30
    assert all(c[1] == 1 for c in cot.componentes)  # 30 discos disjuntos de un cero
    assert max(float(r) for _c, r in cot.discos) < 1e-9 * float(fl.w)


def test_los_ceros_del_polinomio_exacto_caen_en_los_discos(k2):
    fl, _esp, cot = k2
    ceros = _ceros_exactos(fl)
    assert len(ceros) == 30
    for z in ceros:
        assert any(abs(z - mp.mpc(mp.mpf(str(cx)), mp.mpf(str(cy)))) <= mp.mpf(str(r))
                   for (cx, cy), r in cot.discos), z


def test_las_raices_del_motor_estan_en_sus_discos(k2):
    _fl, esp, cot = k2
    # El disco i es el de la aproximación i (centro zᵢ − Wᵢ, radio (N − 1)·|Wᵢ| ≥ |Wᵢ|).
    for z, ((cx, cy), r) in zip(esp.raices, cot.discos):
        assert abs(z - complex(float(cx), float(cy))) <= float(r), z


def test_p_exacto_reproduce_el_motor_y_el_pencil_afin(k2):
    fl, _esp, _cot = k2
    coefs, grado = CG.polinomio_exacto_gp(fl)
    lam = DC(Decimal("-1.3e4"), Decimal("2.1e5"))
    lam_q = CG._Q(Fraction(lam.re), Fraction(lam.im))
    exacto = CG._horner(list(coefs), lam_q)
    red, w, k = fl.nb.red, float(fl.w), fl.k
    g = np.array([[float(z) for z in f] for f in red.g])
    cm = np.array([[float(z) for z in f] for f in red.cap])
    lam_c = complex(float(lam.re), float(lam.im))
    det_a = 1
    for kk in range(-k, k + 1):
        det_a *= np.linalg.det(g + (lam_c + 1j * kk * w) * cm)
    motor = det_a * complex(float(fl.f(lam).re), float(fl.f(lam).im))
    p = complex(float(exacto.re), float(exacto.im))
    assert abs(p - motor) / abs(motor) < 1e-9
    n, L = red.n, 2 * k + 1
    assert grado <= n * L + 2 * L                     # la cota del pencil afín


def test_mutacion_coeficiente_guardado_ensancha_los_discos(k1):
    fl, esp, cot = k1
    assert cot.valido
    base = max(float(r) for _c, r in cot.discos)
    nombre = "cbe"
    original = {m_: z for m_, z in fl.c[nombre].items()}
    try:
        for m_, z in original.items():
            fl.c[nombre][m_] = DC(z.re * Decimal("1.000001"), z.im * Decimal("1.000001"))
        mut = CG.cotas_espectro_gp(fl, esp.raices)
    finally:
        fl.c[nombre].update(original)
    assert (not mut.valido) or max(float(r) for _c, r in mut.discos) > 1e3 * base, \
        (base, [float(r) for _c, r in mut.discos][:3])


def test_mutacion_grado_mayor_que_D_lo_detecta_el_nodo_de_control(k1, monkeypatch):
    fl, _esp, _cot = k1
    original = CG._p_exacto
    # K = 1: grado exacto 18, D = 21; P·λ⁴ (grado 22) rompe la cota y el nodo de control lo ve
    # (P·λ² seguiría dentro de D: la cota tiene holgura y ese mutante no se detecta).
    monkeypatch.setattr(CG, "_p_exacto",
                        lambda d, lam: original(d, lam) * (lam * lam * lam * lam))
    with pytest.raises(ValueError, match="nodo de control"):
        CG.polinomio_exacto_gp(fl)


def test_falla_cerrado_con_aproximaciones_de_menos(k1):
    fl, esp, _cot = k1
    cot = CG.cotas_espectro_gp(fl, esp.raices[:-1])
    assert not cot.valido and "aproximaciones" in cot.motivo


def test_entrada_floquet_gp_con_cotas_rigurosas_agrega_filas():
    modelo = G.ModeloGP(vcb="14.01", **_P)
    with con_precision():
        osc = disena_colpitts("10e-6", "1e-9", "4e-9")
    e = G.floquet_gummel_poon(osc, "1000", "1e-3", "2e-7", modelo=modelo, beta="100",
                              r_base="1000", cb="100e-9", armonicos=2, puntos=32,
                              umbral=False, cotas_rigurosas=True)
    filas = {t: (ok, d) for t, ok, d in e.verificacion if t.startswith("cotas rigurosas")}
    assert len(filas) == 3, list(filas)
    assert all(ok for ok, _d in filas.values()), filas
    assert e.cotas is not None and e.cotas.valido
