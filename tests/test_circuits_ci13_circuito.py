# SPDX-License-Identifier: MIT
"""CI-13 ola 3: pregunta ``circuito`` corregida por comportamiento (§15.4.3).

Oráculo independiente del MNA: la respuesta de un RC escrita a mano,
H(jω) = 1/(1 + jωRC), en `complex` de Python, y divisores en `Fraction`.
"""

from __future__ import annotations

import cmath
import inspect
import math
from fractions import Fraction

import pytest

from academic_core.domain.circuits.exercises import EjercicioInvalido, carga, corrige
from academic_core.domain.circuits.exercises import circuito as CI
from academic_core.domain.circuits.exercises import corrector as CO
from academic_core.domain.circuits.exercises import tipos as T

F = Fraction
E12 = (10, 12, 15, 18, 22, 27, 33, 39, 47, 56, 68, 82)


def _ej(**o) -> dict:
    obj = {"id": "c", "tipo": "circuito", "puntos": 3}
    obj.update(o)
    return {"format": "circuits-exercise/1", "id": "CI13-C", "datos": {}, "objetivos": [obj]}


def _paso(crudo, texto):
    ej = carga(crudo)
    return corrige(ej, {"c": texto}).por_paso[0]


RC = "R1 IN OUT 2.2k\nC1 OUT 0 47n"


# ---------------------------------------------------------------------------
# Equivalencia funcional
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("red", [
    RC,
    "C1 0 OUT 47n\nR1 OUT IN 2.2k",                 # orden y sentido de los pines
    "R5 IN OUT 4.7k\nC2 OUT 0 22n",                 # mismo RC = 103,4 µs
    "R1 IN A 1.1k\nR2 A OUT 1.1k\nC1 OUT 0 47n",    # la R partida en dos
])
def test_redes_equivalentes(red):
    p = _paso(_ej(referencia=RC), red)
    assert p.estado == CO.CORRECTO and p.puntos == 3, p.notas
    assert "no en todas las frecuencias" in p.notas[-1]


@pytest.mark.parametrize("red, donde", [
    ("R1 IN OUT 2.2k\nC1 OUT 0 100n", "Hz"),       # otro RC
    ("C1 IN OUT 47n\nR1 OUT 0 2.2k", "continua"),  # paso alto
    ("R1 IN OUT 2.2k\nR2 OUT 0 2.2k", "continua"),
])
def test_redes_distintas_con_contraejemplo(red, donde):
    p = _paso(_ej(referencia=RC), red)
    assert p.estado == CO.INCORRECTO and p.puntos == 0
    assert p.notas[0].startswith("contraejemplo en") and donde in p.notas[0]
    assert "nodo OUT" in p.notas[0]


def _h_rc(r, c, f):
    return 1 / (1 + 1j * 2 * math.pi * f * r * c)


def test_exhaustivo_e12_contra_el_oraculo_rc():
    """Todas las parejas R ∈ E12 (1–8,2 kΩ) × C ∈ E12 (10–82 nF), 144 redes,
    contra la referencia 2,2 kΩ · 47 nF. El oráculo decide con la fórmula del RC
    en coma flotante en las mismas frecuencias; los casos a menos de 10⁻⁶ del
    borde de la tolerancia se excluirían (no hay ninguno en este alcance)."""
    crudo = _ej(referencia=RC)
    ej = carga(crudo)
    freqs = [float(F(p.frecuencia.replace("Hz", ""))) for p in ej.objetivos[0].puntos_prueba
             if p.frecuencia]
    iguales = 0
    for mr in E12:
        for mc in E12:
            r, c = mr * 100, mc * 1e-9
            peor = max(abs(_h_rc(r, c, f) - _h_rc(2200, 47e-9, f)) / abs(_h_rc(2200, 47e-9, f))
                       for f in freqs)
            assert abs(peor - 0.01) > 1e-6
            texto = f"R1 IN OUT {mr * 100}\nC1 OUT 0 {mc}n"
            p = corrige(ej, {"c": texto}).por_paso[0]
            assert (p.estado == CO.CORRECTO) is (peor <= 0.01), (texto, peor, p.notas)
            iguales += p.estado == CO.CORRECTO
    assert iguales == 2          # 2,2k·47n y 4,7k·22n


def test_divisor_resistivo_contra_fraction():
    ref = "R1 IN OUT 3k\nR2 OUT 0 1k"
    ej = carga(_ej(referencia=ref, frecuencias=["1 kHz"]))
    for r1, r2 in [(3, 1), (6, 2), (30, 10), (27, 9), (3, 1.1), (2, 1)]:
        cociente = F(r2).limit_denominator() / (F(r1).limit_denominator() + F(r2).limit_denominator())
        texto = f"R1 IN OUT {r1}k\nR2 OUT 0 {r2}k"
        bien = abs(cociente - F(1, 4)) <= F(1, 4) / 100
        assert (corrige(ej, {"c": texto}).por_paso[0].estado == CO.CORRECTO) is bien, texto


def test_fuentes_dependientes():
    ej = carga(_ej(referencia="E1 OUT 0 IN 0 10", frecuencias=["1 kHz"]))
    assert corrige(ej, {"c": "G1 0 OUT IN 0 10m\nR1 OUT 0 1k"}).por_paso[0].estado == CO.CORRECTO
    p = corrige(ej, {"c": "E1 OUT 0 IN 0 -10"}).por_paso[0]
    assert p.estado == CO.INCORRECTO and "180°" in p.notas[0]


def test_suelo_absoluto_para_salidas_nulas():
    """Paso alto: en continua la salida es 0; una fuga de 10⁻¹² V entra en tol_abs."""
    ref = "C1 IN OUT 47n\nR1 OUT 0 2.2k"
    fuga = ref + "\nR2 IN OUT 2.2e15"
    assert _paso(_ej(referencia=ref), fuga).estado == CO.CORRECTO
    assert _paso(_ej(referencia=ref, tol_abs="0 V"), fuga).estado == CO.INCORRECTO


def test_tolerancia_configurable():
    red = "R1 IN OUT 2.2k\nC1 OUT 0 50n"     # RC un 6 % mayor
    assert _paso(_ej(referencia=RC), red).estado == CO.INCORRECTO
    assert _paso(_ej(referencia=RC, tol="10%"), red).estado == CO.CORRECTO


# ---------------------------------------------------------------------------
# Validez, restricciones y lectura
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("red, trozo", [
    ("R1 IN OUT 2.2k\nC1 OUT X 47n", "falta el nodo 0"),
    ("R1 IN OUT 2.2k\nC1 OUT 0 47n\nR2 OUT Y 1k", "pines sin conectar: R2.2"),
    ("R1 IN OUT 2.2k\nV1 OUT 0 1", "fuentes independientes"),
    ("R1 IN OUT 2.2k\nI1 OUT 0 1m", "fuentes independientes"),
    ("R1 IN X 2.2k\nC1 X 0 47n", "falta el nodo OUT"),
    ("basura", "no se pueden leer"),
])
def test_validez(red, trozo):
    p = _paso(_ej(referencia=RC), red)
    assert p.puntos == 0 and any(trozo in n for n in p.notas), p.notas


def test_respuesta_vacia():
    assert _paso(_ej(referencia=RC), "  ").estado == CO.SIN_RESPUESTA
    with pytest.raises(T.RespuestaIlegible):
        CI.lee_red("", "IN", "OUT")


def test_red_sin_solucion():
    """OUT unido a la entrada por un corto con una dependiente que fuerza otra tensión:
    lazo de fuentes de tensión."""
    p = _paso(_ej(referencia=RC), "E1 OUT 0 IN 0 2\nR1 IN OUT 0")
    assert p.estado == CO.INCORRECTO and "no tiene solución" in p.notas[0]


def test_restricciones():
    o = dict(referencia=RC, max_componentes=2, tipos=["R", "C"], serie="E12")
    assert _paso(_ej(**o), "R1 IN OUT 2.2k\nC1 OUT 0 47n").estado == CO.CORRECTO
    p = _paso(_ej(**o), "R1 IN A 1.1k\nR2 A OUT 1.1k\nC1 OUT 0 47n")
    assert "3 componentes; como mucho 2" in p.notas
    p = _paso(_ej(**o), "R1 IN OUT 2.3k\nC1 OUT 0 47n")
    assert any("fuera de la serie E12" in n for n in p.notas)
    p = _paso(_ej(**o), "R1 IN OUT 2.2k\nE1 OUT 0 IN 0 1")
    assert any("tipo E no permitido" in n for n in p.notas)


def test_m_es_mili_y_se_avisa():
    p = _paso(_ej(referencia="R1 IN OUT 1meg\nR2 OUT 0 1meg"), "R1 IN OUT 1M\nR2 OUT 0 1M")
    assert p.estado == CO.CORRECTO          # 1 mΩ / 1 mΩ también da 1/2
    assert any("MILI" in n for n in p.notas)


def test_lo_que_el_motor_no_resuelve_queda_para_revision(monkeypatch):
    ej = carga(_ej(referencia=RC))
    monkeypatch.setattr(CI, "_dc", lambda red, salida: (None, "unsupported", "D sin modelo"))
    c = corrige(ej, {"c": RC})
    assert c.por_paso[0].estado == T.NO_VERIFICADO and c.puntos == 0 and c.revision == ("c",)


# ---------------------------------------------------------------------------
# Carga
# ---------------------------------------------------------------------------

def test_frecuencias_por_defecto_logaritmicas():
    o = carga(_ej(referencia=RC)).objetivos[0]
    assert [p.nombre for p in o.puntos_prueba] == [
        "continua", "10Hz", "100Hz", "1000Hz", "10000Hz", "100000Hz"]
    o = carga(_ej(referencia=RC, banda=["1 kHz", "16 kHz"], dc=False)).objetivos[0]
    assert [p.nombre for p in o.puntos_prueba] == ["1000Hz", "2000Hz", "4000Hz", "8000Hz", "16000Hz"]


def test_referencia_contra_el_oraculo():
    o = carga(_ej(referencia=RC, frecuencias=["1 kHz"], dc=False)).objetivos[0]
    re, im = o.puntos_prueba[0].referencia
    h = _h_rc(2200, 47e-9, 1000)
    assert cmath.isclose(complex(float(re), float(im)), h, rel_tol=1e-12)


@pytest.mark.parametrize("roto", [
    {"referencia": "R1 IN X 1k\nR2 X 0 1k"},              # sin OUT
    {"referencia": "R1 IN OUT 1k\nV1 OUT 0 1"},
    {"referencia": "R1 IN OUT 1k\nR2 OUT 0 1k", "max_componentes": 1},
    {"referencia": "R1 IN OUT 1.1k\nR2 OUT 0 1k", "serie": "E6"},
    {"referencia": "C1 IN OUT 1u\nC2 OUT 0 1u"},          # sin solución en continua
    {"referencia": RC, "tipos": ["Q"]},
    {"referencia": RC, "entrada": "OUT"},
    {"referencia": RC, "salida": "0"},
    {"referencia": RC, "tol": "0.01"},
    {"referencia": RC, "tol_abs": "1 A"},
    {"referencia": RC, "banda": ["10 kHz", "10 Hz"]},
    {"referencia": RC, "banda": ["10 V", "1 kV"]},
    {"referencia": RC, "frecuencias": ["0 Hz"]},
    {"referencia": RC, "dc": "si"},
    {"referencia": RC, "max_componentes": 0},
    {"referencia": RC, "serie": "E7"},
    {"referencia": RC, "raro": 1},
])
def test_carga_rehusa(roto):
    with pytest.raises(EjercicioInvalido):
        carga(_ej(**roto))


def test_sin_continua_el_divisor_capacitivo_si_vale():
    o = carga(_ej(referencia="C1 IN OUT 1u\nC2 OUT 0 1u", dc=False)).objetivos[0]
    assert all(p.frecuencia for p in o.puntos_prueba)
    assert corrige(carga(_ej(referencia="C1 IN OUT 1u\nC2 OUT 0 1u", dc=False)),
                   {"c": "C1 IN OUT 2u\nC2 OUT 0 2u"}).por_paso[0].estado == CO.CORRECTO


def test_determinista():
    ej = carga(_ej(referencia=RC))
    a, b = corrige(ej, {"c": RC}), corrige(carga(_ej(referencia=RC)), {"c": RC})
    assert a.digest == b.digest and a.por_paso == b.por_paso


def test_sin_eval_ni_azar():
    src = inspect.getsource(CI)
    for prohibido in ("eval(", "exec(", "subprocess", "__import__", "random.", "time.time",
                      "datetime.now", "open(", "os.environ"):
        assert prohibido not in src


def test_borde_exacto_de_la_tolerancia():
    """Divisor resistivo: el fasor sale racional exacto. 101/400 = 1/4 · 1,01."""
    ej = carga(_ej(referencia="R1 IN OUT 3k\nR2 OUT 0 1k", frecuencias=["1 kHz"]))
    assert corrige(ej, {"c": "R1 IN OUT 299\nR2 OUT 0 101"}).por_paso[0].estado == CO.CORRECTO
    assert corrige(ej, {"c": "R1 IN OUT 2989\nR2 OUT 0 1011"}).por_paso[0].estado == CO.INCORRECTO


def test_referencia_sin_solucion_en_alterna_se_rehusa(monkeypatch):
    monkeypatch.setattr(CI, "_ac", lambda red, salida, f: (None, "invalid", "singular"))
    with pytest.raises(EjercicioInvalido, match="no se resuelve a"):
        carga(_ej(referencia=RC))
