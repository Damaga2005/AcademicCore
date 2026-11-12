# SPDX-License-Identifier: MIT
"""CI-6 §8.11: el informe de simulación enlazado con ejercicio/tema y maestría.

Oráculos: el valor del divisor a mano (V·R2/(R1+R2) = 5 V) para decidir si
una predicción es buena; el `MasteryService` real (base de datos temporal)
para comprobar que la maestría sube con un acierto, baja con un fallo, no se
mueve sin veredicto (sin segundo camino, sin predicción) y que aplicar dos
veces lo mismo no suma dos veces (idempotencia del mecanismo F10).
"""

from __future__ import annotations

import os
from decimal import Decimal as D

import pytest

from academic_core.application import simulacion_maestria as SM
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.units import parse_quantity as q

SUBJ = "subject:cce"
C1, C2 = "concept:cce:c:00001", "concept:cce:c:00002"
ENLACE = SM.EnlaceEjercicio("CI-CCE-03", "topic:cce:t02", (C1,))


def divisor() -> Circuit:
    c = Circuit("div")
    c.add(Component("V1", "V", q("10 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "n"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "n", "2": "0"}))
    return c


@pytest.fixture()
def app(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.domain import entities as E
    from academic_core.domain.planning import StudyConcept
    a = AcademicApp(Settings.load())
    a.settings.ensure_dirs()
    a.academic.add_subject(E.Subject(SUBJ, "CCE", "Componentes", "CCE"))
    for ref, nombre in ((C1, "divisor"), (C2, "Thevenin")):
        a.personal.add_concept(StudyConcept(ref, SUBJ, nombre))
    return a


def test_enlace_valida_la_forma():
    for mal in (("CCE-03", "topic:cce:t02", (C1,)), ("CI-CCE-3", "topic:cce:t02", (C1,)),
                ("CI-CCE-03", "tema", (C1,)), ("CI-CCE-03", "topic:cce:t02", ()),
                ("CI-CCE-03", "topic:cce:t02", ("concept:cce",))):
        with pytest.raises(ValueError):
            SM.EnlaceEjercicio(*mal)


def test_informe_enlazado_y_su_huella():
    r = corre(divisor(), Analisis("OP"))
    e = SM.enlaza(r, ENLACE)
    assert e.informe_digest == r.informe.digest and e.ejercicio == "CI-CCE-03"
    assert e.digest == SM.enlaza(corre(divisor(), Analisis("OP")), ENLACE).digest
    otro = SM.enlaza(r, SM.EnlaceEjercicio("CI-CCE-04", "topic:cce:t02", (C1,)))
    assert otro.digest != e.digest
    r.informe = None
    with pytest.raises(ValueError):
        SM.enlaza(r, ENLACE)


@pytest.mark.parametrize("pred,ok", [("5", True), ("5,05", True), ("4.9", True),
                                     ("5.2", False), ("2.5", False), ("x", False)])
def test_evidencia_compara_con_la_simulacion(pred, ok):
    r = corre(divisor(), Analisis("OP"))
    ev = SM.evidencia(r, ENLACE, "n", pred)
    assert ev.is_correct is ok and ev.verified
    assert ev.topic_ref == "topic:cce:t02" and ev.concepts == (C1,)
    assert ev.provenance["simulation_report"] == r.informe.digest
    assert ev.provenance["simulado"] == "5"


def test_sin_veredicto_no_hay_correccion():
    r = corre(divisor(), Analisis("OP"))
    assert SM.evidencia(r, ENLACE, "n", "").reason == "omitted"
    assert SM.evidencia(r, ENLACE, "n", None).is_correct is None
    r.segundo = ""
    ev = SM.evidencia(r, ENLACE, "n", "5")
    assert ev.is_correct is None and ev.reason.startswith("needs_review")
    with pytest.raises(ValueError):
        SM.valor_simulado(r, "zz")


def test_medida_de_monte_carlo():
    r = corre(divisor(), Analisis("MC", {"vars": {"R1": {"tipo": "uniforme", "min": 990,
                                                          "max": 1010}},
                                         "n": 30, "semilla": 1, "mira": ["n"],
                                         "motor": "exacto"}))
    m = SM.valor_simulado(r, "media")
    assert abs(m - 5) < D("0.05")
    assert SM.evidencia(r, ENLACE, "media", "5").is_correct is True


def test_la_maestria_se_mueve_con_el_veredicto(app):
    r = corre(divisor(), Analisis("OP"))
    bien = SM.evidencia(r, ENLACE, "n", "5")
    res = SM.aplica(app.mastery, [bien], student_id="student:local", session_id="s1",
                    assessment_id="sim:CI-CCE-03")
    assert res["applied"] == 1
    st = app.mastery.get_mastery("student:local", C1)
    assert st is not None and st.alpha > st.beta
    # idempotente: la misma evidencia otra vez no suma
    assert SM.aplica(app.mastery, [bien], student_id="student:local", session_id="s1",
                     assessment_id="sim:CI-CCE-03")["applied"] == 0
    assert app.mastery.get_mastery("student:local", C1) == st
    # un fallo en otra sesión sube beta
    mal = SM.evidencia(r, ENLACE, "n", "2.5")
    SM.aplica(app.mastery, [mal], student_id="student:local", session_id="s2",
              assessment_id="sim:CI-CCE-03")
    st2 = app.mastery.get_mastery("student:local", C1)
    assert st2.beta > st.beta and st2.alpha == st.alpha
    assert app.mastery.get_topic_mastery("student:local", "topic:cce:t02") is not None


def test_sin_segundo_camino_la_maestria_no_se_mueve(app):
    r = corre(divisor(), Analisis("OP"))
    r.segundo = ""
    res = SM.aplica(app.mastery, [SM.evidencia(r, ENLACE, "n", "5")],
                    student_id="student:local", session_id="s3", assessment_id="sim:x")
    assert res["applied"] == 0
    assert app.mastery.get_mastery("student:local", C1) is None


def test_concepto_desconocido_lo_rechaza_la_maestria(app):
    r = corre(divisor(), Analisis("OP"))
    enl = SM.EnlaceEjercicio("CI-CCE-03", "topic:cce:t02", ("concept:cce:c:99999",))
    from academic_core.errors import AcademicManagementError
    with pytest.raises(AcademicManagementError):
        SM.aplica(app.mastery, [SM.evidencia(r, enl, "n", "5")],
                  student_id="student:local", session_id="s4", assessment_id="sim:x")
