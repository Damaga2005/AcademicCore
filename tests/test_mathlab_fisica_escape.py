# SPDX-License-Identifier: MIT
"""§4 (MATHLAB-HUECOS-TEORICOS): resultado de ESCAPE en la oscilación 1-D.

Cuando ``E > U∞`` no hay punto de retroceso: el periodo pedido no existe.
El motor declara ahora un resultado de escape con ``v∞`` en lugar de una
negativa seca, pero sigue fallando cerrado si U∞ no es finita/verificable.

Oráculo independiente: números calculados a mano y la identidad
``E = U∞ + ½·m·v∞²`` escrita con esos números, nunca la fórmula del motor.
"""

from __future__ import annotations

import math

import pytest

import academic_core.domain.circuits.mathlab as ML
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import mecanica_potencial
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


# U = 1 − 1/(1+x²): mínimo en x=0 con U=0, U″(0)=2, y U∞=1 finita.
POT = {"tipo": "expr", "expr": "1 - 1/(1+x^2)"}


def _pot(m=1, **extra):
    return {**POT, "m": m, **extra}


# ---------------------------------------------------------------------------
# 1. escape con U∞ finita detectada
# ---------------------------------------------------------------------------


def test_escape_con_asintota_finita_declara_tipo_y_v_inf():
    # E=3, U∞=1, m=1 → v∞ = √2(3−1)/1 = 2 (a mano).
    r = mecanica_potencial.oscilacion(_pot(), 3)
    assert r["tipo"] == "escape"
    assert r["confinado"] is False
    assert r["periodo"] is None
    assert "no hay órbita cerrada" in r["motivo_periodo"]
    assert r["U_inf"] == pytest.approx(1.0)
    assert r["v_inf"] == pytest.approx(2.0)
    assert r["v_inf_exacto"] == "2"
    assert math.isinf(r["T"])  # la cantidad pedida diverge, se dice


def test_escape_con_masa_distinta_de_la_unidad():
    # E=5, U∞=1, m=2 → v∞ = √2(5−1)/2 = 2; identidad: 1 + ½·2·2² = 5.
    r = mecanica_potencial.oscilacion(_pot(m=2), 5)
    assert r["m"] == 2.0
    assert r["v_inf"] == pytest.approx(2.0)
    assert 1.0 + 0.5 * 2.0 * 2.0 ** 2 == pytest.approx(5.0)


@pytest.mark.parametrize("E,m,v_mano,energia_mano", [
    (3, 1, 2.0, 1.0 + 0.5 * 1.0 * 2.0 ** 2),        # 3
    (9, 1, 4.0, 1.0 + 0.5 * 1.0 * 4.0 ** 2),        # 9
    (5, 2, 2.0, 1.0 + 0.5 * 2.0 * 2.0 ** 2),        # 5
    (11, 2, math.sqrt(10), 1.0 + 0.5 * 2.0 * 10.0),  # 11
])
def test_escape_oraculo_independiente_energia(E, m, v_mano, energia_mano):
    """El oráculo son los números escritos a mano, no el cálculo del motor."""
    r = mecanica_potencial.oscilacion(_pot(m=m), E)
    assert r["v_inf"] == pytest.approx(v_mano, rel=1e-12)
    assert energia_mano == pytest.approx(E, rel=1e-12)


# ---------------------------------------------------------------------------
# 2. U∞ declarada por el llamador, verificada antes de usarla
# ---------------------------------------------------------------------------


def test_escape_con_U_inf_declarada_y_verificada():
    # E=11, U∞=1 declarada, m=2 → v∞ = √10; identidad: 1 + ½·2·10 = 11.
    r = mecanica_potencial.oscilacion(_pot(m=2, U_inf="1"), 11)
    assert r["tipo"] == "escape"
    assert r["U_inf"] == pytest.approx(1.0)
    assert r["v_inf"] == pytest.approx(math.sqrt(10))
    assert r["origen_U_inf"].startswith("declarada")
    assert 1.0 + 0.5 * 2.0 * 10.0 == pytest.approx(11.0)


def test_escape_declaracion_incorrecta_no_inventa_v_inf():
    # Se declara U∞=5 pero la U realmente tiende a 1: la verifica falla.
    with pytest.raises(UnsupportedError, match="sin retroceso"):
        mecanica_potencial.oscilacion(_pot(U_inf=5), 11)


def test_escape_U_inf_no_finita_es_entrada_invalida():
    with pytest.raises(ValidationError, match="BAD_INPUT"):
        mecanica_potencial.oscilacion(_pot(U_inf="oo"), 3)


# ---------------------------------------------------------------------------
# 3. se mantiene el fail closed cuando no hay U∞ utilizable
# ---------------------------------------------------------------------------


def test_escape_E_exactamente_en_U_inf_falla_cerrado():
    # E = U∞ = 1: no se afirma v∞ = 0; el rechazo de siempre sigue vigente.
    with pytest.raises(UnsupportedError, match="sin retroceso.*E escapa"):
        mecanica_potencial.oscilacion(_pot(), 1)


def test_escape_potencial_no_acotado_arriba_falla_cerrado():
    # U = x² crece sin cota: aunque el barrido se quede corto, U∞ no existe.
    with pytest.raises(UnsupportedError, match="sin retroceso.*E escapa"):
        mecanica_potencial.oscilacion({"tipo": "poli", "coef": [0, 0, 1], "m": 1}, 1e30)


def test_escape_coseno_no_tiene_U_inf_falla_cerrado():
    # U = 1 − cos(2πx) oscila: no converge, así que no se inventa v∞.
    with pytest.raises(UnsupportedError, match="sin retroceso.*E escapa"):
        mecanica_potencial.oscilacion({"tipo": "cos", "U0": 2, "a": 1, "m": 1}, 5)


# ---------------------------------------------------------------------------
# 4. la rama confinada no se toca
# ---------------------------------------------------------------------------


def test_confinado_sigue_dando_el_mismo_periodo():
    # U = 2x², m = 1, E = 3: ω = 2 y T = π exactos en la armónica.
    r = mecanica_potencial.oscilacion({"tipo": "poli", "coef": [0, 0, 2], "m": 1}, 3)
    assert "tipo" not in r and "periodo" not in r
    assert r["omega"] == pytest.approx(2.0)
    assert r["T"] == pytest.approx(math.pi, rel=1e-3)
    assert r["T_armonico"] == pytest.approx(math.pi, rel=1e-9)


# ---------------------------------------------------------------------------
# 5. traza, precisión y calculadora
# ---------------------------------------------------------------------------


def test_escape_traza_explica_periodo_indefinido_y_no_oscilacion():
    tr = Trace()
    r = mecanica_potencial.oscilacion(_pot(), 3, trace=tr)
    assert r["tipo"] == "escape"
    texto = tr.to_text()
    assert "no hay órbita cerrada" in texto
    assert any(p.rule == "sen.osc_escape" and "no está definido" in p.label
               and "no de oscilación" in p.label for p in tr)
    assert any("E = U∞ + ½mv∞²" in p.why for p in tr)


def test_escape_precision_declarada_cuando_la_forma_exacta_no_cierra():
    # E=3, U∞=1, m=3 → v∞² = 4/3: no es cuadrado perfecto, se da sqrt(4/3).
    r = mecanica_potencial.oscilacion(_pot(m=3), 3)
    assert r["v_inf_exacto"] == "sqrt(4/3)"
    assert r["v_inf"] == pytest.approx(math.sqrt(4 / 3))
    assert "float" in r["precision"] and "~15 cifras" in r["precision"]


def test_escape_a_nivel_de_calculadora_pasa_el_contrato():
    r = ML.calcular(ML.Peticion("fisica", {
        "calculo": "oscilacion",
        "potencial": _pot(),
        "E": 3,
    }))
    assert C.validar_forma(r) == [], C.validar_forma(r)
    assert r.ok
    assert "inf" in r.exacto
    assert any("no hay órbita cerrada" in p.label for p in r.traza)


# ---------------------------------------------------------------------------
# 6. entradas inválidas (fail closed de siempre)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("m", [0, -1, "0"])
def test_escape_masa_invalida(m):
    with pytest.raises(ValidationError, match="BAD_INPUT.*m > 0"):
        mecanica_potencial.oscilacion(_pot(m=m), 3)


def test_escape_E_no_supera_el_minimo():
    with pytest.raises(ValidationError, match="BAD_INPUT.*no supera el mínimo"):
        mecanica_potencial.oscilacion(_pot(), 0)


def test_escape_potencial_desconocido():
    with pytest.raises(ValidationError, match="BAD_INPUT.*potencial"):
        mecanica_potencial.oscilacion({"tipo": "desconocido", "m": 1}, 3)
