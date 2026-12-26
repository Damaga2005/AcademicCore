# SPDX-License-Identifier: MIT
"""CI-9.1 (ola 33): semiconductores en equilibrio y unión PN (§9.1, §9.2).

Oráculos, ninguno es el código del dominio:

- los **ejemplos numéricos del spec** (CI-DEV-01, CI-DEV-07, CI-DEV-08,
  E-DEV-2), que vienen del temario;
- **mpmath** a 40 cifras con las fórmulas escritas aquí (portadores, nivel
  de Fermi, unión gradual con su `V_bi` implícita por `findroot`, corriente
  de generación, temperatura de duplicación);
- un **conteo geométrico** distinto del del dominio para el cristal (átomos
  en un disco del plano dividido por su área; converge como 1/R);
- **ngspice** (``external``, en `test_circuits_ci9_1_ngspice.py`) para la
  capacidad de unión con la extrapolación de FC.

Las tolerancias se dicen en cada caso: los ejemplos del spec vienen con tres
cifras; los recálculos con mpmath, a 1e-25.
"""

from __future__ import annotations

import time
from decimal import Decimal

import pytest

from academic_core.domain.circuits.circuits import calc_dispositivos as cd
from academic_core.domain.circuits.circuits import dispositivos_ext as dx
from academic_core.domain.circuits.circuits import semiconductores as sc
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.fisica_semiconductores import (
    MATERIALES,
    calc_corriente_inversa,
    calc_cristal,
    calc_portadores,
    calc_union_perfil,
    diagrama_bandas,
    svg_bandas,
)

mp = pytest.importorskip("mpmath")
mp.mp.dps = 40

Q = mp.mpf("1.602176634e-19")
KB = mp.mpf("1.380649e-23")
EPS0 = mp.mpf("8.8541878128e-12")


def _m(x) -> mp.mpf:
    return mp.mpf(str(x))


def _rel(a, b) -> mp.mpf:
    return abs(_m(a) / _m(b) - 1)


# ---------------------------------------------------------------------------
# Ejemplos del spec (oráculo del temario)
# ---------------------------------------------------------------------------

def test_ci_dev_07_y_08_ejemplo_del_spec():
    """Na = 1e17, Nd = 1e16, ni = 1e10, A = 1e-4 cm² (§9.10)."""
    r0 = calc_union_perfil("abrupta", "1e17 cm-3", "1e16 cm-3", v="0 V",
                           area="1e-4 cm2", ni="1e10 cm-3")
    r5 = calc_union_perfil("abrupta", "1e17 cm-3", "1e16 cm-3", v="-5 V",
                           area="1e-4 cm2", ni="1e10 cm-3")
    assert r0.sello.ok and r5.sello.ok
    v0, v5 = r0.valor, r5.valor
    assert round(v0["Vbi"], 3) == Decimal("0.774")
    assert round(v0["W"] * Decimal("1e6"), 3) == Decimal("0.332")
    assert round(v0["Emax"] / 100 / Decimal("1e4"), 2) == Decimal("4.66")
    assert round(v5["W"] * Decimal("1e6"), 3) == Decimal("0.906")
    assert round(v0["Cj"] * Decimal("1e12"), 2) == Decimal("3.12")
    assert round(v5["Cj"] * Decimal("1e12"), 2) == Decimal("1.14")
    # Reparto (xn = 0,302 µm, xp = 0,030 µm) con la calculadora de CI-8.
    rx = dx.calc_union_pn("1e17 cm-3", "1e16 cm-3", "0 V", "1e-4 cm2", ni="1e10 cm-3")
    assert round(rx.valor["xn"] * Decimal("1e6"), 3) == Decimal("0.302")
    assert round(rx.valor["xp"] * Decimal("1e6"), 3) == Decimal("0.030")
    # Unilateral: razón 10, el criterio es > 10, así que no se aplica.
    assert v0["W_unilateral"] is None
    assert any("no es unilateral" in a for a in v0["avisos"])


def test_ci_dev_01_ejemplo_del_spec():
    r = calc_portadores("Si", "300 K", "0 cm-3", "1e16 cm-3", ni="1e10 cm-3")
    assert r.sello.ok
    assert _rel(r.valor["p_cm3"], 10 ** 16) < mp.mpf("1e-12")
    assert _rel(r.valor["n_cm3"], 10 ** 4) < mp.mpf("1e-12")
    assert r.valor["tipo"] == "P" and r.valor["aproximacion_valida"]


def test_e_dev_2_vbi_cambia_21_mv_con_ni():
    a = calc_union_perfil("abrupta", "1e17 cm-3", "1e16 cm-3", ni="1e10 cm-3")
    b = calc_union_perfil("abrupta", "1e17 cm-3", "1e16 cm-3", ni="1.5e10 cm-3")
    delta = a.valor["Vbi"] - b.valor["Vbi"]
    assert round(delta * 1000) == 21                    # 2·V_T·ln 1,5 = 20,96 mV


# ---------------------------------------------------------------------------
# Portadores y nivel de Fermi contra mpmath
# ---------------------------------------------------------------------------

def _portadores_mp(mat, t, nd, na, ni_ref=None, varshni=False, modelo="practica"):
    t = _m(t)
    kt = KB * t / Q
    m = MATERIALES[mat]

    def eg(tt):
        if not varshni:
            return _m(m.eg)
        e0, a, b = (_m(x) for x in m.varshni)
        return e0 - a * tt * tt / (tt + b)
    if modelo == "nc_nv":
        nc = _m(m.nc) * (t / 300) ** mp.mpf(1.5) * 10 ** 6
        nv = _m(m.nv) * (t / 300) ** mp.mpf(1.5) * 10 ** 6
        ni = mp.sqrt(nc * nv) * mp.exp(-eg(t) / (2 * kt))
    else:
        base = (_m(ni_ref) if ni_ref else _m(m.ni)) * 10 ** 6
        kt300 = KB * 300 / Q
        ni = base * (t / 300) ** mp.mpf(1.5) * mp.exp(-eg(t) / (2 * kt) + eg(mp.mpf(300)) / (2 * kt300))
    neto = (_m(nd) - _m(na)) * 10 ** 6
    # Raíz de la cuadrática por mpmath.findroot (no la fórmula cerrada).
    # Raíz positiva: se busca el mayoritario partiendo de |Nd − Na| (o n_i).
    if neto >= 0:
        n = mp.findroot(lambda x: x - ni * ni / x - neto, max(neto, ni))
        p = ni * ni / n
    else:
        p = mp.findroot(lambda x: x - ni * ni / x + neto, max(-neto, ni))
        n = ni * ni / p
    nc = _m(m.nc) * (t / 300) ** mp.mpf(1.5) * 10 ** 6
    return ni, n, p, kt * mp.log(n / ni), kt * mp.log(nc / n)


@pytest.mark.parametrize("mat,t,nd,na,varshni,modelo", [
    ("Si", "300", "1e15", "0", False, "practica"),
    ("Si", "300", "3e16", "1e16", False, "practica"),        # compensado
    ("Si", "500", "1e14", "0", True, "practica"),            # casi intrínseco
    ("Si", "350", "0", "1e17", True, "nc_nv"),
    ("Ge", "300", "1e13", "0", False, "practica"),           # razón < 100
    ("Ge", "320", "0", "5e15", True, "practica"),
    ("GaAs", "300", "1e15", "0", False, "practica"),
    ("GaAs", "400", "0", "1e16", True, "nc_nv"),
])
def test_portadores_contra_mpmath(mat, t, nd, na, varshni, modelo):
    r = calc_portadores(mat, f"{t} K", f"{nd} cm-3", f"{na} cm-3", modelo=modelo,
                        varshni=varshni)
    assert r.sello.ok, r.sello.detalle
    ni, n, p, ef, ec_ef = _portadores_mp(mat, t, nd, na, varshni=varshni, modelo=modelo)
    v = r.valor
    for a, b in ((v["ni"], ni), (v["n"], n), (v["p"], p), (v["EC_EF"], ec_ef)):
        assert _rel(a, b) < mp.mpf("1e-25"), (a, b)
    assert abs(_m(v["EF_Ei"]) - ef) < mp.mpf("1e-25")
    razon = abs(_m(nd) - _m(na)) * 10 ** 6 / ni
    assert v["aproximacion_valida"] is bool(razon >= 100)


def test_avisos_de_intrinseco_degenerado_y_temperatura():
    intrinseco = calc_portadores("Ge", "300 K", "1e13 cm-3", "0 cm-3")
    assert any("intrínseco" in a for a in intrinseco.valor["avisos"])
    degenerado = calc_portadores("GaAs", "300 K", "1e17 cm-3", "0 cm-3")
    # N_c(GaAs) = 4,7e17: E_C − E_F = kT·ln 4,7 ≈ 0,040 eV < 3kT.
    assert degenerado.valor["degenerado"]
    # (n = 1e17 + n_i²/1e17: la diferencia con ln 4,7 es ~1e-23 eV.)
    assert abs(_m(degenerado.valor["EC_EF"]) - KB * 300 / Q * mp.log(mp.mpf("4.7"))) < mp.mpf("1e-20")
    caliente = calc_portadores("Si", "500 K", "1e15 cm-3", "0 cm-3")
    assert any("450 K" in a for a in caliente.valor["avisos"])
    frio = calc_portadores("Si", "50 K", "1e15 cm-3", "0 cm-3")
    assert any("congelación" in a for a in frio.valor["avisos"])


def test_portadores_entradas_invalidas():
    with pytest.raises(EntradaInvalida):
        calc_portadores("Sn", "300 K")
    with pytest.raises(EntradaInvalida):
        calc_portadores("Si", "300 K", "1e16")              # E-DEV-9: sin unidad
    with pytest.raises(EntradaInvalida):
        calc_portadores("Si", "300 K", "-1 cm-3")
    with pytest.raises(EntradaInvalida):
        calc_portadores("Si", "300 K", ni="1e10 cm-3", modelo="nc_nv")
    with pytest.raises(EntradaInvalida):
        calc_portadores("Si", "0 K")


@pytest.mark.parametrize("nd,na", [("1e21", "0"), ("0", "3e22"), ("2e16", "1e16")])
def test_semiconductor_de_ci8_contra_mpmath(nd, na):
    """Regresión: su segundo camino era n·p = n_i² con p = n_i²/n (no podía
    fallar). Ahora es la bisección del nivel de Fermi; aquí, mpmath."""
    r = cd.calc_semiconductor(nd=nd, na=na)
    assert r.sello.ok and "bisección" in r.sello.detalle
    ni = _m(r.valor["ni"])
    neto = _m(nd) - _m(na)
    if neto >= 0:
        n = mp.findroot(lambda x: x - ni * ni / x - neto, max(neto, ni))
    else:
        n = ni * ni / mp.findroot(lambda x: x - ni * ni / x + neto, max(-neto, ni))
    assert _rel(r.valor["n"], n) < mp.mpf("1e-25")
    assert _rel(r.valor["p"], ni * ni / n) < mp.mpf("1e-25")


# ---------------------------------------------------------------------------
# Cristal: textbook y conteo geométrico independiente
# ---------------------------------------------------------------------------

#: Átomos por a² en una capa (Callister; Sze para el Si).
TEXTO = {
    ("sc", (1, 0, 0)): mp.mpf(1), ("sc", (1, 1, 0)): 1 / mp.sqrt(2),
    ("sc", (1, 1, 1)): 1 / mp.sqrt(3),
    ("bcc", (1, 0, 0)): mp.mpf(1), ("bcc", (1, 1, 0)): mp.sqrt(2),
    ("bcc", (1, 1, 1)): 1 / mp.sqrt(3),
    ("fcc", (1, 0, 0)): mp.mpf(2), ("fcc", (1, 1, 0)): mp.sqrt(2),
    ("fcc", (1, 1, 1)): 4 / mp.sqrt(3),
    ("diamante", (1, 0, 0)): mp.mpf(2), ("diamante", (1, 1, 0)): 2 * mp.sqrt(2),
    ("diamante", (1, 1, 1)): 4 / mp.sqrt(3),
}


@pytest.mark.parametrize("red,hkl", sorted(TEXTO))
def test_cristal_contra_el_libro(red, hkl):
    r = calc_cristal(red, *hkl, a="5.431 Å")
    assert r.sello.ok, r.sello.detalle
    a = mp.mpf("5.431e-10")
    assert _rel(r.valor["densidad_superficial"], TEXTO[(red, hkl)] / a ** 2) < mp.mpf("1e-30")


def test_silicio_valores_de_sze():
    a = "5.431 Å"
    assert round(calc_cristal("diamante", 1, 0, 0, a).valor["densidad_superficial_cm2"] / Decimal("1e14"), 2) == Decimal("6.78")
    assert round(calc_cristal("diamante", 1, 1, 0, a).valor["densidad_superficial_cm2"] / Decimal("1e14"), 2) == Decimal("9.59")
    assert round(calc_cristal("diamante", 1, 1, 1, a).valor["densidad_superficial_cm2"] / Decimal("1e14"), 2) == Decimal("7.83")
    # Sze da 5,00e22 cm⁻³ redondeado; 8/a³ con a = 5,431 Å es 4,994e22.
    assert _rel(calc_cristal("diamante", 1, 0, 0, a).valor["densidad_volumen_cm3"], mp.mpf("5e22")) < mp.mpf("0.002")


def _disco(red, hkl, radio):
    """Átomos del plano por el origen dentro de un disco de radio `radio`·a."""
    from fractions import Fraction
    bases = {
        "sc": [(0, 0, 0)], "bcc": [(0, 0, 0), (Fraction(1, 2),) * 3],
        "fcc": [(0, 0, 0), (Fraction(1, 2), Fraction(1, 2), 0), (Fraction(1, 2), 0, Fraction(1, 2)),
                (0, Fraction(1, 2), Fraction(1, 2))],
    }
    h, k, l = hkl
    n = mp.sqrt(h * h + k * k + l * l)
    cuenta = 0
    lim = int(radio) + 2
    for i in range(-lim, lim + 1):
        for j in range(-lim, lim + 1):
            for m in range(-lim, lim + 1):
                for b in bases[red]:
                    x, y, z = b[0] + i, b[1] + j, b[2] + m
                    if h * x + k * y + l * z != 0:
                        continue
                    if x * x + y * y + z * z <= radio * radio:
                        cuenta += 1
    return cuenta / (mp.pi * radio * radio)


@pytest.mark.parametrize("red,hkl", [("sc", (2, 1, 0)), ("bcc", (2, 1, 1)),
                                     ("fcc", (2, 1, 0)), ("fcc", (3, 1, 1)),
                                     ("bcc", (3, 1, 0))])
def test_cristal_alto_indice_contra_el_disco(red, hkl):
    r = calc_cristal(red, *hkl, a="1 nm")
    assert r.sello.ok, r.sello.detalle
    estimado = _disco(red, hkl, 9)                       # átomos por a²
    assert _rel(r.valor["densidad_superficial"] * Decimal("1e-18"), estimado) < mp.mpf("0.03")


def test_cristal_entradas_invalidas():
    # El diamante admite ya cualquier familia (ola 38); (200) sigue sin reducir.
    for args in [("hex", 1, 0, 0), ("sc", 0, 0, 0), ("sc", 2, 0, 0), ("diamante", 2, 0, 0)]:
        with pytest.raises(EntradaInvalida):
            calc_cristal(*args)
    with pytest.raises(EntradaInvalida):
        calc_cristal("sc", 1, 0, 0, a="5")                   # sin unidad


# ---------------------------------------------------------------------------
# Unión gradual, unilateral, FC y m
# ---------------------------------------------------------------------------

def test_union_gradual_contra_mpmath():
    a_cm4, v = mp.mpf("1e20"), mp.mpf(-2)
    r = calc_union_perfil("gradual", None, None, a="1e20 cm-4", v="-2 V",
                          area="1e-4 cm2", ni="1e10 cm-3")
    assert r.sello.ok, r.sello.detalle
    eps = mp.mpf("11.7") * EPS0
    ag, ni = a_cm4 * 10 ** 8, mp.mpf("1e16")
    vt = KB * 300 / Q

    def w(vbi, vv):
        return (12 * eps * (vbi - vv) / (Q * ag)) ** (mp.mpf(1) / 3)
    vbi = mp.findroot(lambda x: x - 2 * vt * mp.log(ag * w(x, 0) / (2 * ni)), mp.mpf("0.6"))
    assert abs(_m(r.valor["Vbi"]) - vbi) < mp.mpf("1e-25")
    assert _rel(r.valor["W"], w(vbi, v)) < mp.mpf("1e-25")
    assert _rel(r.valor["Emax"], Q * ag * w(vbi, v) ** 2 / (8 * eps)) < mp.mpf("1e-25")
    assert r.valor["m"] == Decimal(1) / 3 or abs(r.valor["m"] - Decimal(1) / 3) < Decimal("1e-40")


def test_union_unilateral_y_su_error():
    r = calc_union_perfil("abrupta", "1e18 cm-3", "1e15 cm-3", v="-1 V", ni="1e10 cm-3")
    assert r.sello.ok
    eps = mp.mpf("11.7") * EPS0
    vt = KB * 300 / Q
    vbi = vt * mp.log(mp.mpf("1e24") * mp.mpf("1e21") / mp.mpf("1e16") ** 2)
    w_exacta = mp.sqrt(2 * eps * (vbi + 1) * (1 / mp.mpf("1e24") + 1 / mp.mpf("1e21")) / Q)
    w_uni = mp.sqrt(2 * eps * (vbi + 1) / (Q * mp.mpf("1e21")))
    assert _rel(r.valor["W"], w_exacta) < mp.mpf("1e-25")
    assert _rel(r.valor["W_unilateral"], w_uni) < mp.mpf("1e-25")
    assert abs(_m(r.valor["error_unilateral"]) - abs(w_uni / w_exacta - 1)) < mp.mpf("1e-25")


@pytest.mark.parametrize("perfil,v", [("abrupta", "0.5"), ("abrupta", "0.7"),
                                      ("gradual", "0.4")])
def test_extrapolacion_fc_de_spice(perfil, v):
    kw = dict(a="1e20 cm-4") if perfil == "gradual" else {}
    r = calc_union_perfil(perfil, "1e17 cm-3", "1e16 cm-3", v=f"{v} V", fc="0.5",
                          ni="1e10 cm-3", **kw)
    assert r.sello.ok and r.valor["extrapolado"]
    vbi, m, cj0 = _m(r.valor["Vbi"]), _m(r.valor["m"]), _m(r.valor["Cj0"])
    fc = mp.mpf("0.5")
    esperado = cj0 / (1 - fc) ** (1 + m) * (1 - fc * (1 + m) + m * _m(v) / vbi)
    assert _rel(r.valor["Cj"], esperado) < mp.mpf("1e-25")
    # Continuidad en FC·V_bi con la ley de potencia.
    debajo = calc_union_perfil(perfil, "1e17 cm-3", "1e16 cm-3",
                               v=f"{_m(r.valor['Vbi']) * fc * (1 - mp.mpf('1e-12'))} V",
                               fc="0.5", ni="1e10 cm-3", **kw)
    assert not debajo.valor["extrapolado"]
    assert _rel(debajo.valor["Cj"], cj0 / (1 - fc) ** m) < mp.mpf("1e-10")


def test_e_dev_11_m_de_otro_perfil_se_avisa():
    r = calc_union_perfil("gradual", None, None, a="1e20 cm-4", m="0.5")
    assert any("E-DEV-11" in a for a in r.valor["avisos"])


@pytest.mark.perf
def test_la_union_gradual_baja_de_50_ms():
    """F13 (§19.3): la bisección de V_bi termina al agotar la precisión, no a 300 vueltas.

    El 2026-12-02, con 300 iteraciones fijas, la peor entrada de las pruebas (gradual con
    a = 1e20 cm⁻⁴) tardaba 54,7 ms en el equipo de referencia; ahora 33,8 ms. Mejor de 3.
    """
    kw = {"a": "1e20 cm-4", "m": "0.5"}
    mejor = float("inf")
    for _ in range(3):
        t0 = time.perf_counter()
        calc_union_perfil("gradual", None, None, **kw)
        mejor = min(mejor, time.perf_counter() - t0)
    assert mejor < 0.050, mejor


def test_union_entradas_invalidas():
    with pytest.raises(EntradaInvalida):
        calc_union_perfil("escalon")
    with pytest.raises(EntradaInvalida):
        calc_union_perfil("gradual", None, None)
    with pytest.raises(EntradaInvalida):
        calc_union_perfil("abrupta", fc="1.2")
    with pytest.raises(EntradaInvalida):
        calc_union_perfil("abrupta", na="0 cm-3")


# ---------------------------------------------------------------------------
# Corriente inversa, bandas y las calculadoras de CI-8 tocadas
# ---------------------------------------------------------------------------

def test_corriente_inversa_contra_mpmath():
    r = calc_corriente_inversa("1e-15 A", "1e17 cm-3", "1e16 cm-3", "5 V", "1e-4 cm2", "1e-6 s")
    assert r.sello.ok
    eps = mp.mpf("11.7") * EPS0
    vt = KB * 300 / Q
    na, nd, ni = mp.mpf("1e23"), mp.mpf("1e22"), mp.mpf("1e16")
    vbi = vt * mp.log(na * nd / ni ** 2)
    w = mp.sqrt(2 * eps * (vbi + 5) * (1 / na + 1 / nd) / Q)
    i_gen = Q * mp.mpf("1e-8") * ni * w / (2 * mp.mpf("1e-6"))
    assert _rel(r.valor["I_generacion"], i_gen) < mp.mpf("1e-25")
    assert r.valor["domina"] == "generación"
    # Crece con √(V_bi + V_R): no se satura (el aviso de no ideal).
    r2 = calc_corriente_inversa("1e-15 A", "1e17 cm-3", "1e16 cm-3", "20 V", "1e-4 cm2", "1e-6 s")
    assert _rel(r2.valor["I_generacion"] / r.valor["I_generacion"],
                mp.sqrt((vbi + 20) / (vbi + 5))) < mp.mpf("1e-25")


@pytest.mark.parametrize("v", ["0.4 V", "0 V", "-5 V"])
def test_diagrama_de_bandas(v):
    d = diagrama_bandas("1e17 cm-3", "1e16 cm-3", v, ni="1e10 cm-3")
    assert all(ok for _t, ok, _d in d.verificacion), d.verificacion
    vt = KB * 300 / Q
    vbi = vt * mp.log(mp.mpf("1e23") * mp.mpf("1e22") / mp.mpf("1e16") ** 2)
    assert abs((_m(d.ec[0]) - _m(d.ec[-1])) - (vbi - _m(v.split()[0]))) < mp.mpf("1e-25")
    # en directa el nivel de los electrones queda qV por encima del de los huecos, y a la distancia de E_C que pide N_d
    aplicada = _m(v.split()[0])
    assert abs(_m(d.efn[-1]) - _m(d.efp[0]) - aplicada) < mp.mpf("1e-25")
    assert abs((_m(d.ec[-1]) - _m(d.efn[-1])) - (_m(d.eg) / 2 - vt * mp.log(mp.mpf("1e22") / mp.mpf("1e16")))) < mp.mpf("1e-20")
    svg = svg_bandas(d)
    assert svg.startswith("<svg") and "E_F,n" in svg and "zona de carga espacial" in svg
    with pytest.raises(EntradaInvalida):
        diagrama_bandas("1e17 cm-3", "1e16 cm-3", "0.9 V", ni="1e10 cm-3")


def test_movilidad_de_minoritarios_depende_del_dopaje():
    """Regresión: en p-tipo, µ_n se evaluaba con n (minoritarios) ⇒ µ_máx."""
    r = dx.calc_resistencia_barra("1e18 cm-3", "p", "100 um", "10 um", "1 um")
    mn, mx, nref, a = (mp.mpf("68.5"), mp.mpf("1414"), mp.mpf("9.2e16"), mp.mpf("0.711"))
    esperado = mn + (mx - mn) / (1 + (mp.mpf("1e18") / nref) ** a)
    assert _rel(r.valor["mu_n_cm2"], esperado) < mp.mpf("1e-25")
    assert r.valor["mu_n_cm2"] < 400                       # no 1414


def test_temperatura_de_duplicacion_de_is():
    r = sc.calc_diodo_temperatura("1 mA", "1e-14 A", "300 K", "310 K")
    t1, xti, eg, n = mp.mpf(300), mp.mpf(3), mp.mpf("1.11"), mp.mpf(1)

    def ln_is(t):
        return xti / n * mp.log(t / t1) + eg * Q / (n * KB) * (1 / t1 - 1 / t)
    pendiente = mp.diff(ln_is, t1)
    assert _rel(r.valor["T_duplica_IS"], mp.log(2) / pendiente) < mp.mpf("1e-25")
    assert "empírica" in r.valor["aviso_regla"]


def test_capacidad_de_difusion_del_diodo_corto():
    r = dx.calc_capacidad_difusion(None, "1 mA", ancho_neutro="2 um", d="10 cm2/s",
                                   l_difusion="50 um")
    assert r.sello.ok and r.valor["regimen"] == "corto"
    tau_t = mp.mpf("2e-6") ** 2 / (2 * mp.mpf("1e-3"))
    assert _rel(r.valor["tauF"], tau_t) < mp.mpf("1e-25")
    largo = dx.calc_capacidad_difusion("1 us", "1 mA", ancho_neutro="80 um", d="10 cm2/s",
                                       l_difusion="50 um")
    assert largo.valor["regimen"] == "largo"
    with pytest.raises(EntradaInvalida):
        dx.calc_capacidad_difusion(None, "1 mA", ancho_neutro="80 um", d="10 cm2/s",
                                   l_difusion="50 um")
    with pytest.raises(EntradaInvalida):
        dx.calc_capacidad_difusion(None, "1 mA", ancho_neutro="2 um")


@pytest.mark.perf
def test_el_cristal_baja_de_50_ms():
    """F13 (§19.3): el conteo de nodos del plano usa enteros, no ~26 000 Fraction.

    El 2026-12-02, con una Fraction por cada nodo de la ventana en el bucle, la peor
    entrada de las pruebas (bcc (211) con a = 1 nm) tardaba 168 ms en el equipo de
    referencia; ahora 23 ms. Se toma el mejor de 3.
    """
    mejor = float("inf")
    for _ in range(3):
        t0 = time.perf_counter()
        calc_cristal("bcc", 2, 1, 1, "1 nm")
        mejor = min(mejor, time.perf_counter() - t0)
    assert mejor < 0.050, mejor
