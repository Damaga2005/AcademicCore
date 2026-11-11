# SPDX-License-Identifier: MIT
"""Antitransformada de Laplace numérica (`laplace_numerico.py`) y `resolver_laplace(numerico=True)` (límite 3).

Evidencia y límites:

* **Oráculo independiente:** `mpmath.invertlaplace` (Talbot, 40 dígitos) y `mpmath.polyroots` sobre
  `N/D` sin raíces racionales. Talbot tiene su propio error (~1e-29 aquí), así que la tolerancia es 1e-25.
* **Mismo resultado por dos caminos donde ambos existen:** con raíces racionales, la respuesta numérica
  coincide con la exacta (`fracciones_parciales`).
* **Circuito:** una red de orden 4 (integrador + cúbico sin raíces racionales): el camino exacto la rehúsa y el
  numérico la resuelve; se contrasta con `solve_transient` (TR, paso fijo), que no comparte método.
* **Rechazos:** denominador constante (polos múltiples e impropias se resuelven desde el 2026-11-09, L9). Con `numerico=False`
  (por defecto) el circuito se rehúsa como siempre: nada cambia sin pedirlo.
* **Mutación:** un residuo corrupto lo atrapa la recombinación.

No cubre (aquí; lo de L9 está en `test_circuits_laplace_numerico_multiples.py`): redes con fuentes sinusoidales de ω irracional de orden ≥ 2
(las de primer orden van por `transitorio_senoidal.py`). El resultado numérico se rotula `exacto = False`.
"""

from __future__ import annotations

from decimal import Decimal as D
from fractions import Fraction as F

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuits import laplace as L
from academic_core.domain.circuits.circuits import laplace_circuito as LC
from academic_core.domain.circuits.circuits import laplace_numerico as LN
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from tests.test_circuits_examenes_tc_resueltos import red

@pytest.fixture(autouse=True)
def _dps():
    # 2026-11-10: por prueba y restaurada (antes solo al importar el módulo: si otro
    # fichero cambiaba la precisión global, Talbot corría a menos cifras y fallaba)
    with mp.workdps(40):
        yield


def _fs(c):
    return tuple(F(x) for x in c)


CASOS = {
    # cúbico sin raíces racionales con integrador (escalón)
    "cubico+1/s": ((1,), (1, 1, 2, 1, 0)),
    # quinto grado: (s^2+s+1)(s^3+2s+3) sin raíces racionales; numerador de grado 3
    "quinto": ((1, 0, 2, 5), (1, 1, 3, 3, 5, 3)),
    # dos cuadráticas irreducibles (el camino exacto solo admite una)
    "dos_cuadraticas": ((1, 2), (1, 2, 4, 4, 5)),
    # raíz racional + cúbico irreducible
    "mixto": ((3, 1), (1, 1, 1, 3, 3, 2)),
}


def _f(num, den):
    return lambda s: sum(c * s ** (len(num) - 1 - i) for i, c in enumerate(num)) / \
        sum(c * s ** (len(den) - 1 - i) for i, c in enumerate(den))


@pytest.mark.parametrize("nombre", list(CASOS))
def test_contra_talbot_y_polyroots_de_mpmath(nombre):
    num, den = CASOS[nombre]
    r = LN.antitransformada_numerica(_fs(num), _fs(den))
    f = _f([mp.mpf(c) for c in num], [mp.mpf(c) for c in den])
    for t in ("0.3", "1", "4", "9"):
        esperado = mp.invertlaplace(f, mp.mpf(t), method="talbot")
        assert abs(mp.mpf(str(r.evalua(D(t)))) - esperado) < mp.mpf("1e-25"), (nombre, t)
    raices = mp.polyroots([mp.mpf(c) for c in den], maxsteps=500, extraprec=200)
    mias = [complex(float(p.re), float(p.im)) for p in r.polos]
    todos = [complex(z) for z in raices]
    for p in mias:                                                    # cada polo guardado es raíz de mpmath
        assert min(abs(p - z) for z in todos) < 1e-12, (nombre, p)
    assert not r.exacto


def test_con_raices_racionales_coincide_con_el_camino_exacto():
    # (s+3) / ((s+1)(s+2)(s+4)(s^2+2s+5)): exacto y numérico tienen que dar lo mismo
    den = L._mul(L._mul(L._mul((F(1), F(1)), (F(1), F(2))), (F(1), F(4))), (F(1), F(2), F(5)))
    num = (F(1), F(3))
    exactos = L.fracciones_parciales(num, den)[0]
    r = LN.antitransformada_numerica(num, den)
    from academic_core.domain.circuits.circuits.contrato import con_precision
    for t in (F(1, 10), F(1, 2), F(2), F(5)):
        with con_precision():                                         # 50 cifras también en la suma de la prueba
            a = sum((term.evalua(t) for term in exactos), D(0))
            assert abs(a - r.evalua(t)) < D("1e-40"), t


def test_el_valor_inicial_de_una_propia_con_diferencia_de_grado_1():
    r = LN.antitransformada_numerica(_fs((2, 1)), _fs((1, 1, 2, 1)))    # gr D − gr N = 2: x(0+) = 0
    assert abs(r.evalua(D(0))) < D("1e-35")
    r1 = LN.antitransformada_numerica(_fs((3,)), _fs((1, 0, 5, 7)))     # gr D − gr N = 3
    assert abs(r1.evalua(D(0))) < D("1e-35")
    r2 = LN.antitransformada_numerica(_fs((4, 1)), _fs((2, 1, 3)))      # gr D − gr N = 1: x(0+) = 4/2 = 2
    assert abs(r2.evalua(D(0)) - 2) < D("1e-35")


@pytest.mark.parametrize("num,den,texto", [
    ((1,), (5,), "constante"),                            # sin polos
])
def test_rechazos_con_motivo(num, den, texto):
    with pytest.raises(EntradaInvalida, match=texto):
        LN.antitransformada_numerica(_fs(num), _fs(den))


def test_antes_rechazados_ahora_resueltos_l9():
    """2026-11-09 (L9): polos múltiples e impropias ya no se rehúsan (más casos en
    `test_circuits_laplace_numerico_multiples.py`). A mano: 1/(s+1)² = t·e^{−t};
    s²/(s+1) = s − 1 + 1/(s+1) → δ′ − δ + e^{−t}; 1/(s²(s³+1)) contra el camino
    exacto (`fracciones_parciales`, raíces racionales)."""
    r = LN.antitransformada_numerica(_fs((1,)), _fs((1, 2, 1)))
    for t in ("0.5", "2"):
        with mp.workdps(60):
            ref = mp.mpf(t) * mp.exp(-mp.mpf(t))
            assert abs(mp.mpf(str(r.evalua(D(t)))) - ref) < mp.mpf("1e-40"), t
    r = LN.antitransformada_numerica(_fs((1, 0, 0)), _fs((1, 1)))
    assert dict(r.impulsos) == {1: F(1), 0: F(-1)}
    with mp.workdps(60):
        assert abs(mp.mpf(str(r.evalua(D(1)))) - mp.exp(-1)) < mp.mpf("1e-40")
    num, den = _fs((1,)), _fs((1, 0, 0, 1, 0, 0))
    r = LN.antitransformada_numerica(num, den)
    ex = L.fracciones_parciales(num, den)[0]
    for t in ("0.3", "1.1", "3"):
        # la suma de los términos exactos va al contexto por defecto (28 cifras)
        assert abs(r.evalua(D(t)) - sum(x.evalua(D(t)) for x in ex)) < D("1e-26"), t


@pytest.mark.parametrize("n", [25, 40])
def test_sin_tope_de_grado_s_n_mas_1_contra_las_raices_de_menos_uno(n):
    """2026-11-08: antes, grado > 24 se rehusaba. 1/(sⁿ + 1): polos
    p_k = e^{iπ(2k+1)/n} y residuos 1/(n·p_k^{n−1}) = −p_k/n, escritos a mano."""
    mp.mp.dps = 60
    r = LN.antitransformada_numerica(_fs((1,)), _fs([1] + [0] * (n - 1) + [1]))
    assert len(r.polos) == (n + 1) // 2
    for t in ("0.3", "1.7", "4"):
        tt = mp.mpf(t)
        ref = sum((-p / n * mp.exp(p * tt) for p in
                   (mp.exp(1j * mp.pi * (2 * k + 1) / n) for k in range(n))), mp.mpc(0)).real
        assert abs(mp.mpf(str(r.evalua(D(t)))) - ref) < mp.mpf("1e-30"), t


def test_un_residuo_corrupto_lo_atrapa_la_recombinacion():
    from decimal import localcontext
    num, den = _fs((1,)), _fs((1, 1, 2, 1, 0))
    with localcontext() as ctx:
        ctx.prec = 60
        polos = LN._aberth(den)
        dd = L._deriv(den)
        res = [LN._horner(num, p) / LN._horner(dd, p) for p in polos]
        LN._verifica(num, den, polos, res)                           # los buenos pasan
        malo = list(res)
        malo[1] = LN._C(malo[1].re * D("1.0001"), malo[1].im)
        with pytest.raises(InvarianteRota):
            LN._verifica(num, den, polos, malo)


def _gemelo_transitorio(net_sin_fuente, ref_fuente, nodo, tiempos, h):
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.mna.transient import TransientConfig, TransientStatus, solve_transient
    from academic_core.domain.circuits.units import parse_quantity as q
    c = red(net_sin_fuente)
    g = Circuit("gemelo")
    for k in c.components:
        if k.ref.upper() == ref_fuente:
            g.add(Component(k.ref, k.type, q("0 V"), dict(k.pins),
                            {"wave": {"type": "step", "v1": q("0 V"), "v2": q("1 V"), "t0": D(0)}}))
        elif k.type.upper() in ("C", "L"):
            u = "V" if k.type.upper() == "C" else "A"
            g.add(Component(k.ref, k.type, k.value, dict(k.pins), {"ic": q(f"0 {u}")}))
        else:
            g.add(k)
    cfg = TransientConfig("TR", max(tiempos), h, h, h, D("1e-9"), D("1e-12"), False)
    res = solve_transient(g, cfg)
    assert res.status == TransientStatus.COMPLETED, res.diagnostics
    tr = res.node_trajectory(nodo)
    out = {}
    for t in tiempos:
        j = min(range(len(res.times)), key=lambda i: abs(res.times[i] - t))
        out[t] = (res.times[j], tr[j])
    return out


NET = "V1 s 0 1\nR1 s a 1\nC1 a 0 1\nL1 a b 1\nC2 b 0 1\nR2 b 0 2\n"


def test_red_de_orden_4_sin_raices_racionales_por_laplace_numerico_contra_el_transitorio():
    c = red(NET)
    # por defecto se rehusaba; desde el 2026-11-11 sale exacta, por la suma sobre
    # las raíces del factor (tests/test_circuits_laplace_raices.py)
    r0 = LC.resolver_laplace(c, "b")
    assert r0.estado == "SOLVED" and r0.exacto and any(t.kind == "raices" for t in r0.terminos)
    r = LC.resolver_laplace(c, "b", numerico=True)
    assert abs(r0.evalua(D("2.5")) - r.evalua(D("2.5"))) < D("1e-28")   # los dos caminos
    assert r.estado == "SOLVED" and r.exacto is False
    assert r.sello is not None and "NO exacta" in r.sello.linea()
    assert "verificado" in r.sello.linea() and "no exacto" in r.xt_texto
    tiempos = [D("0.5"), D("1"), D("2.5"), D("6"), D("12")]
    gem = _gemelo_transitorio(NET.replace("V1 s 0 1", "V1 s 0 0"), "V1", "b", tiempos, D("0.002"))
    for t in tiempos:
        t_num, v_num = gem[t]
        assert abs(r.evalua(t_num) - v_num) < D("2e-5"), (t, r.evalua(t_num), v_num)   # TR, h = 2 ms
    # valor final: sin corriente por L ni C, V(b) = 2/(1+2)·... = divisor R1 + R2 → 2/3
    from academic_core.domain.circuits.circuits.contrato import con_precision
    with con_precision():
        assert abs(r.evalua(D(400)) - D(2) / D(3)) < D("1e-40")


def test_la_tolerancia_del_gemelo_distingue_un_circuito_distinto():
    # sensibilidad: con R2 = 3 Ω el gemelo del circuito original ya no coincide con el numérico del cambiado
    c2 = red(NET.replace("R2 b 0 2", "R2 b 0 3"))
    r2 = LC.resolver_laplace(c2, "b", numerico=True)
    gem = _gemelo_transitorio(NET.replace("V1 s 0 1", "V1 s 0 0"), "V1", "b", [D("2.5")], D("0.002"))
    t_num, v_num = gem[D("2.5")]
    assert abs(r2.evalua(t_num) - v_num) > D("1e-3")
