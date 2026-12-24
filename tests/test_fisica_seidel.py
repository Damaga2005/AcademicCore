# SPDX-License-Identifier: MIT
"""Sumas de Seidel del motor frente al trazado exacto de rayos hecho aquí (sin aproximación paraxial ni código del motor).

La teoría de tercer orden dice cuánto se desvía un rayo en el plano imagen; con aperturas y campos pequeños el rayo exacto
tiene que desviarse eso. Fuente de las fórmulas: Welford, *Aberrations of Optical Systems* (1986), cap. 8.
"""

import math

import pytest

from academic_core.domain.circuits.physics import muestras
from academic_core.domain.circuits.physics.calculadoras import calcular as _calcular


def calcular(op, entrada):
    return _calcular({"operacion": op, "entrada": entrada})


LENTES = {
    # radios, índices antes, después, espesores
    "una superficie": ([0.1], [1.0], [1.5], []),
    "biconvexa": ([0.1, -0.1], [1.0, 1.5], [1.5, 1.0], [0.01]),
    "menisco": ([0.05, 0.2], [1.0, 1.7], [1.7, 1.0], [0.008]),
    "doblete": ([0.06, -0.045, -0.13], [1.0, 1.5168, 1.62], [1.5168, 1.62, 1.0], [0.006, 0.0025]),
}


def _entrada(lente, h, u, hb, ub):
    r, n, n2, d = LENTES[lente]
    return {"radios_m": r, "indices_antes": n, "indices_despues": n2, "espesores_siguientes_m": d, "altura_marginal_inicial_m": h,
            "angulo_marginal_inicial_rad": u, "altura_principal_inicial_m": hb, "angulo_principal_inicial_rad": ub}


def _exacto(lente, y, u, plano):
    """Altura en ``plano`` (desde el último vértice) del rayo que cruza el plano del primer vértice en y con pendiente u."""
    radios, na, nd, d = LENTES[lente]
    z, norma = 0.0, math.hypot(1.0, u)
    c, s = 1.0 / norma, u / norma                           # cosenos directores
    for j, r in enumerate(radios):
        # esfera de centro (r, 0): se busca el corte más cercano al vértice
        b = c * (z - r) + s * y
        raiz = math.sqrt(b * b - ((z - r) ** 2 + y * y - r * r))
        t = min((-b - raiz, -b + raiz), key=lambda t: abs(z + t * c))
        z, y = z + t * c, y + t * s
        nz, ny = (z - r) / r, y / r                         # normal unitaria; |·| = 1 por estar en la esfera
        cos_i = c * nz + s * ny
        m = na[j] / nd[j]
        cos_t = math.copysign(math.sqrt(1.0 - m * m * (1.0 - cos_i * cos_i)), cos_i)
        c, s = m * c + (cos_t - m * cos_i) * nz, m * s + (cos_t - m * cos_i) * ny
        if j < len(d):
            z -= d[j]
    return y + (plano - z) * s / c


@pytest.mark.parametrize("lente", LENTES)
@pytest.mark.parametrize("objeto", [None, 0.5])
@pytest.mark.parametrize("ybar", [0.0, 0.004])
def test_las_sumas_dan_la_desviacion_de_los_rayos_exactos(lente, objeto, ybar):
    """Objeto en el infinito o a 0,5 m; diafragma en la primera superficie o fuera de ella."""
    h, eta = 2e-3, 2e-3
    u = 0.0 if objeto is None else h / objeto
    # rayo principal: sale del mismo punto del objeto que los demás
    ub = -0.02 if objeto is None else (ybar + 0.02 * objeto) / objeto
    r = calcular("seidel_desde_geometria", _entrada(lente, h, u, ybar, ub))
    assert r.ok
    v = r.valores
    n2, u2 = LENTES[lente][2][-1], v["angulo_marginal_salida_rad"]
    plano = -v["altura_marginal_final_m"] / u2              # imagen paraxial

    def desvio(rho, campo):
        # el rayo del punto de campo que cruza la primera superficie en la combinación principal + ρ·marginal
        e = _exacto(lente, campo * ybar + rho * h, campo * ub + rho * u, plano)
        ideal = _principal(lente, campo * ybar, campo * ub, plano)
        return e - ideal

    # W(ρ, η) = S_I/8·ρ⁴ + S_II/2·ηρ³ + (3·S_III + S_IV)/4·η²ρ² + S_V/2·η³ρ;  desviación = ∂W/∂ρ /(n'·u')
    s1, s2, s3, s4, s5 = (v[k] for k in ("S_I_esferica_m", "S_II_coma_m", "S_III_astigmatismo_m", "S_IV_curvatura_m", "S_V_distorsion_m"))
    teoria = {"I": s1 / 2, "II": 3 * s2 / 2, "III": (3 * s3 + s4) / 2, "V": s5 / 2}
    k = eta / h * 0.25                                      # aperturas y campos pequeños: 5.º orden despreciable
    mas, menos, solo = desvio(k, k), desvio(-k, k), desvio(0.0, k)
    eje = desvio(k, 0.0)
    medido = {"I": eje, "V": solo, "II": (mas + menos) / 2 - solo, "III": (mas - menos) / 2 - eje}
    escala = max(abs(x) for x in teoria.values())
    for cual, x in teoria.items():
        assert medido[cual] * n2 * u2 / k**3 == pytest.approx(x, rel=2e-2, abs=2e-3 * escala), cual


def _principal(lente, y, u, plano):
    """Altura paraxial, por matrices, en el plano imagen."""
    radios, na, nd, d = LENTES[lente]
    for j, r in enumerate(radios):
        u = (na[j] * u - y * (nd[j] - na[j]) / r) / nd[j]
        y += (d[j] if j < len(d) else plano) * u
    return y


def test_petzval_de_una_lente_es_uno_partido_por_n_f():
    """Biconvexa de 100 mm y n = 1,5: Σ(1/(n·f)) = 2·0,5/(1,5·0,1). Antes salía 8,33."""
    r = calcular("seidel_desde_geometria", _entrada("biconvexa", 0.01, 0.0, 0.0, 0.02))
    assert r.valores["S_IV_petzval_1_m"] == pytest.approx(1.0 / 0.15, rel=1e-12)


def test_una_lente_plana_por_un_lado_con_el_objeto_en_el_infinito_tiene_esferica():
    """Antes el invariante era n·u, que con u = 0 dejaba S_I = 0 en cualquier lente."""
    r = calcular("seidel_desde_geometria", _entrada("una superficie", 0.01, 0.0, 0.0, 0.02))
    assert r.valores["S_I_esferica_m"] == pytest.approx(0.01**4 / 0.1**3 * 0.5 / 1.5**2)       # h⁴·c³·(n − 1)/n²
    # rayo que va hacia el centro de curvatura: entra normal y no hay esférica (caso A = 0)
    r = calcular("seidel_desde_geometria", _entrada("una superficie", 0.01, -0.1, 0.002, 0.02))
    assert r.ok and r.valores["S_I_esferica_m"] == pytest.approx(0.0, abs=1e-18) and r.valores["S_V_distorsion_m"] != 0


def test_traza_dada_y_traza_propia_coinciden_y_se_nota_una_traza_falsa():
    e = _entrada("biconvexa", 0.01, 0.01, 0.005, 0.002)
    propia = calcular("seidel_desde_geometria", e).valores
    h, u, hb, ub, dada = 0.01, 0.01, 0.005, 0.002, {k: e[k] for k in ("radios_m", "indices_antes", "indices_despues")}
    filas = []
    for j, r in enumerate(e["radios_m"]):
        filas.append((h, hb, u, ub))
        n, n2 = e["indices_antes"][j], e["indices_despues"][j]
        u, ub = ((n * a - y * (n2 - n) / r) / n2 for a, y in ((u, h), (ub, hb)))
        h, hb = h + 0.01 * u, hb + 0.01 * ub
    dada |= dict(zip(("alturas_marginales_m", "alturas_principales_m", "angulos_marginales_rad", "angulos_principales_rad"), map(list, zip(*filas))))
    r = calcular("seidel_desde_traza_paraxial", dada)
    assert r.sello.verdict == "verificado"
    for k in ("S_I_esferica_m", "S_II_coma_m", "S_III_astigmatismo_m", "S_IV_curvatura_m", "S_V_distorsion_m", "S_IV_petzval_1_m"):
        assert r.valores[k] == pytest.approx(propia[k], rel=1e-9)
    dada["angulos_marginales_rad"][1] *= -1
    assert calcular("seidel_desde_traza_paraxial", dada).sello.verdict == "discrepa"


def test_diafragma_corrido_y_diafragma_en_su_sitio_dicen_lo_mismo():
    base = _entrada("menisco", 0.01, 0.0, 0.005, 0.03)
    sitio = calcular("seidel_stop_desde_posicion", base | {"superficies_antes_del_stop": 1, "distancia_stop_m": 0.004})
    corrido = calcular("seidel_con_stop_desplazado", base | {"desplazamiento_stop_relativo": sitio.valores["epsilon_stop"]})
    assert sitio.sello.verdict == corrido.sello.verdict == "verificado"
    for k in ("S_I_esferica_m", "S_II_coma_m", "S_III_astigmatismo_m", "S_IV_curvatura_m", "S_V_distorsion_m"):
        assert sitio.valores[k] == pytest.approx(corrido.valores[k], rel=1e-9)


def test_las_muestras_siguen_verificadas():
    for op in ("seidel_desde_traza_paraxial", "seidel_desde_geometria", "seidel_con_stop_desplazado", "seidel_stop_desde_posicion"):
        assert calcular(op, dict(muestras.MUESTRAS[op])).sello.verdict == "verificado"
