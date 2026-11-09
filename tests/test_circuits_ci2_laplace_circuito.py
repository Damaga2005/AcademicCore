# SPDX-License-Identifier: MIT
"""CI-2 ola 10 (§4.8): el circuito transformado resuelto, de `V(s)` a `x(t)`.

Cada respuesta se comprueba por **dos** caminos: la fórmula a mano (RC, RL,
divisor), la respuesta libre (ZIR) y, en segundo orden, los puntos del motor
numérico `TRAN`. El sello del dominio (MNA exacto en `s` real + recombinación
exacta) es parte del propio resultado y se comprueba que esté `verificado`.
Lo que no se cubre (dependientes, diodos, tope de incógnitas) se declara.
"""

from __future__ import annotations

import os
from decimal import Decimal
from fractions import Fraction
from math import exp

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import laplace as L
from academic_core.domain.circuits.circuits import laplace_circuito as LC
from academic_core.domain.circuits.circuits import simulacion as SIM
from academic_core.domain.circuits.circuits import canonicos as K
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.mna.errors import (
    UnsupportedElementError,
)
from academic_core.domain.circuits.units import parse_quantity as q


def comp(ref, tipo, valor, pines):
    return Component(ref, tipo, q(valor), pines)


def rc():
    """RC de 1 kΩ y 1 µF con escalón de 5 V (el canónico `rc_escalon`)."""
    c = Circuit("rc")
    c.add(comp("V1", "V", "5 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "n1", "2": "n2"}))
    c.add(comp("C1", "C", "1 uF", {"1": "n2", "2": "0"}))
    return c


def rl():
    """RL: 12 V, 4 Ω, 2 H → τ = L/R = 0,5 s."""
    c = Circuit("rl")
    c.add(comp("V1", "V", "12 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "4 ohm", {"1": "n1", "2": "n2"}))
    c.add(comp("L1", "L", "2 H", {"1": "n2", "2": "0"}))
    return c


def rlc(resistencia, valor_c="1 F"):
    """RLC serie con escalón de 10 V; el nudo n3 es la tensión del condensador."""
    c = Circuit("rlc")
    c.add(comp("V1", "V", "10 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", resistencia, {"1": "n1", "2": "n2"}))
    c.add(comp("L1", "L", "1 H", {"1": "n2", "2": "n3"}))
    c.add(comp("C1", "C", valor_c, {"1": "n3", "2": "0"}))
    return c


# --------------------------------------------------------------------------- #
# El álgebra racional: exacta, canónica y simplificada
# --------------------------------------------------------------------------- #

def test_racional_normaliza_a_forma_canonica():
    # s/s = 1 (el mcd cancela), y 6/(2·s+2) queda con denominador mónico
    s = LC.Racional((1, 0), (1,))
    assert s / s == LC.Racional.const(1)
    r = LC.Racional((6,), (2, 2))
    assert r.num == (3,) and r.den == (1, 1)
    assert r.texto() == "3/(s + 1)"


def test_racional_suma_producto_y_division_exactos():
    a = LC.Racional((1,), (1, 1))            # 1/(s+1)
    b = LC.Racional((1,), (1, 2))            # 1/(s+2)
    assert (a + b).texto() == "(2*s + 3)/(s^2 + 3*s + 2)"
    assert (a * b).texto() == "1/(s^2 + 3*s + 2)"
    assert (a / b).texto() == "(s + 2)/(s + 1)"
    assert a.evalua(Fraction(0)) == 1
    with pytest.raises(EntradaInvalida):
        LC.Racional((1,), (1,)).evalua(1e-3)   # float: fuera
    with pytest.raises(ZeroDivisionError):
        a.evalua(Fraction(-1))                 # el polo


def test_racional_texto_de_la_fuente_escalon():
    assert LC.Racional.en_s(5).texto() == "5/s"
    assert LC.Racional.en_s(Fraction(1, 2)).texto() == "(1/2)/s"


def test_algebra_de_polinomios_publica():
    assert L.suma((1, 0), (1,)) == (1, 1)
    assert L.multiplica((1, 1), (1, 2)) == (1, 3, 2)
    assert L.mcd((1, 1), (1, 3, 2)) == (1, 1)
    assert L.evalua((1, 2), Fraction(3)) == 5
    assert L.grado((1, 0, 0)) == 2


def test_formula_exponencial_lleva_el_signo_del_polo():
    # 1/(s+1) → e^(−t), no e^(+t): el valor ya era correcto, el texto no
    terms, _resto = L.fracciones_parciales((1,), (1, 1))
    assert terms[0].formula == "1·e^(-1·t)"
    terms, _resto = L.fracciones_parciales((1,), (1, 0))
    assert terms[0].formula == "1"          # polo en 0: constante, sin exponencial


# --------------------------------------------------------------------------- #
# Primer orden: el paso del escalón en el dominio `s`
# --------------------------------------------------------------------------- #

def test_rc_escalon_contra_el_canonico():
    r = LC.resolver_laplace(rc(), "n2")
    assert r.estado == "SOLVED"
    assert r.vs_texto == "5000/(s^2 + 1000*s)"
    assert r.polos == "s·(s+1000)"
    # v(τ) contra el canónico (τ = 1 ms, 5·(1 − 1/e)), a 50 dígitos
    assert r.evalua(Fraction(1, 1000)) == K.busca("rc_escalon").resuelve()["v_tau"]
    assert r.inicial == "0" and r.final == "5"
    assert r.sello is not None and r.sello.ok
    assert "MNA exacto" in r.sello.metodo_2
    assert r.digest


def test_rc_escalon_es_la_formula_a_mano():
    r = LC.resolver_laplace(rc(), "n2")
    # v(t) = 5·(1 − e^(−1000·t)) escrito como suma de dos pares de la tabla
    assert r.xt_texto == "5−5·e^(-1000·t)"
    for t in (Fraction(1, 2000), Fraction(1, 1000), Fraction(3, 1000)):
        mano = 5 * (1 - exp(-1000 * float(t)))
        assert abs(float(r.evalua(t)) - mano) < 1e-12


def test_rl_escalon_tension_en_la_bobina():
    # v_L = L·di/dt; con i(t) = 3·(1 − e^(−2t)) sale v_L = 12·e^(−2t)
    r = LC.resolver_laplace(rl(), "n2")
    assert r.vs_texto == "12/(s + 2)"
    assert r.xt_texto == "12·e^(-2·t)"
    assert r.inicial == "12" and r.final == "0"
    # en t = 1/2 s: 12·e^(−1)
    assert float(r.evalua(Fraction(1, 2))) == pytest.approx(12 / exp(1), rel=1e-15)


def test_divisor_resistivo_da_una_constante():
    # Sin almacenadores la red es resistiva: la entrada escalón sale constante
    c = Circuit("div")
    c.add(comp("V1", "V", "12 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "2 kohm", {"1": "n1", "2": "n2"}))
    c.add(comp("R2", "R", "4 kohm", {"1": "n2", "2": "0"}))
    r = LC.resolver_laplace(c, "n2")
    assert r.vs_texto == "8/s" and r.xt_texto == "8"
    assert r.inicial == "8" and r.final == "8"
    assert r.evalua(Fraction(0)) == 8


def test_sin_escalon_la_fuente_constante_da_delta():
    # `escalon=False`: la fuente vale V₀ (no V₀/s) → V(s) constante → V₀·δ(t)
    c = Circuit("div")
    c.add(comp("V1", "V", "12 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "2 kohm", {"1": "n1", "2": "n2"}))
    c.add(comp("R2", "R", "4 kohm", {"1": "n2", "2": "0"}))
    r = LC.resolver_laplace(c, "n2", escalon=False)
    assert r.estado == "SOLVED"
    assert r.xt_texto == "8·δ(t)"


# --------------------------------------------------------------------------- #
# Respuesta libre (ZIR): el pasado en las condiciones iniciales
# --------------------------------------------------------------------------- #

def test_descarga_libre_del_condensador():
    c = Circuit("desc")
    c.add(comp("R1", "R", "2 kohm", {"1": "n1", "2": "0"}))
    c.add(comp("C1", "C", "1 uF", {"1": "n1", "2": "0"}))
    r = LC.resolver_laplace(c, "n1", {"C1": Fraction(5)})
    assert r.vs_texto == "5/(s + 500)"       # τ = R·C = 2 ms
    assert r.xt_texto == "5·e^(-500·t)"
    assert r.inicial == "5" and r.final == "0"
    # en t = 1/500 s: 5·e^(−1), a 50 dígitos
    assert float(r.evalua(Fraction(1, 500))) == pytest.approx(5 / exp(1), rel=1e-15)


def test_rl_libre_la_bobina_se_apaga_por_la_resistencia():
    c = Circuit("rl")
    c.add(comp("R1", "R", "4 ohm", {"1": "n1", "2": "0"}))
    c.add(comp("L1", "L", "2 H", {"1": "n1", "2": "0"}))
    r = LC.resolver_laplace(c, "n1", {"L1": Fraction(3)})
    # i_L(0⁻) = 3 A **de n1 a 0** (el convenio de la rama: 1→2). La bobina
    # sigue empujando corriente en ese sentido, así que el nudo cae a −R·i:
    # v = −12·e^(−2t). El signo es del convenio, no un error.
    assert r.xt_texto == "-12·e^(-2·t)"
    assert r.inicial == "-12" and r.final == "0"
    assert float(r.evalua(Fraction(1, 2))) == pytest.approx(-12 / exp(1), rel=1e-15)


# --------------------------------------------------------------------------- #
# Segundo orden: polos reales y complejos, contra el numérico
# --------------------------------------------------------------------------- #

def test_rlc_polos_reales():
    r = LC.resolver_laplace(rlc("2.5 ohm"), "n3")
    assert r.estado == "SOLVED"
    assert r.polos == "s·(s+2)·(s+1/2)"
    assert r.xt_texto == "10+10/3·e^(-2·t)−40/3·e^(-1/2·t)"
    assert r.inicial == "0" and r.final == "10"
    assert abs(r.evalua(Fraction(0))) < Decimal("1e-20")   # Decimal, no exacto
    assert r.sello is not None and r.sello.ok


def test_rlc_polos_complejos_la_cuadratica_irreducible():
    r = LC.resolver_laplace(rlc("1 ohm"), "n3")
    assert r.estado == "SOLVED"
    assert r.polos == "s·(s^2 + s + 1)"
    assert "cos(" in r.xt_texto and "sin(" in r.xt_texto
    assert r.inicial == "0" and r.final == "10"


def test_rlc_segundo_orden_contra_el_transitorio_numerico():
    # El motor numérico (TR) es otro camino: los puntos deben caer dentro de
    # su discretización (medido ≈ 5·10⁻⁴; se exige < 10⁻³)
    r = LC.resolver_laplace(rlc("2.5 ohm"), "n3")
    res = SIM.corre(rlc("2.5 ohm"),
                    SIM.Analisis("TRAN", {"mira": "n3", "tstop": "0.5"}))
    peor = Decimal(0)
    for t, y in res.puntos:
        mano = r.evalua(t)
        if max(abs(mano), abs(y)) > Decimal("1e-9"):
            peor = max(peor, abs(mano - y) / max(abs(mano), abs(y)))
    assert peor < Decimal("1e-3")


# --------------------------------------------------------------------------- #
# Régimen permanente previo, y lo que se declara
# --------------------------------------------------------------------------- #

def test_condiciones_previas_del_condensador():
    assert LC.condiciones_previas(rc()) == {"C1": Fraction(5)}


def test_condiciones_previas_de_la_bobina():
    assert LC.condiciones_previas(rl()) == {"L1": Fraction(3)}   # 12 V / 4 Ω


def test_condiciones_previas_con_dos_almacenadores_se_rechaza():
    with pytest.raises(UnsupportedElementError):
        LC.condiciones_previas(rlc("2.5 ohm"))


def test_condiciones_previas_sin_almacenadores_se_rechaza():
    c = Circuit("div")
    c.add(comp("V1", "V", "12 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "2 kohm", {"1": "n1", "2": "n2"}))
    with pytest.raises(EntradaInvalida):
        LC.condiciones_previas(c)


def test_diodo_se_declara_no_soportado():
    c = Circuit("con-diodo")
    c.add(comp("V1", "V", "5 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "n1", "2": "n2"}))
    c.add(Component("D1", "D", None, {"A": "n2", "K": "0"}))
    r = LC.resolver_laplace(c, "n2")
    assert r.estado == "UNSUPPORTED"
    assert "Laplace" in r.motivo
    assert r.sello is None


def test_fuente_dependiente_entra_en_s():
    # 2026-11-07: antes UNSUPPORTED; ahora E/G/H/F/O entran en el MNA en s
    # (ver test_circuits_ci2_laplace_dependientes.py). Sin almacenadores:
    # V(n2, s) = (5/2)/s, el divisor, y el sello del MNA exacto la contrasta
    c = Circuit("con-vcvs")
    c.add(comp("V1", "V", "5 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "n1", "2": "n2"}))
    c.add(comp("R2", "R", "1 kohm", {"1": "n2", "2": "0"}))
    malo = Circuit("e-con-voltios")
    for x in c.components:
        malo.add(x)
    malo.add(Component("E1", "E", q("2 V"), {"+": "n3", "-": "0"},
                       {"cp": "n2", "cn": "0"}))
    # una ganancia con dimensión de tensión no es una E: se rechaza en voz alta
    r = LC.resolver_laplace(malo, "n2")
    assert r.estado == "INVALID_INPUT" and "dimensión" in r.motivo
    c.add(Component("E1", "E", q("2"), {"+": "n3", "-": "0"},
                    {"cp": "n2", "cn": "0"}))
    r = LC.resolver_laplace(c, "n2")
    assert r.estado == "SOLVED" and r.sello.ok
    assert r.vs_texto == "(5/2)/s"
    r3 = LC.resolver_laplace(c, "n3")
    assert r3.estado == "SOLVED" and r3.vs_texto == "5/s"   # E1 = 2·V(n2)


def test_sin_tope_de_incognitas_cadena_de_41_contra_el_divisor():
    # 2026-11-08: sin tope (antes 24, y antes 8). Una cadena de 40 R iguales de
    # n0 a masa: 40 nudos + 1 fuente = 41 incógnitas; V(n_k) = 10·(40 − k)/40 / s
    c = Circuit("larga")
    c.add(comp("V1", "V", "10 V", {"+": "n0", "-": "0"}))
    for k in range(1, 41):
        c.add(comp(f"R{k}", "R", "1 kohm",
                   {"1": f"n{k - 1}", "2": f"n{k}" if k < 40 else "0"}))
    assert not hasattr(LC, "TOPE_INCOGNITAS")
    for k in (1, 17, 39):
        r = LC.resolver_laplace(c, f"n{k}")
        assert r.estado == "SOLVED" and r.sello.ok, r.motivo
        v = LC.tension_en_s(c, f"n{k}")
        for s_ in (Fraction(1, 3), Fraction(7)):
            assert v.evalua(s_) == Fraction(10 * (40 - k), 40) / s_


def test_nudo_inexistente_y_nudo_de_referencia():
    r = LC.resolver_laplace(rc(), "no_existe")
    assert r.estado == "INVALID_INPUT" and "no tiene el nudo" in r.motivo
    r = LC.resolver_laplace(rc(), "0")
    assert r.estado == "SOLVED" and r.vs_texto == "0" and r.xt_texto == "0"


def test_sin_referencia_se_declara_entrada_invalida():
    c = Circuit("flotante")
    c.add(comp("V1", "V", "5 V", {"+": "a", "-": "b"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "b"}))
    r = LC.resolver_laplace(c, "a")
    assert r.estado == "INVALID_INPUT"


def test_sistema_singular_se_declara():
    # Dos fuentes de tensión ideales en paralelo: sin solución única
    c = Circuit("dos-fuentes")
    c.add(comp("V1", "V", "5 V", {"+": "n1", "-": "0"}))
    c.add(comp("V2", "V", "7 V", {"+": "n1", "-": "0"}))
    r = LC.resolver_laplace(c, "n1")
    assert r.estado == "INVALID_INPUT" and "singular" in r.motivo


# --------------------------------------------------------------------------- #
# Determinismo, traza y el servicio
# --------------------------------------------------------------------------- #

def test_digest_reproducible_y_distinto_por_nudo():
    a = LC.resolver_laplace(rc(), "n2")
    b = LC.resolver_laplace(rc(), "n2")
    assert a.digest == b.digest
    assert LC.resolver_laplace(rc(), "n1").digest != a.digest


def test_traza_cuenta_las_fases_y_el_porque():
    traza = Traza()
    LC.resolver_laplace(rc(), "n2", {"C1": Fraction(0)}, traza=traza)
    fases = {p.fase for p in traza.pasos}
    assert {"CLASSIFY", "FORMULATE", "SOLVE", "VERIFY"} <= fases
    assert all(p.motivo for p in traza.pasos)
    assert len(traza) >= 5


def test_tension_en_s_es_el_reutilizable():
    v = LC.tension_en_s(rc(), "n2")
    assert isinstance(v, LC.Racional)
    assert v.texto() == "5000/(s^2 + 1000*s)"
    assert v.evalua(Fraction(1)) == Fraction(5000, 1001)
    with pytest.raises(EntradaInvalida):
        LC.tension_en_s(rc(), "n9")


@pytest.fixture()
def core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


def test_servicio_respuesta_laplace(core):
    from academic_core.application.circuits import LaplaceView
    svc = core.engineering
    svc.create_project("p1")
    svc.save_circuit("p1", rc(), "rc al escalón")
    v = svc.respuesta_laplace("p1", "rc", "n2")
    assert isinstance(v, LaplaceView) and v.ok
    assert v.nodo == "n2" and v.vs_texto and v.xt_texto
    assert v.inicial == "0" and v.final == "5"
    assert "verificado" in v.sello


def test_servicio_respuesta_laplace_desde_el_permanente(core):
    svc = core.engineering
    svc.create_project("p2")
    svc.save_circuit("p2", rc(), "rc cargado desde t<0")
    v = svc.respuesta_laplace("p2", "rc", "n2", previo=True)
    # cargado a 5 V y la fuente ya estaba: el escalón de la fuente (5/s) y la
    # c.i. (5 V) se cancelan → no hay transitorio
    assert v.ok and v.xt_texto == "5"
