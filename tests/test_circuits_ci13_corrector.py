# SPDX-License-Identifier: MIT
"""CI-13, primer trozo: corrector numérico de circuitos (§15.4.1, §15.4.5, §5.6, §10.24).

Oráculos: los valores esperados se calculan aquí con `Fraction` (no con el
evaluador de `equations`, que es el que usa el corrector), y los casos
generados llevan semilla fija.
"""

from __future__ import annotations

import inspect
import random
from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.circuits.exercises import (
    EjercicioInvalido, carga, corrige,
)
from academic_core.domain.circuits.exercises import corrector as CO
from academic_core.domain.circuits.exercises import ejercicio as EJ
from academic_core.domain.circuits.exercises import mistakes as M
from academic_core.domain.circuits.exercises import respuesta as RE
from academic_core.domain.circuits.exercises import tolerancias as TO
from academic_core.domain.circuits.exercises.respuesta import RespuestaIlegible, lee
from academic_core.domain.circuits.exercises.tolerancias import (
    ToleranciaInvalida, lee_tolerancia,
)
from academic_core.domain.circuits.units import CURRENT, RESISTANCE, VOLTAGE

D = Decimal
F = Fraction


def _base(r) -> Fraction:
    return F(r.a_base())


# ---------------------------------------------------------------------------
# Lector de respuestas
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("texto, valor, dim", [
    ("3.2 mA", F(32, 10000), CURRENT),
    ("3,2 mA", F(32, 10000), CURRENT),
    ("3.2e-3 A", F(32, 10000), CURRENT),
    ("3.2E-3A", F(32, 10000), CURRENT),
    ("3.2×10^-3 A", F(32, 10000), CURRENT),
    ("3.2·10^(-3) A", F(32, 10000), CURRENT),
    ("3.2*10^-3 A", F(32, 10000), CURRENT),
    ("3.2x10^-3 A", F(32, 10000), CURRENT),
    ("3.2×10⁻³ A", F(32, 10000), CURRENT),
    ("−3.2 mA", F(-32, 10000), CURRENT),
    ("10 kΩ", F(10000), RESISTANCE),
    ("4.7 kohm", F(4700), RESISTANCE),
    ("4k7 Ω", F(4700), RESISTANCE),
    ("4R7", F(47, 10), RESISTANCE),
    ("1M5 ohm", F(1500000), RESISTANCE),
    ("2u2 V", F(22, 10 ** 7), VOLTAGE),
    ("12 V", F(12), VOLTAGE),
])
def test_lee_formas_escritas(texto, valor, dim):
    r = lee(texto)
    assert _base(r) == valor
    assert r.unidad is not None and r.unidad.dimension == dim


@pytest.mark.parametrize("texto, valor", [("2k", F(2000)), ("4k7", F(4700)),
                                          ("10 µ", F(1, 100000)), ("3 M", F(3000000))])
def test_prefijo_sin_unidad_queda_en_base(texto, valor):
    r = lee(texto)
    assert r.unidad is None and r.prefijo and F(r.valor) == valor


def test_m_sola_es_el_metro_y_no_mili():
    r = lee("2 m")
    assert r.unidad is not None and r.unidad.base == "m" and not r.prefijo


@pytest.mark.parametrize("texto", [
    "", "   ", "abc", "5 XX", "1,2.3", "1,2,3", "1.2.3", "4k7 kΩ", "4R7 V", "4k7 dB",
    "inf V", "NaN", "1 000", "__import__('os')", "1; import os", "5" * 80,
    "3.2 × 10", "--3 V",
])
def test_lo_ambiguo_o_ilegible_se_rehusa(texto):
    with pytest.raises(RespuestaIlegible):
        lee(texto)


@pytest.mark.parametrize("texto", ["1,234.5 V", "1.234,5 V", "1,2,3 V"])
def test_coma_y_punto_juntos_se_dicen_ambiguos(texto):
    with pytest.raises(RespuestaIlegible, match="ambiguo"):
        lee(texto)


def test_lee_no_acepta_lo_que_no_es_texto():
    with pytest.raises(RespuestaIlegible):
        lee(3.2)


@pytest.mark.parametrize("texto, especial, valor", [
    ("20 dB", "dB", 20), ("-3 dB", "dB", -3), ("-45°", "deg", -45), ("90 deg", "deg", 90),
    ("30 º", "deg", 30), ("0.5 rad", "rad", F(1, 2)),
])
def test_unidades_especiales(texto, especial, valor):
    r = lee(texto)
    assert r.especial == especial and F(r.valor) == valor


@pytest.mark.parametrize("mantisa, n", [
    ("1200", 2), ("1200.", 4), ("0.00120", 3), ("2", 1), ("2.00", 3), ("0", 1),
    ("0.0", 1), ("-4.70", 3), ("100.0", 4), ("007", 1),
])
def test_cuenta_cifras(mantisa, n):
    assert RE.cuenta_cifras(mantisa) == n


def test_prefijos_metamorficos_con_semilla():
    """Mismo valor escrito con cualquier prefijo → mismo valor en base."""
    rng = random.Random(1301)
    prefijos = {"p": -12, "n": -9, "u": -6, "µ": -6, "m": -3, "": 0, "k": 3, "M": 6}
    for _ in range(500):
        mant = F(rng.randint(-99999, 99999), 10 ** rng.randint(0, 4))
        for p, e in prefijos.items():
            escrito = D(mant.numerator) / D(mant.denominator)
            texto = f"{escrito} {p}V"
            assert _base(lee(texto)) == mant * F(10) ** e, texto


def test_coma_y_punto_dan_lo_mismo_con_semilla():
    rng = random.Random(1302)
    for _ in range(300):
        txt = f"{rng.randint(0, 9999)}.{rng.randint(0, 999):03d}"
        assert lee(txt + " mA").a_base() == lee(txt.replace(".", ",") + " mA").a_base()


# ---------------------------------------------------------------------------
# Tolerancias
# ---------------------------------------------------------------------------

def test_tolerancias_por_defecto_del_spec():
    assert lee_tolerancia("", "dc").relativa == D("0.01")
    assert lee_tolerancia("", "modelo").relativa == D("0.05")
    assert lee_tolerancia("", "grafica").relativa == D("0.05")
    assert lee_tolerancia("", "quiebro").relativa == D("0.10")
    assert lee_tolerancia("", "incertidumbre").relativa == D("0.05")
    assert lee_tolerancia("", "serie-e").relativa == 0
    assert lee_tolerancia("", "db").absoluta == D("0.5")
    assert lee_tolerancia("", "fase").absoluta == 2


@pytest.mark.parametrize("texto, tipo", [
    ("0.01", "dc"), ("-1%", "dc"), ("100%", "dc"), ("abc%", "dc"), ("0.5 V", "db"),
    ("2 V", "fase"), ("2°", "dc"), ("1 dB", "dc"), ("-1 mV", "dc"), ("1%", "nada"),
])
def test_tolerancias_ilegibles_o_ambiguas(texto, tipo):
    with pytest.raises(ToleranciaInvalida):
        lee_tolerancia(texto, tipo)


def test_tolerancia_en_el_borde_exacto():
    t = lee_tolerancia("1%", "dc")
    assert t.acepta(D("101"), D("100")) and t.acepta(D("99"), D("100"))
    assert not t.acepta(D("101.0000001"), D("100"))
    a = lee_tolerancia("10 mV", "dc")
    assert a.acepta(D("1.01"), D("1")) and not a.acepta(D("1.0100001"), D("1"))


def test_fase_ciclica():
    t = lee_tolerancia("", "fase")
    assert t.acepta(D(359), D(1), ciclica=True)
    assert t.acepta(D(-180), D(180), ciclica=True)
    assert t.acepta(D(-45), D(315), ciclica=True)
    assert not t.acepta(D(359), D(1))
    assert not t.acepta(D(10), D(370 + 5), ciclica=True)


# ---------------------------------------------------------------------------
# Ejercicio de referencia: Thévenin con potencia máxima (FE-CCE-2, 30/40/30 %)
# ---------------------------------------------------------------------------

def _thevenin(**extra) -> dict:
    ej = {
        "format": "circuits-exercise/1", "id": "CI-CCE-T-0001", "tipo": "CI-CCE-02",
        "enunciado": "Divisor Vs, R1, R2: equivalente de Thévenin y potencia máxima",
        "datos": {"Vs": "12 V", "R1": "6 kohm", "R2": "3 kohm"},
        "objetivos": [
            {"id": "a", "magnitud": "Rth", "unidad": "kohm", "puntos": 3,
             "formula": "Rth = R1*R2/(R1+R2)", "esperado": "2 kohm"},
            {"id": "b", "magnitud": "Vth", "unidad": "V", "puntos": 4,
             "formula": "Vth = Vs*R2/(R1+R2)"},
            {"id": "c", "magnitud": "Pmax", "unidad": "mW", "puntos": 3,
             "formula": "Pmax = Vth**2/(4*Rth)", "pista": "P = Vth²/(4·Rth)"},
        ],
        "errores_tipicos": [
            {"id": "rth-serie", "objetivo": "a", "formula": "X = R1+R2",
             "mensaje": "has sumado R1 y R2 en serie: con la fuente anulada están en paralelo"},
        ],
    }
    ej.update(extra)
    return ej


def _ref_thevenin():
    vs, r1, r2 = F(12), F(6000), F(3000)
    rth = r1 * r2 / (r1 + r2)
    vth = vs * r2 / (r1 + r2)
    return rth, vth, vth ** 2 / (4 * rth)


def test_la_referencia_coincide_con_el_oraculo():
    ej = carga(_thevenin())
    rth, vth, p = _ref_thevenin()
    assert [F(o.referencia) for o in ej.objetivos] == [rth, vth, p]
    assert ej.puntos == 10


def test_todo_bien_da_correcto_y_todos_los_puntos():
    c = corrige(carga(_thevenin()), {"a": "2 kΩ", "b": "4 V", "c": "2 mW"})
    assert c.veredicto == "correcto" and c.puntos == 10 and c.total == 10
    assert all(p.estado == CO.CORRECTO for p in c.por_paso)
    assert not c.arrastre and not c.errores_tipicos


def test_credito_parcial_por_pasos():
    c = corrige(carga(_thevenin()), {"a": "2 kΩ", "b": "5 V"})
    assert c.veredicto == "parcial" and c.puntos == 3
    assert [p.estado for p in c.por_paso] == [CO.CORRECTO, CO.INCORRECTO, CO.SIN_RESPUESTA]


def test_nada_bien_da_incorrecto():
    c = corrige(carga(_thevenin()), {"a": "7 kΩ", "b": "1 V", "c": "1 W"})
    assert c.veredicto == "incorrecto" and c.puntos == 0


# --- unidades --------------------------------------------------------------

def test_otra_unidad_de_la_misma_dimension_se_convierte_y_se_anota():
    c = corrige(carga(_thevenin()), {"a": "2000 Ω", "b": "4000 mV", "c": "0.002 W"})
    assert c.puntos == 10
    assert any("unidad convertida" in n for n in c.por_paso[0].notas)
    assert any("unidad convertida" in n for n in c.por_paso[1].notas)


def test_otra_dimension_se_rechaza_con_el_mensaje_del_spec():
    c = corrige(carga(_thevenin()), {"b": "4 A"})
    p = c.por_paso[1]
    assert p.estado == CO.DIMENSION and p.puntos == 0
    assert p.notas == ("has dado una corriente; se pedía una tensión",)


def test_sin_unidad_se_supone_la_pedida():
    c = corrige(carga(_thevenin()), {"a": "2", "b": "4", "c": "2"})
    assert c.puntos == 10
    assert c.por_paso[0].notas == ("sin unidad; se supone kΩ",)


def test_prefijo_sin_unidad_no_se_multiplica_dos_veces():
    """Defecto propio cazado al escribirlo: «4k7» sin unidad en un objetivo en kΩ
    se leía 4,7 MΩ."""
    c = corrige(carga(_thevenin()), {"a": "2k"})
    assert c.por_paso[0].estado == CO.CORRECTO
    assert "se supone Ω" in c.por_paso[0].notas[0]


def test_sin_unidad_en_ma_se_detecta_como_error_de_unidad():
    """El alumno escribe 2 (pensando en mW) en un objetivo en W."""
    ej = _thevenin()
    ej["objetivos"][2]["unidad"] = "W"
    c = corrige(carga(ej), {"c": "2"})
    assert c.por_paso[2].estado == CO.INCORRECTO
    assert c.por_paso[2].errores == ("unidad-mil",)


def test_metamorfico_misma_respuesta_en_cualquier_prefijo():
    ej = carga(_thevenin())
    rng = random.Random(1303)
    for _ in range(100):
        v = F(4) * (1 + F(rng.randint(-200, 200), 10000))
        base = corrige(ej, {"b": f"{D(v.numerator) / D(v.denominator)} V"})
        mili = corrige(ej, {"b": f"{D(v.numerator) * 1000 / D(v.denominator)} mV"})
        assert base.por_paso[1].estado == mili.por_paso[1].estado
        assert base.puntos == mili.puntos


# --- tolerancia en el borde, con semilla ------------------------------------

def test_borde_de_la_tolerancia_con_semilla():
    ej = carga(_thevenin())
    _, vth, _ = _ref_thevenin()
    assert corrige(ej, {"b": "4.04 V"}).por_paso[1].estado == CO.CORRECTO
    assert corrige(ej, {"b": "3.96 V"}).por_paso[1].estado == CO.CORRECTO
    assert corrige(ej, {"b": "4.0401 V"}).por_paso[1].estado == CO.INCORRECTO
    rng = random.Random(1304)
    for _ in range(300):
        rel = F(rng.randint(-300, 300), 10000)
        v = vth * (1 + rel)
        txt = f"{D(v.numerator) / D(v.denominator)} V"
        esperado = CO.CORRECTO if abs(rel) <= F(1, 100) else CO.INCORRECTO
        estado = corrige(ej, {"b": txt}).por_paso[1].estado
        assert estado == esperado or (estado == CO.INCORRECTO and esperado == CO.INCORRECTO), txt


# --- arrastre --------------------------------------------------------------

def test_arrastre_con_el_valor_del_alumno():
    ej = carga(_thevenin(arrastre=True))
    # Rth mal (9 kΩ, el de serie); Pmax calculada bien con su Rth.
    rth_alu = F(9000)
    _, vth, _ = _ref_thevenin()
    p_alu = vth ** 2 / (4 * rth_alu)
    txt = f"{D(p_alu.numerator) * 1000 / D(p_alu.denominator):.4f} mW"
    c = corrige(ej, {"a": "9 kΩ", "b": "4 V", "c": txt})
    pa, pb, pc = c.por_paso
    assert pa.estado == CO.INCORRECTO and pa.errores == ("rth-serie",)
    assert pb.estado == CO.CORRECTO
    assert pc.estado == CO.ARRASTRADO and pc.puntos == 3
    assert c.arrastre and c.veredicto == "parcial" and c.puntos == 7
    assert "valor arrastrado de Rth" in pc.notas[0]


def test_arrastre_apagado_no_da_puntos():
    c = corrige(carga(_thevenin()), {"a": "9 kΩ", "b": "4 V", "c": "0.4444 mW"})
    assert c.por_paso[2].estado == CO.INCORRECTO and c.puntos == 4 and not c.arrastre


def test_arrastre_por_objetivo_manda_sobre_el_del_ejercicio():
    ej = _thevenin(arrastre=True)
    ej["objetivos"][2]["arrastre"] = False
    c = corrige(carga(ej), {"a": "9 kΩ", "b": "4 V", "c": "0.4444 mW"})
    assert c.por_paso[2].estado == CO.INCORRECTO


def test_credito_de_arrastre_parcial():
    c = corrige(carga(_thevenin(arrastre=True, credito_arrastre="0.5")),
                {"a": "9 kΩ", "b": "4 V", "c": "0.4444 mW"})
    assert c.por_paso[2].puntos == D("1.5")


def test_arrastre_no_premia_un_error_propio_si_lo_anterior_estaba_bien():
    c = corrige(carga(_thevenin(arrastre=True)), {"a": "2 kΩ", "b": "4 V", "c": "3 mW"})
    assert c.por_paso[2].estado == CO.INCORRECTO and not c.arrastre


def test_arrastre_no_suma_tolerancias_si_lo_anterior_se_dio_por_bueno():
    """Rth = 2,02 kΩ (dentro del 1 %) cuenta como bien: Pmax se corrige contra la
    referencia, no contra «su» valor (si no, las tolerancias se sumarían)."""
    p = F(16) / (4 * F(2020)) * F(995, 1000)      # 0,5 % por debajo de «su» valor
    txt = f"{D(p.numerator) * 1000 / D(p.denominator):.6f} mW"
    c = corrige(carga(_thevenin(arrastre=True)), {"a": "2.02 kΩ", "b": "4 V", "c": txt})
    assert c.por_paso[0].estado == CO.CORRECTO
    assert c.por_paso[2].estado == CO.INCORRECTO and not c.arrastre


def test_signo_admitido_se_arrastra_y_el_veredicto_va_por_puntos():
    ej = {"format": "circuits-exercise/1", "id": "A2", "arrastre": True,
          "datos": {"RC": "10 kohm", "RE": "1 kohm", "vi": "10 mV"},
          "objetivos": [
              {"id": "a", "magnitud": "Av", "unidad": "1", "tipo_magnitud": "modelo",
               "formula": "Av = -RC/RE", "signo_libre": True},
              {"id": "b", "magnitud": "vo", "unidad": "mV", "formula": "vo = Av*vi"}]}
    c = corrige(carga(ej), {"a": "10", "b": "100 mV"})
    assert [p.estado for p in c.por_paso] == [CO.CORRECTO, CO.ARRASTRADO]
    assert c.puntos == c.total and c.veredicto == "correcto"


def test_arrastre_encadenado_y_en_otra_unidad():
    """Vth mal en mV; Pmax con ese Vth y la Rth bien."""
    ej = carga(_thevenin(arrastre=True))
    vth_alu = F(5)
    p = vth_alu ** 2 / (4 * F(2000))
    c = corrige(ej, {"a": "2000 Ω", "b": "5000 mV",
                     "c": f"{D(p.numerator) * 1000 / D(p.denominator)} mW"})
    assert c.por_paso[2].estado == CO.ARRASTRADO


def test_arrastre_con_semilla_contra_el_oraculo():
    ej = carga(_thevenin(arrastre=True))
    rng = random.Random(1305)
    _, vth, _ = _ref_thevenin()
    for _ in range(200):
        rth_alu = F(rng.randint(500, 20000))
        if abs(rth_alu - 2000) <= 20:
            continue
        p = vth ** 2 / (4 * rth_alu)
        txt = f"{D(p.numerator) / D(p.denominator):.6E} W"
        c = corrige(ej, {"a": f"{rth_alu} ohm", "b": "4 V", "c": txt})
        assert c.por_paso[2].estado == CO.ARRASTRADO, (rth_alu, txt)


def test_dato_de_respaldo_del_enunciado():
    """§5.6.1: «si no habéis encontrado Vth, usad 5 V»."""
    ej = _thevenin()
    ej["objetivos"][2]["respaldo"] = {"Vth": "5 V"}
    p = F(25) / (4 * F(2000))
    c = corrige(carga(ej), {"c": f"{D(p.numerator) * 1000 / D(p.denominator)} mW"})
    assert c.por_paso[2].estado == CO.RESPALDO and c.por_paso[2].puntos == 3


# --- errores típicos -------------------------------------------------------

@pytest.mark.parametrize("error", [e for e in M.CATALOGO if "dc" in e.tipos])
def test_cada_error_generico_se_detecta(error):
    ej = carga(_thevenin())
    _, vth, _ = _ref_thevenin()
    oraculo = {"neg": -vth, "por2": 2 * vth, "entre2": vth / 2, "por1000": vth * 1000,
               "entre1000": vth / 1000}
    if error.transformacion in oraculo:
        v = oraculo[error.transformacion]
        txt = f"{D(v.numerator) / D(v.denominator)} V"
    else:  # irracionales: 2π y √2 con 10 cifras
        txt = f"{M.aplica(error, D(4)):.10f} V"
    c = corrige(ej, {"b": txt})
    p = c.por_paso[1]
    assert p.estado == CO.INCORRECTO and p.puntos == 0
    assert p.errores == (error.id,)
    assert c.errores_tipicos == (f"b: {error.mensaje}",)


def test_un_error_que_no_se_distingue_no_se_informa():
    """Con 30 %, «eficaz por pico» (×0,707) cae dentro de la tolerancia del valor
    correcto: no se distingue y no se dice, aunque 2,4 V coincida con él. «La
    mitad» (2 V ± 30 %) sí se distingue."""
    ej = _thevenin()
    ej["objetivos"][1]["tol"] = "30%"
    ej["errores_tipicos"].append({"id": "casi", "objetivo": "b", "valor": "3.2 V",
                                  "mensaje": "indistinguible"})
    p = corrige(carga(ej), {"b": "2.4 V"}).por_paso[1]
    assert p.estado == CO.INCORRECTO
    assert p.errores == ("mitad",)


def test_varios_errores_a_la_vez_se_dicen_ambiguos():
    ej = _thevenin()
    ej["errores_tipicos"].append({"id": "doble", "objetivo": "b", "valor": "8 V",
                                  "mensaje": "otra causa del doble"})
    p = corrige(carga(ej), {"b": "8 V"}).por_paso[1]
    assert set(p.errores) == {"factor-2", "doble"}
    assert any("varios errores" in n for n in p.notas)


def test_catalogo_bien_formado():
    M.comprueba_catalogo()
    for e in M.CATALOGO:
        assert set(e.tipos) <= set(TO.POR_DEFECTO)


# --- dB, fase, signo, cifras, erratum -------------------------------------

def _ganancia(**obj) -> dict:
    o = {"id": "g", "magnitud": "G", "tipo_magnitud": "db", "formula": "G = 20*log10(Av)"}
    o.update(obj)
    return {"format": "circuits-exercise/1", "id": "G1", "datos": {"Av": "100"},
            "objetivos": [o]}


def test_db():
    ej = carga(_ganancia())
    assert ej.objetivos[0].referencia == 40
    assert corrige(ej, {"g": "40 dB"}).puntos == 1
    assert corrige(ej, {"g": "40.4 dB"}).puntos == 1
    assert corrige(ej, {"g": "40.6 dB"}).puntos == 0
    p = corrige(ej, {"g": "20 dB"}).por_paso[0]
    assert p.errores == ("db-10-por-20",)
    p = corrige(ej, {"g": "40"}).por_paso[0]
    assert p.estado == CO.CORRECTO and p.notas == ("sin unidad; se supone dB",)
    assert corrige(ej, {"g": "40 V"}).por_paso[0].estado == CO.DIMENSION


def _fase() -> dict:
    return {"format": "circuits-exercise/1", "id": "F1", "datos": {},
            "objetivos": [{"id": "p", "magnitud": "phi", "tipo_magnitud": "fase",
                           "unidad": "°", "esperado": "-45°"}]}


def test_fase():
    ej = carga(_fase())
    assert corrige(ej, {"p": "-45°"}).puntos == 1
    assert corrige(ej, {"p": "315°"}).puntos == 1
    assert corrige(ej, {"p": "-0.7854 rad"}).puntos == 1
    assert corrige(ej, {"p": "45°"}).por_paso[0].errores == ("fase-signo",)
    p = corrige(ej, {"p": "-0.7854"}).por_paso[0]
    assert p.estado == CO.INCORRECTO and p.errores == ("fase-radianes",)
    assert corrige(ej, {"p": "-45 V"}).por_paso[0].estado == CO.DIMENSION


def test_signo_libre():
    ej = {"format": "circuits-exercise/1", "id": "A1", "datos": {"RC": "10 kohm", "RE": "1 kohm"},
          "objetivos": [{"id": "a", "magnitud": "Av", "unidad": "1", "tipo_magnitud": "modelo",
                         "formula": "Av = -RC/RE"}]}
    assert corrige(carga(ej), {"a": "10"}).puntos == 0
    ej["objetivos"][0]["signo_libre"] = True
    p = corrige(carga(ej), {"a": "10"}).por_paso[0]
    assert p.estado == CO.CORRECTO and "signo contrario" in p.notas[0]


def test_cifras_significativas():
    ej = _thevenin()
    ej["objetivos"][2]["cifras"] = 3
    ej = carga(ej)
    assert corrige(ej, {"c": "2 mW"}).por_paso[2].estado == CO.CIFRAS
    assert corrige(ej, {"c": "2.0 mW"}).por_paso[2].estado == CO.CIFRAS
    assert corrige(ej, {"c": "2.00 mW"}).por_paso[2].estado == CO.CORRECTO
    assert corrige(ej, {"c": "2.000 mW"}).por_paso[2].estado == CO.CORRECTO


def test_erratum_de_la_solucion_oficial():
    ej = _thevenin()
    del ej["objetivos"][0]["esperado"]
    ej["objetivos"][0]["erratum"] = {"oficial": "9 kohm", "correcto": "2 kohm",
                                     "causa": "la solución suma R1 y R2 en serie"}
    ej = carga(ej)
    p = corrige(ej, {"a": "9 kΩ"}).por_paso[0]
    assert p.puntos == 0 and any("errata" in n for n in p.notas)
    assert corrige(ej, {"a": "2 kΩ"}).por_paso[0].puntos == 3


# --- modos, salida, digest ---------------------------------------------------

def test_modo_examen_sin_pistas_y_misma_nota():
    ej = carga(_thevenin(arrastre=True))
    r = {"a": "9 kΩ", "b": "4 V", "c": "1 mW"}
    est, exa = corrige(ej, r), corrige(ej, r, modo="examen")
    assert est.pistas and not exa.pistas
    assert est.puntos == exa.puntos and [p.estado for p in est.por_paso] == \
        [p.estado for p in exa.por_paso]
    assert est.digest != exa.digest


def test_salida_del_spec():
    d = corrige(carga(_thevenin()), {"a": "2 kΩ"}).a_dict()
    assert set(d) == {"veredicto", "puntos", "por_paso", "errores_tipicos", "pistas",
                      "arrastre", "digest", "pendiente_revision"}
    assert d["puntos"] == "3 / 10"
    assert set(d["por_paso"][0]) >= {"id", "esperado", "dado", "ok", "nota"}
    assert d["digest"].startswith("sha256:")


def test_digest_determinista():
    ej = carga(_thevenin())
    a = corrige(ej, {"a": "2 kΩ", "b": "4 V"})
    b = corrige(carga(_thevenin()), {"b": "4 V", "a": "2 kΩ"})
    c = corrige(ej, {"a": "2 kΩ", "b": "4.0 V"})
    assert a.digest == b.digest != c.digest


@pytest.mark.parametrize("respuestas", [{"z": "1"}, {"a": 2}, ["a"]])
def test_respuestas_invalidas(respuestas):
    with pytest.raises(CO.RespuestasInvalidas):
        corrige(carga(_thevenin()), respuestas)


def test_modo_desconocido():
    with pytest.raises(CO.RespuestasInvalidas):
        corrige(carga(_thevenin()), {}, modo="trampa")


def test_ilegible_no_puntua_y_lo_dice():
    p = corrige(carga(_thevenin()), {"a": "dos kilos"}).por_paso[0]
    assert p.estado == CO.ILEGIBLE and p.puntos == 0 and p.notas


# ---------------------------------------------------------------------------
# Carga del ejercicio: se rehúsa lo que no se puede corregir con garantías
# ---------------------------------------------------------------------------

def _rompe(f):
    ej = _thevenin()
    f(ej)
    with pytest.raises(EjercicioInvalido):
        carga(ej)


@pytest.mark.parametrize("rotura", [
    lambda e: e.update(format="circuits-exercise/2"),
    lambda e: e.update(campo_raro=1),
    lambda e: e.update(objetivos=[]),
    lambda e: e.update(arrastre="si"),
    lambda e: e.update(credito_arrastre="2"),
    lambda e: e.update(credito_arrastre="mucho"),
    lambda e: e["objetivos"][0].update(magnitud_mal=1),
    lambda e: e["objetivos"][0].update(tipo="expresion"),
    lambda e: e["objetivos"][0].update(esperado="3 kohm"),         # dos caminos discrepan
    lambda e: e["objetivos"][0].update(unidad="V"),                # dimensión de la fórmula
    lambda e: e["objetivos"][1].update(unidad="A"),                # ídem, sin esperado
    lambda e: e["objetivos"][0].update(formula="Rth = Vth/R1"),    # objetivo posterior
    lambda e: e["objetivos"][0].update(formula="Otro = R1"),
    lambda e: e["objetivos"][0].update(tol="0.01"),
    lambda e: e["objetivos"][0].update(tol="1 V"),
    lambda e: e["objetivos"][0].update(puntos=0),
    lambda e: e["objetivos"][0].update(cifras=0),
    lambda e: e["objetivos"][0].update(magnitud="R1"),
    lambda e: e["objetivos"][1].update(id="a"),
    lambda e: e["objetivos"][1].update(respaldo={"R1": "1 kohm"}),
    lambda e: e["objetivos"][2].update(respaldo={"Vth": "5 A"}),
    lambda e: e["objetivos"][2].update(respaldo={"Pmax": "5 W"}),
    lambda e: e["objetivos"][0].update(erratum={"oficial": "2 kohm", "correcto": "2 kohm",
                                                "causa": "x"}),
    lambda e: e["objetivos"][0].update(erratum={"oficial": "9 kohm"}),
    lambda e: e["errores_tipicos"].append({"id": "signo", "objetivo": "a", "valor": "1 kohm",
                                           "mensaje": "x"}),
    lambda e: e["errores_tipicos"].append({"id": "x", "objetivo": "a", "valor": "1 kohm",
                                           "formula": "X = R1", "mensaje": "x"}),
    lambda e: e["errores_tipicos"].append({"id": "y", "objetivo": "zz", "valor": "1 kohm",
                                           "mensaje": "x"}),
    lambda e: e["errores_tipicos"].append({"id": "y", "objetivo": "a", "valor": "1 V",
                                           "mensaje": "x"}),
    lambda e: e["datos"].update(Vs="12 XX"),
    lambda e: e["datos"].update({"1x": "1 V"}),
])
def test_carga_rehusa(rotura):
    _rompe(rotura)


def test_tolerancia_relativa_con_referencia_nula_se_rehusa():
    ej = _thevenin()
    ej["datos"]["Vs"] = "0 V"
    with pytest.raises(EjercicioInvalido, match="referencia nula"):
        carga(ej)


def test_division_por_cero_en_la_formula_se_rehusa():
    ej = _thevenin()
    ej["datos"]["R1"] = "0 ohm"
    ej["datos"]["R2"] = "0 ohm"
    with pytest.raises(EjercicioInvalido):
        carga(ej)


def test_arrastre_que_divide_por_cero_no_revienta():
    c = corrige(carga(_thevenin(arrastre=True)), {"a": "0 Ω", "b": "4 V", "c": "1 mW"})
    assert c.por_paso[2].estado == CO.INCORRECTO


# ---------------------------------------------------------------------------
# Reglas del dominio: sin eval, sin reloj, sin azar
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("mod", [CO, EJ, M, RE, TO])
def test_sin_eval_ni_reloj_ni_azar(mod):
    src = inspect.getsource(mod)
    for prohibido in ("eval(", "exec(", "subprocess", "os.system", "__import__", "random.",
                      "time.time", "datetime.now", "open(", "os.environ"):
        assert prohibido not in src, f"{mod.__name__} usa {prohibido}"
