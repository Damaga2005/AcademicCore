# SPDX-License-Identifier: MIT
"""CI-1: el motor de pasos y solvers DC.

Cada método se comprueba contra el MNA de producción y contra el banco
canónico de CI-0 (que no usa ninguno de estos códigos): si un método dice
lo mismo que dos caminos independientes, vale; si no, la verificación lo
caza antes de mostrarse. La mitad de las pruebas son el caso malo: lo no
aplicable se rechaza con motivo y alternativa, nunca en silencio.
"""

from __future__ import annotations

from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import (
    metodo_mallas, metodo_millman, metodo_mna, metodo_nodal,
    metodo_reduccion, metodo_superposicion, metodo_thevenin,
)
from academic_core.domain.circuits.circuits import solver as S
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import (
    InvarianteRota,
)
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.circuits.perfil import clasifica
from academic_core.domain.circuits.circuits.selector import elige
from academic_core.domain.circuits.mna.errors import (
    MissingReferenceError, UnsupportedElementError,
)
from academic_core.domain.circuits.units import parse_quantity as q


def comp(ref, tipo, valor, pines):
    return Component(ref, tipo, q(valor) if valor else None, pines)


def _cerca(a: Fraction, b: Fraction, tol: Fraction = Fraction(1, 10 ** 9)):
    """Igualdad exacta o relativa (el MNA presenta en Decimal)."""
    if a == b == 0:
        return True
    return abs(a - b) / max(abs(a), abs(b)) <= tol


def malla_simple():
    c = Circuit("malla")
    c.add(comp("V1", "V", "2 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "2 ohm", {"1": "n1", "2": "n2"}))
    c.add(comp("R2", "R", "4 ohm", {"1": "n2", "2": "0"}))
    return c


def doble_malla():
    c = Circuit("doble")
    c.add(comp("V1", "V", "12 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "4 ohm", {"1": "n1", "2": "n2"}))
    c.add(comp("V2", "V", "6 V", {"+": "n3", "-": "0"}))
    c.add(comp("R2", "R", "6 ohm", {"1": "n3", "2": "n2"}))
    c.add(comp("R3", "R", "3 ohm", {"1": "n2", "2": "0"}))
    return c


def divisor_cargado():
    c = Circuit("divisor")
    c.add(comp("V1", "V", "12 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "2 kohm", {"1": "n1", "2": "n2"}))
    c.add(comp("R2", "R", "4 kohm", {"1": "n2", "2": "0"}))
    c.add(comp("R3", "R", "4 kohm", {"1": "n2", "2": "0"}))
    return c


def millman():
    c = Circuit("mil")
    c.add(comp("V1", "V", "12 V", {"+": "a", "-": "m1"}))
    c.add(comp("R1", "R", "4 ohm", {"1": "m1", "2": "0"}))
    c.add(comp("V2", "V", "6 V", {"+": "a", "-": "m2"}))
    c.add(comp("R2", "R", "6 ohm", {"1": "m2", "2": "0"}))
    c.add(comp("R3", "R", "12 ohm", {"1": "a", "2": "0"}))
    return c


def con_corriente():
    c = Circuit("cc")
    c.add(comp("I1", "I", "2 A", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "3 ohm", {"1": "n1", "2": "0"}))
    c.add(comp("R2", "R", "6 ohm", {"1": "n1", "2": "0"}))
    return c


ESPERA = {
    "malla": ({"n1": Fraction(2), "n2": Fraction(4, 3)},
              {"R1": Fraction(1, 3)}),
    "doble": ({"n2": Fraction(16, 3)},
              {"R1": Fraction(5, 3), "R2": Fraction(1, 9),
               "V1": Fraction(-5, 3)}),
    "divisor": ({"n2": Fraction(6)}, {"R1": Fraction(3, 1000)}),
    "mil": ({"a": Fraction(8)}, {"R3": Fraction(2, 3)}),
}


# ---------------------------------------------------------------------------
# 1. la tubería resuelve y sella los canónicos
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("fclocks,nombre", [
    (malla_simple, "malla"), (doble_malla, "doble"),
    (divisor_cargado, "divisor"), (millman, "mil"),
])
def test_la_tuberia_resuelve_y_sella(fclocks, nombre):
    inf = S.resolver_dc(fclocks())
    assert inf.sello is not None and inf.sello.ok, inf.sello
    tens, corr = ESPERA[nombre]
    for k, v in tens.items():
        assert inf.solucion.tensiones[k] == v, (nombre, k)
    for k, v in corr.items():
        assert inf.solucion.corrientes[k] == v, (nombre, k)
    assert inf.digest == S.resolver_dc(fclocks()).digest


def test_doble_malla_sale_por_millman_con_justificación():
    inf = S.resolver_dc(doble_malla())
    assert inf.metodo == "MILLMAN"
    assert inf.traza.pasos[1].motivo  # por qué este
    assert inf.traza.pasos[1].motivo_no  # y por qué no otros


def test_malla_simple_empata_y_gana_nodal():
    inf = S.resolver_dc(malla_simple())
    assert inf.metodo in ("NODAL", "SERIE_PARALELO")


# ---------------------------------------------------------------------------
# 2. cada método forzado da lo mismo
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("metodo", ["NODAL", "MALLAS", "MNA", "SUPERPOSICION",
                                    "MILLMAN"])
def test_doble_malla_por_cada_metodo(metodo):
    inf = S.resolver_dc(doble_malla(), metodo=metodo)
    assert inf.metodo == metodo and inf.sello.ok
    assert _cerca(inf.solucion.tensiones["n2"], Fraction(16, 3))
    assert _cerca(inf.solucion.corrientes["R1"], Fraction(5, 3))


def test_reduccion_en_malla_simple():
    inf = S.resolver_dc(malla_simple(), metodo="SERIE_PARALELO")
    assert inf.solucion.corrientes["R1"] == Fraction(1, 3)
    assert inf.solucion.tensiones["n2"] == Fraction(4, 3)


def test_thevenin_del_divisor():
    # divisor SIN carga: el clásico Vth=8, Rth=4/3k
    c = Circuit("div")
    c.add(comp("V1", "V", "12 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "2 kohm", {"1": "n1", "2": "n2"}))
    c.add(comp("R2", "R", "4 kohm", {"1": "n2", "2": "0"}))
    inf = S.resolver_dc(c, objetivo="THEVENIN", puerto=("n2", "0"))
    assert inf.equivalente["Vth"] == Fraction(8)
    assert inf.equivalente["Rth"] == Fraction(4000, 3)
    assert inf.sello.ok


def test_thevenin_con_carga_usa_el_puerto_tal_cual():
    # con R3 cargando: el puerto presenta 6 V y 1 k (el equivalente es del
    # circuito tal cual, carga incluida; así lo dice el runner)
    inf = S.resolver_dc(divisor_cargado(), objetivo="THEVENIN",
                        puerto=("n2", "0"))
    assert inf.equivalente["Vth"] == Fraction(6)
    assert inf.equivalente["Rth"] == Fraction(1000)
    assert inf.sello.ok


def test_norton_del_divisor():
    inf = S.resolver_dc(divisor_cargado(), objetivo="NORTON",
                        puerto=("n2", "0"))
    assert _cerca(inf.equivalente["In"], Fraction(3, 500))  # 8/(4k/3)
    assert inf.sello.ok


def test_aportes_suman_la_solucion():
    inf = S.resolver_dc(doble_malla(), objetivo="APORTES")
    assert inf.metodo == "SUPERPOSICION" and inf.sello.ok
    auto = S.resolver_dc(doble_malla())
    for k, v in auto.solucion.tensiones.items():
        assert _cerca(inf.solucion.tensiones[k], v)


# ---------------------------------------------------------------------------
# 3. el selector justifica y descarta con motivo
# ---------------------------------------------------------------------------


def test_el_selector_puntua_por_incognitas():
    p = clasifica(doble_malla())
    e = elige(p, doble_malla())
    assert e.metodo == "MILLMAN" and e.coste == 1
    assert e.motivo and e.descartados


def test_forzar_mallas_con_corriente_resuelve_con_supermalla():
    # CI-CCE-06: antes se negaba (limitación); ahora lo resuelve y coincide con NODAL y MNA
    inf = S.resolver_dc(con_corriente(), metodo="MALLAS")
    assert inf.metodo == "MALLAS" and inf.sello.ok
    for otro in ("NODAL", "MNA"):
        assert inf.solucion.tensiones == S.resolver_dc(con_corriente(), metodo=otro).solucion.tensiones


def test_forzar_lo_inexistente_se_niega():
    with pytest.raises(EntradaInvalida):
        S.resolver_dc(malla_simple(), metodo="LAPLACE")


# ---------------------------------------------------------------------------
# 4. lo no aplicable se rechaza con motivo y alternativa
# ---------------------------------------------------------------------------


def test_condensador_remite_a_ci2():
    c = malla_simple()
    c.add(comp("C1", "C", "1 uF", {"1": "n2", "2": "0"}))
    with pytest.raises(UnsupportedElementError) as exc:
        S.resolver_dc(c)
    assert "CI-2" in str(exc.value)


def test_diodo_remite_a_ci9():
    c = malla_simple()
    c.add(comp("D1", "D", None, {"A": "n2", "K": "0"}))
    with pytest.raises(UnsupportedElementError) as exc:
        S.resolver_dc(c)
    assert "CI-9" in str(exc.value)


def test_sin_referencia_falla_claro():
    c = Circuit("flota")
    c.add(comp("R1", "R", "10 ohm", {"1": "a", "2": "b"}))
    with pytest.raises(MissingReferenceError):
        S.resolver_dc(c)


def test_thevenin_sin_puerto_falla_claro():
    with pytest.raises(EntradaInvalida):
        S.resolver_dc(malla_simple(), objetivo="THEVENIN")


def test_millman_sin_par_se_niega():
    # puente sin diagonal: ningún par concentra las ramas
    c = Circuit("puente")
    c.add(comp("V1", "V", "12 V", {"+": "a", "-": "0"}))
    c.add(comp("R1", "R", "4 ohm", {"1": "a", "2": "b"}))
    c.add(comp("R2", "R", "6 ohm", {"1": "b", "2": "0"}))
    c.add(comp("R3", "R", "4 ohm", {"1": "a", "2": "e"}))
    c.add(comp("R4", "R", "6 ohm", {"1": "e", "2": "0"}))
    ok, motivo = metodo_millman.aplicable(c, clasifica(c))
    assert not ok and ("NODAL" in motivo or "MNA" in motivo)


def test_reduccion_con_dos_fuentes_se_niega():
    ok, _mot = metodo_reduccion.aplicable(
        doble_malla(), clasifica(doble_malla()))
    assert not ok


# ---------------------------------------------------------------------------
# 5. la traza es E0 y el informe se lee
# ---------------------------------------------------------------------------


def test_la_traza_cubre_las_fases_y_convierte_a_e0():
    inf = S.resolver_dc(doble_malla())
    fases = [p.fase for p in inf.traza.pasos]
    for f in ("CLASSIFY", "CHOOSE_METHOD", "ASSUME", "RESULT", "VERIFY"):
        assert f in fases
    e0 = inf.traza.a_e0()
    assert len(e0.steps) == len(inf.traza.pasos)
    assert inf.traza.digest() == S.resolver_dc(
        doble_malla()).traza.digest()


def test_el_informe_se_lee():
    texto = S.resolver_dc(malla_simple()).texto()
    assert "V(n2) = 4/3" in texto and "verificado" in texto


def test_las_hipotesis_van_confirmadas():
    inf = S.resolver_dc(malla_simple())
    assert inf.hipotesis and all(
        h.estado == "CONFIRMADA" for h in inf.hipotesis)


# ---------------------------------------------------------------------------
# 6. dependientes van por MNA
# ---------------------------------------------------------------------------


def test_fuente_dependiente_elige_mna():
    c = Circuit("dep")
    c.add(comp("V1", "V", "10 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "2 ohm", {"1": "n1", "2": "n2"}))
    c.add(comp("R2", "R", "3 ohm", {"1": "n2", "2": "0"}))
    c.add(comp("E1", "E", "2", {"+": "n3", "-": "0"}))
    c.components[-1].parameters.update(
        {"kind": "VCVS", "gain": "2", "cp": "n2", "cn": "0"})
    c.add(comp("R3", "R", "4 ohm", {"1": "n3", "2": "0"}))
    inf = S.resolver_dc(c)
    assert inf.metodo == "MNA" and inf.sello.ok


def test_dos_puertos_de_opamp_no_lo_intenta_nodal():
    c = Circuit("op")
    c.add(comp("V1", "V", "1 V", {"+": "i", "-": "0"}))
    c.add(comp("R1", "R", "10 ohm", {"1": "i", "2": "n"}))
    c.add(comp("R2", "R", "10 ohm", {"1": "n", "2": "o"}))
    c.add(comp("O1", "O", None, {"+": "0", "-": "n", "o": "o"}))
    inf = S.resolver_dc(c)
    assert inf.metodo == "MNA" and inf.sello.ok
    assert inf.solucion.tensiones["o"] == Fraction(-1)
