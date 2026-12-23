# SPDX-License-Identifier: MIT
"""Comprobaciones físicas sobre lo dibujado: se leen las líneas y formas del SVG y se contrastan con
la física (perpendicularidad, sentidos, recuentos, proporciones), no con el código que las dibuja."""

import copy
import math
import xml.etree.ElementTree as ET

import pytest

from academic_core.domain.circuits.physics.calculadoras import OPERACIONES, calcular
from academic_core.domain.circuits.physics.esquemas import ESQUEMAS, esquema
from academic_core.domain.circuits.physics.formulas import nombre_legible
from academic_core.domain.circuits.physics.muestras import MUESTRAS
from academic_core.domain.circuits.physics.nombres_operaciones import NOMBRES

SVG = "{http://www.w3.org/2000/svg}"


def _dibujo(op, **cambios):
    entrada = copy.deepcopy(MUESTRAS[op])
    entrada.update(cambios)
    r = calcular({"operacion": op, "entrada": entrada})
    s = esquema(r)
    assert s is not None
    return r, entrada, ET.fromstring(s.svg)


def _lineas(raiz, nombre):
    return [tuple(float(e.get(k)) for k in ("x1", "y1", "x2", "y2"))
            for e in raiz.iter(SVG + "line") if e.get("data-nombre") == nombre]


def _vector(raiz, nombre):
    x1, y1, x2, y2 = _lineas(raiz, nombre)[0]
    return x2 - x1, y1 - y2  # con la y hacia arriba


def _cuantos(raiz, nombre):
    return sum(1 for e in raiz.iter() if e.get("data-nombre") == nombre)


def test_todas_las_operaciones_tienen_nombre_en_castellano_y_distinto():
    assert set(NOMBRES) == set(OPERACIONES)
    assert len(set(NOMBRES.values())) == len(NOMBRES)
    for op, nombre in NOMBRES.items():
        assert nombre_legible(op) == nombre and "_" not in nombre and "Calculadora" not in nombre


def test_todas_las_operaciones_tienen_dibujo():
    assert set(ESQUEMAS) == set(OPERACIONES)


@pytest.mark.parametrize("angulo", [20.0, 45.0, 60.0, 80.0])
def test_la_presion_empuja_perpendicular_a_la_placa_y_desde_arriba(angulo):
    _, _, raiz = _dibujo("fuerza_hidrostatica_plana", angulo_inclinacion_grados=angulo)
    px, py = _vector(raiz, "compuerta")
    fx, fy = _vector(raiz, "fuerza")
    assert abs(px * fx + py * fy) / (math.hypot(px, py) * math.hypot(fx, fy)) < 0.005
    assert fy < 0  # el agua está por encima de la cara dibujada: empuja hacia abajo


def test_la_normal_de_una_interfaz_entra_en_el_medio_2():
    _, _, raiz = _dibujo("condiciones_contorno_em_general")
    assert _vector(raiz, "n")[1] > 0
    assert _lineas(raiz, "E2")[0][1] < _lineas(raiz, "interfaz")[0][1] < _lineas(raiz, "E1")[0][1]
    _, _, raiz = _dibujo("verificacion_contorno_interfaz")
    assert _vector(raiz, "normal")[1] > 0 and _lineas(raiz, "E₂")[0][1] < _lineas(raiz, "E₁")[0][1]


@pytest.mark.parametrize("Q, W", [(2e4, 1e4), (-2e4, 1e4), (2e4, -1e4)])
def test_las_flechas_de_un_balance_siguen_el_signo(Q, W):
    _, _, raiz = _dibujo("balance_volumen_control", Q_dot_W=Q, W_dot_W=W)
    assert (_vector(raiz, "calor")[1] < 0) == (Q > 0)  # entra = hacia abajo, sobre la caja
    assert (_vector(raiz, "trabajo")[1] < 0) == (W > 0)  # sale = hacia abajo, bajo la caja


def test_salen_tantos_productos_como_dice_el_calculo():
    r, _, raiz = _dibujo("colision_relativista_multicuerpo")
    assert sum(len(_lineas(raiz, f"v {i}")) for i in range(1, 6)) == int(r.valores["numero_productos"]) == 3
    assert math.isclose(sum(_vector(raiz, f"v {i}")[0] for i in (1, 2, 3)), 0.0, abs_tol=3.0)


def test_una_desintegracion_no_dibuja_proyectil_y_sus_productos_van_opuestos():
    _, _, raiz = _dibujo("colision_relativista_multicuerpo_laboratorio")
    assert not _cuantos(raiz, "v proyectil")
    a, b = _vector(raiz, "v 1"), _vector(raiz, "v 2")
    assert a[0] * b[0] < 0 and abs(a[1]) < 0.5 and abs(b[1]) < 0.5


def test_el_campo_vectorial_dibujado_es_el_del_enunciado():
    _, _, raiz = _dibujo("operadors_diferencials_maxwell")  # (3x², 0, 0)
    flechas = _lineas(raiz, "campo")
    assert flechas and all(x2 >= x1 and abs(y2 - y1) < 0.01 for x1, y1, x2, y2 in flechas)
    largo = {round((x1 + x2) / 2, 1): x2 - x1 for x1, _y, x2, _y2 in flechas}
    centros = sorted(largo)
    assert largo[centros[-1]] / largo[centros[-2]] == pytest.approx((11 / 9) ** 2, abs=0.02)


def _area_orientada(raiz, nombre, cx, cy):
    """Suma de los productos vectoriales r×v: positiva si las flechas giran en sentido antihorario."""
    return sum((x1 - cx) * (cy - y2) - (cy - y1) * (x2 - cx) for x1, y1, x2, y2 in _lineas(raiz, nombre))


def test_faraday_se_opone_al_flujo_y_ampere_sigue_la_mano_derecha():
    _, _, raiz = _dibujo("equacions_maxwell_sistema_integral")
    # B entrante creciente → E inducido antihorario; corriente saliente → B antihorario
    assert _area_orientada(raiz, "E_inducido", 170, 305) > 0
    assert _area_orientada(raiz, "B_corriente", 470, 305) > 0


def test_un_punto_por_estado_en_degeneracion_y_en_acoplamiento():
    r, _, raiz = _dibujo("degeneracion_sistema_cuantico", n_principal=4)
    assert _cuantos(raiz, "estado") == r.valores["degeneracion_enumerada"] == 16
    r, _, raiz = _dibujo("acoplamiento_momento_angular", j1=1.0, j2=1.5)
    puntos = sum(_cuantos(raiz, f"J{i}") for i in range(int(r.valores["numero_valores_J"])))
    assert puntos == (2 * 1.0 + 1) * (2 * 1.5 + 1)


def test_las_barras_de_error_guardan_su_proporcion():
    r, _, raiz = _dibujo("propagacion_errores")
    lineal, = _lineas(raiz, "caso desfavorable")
    cuadratura, = _lineas(raiz, "en cuadratura")
    assert (cuadratura[2] - cuadratura[0]) / (lineal[2] - lineal[0]) == pytest.approx(
        r.valores["incertidumbre_gaussiana"] / r.valores["incertidumbre_absoluta"], abs=1e-3)


@pytest.mark.parametrize("cambios", [{}, {"m_kg": 1.6726e-27, "q_C": -1.602e-19, "delta_V_acelerador_V": -500.0}])
def test_la_fuerza_magnetica_cambia_con_el_signo_de_la_carga(cambios):
    _, entrada, raiz = _dibujo("calculadora_electromagnetisme_canonico_pau", **cambios)
    vx = _vector(raiz, "v")[0]
    fy = _vector(raiz, "F")[1]
    # B sale del papel: F = q v×B, con v horizontal, es vertical y de signo −q·vx
    assert fy * (-entrada["q_C"] * vx) > 0
