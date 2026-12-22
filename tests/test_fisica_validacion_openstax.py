"""Ejemplos resueltos de OpenStax: el motor resuelve y la prueba solo compara."""

import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.validacion_openstax import EJEMPLOS, SIN_RESOLVER


@pytest.mark.parametrize("caso", EJEMPLOS, ids=[c[0] for c in EJEMPLOS])
def test_el_motor_reproduce_la_respuesta_publicada(caso):
    _id, _ej, op, entrada, _relleno, respuestas, tol = caso
    res = calcular({"operacion": op, "entrada": dict(entrada)})
    assert res.ok
    for magnitud, esperado, _unidad in respuestas:
        assert res.valores[magnitud] == pytest.approx(esperado, rel=tol)


@pytest.mark.parametrize("caso", [c for c in EJEMPLOS if c[4]], ids=[c[0] for c in EJEMPLOS if c[4]])
def test_los_datos_de_relleno_no_cambian_lo_pedido(caso):
    _id, _ej, op, entrada, relleno, respuestas, _tol = caso
    base = calcular({"operacion": op, "entrada": dict(entrada)}).valores
    otra = dict(entrada)
    for clave in relleno:
        v = otra[clave]
        if isinstance(v, bool):
            otra[clave] = not v
        elif isinstance(v, list):
            otra[clave] = [x + 1.0 for x in v]
        elif clave in ("numero_lineas_iluminadas",):
            otra[clave] = v + 1
        else:
            otra[clave] = v * 1.5 + 1e-3
    cambiado = calcular({"operacion": op, "entrada": otra}).valores
    for magnitud, *_ in respuestas:
        assert cambiado[magnitud] == pytest.approx(base[magnitud], rel=1e-12)


def test_catalogo_sin_ids_repetidos_y_con_gaps_declarados():
    ids = [c[0] for c in EJEMPLOS]
    assert len(ids) == len(set(ids)) == 44
    assert len(SIN_RESOLVER) == 3 and all(motivo for _e, motivo in SIN_RESOLVER)


@pytest.mark.parametrize("op, entrada", [
    ("calculadora_cinematica_mru_mrua_parabolico", {"modo": "x", "tiempo_vuelo_s": 0.0, "g": 9.8}),
    ("calculadora_cinematica_mru_mrua_parabolico",
     {"modo": "x", "v0": 5.0, "angulo_deg": 45.0, "y0": 0.0, "altura_objetivo_m": 100.0, "g": 9.8}),
    ("autoinduccio_geometries_canoniques",
     {"tipo": "desde_fem", "fem_V": 0.0, "delta_I_A": 1.0, "delta_t_s": 1.0, "N": 1.0, "corriente_A": 1.0}),
    ("calculadora_difraccio_fraunhofer_i_xarxes",
     {"tipo": "rendija_simple", "longitud_onda_m": 5e-7, "orden_m": 0, "angulo_minimo_deg": 45.0}),
])
def test_planteamientos_inversos_imposibles_se_rechazan(op, entrada):
    from academic_core.errors import AcademicCoreError

    with pytest.raises(AcademicCoreError):
        calcular({"operacion": op, "entrada": entrada})
