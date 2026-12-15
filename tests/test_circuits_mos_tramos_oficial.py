# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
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

UMA-03 y UMA-05 (inversores CMOS, 2026-12-09): no tenían prueba de regla 11 (solo la ejecución
anotada en el catálogo). UMA-05 se resuelve con ``solve_piecewise_bjt`` en los dos puntos del
enunciado. El intervalo de UMA-03 (a) lo da ``intervalos_regiones`` (muestreo y bisección, no
exacto; tolerancia de la frontera 1e-9, y la inferior se queda en un corchete de ~5e-8 por
puntos que el OP no resuelve, declarado); (b) se resuelve en los puntos interiores que da el
propio motor, no en las cifras oficiales de (a).

No soportados: ninguno desde el 2026-12-09. La «función lógica» de UMA-16/18 (NOR), antes no
soportada, la da ``tabla_verdad`` (``CATALOGO_FUNCION``): la prueba fija las entradas a 0 y 5 V
del enunciado y compara el nombre. La lectura de la salida como 0/1 es la de la solución
(lógica positiva, el nivel más alto de los dos es el 1).
UMA-DE3-06 (b) (rango de ``Vi`` con el LED iluminado), antes no soportado, pasa al catálogo el
2026-12-09: ``caracteristica_bjt`` aparta los MOS cuando no pueden cambiar el resto (su puerta
no lleva corriente) y da los intervalos exactos; la prueba solo fija el recorrido de la entrada
en su dominio lógico ``[0, VDD]`` y lee el intervalo con el LED en ON. El extremo inferior
oficial no existe («Vi < 0.8»): se comprueba solo que el intervalo empieza en el del recorrido.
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
from academic_core.domain.circuits.circuits.tramos_bjt import (ModeloBJTTramos, caracteristica_bjt,
                                                               intervalos_regiones,
                                                               solve_piecewise_bjt, tabla_verdad)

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
    # UMA-03 (a): «intervalo de Vi con MP en saturación y MN en óhmica», recorrido [0, VDD];
    # la línea de V2 del netlist se sustituye en el recorrido (su valor no interviene)
    "u03": lambda: intervalos_regiones(red("UMA_DE/redes/UMA-03a.net")[0], {}, "V2", 0, 5,
                                       {"M1": "saturation", "M2": "triode"}),
    # (b) en los extremos de ese intervalo: el motor resuelve en sus propios puntos interiores
    "u03_lo": lambda: caso("u03").soluciones_interiores()[0][0],
    "u03_hi": lambda: caso("u03").soluciones_interiores()[0][1],
    "u05a": lambda: resuelve("UMA_DE/redes/UMA-05a.net", {})[0],
    "u05b": lambda: resuelve("UMA_DE/redes/UMA-05b.net", {})[0],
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
    # (b) «función lógica»: entradas a 0 V y 5 V, las del enunciado
    **{f"u{n}_tv": (lambda r=r: tabla_verdad(
        red(r)[0], {"D1": diodo("D1", "0.7"), "D2": diodo("D2", "0.7")}, ["V2", "V3"], "vo", 0, 5))
       for n, r in (("16", NOR16), ("18", NOR18))},
    # (b): la entrada se recorre en su dominio lógico, [0, VDD] (VDD = 5 V del enunciado)
    "d06_car": lambda: caracteristica_bjt(
        red("UMA_DE_3/redes/UMA-DE3-06.net")[0],
        {"D1": diodo("D1", "1.4"), "Q1": ModeloBJTTramos("Q1", beta=60)}, "V2", "c", 0, 5),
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


def un_intervalo(r):
    """Un solo intervalo con las regiones pedidas; se leen sus extremos (sin operar)."""
    assert len(r.intervalos) == 1, r.intervalos
    return r.intervalos[0]


def hasta_unico(intervalos, desde=0):
    """«Iluminado para Vi < x»: un solo intervalo, desde el principio del recorrido; se lee
    su extremo superior (lectura, sin operar)."""
    assert len(intervalos) == 1 and intervalos[0][0] == desde, intervalos
    return intervalos[0][1]


# (id, fuente, magnitud, oficial impreso, caso, accesor)
CATALOGO = [
    ("UMA-03", f"{PDF} p.19/23-24 P5(a)", "Vi mín (MP sat, MN óhm.)", "2.5", "u03",
     lambda r: un_intervalo(r)[0]),
    ("UMA-03", f"{PDF} p.19/23-24 P5(a)", "Vi máx (MP sat, MN óhm.)", "4", "u03",
     lambda r: un_intervalo(r)[1]),
    ("UMA-03", f"{PDF} p.19/23-24 P5(b)", "vo (Vi=2.5)", "1.5", "u03_lo", lambda s: s.v("vo")),
    ("UMA-03", f"{PDF} p.19/23-24 P5(b)", "P (Vi=2.5)", "140.625E-6", "u03_lo",
     lambda s: s.potencia_entregada("V1")),
    ("UMA-03", f"{PDF} p.19/23-24 P5(b)", "vo (Vi=4)", "0", "u03_hi", lambda s: s.v("vo")),
    ("UMA-03", f"{PDF} p.19/23-24 P5(b)", "P (Vi=4)", "0", "u03_hi",
     lambda s: s.potencia_entregada("V1")),
    ("UMA-05", f"{PDF} p.27/32-33 P2(a)", "vo (VI=0)", "5", "u05a", lambda s: s.v("vo")),
    ("UMA-05", f"{PDF} p.27/32-33 P2(a)", "P (VI=0)", "0", "u05a",
     lambda s: s.potencia_entregada("V1")),
    ("UMA-05", f"{PDF} p.27/32-33 P2(b)", "vo (VI=VDD)", "0.5", "u05b", lambda s: s.v("vo")),
    ("UMA-05", f"{PDF} p.27/32-33 P2(b)", "P (VI=VDD)", "600E-6", "u05b",
     lambda s: s.potencia_entregada("V1")),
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
    ("UMA-DE3-06", f"{PDF} p.111/115 P1(b)", "LED iluminado: Vi <", "0.8", "d06_car",
     lambda car: hasta_unico(car.intervalos_con("D1", "ON"))),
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

# (id, fuente, magnitud, respuesta oficial impresa, caso): respuestas que no son números
CATALOGO_FUNCION = [
    ("UMA-16", f"{PDF} p.79/85 P2(b)", "función lógica", "NOR", "u16_tv"),
    ("UMA-18", f"{PDF} p.87/92 P3", "función lógica", "NOR", "u18_tv"),
]

NO_SOPORTADOS: list = []

EXCLUIDOS = [
    ("UMA-DE3-04", "total 0.5 mW", "suma de consumos; su igual por balance, P(VDD), sí se contrasta"),
]


@pytest.mark.parametrize("ident,fuente,magnitud,oficial,k,accesor", CATALOGO,
                         ids=[f"{c[0]}-{c[2]}" for c in CATALOGO])
def test_oficial(ident, fuente, magnitud, oficial, k, accesor):
    cerca(accesor(caso(k)), oficial)


@pytest.mark.parametrize("ident,fuente,magnitud,oficial,k", CATALOGO_FUNCION,
                         ids=[f"{c[0]}-{c[2]}" for c in CATALOGO_FUNCION])
def test_oficial_funcion(ident, fuente, magnitud, oficial, k):
    assert caso(k).funcion == oficial


def test_tabla_verdad_uma16_18():
    # la tabla que imprime la solución: 00 → 4 V (1), 01/10/11 → 0.23 V (0)
    for k in ("u16_tv", "u18_tv"):
        t = caso(k)
        assert t.bits == (1, 0, 0, 0) and not t.motivo
        for (bits, v, _b), oficial in zip(t.filas, ("4", "0.23", "0.23", "0.23")):
            cerca(v, oficial)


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
    # el motor no da radicales: se compara su número con la expresión impresa a 1e-20.
    # Desde 2026-12-15 el sustrato L1 por defecto (IS=1e-14 de ngspice) desplaza
    # VO ~1,1e-10 frente a la forma cerrada ideal (sin diodos de sustrato):
    # tolerancia 1e-9 declarada, medida 1,13e-10 (chunk de suite 2026-12-15).
    iguales_a(caso("u14").v("vo"), oficial_vo_uma14(), F(1, 10**9))


def test_uma_de3_04_estados():
    # «M1 en corte, M2 en saturación, D1 conduce, D2 en corte»
    s = caso("d04")
    assert s.estados == {"D1": "ON", "D2": "OFF"}
    assert s.mos["M1"]["region"] == "cutoff" and s.mos["M2"]["region"] == "saturation"


def test_uma_de3_06_estados():
    assert caso("d06_5").estados["Q1"] == "SATURACION"
    assert caso("d06_0").estados == {"D1": "ON", "Q1": "CORTE"}


def test_uma_de3_06_b_tramos_y_contraste_con_mos():
    # la solución: Q en corte hasta VBEon = 0.7, activa después; el LED se apaga en 0.8
    car = caso("d06_car")
    assert car.mos_apartados == ("M1", "M2")
    assert car.rupturas == (F(7, 10), F(4, 5), F(5, 6))
    assert car.intervalos_con({"D1": "ON", "Q1": "CORTE"}) == ((0, F(7, 10)),)
    assert car.intervalos_con({"D1": "ON", "Q1": "ACTIVA"}) == ((F(7, 10), F(4, 5)),)
    # contraste con el circuito completo (MOS incluidos) en el punto medio de cada tramo.
    # Hasta 2026-12-14 el OP no lineal no resolvia el tramo [4/5, 5/6] (conmutacion
    # del CMOS con λ = 0) y quedaba «sin contrastar»; desde el arreglo del clamp
    # de vdsat (derivadas coherentes) y el sustrato L1 el OP lo resuelve y el
    # contraste cubre los tres tramos (suite por tercios 2026-12-15: [] sin contrastar).
    assert [c[2] for c in car.contraste_mos][:2] == ["coincide", "coincide"]
    assert [(c[0], c[1]) for c in car.sin_contrastar_mos] == []


def test_uma03_corchetes_declarados():
    # la frontera inferior (2.5 V) es el punto de pendiente infinita del CMOS simétrico con
    # λ = 0: justo por debajo el OP no converge, así que su corchete se queda más ancho que la
    # tolerancia y se declara; la superior (4 V) se afina hasta 1e-9
    r = caso("u03")
    (ci, cs), = r.corchetes
    assert ci[1] - ci[0] < F(1, 10**7) and cs[1] - cs[0] <= r.tolerancia
    assert r.fronteras_anchas == (ci,) and r.puntos_sin_resolver
    assert ci[0] <= F(5, 2) <= ci[1] and cs[0] <= 4 <= cs[1]   # las cifras oficiales, dentro


def test_un_solo_estado_salvo_frontera_simetrica():
    for k in ("u02", "u08", "u14", "u16_00", "u16_05", "u16_50", "u19_5", "u19_0", "d04", "d06_5",
              "d06_0", "d12_0", "d12_5"):
        s = caso(k)
        assert s.alternativas == 0 and not s.sin_resolver, k
    # 11: D1 y D2 en paralelo con la misma entrada; ON/OFF y OFF/ON dan la misma salida
    assert caso("u16_55").alternativas == 1
    # DE3-10 con Vi = 0: con el LED en OFF y M1 en corte el nodo flotaria, pero el
    # diodo de sustrato por defecto (IS=1e-14, fiel a ngspice desde 2026-12-15)
    # le da camino al nodo d: el estado ya se resuelve (sin_resolver vacio).
    assert len(caso("d10_0")[0].sin_resolver) == 0


def test_camino_no_lineal_declarado():
    assert caso("d04").no_lineal and caso("u02").no_lineal


def test_recuento():
    ids = {c[0] for c in CATALOGO}
    assert ids == {"UMA-03", "UMA-05", "UMA-02", "UMA-08", "UMA-14", "UMA-16", "UMA-18", "UMA-19", "UMA-DE3-04",
                   "UMA-DE3-06", "UMA-DE3-10", "UMA-DE3-12"}
    assert len(CATALOGO) == 51 and len(CATALOGO_FUNCION) == 2 and len(DISCREPANCIAS) == 2
    assert len(NO_SOPORTADOS) == 0 and len(EXCLUIDOS) == 1
