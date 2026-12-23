# SPDX-License-Identifier: MIT
"""Los segundos caminos de los modos secundarios: se aplican a algún ejemplo, coinciden y notan un error del 1 %."""

import copy

import pytest

from academic_core.domain.circuits.mathlab.verify import DISCREPANT, NUMERIC_ONLY, VERIFIED, Seal
from academic_core.domain.circuits.physics import segundo_camino as S
from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.unidades_declaradas import completar
from academic_core.domain.circuits.physics.variantes import casos, datos

CAMINOS = [(op, camino) for op, lista in S.MODOS.items() for camino in lista]


def _aplicables(op, camino):
    for caso in [v for v, _ in casos(op)] or [""]:
        r = calcular({"operacion": op, "entrada": datos(op, caso)})
        try:
            S._compara(camino, r.entrada, r.valores)
        except S._NO_APLICABLE:
            continue
        yield caso, r


@pytest.mark.parametrize("op, camino", CAMINOS, ids=lambda x: x if isinstance(x, str) else x[0].__name__)
def test_coincide_y_nota_un_error_del_uno_por_ciento(op, camino):
    vistos = 0
    for caso, r in _aplicables(op, camino):
        vistos += 1
        assert S._compara(camino, r.entrada, r.valores)[1] == [], caso
        assert r.sello.verdict == VERIFIED, caso
        for clave, valor in camino[0](r.entrada, r.valores).items():
            if not valor:
                continue
            mal = copy.deepcopy(r.valores)
            *ruta, ultima = clave.split(".")
            nodo = mal
            for k in ruta:
                nodo = nodo[k]
            nodo[ultima] *= 1.01
            assert S._compara(camino, r.entrada, mal)[1], (caso, clave)
    assert vistos, "ningún ejemplo usa esta comprobación"


def test_si_no_coincide_no_se_da_por_verificado():
    r = calcular({"operacion": "forca_lorentz_particula_i_fil", "entrada": datos("forca_lorentz_particula_i_fil", "fil")})
    malo = S.aplicar("forca_lorentz_particula_i_fil", Seal(NUMERIC_ONLY, "x", ""), r.entrada, {**r.valores, "F_modul_N": 2 * r.valores["F_modul_N"]})
    assert malo.verdict == NUMERIC_ONLY and "no coincide en F_modul_N" in malo.detail


def test_la_unidad_no_se_lee_de_un_simbolo():
    """«aumento_lateral_m» no son metros, ni «nucleos_restantes_N» newtons, ni la s de la desviación típica segundos."""
    u = completar(dict.fromkeys(("aumento_lateral_m", "nucleos_restantes_N", "desviacion_estandar_s", "constante_elastica_k_N_m", "altura_m"), 1.0), {})
    assert u == {"aumento_lateral_m": "1", "nucleos_restantes_N": "1", "desviacion_estandar_s": "según los datos", "constante_elastica_k_N_m": "N/m", "altura_m": "m"}


def test_seidel_con_datos_que_pierden_precision_ni_verifica_ni_acusa():
    from academic_core.domain.circuits.physics import seidel
    from academic_core.domain.circuits.physics.muestras import MUESTRAS
    e = copy.deepcopy(MUESTRAS["seidel_desde_geometria"])
    e["radios_m"][0] *= 1e-6
    s = seidel._Sistema(e)
    t = s.traza()
    assert not s.cuadra(t, 0.0) and s.veredicto(t, 0.0, False) == NUMERIC_ONLY
    s = seidel._Sistema(MUESTRAS["seidel_desde_geometria"])
    t = s.traza()
    t["sumas"][0] *= 1.5
    assert s.veredicto(t, 0.0, s.cuadra(t, 0.0)) == DISCREPANT
