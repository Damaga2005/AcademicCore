# SPDX-License-Identifier: MIT
"""¿Abierto, cerrado, acotado, compacto? Lo esperado es topología de libro, no una salida del motor."""

import itertools
import random

import pytest

from academic_core.application.math_detect import detect
from academic_core.domain.circuits.mathlab import acotacion_de_conjuntos as A
from academic_core.domain.circuits.mathlab import rn

T, F, N = True, False, None


@pytest.mark.parametrize("conjunto, abierto, cerrado, acotado", [
    (["x*y=1"], F, T, F), (["0<x", "x<=1", "y=0"], F, F, T), (["0<x<=1", "y=0"], F, F, T), (["|x|+|y|<=1"], F, T, T), (["y>=x^2", "y<=4"], F, T, T),
    (["x+y+z<=1", "x>=0", "y>=0", "z>=0"], F, T, T), (["x^2-y^2=1"], F, T, F), (["x*y=1", "x>0"], F, N, F), (["x^2+y^2=z^2"], F, T, F),
    (["x^2+y^2=z^2", "z>=0", "z<=2"], F, T, T), (["y>x^2", "y<x^2+1"], T, F, F), (["x+y<=1", "y-2x<=3", "x-3y<=2"], F, T, T), (["x+y<=1", "x-y<=1"], F, T, F),
    (["x^2-2x+y^2<=0"], F, T, T), (["x^4+y^4-x*y<1"], T, F, T), (["1<x^2", "x^2<=4"], F, F, T), (["x>0", "y>0", "x+y<1"], T, F, T), (["x^2*y^2<=1"], F, T, F),
    (["x^3+y^3=1"], F, T, F), (["x^2+x*y+y^2<=1"], F, T, T), (["x>0", "x<=3"], F, F, T), (["y=x^2", "y<=1"], F, T, T)])
def test_clasificacion(conjunto, abierto, cerrado, acotado):
    r = rn.conjunto(conjunto)
    assert (r.abierto, r.cerrado, r.acotado, r.vacio) == (abierto, cerrado, acotado, False)


@pytest.mark.parametrize("conjunto", [["x^2+y^2<0"], ["x>1", "x<0"], ["x+y>3", "x<=1", "y<=2"], ["x^2+y^2<=1", "x>=2"]])
def test_vacio(conjunto):
    r = rn.conjunto(conjunto)
    assert r.vacio and r.abierto and r.cerrado and r.acotado


def test_al_azar_ni_un_si_ni_un_no_falsos():
    """Conjuntos al azar: si se dice acotado, dentro de las cotas están todos los puntos de una rejilla; si se dice vacío, no hay ninguno."""
    r = random.Random(7)
    rejilla = [k / 2 for k in range(-24, 25)]
    vistos = {True: 0, False: 0, None: 0}
    for _ in range(150):
        conds = []
        for _ in range(r.randint(1, 3)):
            c = [r.randint(-2, 2) for _ in range(5)]
            if any(c[:4]):
                conds.append((c, r.randint(-3, 3), r.choice(["<", "<="])))
        if not conds:
            continue
        texto = [f"{a}*x^2+{b}*y^2+{c}*x+{d}*y+{e}*x*y{op}{k}".replace("+-", "-") for (a, b, c, d, e), k, op in conds]
        ls = A.lee([(li.g, li.op) for li in rn._ligaduras(texto)] if hasattr(rn, "_ligaduras") else [(li.g, li.op) for li in map(rn._ligadura, texto)], ["x", "y"])
        si, vacio, _por = A.acotado(ls, ["x", "y"])
        vistos[si] += 1
        dentro = [(x, y) for x, y in itertools.product(rejilla, repeat=2)
                  if all((v := a * x * x + b * y * y + c * x + d * y + e * x * y) < k or op == "<=" and v == k for (a, b, c, d, e), k, op in conds)]
        if vacio:
            assert not dentro, texto
        elif si:
            caja = A._cotas(ls, 2, (A._motzkin(ls, 2) or ([(None, None)] * 2, False))[0])[0]
            assert all((lo is None or lo <= v) and (hi is None or v <= hi) for p in dentro for v, (lo, hi) in zip(p, caja, strict=True)), texto
    assert vistos[True] > 5 and vistos[False] > 50


def test_lo_que_no_es_polinomio_no_se_decide():
    r = rn.conjunto(["ln(x)<=y"])
    assert r.acotado is None


@pytest.mark.parametrize("texto, condiciones", [
    ("¿es compacto el conjunto x^2+y^2<=1, y>=0?", 2), ("¿es abierto {(x,y): x*y<1}?", 1), ("el conjunto {(x,y): 1<x^2+y^2<=4} es cerrado?", 1),
    ("¿es cerrado {(x,y,z) ∈ ℝ³ | x²+y²+z²=1}?", 1), ("estudia si es abierto o cerrado el conjunto y > x² y x + y < 3", 2), ("A={x: 0<x<=1} es compacto", 1)])
def test_se_entiende_la_pregunta(texto, condiciones):
    g = detect(texto)[0]
    assert g.op == "rn" and g.entry["calculo"] == "conjunto" and len(g.entry["conjunto"]) == condiciones


@pytest.mark.parametrize("texto", ["¿es acotada la función x^2?", "x^2+y^2=4", "el conjunto de los números primos es cerrado"])
def test_lo_que_no_es_un_conjunto(texto):
    assert not any(g.op == "rn" for g in detect(texto))
