# SPDX-License-Identifier: MIT
"""CI-0 (5 de 6): el catálogo de ecuaciones con unidades y validez.

El contrato (§14.1) dice *cómo* es una calculadora; este catálogo dice *qué*
fórmulas existen, con qué unidades y bajo qué condición valen. Cada entrada
evaluable se comprueba con el motor real en sus puntos de prueba, y tres
cruces independientes vigilan que el catálogo no se compruebe a sí mismo:

- el divisor de tensión se monta como `circuit.Circuit` y lo resuelve el MNA
  de producción (que da 8 V exactos, no la fórmula del catálogo);
- el RC a escalón se compara con el canónico `rc_escalon` (resuelto a mano
  con 50 dígitos, no con el motor de ecuaciones);
- serie y paralelo se comparan con `electronics.calc` (reducción asociativa,
  otro camino).

Como en el resto de CI-0, la mitad de las pruebas son el caso malo: una
dimensión incoherente, unas variables que no coinciden, un dual roto o un
«no evaluable» sin motivo tienen que fallar con el motivo escrito.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.domain.engineering.calc import LIBRARY as F6_LIBRARY
from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits import ecuaciones as E
from academic_core.domain.engineering.circuits import canonicos as K
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.equations import evaluate, parse_equation
from academic_core.domain.engineering.mna.solver import solve_linear_dc
from academic_core.domain.engineering.units import parse_quantity as q
from academic_core.domain.electronics import calc as ECALC
from academic_core.domain.electronics.equations import EQUATIONS as F8A_EQS


def _eval(id: str, **entradas: str):
    e = E.busca(id)
    ec = parse_equation(e.expresion)
    return evaluate(ec, {k: q(v) for k, v in entradas.items()})


def _rel(a: Decimal, b: Decimal) -> Decimal:
    if a == b == 0:
        return Decimal(0)
    return abs(a - b) / max(abs(a), abs(b))


def _cerca(id: str, esperado: str, tol: str = "1e-9", **entradas: str):
    valor = _eval(id, **entradas)
    ref = q(esperado)
    assert valor.dimension == ref.dimension, f"{id}: {valor.dim_name}"
    assert _rel(valor.to_base(), ref.to_base()) <= Decimal(tol), (
        f"{id}: da {valor.to_base()} y se esperaba {ref.to_base()}")


# ---------------------------------------------------------------------------
# 1. el catálogo arranca limpio
# ---------------------------------------------------------------------------


def test_el_catalogo_arranca_limpio():
    assert E.valida_todo() == []


def test_el_catalogo_es_determinista():
    assert E.valida_todo() == E.valida_todo()


def test_tamano_del_catalogo():
    # 56 evaluables + 25 documentadas. Si se añade una relación, este número
    # cambia a posta y su prueba se actualiza con el motivo.
    assert len(E.todas()) == 81
    assert len(E.evaluables()) == 56
    assert len(E.todas()) - len(E.evaluables()) == 25


# ---------------------------------------------------------------------------
# 2. cada entrada cumple su parte del contrato
# ---------------------------------------------------------------------------


def test_toda_evaluable_tiene_validez_metodo_fuente_y_puntos():
    for e in E.evaluables().values():
        assert e.validez, f"{e.id} sin validez"
        assert e.metodo_alt, f"{e.id} sin segundo camino"
        assert e.fuente, f"{e.id} sin asignatura"
        assert e.puntos, f"{e.id} evaluable sin puntos"
        assert not e.motivo_no_evaluable, f"{e.id} con motivo de sobra"


def test_toda_no_evaluable_tiene_motivo_responsable_y_nada_que_fingir():
    for id, e in E.todas().items():
        if e.evaluable:
            continue
        assert e.motivo_no_evaluable, f"{id} no evaluable sin motivo"
        assert not e.puntos, f"{id} no evaluable con puntos"
        assert e.validez and e.metodo_alt and e.fuente, (
            f"{id}: lo no evaluable también declara validez, camino y "
            f"asignatura")


def test_los_duales_se_resuelven_en_las_dos_direcciones():
    for e in E.todas().values():
        if e.dual is None:
            continue
        otro = E.busca(e.dual)
        assert otro.dual == e.id, (
            f"{e.id} dice dual {e.dual} pero no es mutuo")


def test_las_instancias_caso_declaran_su_ley():
    casos = [e for e in E.todas().values() if e.generalidad == "caso"]
    assert casos, "el catálogo ha perdido sus instancias de leyes N-arias"
    for e in casos:
        assert e.ley, f"{e.id} caso sin ley padre"


def test_buscar_lo_que_no_existe_ayuda():
    with pytest.raises(EntradaInvalida) as exc:
        E.busca("ec:divisor-tenson")
    assert "ec:divisor-tension" in str(exc.value)


# ---------------------------------------------------------------------------
# 3. lo reutilizado coincide con su origen (sin duplicar la verdad)
# ---------------------------------------------------------------------------


def test_lo_reutilizado_de_f6_coincide():
    """El catálogo renombra variables de una letra (I→I1, C→C1) porque chocan
    con unidades al leerlas; lo que no puede cambiar es la matemática. Cada
    entrada reutilizada se evalúa con las mismas cantidades que la original
    de F6 y tiene que dar lo mismo."""
    from academic_core.domain.engineering.calc import calculate
    casos = (
        ("ec:ohm-v", "ohm-v", {"I": "1 A", "R": "4.7 ohm"},
         {"I1": "1 A", "R1": "4.7 ohm"}),
        ("ec:ohm-i", "ohm-i", {"V": "5 V", "R": "1 kohm"},
         {"V1": "5 V", "R1": "1 kohm"}),
        ("ec:potencia-v2r", "power-v2r", {"V": "12 V", "R": "100 ohm"},
         {"V1": "12 V", "R1": "100 ohm"}),
    )
    for id, clave, ent_f6, ent_ec in casos:
        ref = calculate({k: q(v) for k, v in ent_f6.items()},
                        F6_LIBRARY[clave]["source"]).value
        got = _eval(id, **ent_ec)
        assert got.to_base() == ref.to_base(), id


def test_lo_reutilizado_de_f8a_coincide():
    for id, clave in (("ec:serie-par", "equation:series-resistors-pair"),
                      ("ec:paralelo-par", "equation:parallel-resistors-pair"),
                      ("ec:divisor-corriente",
                       "equation:current-divider-pair")):
        assert E.busca(id).expresion == F8A_EQS[clave].expression, id


# ---------------------------------------------------------------------------
# 4. los valores duros salen (cada uno con su motivo en el catálogo)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("id,entradas,esperado", [
    ("ec:ohm-v", {"I1": "1 A", "R1": "4.7 ohm"}, "4.7 V"),
    ("ec:divisor-tension",
     {"Vin": "12 V", "R1": "2 kohm", "R2": "4 kohm"}, "8 V"),
    ("ec:divisor-corriente",
     {"Itot": "9 mA", "R1": "2 kohm", "R2": "4 kohm"}, "6 mA"),
    ("ec:delta-y",
     {"Rab": "30 ohm", "Rbc": "30 ohm", "Rac": "30 ohm"}, "10 ohm"),
    ("ec:y-delta",
     {"Ra": "10 ohm", "Rb": "10 ohm", "Rc": "10 ohm"}, "30 ohm"),
    ("ec:millman-2",
     {"V1": "12 V", "V2": "6 V", "G1": "1 mS", "G2": "1 mS"}, "9 V"),
    ("ec:pmax", {"Vth": "12 V", "Rth": "4 ohm"}, "9 W"),
    ("ec:puente-equilibrio",
     {"R1": "4 ohm", "R2": "6 ohm", "R3": "4 ohm", "R4": "6 ohm"}, "1"),
    ("ec:thevenin-carga",
     {"Vth": "8 V", "Rth": "4 ohm", "Rl": "4 ohm"}, "4 V"),
    ("ec:trafo-tension",
     {"V1": "230 V", "n2": "10", "n1": "100"}, "23 V"),
    ("ec:trafo-z-reflejada",
     {"Z1": "8 ohm", "n1": "10", "n2": "1"}, "800 ohm"),
    ("ec:buck-ccm", {"D": "0.5", "Vi": "12 V"}, "6 V"),
    ("ec:boost-ccm", {"D": "0.5", "Vi": "12 V"}, "24 V"),
    ("ec:rizado-l-buck",
     {"Vi": "12 V", "Vo": "6 V", "D": "0.5", "L1": "100 uH",
      "fsw": "100 kHz"}, "0.3 A"),
    ("ec:roe-gamma", {"modG": "0.5"}, "3"),
    ("ec:adc-lsb", {"Vfs": "5 V", "Nbits": "10"}, "4.8828125 mV"),
    ("ec:adc-sqnr", {"Nbits": "10"}, "61.96"),
    ("ec:friis-cascada",
     {"F1": "2", "F2": "4", "F3": "8", "G1": "10", "G2": "10"}, "2.37"),
    ("ec:lazo-t", {"Gol": "100", "Hfb": "0.1"}, "9.090909090909092"),
    ("ec:q-serie",
     {"L1": "1 H", "C1": "1 uF", "R1": "100 ohm"}, "10"),
    ("ec:q-paralelo",
     {"R1": "100 ohm", "C1": "1 uF", "L1": "1 H"}, "0.1"),
    ("ec:gum-tipo-a", {"sdesv": "20 mV", "nmuestras": "4"}, "10 mV"),
    ("ec:termica-tj",
     {"Tamb": "300 K", "Pdis": "10 W", "Rth": "5 K/W"}, "350 K"),
])
def test_los_valores_racionales_son_exactos(id, entradas, esperado):
    _cerca(id, esperado, "1e-12", **entradas)


@pytest.mark.parametrize("id,entradas,esperado", [
    ("ec:v-eficaz-seno", {"Vp": "10 V"}, "7.0710678118654755 V"),
    ("ec:linea-estrella", {"Vf": "230 V"}, "398.3716857408418 V"),
    ("ec:adaptacion-lambda4",
     {"Z0": "50 ohm", "Zl": "100 ohm"}, "70.71067811865476 ohm"),
    ("ec:shockley",
     {"Is": "1 pA", "Vd": "0.1 V", "nide": "1", "Vt": "25.85 mV"},
     "46.86918383178328 pA"),
    ("ec:union-pn-vbi",
     {"Vt": "25.85 mV", "Na": "1e16", "Nd": "1e16", "ni": "1e10"},
     "0.714261895846753 V"),
    ("ec:gum-tipo-b-rect", {"semi": "1 mV"}, "0.5773502691896258 mV"),
    ("ec:rc-escalon",
     {"Vinf": "5 V", "t": "1 ms", "tau": "1 ms"}, "3.1606027941427884 V"),
    ("ec:resonancia-f0-hz",
     {"L1": "1 H", "C1": "1 F"}, "0.1591549430918953357688837634 Hz"),
    ("ec:slew-fmax",
     {"SR": "1 MV/s", "Vp": "10 V"}, "15915.49430918953357688837634 Hz"),
])
def test_los_valores_transcendentes_cierran(id, entradas, esperado):
    _cerca(id, esperado, "1e-9", **entradas)


# ---------------------------------------------------------------------------
# 5. tres cruces independientes (el catálogo no se comprueba a sí mismo)
# ---------------------------------------------------------------------------


def test_el_divisor_lo_resuelve_el_mna_no_la_formula():
    """El mismo divisor montado como circuito y resuelto por el MNA de
    producción: 8 V exactos sin pasar por la expresión del catálogo."""
    c = Circuit("divisor")
    c.add(Component("V1", "V", q("12 V"), {"+": "n1", "-": "0"}))
    c.add(Component("R1", "R", q("2 kohm"), {"1": "n1", "2": "n2"}))
    c.add(Component("R2", "R", q("4 kohm"), {"1": "n2", "2": "0"}))
    r = solve_linear_dc(c)
    tensiones = {v.node: v.voltage for v in r.node_voltages}
    assert tensiones["n2"].to_base() == Decimal(8)
    assert _eval("ec:divisor-tension", Vin="12 V", R1="2 kohm",
                 R2="4 kohm").to_base() == Decimal(8)


def test_el_rc_coincide_con_el_canonico_resuelto_a_mano():
    """El canónico rc_escalon se calculó a mano con 50 dígitos, sin el motor
    de ecuaciones. Los 25 primeros tienen que coincidir."""
    mano = K.busca("rc_escalon").resuelve()["v_tau"]
    motor = _eval("ec:rc-escalon", Vinf="5 V", t="1 ms", tau="1 ms")
    assert str(motor.value)[:25] == str(mano)[:25]


def test_serie_y_paralelo_coinciden_con_la_reduccion():
    """electronics.calc pliega por reducción asociativa; el catálogo evalúa
    la instancia de dos términos. Los dos caminos dan lo mismo."""
    r_serie = ECALC.series_equivalent([q("100 ohm"), q("220 ohm")])
    assert r_serie.to_base() == Decimal(320)
    assert _eval("ec:serie-par", R1="100 ohm", R2="220 ohm").to_base() == \
        Decimal(320)
    r_par = ECALC.parallel_equivalent([q("4 kohm"), q("4 kohm")])
    assert r_par.to_base() == Decimal(2000)
    assert _eval("ec:paralelo-par", R1="4 kohm", R2="4 kohm").to_base() == \
        Decimal(2000)


def test_el_divisor_cargado_coincide_con_su_cadena():
    """voltage_divider_chain con la toma tras R1 es el mismo divisor."""
    cadena = ECALC.voltage_divider_chain(
        q("12 V"), [q("2 kohm"), q("4 kohm")], tap_after=0)
    assert cadena.to_base() == Decimal(8)
    assert _eval("ec:divisor-tension", Vin="12 V", R1="2 kohm",
                 R2="4 kohm").to_base() == Decimal(8)


# ---------------------------------------------------------------------------
# 6. el caso malo: lo incoherente falla con el motivo escrito
# ---------------------------------------------------------------------------


def _mala(**cambios):
    base = dict(id="ec:mala", nombre="Mala", expresion="V = I1 * R1",
                entradas={"I1": "A", "R1": "ohm"}, salida_dim="voltage",
                validez="siempre", metodo_alt="ninguno", fuente="CCE",
                evaluable=True, puntos=(E.PuntoPrueba(
                    {"I1": "1 A", "R1": "1 ohm"}, "1 V"),))
    base.update(cambios)
    return E.EcuacionCatalogo(**base)


def test_una_dimension_incoherente_falla():
    e = _mala(salida_dim="current")
    fallos = E.valida(e)
    assert any("current" in f or "corriente" in f or "sale en" in f
               for f in fallos), fallos


def test_unas_variables_que_no_coinciden_fallan():
    e = _mala(entradas={"I1": "A", "Rx": "ohm"})
    assert any("Rx" in f or "usan" in f for f in E.valida(e))


def test_un_valor_que_no_cuadra_falla():
    e = _mala(puntos=(E.PuntoPrueba({"I1": "1 A", "R1": "1 ohm"}, "2 V"),))
    assert any("2" in f or "esperaba" in f for f in E.valida(e))


def test_evaluable_sin_puntos_falla():
    assert any("puntos" in f for f in E.valida(_mala(puntos=())))


def test_no_evaluable_sin_motivo_falla():
    e = _mala(evaluable=False, motivo_no_evaluable="", puntos=())
    assert any("motivo" in f for f in E.valida(e))


def test_no_evaluable_con_puntos_falla():
    e = _mala(evaluable=False, motivo_no_evaluable="porque sí")
    assert any("puntos" in f for f in E.valida(e))


def test_un_dual_roto_falla_al_validar_todo():
    e = E.EcuacionCatalogo(
        id="ec:dual-roto-x", nombre="Dual roto", expresion="V = I1 * R1",
        entradas={"I1": "A", "R1": "ohm"}, salida_dim="voltage",
        validez="siempre", metodo_alt="ninguno", fuente="CCE", evaluable=True,
        dual="ec:que-no-existe",
        puntos=(E.PuntoPrueba({"I1": "1 A", "R1": "1 ohm"}, "1 V"),))
    E.registra(e)
    try:
        assert any("que-no-existe" in f for f in E.valida_todo())
    finally:
        del E._CATALOGO[e.id]


def test_un_id_sin_prefijo_falla():
    assert any("ec:" in f for f in E.valida(_mala(id="mala")))


# ---------------------------------------------------------------------------
# 7. los límites declarados: π y kelvin entran, los complejos se verifican
#    contra su motor (el de cadenas sigue siendo real por arquitectura)
# ---------------------------------------------------------------------------

PI50 = Decimal("3.14159265358979323846264338327950288419716939937510")


def test_pi_es_constante_no_variable():
    from academic_core.domain.engineering.equations import (
        ENGINE_VERSION, parse_equation,
    )
    assert ENGINE_VERSION == "engcalc/6.2"
    eq = parse_equation("f0 = 1 / (2 * pi * sqrt(L1 * C1))")
    assert eq.variables == ("C1", "L1"), eq.variables
    assert E.busca("ec:resonancia-f0-hz").entradas.keys() == {"L1", "C1"}


def test_pi_puede_fijarse_desde_fuera():
    """El entorno gana, como con las unidades: quien quiera fijar π lo fija,
    y el cálculo lo dice con sus números, no con los de dentro."""
    from academic_core.domain.engineering.equations import evaluate, parse_equation
    ec = parse_equation("v = 2 * pi")
    assert evaluate(ec, {}).to_base() - 2 * PI50 < Decimal("1e-40")
    fijado = evaluate(ec, {"pi": q("3")}).to_base()
    assert fijado == Decimal(6)


def test_kelvin_y_tasas():
    from academic_core.domain.engineering.units import UnitError, parse_unit
    assert q("300 K").dim_name == "temperature"
    assert q("1 kelvin").to_base() == Decimal(1)
    assert (q("10 W") * q("5 K/W")).to_base() == Decimal(50)
    assert (q("10 W") * q("5 K/W")).dim_name == "temperature"
    assert (q("1 MV/s") / q("10 V")).dim_name == "frequency"
    assert q("1 mV/s").to_base() == Decimal("0.001")
    # sin parser general de compuestos: lo que no es símbolo atómico falla
    for bad in ("5 V/us", "5 K/W2", "5 C/W", "5 k"):
        with pytest.raises(UnitError):
            q(bad)


def test_smith_gamma_real_contra_rf():
    """ec:smith-gamma documenta Γ=(ZL−Z0)/(ZL+Z0); con valores reales el
    motor rf/smith.py tiene que dar lo mismo que la cuenta a mano."""
    from academic_core.domain.engineering.math.decimal_complex import (
        DecimalComplex,
    )
    from academic_core.domain.engineering.rf.smith import (
        gamma_to_z_full, z_to_gamma_full,
    )

    def z(re):
        return DecimalComplex(Decimal(re), Decimal(0))

    g = z_to_gamma_full(z(100), z(50))
    assert g.im == 0
    assert _rel(g.re, Decimal(1) / Decimal(3)) <= Decimal("1e-12")
    # y la vuelta recupera la carga
    assert _rel(gamma_to_z_full(g, z(50)).re, Decimal(100)) <= \
        Decimal("1e-9")


def test_potencia_compleja_contra_ac_power():
    """ec:potencia-compleja-s documenta S=V·conj(I); con fasores en fase el
    motor ac/power.py tiene que dar P=10, Q=0, pf=1 en absorción."""
    from fractions import Fraction

    from academic_core.domain.engineering.ac.power import compute_element_power
    from academic_core.domain.engineering.math.rational import RationalComplex
    ep = compute_element_power(
        RationalComplex(Fraction(10), Fraction(0)),
        RationalComplex(Fraction(2), Fraction(0)), ref="R1")
    assert (ep.power.re, ep.power.im) == (Fraction(10), Fraction(0))
    assert (ep.active, ep.reactive, ep.pf) == (Fraction(10), Fraction(0), 1)
    assert ep.regime == "absorbing"


def _impedancia_constitutiva(comp_tipo, ref, valor, cantidad):
    """Monta fuente + R + elemento en serie, resuelve en AC a 1 kHz y lee la
    impedancia constitutiva de la rama (Z=1/Y del propio motor)."""
    from academic_core.domain.engineering.ac.impedance import (
        ImpedanceCategory, branch_impedance,
    )
    from academic_core.domain.engineering.ac.problem import build_ac_problem
    from academic_core.domain.engineering.ac.solver import solve_ac
    from academic_core.domain.engineering.ac.solution import ACStatus
    c = Circuit(f"z{ref}")
    c.add(Component("V1", "V", q("10 V"), {"+": "n1", "-": "0"}))
    c.add(Component("R1", "R", q("100 ohm"), {"1": "n1", "2": "n2"}))
    c.add(Component(ref, comp_tipo, q(valor), {"1": "n2", "2": "0"}))
    sol = solve_ac(c, "1 kHz")
    assert sol.status == ACStatus.SOLVED, sol.diagnostics
    pb = build_ac_problem(c, sol.operating_point, sol.numeric_mode)
    z = branch_impedance(pb, sol, ref)
    assert z.category == ImpedanceCategory.FINITE
    return z


def test_zl_es_jwl_según_el_motor_ac():
    """ec:fasor-zl documenta Zl=jωL; el motor AC tiene que estampar j·2π en
    1 mH a 1 kHz, con fase +90°."""
    z = _impedancia_constitutiva("L", "L1", "1 mH", None)
    assert z.value.re == 0
    assert _rel(z.value.im, 2 * PI50) <= Decimal("1e-9")
    assert _rel(z.phase(), PI50 / 2) <= Decimal("1e-9")


def test_zc_es_1_entre_jwc_según_el_motor_ac():
    """ec:fasor-zc documenta Zc=1/(jωC); en 1 µF a 1 kHz salen −j·159.15 Ω
    con fase −90°."""
    z = _impedancia_constitutiva("C", "C1", "1 uF", None)
    assert z.value.re == 0
    assert _rel(-z.value.im, Decimal(1000) / (2 * PI50)) <= Decimal("1e-9")
    assert _rel(-z.phase(), PI50 / 2) <= Decimal("1e-9")
