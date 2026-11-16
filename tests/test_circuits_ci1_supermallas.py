# SPDX-License-Identifier: MIT
"""CI-CCE-06: corrientes de malla con fuentes de corriente (supermallas).

Antes, ``metodo_mallas`` rechazaba cualquier circuito con ``I``. Ahora la tensión
de cada fuente de corriente es una incógnita y la fuente aporta su restricción
de corriente (equivale a la supermalla).

Oráculos independientes del método bajo prueba (ninguno usa ``metodo_mallas``):

* ecuaciones nodales escritas a mano en este fichero y resueltas con sympy;
* un estampado nodal propio con numpy (float) para circuitos generados;
* los métodos NODAL y MNA del motor (otro código y otro Gauss).

Dominio probado: una I entre dos ventanas (supermalla), una I en una sola
malla, varias I, circuitos generados con
semilla, y los casos sin solución única (corte de fuentes de corriente, lazo
de fuentes de corriente, I colgante). Fuera de alcance: dependientes, op-amp,
trafos y elementos reactivos o no lineales (siguen rechazados).
"""

from __future__ import annotations

import random
from fractions import Fraction

import numpy as np
import pytest
import sympy as sp

from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.mna.errors import SingularSystemError


def _c(net: str):
    return SP.parse_spice("t\n" + net + ".end\n")[0]


def _mallas(net: str):
    return resolver_dc(_c(net), metodo="MALLAS")


# --------------------------------------------------------------------------
# 1. casos con solución escrita a mano (KCL en sympy)
# --------------------------------------------------------------------------

SUPERMALLA = "V1 a 0 DC 10\nR1 a b 2\nI1 b c DC 3\nR2 c 0 4\nR3 b 0 6\nR4 c d 1\nR5 d 0 5\n"


def _a_mano_supermalla():
    b, c, d = sp.symbols("b c d")
    # I1 (+ en b) saca 3 A del nudo b hacia c por la fuente: SPICE, I de + a −
    eqs = [
        sp.Eq((10 - b) / 2, b / 6 + 3),            # KCL en b
        sp.Eq(3 + 0, c / 4 + (c - d) / 1),         # KCL en c: entran 3 A
        sp.Eq((c - d) / 1, d / 5),                 # KCL en d
    ]
    s = sp.solve(eqs, [b, c, d], dict=True)[0]
    return {"a": 10, "b": s[b], "c": s[c], "d": s[d]}


def test_supermalla_clasica_coincide_con_kcl_a_mano():
    esperado = _a_mano_supermalla()
    sol = _mallas(SUPERMALLA)
    assert sol.sello.ok
    for nudo, v in esperado.items():
        assert sol.solucion.tension(nudo) == Fraction(int(sp.numer(v)), int(sp.denom(v)))


def test_corriente_de_la_fuente_es_menos_is_en_convenio_pin_a_pin():
    # el convenio de metodo_comun: I(+→−) = −Is; se contrasta con NODAL, que
    # lo fija por otro camino
    assert (_mallas(SUPERMALLA).solucion.corrientes
            == resolver_dc(_c(SUPERMALLA), metodo="NODAL").solucion.corrientes)


def test_i_en_una_sola_malla_fija_su_corriente():
    net = "V1 a 0 DC 12\nR1 a b 3\nR2 b 0 6\nI1 b 0 DC 1\n"
    sol = _mallas(net)
    # KCL en b: (12−b)/3 = b/6 + 1  →  b = 6 V
    assert sol.solucion.tension("b") == Fraction(6)
    assert sol.solucion.corriente("R1") == Fraction(2)


def test_dos_fuentes_de_corriente_y_una_de_tension():
    net = "V1 a 0 DC 9\nR1 a b 1\nR2 b c 2\nI1 b 0 DC 2\nI2 c 0 DC 1\nR3 c 0 6\n"
    b, c = sp.symbols("b c")
    s = sp.solve([sp.Eq((9 - b) / 1, (b - c) / 2 + 2),
                  sp.Eq((b - c) / 2, c / 6 + 1)], [b, c], dict=True)[0]
    sol = _mallas(net).solucion
    for nudo, v in (("b", s[b]), ("c", s[c])):
        assert sol.tension(nudo) == Fraction(int(sp.numer(v)), int(sp.denom(v)))


def test_i_entre_un_nudo_y_otro_con_retorno_por_r():
    # I1 une b con n1, que vuelve a tierra por R3: I1 es cuerda de su malla
    net = "V1 a 0 DC 5\nR1 a b 1\nR2 b 0 4\nI1 b n1 DC 1\nR3 n1 0 3\n"
    nodal = resolver_dc(_c(net), metodo="NODAL").solucion
    mall = _mallas(net).solucion
    assert mall.tensiones == nodal.tensiones and mall.corrientes == nodal.corrientes


def test_la_traza_nombra_la_restriccion_y_la_supermalla():
    texto = _mallas(SUPERMALLA).traza.texto()
    assert "restricción de I1" in texto and "supermalla" in texto


def test_sin_fuentes_de_corriente_el_sistema_es_el_de_siempre():
    net = "V1 a 0 DC 12\nR1 a b 3\nR2 b 0 6\n"
    t = _mallas(net).traza.texto()
    assert "supermalla" not in t and "restricción" not in t


# --------------------------------------------------------------------------
# 2. diferencial contra un estampado nodal independiente (numpy)
# --------------------------------------------------------------------------


def _genera(semilla: int):
    """Circuito conexo: árbol de R, cuerdas R, I entre nudos y V con su R."""
    rnd = random.Random(semilla)
    n = rnd.randint(3, 6)
    nudos = ["0"] + [f"n{i}" for i in range(1, n)]
    lineas, rs, vs, i_s = [], [], [], []
    for i in range(1, n):                       # árbol de R: conexo
        j = rnd.randrange(i)
        v = rnd.choice((1, 2, 3, 5, 7))
        lineas.append(f"R{len(rs)+1} {nudos[i]} {nudos[j]} {v}")
        rs.append((nudos[i], nudos[j], v))
    for _ in range(rnd.randint(0, 3)):          # cuerdas R
        a, b = rnd.sample(nudos, 2)
        v = rnd.choice((2, 3, 4, 6))
        lineas.append(f"R{len(rs)+1} {a} {b} {v}")
        rs.append((a, b, v))
    for k in range(rnd.randint(1, 3)):          # fuentes de corriente
        a, b = rnd.sample(nudos, 2)
        v = rnd.choice((1, 2, 3, -1, -2))
        lineas.append(f"I{k+1} {a} {b} DC {v}")
        i_s.append((a, b, v))
    for k in range(rnd.randint(0, 2)):          # V con una R en serie
        a = rnd.choice(nudos)
        b = rnd.choice([x for x in nudos if x != a])
        v = rnd.choice((3, 5, 9, 12))
        lineas.append(f"V{k+1} nv{k} {a} DC {v}")
        r = rnd.choice((1, 2, 4))
        lineas.append(f"R{len(rs)+1} nv{k} {b} {r}")
        vs.append((f"nv{k}", a, v))
        rs.append((f"nv{k}", b, r))
    return "\n".join(lineas) + "\n", nudos, rs, vs, i_s


def _oraculo_numpy(nudos, rs, vs, i_s):
    """Estampado nodal modificado propio (float): tensiones de nudo."""
    todos = list(dict.fromkeys(nudos + [x for r in rs for x in r[:2]]
                               + [x for v in vs for x in v[:2]]))
    idx = {x: k for k, x in enumerate(x for x in todos if x != "0")}
    n, m = len(idx), len(vs)
    A = np.zeros((n + m, n + m))
    z = np.zeros(n + m)

    def add(i, j, g):
        if i != "0":
            A[idx[i], idx[i]] += g
            if j != "0":
                A[idx[i], idx[j]] -= g
        if j != "0":
            A[idx[j], idx[j]] += g
            if i != "0":
                A[idx[j], idx[i]] -= g

    for a, b, r in rs:
        add(a, b, 1.0 / r)
    for a, b, v in i_s:                         # corriente de a a b dentro de la fuente
        if a != "0":
            z[idx[a]] -= v
        if b != "0":
            z[idx[b]] += v
    for k, (p, q, v) in enumerate(vs):
        if p != "0":
            A[idx[p], n + k] += 1
            A[n + k, idx[p]] += 1
        if q != "0":
            A[idx[q], n + k] -= 1
            A[n + k, idx[q]] -= 1
        z[n + k] = v
    x = np.linalg.solve(A, z)
    return {nodo: (x[idx[nodo]] if nodo != "0" else 0.0) for nodo in todos}


@pytest.mark.parametrize("semilla", range(60))
def test_generados_coinciden_con_numpy_nodal_y_mna(semilla):
    net, nudos, rs, vs, i_s = _genera(semilla)
    c = _c(net)
    try:
        esperado = _oraculo_numpy(nudos, rs, vs, i_s)
    except np.linalg.LinAlgError:
        pytest.skip("circuito generado singular (p. ej. lazo de V): sin oráculo")
    m = resolver_dc(c, metodo="MALLAS")
    assert m.sello.ok, net
    for nodo, v in esperado.items():
        assert float(m.solucion.tension(nodo)) == pytest.approx(v, abs=1e-9, rel=1e-9), (net, nodo)
    # exactitud: mismas fracciones que los otros dos métodos del motor
    for otro in ("NODAL", "MNA"):
        assert m.solucion.tensiones == resolver_dc(c, metodo=otro).solucion.tensiones, (net, otro)


def test_el_generador_no_degenera_en_todo_omitido():
    # contra un oráculo siempre vacío: debe haber casos realmente ejercitados
    usados = 0
    for s in range(60):
        _net, nudos, rs, vs, i_s = _genera(s)
        try:
            _oraculo_numpy(nudos, rs, vs, i_s)
            usados += 1
        except np.linalg.LinAlgError:
            pass
    assert usados >= 45


# --------------------------------------------------------------------------
# 3. sin solución única: se informa, no se inventa
# --------------------------------------------------------------------------


def test_dos_fuentes_de_corriente_en_serie_incompatibles_es_singular():
    net = "V1 a 0 DC 5\nR1 a b 1\nI1 b c DC 1\nI2 c 0 DC 2\n"
    with pytest.raises(SingularSystemError):
        _mallas(net)


def test_dos_i_en_paralelo_suman_sus_corrientes():
    # válido: las dos inyectan juntas 3 A; KCL en b: 5 − b = b/4 + 3  →  b = 8/5
    net = "V1 a 0 DC 5\nR1 a b 1\nI1 b 0 DC 1\nI2 b 0 DC 2\nR2 b 0 4\n"
    sol = _mallas(net).solucion
    assert sol.tension("b") == Fraction(8, 5)
    # el signo de la corriente de rama lo fija el convenio de metodo_comun: se contrasta con NODAL
    nodal = resolver_dc(_c(net), metodo="NODAL").solucion
    assert abs(sol.corriente("I1")) == 1 and abs(sol.corriente("I2")) == 2
    assert sol.corrientes == nodal.corrientes


def test_i_colgante_sin_camino_de_retorno_es_singular():
    net = "V1 a 0 DC 5\nR1 a b 1\nR2 b 0 4\nI1 b x DC 1\n"
    with pytest.raises(SingularSystemError):
        _mallas(net)


def test_dependientes_siguen_rechazadas():
    net = "V1 a 0 DC 5\nR1 a b 1\nR2 b 0 4\nE1 c 0 b 0 2\nR3 c 0 1\nI1 b 0 DC 1\n"
    with pytest.raises(EntradaInvalida):
        _mallas(net)
