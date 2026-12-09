# SPDX-License-Identifier: MIT
"""MOS de vaciamiento y MOS con diodos/BJT a tramos contra soluciones oficiales (regla 11).

2026-12-08. Fuente: «Dispositivos Electrónicos: Exámenes Resueltos (2002-2009)»,
R. Navas-González, Universidad de Málaga (``31_DE_uma_examenes.pdf``). Catalogados en
``docs/labs/ci9_ejercicios_reales/UMA_DE/CATALOGO.md`` (UMA-02, UMA-08),
``.../UMA_DE_2/CATALOGO.md`` (UMA-14, UMA-16, UMA-18, UMA-19) y ``.../UMA_DE_3/CATALOGO.md``
(UMA-DE3-04, 06, 10, 12).

Qué hace la prueba: lee el netlist transcrito de la figura (``redes/*.net``; los MOS con su
``.model`` de nivel 1, ``VTO`` con el signo SPICE), fija las entradas que da cada apartado
(sustitución de la línea de la fuente de entrada, como en el enunciado), pasa los diodos y
BJT con su modelo a tramos (``Vγ``, ``β``…) y pide al motor la magnitud por la API pública
(``solve_piecewise_bjt``). Compara con la cifra impresa. No deriva entradas ni opera con
las salidas.

Tolerancia: media unidad de la última cifra impresa. El camino con MOS es Newton en
``Decimal`` de 50 cifras (no exacto): la tolerancia de la cifra impresa es mucho mayor que
su error (residuo KCL ≲ 1e-20 en estos casos).

Discrepancias (``xfail`` estricto: si el motor pasara a coincidir, la prueba falla):
UMA-DE3-10 (a) ``IDD = −0.491 mA``: el motor da −0.49156 mA; la solución parece truncar
(redondeada sería −0.492). ``P(MN) = 3.44 mW``: el motor da 0.435 mW para ``I_D·V_DS``; 3.44 mW
coincide con la potencia que entrega ``VDD`` (7 V × 0.4916 mA). Revisado en el PDF el 2026-12-09
(pág. 122): la solución escribe ``0.88 V × 0.491 mA = 3.44 mW``, y ese producto da 0.432 mW. Es un
error aritmético de la solución; se deja como discrepancia, no se ajusta.

No soportado (contado aparte): la «función lógica» de UMA-16/18 (NOR) no la nombra el motor;
el rango de ``Vi`` con el LED iluminado de UMA-DE3-06 (b) necesita la característica, que con
MOS no se calcula (no es afín por tramos).
Excluido: el «total 0.5 mW» de UMA-DE3-04 es la suma de los consumos; se contrasta su
igual por balance, ``P(VDD)``, que el motor da directamente.
"""
from __future__ import annotations

from decimal import Decimal
from fractions import Fraction as F
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuits.spice import parse_spice
from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
from academic_core.domain.circuits.circuits.tramos_bjt import ModeloBJTTramos, solve_piecewise_bjt

RAIZ = Path(__file__).resolve().parents[1] / "docs" / "labs" / "ci9_ejercicios_reales"
PDF = "31_DE_uma_examenes.pdf"


def red(ruta: str, entrada: tuple = ()):
    """Netlist transcrito; ``entrada`` = (línea de la fuente en el fichero, línea con el
    valor del apartado)."""
    texto = (RAIZ / ruta).read_text()
    if entrada:
        assert entrada[0] in texto, entrada
        texto = texto.replace(entrada[0], entrada[1])
    c, info = parse_spice(texto)
    assert not info.ignoradas, info.ignoradas
    return c, info


def resuelve(ruta, modelos, entrada=()):
    c, info = red(ruta, entrada)
    return solve_piecewise_bjt(c, modelos), info


def diodo(ref, vg):
    return ModeloDiodo(ref, kind="VGAMMA", vgamma=F(vg))


def cerca(motor, oficial: str):
    d = Decimal(oficial)
    tol = F(1, 2) * F(10) ** d.as_tuple().exponent
    assert abs(F(motor) - F(d)) <= tol, f"motor {float(motor)!r} frente a oficial {oficial}"


def iguales_a(motor, oficial, tol):
    """Comparación con una tolerancia declarada (para una forma cerrada impresa)."""
    assert abs(F(motor) - F(oficial)) <= tol, f"motor {motor} frente a oficial {oficial}"


NOR16 = "UMA_DE_2/redes/UMA-16.net"
NOR18 = "UMA_DE_2/redes/UMA-18.net"


def _nor(ruta, va, vb):
    c, _ = red(ruta, ("V2 va 0 0\nV3 vb 0 0", f"V2 va 0 {va}\nV3 vb 0 {vb}"))
    return solve_piecewise_bjt(c, {"D1": diodo("D1", "0.7"), "D2": diodo("D2", "0.7")})


CASOS = {
    "u02": lambda: resuelve("UMA_DE/redes/UMA-02.net", {})[0],
    "u08": lambda: resuelve("UMA_DE/redes/UMA-08.net", {})[0],
    "u14": lambda: resuelve("UMA_DE_2/redes/UMA-14.net", {})[0],
    **{f"u16_{a}{b}": (lambda a=a, b=b: _nor(NOR16, a, b)) for a in "05" for b in "05"},
    **{f"u18_{a}{b}": (lambda a=a, b=b: _nor(NOR18, a, b)) for a in "05" for b in "05"},
    "u19_5": lambda: resuelve("UMA_DE_2/redes/UMA-19.net", {"D1": diodo("D1", "1.25")})[0],
    "u19_0": lambda: resuelve("UMA_DE_2/redes/UMA-19.net", {"D1": diodo("D1", "1.25")},
                              ("V2 vi 0 5", "V2 vi 0 0"))[0],
    "d04": lambda: resuelve("UMA_DE_3/redes/UMA-DE3-04.net",
                            {"D1": diodo("D1", "1.2"), "D2": diodo("D2", "2.25")})[0],
    "d06_5": lambda: resuelve("UMA_DE_3/redes/UMA-DE3-06.net",
                              {"D1": diodo("D1", "1.4"), "Q1": ModeloBJTTramos("Q1", beta=60)})[0],
    "d06_0": lambda: resuelve("UMA_DE_3/redes/UMA-DE3-06.net",
                              {"D1": diodo("D1", "1.4"), "Q1": ModeloBJTTramos("Q1", beta=60)},
                              ("V2 vi 0 5", "V2 vi 0 0"))[0],
    "d10_7": lambda: resuelve("UMA_DE_3/redes/UMA-DE3-10.net", {"D1": diodo("D1", "1.2")}),
    "d10_0": lambda: resuelve("UMA_DE_3/redes/UMA-DE3-10.net", {"D1": diodo("D1", "1.2")},
                              ("V2 vi 0 7", "V2 vi 0 0")),
    "d12_0": lambda: resuelve("UMA_DE_3/redes/UMA-DE3-12.net", {"D1": diodo("D1", "1.25")})[0],
    "d12_5": lambda: resuelve("UMA_DE_3/redes/UMA-DE3-12.net", {"D1": diodo("D1", "1.25")},
                              ("V2 vi 0 0", "V2 vi 0 5"))[0],
}
_CACHE: dict = {}


def caso(k):
    if k not in _CACHE:
        _CACHE[k] = CASOS[k]()
    return _CACHE[k]


def _rd(par):   # UMA-DE3-10: parse_spice renombra «RD1» (no es un nombre SPICE de R válido)
    s, info = par
    return info.renombrados.get("RD1", "RD1")


# (id, fuente, magnitud, oficial impreso, caso, accesor)
CATALOGO = [
    ("UMA-02", f"{PDF} p.11/14 P2", "vo", "2", "u02", lambda s: s.v("vo")),
    ("UMA-02", f"{PDF} p.11/14 P2", "P(VDD)", "270E-6", "u02", lambda s: s.potencia_entregada("V1")),
    ("UMA-08", f"{PDF} p.61/67-68 P2", "vo", "0.7", "u08", lambda s: s.v("vo")),
    ("UMA-08", f"{PDF} p.61/67-68 P2", "P(VDD)", "55.125E-6", "u08", lambda s: s.potencia_entregada("V1")),
    ("UMA-14", f"{PDF} p.71/76-77 P3(b)", "VO ≈", "0.354", "u14", lambda s: s.v("vo")),
    ("UMA-14", f"{PDF} p.71/76-77 P3(b)", "PDD", "500E-6", "u14", lambda s: s.potencia_entregada("V1")),
    ("UMA-16", f"{PDF} p.79/83-85 P2", "vo(00)", "4", "u16_00", lambda s: s.v("vo")),
    ("UMA-16", f"{PDF} p.79/83-85 P2", "vo(01)", "0.23", "u16_05", lambda s: s.v("vo")),
    ("UMA-16", f"{PDF} p.79/83-85 P2", "vo(10)", "0.23", "u16_50", lambda s: s.v("vo")),
    ("UMA-16", f"{PDF} p.79/83-85 P2", "vo(11)", "0.23", "u16_55", lambda s: s.v("vo")),
    ("UMA-18", f"{PDF} p.87/90-92 P3", "vo(00)", "4", "u18_00", lambda s: s.v("vo")),
    ("UMA-18", f"{PDF} p.87/90-92 P3", "vo(01)", "0.23", "u18_05", lambda s: s.v("vo")),
    ("UMA-18", f"{PDF} p.87/90-92 P3", "vo(10)", "0.23", "u18_50", lambda s: s.v("vo")),
    ("UMA-18", f"{PDF} p.87/90-92 P3", "vo(11)", "0.23", "u18_55", lambda s: s.v("vo")),
    ("UMA-19", f"{PDF} p.93/95-96 P5", "Vo (Vi=5)", "0.5", "u19_5", lambda s: s.v("vo")),
    ("UMA-19", f"{PDF} p.93/95-96 P5", "P (Vi=5)", "162.5E-6", "u19_5", lambda s: s.potencia_entregada("V1")),
    ("UMA-19", f"{PDF} p.93/95-96 P5", "Vo (Vi=0)", "5", "u19_0", lambda s: s.v("vo")),
    ("UMA-19", f"{PDF} p.93/95-96 P5", "P (Vi=0)", "0", "u19_0", lambda s: s.potencia_entregada("V1")),
    ("UMA-DE3-04", f"{PDF} p.105/107-108 P5", "ID1", "100E-6", "d04", lambda s: s.corriente("D1")),
    ("UMA-DE3-04", f"{PDF} p.105/107-108 P5", "Vo", "1.6", "d04", lambda s: s.v("vo")),
    ("UMA-DE3-04", f"{PDF} p.105/107-108 P5", "P(D1)", "0.12E-3", "d04", lambda s: s.potencia_absorbida("D1")),
    ("UMA-DE3-04", f"{PDF} p.105/107-108 P5", "P(D2)", "0", "d04", lambda s: s.potencia_absorbida("D2")),
    ("UMA-DE3-04", f"{PDF} p.105/107-108 P5", "P(R)", "0.04E-3", "d04", lambda s: s.potencia_absorbida("R1")),
    ("UMA-DE3-04", f"{PDF} p.105/107-108 P5", "P(M1)", "0", "d04", lambda s: s.potencia_absorbida("M1")),
    ("UMA-DE3-04", f"{PDF} p.105/107-108 P5", "P(M2)", "0.34E-3", "d04", lambda s: s.potencia_absorbida("M2")),
    ("UMA-DE3-04", f"{PDF} p.105/107-108 P5", "P(VDD)", "-0.5E-3", "d04", lambda s: s.potencia_absorbida("V1")),
    ("UMA-DE3-06", f"{PDF} p.111/113-115 P1", "VA (Vi=VDD)", "0.2", "d06_5", lambda s: s.v("c")),
    ("UMA-DE3-06", f"{PDF} p.111/113-115 P1", "VO (Vi=VDD)", "5", "d06_5", lambda s: s.v("vo")),
    ("UMA-DE3-06", f"{PDF} p.111/113-115 P1", "P (Vi=VDD)", "4E-3", "d06_5", lambda s: s.potencia_entregada("V1")),
    ("UMA-DE3-06", f"{PDF} p.111/113-115 P1", "VA (Vi=0)", "3.8", "d06_0", lambda s: s.v("c")),
    ("UMA-DE3-06", f"{PDF} p.111/113-115 P1", "VO (Vi=0)", "0", "d06_0", lambda s: s.v("vo")),
    ("UMA-DE3-06", f"{PDF} p.111/113-115 P1", "P (Vi=0)", "1E-3", "d06_0", lambda s: s.potencia_entregada("V1")),
    ("UMA-DE3-10", f"{PDF} p.117/122 P3", "vo (Vi=7)", "0.88", "d10_7", lambda p: p[0].v("d")),
    ("UMA-DE3-10", f"{PDF} p.117/122 P3", "vo (Vi=0)", "5.8", "d10_0", lambda p: p[0].v("d")),
    ("UMA-DE3-10", f"{PDF} p.117/122 P3", "IDD (Vi=0)", "0", "d10_0", lambda p: p[0].corriente("V1")),
    ("UMA-DE3-10", f"{PDF} p.117/122 P3", "P(RD) (Vi=0)", "0", "d10_0",
     lambda p: p[0].potencia_absorbida(_rd(p))),
    ("UMA-DE3-12", f"{PDF} p.123/127-128 P2", "Vo (Vi=0)", "4.5", "d12_0", lambda s: s.v("vo")),
    ("UMA-DE3-12", f"{PDF} p.123/127-128 P2", "P (Vi=0)", "162.5E-6", "d12_0", lambda s: s.potencia_entregada("V1")),
    ("UMA-DE3-12", f"{PDF} p.123/127-128 P2", "Vo (Vi=5)", "0", "d12_5", lambda s: s.v("vo")),
    ("UMA-DE3-12", f"{PDF} p.123/127-128 P2", "P (Vi=5)", "0", "d12_5", lambda s: s.potencia_entregada("V1")),
]

DISCREPANCIAS = [
    ("UMA-DE3-10", f"{PDF} p.117/122 P3", "IDD (Vi=7)", "-0.491E-3", "d10_7",
     lambda p: p[0].corriente("V1"), "motor −0.49156 mA: la solución trunca (redondeado, −0.492)"),
    ("UMA-DE3-10", f"{PDF} p.117/122 P3", "P(MN) (Vi=7)", "3.44E-3", "d10_7",
     lambda p: p[0].potencia_absorbida("M1"),
     "motor 0.435 mW (I_D·V_DS); 3.44 mW es la potencia que entrega VDD"),
]

NO_SOPORTADOS = [
    ("UMA-16", "función lógica (NOR)", "el motor no nombra la función lógica"),
    ("UMA-18", "función lógica (NOR)", "el motor no nombra la función lógica"),
    ("UMA-DE3-06", "(b) LED iluminado para Vi < 0.8 V",
     "con MOS la característica no es afín por tramos y caracteristica_bjt la rechaza"),
]

EXCLUIDOS = [
    ("UMA-DE3-04", "total 0.5 mW", "suma de consumos; su igual por balance, P(VDD), sí se contrasta"),
]


@pytest.mark.parametrize("ident,fuente,magnitud,oficial,k,accesor", CATALOGO,
                         ids=[f"{c[0]}-{c[2]}" for c in CATALOGO])
def test_oficial(ident, fuente, magnitud, oficial, k, accesor):
    cerca(accesor(caso(k)), oficial)


@pytest.mark.parametrize("ident,fuente,magnitud,oficial,k,accesor,nota", DISCREPANCIAS,
                         ids=[f"{c[0]}-{c[2]}" for c in DISCREPANCIAS])
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="discrepancia con la cifra impresa")
def test_discrepancia(ident, fuente, magnitud, oficial, k, accesor, nota):
    cerca(accesor(caso(k)), oficial)


def oficial_vo_uma14():
    """La forma cerrada que imprime la solución de UMA-14: ``VO = 3 − √7`` (transcrita)."""
    from decimal import localcontext
    with localcontext() as ctx:
        ctx.prec = 50
        return Decimal(3) - Decimal(7).sqrt()


def test_uma14_forma_cerrada():
    # el motor no da radicales: se compara su número con la expresión impresa a 1e-20
    iguales_a(caso("u14").v("vo"), oficial_vo_uma14(), F(1, 10**20))


def test_uma_de3_04_estados():
    # «M1 en corte, M2 en saturación, D1 conduce, D2 en corte»
    s = caso("d04")
    assert s.estados == {"D1": "ON", "D2": "OFF"}
    assert s.mos["M1"]["region"] == "cutoff" and s.mos["M2"]["region"] == "saturation"


def test_uma_de3_06_estados():
    assert caso("d06_5").estados["Q1"] == "SATURACION"
    assert caso("d06_0").estados == {"D1": "ON", "Q1": "CORTE"}


def test_un_solo_estado_salvo_frontera_simetrica():
    for k in ("u02", "u08", "u14", "u16_00", "u16_05", "u16_50", "u19_5", "u19_0", "d04", "d06_5",
              "d06_0", "d12_0", "d12_5"):
        s = caso(k)
        assert s.alternativas == 0 and not s.sin_resolver, k
    # 11: D1 y D2 en paralelo con la misma entrada; ON/OFF y OFF/ON dan la misma salida
    assert caso("u16_55").alternativas == 1
    # DE3-10 con Vi = 0: con el LED en OFF y M1 en corte el nodo flota; ese estado queda sin
    # resolver (ni refutado ni confirmado) y se avisa
    assert len(caso("d10_0")[0].sin_resolver) == 1


def test_camino_no_lineal_declarado():
    assert caso("d04").no_lineal and caso("u02").no_lineal


def test_recuento():
    ids = {c[0] for c in CATALOGO}
    assert ids == {"UMA-02", "UMA-08", "UMA-14", "UMA-16", "UMA-18", "UMA-19", "UMA-DE3-04",
                   "UMA-DE3-06", "UMA-DE3-10", "UMA-DE3-12"}
    assert len(CATALOGO) == 40 and len(DISCREPANCIAS) == 2
    assert len(NO_SOPORTADOS) == 3 and len(EXCLUIDOS) == 1
