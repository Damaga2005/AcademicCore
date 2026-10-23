# SPDX-License-Identifier: MIT
"""TR-S-2 ola 4: regla de Mason literal (pedagógica) + bloques clásicos."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from fractions import Fraction

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits import diagrama_bloques as db
from academic_core.domain.engineering.circuits import simbolico as S
from academic_core.domain.engineering.units import parse_quantity as q


def _rc():
    c = Circuit("d")
    c.add(Component("V1", "V", q("1 V"), {"+": "i", "-": "0"},
                    parameters={"ac_mag": q("1 V")}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "i", "2": "o"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "o", "2": "0"}))
    return c


def _rl():
    c = Circuit("d")
    c.add(Component("V1", "V", q("1 V"), {"+": "i", "-": "0"},
                    parameters={"ac_mag": q("1 V")}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "i", "2": "o"}))
    c.add(Component("L1", "L", q("1 mH"), {"1": "o", "2": "0"}))
    return c


def _escalera():
    """Dos nudos interiores (m, o): ejercita pares de lazos no tocantes."""
    c = Circuit("d")
    c.add(Component("V1", "V", q("1 V"), {"+": "i", "-": "0"},
                    parameters={"ac_mag": q("1 V")}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "i", "2": "m"}))
    c.add(Component("R2", "R", q("2 kohm"), {"1": "m", "2": "o"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "o", "2": "0"}))
    return c


def test_mason_terminos_rc_cuentas():
    d = db.construye_bloques(_rc(), {})
    t = db.mason_terminos(d, "i", "o")
    assert t.estado == db.ESTADO_SOLVED
    assert len(t.caminos) == 1
    assert len(t.lazos) == 1
    assert t.caminos[0].nodos == ("i", "o")
    # el camino no toca ningún lazo útil y su cofactor es 1
    assert S.evalua(t.caminos[0].cofactor, {"R1": Fraction(1000),
                                            "C1": Fraction(1, 1000000),
                                            "s": Fraction(8)}) == 1


def test_mason_terminos_rl_cuentas():
    d = db.construye_bloques(_rl(), {})
    t = db.mason_terminos(d, "i", "o")
    assert t.estado == db.ESTADO_SOLVED
    assert len(t.caminos) == 1
    assert len(t.lazos) == 1
    assert t.caminos[0].nodos == ("i", "o")


def test_mason_terminos_lazos_no_tocantes_escalera():
    d = db.construye_bloques(_escalera(), {})
    t = db.mason_terminos(d, "i", "o")
    assert t.estado == db.ESTADO_SOLVED
    assert len(t.caminos) == 1
    # hay un par de lazos (auto-lazo en m y auto-lazo en o) que no se tocan
    disjuntos = [l for l in t.lazos if set(l.nodos) == {"m"}]
    disjuntos += [l for l in t.lazos if set(l.nodos) == {"o"}]
    assert len(disjuntos) == 2
    assert set(disjuntos[0].nodos).isdisjoint(set(disjuntos[1].nodos))


def test_mason_es_expr():
    d = db.construye_bloques(_rc(), {})
    T = db.funcion_transferencia_mason(d, "i", "o")
    assert isinstance(T, S.Cociente)


def test_mason_cramer_coinciden_rc_varios_s():
    d = db.construye_bloques(_rc(), {})
    T_cramer = db.funcion_transferencia(d, "i", "o")
    T_mason = db.funcion_transferencia_mason(d, "i", "o")
    R = Fraction(1000)
    C = Fraction(1, 1000000)
    for s in (Fraction(1, 80), Fraction(1, 8), Fraction(8), Fraction(800)):
        vals = {"R1": R, "C1": C, "s": s}
        assert S.evalua(T_cramer, vals) == S.evalua(T_mason, vals)
        # y las dos, al valor exacto del divisor RC
        assert S.evalua(T_mason, vals) == Fraction(1) / (1 + s * R * C)


def test_mason_cramer_coinciden_rl_varios_s():
    d = db.construye_bloques(_rl(), {})
    T_cramer = db.funcion_transferencia(d, "i", "o")
    T_mason = db.funcion_transferencia_mason(d, "i", "o")
    R = Fraction(1000)
    L = Fraction(1, 1000)
    for s in (Fraction(1, 80), Fraction(1, 8), Fraction(8), Fraction(800)):
        vals = {"R1": R, "L1": L, "s": s}
        assert S.evalua(T_cramer, vals) == S.evalua(T_mason, vals)
        assert S.evalua(T_mason, vals) == (s * L) / (R + s * L)


def test_verifica_mason_rc():
    d = db.construye_bloques(_rc(), {})
    ok, detalle = db.verifica_mason(d, "i", "o")
    assert ok, detalle


def test_verifica_mason_rl():
    d = db.construye_bloques(_rl(), {})
    ok, detalle = db.verifica_mason(d, "i", "o")
    assert ok, detalle


def test_verifica_mason_escalera():
    d = db.construye_bloques(_escalera(), {})
    ok, detalle = db.verifica_mason(d, "i", "o")
    assert ok, detalle


def test_mason_to_dict():
    d = db.construye_bloques(_rc(), {})
    t = db.mason_terminos(d, "i", "o")
    dd = t.to_dict()
    assert dd["entrada"] == "i" and dd["salida"] == "o"
    assert dd["estado"] == db.ESTADO_SOLVED
    assert dd["delta"] and dd["numerador"] and dd["funcion"]
    assert len(dd["caminos"]) == 1 and len(dd["lazos"]) == 1
    assert dd["caminos"][0]["nodos"] == ["i", "o"]
    assert dd["caminos"][0]["ganancia"]


def test_mason_limite_excedido(monkeypatch):
    d = db.construye_bloques(_rc(), {})
    monkeypatch.setattr(db, "LIMITE_LAZOS", 0)
    t = db.mason_terminos(d, "i", "o")
    assert t.estado == db.LIMIT_EXCEEDED
    assert "no se trunca" in t.motivo
    with pytest.raises(ValueError):
        db.funcion_transferencia_mason(d, "i", "o")


def test_mason_entrada_igual_salida():
    d = db.construye_bloques(_rc(), {})
    T = db.funcion_transferencia_mason(d, "i", "i")
    assert S.evalua(T, {"R1": Fraction(1000), "C1": Fraction(1, 1000000),
                        "s": Fraction(8)}) == 1


def test_bloques_clasicos_rc():
    d = db.construye_bloques(_rc(), {})
    dc = db.bloques_clasicos(d, "i", "o")
    assert dc.entrada == "i"
    assert dc.salida == "o"
    sumadores = [b for b in dc.bloques if isinstance(b, db.Sumador)]
    assert any(len(b.entradas) >= 2 for b in sumadores)
    assert any(b.nodo == "o" for b in sumadores)
    tomas = [b for b in dc.bloques if isinstance(b, db.Toma)]
    assert any(b.nodo == "o" for b in tomas)
    fuentes = [b for b in dc.bloques if isinstance(b, db.Fuente)]
    assert len(fuentes) == 1 and fuentes[0].nodo == "i"
    # una conexión por rama del SFG
    assert len(dc.conexiones) == len(d.ramas)


def test_bloques_clasicos_por_defecto():
    d = db.construye_bloques(_rc(), {})
    dc = db.bloques_clasicos(d)
    assert dc.entrada == d.entrada
    assert dc.salida == d.salida


def test_bloques_clasicos_roundtrip():
    d = db.construye_bloques(_rc(), {})
    dc = db.bloques_clasicos(d, "i", "o")
    dd = dc.to_dict()
    dc2 = db.DiagramaClasico.from_dict(dd)
    assert dc2 == dc
    assert dc2.to_dict() == dd
    assert dc2.version == db.VERSION_CLASICO
