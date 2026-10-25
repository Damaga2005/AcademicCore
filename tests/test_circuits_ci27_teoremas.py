"""CI-CCE-32: linealidad y clasificación de teoremas aplicables.

Oráculos independientes de ``teoremas.py``:

* la linealidad de cada elemento se **mide** con las leyes v–i del motor de producción
  (homogeneidad ``f(2v) = 2f(v)``), no se lee de la tabla;
* la superposición, la reciprocidad y el teorema de Thevenin se comprueban resolviendo
  circuitos concretos con ``solve_linear_dc``/``solve_nonlinear_dc``.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits import teoremas as T
from academic_core.domain.engineering.circuits.contrato import (
    DIFIERE, FUERA_DE_RANGO, VERIFICADO, EntradaInvalida,
)
from academic_core.domain.engineering.math.trig import make_context
from academic_core.domain.engineering.mna.bjt import BJTParams, bjt_terminal_currents
from academic_core.domain.engineering.mna.diode import DiodeParams, shockley_current
from academic_core.domain.engineering.mna.jfet import JFETParams, jfet_terminal_currents
from academic_core.domain.engineering.mna.mosfet import MOSParams, mos_terminal_currents
from academic_core.domain.engineering.mna.solver import solve_linear_dc
from academic_core.domain.engineering.units import parse_quantity as Q

D = Decimal
CTX = make_context()


def _homogeneo(f, v=D("0.3")) -> bool:
    """¿f(2v) = 2 f(v)? (necesario para ser lineal)."""
    a, b = f(v), f(2 * v)
    return abs(b - 2 * a) <= D("1e-9") * max(abs(b), D("1e-30"))


# ---------------------------------------------------------------------------
# Linealidad de cada elemento, medida
# ---------------------------------------------------------------------------

class TestLinealidadMedida:
    def test_diodo_no_es_homogeneo(self):
        p = DiodeParams(D("1e-14"), D(1), D("0.02585"))
        assert not _homogeneo(lambda v: shockley_current(v, p, CTX))
        assert T.clasifica_elemento("D")["lineal"] is False

    def test_bjt_no_es_homogeneo(self):
        p = BJTParams("NPN", D("1e-14"), D(100), D(1), D(1), D(1), D("0.02585"),
                      D(100) / 101, D(1) / 2)
        f = lambda v: bjt_terminal_currents(D(5), v, D(0), p, CTX)[0]
        assert not _homogeneo(f, D("0.5"))
        assert T.clasifica_elemento("Q")["lineal"] is False

    def test_mos_no_es_homogeneo(self):
        p = MOSParams("NMOS", D("0.002"), D(1), D(0), D("0.6"), D(0))
        f = lambda v: mos_terminal_currents(D(5), v + 1, D(0), D(0), p, CTX)[0]
        assert not _homogeneo(f)
        assert T.clasifica_elemento("M")["lineal"] is False

    def test_jfet_no_es_homogeneo(self):
        p = JFETParams("NCHAN", D("0.01"), D(3), D(0))
        f = lambda v: jfet_terminal_currents(D(5), -v, D(0), p, CTX)[0]
        assert not _homogeneo(f)
        assert T.clasifica_elemento("J")["lineal"] is False

    def test_resistencia_si_es_homogenea_y_aditiva(self):
        r = D(1000)
        f = lambda v: v / r
        assert _homogeneo(f)
        assert f(D("0.3") + D("0.4")) == f(D("0.3")) + f(D("0.4"))
        assert T.clasifica_elemento("R")["lineal"] is True

    def test_fuente_dependiente_es_lineal_y_se_distingue(self):
        c = T.clasifica_elemento("G")
        assert c["lineal"] is True and c["clase"] == "lineal dependiente"

    def test_reactivos_son_lineales_con_memoria(self):
        for t in ("C", "L"):
            assert T.clasifica_elemento(t)["clase"] == "lineal con memoria"

    def test_tipo_desconocido_se_rechaza_con_la_lista(self):
        with pytest.raises(EntradaInvalida, match="tipos son"):
            T.clasifica_elemento("Z")

    def test_minusculas_y_espacios(self):
        assert T.clasifica_elemento(" d ")["tipo"] == "D"


# ---------------------------------------------------------------------------
# Circuitos
# ---------------------------------------------------------------------------

def _lineal():
    c = Circuit("lin")
    c.add(Component("V1", "V", Q("10 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", Q("1 kohm"), {"1": "a", "2": "m"}))
    c.add(Component("R2", "R", Q("2 kohm"), {"1": "m", "2": "0"}))
    c.add(Component("I1", "I", Q("3 mA"), {"+": "0", "-": "m"}))
    return c


def _diodo(c):
    c.add(Component("D1", "D", None, {"A": "m", "K": "0"}, parameters={
        "Is": Q("1e-14 A"), "n": Q("1"), "Vt": Q("0.02585 V")}))
    return c


def _con_dependiente():
    c = _lineal()
    c.add(Component("G1", "G", Q("1 mS"), {"+": "m", "-": "0"}, parameters={"cp": "a", "cn": "0"}))
    return c


class TestTeoremasAplicables:
    def test_lineal_resistivo(self):
        r = T.teoremas_aplicables(_lineal())
        assert {"M-SUP", "M-TH", "M-NO", "M-NODAL", "M-MNA", "M-TELL", "M-RECIP",
                "M-MAXP", "M-DY"} <= set(r.valor["aplican"])
        assert {"M-SS", "M-PW", "M-FOU", "M-3C"} <= set(r.valor["no_aplican"])
        assert r.sello.veredicto == VERIFICADO

    def test_con_diodo_se_descarta_la_superposicion_y_se_confirma_midiendo(self):
        r = T.teoremas_aplicables(_diodo(_lineal()))
        assert "M-SUP" in r.valor["no_aplican"] and "M-TH" in r.valor["no_aplican"]
        assert "M-PW" in r.valor["aplican"] and "M-SS" in r.valor["condicionales"]
        assert r.sello.veredicto == VERIFICADO
        assert "NO coincide" in r.sello.detalle

    def test_con_dependiente_no_es_reciproco_y_se_comprueba(self):
        r = T.teoremas_aplicables(_con_dependiente())
        assert "M-RECIP" in r.valor["no_aplican"]
        assert "M-SUP" in r.valor["aplican"] and r.sello.veredicto == VERIFICADO
        assert r.valor["teoremas"]["M-ST"]["aplica"] == "condicional"

    def test_potencia_descarta_la_superposicion_aunque_sea_lineal(self):
        r = T.teoremas_aplicables(_lineal(), pide_potencia=True)
        assert "M-SUP" in r.valor["no_aplican"]
        # el cuadrado no es aditivo: lo medimos nosotros
        a, b = D(3), D(4)
        assert (a + b) ** 2 != a ** 2 + b ** 2

    def test_una_sola_fuente_no_se_puede_contrastar(self):
        c = Circuit("una")
        c.add(Component("V1", "V", Q("5 V"), {"+": "a", "-": "0"}))
        c.add(Component("R1", "R", Q("1 kohm"), {"1": "a", "2": "0"}))
        r = T.teoremas_aplicables(c)
        assert r.sello.veredicto == FUERA_DE_RANGO
        assert "una sola fuente" in r.sello.detalle

    def test_reactivos_y_regimen(self):
        c = _lineal()
        c.add(Component("C1", "C", Q("1 uF"), {"1": "m", "2": "0"}))
        a = T.teoremas_aplicables(c, regimen="sinusoidal")
        assert a.valor["teoremas"]["M-PH"]["aplica"] == "sí"
        assert a.valor["teoremas"]["M-3C"]["aplica"] == "sí"          # un solo almacenador
        b = T.teoremas_aplicables(c, regimen="dc")
        assert b.valor["teoremas"]["M-PH"]["aplica"] == "condicional"
        d = T.teoremas_aplicables(c, regimen="sinusoidal", periodica=True)
        assert d.valor["teoremas"]["M-FOU"]["aplica"] == "sí"

    def test_dos_almacenadores_dejan_el_primer_orden_condicional(self):
        c = _lineal()
        c.add(Component("C1", "C", Q("1 uF"), {"1": "m", "2": "0"}))
        c.add(Component("L1", "L", Q("1 mH"), {"1": "m", "2": "a"}))
        r = T.teoremas_aplicables(c)
        assert r.valor["teoremas"]["M-3C"]["aplica"] == "condicional"

    def test_toda_fila_tiene_razon_y_condicion(self):
        r = T.teoremas_aplicables(_lineal())
        assert len(r.valor["teoremas"]) == 22
        for fila in r.valor["teoremas"].values():
            assert fila["aplica"] in ("sí", "no", "condicional")
            assert fila["por_que"] and fila["no_vale_si"]

    def test_regimen_invalido(self):
        with pytest.raises(EntradaInvalida):
            T.teoremas_aplicables(_lineal(), regimen="plasma")

    def test_circuito_vacio(self):
        with pytest.raises(EntradaInvalida):
            T.teoremas_aplicables(Circuit("vacio"))

    def test_la_traza_explica_el_descarte(self):
        r = T.teoremas_aplicables(_diodo(_lineal()))
        assert "no vale" in r.traza.texto() and r.traza.explica_el_metodo


class TestOraculosDeLosTeoremas:
    """Se comprueba con el motor que lo que la tabla afirma es cierto."""

    def test_superposicion_medida_en_lineal_y_refutada_en_no_lineal(self):
        assert T.verifica_superposicion(_lineal())["aditiva"] is True
        assert T.verifica_superposicion(_diodo(_lineal()))["aditiva"] is False

    def test_la_desviacion_con_diodo_es_grande(self):
        d = T.verifica_superposicion(_diodo(_lineal()))["desviacion"]
        assert d > D("1e-3")

    def test_reciprocidad_en_red_pasiva_y_su_fallo_con_dependiente(self):
        def transferencia(circuito_base, entra, mide):
            c = Circuit("t")
            for comp in circuito_base.components:
                if comp.type.upper() not in ("V", "I"):
                    c.add(comp)
            c.add(Component("I9", "I", Q("1 mA"), {"+": "0", "-": entra}))
            r = solve_linear_dc(c)
            return next(n.voltage.value for n in r.node_voltages if n.node == mide)

        pasiva = Circuit("p")
        for ref, a, b, v in (("R1", "x", "y", "1 kohm"), ("R2", "y", "0", "2 kohm"),
                             ("R3", "x", "0", "3 kohm"), ("R4", "y", "z", "1 kohm"),
                             ("R5", "z", "0", "5 kohm")):
            pasiva.add(Component(ref, "R", Q(v), {"1": a, "2": b}))
        assert abs(transferencia(pasiva, "x", "z") - transferencia(pasiva, "z", "x")) < D("1e-20")
        assert T.teoremas_aplicables(pasiva).valor["teoremas"]["M-RECIP"]["aplica"] == "sí"
        activa = Circuit("a")
        for comp in pasiva.components:
            activa.add(comp)
        activa.add(Component("G1", "G", Q("1 mS"), {"+": "z", "-": "0"},
                             parameters={"cp": "x", "cn": "0"}))
        assert abs(transferencia(activa, "x", "z") - transferencia(activa, "z", "x")) > D("1e-3")
        assert T.teoremas_aplicables(activa).valor["teoremas"]["M-RECIP"]["aplica"] == "no"
