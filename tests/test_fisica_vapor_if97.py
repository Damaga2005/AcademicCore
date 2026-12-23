"""IAPWS-IF97, región 2: valores de control oficiales y contraste de la tabla del motor."""

import pytest

from academic_core.domain.circuits.physics import datos_vapor
from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.segundos_vapor_if97 import region2


@pytest.mark.parametrize("p, T, v, h, s", [  # tabla 15 de IAPWS R7-97(2012)
    (0.0035, 300.0, 0.394913866e2, 0.254991145e4, 0.852238967e1),
    (0.0035, 700.0, 0.923015898e2, 0.333568375e4, 0.101749996e2),
    (30.0, 700.0, 0.542946619e-2, 0.263149474e4, 0.517540298e1),
])
def test_valores_de_control_oficiales(p, T, v, h, s):
    r = region2(p, T)
    assert (r["v"], r["h"], r["s"]) == pytest.approx((v, h, s), rel=1e-8)


def test_los_nodos_de_la_tabla_del_motor_salen_de_la_ecuacion():
    comprobados = 0
    for (p, T), (v, h, s) in datos_vapor.SOBRECALENTADO.items():
        try:
            r = region2(p, T + 273.15)
        except ValueError:
            continue
        assert (v, h, s) == pytest.approx((r["v"], r["h"], r["s"]), rel=1e-6), (p, T)
        comprobados += 1
    assert comprobados > len(datos_vapor.SOBRECALENTADO) // 2


def test_un_punto_interpolado_no_se_da_por_verificado():
    nodo = calcular({"operacion": "propiedades_sobrecalentado_agua", "entrada": {"presion_MPa": 10.0, "T_C": 500.0}})
    entre = calcular({"operacion": "propiedades_sobrecalentado_agua", "entrada": {"presion_MPa": 12.3, "T_C": 437.0}})
    assert nodo.sello.verdict == "verificado"
    assert entre.sello.verdict == "solo_numerico"
