# SPDX-License-Identifier: MIT
"""CI-PW-21, regla 11: ecuación de Nernst contra los ejemplos resueltos de un libro de texto, por el motor.

Fuente oficial: OpenStax, *Chemistry 2e* (2019; Flowers, Theopold, Langley, Robinson), sección 17.4
«Potential, Free Energy, and Equilibrium», Ejemplos 17.6, 17.7 y 17.8 con sus «Check Your Learning»,
en la copia de LibreTexts (Chemistry 2e (OpenStax), 17.05, licencia indicada por la página: CC BY 4.0;
la página de openstax.org indica CC BY-NC-SA 4.0). Potenciales estándar del **Apéndice L** del mismo
libro: Ag⁺/Ag +0,7996; Fe²⁺/Fe −0,447; Co²⁺/Co −0,28; Sn²⁺/Sn −0,1375; Cu²⁺/Cu⁺ +0,153;
Cu²⁺/Cu +0,337; Al³⁺/Al −1,662 V. Leídos el 2026-11-16 de las dos páginas (texto HTML).

Qué entra al motor: los potenciales del apéndice (o los que da el enunciado), ``n``, las
concentraciones del enunciado como actividades y T = 298,15 K («room temperature»/25 °C). **No** se le
pasa ni E°celda ni Q de la solución. El motor usa R y F exactos del SI; el libro usa 0,0592 V/n y
redondea los pasos intermedios.

Tolerancia (fijada antes de comparar): el resultado del motor, **redondeado a las mismas cifras que
imprime la solución** (ROUND_HALF_UP), debe ser igual a la cifra impresa. Una diferencia en la última
cifra cuenta como DISCREPANCIA (``xfail`` estricto: si el motor pasara a coincidir, la prueba falla).

Recuento: 13 cifras en alcance; 6 coinciden; 5 discrepan; 2 no soportadas. No prueba la corrección
general de ``calc_nernst``: valida estas cifras.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

import pytest

from academic_core.domain.circuits.circuits.tecnologia import calc_nernst

T = "298.15 K"

#: (fuente, magnitud) → (cifra impresa, estado, motivo)
CATALOGO = {
    ("Ej. 17.6", "E°celda"): ("1.2247", "DISCREPANCIA",
                              "la solución imprime 1,2247 V, pero 0,7996 − (−0,447) = 1,2466 V; sus propios "
                              "K y ΔG° usan 1,247 V; el motor da 1,2466"),
    ("Ej. 17.6", "ΔG°"): ("-240.6", "motor", ""),
    ("Ej. 17.6", "K"): ("1.3e42", "DISCREPANCIA",
                        "el libro usa 0,0592 V y E° = 1,247 V (10^42,128); el motor da 1,39e42 → 1,4e42"),
    ("CYL 17.6", "E°celda"): ("0.291", "motor", ""),
    ("CYL 17.6", "ΔG°"): ("-56.2", "DISCREPANCIA",
                          "el libro redondea E° a 0,291 antes de multiplicar; con 0,2905 el motor da −56,06 kJ/mol"),
    ("CYL 17.6", "K"): ("6.8e9", "DISCREPANCIA", "mismo redondeo de E°; el motor da 6,62e9 → 6,6e9"),
    ("Ej. 17.7", "Q"): ("0.077", "motor", ""),
    ("Ej. 17.7", "E"): ("-0.14", "DISCREPANCIA",
                        "el libro redondea E° a −0,17 V (es −0,167); el motor da −0,1341 → −0,13"),
    ("CYL 17.7", "Q"): ("1440", "motor", ""),
    ("CYL 17.7", "E"): ("1.97", "motor", ""),
    ("Ej. 17.8", "E"): ("0.021", "motor", ""),
    ("CYL 17.8", "E en equilibrio"): ("0.000", "NO SOPORTADO",
                                      "pide el equilibrio de la pila de concentración: balance de materia que "
                                      "calc_nernst no hace (pasarle Q = 1 sería copiar la conclusión)"),
    ("CYL 17.8", "[Zn²⁺] en equilibrio"): ("0.30", "NO SOPORTADO", "balance de materia entre semiceldas"),
}


def _motor(fuente: str, magnitud: str) -> Decimal:
    """Cada enunciado tal cual, resuelto por ``calc_nernst``."""
    if fuente == "Ej. 17.6":                    # 2Ag⁺ + Fe → 2Ag + Fe²⁺, estándar
        r = calc_nernst(e0_catodo="0.7996 V", e0_anodo="-0.447 V", n="2", t=T)
    elif fuente == "CYL 17.6":                  # Sn + 2Cu²⁺ → Sn²⁺ + 2Cu⁺, estándar
        r = calc_nernst(e0_catodo="0.153 V", e0_anodo="-0.1375 V", n="2", t=T)
    elif fuente == "Ej. 17.7":                  # Co + Fe²⁺(1,94 M) → Co²⁺(0,15 M) + Fe
        r = calc_nernst(e0_catodo="-0.447 V", e0_anodo="-0.28 V", n="2", t=T,
                        productos=[("0.15", "1")], reactivos=[("1.94", "1")])
    elif fuente == "CYL 17.7":                  # 2Al + 3Cu²⁺(0,025 M) → 2Al³⁺(0,15 M) + 3Cu, n = 6
        r = calc_nernst(e0_catodo="0.337 V", e0_anodo="-1.662 V", n="6", t=T,
                        productos=[("0.15", "2")], reactivos=[("0.025", "3")])
    elif fuente == "Ej. 17.8":                  # Zn | Zn²⁺(0,10) || Zn²⁺(0,50) | Zn
        r = calc_nernst(e0_catodo="-0.7618 V", e0_anodo="-0.7618 V", n="2", t=T,
                        productos=[("0.10", "1")], reactivos=[("0.50", "1")])
    else:
        raise AssertionError(fuente)
    clave = {"E°celda": "E0_celda", "ΔG°": "dG0", "K": "K", "Q": "Q", "E": "E"}[magnitud]
    x = r.valor[clave]
    return x / 1000 if clave == "dG0" else x     # ΔG° en kJ/mol como el libro


def _redondea_como(x: Decimal, impreso: str) -> Decimal:
    ref = Decimal(impreso)
    if "e" in impreso.lower():                  # notación científica: mismas cifras significativas
        man, exp = impreso.lower().split("e")
        cuanto = Decimal(1).scaleb(Decimal(man).as_tuple().exponent)
        return (x.scaleb(-int(exp))).quantize(cuanto, ROUND_HALF_UP).scaleb(int(exp))
    return x.quantize(Decimal(1).scaleb(ref.as_tuple().exponent), ROUND_HALF_UP)


COINCIDEN = [k for k, v in CATALOGO.items() if v[1] == "motor"]
DISCREPAN = [k for k, v in CATALOGO.items() if v[1] == "DISCREPANCIA"]


@pytest.mark.parametrize("clave", COINCIDEN, ids=lambda k: f"{k[0]}-{k[1]}")
def test_motor_coincide_con_la_cifra_impresa(clave):
    impreso = CATALOGO[clave][0]
    assert _redondea_como(_motor(*clave), impreso) == Decimal(impreso)


@pytest.mark.parametrize("clave", DISCREPAN, ids=lambda k: f"{k[0]}-{k[1]}")
@pytest.mark.xfail(strict=True, reason="discrepancia con la cifra impresa (ver CATALOGO)")
def test_discrepancia_con_la_cifra_impresa(clave):
    impreso = CATALOGO[clave][0]
    assert _redondea_como(_motor(*clave), impreso) == Decimal(impreso)


def test_las_discrepancias_quedan_cerca_y_se_explican():
    """Las discrepancias son de redondeo o erratas del libro, no de un orden de magnitud distinto."""
    for clave in DISCREPAN:
        impreso, _, motivo = CATALOGO[clave]
        x, ref = _motor(*clave), Decimal(impreso)
        assert motivo and abs(x - ref) <= Decimal("0.1") * abs(ref), clave


def test_catalogo_cuenta_honestamente():
    ns = [k for k, v in CATALOGO.items() if v[1] == "NO SOPORTADO"]
    assert (len(CATALOGO), len(COINCIDEN), len(DISCREPAN), len(ns)) == (13, 6, 5, 2)
