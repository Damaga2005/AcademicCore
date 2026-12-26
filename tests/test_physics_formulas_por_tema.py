# SPDX-License-Identifier: MIT
"""Despejar en las fórmulas de un tema. Los valores esperados salen de cuentas escritas aquí, no del motor."""

from __future__ import annotations

import math

import pytest

from academic_core.application import physics_desk as P
from academic_core.domain.circuits.physics.contrato import ValidationError
from academic_core.domain.circuits.physics.formulas_por_tema import temas

OP = "despeje_de_formulas"
G, C, H, E, ME, NA = 6.6743e-11, 299792458.0, 6.62607015e-34, 1.602176634e-19, 9.1093837015e-31, 6.02214076e23


def halla(tema, **datos):
    letras = {v.letra: v.clave for v in temas()[tema].letras}
    s = P.solve(OP, {"tema": tema, **dict.fromkeys(letras.values()), **{letras[k]: x for k, x in datos.items()}}, tema)
    assert s.seal["id"] == "ok"
    por_clave = {r.key: r.value for r in s.rows}
    return {k: por_clave[c] for k, c in letras.items() if c in por_clave} | {k + "'": por_clave[c + "_2a"] for k, c in letras.items() if c + "_2a" in por_clave}


CASOS = [
    ("lente", dict(D=0.9, s=0.6), dict(f=0.2, M=-0.5)),
    ("campo_que_se_apaga", dict(N=100, B0=0.3, S=2e-3, tau=2, t=4), dict(e=100 * 0.3 * 2e-3 / 2 * math.exp(-2))),
    ("sonidos_iguales", dict(b1=80, r1=5, r=5, b=90), dict(N=10)),
    ("orbita_eliptica", dict(rp=7e6, ra=9e6, M=5.9722e24), dict(a=8e6, T=2 * math.pi * math.sqrt(8e6**3 / (G * 5.9722e24)))),
    ("lente", dict(D=4, M=-3), dict(s=1, si=3, f=0.75)),
    ("dos_lentes", dict(f1=0.1, f2=0.05, L=0.3, s1=0.2, y=0.01), dict(i1=0.2, s2=0.1, i2=0.1, y1=-0.01, y2=0.01, M=1)),
    ("campo_alterno", dict(N=10, B=0.2, S=0.01, f=50, R=4), dict(E=2 * math.pi, Im=math.pi / 2)),
    ("alternador", dict(N=10, B=0.2, S=0.01, f=50, R=4), dict(E=2 * math.pi, Im=math.pi / 2)),
    ("dos_luces", dict(l1=400, V1=1.1, l2=500, V2=0.48), dict(h=E * 0.62 / (C / 400e-9 - C / 500e-9))),
    ("actividad", dict(m=1e-6, Mm=226, T=5.05e10), dict(N=1e-3 / 226 * NA, A=math.log(2) / 5.05e10 * 1e-3 / 226 * NA)),
    ("orbita", dict(M=6e24, R=6.4e6, h=6e5, m=100), dict(Ep=-G * 6e26 / 7e6, Ec=G * 3e26 / 7e6, Eo=G * 6e26 * (1 / 6.4e6 - 1 / 14e6), Ee=G * 3e26 / 7e6)),
    ("solenoide", dict(N=1000, L=0.5, r=0.05, I=2), dict(B=4e-7 * math.pi * 4000, F=1000 * 4e-7 * math.pi * 4000 * math.pi * 0.0025)),
    ("angulo_limite", dict(n1=1.5, n2=1, h=2), dict(R=2 * math.tan(math.asin(1 / 1.5)))),
    ("haz_de_fotones", dict(P=2, lam=500, t=10), dict(Et=20, n=2 / (H * C / 500e-9))),
    ("mru", dict(v=20, d=1000), dict(t=50)),
    ("mrua", dict(v0=25, v=0, a=-5), dict(t=5, s=62.5)),
    ("mrua", dict(v0=20, a=0, s=30), dict(v=20, t=1.5)),
    ("caida", dict(v0=0, h=80, g=9.8), dict(t=math.sqrt(160 / 9.8), v=math.sqrt(2 * 9.8 * 80))),
    ("subida", dict(v0=15, g=9.8), dict(H=225 / 19.6, tv=30 / 9.8)),
    ("circular", dict(r=0.3, f=2), dict(w=4 * math.pi, v=1.2 * math.pi, ac=0.3 * (4 * math.pi) ** 2)),
    ("choque_pegados", dict(m1=2, v1=3, m2=4, v2=0), dict(v=1, dE=6)),
    ("rozamiento", dict(m=20, F=100, mu=0.3, g=9.8), dict(Fr=58.8, a=2.06)),
    ("muelle", dict(k=200, m=0.5), dict(T=2 * math.pi / 20, w=20)),
    ("pendulo", dict(T=2, g=9.8), dict(L=9.8 / math.pi**2)),
    ("orbita", dict(h=400e3, M=5.9722e24, R=6.371e6), dict(v=math.sqrt(G * 5.9722e24 / 6.771e6), T=2 * math.pi * math.sqrt(6.771e6**3 / (G * 5.9722e24)))),
    ("planeta", dict(M=6.42e23, R=3.39e6), dict(g=G * 6.42e23 / 3.39e6**2, ve=math.sqrt(2 * G * 6.42e23 / 3.39e6))),
    ("coulomb", dict(q1=2e-6, q2=-3e-6, d=0.1), dict(F=-8.9875517923e9 * 6e-12 / 0.01)),
    ("ohm", dict(P=60, V=230), dict(I=60 / 230, R=230**2 / 60)),
    ("pila", dict(eps=12, I=2, V=11), dict(ri=0.5, R=5.5)),
    ("giro_magnetico", dict(q=E, m=ME, B=0.01, r=0.05), dict(v=E * 0.01 * 0.05 / ME)),
    ("transformador", dict(V1=230, N1=1000, N2=50), dict(V2=11.5)),
    ("fotoelectrico", dict(W=2.28, lam=400), dict(Ec=H * C / 400e-9 / E - 2.28)),
    ("broglie", dict(m=ME, v=1e6), dict(lam=H / (ME * 1e6))),
    ("relatividad", dict(b=0.8, L0=100), dict(L=60, ga=5 / 3)),
    ("radiactividad", dict(x=0.25, T=5730), dict(t=11460)),
    ("calor", dict(m=2, ce=4180, T1=20, T2=80), dict(Q=2 * 4180 * 60, dT=60)),
    ("gas", dict(p=101325, V=0.01, T=300), dict(n=1013.25 / (8.31446261815324 * 300), N=1013.25 / (8.31446261815324 * 300) * NA)),
    ("gas_misma_temperatura", dict(p1=1e5, V1=5, V2=2), dict(p2=2.5e5)),
    ("gas_misma_presion", dict(V1=2, T1=300, T2=450), dict(V2=3)),
    ("gas_mismo_volumen", dict(p1=2e5, T1=300, T2=330), dict(p2=2.2e5)),
    ("horizontal", dict(v0=10, d=20, g=9.8), dict(t=2, h=19.6, vy=19.6)),
    ("plano_inclinado", dict(al=30, a=2.9, g=9.8, m=2), dict(mu=2 / (9.8 * math.cos(math.pi / 6)), Fr=4)),
    ("lente", dict(P=4, s=0.5, y=0.01), dict(f=0.25, si=0.5, M=-1, yi=-0.01)),
    ("doppler", dict(f=500, fo=550, vo=0, v=340), dict(vs=340 / 11)),
    ("induccion_de_a", dict(N=100, B1=0.3, B2=-0.3, S=0.01, t=0.2, R=5), dict(E=3, I=0.6)),
    ("choque_elastico", dict(m1=2, v1=5, m2=3, v2=0), dict(w1=-1, w2=4)),
    ("carnot", dict(Tc=600, Tf=300, Qc=1000), dict(eta=0.5, W=500, Qf=500)),
]


@pytest.mark.parametrize("tema, datos, sale", CASOS, ids=[f"{c[0]}-{'-'.join(c[1])}" for c in CASOS])
def test_se_halla_lo_que_falta(tema, datos, sale):
    v = halla(tema, **datos)
    assert {k: v[k] for k in sale} == {k: pytest.approx(x, rel=1e-6) for k, x in sale.items()}


@pytest.mark.parametrize("tema", sorted(temas()))
def test_los_datos_de_cada_ejemplo_vuelven_a_salir(tema):
    """Con el ejemplo resuelto, se quita cada dato y se dan los demás: tiene que salir el que había (o una de sus dos soluciones)."""
    t = temas()[tema]
    claves = {v.clave: v.letra for v in t.letras}
    dados = {claves[k]: x for k, x in t.ejemplo.items()}
    todo = dados | {k: x for k, x in halla(tema, **dados).items() if not k.endswith("'")}
    for falta in dados:
        v = halla(tema, **{k: x for k, x in todo.items() if k != falta and k not in dados} | {k: x for k, x in dados.items() if k != falta})
        if falta in v:                                      # una letra que no manda en lo demás no se puede recuperar
            assert any(w == pytest.approx(todo[falta], rel=1e-4, abs=1e-6) for w in (v[falta], v.get(falta + "'", math.nan))), (falta, v)


def test_dos_soluciones():
    v = halla("parabolico", v0=20, R=30, g=9.8)
    a = math.degrees(math.asin(30 * 9.8 / 400)) / 2
    assert (v["al"], v["al'"]) == (pytest.approx(a), pytest.approx(90 - a))
    v = halla("mrua", v0=20, a=-9.8, s=10)
    d = math.sqrt(400 - 2 * 9.8 * 10)
    assert (v["t"], v["t'"], v["v"], v["v'"]) == tuple(pytest.approx(x) for x in ((20 - d) / 9.8, (20 + d) / 9.8, d, -d))


@pytest.mark.parametrize("tema, datos, dice", [
    ("mrua", dict(v0=20, a=-9.8, s=30), "ningún valor de tiempo"),                # más arriba de donde llega
    ("mrua", dict(v0=0, v=0, s=30), "no hay solución"),
    ("parabolico", dict(v0=20, R=60, g=9.8), "ningún valor de ángulo"),
    ("ohm", dict(P=60, R=20, V=230), "no se cumple P = V²/R"),
    ("carnot", dict(Tc=300, Tf=500), "entre 0 y 1"),
    ("fotoelectrico", dict(lam=700, W=2.28), "no puede ser negativo"),
    ("relatividad", dict(t0=2, t=1), "1 o más"),
    ("coulomb", dict(F=-1, q1=1e-6, q2=1e-6), "ningún valor de distancia"),
    ("mrua", dict(v0=0), "no se puede hallar nada"),
    ("giro_magnetico", dict(q=E, m=1.67e-27, U=1e12, B=1), "mayor que la de la luz"),
])
def test_lo_imposible_y_lo_que_no_basta_se_dice(tema, datos, dice):
    with pytest.raises(ValidationError, match=dice.replace("²", ".")):
        halla(tema, **datos)


def test_una_casilla_vacia_es_un_dato_que_no_se_sabe():
    base = P.datos(OP, "mrua")
    entrada = P.read(OP, base, {"velocidad_inicial_m_s": "72 km/h", "velocidad_final_m_s": "0", "aceleracion_m_s2": "-2", "tiempo_s": "", "espacio_m": ""})
    assert entrada["tiempo_s"] is None and entrada["velocidad_inicial_m_s"] == pytest.approx(20)
    v = {r.key: r.value for r in P.solve(OP, entrada, "mrua").rows}
    assert (v["tiempo_s"], v["espacio_m"]) == (pytest.approx(10), pytest.approx(100))


def test_lo_que_se_pide_sale_primero():
    letras = {v.letra: v.clave for v in temas()["ohm"].letras}
    s = P.solve(OP, {"tema": "ohm", **dict.fromkeys(letras.values()), letras["P"]: 60.0, letras["V"]: 230.0, "pide": letras["R"]}, "ohm")
    assert next(r for r in s.rows if not r.given).key == letras["R"]



@pytest.mark.parametrize("tema, datos", [("lente", dict(f=0.1, s=0.1)), ("dos_lentes", dict(f1=0.1, f2=0.2, L=0.5, s1=0.15))])       # la segunda: 1/0,2 − 1/0,19999999999999996
def test_una_imagen_en_el_infinito_se_dice(tema, datos):
    with pytest.raises(ValidationError, match="infinito"):
        halla(tema, **datos)


def test_si_los_datos_se_contradicen_se_dice_cual_sobra():
    with pytest.raises(ValidationError, match="Los datos se contradicen: sale si se deja en blanco .*«periodo»"):
        halla("alternador", N=1, B=0.2, S=0.01, w=60, T=0.5)


def test_el_flujo_y_la_fuerza_electromotriz_segun_el_tiempo():
    letras = {v.letra: v.clave for v in temas()["alternador"].letras}
    s = P.solve(OP, {"tema": "alternador", **dict.fromkeys(letras.values()), letras["N"]: 10, letras["B"]: 0.2, letras["S"]: 0.01, letras["f"]: 50}, "alternador")
    texto = {r.key: r.text for r in s.rows}
    assert texto["flujo_segun_el_tiempo"] == "Φ(t) = 0,002·cos(100π·t) Wb" and texto["fem_segun_el_tiempo"].startswith("ε(t) = 6,283·sen(100π·t) V")


def test_un_cero_sale_como_cero():
    assert halla("alternador", N=1, B=0.2, S=0.04, f=2, t=1)["e"] == 0
