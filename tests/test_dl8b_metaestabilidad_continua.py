# SPDX-License-Identifier: MIT
"""DL-8b, 2026-12-04 (séptima tanda): tiempo de resolución de la metaestabilidad **en tiempo
continuo** (``seq.metaestabilidad.resolucion``, ``probabilidad_sin_resolver``,
``sincronizador_continuo``).

Es un **modelo propio, sin caso oficial**: t_res(Δ) = τ·ln(T0/(2|Δ|)) para |Δ| < T0/2. Lo que
se comprueba aquí, y sus límites:

- la fórmula contra ``math.log`` (200 casos) y sus bordes (|Δ| = T0/2, Δ = 0, signo de Δ);
- que reproduce la ley de los libros, P(t_res > t) = e^(−t/τ): con una rejilla determinista de
  N desplazamientos del dato, el número de fallos del sincronizador está a ±1 de N·p, con
  p = (T0/T)·e^(−(T − tcq − ts)/τ) (cuenta de puntos de rejilla en un intervalo: error ≤ 1);
- que 1/(f_dato·p) es el MTBF de ``mtbf`` (validado con casos oficiales Harris & Harris)
  con T_w = T0 y t_r = T − tcq − ts;
- que, sin fallos, la salida es una de las que enumera ``sincronizador_posibles`` con
  t_setup = t_hold = T0/2 (otro modelo del mismo módulo, discreto, escrito aparte).

Nada de esto valida el modelo contra un biestable real: solo su coherencia con la ley
exponencial y con la fórmula del MTBF.
"""

from __future__ import annotations

import math
import random
from decimal import Decimal as D

import pytest

from academic_core.domain.digital.seq import metaestabilidad as M
from academic_core.errors import ValidationError


def test_formula_contra_math():
    rng = random.Random(7301)
    for _ in range(200):
        tau = D(rng.randint(1, 500)) / 100
        t0 = D(rng.randint(1, 1000)) / 100
        delta = D(rng.randint(-999, 999)) / 1000 * t0 / 2
        r = M.resolucion(delta, tau, t0, 0, 1)
        if delta == 0:
            assert r.t_resolucion is None and r.valor is None and r.metaestable
            continue
        esperado = float(tau) * math.log(float(t0) / (2 * abs(float(delta))))
        assert r.metaestable
        assert math.isclose(float(r.t_resolucion), esperado, rel_tol=1e-12, abs_tol=1e-15)
        assert r.valor == (1 if delta < 0 else 0)


def test_bordes_y_valores():
    # en el borde de la ventana no hay metaestabilidad; fuera, tampoco
    for d, v in (("-1", 1), ("1", 0), ("-3", 1), ("3", 0)):
        r = M.resolucion(d, 1, 2, 0, 1)
        assert not r.metaestable and r.t_resolucion == 0 and r.valor == v
    # justo dentro: tiempo pequeño y positivo; cuanto más cerca del flanco, más tarda
    a = M.resolucion("0.999", 1, 2, 1, 0)
    b = M.resolucion("0.5", 1, 2, 1, 0)
    c = M.resolucion("-0.001", 1, 2, 1, 0)
    assert 0 < a.t_resolucion < b.t_resolucion < c.t_resolucion
    assert (a.valor, b.valor, c.valor) == (1, 1, 0)
    # simétrico en Δ y proporcional a τ
    assert M.resolucion("0.25", 3, 2, 0, 1).t_resolucion == \
        M.resolucion("-0.25", 3, 2, 0, 1).t_resolucion == 3 * M.resolucion(
            "0.25", 1, 2, 0, 1).t_resolucion
    # Δ = T0/(2e) da exactamente τ
    assert abs(M.resolucion(D(1) / D(1).exp(), 2, 2, 0, 1).t_resolucion - 2) < D("1e-25")


def test_errores():
    for args in (("x", 1, 1, 0, 1), ("0.1", 0, 1, 0, 1), ("0.1", 1, -1, 0, 1),
                 ("0.1", 1, 1, 2, 1), ("0.1", 1, 1, True, 1), (0.1, 1, 1, 0, 1),
                 ("inf", 1, 1, 0, 1)):
        with pytest.raises(ValidationError):
            M.resolucion(*args)
    with pytest.raises(ValidationError):
        M.probabilidad_sin_resolver(1, 1, 3, 2)
    base = {"inicial": 0, "cambios": [], "periodo": 10, "flancos": 2, "tcq": 1, "t_setup": 1, "tau": 1, "t0": 1}
    for cambio in ({"t0": 10}, {"tcq": 5, "t_setup": 5}, {"flancos": 0},
                   {"flancos": M.MAX_FLANCOS + 1}, {"cambios": [3, 3]}, {"inicial": 2},
                   {"cambios": ["9.8", "10.2"], "t0": 1}):
        with pytest.raises(ValidationError):
            M.sincronizador_continuo(**{**base, **cambio})


@pytest.mark.parametrize(("T", "tcq", "ts", "tau", "t0"), [
    (10, 1, 1, 4, 2), (10, "0.5", "0.5", 2, 1), (8, 1, 2, 2, 4), (20, 2, 1, 3, 5)])
def test_rejilla_reproduce_la_ley_exponencial_y_el_mtbf(T, tcq, ts, tau, t0):
    T_, tcq_, ts_, tau_, t0_ = (D(str(x)) for x in (T, tcq, ts, tau, t0))
    N = 4000
    fallos = 0
    for i in range(N):
        delta = -T_ / 2 + (D(i) + D("0.5")) * T_ / N
        s = M.sincronizador_continuo(0, [T_ + delta], T_, 2, tcq_, ts_, tau_, t0_)
        fallos += 1 if s.fallos == (0,) else 0
        assert s.fallos in ((), (0,))
        assert s.salida[1] == ("X" if s.fallos else s.primera[0])
    tr = T_ - tcq_ - ts_
    p = M.probabilidad_sin_resolver(tr, tau_, t0_, T_)
    assert abs(fallos - N * p) <= 1, (fallos, N * p)
    assert fallos > 0
    # la tasa de fallos es 1/MTBF de la fórmula (con cambios cada α segundos)
    alfa = D(1000)
    m = M.mtbf(tr, tau_, t0_, 1 / T_, 1 / alfa).mtbf_s
    assert abs(alfa / p / m - 1) < D("1e-20")


def test_probabilidad_sin_resolver_es_la_ley_exponencial():
    # sobre una rejilla de Δ en la ventana, la fracción con t_res > t es e^(−t/τ) (± 1/N)
    N = 2000
    for t in ("0", "0.3", "1", "2.5"):
        cuenta = sum(1 for i in range(N)
                     if M.resolucion(-D(1) + (D(i) + D("0.5")) * 2 / N, 1, 2, 0, 1)
                     .t_resolucion > D(t))
        assert abs(D(cuenta) / N - (-D(t)).exp()) <= D(1) / N
        assert M.probabilidad_sin_resolver(t, 1, 2, 2) == (-D(t)).exp()
    assert M.probabilidad_sin_resolver(20000, 1, 1, 2) == 0


def test_sin_fallos_la_salida_es_una_de_las_posibles():
    rng = random.Random(7302)
    vistos_meta = 0
    for _ in range(300):
        T = D(rng.randint(8, 20))
        t0 = D(rng.randint(1, 30)) / 10
        flancos = rng.randint(1, 6)
        # instantes al azar, la mitad muy cerca de un flanco; separados más que T0 (como
        # mucho un cambio por ventana)
        candidatos = sorted(
            T * rng.randint(1, flancos) + D(rng.randint(-9, 9)) / 20 * t0
            if rng.random() < 0.5 else D(rng.randint(1, int(T) * (flancos + 1) * 10)) / 10
            for _ in range(rng.randint(0, 2 * flancos)))
        cambios = []
        for c in candidatos:
            if not cambios or c > cambios[-1] + t0:
                cambios.append(c)
        inicial = rng.randint(0, 1)
        s = M.sincronizador_continuo(inicial, cambios, T, flancos, 1, 1, D("0.2"), t0)
        vistos_meta += sum(1 for r in s.resoluciones if r and r.metaestable)
        pos = M.sincronizador_posibles(inicial, cambios, T, flancos, 2, t0 / 2, t0 / 2)
        if not s.fallos:
            assert s.salida in pos.trayectorias, (cambios, s, pos)
        # los flancos con metaestabilidad son las violaciones del modelo discreto
        assert tuple(k for k, r in enumerate(s.resoluciones) if r and r.metaestable) == \
            pos.violaciones
    assert vistos_meta > 50


def test_caso_a_mano():
    # T = 10, tcq = ts = 1, τ = 1, T0 = 2: disponible 8. Dato 0 → 1 en 9.9 (Δ = −0.1:
    # t_res = ln 10 ≈ 2.30, a tiempo, resuelve a 1) y 1 → 0 en 20 + 1e-9 (t_res ≈ 20.7 > 8:
    # fallo; resuelve a 1, el viejo, pero tarde) y 0 → 1 en 30 justo (no se resuelve nunca).
    s = M.sincronizador_continuo(0, ["9.9", "20.000000001", "30"], 10, 4, 1, 1, 1, 2)
    assert s.primera == "11X1"
    assert s.fallos == (1, 2)
    assert s.salida == "01XX"
    assert abs(s.resoluciones[0].t_resolucion - D(10).ln()) < D("1e-25")
    assert s.resoluciones[3] is None
