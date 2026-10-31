"""XTF/ITF en el BJT de Gummel–Poon (CI9-58): validación, identidad carga–capacidad y mutación.

Alcance: la carga de difusión `q = TF·cbe·(1 + argtf)` y su capacidad `C = TF·gbe·(1 + arg2)` de ngspice
(`bjtload.c`, VTF = ∞). El contraste del umbral con el shooting y con ngspice se mide en scripts
(docs/gates/GATE-CIRCUITS-LAB-CI9-58.md §6); aquí solo lo que es exacto o local.
"""
import math
import sys
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from academic_core.domain.engineering.circuits import osciladores_rf_gp as G
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.engineering.circuits.osciladores import disena_colpitts

import circuits_shooting as S


def test_xtf_sin_tf_se_rechaza():
    with pytest.raises(EntradaInvalida):
        G._valida(G.ModeloGP(is_="1e-15", xtf="2"))


def test_itf_sin_xtf_se_rechaza():
    with pytest.raises(EntradaInvalida):
        G._valida(G.ModeloGP(is_="1e-15", tf="1e-9", itf="1e-3"))


@pytest.mark.parametrize("campo", ["xtf", "itf"])
@pytest.mark.parametrize("malo", ["0", "-1", "abc"])
def test_valores_no_positivos_se_rechazan(campo, malo):
    kw = dict(is_="1e-15", tf="1e-9", xtf="2", itf="1e-3")
    kw[campo] = malo
    with pytest.raises(EntradaInvalida):
        G._valida(G.ModeloGP(**kw))


@pytest.mark.parametrize("xtf, itf", [(2.0, 1e-3), (0.7, 5e-4), (3.0, None)])
def test_capacidad_es_la_derivada_de_la_carga_del_oraculo(xtf, itf):
    """`d/dv [cbe·(1 + argtf)] = gbe·(1 + arg2)`: el oráculo (`_arg2`) frente a la derivada de la carga por
    paso complejo (independiente de la fórmula de `arg2`)."""
    vt, is_ = 0.0258, 1e-15

    def q(v):
        cbe = is_ * (np.exp(v / vt) - 1)
        if itf is None:
            a1 = xtf
        else:
            t = cbe / (cbe + itf)
            a1 = xtf * t * t
        return cbe * (1 + a1)
    import numpy as np
    for v in (0.55, 0.62, 0.68, 0.72):
        h = 1e-30
        dq = (q(v + 1j * h)).imag / h
        gbe = is_ / vt * math.exp(v / vt)
        esperado = gbe * (1 + S._arg2(is_ * (math.exp(v / vt) - 1), xtf, itf))
        assert dq == pytest.approx(esperado, rel=1e-10)


def test_xtf_del_dominio_coincide_con_el_del_oraculo():
    with con_precision():
        osc = disena_colpitts("10e-6", "1e-9", "4e-9")
        ent = G._entradas(osc, "1000", "1e-3", G.ModeloGP(is_="1e-15", tf="1e-9", xtf="2", itf="1e-3",
                                                           vcb="14"), "150", "1000", None, "100e-9",
                          "2e-7", None, "300.15", None)
        nb = G._nucleo(osc, ent, 2, 64)
        for ic in ("1e-6", "1e-4", "1e-3", "5e-3"):
            a1, a2 = nb._xtf(Decimal(ic))
            assert float(a2) == pytest.approx(S._arg2(float(ic), 2.0, 1e-3), rel=1e-12)
            t = float(ic) / (float(ic) + 1e-3)
            assert float(a1) == pytest.approx(2.0 * t * t, rel=1e-12)


def test_sin_xtf_el_resultado_es_el_de_antes_exacto():
    with con_precision():
        osc = disena_colpitts("10e-6", "1e-9", "4e-9")
        kw = dict(is_="1e-15", tf="1e-9", cje="10e-12", vcb="14")
        ent = G._entradas(osc, "1000", "1e-3", G.ModeloGP(**kw), "150", "1000", None, "100e-9",
                          "2e-7", None, "300.15", None)
        nb = G._nucleo(osc, ent, 2, 64)
        assert nb._xtf(Decimal("1e-3")) == (0, 0)


def test_mutacion_arg2_mal_escrito_se_detecta(monkeypatch):
    """Si `arg2` omitiera el término de la derivada de `argtf` (`argtf` en vez de `argtf·(3 − 2t)`),
    la identidad carga–capacidad fallaría."""
    def mal(cbe, xtf, itf):
        t = cbe / (cbe + itf)
        return xtf * t * t
    monkeypatch.setattr(S, "_arg2", mal)
    with pytest.raises(AssertionError):
        test_capacidad_es_la_derivada_de_la_carga_del_oraculo(2.0, 1e-3)
