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
        elif clave in ("numero_lineas_iluminadas", "n", "n2", "grados_libertad"):
            otra[clave] = v + 1
        else:
            otra[clave] = v * 1.5 + 1e-3
    cambiado = calcular({"operacion": op, "entrada": otra}).valores
    for magnitud, *_ in respuestas:
        assert cambiado[magnitud] == pytest.approx(base[magnitud], rel=1e-12)


def test_catalogo_sin_ids_repetidos_y_con_gaps_declarados():
    ids = [c[0] for c in EJEMPLOS]
    assert len(ids) == len(set(ids)) == 103
    assert [e for e, _ in SIN_RESOLVER] == ["2:4.1", "2:4.9", "2:16.1", "3:11.6", "1:11.27"]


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


@pytest.mark.parametrize("op, entrada", [
    ("rodadura_plano_inclinado", {"tipo": "aro_o_corteza", "resultado_simbolico": True, "M": 1.0}),
    ("proceso_termodinamico", {"proceso": "isobaro", "n": 1.0, "T1": 300.0, "relacion_volumenes": 3.0}),
    ("proceso_termodinamico", {"proceso": "isotermo", "n": 1.0, "T1": 300.0, "relacion_volumenes": 0.0}),
    ("particula_caja_3d", {"masa_kg": 0.4, "longitud_x_m": 2.0, "rapidez_m_s": 0.5, "nx": 1}),
])
def test_los_modos_nuevos_rechazan_datos_incompatibles(op, entrada):
    from academic_core.errors import AcademicCoreError

    with pytest.raises(AcademicCoreError):
        calcular({"operacion": op, "entrada": entrada})


@pytest.mark.parametrize("tipo, k_a", [("esfera_maciza", 5 / 7), ("aro_o_corteza", 1 / 2), ("esfera_hueca", 3 / 5)])
def test_el_resultado_simbolico_coincide_con_el_numerico(tipo, k_a):
    """Contraste entre los dos caminos de la operación: a(θ) numérica = coeficiente·g·sin θ."""
    import math

    sim = calcular({"operacion": "rodadura_plano_inclinado",
                    "entrada": {"tipo": tipo, "resultado_simbolico": True}}).valores
    num = calcular({"operacion": "rodadura_plano_inclinado", "entrada": {
        "tipo": tipo, "M": 2.0, "R": 0.3, "theta_grados": 20.0, "mu": 1.0, "g": 9.8}}).valores
    assert sim["aceleracion_sobre_g_sen_theta"] == pytest.approx(k_a, rel=1e-12)
    assert num["aceleracion_CM"] == pytest.approx(k_a * 9.8 * math.sin(math.radians(20.0)), rel=1e-9)
