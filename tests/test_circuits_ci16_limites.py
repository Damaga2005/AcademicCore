# SPDX-License-Identifier: MIT
"""CI-16 §19.2, filas E7 y E9: tamaño de fichero importado (20 MB) y longitud de una expresión (4 096).

Decisión del 2026-11-23 (opción A): el código se ajusta al spec.
- **E7:** antes había cinco topes de fichero importado: 16 MiB (`formato`), 20 MiB (SPICE), 2 MiB
  (`.lib` y ejercicios B.2) y 1 MB (biblioteca de componentes). Ahora hay **uno**,
  `formato.MAX_CIRCUIT_FILE_BYTES` = 20 MiB, que cumple «20 MB» con las dos lecturas (10⁶ o 2²⁰).
- **E9:** las expresiones de usuario (`.param`, valores `{…}` del editor y de `.MODEL`) pasan todas
  por `spice_expr.evalua`, que antes cortaba en 2 000 caracteres y ahora en 4 096.

Fronteras: justo en el tope se acepta, uno más se rechaza **por tamaño**, y una entrada entre el tope
viejo y el nuevo ya no se rechaza por tamaño (si falla, es por su contenido).

Qué **no** cubre: el tope de 256 caracteres de `symbolic/expr.py`, el motor simbólico que comparte
MathLab. Cambiarlo afectaría a otro laboratorio y queda fuera de alcance (matriz E9). Tampoco el
tiempo de importar un fichero de 20 MiB, que no se ha medido.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.domain.circuits.circuits import biblioteca_componentes as BC
from academic_core.domain.circuits.circuits import formato as F
from academic_core.domain.circuits.circuits import importa_lib as IL
from academic_core.domain.circuits.circuits import parametros as P
from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.circuits import spice_expr as SE
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.exercises import importa as EJ

MIB = 1024 * 1024


def test_un_solo_tope_de_fichero_y_cumple_los_20_mb_del_spec():
    tope = F.MAX_CIRCUIT_FILE_BYTES
    assert tope == 20 * MIB and tope >= 20 * 10**6
    assert SP.MAX_BYTES == IL.MAX_BYTES == BC.MAX_BYTES == EJ.MAX_BYTES == tope


_POR_TAMANO = ("supera", "más de", "de más de", "demasiado")


def _rechazo_por_tamano(fn, texto) -> bool:
    try:
        fn(texto)
    except Exception as exc:           # noqa: BLE001 — se mira el motivo, no el tipo
        msg = str(exc).lower()
        return any(p in msg for p in _POR_TAMANO) and ("byte" in msg or "mb" in msg)
    return False


IMPORTADORES = {
    "biblioteca de componentes": BC.ComponentLibrary.from_json,
    "lib de fabricante": lambda t: IL.importa_lib(t, "x.lib", "prueba"),
    "ejercicios B.2": EJ.importa_json,
}


@pytest.mark.parametrize("nombre", sorted(IMPORTADORES))
def test_frontera_de_tamano_de_cada_importador(nombre):
    fn = IMPORTADORES[nombre]
    assert _rechazo_por_tamano(fn, " " * (F.MAX_CIRCUIT_FILE_BYTES + 1)), "uno más: por tamaño"
    # entre el tope viejo (≤ 2 MiB) y el nuevo: ya no se rechaza por tamaño
    assert not _rechazo_por_tamano(fn, " " * (3 * MIB))


def test_un_fichero_de_17_mib_ya_no_se_rechaza_por_tamano_en_formato():
    """El tope viejo de `formato` (16 MiB) cubría Touchstone, `.raw`, `circuits/1` y proyecto."""
    texto = "{" + " " * (17 * MIB) + "}"
    try:
        F.lee_json_limitado(texto)
    except EntradaInvalida as exc:
        assert "supera" not in str(exc), exc
    with pytest.raises(EntradaInvalida, match="supera"):
        F.lee_json_limitado(" " * (F.MAX_CIRCUIT_FILE_BYTES + 1))


def _expr(longitud: int) -> tuple[str, Decimal]:
    """«10+1+1…» de exactamente `longitud` caracteres y su valor (calculado aparte)."""
    unos = (longitud - 2) // 2
    cabeza = "1" * (longitud - 2 * unos)
    return cabeza + "+1" * unos, Decimal(cabeza) + unos


@pytest.mark.parametrize("n", [4095, 4096])
def test_una_expresion_de_hasta_4096_caracteres_se_evalua(n):
    texto, valor = _expr(n)
    assert len(texto) == n
    assert SE.evalua(texto) == valor
    assert SE.evalua("{" + texto + "}") == valor            # las llaves no cuentan
    assert P.entorno({"a": texto})["a"] == valor             # vía `.param`


def test_una_expresion_de_4097_caracteres_se_rechaza():
    texto, _ = _expr(4097)
    with pytest.raises(EntradaInvalida, match="demasiado larga"):
        SE.evalua(texto)
    with pytest.raises(EntradaInvalida, match="demasiado larga"):
        P.entorno({"a": texto})


def test_el_tope_viejo_de_2000_ya_no_corta():
    texto, valor = _expr(3000)
    assert SE.evalua(texto) == valor
    c, inf = SP.parse_spice(f"t\n.param RA={{{texto}}}\nV1 a 0 1\nR1 a 0 {{RA}}\n.end\n")
    assert not inf.ignoradas, inf.ignoradas
    assert next(x for x in c.components if x.ref == "R1").value.to_base() == valor


# -- E8: profundidad de subcircuitos (16) -----------------------------------------------------

def _cadena_de_hojas(niveles: int):
    """`niveles` hojas anidadas: top → h0 → h1 → … → h(n-1), que contiene la resistencia."""
    from academic_core.domain.circuits.circuit import BLOCK, Circuit, Component
    from academic_core.domain.circuits.circuits.bloques import SubSheet
    from academic_core.domain.circuits.units import parse_quantity as q

    def inst(nombre, a="l", b="r"):    # como `instancia()` de test_circuits_bloques.py
        return Component("X1", BLOCK, None, {"l": a, "r": b},
                         {"sheet": nombre, "pins": [["l", "l"], ["r", "r"]]}, {})
    bib = {}
    for i in range(niveles):
        c = Circuit(f"h{i}")
        if i == niveles - 1:
            c.add(Component("R1", "R", q("1 kohm"), {"1": "l", "2": "r"}))
        else:
            c.add(inst(f"h{i + 1}"))
        bib[f"h{i}"] = SubSheet(f"h{i}", (("l", "l"), ("r", "r")), c)
    top = Circuit("top")
    top.add(inst("h0", "a", "b"))
    return top, bib


def test_bloques_del_editor_admiten_16_niveles_por_defecto_y_rechazan_17():
    from academic_core.domain.circuits.circuits.bloques import (
        LIMITE_PROFUNDIDAD,
        aplanar,
    )
    assert LIMITE_PROFUNDIDAD == SP.MAX_PROFUNDIDAD_SUBCKT == 16
    top, bib = _cadena_de_hojas(16)
    plano = aplanar(top, bib)
    assert [c.ref for c in plano.components] == ["R1"]
    assert plano.components[0].pins == {"1": "a", "2": "b"}      # la interfaz llega arriba
    top, bib = _cadena_de_hojas(17)
    with pytest.raises(EntradaInvalida, match="profundidad"):
        aplanar(top, bib)


# -- E1/E2: componentes y nudos (decisión del 2026-11-23: añadir los topes de tamaño) -------------

def _escalera(n_resistencias: int, paralelo: bool = False):
    """Fuente + `n_resistencias` R. En serie, cada R añade un nodo; en paralelo, ninguno."""
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import parse_quantity as q
    c = Circuit("escalera")
    c.add(Component("V1", "V", q("1 V"), {"+": "n0", "-": "0"}))
    for i in range(n_resistencias):
        a, b = ("n0", "0") if paralelo else (f"n{i}", f"n{i + 1}" if i < n_resistencias - 1 else "0")
        c.add(Component(f"R{i + 1}", "R", q("1 kohm"), {"1": a, "2": b}))
    return c


def test_la_simulacion_admite_2000_componentes_y_rechaza_2001():
    from academic_core.domain.circuits.mna import problem as PR
    from academic_core.domain.circuits.mna.errors import InvalidCircuitError
    assert PR.MAX_COMPONENTS == 2000 and PR.MAX_NODES == 2000
    PR.build_mna_problem(_escalera(1999, paralelo=True))           # 2 000 componentes
    with pytest.raises(InvalidCircuitError, match="2001 componentes.*límite de la simulación es 2000"):
        PR.build_mna_problem(_escalera(2000, paralelo=True))


def test_la_simulacion_admite_2000_nudos_y_rechaza_2001():
    """El recuento incluye la tierra «0». Para no chocar antes con el tope de componentes, se sube temporalmente."""
    from academic_core.domain.circuits.mna import problem as PR
    from academic_core.domain.circuits.mna.errors import InvalidCircuitError
    viejo = PR.MAX_COMPONENTS
    PR.MAX_COMPONENTS = 10_000
    try:
        PR.build_mna_problem(_escalera(1999))       # nudos n0..n1998 + «0» = 2 000
        with pytest.raises(InvalidCircuitError, match="2001 nodos"):
            PR.build_mna_problem(_escalera(2000))
    finally:
        PR.MAX_COMPONENTS = viejo


def test_el_rechazo_llega_al_resolver_dc_con_su_mensaje():
    """`resolver_dc` (tubería con pasos) no monta el MNA completo: tiene su propia comprobación."""
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    from academic_core.domain.circuits.mna.errors import InvalidCircuitError
    with pytest.raises(InvalidCircuitError, match="límite de la simulación es 2000"):
        resolver_dc(_escalera(2000, paralelo=True))


def test_la_tuberia_con_pasos_admite_300_nudos_y_rechaza_301():
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    from academic_core.domain.circuits.mna import problem as PR
    from academic_core.domain.circuits.mna.errors import InvalidCircuitError
    assert PR.MAX_NODES_STEPS == 300
    PR.check_size(_escalera(299), PR.MAX_NODES_STEPS)              # n0..n298 + «0» = 300
    with pytest.raises(InvalidCircuitError, match="301 nodos.*es 300"):
        resolver_dc(_escalera(300))
    assert resolver_dc(_escalera(20)).sello.ok                    # lo pequeño sigue resolviéndose


def test_el_editor_guarda_5000_componentes_y_rechaza_5001_sin_escribir(tmp_path):
    from academic_core.application.circuits import CircuitsService
    from academic_core.domain.circuits.circuits.formato import MAX_COMPONENTES_ESQUEMA
    from academic_core.infrastructure.circuits import EngineeringRepository
    from academic_core.infrastructure.database import Database
    assert MAX_COMPONENTES_ESQUEMA == 5000
    eng = CircuitsService(EngineeringRepository(Database(tmp_path / "c.db")), None)
    eng.create_project("P")
    repo = eng.repo
    grande = _escalera(4999, paralelo=True)                        # 5 000
    repo.save_circuit("P", grande)
    assert len(repo.load_circuit("P", "escalera").components) == 5000
    with pytest.raises(ValueError, match="5001 componentes.*límite del editor es 5000"):
        repo.save_circuit("P", _escalera(5000, paralelo=True))
    assert len(repo.load_circuit("P", "escalera").components) == 5000, "no se escribió nada"


# -- E4: pasos de transitorio (decisión del 2026-11-23: punto intermedio tras optimizar) ---------

def _rc_transitorio(pasos: int):
    from decimal import Decimal as D

    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.mna import transient as T
    from academic_core.domain.circuits.units import parse_quantity as q
    c = Circuit("rc")
    c.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "b", "2": "0"}))
    h = D("1e-6")
    cfg = T.TransientConfig(method="TR", tstop=h * pasos, h_init=h, h_min=h, h_max=h,
                            reltol=D("1e-3"), abstol=D("1e-9"), adaptive=False)
    return c, cfg


def test_topes_del_transitorio():
    from academic_core.domain.circuits.mna import transient as T
    assert T.MAX_TRANSIENT_STEPS == 1_000_000 and T.MAX_TRANSIENT_SAMPLES == 4_000_000


def test_el_tope_de_pasos_para_con_max_steps(monkeypatch):
    from academic_core.domain.circuits.mna import transient as T
    monkeypatch.setattr(T, "MAX_TRANSIENT_STEPS", 50)
    c, cfg = _rc_transitorio(50)
    assert T.solve_transient(c, cfg).status == T.TransientStatus.COMPLETED      # justo el tope
    c, cfg = _rc_transitorio(51)
    r = T.solve_transient(c, cfg)
    assert r.status == T.TransientStatus.MAX_STEPS and "step budget" in " ".join(r.diagnostics)


def test_el_tope_de_memoria_para_antes_de_quedarse_sin_ella(monkeypatch):
    """Pasos × incógnitas: el RC tiene 3 incógnitas (a, b y la corriente de V1)."""
    from academic_core.domain.circuits.mna import transient as T
    c, cfg = _rc_transitorio(60)
    referencia = T.solve_transient(c, cfg)
    incognitas = 3
    assert referencia.status == T.TransientStatus.COMPLETED
    monkeypatch.setattr(T, "MAX_TRANSIENT_SAMPLES", 61 * incognitas)        # 61 instantes: cabe
    assert T.solve_transient(c, cfg).status == T.TransientStatus.COMPLETED
    monkeypatch.setattr(T, "MAX_TRANSIENT_SAMPLES", 61 * incognitas - 1)    # uno menos: no
    r = T.solve_transient(c, cfg)
    assert r.status == T.TransientStatus.MAX_STEPS
    assert "memory budget" in " ".join(r.diagnostics)


# -- E6: Monte Carlo (100 000 en OP/AC) -------------------------------------------------------

def test_monte_carlo_admite_100000_iteraciones_y_rechaza_100001():
    from decimal import Decimal as D

    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.circuits.mc_config import MAX_ITERACIONES
    from academic_core.domain.circuits.mna import analysis as A
    from academic_core.domain.circuits.units import parse_quantity as q
    assert A.MAX_MC_ITERATIONS == MAX_ITERACIONES == 100_000
    c = Circuit("div")
    c.add(Component("V1", "V", q("10 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}))
    c.add(Component("R2", "R", q("2 kohm"), {"1": "out", "2": "0"}))
    dist = ((A.ParamAddress("R1", "value"), A.UniformDist(D(900), D(1100))),)
    obs = (A.ObservableSpec("node_voltage", "out"),)
    r = A.run_monte_carlo_native(c, A.MCConfig(100_001, dist, 7, obs))
    assert r.status != A.MCStatus.COMPLETED and "100000" in " ".join(map(str, r.diagnostics))


# -- E3: puntos de un barrido AC (100 000) ----------------------------------------------------

def _rc_ac():
    from academic_core.domain.circuits.ac.response import (
        ResponseDefinition,
        voltage_between,
    )
    c, _ = SP.parse_spice("rc\nV1 a 0 DC 1\nR1 a b 1k\nC1 b 0 1u\n.end\n", "rc")
    return c, ResponseDefinition("transfer", (voltage_between("a", "0"),
                                              voltage_between("b", "0"), "V1"))


def _hz(n):
    from academic_core.domain.circuits.units import parse_quantity
    uno = parse_quantity("1 kHz")
    return [uno] * n


def test_barrido_ac_tope_del_spec():
    from academic_core.domain.circuits.ac import response as R
    assert R.MAX_AC_SWEEP_POINTS == 100_000


def test_la_lista_de_frecuencias_admite_100000_y_rechaza_100001():
    from academic_core.domain.circuits.ac import response as R
    from academic_core.domain.circuits.ac.impedance import ImpedanceError
    assert len(R._normalize_frequencies(_hz(100_000))) == 100_000
    with pytest.raises(ImpedanceError, match="el barrido supera 100\u00a0000 puntos"):
        R._normalize_frequencies(_hz(100_001))


def test_el_rechazo_llega_antes_de_resolver_ningun_punto():
    """Sin truncar ni resolver: el observador no ve ninguna frecuencia."""
    from academic_core.domain.circuits.ac import response as R
    from academic_core.domain.circuits.ac.impedance import ImpedanceError

    class Cuenta:
        n = 0

        def sweep_frequency(self, i, f):
            Cuenta.n += 1

    c, d = _rc_ac()
    with pytest.raises(ImpedanceError, match="reduce la densidad"):
        R.frequency_response(c, d, _hz(100_001), observer=Cuenta())
    assert Cuenta.n == 0


def test_un_iterable_sin_fin_se_para_en_el_tope():
    import itertools

    from academic_core.domain.circuits.ac import response as R
    from academic_core.domain.circuits.ac.impedance import ImpedanceError
    from academic_core.domain.circuits.units import parse_quantity
    with pytest.raises(ImpedanceError, match="el barrido supera"):
        R._normalize_frequencies(itertools.repeat(parse_quantity("1 kHz")))


def test_en_el_tope_el_barrido_se_resuelve_entero(monkeypatch):
    """Frontera de extremo a extremo con el tope bajado a 5 (resolver 100 000 puntos son ~135 s)."""
    from academic_core.domain.circuits.ac import response as R
    from academic_core.domain.circuits.ac.bode import log_frequencies
    from academic_core.domain.circuits.ac.impedance import ImpedanceError
    monkeypatch.setattr(R, "MAX_AC_SWEEP_POINTS", 5)
    c, d = _rc_ac()
    r = R.frequency_response(c, d, log_frequencies("10 Hz", 2, 5))
    assert r.status == "completed" and len(r.points) == 5
    with pytest.raises(ImpedanceError):
        R.frequency_response(c, d, _hz(6))
    with pytest.raises(ImpedanceError):
        R.linear_frequencies("1 Hz", "6 Hz", 6)
    assert len(R.linear_frequencies("1 Hz", "5 Hz", 5)) == 5


def test_la_rejilla_logaritmica_admite_100000_y_rechaza_100001():
    from academic_core.domain.circuits.ac.bode import BodeError, log_frequencies
    fs = log_frequencies("1 mHz", 10_000, 100_000)
    assert len(fs) == 100_000 and fs[-1].to_base() > fs[0].to_base()
    with pytest.raises(BodeError, match="el barrido supera 100\u00a0000 puntos"):
        log_frequencies("1 mHz", 10_000, 100_001)


def test_el_laboratorio_rechaza_el_barrido_al_configurarlo():
    from academic_core.domain.circuits.lab.model import (
        AnalysisKind,
        AnalysisSpec,
        LabConfigError,
    )

    def spec(n):
        return AnalysisSpec(AnalysisKind.AC_SWEEP.value, frequencies=tuple(_hz(n)),
                            input_source="V1", output_p="b")
    assert len(spec(100_000).frequencies) == 100_000
    with pytest.raises(LabConfigError, match="el barrido supera 100\u00a0000 puntos"):
        spec(100_001)
