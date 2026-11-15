# SPDX-License-Identifier: MIT
"""CI-13 cierre: restricciones, bloqueo de «resolver», cronómetro y nudo destacado (§15.5)."""

from __future__ import annotations

import copy

import pytest

from academic_core.application.circuits_exercises import CircuitExercisesService
from academic_core.domain.circuits.exercises import EjercicioInvalido, carga
from academic_core.domain.circuits.exercises import restricciones as RS
from academic_core.errors import ValidationError

ESQ = "div\nV1 IN 0 10\nR1 IN OUT 1k\nR2 OUT 0 1k\n.end\n"


def _crudo(**rest):
    c = {"format": "circuits-exercise/1", "id": "R1", "esquema": ESQ,
         "datos": {"Vs": "10 V", "R1": "1 kohm", "R2": "1 kohm"},
         "objetivos": [{"id": "v", "magnitud": "V", "unidad": "V", "formula": "V = Vs*R2/(R1+R2)"}]}
    if rest:
        c["restricciones"] = rest
    return c


class Reloj:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


# -- validación -------------------------------------------------------------------------------

def test_restricciones_validas_se_aceptan_y_cambian_el_digest():
    a = carga(_crudo())
    b = carga(_crudo(bloquear=["resolver"], cronometro_s=600, destacar="OUT"))
    assert a.digest != b.digest
    assert RS.valida({"bloquear": ["resolver", "analizar"]}) == {"bloquear": ["analizar", "resolver"]}


@pytest.mark.parametrize("malo,fragmento", [
    ({"bloquear": ["resolver", "resolver"]}, "repetidas"),
    ({"bloquear": ["borrar"]}, "desconocidas"),
    ({"bloquear": "resolver"}, "lista"),
    ({"bloquear": [3]}, "lista"),
    ({"cronometro_s": 0}, "cronometro_s"),
    ({"cronometro_s": 86401}, "cronometro_s"),
    ({"cronometro_s": True}, "cronometro_s"),
    ({"cronometro_s": 1.5}, "cronometro_s"),
    ({"cronometro_s": "60"}, "cronometro_s"),
    ({"destacar": "NOPE"}, "no está en el esquema"),
    ({"destacar": ""}, "nudo"),
    ({"destacar": 3}, "nudo"),
    ({"extra": 1}, "desconocidos"),
])
def test_restricciones_invalidas_se_rehusan(malo, fragmento):
    c = _crudo()
    c["restricciones"] = malo
    with pytest.raises(EjercicioInvalido, match=fragmento):
        carga(c)


def test_destacar_necesita_esquema_y_restricciones_debe_ser_objeto():
    c = _crudo(destacar="OUT")
    del c["esquema"]
    with pytest.raises(EjercicioInvalido, match="necesita un circuito"):
        carga(c)
    c["restricciones"] = [1]
    with pytest.raises(EjercicioInvalido, match="objeto"):
        carga(c)


def test_destacar_con_esquema_circuits_1():
    from academic_core.domain.circuits.circuits.schematic import SchematicDoc
    from academic_core.domain.circuits.circuits.spice import parse_spice
    assert carga(_crudo(destacar="IN")).crudo["restricciones"]["destacar"] == "IN"
    assert carga(_crudo(destacar="0")).crudo["restricciones"]["destacar"] == "0"
    doc = SchematicDoc.from_circuit(parse_spice(ESQ)[0], "div").to_json()
    c = _crudo(destacar="OUT")
    c["esquema"] = doc
    assert carga(c).crudo["restricciones"]["destacar"] == "OUT"
    c["restricciones"] = {"destacar": "ZZ"}
    with pytest.raises(EjercicioInvalido, match="no está en el esquema"):
        carga(c)


# -- sesión ------------------------------------------------------------------------------------

def test_estudio_bloquea_solo_lo_declarado_y_examen_siempre_la_solucion():
    est = RS.Sesion({"bloquear": ["resolver"]}, "estudio")
    assert est.bloqueadas == {"resolver"} and not est.permite("resolver") and est.permite("analizar")
    exa = RS.Sesion({}, "examen")
    assert exa.bloqueadas == set(RS.BLOQUEO_EXAMEN)
    assert not any(exa.permite(a) for a in RS.BLOQUEO_EXAMEN) and exa.permite("editar")
    assert RS.Sesion({"bloquear": ["editar"]}, "examen").bloqueadas == set(RS.ACCIONES)


def test_no_se_puede_desbloquear_en_examen_ni_siquiera_entregando():
    s = RS.Sesion({"bloquear": ["resolver"]}, "examen")
    s.entrega()
    assert not s.permite("resolver") and not s.permite("pasos")


def test_en_estudio_entregar_desbloquea_la_solucion_pero_no_lo_demas():
    s = RS.Sesion({"bloquear": ["resolver", "editar"]}, "estudio")
    assert not s.permite("resolver")
    s.entrega()
    assert s.permite("resolver") and not s.permite("editar")


def test_acciones_y_modos_desconocidos():
    with pytest.raises(RS.RestriccionInvalida):
        RS.Sesion({}, "estudio").permite("volar")
    with pytest.raises(RS.RestriccionInvalida):
        RS.Sesion({}, "libre")


def test_cronometro_con_reloj_inyectado():
    r = Reloj()
    s = RS.Sesion({"cronometro_s": 60}, "examen", r)
    assert s.cronometro.restante() == 60 and not s.cronometro.agotado    # sin iniciar no corre
    r.t += 500
    assert s.cronometro.transcurrido() == 0 and not s.cronometro.agotado
    s.inicia()
    r.t += 59.5
    assert s.cronometro.restante() == pytest.approx(0.5) and not s.cronometro.agotado
    r.t += 0.5
    assert s.cronometro.agotado and s.cronometro.restante() == 0
    r.t += 1000
    out = s.entrega()
    assert out == {"fuera_de_tiempo": True, "transcurrido_s": pytest.approx(1060.0)}


def test_entregar_a_tiempo_y_el_tiempo_se_para_al_entregar():
    r = Reloj()
    s = RS.Sesion({"cronometro_s": 60}, "estudio", r)
    s.inicia()
    r.t += 30
    out = s.entrega()
    assert out == {"fuera_de_tiempo": False, "transcurrido_s": 30}
    r.t += 10000
    assert s.cronometro.transcurrido() == 30 and not s.cronometro.agotado
    assert s.cronometro.restante() == 30


def test_sin_cronometro_nunca_esta_fuera_de_tiempo():
    s = RS.Sesion({}, "estudio")
    s.inicia()
    assert s.entrega() == {"fuera_de_tiempo": False, "transcurrido_s": None} and s.cronometro is None


def test_el_reloj_que_retrocede_no_da_tiempo_negativo():
    r = Reloj()
    c = RS.Cronometro(10, r)
    c.inicia()
    r.t -= 50
    assert c.transcurrido() == 0 and c.restante() == 10


@pytest.mark.parametrize("lim", [0, -1, 1.5, True, "5", None])
def test_limite_de_cronometro_invalido(lim):
    with pytest.raises(RS.RestriccionInvalida):
        RS.Cronometro(lim)


# -- servicio ----------------------------------------------------------------------------------

def test_servicio_sesion_y_abre_ejercicio(tmp_path):
    svc = CircuitExercisesService()
    s = svc.sesion(_crudo(bloquear=["resolver"], destacar="OUT"), "estudio")
    assert s.destacar == "OUT" and not s.permite("resolver")
    assert svc.sesion(_crudo(), "examen").bloqueadas == set(RS.BLOQUEO_EXAMEN)
    with pytest.raises(ValidationError):
        svc.sesion(_crudo(), "libre")
    bad = copy.deepcopy(_crudo())
    bad["restricciones"] = {"destacar": "ZZ"}
    with pytest.raises(ValidationError):
        svc.sesion(bad)
