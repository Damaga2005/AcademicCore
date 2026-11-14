# SPDX-License-Identifier: MIT
"""CI-13 ola 2: tipos de pregunta ``expresion``, ``incertidumbre``,
``valores-normalizados`` y ``region-de-trabajo`` (§15.1, §15.4.1.6, §15.10, Anexo C).

Oráculos propios: funciones racionales generadas aquí y evaluadas con
`Fraction`, la serie E12 escrita a mano, la regla de cifras de U del Anexo C
aplicada a mano. Semillas fijas.
"""

from __future__ import annotations

import inspect
import random
from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.circuits.exercises import EjercicioInvalido, carga, corrige
from academic_core.domain.circuits.exercises import corrector as CO
from academic_core.domain.circuits.exercises import tipos as T

D = Decimal
F = Fraction


def _ej(*objetivos, datos=None, **extra) -> dict:
    e = {"format": "circuits-exercise/1", "id": "CI13-T", "datos": datos or {},
         "objetivos": list(objetivos)}
    e.update(extra)
    return e


def _paso(crudo: dict, texto: str, **kw):
    ej = carga(crudo)
    return corrige(ej, {ej.objetivos[0].id: texto}, **kw).por_paso[0]


# ---------------------------------------------------------------------------
# expresion
# ---------------------------------------------------------------------------

def _rc(**kw):
    o = {"id": "h", "tipo": "expresion", "variables": ["s", "R", "C"],
         "esperado": "1/(1+s*R*C)", "definiciones": {"wc": "1/(R*C)"}, "puntos": 2}
    o.update(kw)
    return _ej(o)


@pytest.mark.parametrize("dada", [
    "1/(1+s*R*C)", "1/(1+R*C*s)", "1/(s*C*R+1)", "wc/(s+wc)", "(1/(R*C))/(s+1/(R*C))",
    "R*C/(R*C+s*R^2*C^2)", "2/(2+2*s*R*C)", "1/(1 + s*R*C)^1",
])
def test_formas_equivalentes(dada):
    p = _paso(_rc(), dada)
    assert p.estado == CO.CORRECTO and p.puntos == 2


@pytest.mark.parametrize("dada", [
    "1/(1+s*R)", "1/(1-s*R*C)", "s*R*C/(1+s*R*C)", "1/(1+s*R*C)+1/10^15",
    "wc/(s-wc)", "1/(1+2*s*R*C)",
])
def test_formas_no_equivalentes(dada):
    p = _paso(_rc(), dada)
    assert p.estado == CO.INCORRECTO and p.puntos == 0
    assert "no coincide en" in p.notas[0]


def test_equivalencia_demostrada_cuando_la_forma_normal_la_da():
    ej = _ej({"id": "e", "tipo": "expresion", "variables": ["s", "R"], "esperado": "R*(s+1)"})
    p = _paso(ej, "R*s + R")
    assert p.estado == CO.CORRECTO and p.notas == ("equivalencia demostrada por forma normal",)


def test_la_evidencia_numerica_se_dice_como_tal():
    p = _paso(_rc(), "wc/(s+wc)")
    assert "evidencia numérica, no demostración" in p.notas[0]


def test_simbolo_ajeno():
    p = _paso(_rc(), "1/(1+s*R*L)")
    assert p.estado == CO.INCORRECTO and "L" in p.notas[0]


@pytest.mark.parametrize("dada", ["2s", "1/(1+sRC", "__import__('os')", "", "1;2", "x" * 300])
def test_ilegible(dada):
    c = corrige(carga(_rc()), {"h": dada})
    assert c.por_paso[0].estado in (CO.ILEGIBLE, CO.SIN_RESPUESTA) and c.puntos == 0


def test_no_decidible_queda_para_revision_sin_puntos():
    c = corrige(carga(_rc()), {"h": "sqrt(-s*R*C)"})
    assert c.por_paso[0].estado == T.NO_VERIFICADO and c.puntos == 0
    assert c.revision == ("h",) and c.a_dict()["pendiente_revision"] == ["h"]


def test_racionales_generadas_contra_fraction():
    """(a + b·s)/(c + d·s) con enteros sembrados: la misma multiplicada arriba y
    abajo por (1 + s) es equivalente; con un coeficiente cambiado, no (el oráculo
    `Fraction` comprueba que de verdad difieren en algún punto de [1/2, 11/2])."""
    rng = random.Random(1331)
    for _ in range(60):
        a, b, c, d = (rng.randint(1, 9) for _ in range(4))
        ej = carga(_ej({"id": "h", "tipo": "expresion", "variables": ["s"],
                        "esperado": f"({a}+{b}*s)/({c}+{d}*s)"}))
        eq = f"(({a}+{b}*s)*(1+s))/(({c}+{d}*s)*(1+s))"
        assert corrige(ej, {"h": eq}).por_paso[0].estado == CO.CORRECTO, eq
        b2 = b + 1
        difieren = any(F(a + b * x, c + d * x) != F(a + b2 * x, c + d * x)
                       for x in (F(1, 2), F(3), F(11, 2)))
        assert difieren
        mal = f"({a}+{b2}*s)/({c}+{d}*s)"
        assert corrige(ej, {"h": mal}).por_paso[0].estado == CO.INCORRECTO, mal


def test_puntos_sembrados_deterministas():
    p1 = list(T._puntos_sembrados("a/b", ("s", "R")))
    p2 = list(T._puntos_sembrados("a/b", ("s", "R")))
    p3 = list(T._puntos_sembrados("a/c", ("s", "R")))
    assert p1 == p2 != p3 and len(p1) == T._INTENTOS
    assert all(D("0.5") <= v <= D("5.5") for p in p1 for v in p.values())


@pytest.mark.parametrize("roto", [
    {"variables": []}, {"variables": ["s", "s"]}, {"variables": "s"},
    {"esperado": "1/(1+s*R*L)"}, {"esperado": "1/(1+"}, {"esperado": "sqrt(-s-R-C)"},
    {"definiciones": {"R": "1"}}, {"definiciones": {"wc": "1/L"}}, {"raro": 1},
])
def test_carga_expresion_rehusa(roto):
    with pytest.raises(EjercicioInvalido):
        carga(_rc(**roto))


# ---------------------------------------------------------------------------
# incertidumbre
# ---------------------------------------------------------------------------

def _u(**kw):
    o = {"id": "u", "tipo": "incertidumbre", "unidad": "V", "esperado": "12.34 V",
         "U": "0.21 V", "k": 2, "puntos": 5}
    o.update(kw)
    return _ej(o)


@pytest.mark.parametrize("texto", [
    "12.34 ± 0.21 V, k = 2", "(12.34 ± 0.21) V; k=2", "12,34 ± 0,21 V (k = 2)",
    "12.34 +- 0.21 V k=2", "12340 ± 210 mV, k = 2", "12.34 +/- 0.21 V, k=2.0",
])
def test_incertidumbre_formas(texto):
    p = _paso(_u(), texto)
    assert p.estado == CO.CORRECTO and p.puntos == 5, (texto, p.notas)


def test_incertidumbre_creditos_por_parte():
    assert _paso(_u(), "13 ± 0.21 V, k = 2").puntos == 3            # U y k: 3/5
    assert _paso(_u(), "12.34 ± 0.50 V, k = 2").puntos == 3          # valor y k
    assert _paso(_u(), "12.34 ± 0.21 V, k = 3").puntos == 4
    p = _paso(_u(), "12.34 ± 0.21 V")
    assert p.puntos == 4 and "falta el factor de cobertura k" in p.notas


@pytest.mark.parametrize("u_txt, valor_txt, bien", [
    ("0.21", "12.34", True), ("0.2", "12.3", False), ("0.5", "12.3", True),
    ("0.53", "12.34", False), ("1.2", "12.3", True), ("12", "1234", True),
    ("3", "12", True), ("0.0021", "1.2340", True), ("0.21", "12.3", False),
])
def test_presentacion_anexo_c(u_txt, valor_txt, bien):
    assert (T.presentacion(valor_txt, u_txt) == []) is bien


def test_presentacion_exigida_quita_la_parte_de_u():
    assert _paso(_u(), "12.340 ± 0.213 V, k = 2").puntos == 5
    assert _paso(_u(exige_presentacion=True), "12.340 ± 0.213 V, k = 2").puntos == 3


def test_incertidumbre_unidades():
    assert _paso(_u(), "12.34 ± 0.21 A, k=2").estado == CO.DIMENSION
    p = _paso(_u(), "12.34 ± 0.21, k=2")
    assert p.puntos == 5 and p.notas[0].startswith("sin unidad")


@pytest.mark.parametrize("texto", ["12.34 V", "12.34 ± -0.21 V", "12,3.4 ± 0.21 V", "± 0.2 V",
                                   "12 ± 0.2 XX, k=2"])
def test_incertidumbre_ilegible(texto):
    assert _paso(_u(), texto).estado == CO.ILEGIBLE


@pytest.mark.parametrize("roto", [
    {"U": "0 V"}, {"U": "0.2 A"}, {"k": "dos"}, {"k": 0}, {"unidad": "XX"},
    {"tol": "0.01"}, {"exige_presentacion": "si"}, {"esperado": "0 V"},
])
def test_carga_incertidumbre_rehusa(roto):
    with pytest.raises(EjercicioInvalido):
        carga(_u(**roto))


# ---------------------------------------------------------------------------
# valores-normalizados (§15.10)
# ---------------------------------------------------------------------------

E12 = (10, 12, 15, 18, 22, 27, 33, 39, 47, 56, 68, 82)
E24 = (10, 11, 12, 13, 15, 16, 18, 20, 22, 24, 27, 30, 33, 36, 39, 43,
       47, 51, 56, 62, 68, 75, 82, 91)


def test_una_especificacion_sin_solucion_en_la_serie_se_detecta_por_el_ejemplo():
    """Con E12 en las dos, R2/R1 salta de 8,2 a 10 (10^(11/12) a 10): no hay
    ganancia en [9,5; 10,5] y ningún ejemplo E12 la cumple. Lo cazó la carga al
    escribir esta prueba."""
    o = _no_inversor()
    o["objetivos"][0]["componentes"]["R2"]["serie"] = "E12"
    o["objetivos"][0]["ejemplo"] = "R1 = 1.5 kohm; R2 = 15 kohm"
    with pytest.raises(EjercicioInvalido, match="no cumple"):
        carga(o)
    razones = {F(b, a) * 10 ** d for a in E12 for b in E12 for d in (0, 1)}
    assert not any(F(85, 10) <= r <= F(95, 10) for r in razones)


def _no_inversor(**kw):
    o = {"id": "n", "tipo": "valores-normalizados", "puntos": 3,
         "componentes": {"R1": {"unidad": "ohm", "serie": "E12"},
                         "R2": {"unidad": "ohm", "serie": "E24"}},
         "condiciones": [{"formula": "G = 1 + R2/R1", "min": "9.5", "max": "10.5"}],
         "ejemplo": "R1 = 1 kohm; R2 = 9.1 kohm"}
    o.update(kw)
    return _ej(o)


def test_en_serie_contra_la_tabla_a_mano():
    for dec in range(-2, 7):
        for m in E12:
            v = D(m).scaleb(dec - 1)
            assert T.en_serie(v, "E12"), v
    for v in ("1.1", "4.6", "1000.1", "0", "-10", "12.5"):
        assert not T.en_serie(D(v), "E12"), v
    assert T.en_serie(D("9.1"), "E24") and not T.en_serie(D("9.1"), "E12")


def test_varias_soluciones_validas_exhaustivo():
    """Todas las parejas R1 ∈ E12 (décadas 10–820 Ω y 100 Ω–8,2 kΩ) y R2 ∈ E24
    (tres décadas): el veredicto coincide con G = 1 + R2/R1 calculada con
    `Fraction`. Enumeración exhaustiva de ese alcance finito (1728 casos)."""
    ej = carga(_no_inversor())
    vistos = {True: 0, False: 0}
    for m1 in E12:
        for a in (0, 1):
            for m2 in E24:
                for b in (0, 1, 2):
                    r1, r2 = F(m1) * 10 ** a, F(m2) * 10 ** (a + b)
                    cumple = F(95, 10) <= 1 + r2 / r1 <= F(105, 10)
                    txt = f"R1 = {r1} ohm; R2 = {r2} ohm"
                    p = corrige(ej, {"n": txt}).por_paso[0]
                    assert (p.estado == CO.CORRECTO) is cumple, (txt, p.notas)
                    vistos[cumple] += 1
    assert vistos[True] >= 10 and vistos[False] > 1000


def test_fuera_de_serie_y_condicion_incumplida():
    p = _paso(_no_inversor(), "R1 = 1k; R2 = 9.5k")
    assert p.estado == CO.INCORRECTO and "serie E24" in p.notas[0]
    p = _paso(_no_inversor(), "R1 = 1k; R2 = 12k")
    assert p.estado == CO.INCORRECTO and "no cumple" in p.notas[0]


@pytest.mark.parametrize("texto, estado", [
    ("R1 = 1k", CO.ILEGIBLE), ("R1 = 1k; R2 = 9.1k; R3 = 1k", CO.ILEGIBLE),
    ("R1 = 1k; R1 = 9.1k", CO.ILEGIBLE), ("R1 1k; R2 = 9.1k", CO.ILEGIBLE),
    ("R1 = 1 V; R2 = 9.1k", CO.DIMENSION), ("R1: 1 kΩ\nR2: 9,1 kΩ", CO.CORRECTO),
    ("R1 = 1; R2 = 9.1", CO.CORRECTO),
])
def test_normalizados_lectura(texto, estado):
    assert _paso(_no_inversor(), texto).estado == estado


def test_condicion_con_datos_y_solo_minimo():
    ej = _ej({"id": "n", "tipo": "valores-normalizados",
              "componentes": {"R": {"unidad": "ohm", "serie": "E24"}},
              "condiciones": [{"formula": "P = V**2/R", "max": "0.25 W"}],
              "ejemplo": "R = 470 ohm"}, datos={"V": "10 V"})
    assert _paso(ej, "R = 430 ohm").estado == CO.CORRECTO        # 0,233 W
    assert _paso(ej, "R = 390 ohm").estado == CO.INCORRECTO      # 0,256 W


@pytest.mark.parametrize("roto", [
    {"ejemplo": "R1 = 1 kohm; R2 = 8.2 kohm"},       # el ejemplo no cumple
    {"ejemplo": "R1 = 1 kohm; R2 = 9.2 kohm"},       # ni está en la serie
    {"ejemplo": None}, {"componentes": {}},
    {"componentes": {"R1": {"unidad": "ohm", "serie": "E7"}}},
    {"componentes": {"R1": {"unidad": "XX"}}},
    {"condiciones": []}, {"condiciones": [{"formula": "G = R2/R1"}]},
    {"condiciones": [{"formula": "G = R3/R1", "min": "1"}]},
    {"condiciones": [{"formula": "G = 1 + R2/R1", "min": "11", "max": "10"}]},
])
def test_carga_normalizados_rehusa(roto):
    o = _no_inversor(**roto)
    if o["objetivos"][0].get("ejemplo") is None:
        del o["objetivos"][0]["ejemplo"]
    with pytest.raises(EjercicioInvalido):
        carga(o)


# ---------------------------------------------------------------------------
# region-de-trabajo
# ---------------------------------------------------------------------------

def _region():
    return _ej({"id": "r", "tipo": "region-de-trabajo", "puntos": 4, "dispositivos": {
        "Q1": {"clase": "bjt", "estado": "activa"},
        "M1": {"clase": "mos", "estado": "ohmica"},
        "D1": {"clase": "diodo", "estado": "off"},
        "DZ": {"clase": "zener", "estado": "ruptura"}}})


@pytest.mark.parametrize("texto", [
    "Q1: activa; M1: óhmica; D1: off; DZ: ruptura",
    "Q1 = Activa directa\nM1 = triodo\nD1 = no conduce\nDZ = zona Zener",
    "Q1: ZAD; M1: lineal; D1: corte; DZ: avalancha",
])
def test_region_sinonimos(texto):
    p = _paso(_region(), texto)
    assert p.estado == CO.CORRECTO and p.puntos == 4, p.notas


def test_region_credito_por_dispositivo():
    p = _paso(_region(), "Q1: saturación; M1: óhmica; D1: on; DZ: ruptura")
    assert p.estado == "parcial" and p.puntos == 2
    p = _paso(_region(), "Q1: activa")
    assert p.puntos == 1 and sum("sin respuesta" in n for n in p.notas) == 3


def test_region_mos_activa_se_anota():
    ej = _ej({"id": "r", "tipo": "region-de-trabajo",
              "dispositivos": {"M1": {"clase": "mos", "estado": "saturacion"}}})
    p = _paso(ej, "M1: activa")
    assert p.estado == CO.CORRECTO and "saturación" in p.notas[0]


def test_region_palabra_desconocida_y_ajeno():
    p = _paso(_region(), "Q1: encendido; M1: óhmica; D1: off; DZ: ruptura; Q9: corte")
    assert p.puntos == 3
    assert any("no se entiende" in n for n in p.notas)
    assert any("Q9 no es un dispositivo" in n for n in p.notas)


def test_region_repetido_ilegible():
    assert _paso(_region(), "Q1: activa; Q1: corte").estado == CO.ILEGIBLE


@pytest.mark.parametrize("disp", [
    {"Q1": {"clase": "bjt", "estado": "ZAD"}}, {"Q1": {"clase": "igbt", "estado": "on"}},
    {"Q1": {"clase": "bjt"}}, {},
])
def test_carga_region_rehusa(disp):
    with pytest.raises(EjercicioInvalido):
        carga(_ej({"id": "r", "tipo": "region-de-trabajo", "dispositivos": disp}))


# ---------------------------------------------------------------------------
# Integración con el ejercicio
# ---------------------------------------------------------------------------

def test_ejercicio_mixto_y_modos():
    ej = carga(_ej(
        {"id": "a", "magnitud": "Vo", "unidad": "V", "formula": "Vo = Vi*10", "pista": "G = 10"},
        {"id": "h", "tipo": "expresion", "variables": ["s"], "esperado": "1/(1+s)",
         "pista": "un polo"},
        datos={"Vi": "1 V"}))
    r = {"a": "10 V", "h": "1/(1-s)"}
    est, exa = corrige(ej, r), corrige(ej, r, modo="examen")
    assert est.puntos == exa.puntos == 1 and est.veredicto == "parcial"
    assert est.pistas == ("h: un polo",) and exa.pistas == ()


def test_error_tipico_de_un_objetivo_no_numerico_se_rehusa():
    o = _rc()
    o["errores_tipicos"] = [{"id": "x", "objetivo": "h", "valor": "1", "mensaje": "m"}]
    with pytest.raises(EjercicioInvalido):
        carga(o)


def test_sin_eval_ni_azar_en_tipos():
    src = inspect.getsource(T)
    for prohibido in ("eval(", "exec(", "subprocess", "__import__", "random.", "time.time",
                      "datetime.now", "open(", "os.environ"):
        assert prohibido not in src


# ---------------------------------------------------------------------------
# Casos añadidos tras las mutaciones
# ---------------------------------------------------------------------------

def test_coincidir_en_un_solo_punto_no_basta():
    """dada = esperada + (s − s0), con s0 el primer punto sembrado: es igual
    exactamente ahí y distinta en todos los demás."""
    ej = carga(_ej({"id": "h", "tipo": "expresion", "variables": ["s"], "esperado": "1/(1+s)"}))
    s0 = next(T._puntos_sembrados("CI13-T/h", ("s",)))["s"]
    q = F(s0)
    dada = f"1/(1+s) + (s - {q.numerator}/{q.denominator})"
    p = corrige(ej, {"h": dada}).por_paso[0]
    assert p.estado == CO.INCORRECTO


def test_no_decidible_dice_cuantos_puntos_valieron():
    p = corrige(carga(_rc()), {"h": "sqrt(-s*R*C)"}).por_paso[0]
    assert p.notas[0].startswith(f"solo 0 puntos evaluables de {T._INTENTOS}")


def test_condicion_en_el_borde_exacto():
    def ej(cond):
        return _ej({"id": "n", "tipo": "valores-normalizados",
                    "componentes": {"R": {"unidad": "ohm", "serie": "E24"}},
                    "condiciones": [dict(formula="G = R/R0", **cond)], "ejemplo": "R = 2.2 kohm"},
                   datos={"R0": "1 kohm"})
    assert _paso(ej({"min": "2.2"}), "R = 2.2 kohm").estado == CO.CORRECTO
    assert _paso(ej({"max": "2.2"}), "R = 2.2 kohm").estado == CO.CORRECTO
    assert _paso(ej({"min": "2.2"}), "R = 2 kohm").estado == CO.INCORRECTO
    assert _paso(ej({"max": "2.2"}), "R = 2.4 kohm").estado == CO.INCORRECTO


def test_componente_repetido_se_dice():
    p = _paso(_no_inversor(), "R1 = 1k; R1 = 9.1k; R2 = 9.1k")
    assert p.estado == CO.ILEGIBLE and "dos veces" in p.notas[0]
