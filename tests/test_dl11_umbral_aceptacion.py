"""DL-11, §13.5 de ``DIGITAL_DESIGN_LAB.md``: umbral de aceptación del reconocimiento.

Decisión del usuario (2026-12-12): **80 %**. Cómo se aplica (``DIGITAL_DL11_MATRIX.md`` §3.7):
por tipo de lectura, la proporción de ejercicios **oficiales en el alcance** que coinciden con
la solución oficial; una discrepancia o un «sin soporte» cuenta como no resuelto; lo excluido
(fuera del alcance, con su motivo) no cuenta. Un tipo se acepta si llega al 80 %; DL-11 solo
si llegan todos. Las cifras salen de los catálogos de las pruebas de validación (las listas de
cada prueba), no de una tabla escrita a mano, y la matriz tiene que decir lo mismo.

Un tipo que no llega se marca ``xfail`` estricto: la batería sigue verde, el incumplimiento
queda a la vista y, si un día llega al umbral, la prueba falla para que se cambie a mano.

Lo que esto NO demuestra: el umbral se mide sobre unos pocos ejercicios, varios de ellos
usados para ajustar el lector (ver la fila «sin ajustar» de §3.7); no es una exactitud
general.
"""

from __future__ import annotations

import pathlib
import sys
from fractions import Fraction

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import test_dl11_validacion_oficial as MIT
import test_dl11_validacion_oficial_gt as GT
import test_dl11_validacion_oficial_reservado2 as R2
import test_dl11_validacion_oficial_reservado3 as R3
import test_dl11_validacion_oficial_reservado4 as R4
import test_dl11_validacion_oficial_reservado5 as R5
import test_dl11_validacion_oficial_reservado6 as R6
import test_dl11_validacion_oficial_reservado7 as R7
import test_dl11_validacion_oficial_reservado8 as R8
import test_dl11_validacion_oficial_reservado9 as R9
import test_dl11_validacion_oficial_reservado10 as R10
import test_dl11_validacion_oficial_reservado11 as R11
import test_dl11_validacion_oficial_reservado12 as R12
import test_dl11_validacion_oficial_reservado13 as R13
import test_dl11_validacion_oficial_reservado14 as R14
import test_dl11_validacion_oficial_reservado15 as R15
import test_dl11_validacion_oficial_reservado16 as R16
import test_dl11_validacion_oficial_reservado17 as R17
import test_dl11_validacion_oficial_reservado18 as R18
import test_dl11_validacion_oficial_reservado19 as R19
import test_dl11_validacion_oficial_uw as UW
import test_dl11_validacion_oficial_uw_karnaugh as UWK
import test_dl11_validacion_oficial_uw_tablas as UWT

UMBRAL = Fraction(80, 100)

#: Wellesley CS 240 (§3.5, ahora reservado 15): 4 fotos de circuitos a mano con
#: solución oficial; coincide el problema 1 tras el prerprocesado fotografico (§3.38)


def _tipos() -> dict[str, tuple[int, int]]:
    """tipo → (coinciden, en el alcance)."""
    gt = {t: [c[0] for c in GT.CASOS if c[4] in t] for t in ("et", "k")}

    def gt_bien(t):
        return sum(1 for c in gt[t] if c not in GT.DISCREPAN and c not in GT.SIN_SOPORTE)
    r3 = {t: [c[0] for c in R3.CASOS if c[4] == t] for t in "eks"}

    def r3_bien(t):
        return sum(1 for c in r3[t] if R3.ESTADO[c] == "coincide")
    r4 = {t: [c[0] for c in R4.CASOS if c[4] == t] for t in "eks"}

    def r4_bien(t):
        return sum(1 for c in r4[t] if R4.ESTADO[c] == "coincide")
    r5 = {t: [c[0] for c in R5.CASOS if c[4] == t] for t in "eks"}

    def r5_bien(t):
        return sum(1 for c in r5[t] if R5.ESTADO[c] == "coincide")
    # reservado 6: las tablas de verdad («t») cuentan con las expresiones y tablas
    r6 = {t: [c[0] for c in R6.CASOS if c[4] in t] for t in ("et", "k", "s")}

    def r6_bien(t):
        return sum(1 for c in r6[t] if R6.ESTADO[c] == "coincide")
    r7 = {t: [c[0] for c in R7.CASOS if c[4] == t] for t in "eks"}

    def r7_bien(t):
        return sum(1 for c in r7[t] if R7.ESTADO[c] == "coincide")
    exp = (len(MIT.EXPRESIONES) + len(MIT.TABLAS) + len(UWT.TABLAS) + len(gt["et"])
           + len(r3["e"]) + len(r4["e"]) + len(r5["e"]) + len(r6["et"]) + len(r7["e"])
           + len(R10.EXPRESIONES) + len(R10.TABLAS) + len(R12.EXPRESIONES) + len(R13.EXPRESIONES)
           + len(R19.EXPRESIONES) + len(R19.TABLAS))
    bien_exp = (len(MIT.EXPRESIONES) + len(MIT.TABLAS) + len(UWT.TABLAS) - len(MIT.DISCREPAN)
                - len(UWT.DISCREPAN) - len(UWT.SIN_SOPORTE) + gt_bien("et") + r3_bien("e")
                + r4_bien("e") + r5_bien("e") + r6_bien("et") + r7_bien("e")
                + sum(1 for c in R10.EXPRESIONES + R10.TABLAS if R10.ESTADO[c[0]] == "coincide")
                + sum(1 for c in R12.EXPRESIONES if R12.ESTADO[c[0]] == "coincide")
                + sum(1 for c in R13.EXPRESIONES if R13.ESTADO[c[0]] == "coincide")
                + sum(1 for c in R19.EXPRESIONES + R19.TABLAS if R19.ESTADO[c[0]] == "coincide"))
    mapas = (len(MIT.MAPAS) + len(MIT.MAPAS_TABLA) + len(MIT.MAPAS_SIN_SOPORTE)
             + len(UWK.MAPAS) + len(gt["k"]) + len(r3["k"]) + len(r4["k"]) + len(r5["k"])
             + len(r6["k"]) + len(r7["k"]) + len(R12.MAPAS) + len(R19.MAPAS))
    bien_mapas = (len(MIT.MAPAS) + len(MIT.MAPAS_TABLA) - len(MIT.MAPAS_DISCREPAN)
                  + len(UWK.MAPAS) - len(UWK.DISCREPAN) - len(UWK.SIN_SOPORTE) + gt_bien("k")
                  + r3_bien("k") + r4_bien("k") + r5_bien("k") + r6_bien("k")
                  + r7_bien("k") + sum(1 for c in R12.MAPAS if R12.ESTADO[c[0]] == "coincide")
                  + sum(1 for c in R19.MAPAS if R19.ESTADO[c[0]] == "coincide"))
    impresos = (len(MIT.ESQUEMAS) + len(UW.ESQUEMAS) + len(R2.CASOS) + len(r3["s"]) + len(r4["s"])
                + len(r5["s"]) + len(r6["s"]) + len(r7["s"]) + len(R9.CASOS) + len(R10.ESQUEMAS)
                + len(R11.ESQUEMAS) + len(R19.ESQUEMAS))
    bien_impresos = (len(MIT.ESQUEMAS) - len(MIT.ESQUEMAS_DISCREPAN) - len(MIT.ESQUEMAS_SIN_SOPORTE)
                     + len(UW.ESQUEMAS) - len(UW.DISCREPAN) - len(UW.SIN_SOPORTE)
                     + sum(v == "coincide" for v in R2.ESTADO.values()) + r3_bien("s")
                     + r4_bien("s") + r5_bien("s") + r6_bien("s") + r7_bien("s")
                     # reservado 9: esquemas combinacionales con bloques MSI (decodificador, MUX)
                     + sum(v == "coincide" for v in R9.ESTADO.values())
                     + sum(1 for c in R10.ESQUEMAS if R10.ESTADO[c[0]] == "coincide")
                     + sum(1 for c in R11.ESQUEMAS if R11.ESTADO[c[0]] == "coincide")
                     + sum(1 for c in R19.ESQUEMAS if R19.ESTADO[c[0]] == "coincide"))
    return {
        "expresiones y tablas impresas": (bien_exp, exp),
        "mapas de Karnaugh impresos": (bien_mapas, mapas),
        "esquemas de puertas impresos": (bien_impresos, impresos),
        "esquemas a mano fotografiados": (sum(v == "coincide" for v in R15.ESTADO.values()),
                                       len(R15.CASOS)),
        # latches y biestables (reservado 8, 14, 16, 17, 18): un tipo aparte, no se mezcla con los combinacionales
        "esquemas secuenciales impresos": (sum(v == "coincide" for v in R8.ESTADO.values())
                                      + sum(v == "coincide" for v in R14.ESTADO.values())
                                      + sum(v == "coincide" for v in R16.ESTADO.values())
                                      + sum(v == "coincide" for v in R17.ESTADO.values())
                                      + sum(v == "coincide" for v in R18.ESTADO.values()),
                                      len(R8.CASOS) + len(R14.CASOS) + len(R16.CASOS) + len(R17.CASOS) + len(R18.CASOS)),
    }


def _sin_ajustar() -> tuple[int, int]:
    """Esquemas impresos que no se usaron para ajustar el lector: el reservado de UW salvo
    Sp24 (se ajustó sobre él) y el reservado 2. Los reservados 3, 4, 5 y 6 ya no (se ajustó
    con ellos; sus esquemas sin soporte cuentan como ajustados). Los reservados 3 y 4 ya no: se ajustó con
    ellos (el esquema del 4 sigue sin soporte, pero el motor se cambió mirando ese reservado
    y cuenta como ajustado). Se informa; el umbral se aplica a la fila completa de cada
    tipo."""
    res = [c[0] for c in UW.ESQUEMAS if c[1] == "reservado" and c[0] != "Sp24"]
    bien = sum(1 for c in res if c not in UW.DISCREPAN and c not in UW.SIN_SOPORTE)
    bien += sum(v == "coincide" for v in R2.ESTADO.values())
    assert all(c[0] in R3.AJUSTADOS for c in R3.CASOS)   # reservado 3: todo ajustado
    assert all(c[0] in R4.AJUSTADOS for c in R4.CASOS)   # reservado 4: todo ajustado
    assert all(c[0] in R5.AJUSTADOS for c in R5.CASOS)   # reservado 5: todo ajustado
    assert all(c[0] in R6.AJUSTADOS for c in R6.CASOS)   # reservado 6: todo ajustado
    assert all(c[0] in R7.AJUSTADOS for c in R7.CASOS)   # reservado 7: todo ajustado
    assert all(c[0] in R8.AJUSTADOS for c in R8.CASOS)   # reservado 8: todo ajustado
    assert all(c[0] in R9.AJUSTADOS for c in R9.CASOS)
    assert all(c[0] in R10.AJUSTADOS for c in R10.EXPRESIONES + R10.TABLAS + R10.ESQUEMAS)   # reservado 9: todo ajustado
    assert all(c[0] in R11.AJUSTADOS for c in R11.ESQUEMAS)   # reservado 11: todo ajustado
    assert all(c[0] in R12.AJUSTADOS for c in R12.EXPRESIONES + R12.MAPAS)   # reservado 12: todo ajustado
    assert all(c[0] in R13.AJUSTADOS for c in R13.EXPRESIONES)   # reservado 13: todo ajustado
    assert all(c[0] in R14.AJUSTADOS for c in R14.CASOS)   # reservado 14: todo ajustado
    assert all(c[0] in R15.AJUSTADOS for c in R15.CASOS)   # reservado 15: todo ajustado
    assert all(c[0] in R16.AJUSTADOS for c in R16.CASOS)   # reservado 16: todo ajustado
    return bien, len(res) + len(R2.CASOS)


def _mapas_primera_pasada() -> tuple[int, int]:
    """Mapas de UW CSE 369 (reservado) en la única pasada antes de ajustar nada: los que
    cambiaron después (``UWK.SIN_AJUSTAR``) no coincidían. Se informa."""
    return len(UWK.MAPAS) - len(UWK.SIN_AJUSTAR), len(UWK.MAPAS)


def _pct(bien: int, total: int) -> str:
    return f"{Fraction(100 * bien, total):.1f}".replace(".", ",") if total else "—"


#: tipos que hoy no llegan al umbral (medido el 2026-12-12; los mapas llegan desde que
#: entraron los 18 de UW CSE 369). Los esquemas impresos llegan desde §3.26 (42/50, 84,0 %;
#: antes dejaron de llegar al entrar los 4 del reservado 6 y quedaron en 29/42 con el R7);
#: los secuenciales (reservado 8, latches y biestables de UCSD CSE 140 y UCI EECS 31): 0/6
NO_LLEGAN: set[str] = set()   # todos los tipos alcanzan >= 80 % desde R18 (secuenciales: 17/21 = 81,0 %)


@pytest.mark.parametrize("tipo", [
    pytest.param(t, marks=[pytest.mark.xfail(strict=True, reason="no llega al 80 %")]
                 if t in NO_LLEGAN else []) for t in _tipos()])
def test_umbral_por_tipo(tipo):
    bien, total = _tipos()[tipo]
    assert total > 0
    assert Fraction(bien, total) >= UMBRAL, f"{tipo}: {bien}/{total}"


def test_dl11_no_acepta_mientras_falte_un_tipo():
    acepta = all(Fraction(b, t) >= UMBRAL for b, t in _tipos().values())
    assert acepta is (not NO_LLEGAN)


def test_matriz_dice_lo_mismo():
    doc = (pathlib.Path(__file__).resolve().parents[1] / "docs" / "labs"
           / "DIGITAL_DL11_MATRIX.md").read_text(encoding="utf-8")
    sec = doc.split("\n## 3.7 ", 1)[1].split("\n## ", 1)[0]
    for tipo, (bien, total) in _tipos().items():
        veredicto = "no llega" if tipo in NO_LLEGAN else "llega"
        assert f"| {tipo} | {total} | {bien} | {_pct(bien, total)} % | {veredicto} |" in sec, tipo
    b, t = _sin_ajustar()
    assert f"| esquemas impresos sin ajustar (informativo) | {t} | {b} | {_pct(b, t)} % |" in sec
    t = len(UWT.TABLAS)
    b = UWT.PRIMERA_PASADA_COINCIDEN
    assert (f"| tablas UW CSE 369 (Quiz 2), primera pasada sin ajustar (informativo) | {t} | "
            f"{b} | {_pct(b, t)} % |") in sec
    b, t = _mapas_primera_pasada()
    assert (f"| mapas UW CSE 369, primera pasada sin ajustar (informativo) | {t} | {b} | "
            f"{_pct(b, t)} % |") in sec
    t, b = len(GT.CASOS), GT.PRIMERA_PASADA_COINCIDEN
    assert (f"| casos GT ECE 2020, primera pasada sin ajustar (informativo) | {t} | {b} | "
            f"{_pct(b, t)} % |") in sec
    t, b = len(R3.CASOS), R3.PRIMERA_PASADA_COINCIDEN
    assert (f"| reservado 3 (GT Fa12/Fa18 y Toronto), primera pasada sin ajustar (informativo) | "
            f"{t} | {b} | {_pct(b, t)} % |") in sec
    t, b = len(R4.CASOS), R4.PRIMERA_PASADA_COINCIDEN
    assert (f"| reservado 4 (GT Fa12 Quiz II, Toronto 2004/2006, UCSD CSE 140), primera pasada "
            f"sin ajustar (informativo) | {t} | {b} | {_pct(b, t)} % |") in sec
    t, b = len(R5.CASOS), R5.PRIMERA_PASADA_COINCIDEN
    assert (f"| reservado 5 (KFUPM COE 202, LSU EE 2720), primera pasada sin ajustar "
            f"(informativo) | {t} | {b} | {_pct(b, t)} % |") in sec
    t, b = len(R6.CASOS), R6.PRIMERA_PASADA_COINCIDEN
    assert (f"| reservado 6 (KTH IE1204), primera pasada sin ajustar (informativo) | {t} | {b} | "
            f"{_pct(b, t)} % |") in sec
    t, b = len(R7.CASOS), R7.PRIMERA_PASADA_COINCIDEN
    assert (f"| reservado 7 (Bristol COMSM1302, LSU EE 2720 deberes, KTH IE1204 2021-2022), "
            f"primera pasada sin ajustar (informativo) | {t} | {b} | {_pct(b, t)} % |") in sec
    t, b = len(R8.CASOS), R8.PRIMERA_PASADA_COINCIDEN
    assert (f"| reservado 8 (UCSD CSE 140 y UCI EECS 31, secuenciales), primera pasada sin "
            f"ajustar (informativo) | {t} | {b} | {_pct(b, t)} % |") in sec
    t, b = len(R9.CASOS), R9.PRIMERA_PASADA_COINCIDEN
    assert (f"| reservado 9 (LSU EE 2720 y Toronto ECE 241, bloques MSI), primera pasada sin "
            f"ajustar (informativo) | {t} | {b} | {_pct(b, t)} % |") in sec
    t, b = len(R10.EXPRESIONES) + len(R10.TABLAS) + len(R10.ESQUEMAS), R10.PRIMERA_PASADA_COINCIDEN
    assert (f"| reservado 10 (ETH Zürich 2017-2021 y Berkeley CS61C 2026), primera pasada sin "
            f"ajustar (informativo) | {t} | {b} | {_pct(b, t)} % |") in sec
    t, b = len(R11.ESQUEMAS), R11.PRIMERA_PASADA_COINCIDEN
    assert (f"| reservado 11 (UPC ETSETB, DD ExF 23ps), primera pasada sin "
            f"ajustar (informativo) | {t} | {b} | {_pct(b, t)} % |") in sec
    t, b = len(R12.EXPRESIONES) + len(R12.MAPAS), R12.PRIMERA_PASADA_COINCIDEN
    assert (f"| reservado 12 (Toronto ECE241 2004/2006), primera pasada sin "
            f"ajustar (informativo) | {t} | {b} | {_pct(b, t)} % |") in sec
    t, b = len(R13.EXPRESIONES), R13.PRIMERA_PASADA_COINCIDEN
    assert (f"| reservado 13 (IIT Bombay EE206), primera pasada sin "
            f"ajustar (informativo) | {t} | {b} | {_pct(b, t)} % |") in sec
    t, b = len(R14.CASOS), R14.PRIMERA_PASADA_COINCIDEN
    assert (f"| reservado 14 (Toronto ECE241 2005, anillo de 4 biestables D), primera pasada "
            f"sin ajustar (informativo) | {t} | {b} | {_pct(b, t)} % |") in sec
    t, b = len(R15.CASOS), R15.PRIMERA_PASADA_COINCIDEN
    assert (f"| reservado 15 (Wellesley CS 240, fotos a mano), primera pasada "
            f"sin ajustar (informativo) | {t} | {b} | {_pct(b, t)} % |") in sec
    assert ("DL-11: **no aceptado**" if NO_LLEGAN else "DL-11: **aceptado**") in sec
