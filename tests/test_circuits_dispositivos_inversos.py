# SPDX-License-Identifier: MIT
"""Calculadoras de dispositivos del 2026-12-10: exceso de portadores, diseño de JFET, ajuste
de diodo por dos puntos, cargas del MOS sin μ y unidades compuestas de ``_num``.
Oráculos: datos sintéticos de parámetros conocidos, ida y vuelta con la calculadora
directa, fórmulas cerradas y límites."""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.domain.circuits.circuits import calc_dispositivos as D
from academic_core.domain.circuits.circuits import calc_dispositivos_fisica as P
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida


def test_exceso_limites_y_rechazos():
    r = D.calc_exceso_portadores("1e18", "1e-6", t="0 s")       # t = 0: aún no ha decaído
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-exceso-portadores
    assert r.valor["exceso"] == Decimal("1e12") == r.valor["exceso_t"]
    assert D.calc_exceso_portadores("0", "1e-6").valor["exceso"] == 0
    # alta inyección: exceso comparable a los mayoritarios → se avisa
    alta = D.calc_exceso_portadores("1e26", "1e-4", na="1e20", ni="1e16")
    assert alta.valor["baja_inyeccion"] is False
    for kw in ({"g": "-1", "tau": "1 s"}, {"g": "1", "tau": "0 s"},
               {"g": "1", "tau": "1 s", "t": "-1 s"}, {"g": "1 furlong", "tau": "1 s"}):
        with pytest.raises(EntradaInvalida):
            D.calc_exceso_portadores(**kw)


def test_exceso_decae_una_e_por_tau():
    r = D.calc_exceso_portadores("1e20", "2 us", t="2 us")
    assert abs(r.valor["exceso_t"] * Decimal(1).exp() - r.valor["exceso"]) <= r.valor["exceso"] * Decimal("1e-30")


def test_jfet_diseno_ida_y_vuelta_y_limites():
    # el diseño, metido en el punto Q directo, da la ID pedida y la VD pedida
    for frac in ("1/4", "1/2", "9/10"):
        d = D.calc_jfet_diseno("10 mA", "4 V", "15 V", "10 V", fraccion_idss=frac)
        q = D.calc_jfet("10 mA", "4 V", str(d.valor["RS"]), str(d.valor["RD"]), "15 V")
        assert abs(q.valor["ID"] - d.valor["ID"]) <= d.valor["ID"] * Decimal("1e-20")
        assert abs(15 - q.valor["ID"] * d.valor["RD"] - 10) <= Decimal("1e-20")
    # VP con su signo de canal N o en módulo: lo mismo
    a = D.calc_jfet_diseno("10 mA", "-4 V", "15 V", "10 V", id_="5 mA")
    b = D.calc_jfet_diseno("10 mA", "4 V", "15 V", "10 V", id_="5 mA")
    assert a.valor == b.valor
    # ID = IDSS: VGS = 0 y RS = 0
    z = D.calc_jfet_diseno("10 mA", "4 V", "15 V", "10 V", fraccion_idss="1")
    assert z.valor["VGS"] == 0 and z.valor["RS"] == 0
    for kw in ({"id_": "11 mA"}, {"id_": "0 A"}, {}, {"id_": "5 mA", "fraccion_idss": "1/2"}):
        with pytest.raises(EntradaInvalida):
            D.calc_jfet_diseno("10 mA", "4 V", "15 V", "10 V", **kw)
    with pytest.raises(EntradaInvalida):                       # VD por debajo de VS
        D.calc_jfet_diseno("10 mA", "4 V", "15 V", "0.1 V", id_="5 mA")


def test_diodo_ajuste_recupera_parametros_conocidos():
    # puntos generados con m = 2 e I0 = 1 nA (VT = 25 mV) con el «−1»: el ajuste los recupera
    m0, i00, vt = Decimal(2), Decimal("1e-9"), Decimal("0.025")
    i = lambda v: i00 * ((Decimal(v) / (m0 * vt)).exp() - 1)          # noqa: E731
    r = D.calc_diodo_ajuste(str(i("0.5")), "0.5 V", str(i("0.8")), "0.8 V", "25 mV")
    # (los puntos van con 28 cifras, el contexto por defecto: el error del ajuste es de ese orden)
    assert abs(r.valor["m"] - m0) < Decimal("1e-25") and abs(r.valor["I0"] - i00) < i00 * Decimal("1e-23")
    # despreciando el «−1» la m es aproximada pero muy cercana en directa
    r2 = D.calc_diodo_ajuste(str(i("0.5")), "0.5 V", str(i("0.8")), "0.8 V", "25 mV",
                             despreciar_uno=True)
    assert abs(r2.valor["m"] - m0) < Decimal("1e-3")
    # la recta pasa por los dos puntos
    assert abs(r.valor["Vgamma"] + r.valor["Rf"] * i("0.8") - Decimal("0.8")) < Decimal("1e-25")
    for args in (("1 mA", "0.7 V", "1 mA", "0.8 V"), ("2 mA", "0.7 V", "1 mA", "0.8 V"),
                 ("1 mA", "0.8 V", "2 mA", "0.7 V"), ("0 A", "0.7 V", "1 mA", "0.8 V")):
        with pytest.raises(EntradaInvalida):
            D.calc_diodo_ajuste(*args)


def test_mos_canal_sin_mu_y_con_vds_sat():
    con = P.calc_mos_canal("3.5e-3", "50 um", "10 um", "0.05", "6 V", "2.5 V", vt="1 V")
    assert con.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-mos-canal
    sin = P.calc_mos_canal("3.5e-3", "50 um", "10 um", None, "6 V", "2.5 V", vt="1 V")
    sat = P.calc_mos_canal("3.5e-3", "50 um", "10 um", None, None, "2.5 V", vt="1 V", vds_sat="5 V")
    for k in ("Qn0", "QnL", "qN0", "qNL", "region"):
        assert con.valor[k] == sin.valor[k] == sat.valor[k]
    assert sin.valor["qN0"] == -Decimal("3.5e-3") * 5 and "ID" not in sin.valor
    # en saturación la carga en el drenador es 0
    assert P.calc_mos_canal("3.5e-3", "1 um", "1 um", None, "2 V", "5 V", vt="1 V").valor["qNL"] == 0
    with pytest.raises(EntradaInvalida):            # sin μ no se despeja Vt desde ID
        P.calc_mos_canal("3.5e-3", "1 um", "1 um", None, "2 V", "5 V", id_="1 mA")
    with pytest.raises(EntradaInvalida):            # VGS y VDS,sat a la vez
        P.calc_mos_canal("3.5e-3", "1 um", "1 um", None, "2 V", "5 V", vt="1 V", vds_sat="1 V")


def test_unidades_compuestas_de_num():
    assert D._num("1e10 cm^-3", "x (m⁻³)") == D._num("1e16", "x (m⁻³)") == D._num("1e10cm⁻³", "x (m⁻³)")
    assert D._num("3.5e-13 F/cm", "x (F/m)") == Decimal("3.5e-11")
    assert D._num("1350 cm^2/(V*s)", "x (m²/V·s)") == D._num("1350 cm²/V·s", "x (m²/V·s)") == Decimal("0.135")
    assert D._num("1e12 cm^-3s^-1", "x (m⁻³s⁻¹)") == D._num("1e12 cm-3s-1", "x (m⁻³s⁻¹)") == Decimal("1e18")
    assert D._num("1,5e16 cm-3", "x (m⁻³)") == Decimal("1.5e22")
    with pytest.raises(EntradaInvalida):
        D._num("3 furlong", "x")


def test_cada_dato_solo_admite_unidades_de_su_magnitud():
    """Hasta 2026-12-23 una concentración en cm²/s o una β en cm⁻³ se calculaban sin avisar."""
    for texto, que in (("1e16 cm2/s", "Nd (m⁻³)"), ("1e16 F/cm", "Nd (m⁻³)"), ("100 cm-3", "beta"), ("1 cm-3", "x")):
        with pytest.raises(EntradaInvalida):
            D._num(texto, que)
    with pytest.raises(EntradaInvalida, match="no es de esa magnitud"):
        D.calc_semiconductor(nd="1e16 cm2/s")
    with pytest.raises(EntradaInvalida):
        D.calc_bjt_ps("1 mA", beta="100 cm-3")


# ---------------------------------------------------------------- BJT: componentes con anchuras finitas
def _bjt(tipo="pnp", **kw):
    base = dict(ne="1e18 cm-3", nb="1e15 cm-3", nc="1e16 cm-3", we="3 um", wb="2 um", wc="200 um",
                de="5 cm2/s", db="7 cm2/s", dc="6 cm2/s", le="0.3 um", lb="50 um", lc="20 um")
    base.update(kw)
    return P.calc_bjt_componentes(tipo, base.pop("ne"), base.pop("nb"), base.pop("nc"), base.pop("we"),
                                  base.pop("wb"), base.pop("wc"), base.pop("de"), base.pop("db"),
                                  base.pop("dc"), base.pop("le"), base.pop("lb"), base.pop("lc"),
                                  ni="1.5e10 cm-3", vt="25 mV", **base)


def test_bjt_componentes_identidades_y_sello():
    r = _bjt(v_eb="0.6 V")
    v = {k: float(x) for k, x in r.valor.items()}
    assert r.sello.veredicto == "verificado"
    assert v["alfa"] == pytest.approx(v["gamma"] * v["alfa_T"], rel=1e-15)
    assert v["beta"] == pytest.approx(v["alfa"] / (1 - v["alfa"]), rel=1e-12)
    assert v["J_E"] + v["J_B"] + v["J_C"] == pytest.approx(0, abs=1e-9 * v["J_E"])
    # pnp: la corriente entra por el emisor y sale por base y colector
    assert v["J_E"] > 0 and v["J_B"] < 0 and v["J_C"] < 0 and v["I_C0"] < 0
    # el I_CBO de Ebers–Moll añade la contribución de la base: es mayor en módulo
    assert abs(v["I_CBO_EM"]) > abs(v["I_C0"])


def test_bjt_componentes_npn_es_el_espejo_del_pnp():
    a, b = _bjt("pnp", v_eb="0.6 V").valor, _bjt("npn", v_eb="0.6 V").valor
    for k in ("gamma", "alfa_T", "alfa", "beta"):
        assert a[k] == b[k]
    for k in ("I_C0", "I_CBO_EM", "J_E", "J_B", "J_C"):
        assert a[k] + b[k] == 0


def test_bjt_componentes_limite_de_regiones_cortas_coincide_con_base_corta():
    # oráculo independiente: con L ≫ w el β debe tender a 1/δ_E de calc_bjt_base_corta
    r = _bjt(le="1 m", lb="1 m", lc="1 m")
    # base_corta es npn: D_e es la del minoritario de la base (aquí huecos, 7) y D_h la del emisor (5)
    rc = P.calc_bjt_base_corta("1e18 cm-3", "1e15 cm-3", "1e16 cm-3", "3 um", "2 um", "7 cm2/s", "5 cm2/s",
                               ni="1.5e10 cm-3", vt="25 mV")
    assert rc.sello.veredicto == "verificado"
    assert float(r.valor["alfa_T"]) == pytest.approx(1, abs=1e-9)
    assert float(r.valor["beta"]) == pytest.approx(float(rc.valor["beta_F"]), rel=1e-6)


def test_bjt_componentes_base_larga_hunde_el_transporte():
    assert float(_bjt(wb="200 um").valor["alfa_T"]) < 0.2
    assert float(_bjt(wb="0.01 um").valor["alfa_T"]) == pytest.approx(1, abs=1e-7)


def test_bjt_componentes_sin_tension_no_da_componentes():
    v = _bjt().valor
    assert v["J_E"] is None and v["J_C"] is None and v["gamma"] is not None


@pytest.mark.parametrize("kw", [dict(nb="0 cm-3"), dict(lb="-1 um"), dict(wc="0 um")])
def test_bjt_componentes_rechaza_no_positivos(kw):
    with pytest.raises(EntradaInvalida):
        _bjt(**kw)


def test_bjt_componentes_rechaza_tipo():
    with pytest.raises(EntradaInvalida):
        _bjt("pmos")


# ---------------------------------------------- calc_is_diodo con τ y fracción; calc_union_perfil con n_i²
def test_is_diodo_con_tau_igual_que_con_la_longitud_de_otra_calculadora():
    from academic_core.domain.circuits.circuits import dispositivos_ext as dx
    from academic_core.domain.circuits.circuits import semiconductores as sc
    ln = sc.calc_difusion_minoritarios("6 cm2/s", "0.5 ms", "0 cm-3", ["0 m"]).valor["L"]
    lp = sc.calc_difusion_minoritarios("15 cm2/s", "50 us", "0 cm-3", ["0 m"]).valor["L"]
    a = dx.calc_is_diodo("6 cm2/s", "15 cm2/s", f"{ln} m", f"{lp} m", "1e18 cm-3", "1e14 cm-3", "0.5 cm2",
                         ni="1.5e10 cm-3", vt="25 mV")
    b = dx.calc_is_diodo("6 cm2/s", "15 cm2/s", None, None, "1e18 cm-3", "1e14 cm-3", "0.5 cm2",
                         ni="1.5e10 cm-3", vt="25 mV", tau_n="0.5 ms", tau_p="50 us")
    assert b.sello.veredicto == "verificado"
    assert float(b.valor["IS"]) == pytest.approx(float(a.valor["IS"]), rel=1e-12)


def test_is_diodo_fraccion_de_electrones():
    from academic_core.domain.circuits.circuits import dispositivos_ext as dx
    sim = dx.calc_is_diodo("10 cm2/s", "10 cm2/s", "10 um", "10 um", "1e16 cm-3", "1e16 cm-3", "1e-4 cm2")
    assert float(sim.valor["fraccion_electrones"]) == pytest.approx(0.5, rel=1e-15)
    # p⁺n: casi toda la corriente son huecos inyectados en la zona n
    pn = dx.calc_is_diodo("10 cm2/s", "10 cm2/s", "10 um", "10 um", "1e19 cm-3", "1e15 cm-3", "1e-4 cm2")
    assert float(pn.valor["fraccion_electrones"]) == pytest.approx(1e15 / (1e19 + 1e15), rel=1e-12)


def test_is_diodo_a_cero_voltios_no_revienta():
    from academic_core.domain.circuits.circuits import dispositivos_ext as dx
    r = dx.calc_is_diodo("10 cm2/s", "10 cm2/s", "10 um", "10 um", "1e16 cm-3", "1e16 cm-3", "1e-4 cm2", v="0 V")
    assert r.sello.veredicto == "verificado" and r.valor["I"] == 0


@pytest.mark.parametrize("ln, tau_n", [("10 um", "1 us"), (None, None)])
def test_is_diodo_exige_longitud_o_vida_media_una_sola(ln, tau_n):
    from academic_core.domain.circuits.circuits import dispositivos_ext as dx
    with pytest.raises(EntradaInvalida):
        dx.calc_is_diodo("10 cm2/s", "10 cm2/s", ln, "10 um", "1e16 cm-3", "1e16 cm-3", "1e-4 cm2", tau_n=tau_n)


def test_union_perfil_con_ni_al_cuadrado():
    from academic_core.domain.circuits.circuits.fisica_semiconductores import calc_union_perfil
    a = calc_union_perfil("abrupta", na="1e16 cm-3", nd="1e17 cm-3", ni="1e10 cm-3")
    for txt in ("1e20 cm-6", "1e20 cm^-6", "1e32 m-6"):
        b = calc_union_perfil("abrupta", na="1e16 cm-3", nd="1e17 cm-3", ni2=txt)
        assert float(b.valor["Vbi"]) == pytest.approx(float(a.valor["Vbi"]), rel=1e-15)


@pytest.mark.parametrize("kw", [dict(ni2="1e20"), dict(ni2="-1e20 cm-6"), dict(ni2="1e20 cm-6", ni="2e10 cm-3")])
def test_union_perfil_rechaza_ni2_mal_dado(kw):
    from academic_core.domain.circuits.circuits.fisica_semiconductores import calc_union_perfil
    with pytest.raises(EntradaInvalida):
        calc_union_perfil("abrupta", na="1e16 cm-3", nd="1e17 cm-3", **kw)


# ---------------------------------------------------------------- BJT desde el diagrama de Gummel
def _gummel(**kw):
    base = dict(ic="9.25 mA", ib="92.5 uA", vbe="0.7 V", ae="1e-4 cm2", we="0.25 um", wb="0.5 um",
                de="20 cm2/s", dh="10 cm2/s")
    extra = {k: kw.pop(k) for k in list(kw) if k not in base}
    base.update(kw)
    return P.calc_bjt_gummel(*base.values(), **extra)


def test_gummel_ida_y_vuelta_con_la_calculadora_directa():
    # dopados conocidos → i_C, i_B por la física directa (con base_corta para β) → la inversa los recupera
    nde, nab = Decimal("3e24"), Decimal("2e22")          # m⁻³
    d = P.calc_bjt_base_corta(f"{nde} m-3", f"{nab} m-3", "1e16 cm-3", "0.3 um", "0.4 um", "25 cm2/s",
                              "8 cm2/s", vbe="0.65 V")
    beta = d.valor["beta_F"]
    from academic_core.domain.circuits.circuits.calc_dispositivos import Q_C
    ic = Q_C * Decimal("1e-8") * Decimal("25e-4") * d.valor["n_B0"] / Decimal("0.4e-6")
    r = P.calc_bjt_gummel(f"{ic} A", f"{ic / beta} A", "0.65 V", "1e-4 cm2", "0.3 um", "0.4 um",
                          "25 cm2/s", "8 cm2/s")
    assert r.sello.veredicto == "verificado"
    assert float(r.valor["NAB"]) == pytest.approx(float(nab), rel=1e-12)
    assert float(r.valor["NDE"]) == pytest.approx(float(nde), rel=1e-12)


def test_gummel_con_recombinacion_en_la_base():
    r = _gummel(tau_min="1 us")
    v = {k: float(x) for k, x in r.valor.items() if x is not None}
    assert v["delta_B"] == pytest.approx((0.5e-6) ** 2 / (2 * 20e-4 * 1e-6), rel=1e-12)
    assert v["delta_E"] + v["delta_B"] == pytest.approx(1 / v["beta_F"], rel=1e-12)
    assert r.sello.veredicto == "verificado"


def test_gummel_rechaza_recombinacion_incompatible():
    with pytest.raises(EntradaInvalida):
        _gummel(tau_min="1 ps")          # δ_B ≫ 1/β


@pytest.mark.parametrize("kw", [dict(ib="0 A"), dict(vbe="-0.1 V"), dict(wb="0 um"), dict(tau_min="0 s")])
def test_gummel_rechaza_no_positivos(kw):
    with pytest.raises(EntradaInvalida):
        _gummel(**kw)


# ---------------------------------------------------------------- fotorresistencia intrínseca
def _foto(**kw):
    return P.calc_fotorresistencia("2 mm", "1 mm2", "1e10 cm^-3", "1400 cm^2/(V*s)", "450 cm^2/(V*s)",
                                   "1 us", kw.pop("g", "1e20 cm^-3s^-1"), **kw)


def test_foto_tau_no_depende_de_la_inyeccion():
    # baja y alta inyección: en el intrínseco U = δ/(2τ0) exacta; el sello integra la U completa
    for g in ("1e10 cm^-3s^-1", "1e20 cm^-3s^-1", "1e26 cm^-3s^-1"):
        r = _foto(g=g)
        assert r.sello.veredicto == "verificado"
        assert float(r.valor["tau"]) == pytest.approx(2e-6, rel=1e-15)


def test_foto_resistencias_y_limites():
    v = {k: x for k, x in _foto(t="0 s").valor.items()}
    from academic_core.domain.circuits.circuits.calc_dispositivos import Q_C
    ro = Decimal("2e-3") / (Q_C * Decimal("1e16") * Decimal("0.185") * Decimal("1e-6"))
    assert float(v["R_oscuridad"]) == pytest.approx(float(ro), rel=1e-15)
    assert v["R_t"] == v["R_iluminada"]                     # t = 0: aún iluminada
    lejos = _foto(t_sobre_tau="200").valor["R_t"]
    assert float(lejos) == pytest.approx(float(v["R_oscuridad"]), rel=1e-12)   # mucho después: oscuridad
    assert _foto(g="0 cm^-3s^-1").valor["cociente"] == 1


@pytest.mark.parametrize("kw", [dict(t="1 us", t_sobre_tau="1"), dict(t="-1 us"), dict(g="-1 cm^-3s^-1")])
def test_foto_rechazos(kw):
    with pytest.raises(EntradaInvalida):
        _foto(**kw)


# ---------------------------------------------------------------- portadores con ionización parcial
def test_ionizacion_total_coincide_con_calc_semiconductor():
    a = D.calc_portadores_ionizacion("2e16 cm^-3", "5e15 cm^-3", "1e10 cm^-3", "100 %")
    b = D.calc_semiconductor(t="300 K", nd="2e22", na="5e21", ni="1e16")
    assert a.sello.veredicto == "verificado"
    assert float(a.valor["n"]) == pytest.approx(float(b.valor["n"]), rel=1e-12)
    assert float(a.valor["p"]) == pytest.approx(float(b.valor["p"]), rel=1e-12)


def test_ionizacion_casos_limite():
    nula = D.calc_portadores_ionizacion("1e17 cm^-3", "1e18 cm^-3", "3e9 cm^-3", "0")
    assert nula.valor["n"] == nula.valor["p"] and nula.valor["tipo"] == "intrínseco"
    cero = D.calc_portadores_ionizacion("1e17 cm^-3", "0 cm^-3", "0 cm^-3", "50 %")
    assert float(cero.valor["n_cm3"]) == pytest.approx(5e16) and cero.valor["p"] == 0
    # fracciones distintas para donadores y aceptores
    dif = D.calc_portadores_ionizacion("1e17 cm^-3", "1e17 cm^-3", "1e10 cm^-3", "0.5", ionizacion_a="0.1")
    assert dif.valor["tipo"] == "N" and float(dif.valor["n_cm3"]) == pytest.approx(4e16, rel=1e-12)
    # minoritario sin cancelación: 1e20 frente a ni = 1 cm⁻³
    m = D.calc_portadores_ionizacion("1e20 cm^-3", "0 cm^-3", "1 cm^-3")
    assert float(m.valor["p_cm3"]) == pytest.approx(1e-20, rel=1e-12) and m.sello.veredicto == "verificado"


@pytest.mark.parametrize("kw", [dict(ionizacion="120 %"), dict(ionizacion="-0.1"), dict(ionizacion="mucho"),
                                dict(ni="-1 cm^-3")])
def test_ionizacion_rechazos(kw):
    base = dict(nd="1e17 cm^-3", na="0 cm^-3", ni="1e10 cm^-3")
    base.update(kw)
    with pytest.raises(EntradaInvalida):
        D.calc_portadores_ionizacion(**base)


# ---------------------------------------------------------------- regulador zéner: diseño
def test_zener_diseno_relaciones():
    r = P.calc_zener_diseno("12 V", "2 mA", "50 mA", "20 V", il="10 mA")
    v = {k: float(x) for k, x in r.valor.items()}
    assert r.sello.veredicto == "verificado"
    assert v["R"] == pytest.approx(8 / 0.05, rel=1e-15)
    assert v["IL_max"] == pytest.approx(0.048, rel=1e-15)
    assert v["V_min"] < 20 < v["V_max"]          # la alimentación de diseño está dentro del margen


def test_zener_diseno_en_el_limite_de_carga_solo_regula_a_la_v_de_diseno():
    r = P.calc_zener_diseno("12 V", "2 mA", "50 mA", "20 V", il="48 mA")
    assert float(r.valor["V_min"]) == pytest.approx(20, rel=1e-15)


@pytest.mark.parametrize("args, kw", [(("12 V", "2 mA", "50 mA", "10 V"), {}),
                                      (("12 V", "50 mA", "2 mA", "20 V"), {}),
                                      (("12 V", "2 mA", "50 mA", "20 V"), {"il": "49 mA"}),
                                      (("12 V", "2 mA", "50 mA", "20 V"), {"il": "-1 mA"})])
def test_zener_diseno_rechazos(args, kw):
    with pytest.raises(EntradaInvalida):
        P.calc_zener_diseno(*args, **kw)


# ---------------------------------------------------------------- barra iluminada con contactos óhmicos
def test_barra_limites_y_balance():
    larga = P.calc_barra_iluminada_contactos("1e20 cm^-3s^-1", "1 cm", "1 us", d="10 cm2/s", x=["0 um"])
    v = larga.valor
    assert larga.sello.veredicto == "verificado"
    # a ≫ L: el centro alcanza G·τ y casi todo se recombina en volumen
    assert float(v["exceso_centro"]) == pytest.approx(1e26 * 1e-6, rel=1e-9)
    assert float(v["exceso_x"][0]) == float(v["exceso_centro"])
    corta = P.calc_barra_iluminada_contactos("1e20 cm^-3s^-1", "1 um", "1 s", d="10 cm2/s").valor
    # a ≪ L: sin recombinación en volumen, p′(0) → G·a²/(2D) (el apartado e del EHU-SEM-09)
    assert float(corta["exceso_centro"]) == pytest.approx(1e26 * (1e-6) ** 2 / (2 * 1e-3), rel=1e-9)
    assert float(corta["R_sup_area"]) == pytest.approx(2 * 1e26 * 1e-6, rel=1e-9)


def test_barra_einstein_igual_que_difusividad():
    a = P.calc_barra_iluminada_contactos("1e18 cm^-3s^-1", "50 um", "1 us", d="10 cm2/s")
    b = P.calc_barra_iluminada_contactos("1e18 cm^-3s^-1", "50 um", "1 us", mu="400 cm^2/(V*s)", vt="25 mV")
    assert a.valor["R_vol_area"] == b.valor["R_vol_area"] and a.valor["R_vol"] is None


@pytest.mark.parametrize("kw", [dict(), dict(d="10 cm2/s", mu="400 cm^2/(V*s)", vt="25 mV"),
                                dict(mu="400 cm^2/(V*s)"), dict(d="10 cm2/s", x=["200 um"])])
def test_barra_rechazos(kw):
    with pytest.raises(EntradaInvalida):
        P.calc_barra_iluminada_contactos("1e18 cm^-3s^-1", "100 um", "1 us", **kw)


def test_barra_falla_cerrado_si_el_segundo_camino_no_cabe():
    r = P.calc_barra_iluminada_contactos("1e18 cm^-3s^-1", "10 cm", "1 ns", d="10 cm2/s")   # a/L ≈ 1e3·… ≫ 1e4
    assert r.sello.veredicto != "verificado" and "no ejecutado" in r.sello.detalle


# ------------------------------------------- barra iluminada con recombinación superficial finita (S)
def _barra(**kw):
    return P.calc_barra_iluminada_contactos("1e18 cm^-3s^-1", "100 um", "1e-5 s", d="10 cm2/s", **kw)


@pytest.mark.parametrize("s", ["0 cm/s", "1 cm/s", "1e3 cm/s", "1e5 cm/s", "1e9 cm/s"])
def test_barra_s_finita_igual_que_la_forma_cerrada_simetrica(s):
    import math
    r = _barra(s=s, x=["0 um", "50 um", "100 um"])
    assert r.sello.veredicto == "verificado"
    S, D, L, a, G, tau = float(s.split()[0]) * 1e-2, 1e-3, 1e-4, 1e-4, 1e24, 1e-5
    for x, v in zip((0.0, 50e-6, 100e-6), r.valor["exceso_x"]):
        ref = G * tau * (1 - S * math.cosh(x / L) / (S * math.cosh(a / L) + D / L * math.sinh(a / L)))
        assert float(v) == pytest.approx(ref, rel=1e-9, abs=1e-6 * G * tau)
    assert float(r.valor["R_sup_izq_area"]) == pytest.approx(float(r.valor["R_sup_der_area"]), rel=1e-15)


def test_barra_s_limites_y_monotonia():
    sup = [float(_barra(s=s).valor["R_sup_area"]) for s in ("0 cm/s", "10 cm/s", "1e3 cm/s", "1e5 cm/s", "inf")]
    assert sup[0] == 0 and all(x < y for x, y in zip(sup, sup[1:]))          # más S, más recombinación superficial
    inf = _barra().valor                                                      # por defecto: contactos óhmicos
    casi = _barra(s="1e12 cm/s").valor
    assert float(casi["R_sup_area"]) == pytest.approx(float(inf["R_sup_area"]), rel=1e-6)
    nada = _barra(s="0 cm/s").valor
    assert float(nada["exceso_centro"]) == pytest.approx(1e24 * 1e-5, rel=1e-12)  # sin superficies: G·τ uniforme


def test_barra_asimetrica_balance_y_espejo():
    a = _barra(s_izq="100 cm/s", s_der="inf").valor
    b = _barra(s_izq="inf", s_der="100 cm/s").valor
    assert float(a["R_sup_izq_area"]) == pytest.approx(float(b["R_sup_der_area"]), rel=1e-12)
    assert float(a["exceso_izq"]) == pytest.approx(float(b["exceso_der"]), rel=1e-12)
    total = a["R_vol_area"] + a["R_sup_izq_area"] + a["R_sup_der_area"]
    assert float(total) == pytest.approx(1e24 * 2e-4, rel=1e-15)


@pytest.mark.parametrize("kw", [dict(s="-1 cm/s"), dict(s="1 cm/s", s_izq="inf"), dict(s="rápida")])
def test_barra_s_rechazos(kw):
    with pytest.raises(EntradaInvalida):
        _barra(**kw)


# ------------------------------------------- Gummel con anchuras metalúrgicas
_G = ("9.25 mA", "92.5 uA", "0.7 V", "1e-4 cm2", "0.25 um", "0.5 um", "20 cm2/s", "10 cm2/s")


def test_gummel_metalurgicas_ida_y_vuelta():
    r = P.calc_bjt_gummel(*_G, anchuras="metalurgicas", ndc="5e16 cm-3", vbc="-2 V")
    v = r.valor
    assert r.sello.veredicto == "verificado" and v["iteraciones"] > 1
    # oráculo: con los dopados hallados, las zonas de vaciamiento de calc_pn_potenciales (BC, inversa) y
    # la cuenta de Poisson de la BE reconstruyen las anchuras efectivas desde las metalúrgicas
    pn = P.calc_pn_potenciales(f"{v['NAB']} m-3", "5e22 m-3", "2 V", vt="0.025 V", ni="1e16 m-3")
    assert float(pn.valor["x_po"]) == pytest.approx(float(v["xpB_BC"]), rel=1e-12)
    assert float(v["wB_eff"]) == pytest.approx(0.5e-6 - float(v["xpB_BE"]) - float(v["xpB_BC"]), rel=1e-12)
    assert float(v["wE_eff"]) == pytest.approx(0.25e-6 - float(v["xnE_BE"]), rel=1e-12)
    # y con esas anchuras efectivas, el modo «efectivas» da los mismos dopados
    e = P.calc_bjt_gummel(_G[0], _G[1], _G[2], _G[3], f"{v['wE_eff']} m", f"{v['wB_eff']} m", _G[6], _G[7])
    assert float(e.valor["NAB"]) == pytest.approx(float(v["NAB"]), rel=1e-12)
    assert float(e.valor["NDE"]) == pytest.approx(float(v["NDE"]), rel=1e-12)


def test_gummel_metalurgicas_mas_inversa_en_bc_ensancha_el_vaciamiento():
    a = P.calc_bjt_gummel(*_G, anchuras="metalurgicas", ndc="5e16 cm-3", vbc="-1 V").valor
    b = P.calc_bjt_gummel(*_G, anchuras="metalurgicas", ndc="5e16 cm-3", vbc="-10 V").valor
    assert b["xpB_BC"] > a["xpB_BC"] and b["wB_eff"] < a["wB_eff"]


def test_gummel_metalurgicas_falla_cerrado():
    with pytest.raises(EntradaInvalida, match="perforada"):     # base perforada por una inversa enorme
        P.calc_bjt_gummel(*_G, anchuras="metalurgicas", ndc="5e16 cm-3", vbc="-1000 V")
    with pytest.raises(EntradaInvalida):
        P.calc_bjt_gummel(*_G, anchuras="metalurgicas")                       # falta ndc
    with pytest.raises(EntradaInvalida):
        P.calc_bjt_gummel(*_G, ndc="5e16 cm-3")                               # ndc sin modo metalúrgico
    with pytest.raises(EntradaInvalida):
        P.calc_bjt_gummel(*_G, anchuras="raras")


def test_pn_potenciales_sello_con_inversa_regresion():
    # el sello comparaba φ(0) desde el lado p con φ(0) − V_inv: salía DIFIERE con cualquier V_inv > 0
    for v in ("0 V", "0.5 V", "5 V", "50 V"):
        assert P.calc_pn_potenciales("1e23", "1e22", v).sello.veredicto == "verificado"


# ------------------------------------------- MOS con φ_p dado y carga de óxido; potencial; gm → IC; espejo Early
def test_mos_estructura_phi_p_y_qox():
    base = P.calc_mos_estructura("1e22", "30 nm", phi_g="0.3 V", ni="1e16", vt="0.025 V")
    igual = P.calc_mos_estructura("1e22", "30 nm", phi_g="0.3 V", ni="1e16", vt="0.025 V",
                                  phi_p=f"{-base.valor['phi_F']} V")
    assert float(igual.valor["VFB"]) == pytest.approx(float(base.valor["VFB"]), rel=1e-15)
    assert float(igual.valor["Vt"]) == pytest.approx(float(base.valor["Vt"]), rel=1e-15)
    q = P.calc_mos_estructura("1e22", "30 nm", phi_g="0.3 V", ni="1e16", vt="0.025 V", qox="1e-4 C/m2")
    assert q.sello.veredicto == "verificado"
    d = q.valor["VFB"] - base.valor["VFB"]
    assert float(d) == pytest.approx(-1e-4 / float(base.valor["Cox"]), rel=1e-15)   # carga positiva: VFB baja
    assert float(q.valor["Vt"] - base.valor["Vt"]) == pytest.approx(float(d), rel=1e-15)


@pytest.mark.parametrize("kw", [dict(phi_g="0.3 V", phi_p="0.2 V"), dict(qox="1e-4 C/m2")])
def test_mos_estructura_rechazos_nuevos(kw):
    with pytest.raises(EntradaInvalida):
        P.calc_mos_estructura("1e22", "30 nm", **kw)


def test_potencial_equilibrio():
    n = P.calc_potencial_equilibrio("1e17 cm^-3", "0", "1e10 cm^-3", vt="0.025 V")
    assert n.sello.veredicto == "verificado" and n.valor["tipo"] == "N"
    assert float(n.valor["phi"]) == pytest.approx(0.025 * 16.11809565095832, rel=1e-9)   # ln(1e7)
    i = P.calc_potencial_equilibrio("1e16 cm^-3", "1e16 cm^-3", "1e10 cm^-3", vt="0.025 V")
    assert i.valor["phi"] == 0 and i.valor["tipo"] == "intrínseco"
    # compensado: manda el neto, no el bruto
    c = P.calc_potencial_equilibrio("1e16 cm^-3", "2e16 cm^-3", "1e10 cm^-3", phi_decada="0.06 V")
    b = P.calc_potencial_equilibrio("0", "2e16 cm^-3", "1e10 cm^-3", phi_decada="0.06 V")
    assert float(c.valor["phi"]) > float(b.valor["phi"])
    with pytest.raises(EntradaInvalida):
        P.calc_potencial_equilibrio("1e16 cm^-3", "0", "1e10 cm^-3", vt="0.025 V", phi_decada="0.06 V")


def test_bjt_desde_gm_ida_y_vuelta():
    from academic_core.domain.circuits.circuits import etapas as E
    r = E.calc_bjt_desde_gm("40 mS", vt="25 mV", beta="100", va="50 V")
    v = r.valor
    assert r.sello.veredicto == "verificado"
    assert float(v["IC"]) == pytest.approx(1e-3, rel=1e-15)
    assert float(v["r_pi"]) == pytest.approx(2500, rel=1e-15)
    assert float(v["ro"]) == pytest.approx(5e4, rel=1e-15)
    assert float(v["re"]) == pytest.approx(100 / 101 / 0.04, rel=1e-15)
    for kw in (dict(gm="0 S"), dict(gm="1 mS", beta="-1")):
        with pytest.raises(EntradaInvalida):
            E.calc_bjt_desde_gm(**kw)


def test_espejo_early():
    from academic_core.domain.circuits.circuits import calc_analogico as A
    sin = A.calc_espejo("1 mA", beta="100", va="1e30 V", vce="5 V", vbe="0.7 V")
    viejo = A.calc_espejo("1 mA", beta="100", va="1e30 V", vce="5 V")
    assert float(sin.valor["Iout"]) == pytest.approx(float(viejo.valor["Iout"]), rel=1e-20)
    con = A.calc_espejo("1 mA", beta="1e30", va="50 V", vce="5.7 V", vbe="0.7 V")
    assert con.sello.veredicto == "verificado"
    assert float(con.valor["cambio_relativo"]) == pytest.approx(5 / 50.7, rel=1e-12)
    igual = A.calc_espejo("1 mA", beta="1e30", va="50 V", vce="0.7 V", vbe="0.7 V")
    assert abs(float(igual.valor["cambio_relativo"])) < 1e-20          # misma V_CE: sin desplazamiento
    with pytest.raises(EntradaInvalida):
        A.calc_espejo("1 mA", vbe="0 V")
