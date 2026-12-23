# SPDX-License-Identifier: MIT
"""Tests de optica geometrica: Seidel, trazado exacto y tolerancias. Origen: separados por dominio desde test_fisica_cierre_huecos.py el 2026-12-13."""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.physics import muestras
from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.constantes import valor as _cte
from academic_core.domain.circuits.physics.enunciado import proponer_borrador


def _calc(op, entrada=None):
    datos = dict(muestras.MUESTRAS[op]) if entrada is None else entrada
    return calcular({"operacion": op, "entrada": datos})



def _cov_plana(diag, pares):
    # Orden declarado: descentrados (sup 0..n-1), radios, constantes.
    n = len(diag)
    m = [0.0] * (n * n)
    for i, v in enumerate(diag):
        m[i * n + i] = v
    for (i, j), v in pares.items():
        m[i * n + j] = v
        m[j * n + i] = v
    return m

def _altura_stop_implicita_test(y0, u0, z_stop):
    # Oraculo independiente: recta y=y0+u0*z contra paraboloide k=-1
    # (y^2 - 2*R*z = 0, R=0.1), Snell vectorial en el punto, y propagacion.
    R = 0.1
    a = u0 * u0
    b = 2 * y0 * u0 - 2 * R
    c = y0 * y0
    z1 = (-b - math.sqrt(b * b - 4 * a * c)) / (2 * a)
    y1 = y0 + u0 * z1
    # Normal del gradiente en orden (z, y): (-2R, 2y1), unitaria contra el rayo
    nz, ny = -2 * R, 2 * y1
    norma = math.hypot(nz, ny)
    nz, ny = nz / norma, ny / norma
    dz, dy = 1.0, u0
    nd = math.hypot(dz, dy)
    dz, dy = dz / nd, dy / nd
    if dz * nz + dy * ny > 0:
        nz, ny = -nz, -ny
    cos_i = -(dz * nz + dy * ny)
    eta = 1.0 / 1.5
    cos_t = math.sqrt(1 - eta * eta * (1 - cos_i * cos_i))
    tz = eta * dz + (eta * cos_i - cos_t) * nz
    ty = eta * dy + (eta * cos_i - cos_t) * ny
    nt = math.hypot(tz, ty)
    return y1 + (ty / nt) / (tz / nt) * (z_stop - z1)

def _altura_primera_asferica_test(y_objeto_stop):
    # Oraculo independiente: recta objeto->stop y(z)=0.05*(z+0.5) contra la
    # sagita asferica explicita por biseccion en z (sin Newton de la op).
    R, a4, a6 = 0.1, 200.0, -500.0
    def sag(y):
        return y * y / (2 * R) + a4 * y ** 4 + a6 * y ** 6  # k=-1: base = c*y^2/2
    def g(z):
        return z - sag(0.05 * (z + 0.5))
    lo, hi = 0.0, 0.02
    glo, ghi = g(lo), g(hi)
    assert glo * ghi < 0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if glo * g(mid) <= 0:
            hi, ghi = mid, g(mid)
        else:
            lo, glo = mid, g(mid)
    return 0.05 * (0.5 * (lo + hi) + 0.5)
def test_seidel_terminos_aislados_y_borde():
    base = {"W040_esferica_lambdas": 0.0, "W131_coma_lambdas": 0.0,
            "W222_astigmatismo_lambdas": 0.0, "W220_curvatura_campo_lambdas": 0.0,
            "W311_distorsion_lambdas": 0.0, "altura_campo_relativa": 0.5,
            "longitud_onda_nm": 550.0}
    solo_coma = _calc("aberraciones_seidel_aplicacion",
                      dict(base, W131_coma_lambdas=0.04))
    assert solo_coma.ok
    assert solo_coma.valores["W_borde_theta0_lambdas"] == pytest.approx(0.02)
    assert solo_coma.valores["W_borde_theta90_lambdas"] == pytest.approx(0.0, abs=1e-15)
    assert solo_coma.valores["termino_coma_borde_lambdas"] == pytest.approx(0.02)

    solo_dist = _calc("aberraciones_seidel_aplicacion",
                      dict(base, W311_distorsion_lambdas=0.08))
    assert solo_dist.valores["W_borde_theta0_lambdas"] == pytest.approx(0.08 * 0.125)
    assert solo_dist.valores["W_borde_theta0_nm"] == pytest.approx(0.01 * 550.0)

    mezcla = _calc("aberraciones_seidel_aplicacion", dict(muestras.MUESTRAS[
        "aberraciones_seidel_aplicacion"]))
    assert mezcla.ok
    h = 0.7
    w90_esp = 0.05 + (0.03 + 0.01) * h * h  # esferica + astig(cos90=0-> solo curvatura) en theta90: W040 + W220 h^2
    assert mezcla.valores["W_borde_theta90_lambdas"] == pytest.approx(
        0.05 + 0.01 * h * h)
    assert mezcla.valores["W_borde_theta0_lambdas"] == pytest.approx(
        0.05 + 0.02 * h + 0.03 * h * h + 0.01 * h * h + 0.015 * h ** 3)


def test_seidel_una_superficie_a_mano():
    r = _calc("seidel_desde_traza_paraxial")
    assert r.ok
    # n=1->1.5, R=0.1 (Phi=5/m), y=0.01, ybar=0.005, u=0.01, ubar=0.002
    # u' = (0.01 - 0.01*5)/1.5 = -0.0266667; du/n = u'/1.5 - u = -0.0277778
    du_n = (0.01 - 0.05) / 1.5 / 1.5 - 0.01
    a_marg, a_prin, y = 0.01 + 0.01 / 0.1, 0.002 + 0.005 / 0.1, 0.01  # A = n (u + y/R)
    # ubar' con la misma refraccion: du_p/n usa ubar: (0.002-0.005*5)/1.5/1.5 - 0.002
    du_p = (0.002 - 0.005 * 5) / 1.5 / 1.5 - 0.002
    assert du_n == pytest.approx(-0.027777777777777776)
    assert r.valores["S_I_esferica_m"] == pytest.approx(-a_marg * a_marg * y * du_n)
    assert r.valores["S_III_astigmatismo_m"] == pytest.approx(
        -a_prin * a_prin * y * du_n)  # Delta(u/n) es siempre el del rayo marginal
    assert r.valores["S_IV_petzval_1_m"] == pytest.approx(5.0 / 1.5)


def test_seidel_desde_geometria_una_superficie():
    # Misma superficie que seidel_desde_traza_paraxial: mismos S_I/S_III/Petzval
    entrada = {"radios_m": [0.1], "indices_antes": [1.0], "indices_despues": [1.5],
               "espesores_siguientes_m": [],
               "altura_marginal_inicial_m": 0.01, "altura_principal_inicial_m": 0.005,
               "angulo_marginal_inicial_rad": 0.01, "angulo_principal_inicial_rad": 0.002}
    r = _calc("seidel_desde_geometria", entrada)
    assert r.ok
    rt = _calc("seidel_desde_traza_paraxial")
    assert rt.ok
    assert r.valores["S_I_esferica_m"] == pytest.approx(rt.valores["S_I_esferica_m"])
    assert r.valores["S_III_astigmatismo_m"] == pytest.approx(
        rt.valores["S_III_astigmatismo_m"])
    assert r.valores["S_IV_petzval_1_m"] == pytest.approx(5.0 / 1.5)
    # Invariante de Lagrange: H = n*(ybar*u - y*ubar) conservado
    assert r.valores["invariante_lagrange_salida"] == pytest.approx(
        r.valores["invariante_lagrange_entrada"], rel=1e-12)


def test_seidel_desde_geometria_dos_superficies():
    r = _calc("seidel_desde_geometria")
    assert r.ok
    # Oráculo independiente: trazado a mano en el test (2 superficies)
    y, yb, u, ub = 0.01, 0.005, 0.01, 0.002
    s1 = s3 = 0.0
    petz = 0.0
    for (rad, na, nd, d) in ((0.1, 1.0, 1.5, 0.01), (-0.1, 1.5, 1.0, 0.0)):
        phi = (nd - na) / rad
        u2 = (na * u - y * phi) / nd
        ub2 = (na * ub - yb * phi) / nd
        dm = u2 / nd - u / na
        s1 -= (na * (u + y / rad)) ** 2 * y * dm
        s3 -= (na * (ub + yb / rad)) ** 2 * y * dm
        petz += phi / (na * nd)
        u, ub = u2, ub2
        y += d * u
        yb += d * ub
    assert r.valores["S_I_esferica_m"] == pytest.approx(s1, rel=1e-9)
    assert r.valores["S_III_astigmatismo_m"] == pytest.approx(s3, rel=1e-9)
    assert r.valores["S_IV_petzval_1_m"] == pytest.approx(petz, rel=1e-9)
    assert r.valores["altura_marginal_final_m"] == pytest.approx(y, rel=1e-9)


def test_seidel_sv_superficie_unica():
    # S_V (convencion del codigo) = -Abar^2 * ybar * delta(u_p/n) en una superficie
    entrada = {"radios_m": [0.1], "indices_antes": [1.0], "indices_despues": [1.5],
               "espesores_siguientes_m": [],
               "altura_marginal_inicial_m": 0.01, "altura_principal_inicial_m": 0.005,
               "angulo_marginal_inicial_rad": 0.01, "angulo_principal_inicial_rad": 0.002}
    r = _calc("seidel_desde_geometria", entrada)
    assert r.ok
    # forma clasica con A != 0: S_V = (Abar/A)·(S_III + H²·Petzval)
    a, ab = 0.01 + 0.1, 0.002 + 0.05
    h = 0.005 * 0.01 - 0.01 * 0.002
    esperado = ab / a * (r.valores["S_III_astigmatismo_m"] + h * h * r.valores["S_IV_petzval_1_m"])
    assert r.valores["S_V_distorsion_m"] == pytest.approx(esperado, rel=1e-12)


def test_seidel_stop_eps_cero_reproduce_sv_cruda():
    base = {"radios_m": [0.1], "indices_antes": [1.0], "indices_despues": [1.5],
            "espesores_siguientes_m": [],
            "altura_marginal_inicial_m": 0.01, "altura_principal_inicial_m": 0.005,
            "angulo_marginal_inicial_rad": 0.01, "angulo_principal_inicial_rad": 0.002}
    r0 = _calc("seidel_con_stop_desplazado",
               dict(base, desplazamiento_stop_relativo=0.0))
    assert r0.ok
    r_cruda = _calc("seidel_desde_geometria", base)
    assert r_cruda.ok
    # Limite eps=0: S_V (y el resto de sumas) coinciden con la version sin stop
    assert r0.valores["S_V_distorsion_m"] == pytest.approx(
        r_cruda.valores["S_V_distorsion_m"], rel=1e-12)
    assert r0.valores["S_I_esferica_m"] == pytest.approx(
        r_cruda.valores["S_I_esferica_m"], rel=1e-12)
    assert r0.valores["S_IV_petzval_1_m"] == pytest.approx(
        r_cruda.valores["S_IV_petzval_1_m"], rel=1e-12)


def test_seidel_stop_eps_mitad_superficie_unica():
    # Una superficie: ȳ' = 0.005+0.5*0.01=0.01, ū' = 0.002+0.5*0.01=0.007
    entrada = {"radios_m": [0.1], "indices_antes": [1.0], "indices_despues": [1.5],
               "espesores_siguientes_m": [],
               "altura_marginal_inicial_m": 0.01, "altura_principal_inicial_m": 0.005,
               "angulo_marginal_inicial_rad": 0.01, "angulo_principal_inicial_rad": 0.002,
               "desplazamiento_stop_relativo": 0.5}
    r = _calc("seidel_con_stop_desplazado", entrada)
    assert r.ok
    # principal desplazado: yb = 0.01, ub = 0.007; S_V = (Abar/A)·(S_III + H²·Petzval)
    a_marg, a_prin = 0.01 + 0.1, 0.007 + 0.1
    h = 0.01 * 0.01 - 0.01 * 0.007
    esperado_sv = a_prin / a_marg * (r.valores["S_III_astigmatismo_m"] + h * h * r.valores["S_IV_petzval_1_m"])
    assert r.valores["S_V_distorsion_m"] == pytest.approx(esperado_sv, rel=1e-12)
    assert r.valores["invariante_lagrange_salida"] == pytest.approx(
        r.valores["invariante_lagrange_entrada"], rel=1e-12)


def test_stop_desde_posicion_eps_cruzado():
    # Una superficie; stop 1 cm tras ella. Trazado a mano en el test.
    entrada = {"radios_m": [0.1], "indices_antes": [1.0], "indices_despues": [1.5],
               "espesores_siguientes_m": [],
               "altura_marginal_inicial_m": 0.01, "altura_principal_inicial_m": 0.005,
               "angulo_marginal_inicial_rad": 0.01, "angulo_principal_inicial_rad": 0.002,
               "superficies_antes_del_stop": 1, "distancia_stop_m": 0.01}
    r = _calc("seidel_stop_desde_posicion", entrada)
    assert r.ok
    phi = 5.0
    u_m2 = (0.01 - 0.01 * phi) / 1.5
    u_p2 = (0.002 - 0.005 * phi) / 1.5
    y_stop_m = 0.01 + 0.01 * u_m2
    y_stop_p = 0.005 + 0.01 * u_p2
    eps_esp = -y_stop_p / y_stop_m
    assert r.valores["epsilon_stop"] == pytest.approx(eps_esp, rel=1e-12)
    # Coherencia cruzada: misma S_V que la op. con epsilon suministrado igual
    r_eps = _calc("seidel_con_stop_desplazado",
                  dict(entrada, desplazamiento_stop_relativo=eps_esp,
                       superficies_antes_del_stop=1, distancia_stop_m=0.01) | {
                       k: v for k, v in entrada.items()
                       if k not in ("superficies_antes_del_stop", "distancia_stop_m")})
    # (la entrada de la op. con epsilon no lleva claves de posicion: se quitan arriba)
    assert r_eps.ok
    assert r.valores["S_V_distorsion_m"] == pytest.approx(
        r_eps.valores["S_V_distorsion_m"], rel=1e-12)


def test_stop_en_eje_eps_cero_limit():
    # Rayo principal que ya cruza el eje en el stop (altura inicial 0 con
    # angulo 0 tras la superficie si ybar=0 y ubar=0): epsilon = 0 y S_V cruda
    entrada = {"radios_m": [0.1], "indices_antes": [1.0], "indices_despues": [1.5],
               "espesores_siguientes_m": [],
               "altura_marginal_inicial_m": 0.01, "altura_principal_inicial_m": 0.0,
               "angulo_marginal_inicial_rad": 0.01, "angulo_principal_inicial_rad": 0.0,
               "superficies_antes_del_stop": 0, "distancia_stop_m": 0.0}
    r = _calc("seidel_stop_desde_posicion", entrada)
    assert r.ok
    assert r.valores["epsilon_stop"] == pytest.approx(0.0, abs=1e-18)
    r_cruda = _calc("seidel_desde_geometria", {
        "radios_m": [0.1], "indices_antes": [1.0], "indices_despues": [1.5],
        "espesores_siguientes_m": [],
        "altura_marginal_inicial_m": 0.01, "altura_principal_inicial_m": 0.0,
        "angulo_marginal_inicial_rad": 0.01, "angulo_principal_inicial_rad": 0.0})
    assert r.valores["S_V_distorsion_m"] == pytest.approx(
        r_cruda.valores["S_V_distorsion_m"], rel=1e-12, abs=1e-30)


def test_trazado_exacto_una_superficie():
    # Oráculo independiente: intersección recta-esfera resuelta en el test.
    entrada = {"radios_m": [0.1], "indices_antes": [1.0], "indices_despues": [1.5],
               "espesores_siguientes_m": [], "distancia_objeto_m": 0.3,
               "posicion_stop_m": 0.0, "radio_stop_m": 0.01}
    r = _calc("trazado_optico_completo", entrada)
    assert r.ok
    # Rayo marginal: de (-0.3, 0) a (0, 0.01); esfera centro (0.1,0) radio 0.1
    import math as _m
    dz, dy = 0.3, 0.01
    norma = _m.hypot(dz, dy)
    dz, dy = dz / norma, dy / norma
    oz, oy = -0.3, 0.0
    cz = 0.1
    b = dz * (oz - cz) + dy * oy
    c_term = (oz - cz) ** 2 + oy * oy - 0.01
    disc = b * b - c_term
    ts = [t for t in (-b - _m.sqrt(disc), -b + _m.sqrt(disc)) if t > 1e-12]
    y_esp = oy + dy * min(ts)
    assert r.valores["altura_marginal_primera_superficie_m"] == pytest.approx(
        y_esp, rel=1e-9)
    # El principal pasa por el centro del stop (0,0)=vértice: altura 0 al salir
    # (en esta geometría el stop está en el vértice y el rayo va por el eje)
    assert r.valores["altura_principal_salida_m"] == pytest.approx(0.0, abs=1e-15)


def test_trazado_conico_limite_esferico_y_paraxial():
    base = {"radios_m": [0.1, -0.08], "indices_antes": [1.0, 1.5],
            "indices_despues": [1.5, 1.0], "espesores_siguientes_m": [0.01],
            "distancia_objeto_m": 0.5, "posicion_stop_m": -0.1, "radio_stop_m": 0.02}
    r_esf = _calc("trazado_optico_completo", base)
    assert r_esf.ok
    # Limite k=0: la cuadrica degenera en la esfera y debe reproducir el
    # trazado esferico existente (oraculo cruzado entre operaciones).
    r_con0 = _calc("trazado_optico_conico", {**base, "constantes_conicas_k": [0.0, 0.0]})
    assert r_con0.ok
    for clave in ("altura_marginal_primera_superficie_m", "altura_marginal_salida_m",
                  "altura_principal_salida_m"):
        assert r_con0.valores[clave] == pytest.approx(r_esf.valores[clave], rel=1e-9)
    # Paraboloides (k=-1): efecto asferico medible a stop grande...
    r_par = _calc("trazado_optico_conico", {**base, "constantes_conicas_k": [-1.0, -1.0]})
    assert r_par.ok
    assert abs(r_par.valores["altura_marginal_salida_m"]
               - r_esf.valores["altura_marginal_salida_m"]) > 0
    # ...y coincidencia paraxial con la esfera a stop diminuto.
    base_peq = {**base, "radio_stop_m": 0.0002}
    r_esf_p = _calc("trazado_optico_completo", base_peq)
    r_par_p = _calc("trazado_optico_conico", {**base_peq, "constantes_conicas_k": [-1.0, -1.0]})
    assert r_par_p.valores["altura_marginal_salida_m"] == pytest.approx(
        r_esf_p.valores["altura_marginal_salida_m"], rel=1e-3)
    with pytest.raises(Exception):
        _calc("trazado_optico_conico", {**base, "constantes_conicas_k": [-1.0]})


def test_sensibilidad_tolerancias_optica():
    base = {"radios_m": [0.1, -0.08], "indices_antes": [1.0, 1.5],
            "indices_despues": [1.5, 1.0], "espesores_siguientes_m": [0.01],
            "distancia_objeto_m": 0.5, "posicion_stop_m": -0.1, "radio_stop_m": 0.02,
            "constantes_conicas_k": [-1.0, -1.0]}
    paso = 1e-5
    r = _calc("sensibilidad_tolerancias_optica",
              {**base, "superficie_afectada_j": 0,
               "paso_descentrado_m": paso, "paso_radio_m": paso})
    assert r.ok
    # La nominal reproduce el trazado conico sin perturbar
    r_nom = _calc("trazado_optico_conico", base)
    assert r.valores["altura_marginal_salida_m"] == pytest.approx(
        r_nom.valores["altura_marginal_salida_m"], rel=1e-9)
    assert r.valores["altura_marginal_primera_superficie_m"] == pytest.approx(
        r_nom.valores["altura_marginal_primera_superficie_m"], rel=1e-9)
    # Derivada en radio: diferencias centradas cruzadas con la operacion conica
    r_mas = _calc("trazado_optico_conico",
                  {**base, "radios_m": [0.1 + paso, -0.08]})
    r_menos = _calc("trazado_optico_conico",
                    {**base, "radios_m": [0.1 - paso, -0.08]})
    deriv_esp = ((r_mas.valores["altura_marginal_salida_m"]
                  - r_menos.valores["altura_marginal_salida_m"]) / (2 * paso))
    assert r.valores["sensibilidad_marginal_salida_radio"] == pytest.approx(deriv_esp, rel=1e-6)
    # Descentrado en la primera superficie: oraculo implicito independiente.
    # Rayo marginal recta objeto(-0.5,0)->stop(-0.1,0.02): y = 0.05*(z+0.5).
    # Paraboloide k=-1 descentrado: (y-off)^2 - 2*R*z = 0 (zeta=z, vertice 0).
    def altura_primera(off: float) -> float:
        m = 0.05
        # (m*(z+0.5)-off)^2 - 0.2*z = 0  ->  a z^2 + b z + c = 0
        a = m * m
        b = 2 * m * (0.5 * m - off) - 0.2
        c = (0.5 * m - off) ** 2
        disc = b * b - 4 * a * c
        z = (-b - math.sqrt(disc)) / (2 * a)
        return m * (z + 0.5)
    deriv_d_esp = (altura_primera(paso) - altura_primera(-paso)) / (2 * paso)
    assert r.valores["sensibilidad_marginal_primera_descentrado"] == pytest.approx(
        deriv_d_esp, rel=1e-6, abs=1e-9)
    with pytest.raises(Exception):
        _calc("sensibilidad_tolerancias_optica",
              {**base, "superficie_afectada_j": 0,
               "paso_descentrado_m": 0.0, "paso_radio_m": paso})
    with pytest.raises(Exception):
        _calc("sensibilidad_tolerancias_optica",
              {**base, "superficie_afectada_j": 5,
               "paso_descentrado_m": paso, "paso_radio_m": paso})


def test_presupuesto_tolerancias_optica_rss():
    base = {"radios_m": [0.1, -0.08], "indices_antes": [1.0, 1.5],
            "indices_despues": [1.5, 1.0], "espesores_siguientes_m": [0.01],
            "distancia_objeto_m": 0.5, "posicion_stop_m": -0.1, "radio_stop_m": 0.02,
            "constantes_conicas_k": [-1.0, -1.0],
            "paso_descentrado_m": 1e-5, "paso_radio_m": 1e-5, "paso_constante_conica": 0.01}
    paso_r = 1e-5
    # Solo sigma de radio en la superficie 0: sigma = |d(altura)/dR| * sigma_R
    # con la derivada por FD cruzada sobre trazado_optico_conico.
    r1 = _calc("presupuesto_tolerancias_optica",
               {**base, "sigmas_descentrado_m": [0.0, 0.0],
                "sigmas_radio_m": [1e-4, 0.0], "sigmas_constante_conica": [0.0, 0.0]})
    assert r1.ok
    rp = _calc("trazado_optico_conico", {**base, "radios_m": [0.1 + paso_r, -0.08]})
    rm = _calc("trazado_optico_conico", {**base, "radios_m": [0.1 - paso_r, -0.08]})
    deriv_r = ((rp.valores["altura_marginal_salida_m"]
                - rm.valores["altura_marginal_salida_m"]) / (2 * paso_r))
    assert r1.valores["sigma_marginal_salida_m"] == pytest.approx(abs(deriv_r) * 1e-4, rel=1e-6)
    assert r1.valores["superficie_dominante_j"] == 0.0
    assert r1.valores["fraccion_varianza_dominante"] == pytest.approx(1.0)
    # Solo sigma de constante conica en la superficie 0 (FD cruzada en k)
    rk = _calc("presupuesto_tolerancias_optica",
               {**base, "sigmas_descentrado_m": [0.0, 0.0],
                "sigmas_radio_m": [0.0, 0.0], "sigmas_constante_conica": [0.05, 0.0]})
    kp = _calc("trazado_optico_conico",
               {**base, "constantes_conicas_k": [-1.0 + 0.01, -1.0]})
    km = _calc("trazado_optico_conico",
               {**base, "constantes_conicas_k": [-1.0 - 0.01, -1.0]})
    deriv_k = ((kp.valores["altura_marginal_salida_m"]
                - km.valores["altura_marginal_salida_m"]) / 0.02)
    assert rk.valores["sigma_marginal_salida_m"] == pytest.approx(abs(deriv_k) * 0.05, rel=1e-6)
    assert rk.valores["sigma_marginal_salida_constante_conica_m"] == pytest.approx(
        rk.valores["sigma_marginal_salida_m"], rel=1e-12)
    # RSS multi-superficie en descentrado contra las derivadas de la op de sensibilidad
    sig_d = [1e-5, 2e-5]
    rmulti = _calc("presupuesto_tolerancias_optica",
                   {**base, "sigmas_descentrado_m": sig_d,
                    "sigmas_radio_m": [0.0, 0.0], "sigmas_constante_conica": [0.0, 0.0]})
    var_esp = 0.0
    for j in (0, 1):
        sens = _calc("sensibilidad_tolerancias_optica",
                     {**base, "superficie_afectada_j": j,
                      "paso_descentrado_m": 1e-5, "paso_radio_m": 1e-5})
        var_esp += (sens.valores["sensibilidad_marginal_salida_descentrado"] * sig_d[j]) ** 2
    assert rmulti.valores["sigma_marginal_salida_m"] == pytest.approx(math.sqrt(var_esp), rel=1e-6)
    with pytest.raises(Exception):
        _calc("presupuesto_tolerancias_optica",
              {**base, "sigmas_descentrado_m": [0.0, 0.0],
               "sigmas_radio_m": [0.0, 0.0], "sigmas_constante_conica": [0.0, 0.0]})
    with pytest.raises(Exception):
        _calc("presupuesto_tolerancias_optica",
              {**base, "radios_m": [0.1, float("inf")],
               "sigmas_descentrado_m": [0.0, 1e-5],
               "sigmas_radio_m": [0.0, 0.0], "sigmas_constante_conica": [0.0, 0.0]})


def test_presupuesto_tolerancias_correlacionado():
    base = {"radios_m": [0.1, -0.08], "indices_antes": [1.0, 1.5],
            "indices_despues": [1.5, 1.0], "espesores_siguientes_m": [0.01],
            "distancia_objeto_m": 0.5, "posicion_stop_m": -0.1, "radio_stop_m": 0.02,
            "constantes_conicas_k": [-1.0, -1.0],
            "paso_descentrado_m": 1e-5, "paso_radio_m": 1e-5, "paso_constante_conica": 0.01}
    diag = [(1e-5) ** 2, (5e-6) ** 2, (1e-4) ** 2, (5e-5) ** 2, 0.05 ** 2, 0.02 ** 2]
    # Diagonal: debe reproducir el presupuesto RSS independiente
    r_diag = _calc("presupuesto_tolerancias_correlacionado",
                   {**base, "matriz_covarianza": _cov_plana(diag, {})})
    assert r_diag.ok
    r_rss = _calc("presupuesto_tolerancias_optica",
                  {**base, "sigmas_descentrado_m": [1e-5, 5e-6],
                   "sigmas_radio_m": [1e-4, 5e-5],
                   "sigmas_constante_conica": [0.05, 0.02]})
    assert r_diag.valores["sigma_marginal_salida_m"] == pytest.approx(
        r_rss.valores["sigma_marginal_salida_m"], rel=1e-6)
    assert r_diag.valores["ratio_correlacionado_independiente"] == pytest.approx(1.0, rel=1e-9)
    # Solo descentrados de ambas superficies, correlacion rho=0.5
    sd0, sd1 = 1e-5, 2e-5
    cov01 = 0.5 * sd0 * sd1
    diag_d = [sd0 ** 2, sd1 ** 2, 0.0, 0.0, 0.0, 0.0]
    r_corr = _calc("presupuesto_tolerancias_correlacionado",
                   {**base, "matriz_covarianza": _cov_plana(diag_d, {(0, 1): cov01})})
    assert r_corr.ok
    derivs = []
    for j in (0, 1):
        sens = _calc("sensibilidad_tolerancias_optica",
                     {**base, "superficie_afectada_j": j,
                      "paso_descentrado_m": 1e-5, "paso_radio_m": 1e-5})
        derivs.append(sens.valores["sensibilidad_marginal_salida_descentrado"])
    var_esp = ((derivs[0] * sd0) ** 2 + (derivs[1] * sd1) ** 2
               + 2 * cov01 * derivs[0] * derivs[1])
    assert r_corr.valores["sigma_marginal_salida_m"] ** 2 == pytest.approx(var_esp, rel=1e-6)
    # Cancelacion rho=-1 con sigmas proporcionales a las inversas de las derivadas
    sd1_canc = abs(derivs[0] / derivs[1]) * sd0
    diag_c = [sd0 ** 2, sd1_canc ** 2, 0.0, 0.0, 0.0, 0.0]
    r_canc = _calc("presupuesto_tolerancias_correlacionado",
                   {**base, "matriz_covarianza": _cov_plana(diag_c, {(0, 1): -sd0 * sd1_canc})})
    assert r_canc.ok
    assert (r_canc.valores["sigma_marginal_salida_m"]
            <= 1e-3 * r_canc.valores["sigma_marginal_salida_independiente_m"])
    # No semidefinida positiva (rho = 3 imposible) y presupuesto nulo
    with pytest.raises(Exception):
        _calc("presupuesto_tolerancias_correlacionado",
              {**base, "matriz_covarianza": _cov_plana([1e-10, 1e-10, 0.0, 0.0, 0.0, 0.0],
                                                       {(0, 1): 3e-10})})
    with pytest.raises(Exception):
        _calc("presupuesto_tolerancias_correlacionado",
              {**base, "matriz_covarianza": [0.0] * 36})
    # Sigma en superficie plana (la segunda superficie pasa a infinita)
    diag_plana = [0.0, 1e-10, 0.0, 0.0, 0.0, 0.0]
    with pytest.raises(Exception):
        _calc("presupuesto_tolerancias_correlacionado",
              {**base, "radios_m": [0.1, float("inf")],
               "matriz_covarianza": _cov_plana(diag_plana, {})})


def test_epsilon_stop_trazado_exacto():
    entrada = {"radios_m": [0.1], "indices_antes": [1.0], "indices_despues": [1.5],
               "espesores_siguientes_m": [], "constantes_conicas_k": [-1.0],
               "altura_marginal_inicial_m": 0.01, "altura_principal_inicial_m": 0.005,
               "angulo_marginal_inicial_rad": 0.01, "angulo_principal_inicial_rad": 0.002,
               "posicion_stop_m": 0.02}
    r = _calc("epsilon_stop_trazado_exacto", entrada)
    assert r.ok
    ym_esp = _altura_stop_implicita_test(0.01, 0.01, 0.02)
    yp_esp = _altura_stop_implicita_test(0.005, 0.002, 0.02)
    assert r.valores["altura_marginal_en_stop_m"] == pytest.approx(ym_esp, rel=1e-9)
    assert r.valores["altura_principal_en_stop_m"] == pytest.approx(yp_esp, rel=1e-9)
    assert r.valores["epsilon_stop_exacto"] == pytest.approx(-yp_esp / ym_esp, rel=1e-9)
    # Limite paraxial: condiciones iniciales diminutas -> epsilon exacto
    # coincide con el companero paraxial y con la op paraxial existente.
    peq = {**entrada, "altura_marginal_inicial_m": 1e-5,
           "altura_principal_inicial_m": 5e-6,
           "angulo_marginal_inicial_rad": 1e-5, "angulo_principal_inicial_rad": 2e-6}
    rp = _calc("epsilon_stop_trazado_exacto", peq)
    assert rp.ok
    assert rp.valores["epsilon_stop_exacto"] == pytest.approx(
        rp.valores["epsilon_stop_paraxial"], rel=1e-4)
    r_par_op = _calc("seidel_stop_desde_posicion", {
        "radios_m": [0.1], "indices_antes": [1.0], "indices_despues": [1.5],
        "espesores_siguientes_m": [],
        "altura_marginal_inicial_m": 1e-5, "altura_principal_inicial_m": 5e-6,
        "angulo_marginal_inicial_rad": 1e-5, "angulo_principal_inicial_rad": 2e-6,
        "superficies_antes_del_stop": 1, "distancia_stop_m": 0.02})
    assert rp.valores["epsilon_stop_exacto"] == pytest.approx(
        r_par_op.valores["epsilon_stop"], rel=1e-4)
    # Rayo principal axial: epsilon cero exacto
    r0 = _calc("epsilon_stop_trazado_exacto",
               {**entrada, "altura_principal_inicial_m": 0.0,
                "angulo_principal_inicial_rad": 0.0})
    assert r0.ok
    assert r0.valores["epsilon_stop_exacto"] == pytest.approx(0.0, abs=1e-18)
    with pytest.raises(Exception):
        _calc("epsilon_stop_trazado_exacto", {**entrada, "posicion_stop_m": -0.01})


def test_trazado_asferico_limite_conico_y_oraculo():
    base = {"radios_m": [0.1], "indices_antes": [1.0], "indices_despues": [1.5],
            "espesores_siguientes_m": [], "distancia_objeto_m": 0.5,
            "posicion_stop_m": -0.1, "radio_stop_m": 0.02,
            "constantes_conicas_k": [-1.0]}
    # Coeficientes cero: reproduce el trazado conico (operacion existente)
    r0 = _calc("trazado_optico_asferico", {**base, "coeficientes_asfericos_m": [[0.0, 0.0]]})
    assert r0.ok
    r_con = _calc("trazado_optico_conico", base)
    assert r0.valores["altura_marginal_primera_superficie_m"] == pytest.approx(
        r_con.valores["altura_marginal_primera_superficie_m"], rel=1e-9)
    assert r0.valores["altura_marginal_salida_m"] == pytest.approx(
        r_con.valores["altura_marginal_salida_m"], rel=1e-9)
    # Con terminos asfericos: altura contra la biseccion independiente y
    # efecto medible frente a la cuadrica pura
    r = _calc("trazado_optico_asferico",
              {**base, "coeficientes_asfericos_m": [[200.0, -500.0]]})
    assert r.ok
    assert r.valores["altura_marginal_primera_superficie_m"] == pytest.approx(
        _altura_primera_asferica_test(None), rel=1e-9)
    dif = abs(r.valores["altura_marginal_primera_superficie_m"]
              - r_con.valores["altura_marginal_primera_superficie_m"])
    assert dif > 1e-7
    # Limite paraxial: stop diminuto -> asferico y conico coinciden
    peq = {**base, "radio_stop_m": 0.0002}
    rp_a = _calc("trazado_optico_asferico",
                 {**peq, "coeficientes_asfericos_m": [[200.0, -500.0]]})
    rp_c = _calc("trazado_optico_conico", peq)
    assert rp_a.valores["altura_marginal_salida_m"] == pytest.approx(
        rp_c.valores["altura_marginal_salida_m"], rel=1e-3)
    with pytest.raises(Exception):
        _calc("trazado_optico_asferico",
              {**base, "coeficientes_asfericos_m": []})


def test_trazado_skew_3d_reduccion_meridional_y_simetria():
    base = {"radios_m": [0.1, -0.08], "indices_antes": [1.0, 1.5],
            "indices_despues": [1.5, 1.0], "espesores_siguientes_m": [0.01],
            "distancia_objeto_m": 0.5, "posicion_stop_m": -0.1,
            "radio_stop_m": 0.02, "constantes_conicas_k": [-1.0, -1.0]}
    # (a) Reduccion meridional: objeto en el eje y azimut pi/2 reproduce
    # las alturas radiales de la operacion conica meridional existente.
    r_mer = _calc("trazado_optico_skew_3d",
                  {**base, "desplazamiento_objeto_x_m": 0.0, "desplazamiento_objeto_y_m": 0.0,
                   "angulo_marginal_stop_rad": math.pi / 2})
    assert r_mer.ok
    r_con = _calc("trazado_optico_conico", base)
    assert r_mer.valores["altura_radial_marginal_primera_superficie_m"] == pytest.approx(
        r_con.valores["altura_marginal_primera_superficie_m"], rel=1e-9)
    assert r_mer.valores["altura_radial_marginal_salida_m"] == pytest.approx(
        r_con.valores["altura_marginal_salida_m"], rel=1e-9)
    assert r_mer.valores["altura_radial_principal_salida_m"] == pytest.approx(
        r_con.valores["altura_principal_salida_m"], rel=1e-9, abs=1e-15)
    # (b) Skew genuino: objeto en x y borde en +y -> y de salida no nula
    r_skew = _calc("trazado_optico_skew_3d",
                   {**base, "desplazamiento_objeto_x_m": 0.01, "desplazamiento_objeto_y_m": 0.0,
                    "angulo_marginal_stop_rad": math.pi / 2})
    assert r_skew.ok
    assert abs(r_skew.valores["y_marginal_salida_m"]) > 1e-6
    assert r_skew.valores["residuo_snell_maximo"] <= 1e-12
    # (c) Simetria rotacional: girar objeto+borde por theta conserva las
    # alturas radiales y rota las coordenadas de salida.
    theta = 0.7
    r_rot = _calc("trazado_optico_skew_3d",
                  {**base, "desplazamiento_objeto_x_m": 0.01 * math.cos(theta),
                   "desplazamiento_objeto_y_m": 0.01 * math.sin(theta),
                   "angulo_marginal_stop_rad": math.pi / 2 + theta})
    assert r_rot.ok
    assert r_rot.valores["altura_radial_marginal_salida_m"] == pytest.approx(
        r_skew.valores["altura_radial_marginal_salida_m"], rel=1e-9)
    assert r_rot.valores["altura_radial_principal_salida_m"] == pytest.approx(
        r_skew.valores["altura_radial_principal_salida_m"], rel=1e-9)
    x0, y0 = r_skew.valores["x_marginal_salida_m"], r_skew.valores["y_marginal_salida_m"]
    assert r_rot.valores["x_marginal_salida_m"] == pytest.approx(
        x0 * math.cos(theta) - y0 * math.sin(theta), rel=1e-9, abs=1e-12)
    assert r_rot.valores["y_marginal_salida_m"] == pytest.approx(
        x0 * math.sin(theta) + y0 * math.cos(theta), rel=1e-9, abs=1e-12)
    # (d) Objeto coincidente con el borde del stop: direccion nula
    with pytest.raises(Exception):
        _calc("trazado_optico_skew_3d",
              {**base, "desplazamiento_objeto_x_m": 0.02, "desplazamiento_objeto_y_m": 0.0,
               "posicion_stop_m": -0.5, "angulo_marginal_stop_rad": 0.0})


_DOS = {"radios_m": [0.1, -0.1], "indices_antes": [1.0, 1.5], "indices_despues": [1.5, 1.0],
        "espesores_siguientes_m": [0.01], "altura_marginal_inicial_m": 0.01,
        "altura_principal_inicial_m": 0.005, "angulo_marginal_inicial_rad": 0.01,
        "angulo_principal_inicial_rad": 0.002}


@pytest.mark.parametrize("k, distancia, z", [(0, 0.02, -0.02), (1, 0.005, 0.005), (2, 0.004, 0.014)])
def test_stop_desde_posicion_entre_superficies(k, distancia, z):
    """Regresión: con el stop entre superficies se sumaba además el espesor siguiente."""
    r = _calc("seidel_stop_desde_posicion",
              {**_DOS, "superficies_antes_del_stop": k, "distancia_stop_m": distancia})
    # trazado paraxial escrito aparte: recta por tramos y corte con el plano z del stop
    alturas = []
    for y, u in ((0.01, 0.01), (0.005, 0.002)):
        u1 = (1.0 * u - y * 0.5 / 0.1) / 1.5
        y2 = y + 0.01 * u1
        u2 = (1.5 * u1 - y2 * (-0.5) / -0.1) / 1.0
        if z < 0:
            alturas.append(y + z * u)
        elif z <= 0.01:
            alturas.append(y + z * u1)
        else:
            alturas.append(y2 + (z - 0.01) * u2)
    assert r.valores["epsilon_stop"] == pytest.approx(-alturas[1] / alturas[0], rel=1e-12)
    assert r.valores["altura_principal_en_stop_m"] == pytest.approx(alturas[1], rel=1e-12)
