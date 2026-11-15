# SPDX-License-Identifier: MIT
"""CI-14 (§16.1, §16.5): verificador de cifras, unidades y nombres contra la traza.

Evidencia: casos escritos a mano, un barrido **exhaustivo** sobre una malla finita de valores y
redondeos, y una prueba de propiedad con semilla fija (redondeos del contexto pasan; valores
perturbados no). Es un verificador de **forma** (cifras, unidades, nombres), no de afirmaciones.
"""

from __future__ import annotations

import random
import time
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal, localcontext

import pytest

from academic_core.domain.circuits.tutor import cifras as CF


def _ctx(*textos):
    c = CF.Contexto()
    for t in textos:
        c.anade_texto(t)
    return c


CTX = _ctx("IC = 0.0025222070728858 A; VCE = 5.2538527 V; Av = -96.1; R1 = 47 kohm; V(OUT) = 60/11 V; "
           "f0 = 1591.55 Hz; C1 = 100 nF")


@pytest.mark.parametrize("texto", [
    "IC = 2.522 mA", "IC ≈ 2.5222 mA", "IC = 0.002522 A", "IC = 2,522 mA", "VCE ≈ 5.25 V", "VCE = 5.2539 V",
    "Av = −96.1", "Av = -96.1", "R1 vale 47 kΩ", "R1 vale 47000 Ω", "R1 vale 47 kohm", "V(OUT) = 5.4545 V",
    "V(OUT) ≈ 5.45 V", "f0 = 1.592 kHz", "f0 = 1591.55 Hz", "C1 = 0.1 uF", "C1 = 100 nF", "Paso 3 de 7",
    "1. Primero", "[e12] hecho",
])
def test_lo_que_esta_en_la_traza_pasa(texto):
    v = CF.verifica(texto, CTX)
    assert v.ok, (texto, v.motivo)


@pytest.mark.parametrize("texto,fragmento", [
    ("IC = 2.523 mA", "2.523"),            # redondeo mal hecho
    ("VCE ≈ 5.26 V", "5.26"),
    ("Av = 96.1", "96.1"),                 # sin el signo es otra cifra
    ("Av = -96.2", "96.2"),
    ("R1 vale 4.7 kΩ", "4.7"),             # un orden de magnitud
    ("R1 vale 470 kΩ", "470"),
    ("V(OUT) = 5.6 V", "5.6"),
    ("V(OUT) = 55 V", "55"),
    ("IC = 25.22 mA", "25.22"),
    ("el doble: 192.2", "192.2"),          # derivado (2·96.1): cifra nueva
    ("un 12 %", "12"),
    ("10 V", "10"),
])
def test_una_cifra_nueva_se_detecta(texto, fragmento):
    v = CF.verifica(texto, CTX)
    assert not v.ok and any(fragmento in n for n in v.numeros_nuevos), (texto, v)


def test_un_nombre_de_componente_nuevo_se_detecta():
    v = CF.verifica("R2 vale 47 kΩ", CTX)
    assert not v.ok and v.nombres_nuevos == ("R2",) and not v.numeros_nuevos
    assert CF.verifica("R1 vale 47 kΩ", CTX).ok
    for nombre in ("C9", "Q1", "L3", "D2", "M1"):
        assert CF.verifica(f"{nombre} conduce", CTX).nombres_nuevos == (nombre,)


def test_una_unidad_nueva_se_detecta_y_el_prefijo_no_cuenta():
    c = _ctx("I = 2 mA; R = 1 kohm")
    assert CF.verifica("I = 2 uA", c).ok is False        # 2·10⁻⁶ no es 2·10⁻³: cifra nueva
    assert CF.verifica("I = 0.002 A", c).ok and CF.verifica("2 mA y 1 kΩ", c).ok
    sin_ohm = _ctx("I = 2 mA; x = 1000")
    v = CF.verifica("1 kΩ", sin_ohm)               # el valor está (1000) pero la unidad no
    assert not v.ok and v.unidades_nuevas == ("Ω",) and not v.numeros_nuevos


def test_fracciones_del_motor_aportan_su_valor_decimal():
    c = _ctx("V(OUT) = 60/11")
    assert CF.verifica("V(OUT) ≈ 5.4545", c).ok
    assert CF.verifica("5.45", c).ok
    assert not CF.verifica("5.46", c).ok
    c2 = _ctx("x = 1/0")
    assert not CF.verifica("5", c2).ok         # división por cero: no se inventa nada


def test_los_enteros_se_leen_exactos_y_los_decimales_por_redondeo():
    c = _ctx("n = 11")
    assert CF.verifica("11", c).ok
    assert not CF.verifica("10", c).ok           # «10» son 2 cifras: no es el redondeo de 11
    c = _ctx("x = 1234.5678")
    assert CF.verifica("1234.57", c).ok and CF.verifica("1235", c).ok          # 4 cifras: redondeo
    assert not CF.verifica("1240", c).ok                                        # 4 cifras ≠ 1235
    assert CF.verifica("1.235e3", c).ok and CF.verifica("1.235×10^3", c).ok
    assert not CF.verifica("1.236e3", c).ok


def test_nan_infinito_y_basura_no_se_leen_como_cifras():
    for t in ("NaN", "inf", "Infinity", "1e999999999999", "--5", "0x1F", "٣", "½"):
        CF.verifica(t, CTX)          # no revienta
    assert CF.verifica("1e999999999999", CTX).ok is False


def test_el_signo_menos_tipografico_y_la_coma_decimal():
    c = _ctx("x = -3.25")
    assert CF.verifica("x = −3,25", c).ok and CF.verifica("x = -3.25", c).ok
    assert not CF.verifica("x = 3,25", c).ok


def test_entradas_que_no_son_texto_o_son_enormes_fallan_cerrado():
    assert not CF.verifica(None, CTX).ok and not CF.verifica(5, CTX).ok
    assert not CF.verifica("1 " * (CF.MAX_TEXTO), CTX).ok
    assert CF.verifica("", CTX).ok and CF.verifica("sin cifras", CTX).ok


def test_texto_hostil_no_se_cuelga():
    for t in ("1" * 50000, "9." * 20000, "(" * 40000, "R1" * 40000, "1/" * 30000,
              "0," * 30000, "e" * 100000, "1e" * 50000):
        t0 = time.perf_counter()
        CF.verifica(t, CTX)
        assert time.perf_counter() - t0 < 5, t[:12]


def _redondea(d: Decimal, k: int, modo) -> Decimal:
    with localcontext() as ctx:
        ctx.prec, ctx.rounding = k, modo
        return +d


def test_barrido_exhaustivo_cualquier_redondeo_del_contexto_pasa():
    """Para 8 valores del contexto, todo k = 1..8 y los dos modos de redondeo: el texto pasa."""
    valores = ["0.0025222070728858", "5.2538527421523", "66000", "1591.5494309189535", "0.000000012345",
               "123456.789", "9.99999", "0.5"]
    n = 0
    for v in valores:
        c = _ctx(f"x = {v}")
        d = Decimal(v)
        for k in range(1, 9):
            for modo in (ROUND_HALF_EVEN, ROUND_HALF_UP):
                r = _redondea(d, k, modo)
                # cifras significativas escritas: con la representación normal y con la científica
                for txt in (format(r, "f"), f"{r:e}", f"{r.normalize():E}"):
                    # un entero redondeado con ceros finales se escribe en científica o falla
                    # cerrado (ver `test_los_enteros...`): se prueba la forma científica siempre
                    if "e" in txt.lower() or "." in txt:
                        n += 1
                        v_ = CF.verifica(f"x = {txt}", c)
                        assert v_.ok, (v, k, modo, txt, v_.motivo)
    assert n > 200


def test_propiedad_valores_perturbados_no_pasan():
    """Con semilla fija: 2000 valores distintos de cualquiera del contexto (cociente fuera de
    redondeo) no pasan. Cota: la tasa de falsos positivos observada es 0 en esta muestra."""
    rng = random.Random(14_2026)
    contexto = [Decimal(str(round(rng.uniform(0.001, 5000), 6))) for _ in range(6)]
    c = CF.Contexto()
    for d in contexto:
        c.anade_numero(d)
    falsos = pruebas = 0
    for _ in range(2000):
        x = Decimal(str(round(rng.uniform(0.001, 5000), 6)))
        if any(abs(x - d) <= abs(d) * Decimal("0.01") for d in contexto):
            continue               # demasiado cerca de uno del contexto: puede ser un redondeo legítimo
        pruebas += 1
        if CF.verifica(f"{x}", c).ok:
            falsos += 1
    assert pruebas > 1500 and falsos == 0, (falsos, pruebas)


def test_el_contexto_acepta_numeros_y_fracciones():
    from fractions import Fraction
    c = CF.Contexto()
    c.anade_fraccion(Fraction(60, 11), "V")
    c.anade_numero("0.5", "A")
    assert CF.verifica("5.4545 V", c).ok and CF.verifica("500 mA", c).ok
    c.anade_numero("no es un número")        # se ignora sin reventar
    c.anade_numero(Decimal("NaN"))
    assert CF.verifica("7", c).ok is False


def test_un_texto_demasiado_largo_falla_cerrado_aunque_todo_lo_que_dice_este_en_la_traza():
    largo = "IC = 2.522 mA. " * 5000
    assert len(largo) > CF.MAX_TEXTO
    assert CF.verifica("IC = 2.522 mA. ", CTX).ok                # el mismo contenido, corto, pasa
    v = CF.verifica(largo, CTX)
    assert not v.ok and v.numeros_nuevos == ("(texto demasiado largo)",)


def test_un_numero_del_contexto_con_unidad_tambien_vale_sin_ella():
    c = _ctx("IC = 2.5222 mA")
    assert CF.verifica("IC = 2.5222", c).ok and CF.verifica("IC = 2.522", c).ok
    assert not CF.verifica("IC = 2.5223", c).ok


def test_un_literal_ilegible_en_el_contexto_no_lo_envenena():
    c = _ctx("x = 1e999999999999; y = 5")
    assert CF.verifica("y = 5", c).ok
    v = CF.verifica("z = 7", c)                                 # no revienta con la comparación de NaN
    assert not v.ok and v.numeros_nuevos == ("7",)
    assert not CF.verifica("x = 1e999999999999", c).ok          # y tampoco se da por bueno
