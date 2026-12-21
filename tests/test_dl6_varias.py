"""DL-6: coma fija, lógica proposicional, tamaños, reloj, costes, retardos y convertidor."""

from __future__ import annotations

import random
from fractions import Fraction

import pytest

from academic_core.application.digital_galeria import ejemplo
from academic_core.domain.digital.calc import varias as V
from academic_core.errors import ValidationError


@pytest.mark.parametrize("modo", V.REDONDEOS)
def test_coma_fija_exhaustiva_en_q2_3(modo):
    """Todos los múltiplos de 1/64 en [−5, 5] (alcance finito), con y sin signo."""
    for k in range(-320, 321):
        x = Fraction(k, 64)
        for con_signo in (True, False):
            for desb in ("saturar", "envolver"):
                r = V.coma_fija(str(x.numerator) + "/" + str(x.denominator), 2, 3, con_signo, modo, desb)
                assert r.verificado, (x, modo, con_signo, desb)
                q = r.datos["valor"]
                lsb = Fraction(1, 8)
                lo, hi = ((-4, 4 - lsb) if con_signo else (0, 4 - lsb))
                if lo <= x <= hi:
                    assert abs(x - q) <= (lsb if modo in ("truncar", "cero") else lsb / 2)
                    if modo == "truncar":
                        assert q <= x
                    if modo == "cero":
                        assert abs(q) <= abs(x)
                elif desb == "saturar":
                    assert q in (Fraction(lo), hi)


def test_coma_fija_conocida():
    r = V.coma_fija("0.1", 0, 7)                       # Q0.7
    assert r.datos["entero"] == 13 and r.datos["valor"] == Fraction(13, 128)
    assert V.coma_fija("1.75", 1, 2).datos["bits"] == "0111"
    assert V.coma_fija("-1.75", 1, 2).datos["bits"] == "1001"


def test_logica_frente_a_mathlab_y_clases():
    assert V.logica("A -> (B -> A)").valor == "tautología"
    assert V.logica("A & ~A").valor == "contradicción"
    r = V.logica("A·A'")
    assert r.valor == "contradicción"
    r = V.logica("(A -> B) <-> (~B -> ~A)")
    assert r.valor == "tautología" and r.verificado
    r = V.logica("(A + B) -> C")
    assert r.valor.startswith("contingencia") and r.verificado and r.datos["modelo"]
    rng = random.Random(3)
    for _ in range(60):
        vs = "ABCD"[: rng.randint(1, 4)]
        f = _aleatoria(rng, vs, 3)
        r = V.logica(f)
        assert r.verificado is not False, f


def _aleatoria(rng, vs, d):
    if d == 0 or rng.random() < 0.3:
        return rng.choice(vs)
    op = rng.choice(["->", "<->", "+", "·", "~"])
    if op == "~":
        return f"~({_aleatoria(rng, vs, d - 1)})"
    return f"({_aleatoria(rng, vs, d - 1)} {op} {_aleatoria(rng, vs, d - 1)})"


def test_tamanos_memoria_y_dimensionado():
    assert "2^32 = 4294967296" in V.tamanos(32).valor
    assert "[-2147483648, 2147483647]" in V.tamanos(32).valor
    for w in range(1, 2000):
        r = V.memoria(w, 8)
        l = r.datos["lineas"]
        assert (1 << l) >= w and (l == 0 or (1 << (l - 1)) < w)
    assert V.memoria(65536, 8).datos["bytes"] == 65536
    for n in range(1, 300):
        b = V.dimensionado(n).datos["binario"]
        assert (1 << b) >= n and (b == 1 or 1 << (b - 1) < n)


def test_reloj_y_frecuencia_maxima():
    r = V.reloj(frecuencia="250MHz")
    assert r.datos["periodo"] == Fraction(4, 10**9) and "4 ns" in r.valor
    assert V.reloj(periodo="20ns", t_alto="5ns").datos["ciclo"] == Fraction(1, 4)
    f = V.frecuencia_maxima("1ns", "3ns", "1ns", "0.5ns", "0.25ns", "1ns")
    assert f.datos["periodo_min"] == Fraction(5, 10**9) and f.datos["fmax"] == 200 * 10**6
    assert f.datos["holgura_hold"] == Fraction(-1, 4 * 10**9) and f.avisos
    assert V.ancho_de_banda(64, "100MHz", 2).datos["bps"] == 64 * 2 * 10**8
    for bad in ("x", "4Ms", "-"):
        with pytest.raises(ValidationError):
            V.reloj(periodo=bad)


def test_costes_y_camino_critico_en_la_galeria():
    d = ejemplo("sumador4")
    els, wires = d.datos_planos()
    c = V.costes(els, wires)
    assert c.verificado and c.datos["por_tipo"] == {"XOR": 8, "AND": 8, "OR": 4}
    assert c.datos["transistores"] == 8 * 12 + 8 * 6 + 4 * 6
    r = V.retardo(els, wires)
    assert r.verificado and r.datos["total"] == 9            # acarreo en cascada: 1 + 2·4
    r = V.retardo(els, wires, {"XOR": 3, "AND": 2, "OR": 2})
    # con XOR = 3 y AND = OR = 2: el acarreo sale en 7, 11, 15 y 19
    assert r.verificado and r.datos["total"] == 19 and r.datos["camino"][-1] == "Co"


def test_convertidor_de_expresion():
    for destino in ("sop", "pos", "suma", "producto", "nand", "nor"):
        r = V.convertir_expresion("A·B + C'", destino)
        assert r.verificado, destino
    assert V.convertir_expresion("A·B + C'", "suma").valor == "Σm(0, 2, 4, 6, 7)"
    assert V.convertir_expresion("A·B + C'", "producto").valor == "ΠM(1, 3, 5)"


def test_redondeo_desconocido_con_valor_exacto_es_error_de_validacion():
    """Regresión (DL-13 corte 19): con un valor exacto no se pasaba por el redondeo y el modo
    desconocido acababa en ``KeyError``; ahora se rechaza antes de calcular."""
    for valor in ("0.5", "3", "0"):
        with pytest.raises(ValidationError, match="redondeo desconocido"):
            V.coma_fija(valor, 2, 3, redondeo="raro")
