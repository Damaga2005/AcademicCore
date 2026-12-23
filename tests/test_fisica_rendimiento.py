"""Los atajos de rendimiento no cambian ningún resultado, y las entradas enormes se rechazan."""

import numpy as np
import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.muestras import MUESTRAS
from academic_core.domain.circuits.physics.simulacion import _avanzar
from academic_core.errors import AcademicCoreError


def _calor(n, r):
    def paso(o, d):
        d[1:-1] = o[1:-1] + r * (o[:-2] - 2.0 * o[1:-1] + o[2:])
    campo = np.full(n, 300.0)
    campo[0], campo[-1] = 350.0, 250.0
    return paso, campo


@pytest.mark.parametrize("pasos", [1, 2, 63, 64, 65, 999, 5000, 5001])
def test_el_corte_por_repeticion_es_identico_bit_a_bit(pasos):
    paso, campo = _calor(11, 0.4)
    rapido = _avanzar(paso, campo.copy(), campo.copy(), pasos)
    a, b = campo.copy(), campo.copy()
    for _ in range(pasos):
        paso(a, b)
        a, b = b, a
    assert rapido.tobytes() == a.tobytes()


@pytest.mark.parametrize("n", [(1, 1, 1), (3, 3, 3), (1, 2, 3), (5, 1, 1)])
def test_degeneracion_de_la_caja_coincide_con_la_fuerza_bruta(n):
    base = MUESTRAS["particula_caja_3d"]
    entrada = {**base, "nx": n[0], "ny": n[1], "nz": n[2]}
    res = calcular({"operacion": "particula_caja_3d", "entrada": entrada})
    s = sum(x * x for x in n)
    tope = 2 * max(n) + 2
    bruta = sum(1 for a in range(1, tope + 1) for b in range(1, tope + 1) for c in range(1, tope + 1)
                if a * a + b * b + c * c == s)
    assert res.valores["degeneracion_enumerada"] == bruta


@pytest.mark.parametrize("op, cambios", [
    ("integrador_edo_convergencia", {"n_pasos": 10**9}),
    ("rotacion_libre_euler_general", {"n_pasos": 10**9}),
    ("simulacion_calor_1d_explicita", {"t_final_s": 1e12}),
    ("simulacion_calor_1d_explicita", {"n_puntos": 10**6}),
    ("simulacion_calor_2d_explicita", {"n_puntos_x": 10**5}),
])
def test_entradas_enormes_se_rechazan(op, cambios):
    with pytest.raises(AcademicCoreError):
        calcular({"operacion": op, "entrada": {**MUESTRAS[op], **cambios}})


def test_el_paso_a_paso_se_construye_una_sola_vez_por_resultado():
    from academic_core.domain.circuits.physics.calculadoras import calcular
    from academic_core.domain.circuits.physics.muestras import MUESTRAS

    op = "dispersion_vidrio_catalogo"
    r = calcular({"operacion": op, "entrada": MUESTRAS[op]})
    assert r.desarrollo() is r.desarrollo()


def test_el_paso_a_paso_de_un_calculo_con_bucles_largos_no_tarda_segundos():
    """Guarda de regresión: el trazador recorría todas las asignaciones del fichero en cada
    línea y esta operación tardaba unos 2 s por desarrollo. El margen es amplio para el CI."""
    import time

    from academic_core.domain.circuits.physics.calculadoras import calcular
    from academic_core.domain.circuits.physics.muestras import MUESTRAS

    op = "dispersion_vidrio_catalogo"
    r = calcular({"operacion": op, "entrada": MUESTRAS[op]})
    inicio = time.perf_counter()
    r.desarrollo()
    assert time.perf_counter() - inicio < 1.0
