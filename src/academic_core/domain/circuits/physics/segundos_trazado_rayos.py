# SPDX-License-Identifier: MIT
"""Segundos caminos de óptica geométrica: trazador 3D propio y sumas de Seidel por otra ruta."""

from __future__ import annotations

import math

try:
    import numpy as np
except ImportError:  # pragma: no cover - entorno sin dependencias científicas (CI-16)
    np = None  # type: ignore[assignment]

from academic_core.domain.circuits.physics.segundo_camino import segundo


def _sagita(r2, R, k, asf):
    if math.isinf(R):
        base = 0.0
    else:
        c = 1 / R
        base = c * r2 / (1 + math.sqrt(1 - (1 + k) * c * c * r2))
    return base + sum(a * r2 ** (i + 2) for i, a in enumerate(asf))


def _trazar(e, origen, direccion, radios=None, desplaz=None, conicas=None):
    """Puntos de intersección y direcciones de un rayo (x, y, z) a través del sistema."""
    radios = radios or [float(r) for r in e["radios_m"]]
    m = len(radios)
    k = conicas or [float(x) for x in e["constantes_conicas_k"]] if "constantes_conicas_k" in e else [0.0] * m
    asf = e["coeficientes_asfericos_m"] if "coeficientes_asfericos_m" in e else [[] for _ in range(m)]
    desplaz = desplaz or [0.0] * m
    z = [0.0]
    for d in e["espesores_siguientes_m"]:
        z.append(z[-1] + float(d))
    p, d = np.array(origen, float), np.array(direccion, float)
    d = d / np.linalg.norm(d)
    puntos, dirs = [], []
    for j in range(m):
        def altura(q, j=j):
            return z[j] + _sagita(q[0] ** 2 + (q[1] - desplaz[j]) ** 2, radios[j], k[j], asf[j])

        t = (z[j] - p[2]) / d[2]
        for _ in range(60):  # Newton con derivada numérica sobre z(t) − sagita
            f = p[2] + t * d[2] - altura(p + t * d)
            h = 1e-7
            df = (p[2] + (t + h) * d[2] - altura(p + (t + h) * d) - f) / h
            paso = f / df
            t -= paso
            if abs(paso) < 1e-15:
                break
        p = p + t * d
        h = 1e-6
        n = np.array([-(altura(p + [h, 0, 0]) - altura(p - [h, 0, 0])) / (2 * h),
                      -(altura(p + [0, h, 0]) - altura(p - [0, h, 0])) / (2 * h), 1.0])
        n = n / np.linalg.norm(n)
        mu = float(e["indices_antes"][j]) / float(e["indices_despues"][j])
        tang = mu * (d - (d @ n) * n)  # Snell: la componente tangencial de n·d se conserva
        d = tang + math.copysign(math.sqrt(1 - float(tang @ tang)), d @ n) * n
        puntos.append(p)
        dirs.append(d)
    return puntos, dirs


def _par_rayos(e, **kw):
    """Rayos marginal y principal desde el punto objeto hacia el stop."""
    L, zs, rs = float(e["distancia_objeto_m"]), float(e["posicion_stop_m"]), float(e["radio_stop_m"])
    o = [0.0, 0.0, -L]
    return _trazar(e, o, [0.0, rs, zs + L], **kw)[0], _trazar(e, o, [0.0, 0.0, 1.0], **kw)[0]


def _alturas(e, **kw):
    m, p = _par_rayos(e, **kw)
    return np.array([m[0][1], m[-1][1], p[-1][1]])


def _meridional(e, v):
    a = _alturas(e)
    return {"altura_marginal_primera_superficie_m": float(a[0]), "altura_marginal_salida_m": float(a[1])}


for _op in ("trazado_optico_completo", "trazado_optico_conico", "trazado_optico_asferico"):
    segundo(_op, "trazador 3D independiente (Newton y Snell tangencial)", 1e-7)(_meridional)


@segundo("trazado_optico_skew_3d", "trazador 3D independiente (Newton y Snell tangencial)", 1e-7)
def oblicuo(e, v):
    L, zs, rs = float(e["distancia_objeto_m"]), float(e["posicion_stop_m"]), float(e["radio_stop_m"])
    o = np.array([float(e["desplazamiento_objeto_x_m"]), float(e["desplazamiento_objeto_y_m"]), -L])
    a = float(e["angulo_marginal_stop_rad"])
    marg = _trazar(e, o, np.array([rs * math.cos(a), rs * math.sin(a), zs]) - o)[0]
    prin = _trazar(e, o, np.array([0.0, 0.0, zs]) - o)[0]
    return {"x_marginal_salida_m": float(marg[-1][0]), "y_marginal_salida_m": float(marg[-1][1]),
            "altura_radial_principal_salida_m": float(math.hypot(*prin[-1][:2])),
            "altura_radial_marginal_primera_superficie_m": float(math.hypot(*marg[0][:2]))}


def _derivada_parametro(e, j, tipo, paso):
    m = len(e["radios_m"])
    res = []
    for s in (1, -1):
        radios = [float(r) for r in e["radios_m"]]
        con = [float(x) for x in e["constantes_conicas_k"]]
        des = [0.0] * m
        if tipo == "descentrado":
            des[j] = s * paso
        elif tipo == "radio":
            radios[j] += s * paso
        else:
            con[j] += s * paso
        res.append(_alturas(e, radios=radios, desplaz=des, conicas=con))
    return (res[0] - res[1]) / (2 * paso)


@segundo("sensibilidad_tolerancias_optica", "derivadas centradas con el trazador 3D independiente", 1e-4)
def sensibilidad(e, v):
    j = int(e["superficie_afectada_j"])
    d = _derivada_parametro(e, j, "descentrado", float(e["paso_descentrado_m"]))
    r = _derivada_parametro(e, j, "radio", float(e["paso_radio_m"]))
    return {"sensibilidad_marginal_primera_descentrado": float(d[0]), "sensibilidad_marginal_salida_descentrado":
            float(d[1]), "sensibilidad_principal_salida_descentrado": float(d[2]),
            "sensibilidad_marginal_primera_radio": float(r[0]), "sensibilidad_marginal_salida_radio": float(r[1])}


def _jacobiano(e):
    m = len(e["radios_m"])
    pasos = (("descentrado", "paso_descentrado_m"), ("radio", "paso_radio_m"), ("conica", "paso_constante_conica"))
    return np.array([_derivada_parametro(e, j, t, float(e[c])) for t, c in pasos for j in range(m)])


def _sigmas(J, C):
    var = [float(J[:, i] @ C @ J[:, i]) for i in range(3)]
    return {"sigma_marginal_primera_m": math.sqrt(var[0]), "sigma_marginal_salida_m": math.sqrt(var[1]),
            "sigma_principal_salida_m": math.sqrt(var[2])}


@segundo("presupuesto_tolerancias_optica", "covarianza diagonal propagada con el trazador 3D", 1e-4)
def presupuesto(e, v):
    s = [float(x) for c in ("sigmas_descentrado_m", "sigmas_radio_m", "sigmas_constante_conica") for x in e[c]]
    return _sigmas(_jacobiano(e), np.diag(np.square(s)))


@segundo("presupuesto_tolerancias_correlacionado", "covarianza completa propagada con el trazador 3D", 1e-4)
def correlacionado(e, v):
    J = _jacobiano(e)
    n = len(J)
    return _sigmas(J, np.array(e["matriz_covarianza"], float).reshape(n, n))


@segundo("epsilon_stop_trazado_exacto", "trazador 3D independiente y corte con el plano del stop", 1e-7)
def epsilon_exacto(e, v):
    zs = float(e["posicion_stop_m"])
    alturas = []
    for y0, u0 in ((e["altura_marginal_inicial_m"], e["angulo_marginal_inicial_rad"]),
                   (e["altura_principal_inicial_m"], e["angulo_principal_inicial_rad"])):
        atras = 0.5 * abs(float(e["radios_m"][0]))
        o = [0.0, float(y0) - float(u0) * atras, -atras]
        puntos, dirs = _trazar(e, o, [0.0, float(u0), 1.0])
        nodos = [np.array(o)] + puntos + [puntos[-1] + dirs[-1]]
        tramo = next(((a, b) for a, b in zip(nodos, nodos[1:]) if a[2] <= zs <= b[2]), (nodos[-2], nodos[-1]))
        a, b = tramo
        alturas.append(float(a[1] + (b[1] - a[1]) * (zs - a[2]) / (b[2] - a[2])))
    if not alturas[0]:
        return {}
    return {"altura_marginal_en_stop_m": alturas[0], "altura_principal_en_stop_m": alturas[1],
            "epsilon_stop_exacto": -alturas[1] / alturas[0]}


# ── Seidel: trazado matricial en (y, n·u) y la forma de Welford con S_III y Petzval ────────
def _superficies(e, y, yb, u, ub):
    radios = [float(r) for r in e["radios_m"]]
    antes, despues = [float(x) for x in e["indices_antes"]], [float(x) for x in e["indices_despues"]]
    d = [float(x) for x in e["espesores_siguientes_m"]]
    R = np.array([[y, yb], [antes[0] * u, antes[0] * ub]])
    for j, radio in enumerate(radios):
        n, n2 = antes[j], despues[j]
        entrada = R.copy()
        R = np.array([[1.0, 0.0], [-(n2 - n) / radio, 1.0]]) @ R
        yield n, n2, radio, entrada, R
        if j < len(d):
            R = np.array([[1.0, d[j] / n2], [0.0, 1.0]]) @ R


def _sumas(n, n2, radio, y, yb, u, ub, u2):
    A, Ab = n * (u + y / radio), n * (ub + yb / radio)
    delta = u2 / n2 - u / n
    H = n * (yb * u - y * ub)
    petzval = (1 / n - 1 / n2) / radio
    s3 = -Ab * Ab * y * delta
    s5 = Ab / A * (s3 + H * H * petzval) if A else None
    return np.array([-A * A * y * delta, -A * Ab * y * delta, s3, petzval]), s5


def _seidel(e, eps=0.0):
    y, yb = float(e["altura_marginal_inicial_m"]), float(e["altura_principal_inicial_m"])
    u, ub = float(e["angulo_marginal_inicial_rad"]), float(e["angulo_principal_inicial_rad"])
    total, s5, completo = np.zeros(4), 0.0, True
    for n, n2, radio, a, b in _superficies(e, y, yb + eps * y, u, ub + eps * u):
        t, q = _sumas(n, n2, radio, a[0, 0], a[0, 1], a[1, 0] / n, a[1, 1] / n, b[1, 0] / n2)
        total += t
        completo = completo and q is not None
        s5 += q or 0.0
        fin = b, n2
    salida = {"S_I_esferica_m": float(total[0]), "S_II_coma_m": float(total[1]),
              "S_III_astigmatismo_m": float(total[2]), "S_IV_petzval_1_m": float(total[3])}
    if completo:
        salida["S_V_distorsion_m"] = float(s5)
    b, n2 = fin
    salida["altura_marginal_final_m"], salida["angulo_marginal_salida_rad"] = float(b[0, 0]), float(b[1, 0] / n2)
    return salida


@segundo("seidel_desde_geometria", "trazado matricial y distorsión a partir de S_III y Petzval", 1e-8)
def geometria(e, v):
    return _seidel(e)


@segundo("seidel_con_stop_desplazado", "trazado matricial y distorsión a partir de S_III y Petzval", 1e-8)
def desplazado(e, v):
    s = _seidel(e, float(e["desplazamiento_stop_relativo"]))
    del s["altura_marginal_final_m"], s["angulo_marginal_salida_rad"]
    return s


@segundo("seidel_stop_desde_posicion", "trazado matricial hasta el plano del stop", 1e-8)
def stop(e, v):
    k, d = int(e["superficies_antes_del_stop"]), float(e["distancia_stop_m"])
    y0 = [float(e[c]) for c in ("altura_marginal_inicial_m", "altura_principal_inicial_m",
                                "angulo_marginal_inicial_rad", "angulo_principal_inicial_rad")]
    pasos = list(_superficies(e, *y0))
    if not 0 <= k <= len(pasos):
        return {}
    if k == 0:  # antes de la primera superficie: la distancia se recorre hacia atrás
        n, mat, avance = pasos[0][0], pasos[0][3], -d
    else:
        n, mat, avance = pasos[k - 1][1], pasos[k - 1][4], d
    ym, yp = mat[0] + avance * mat[1] / n
    eps = -float(yp) / float(ym)
    s = _seidel(e, eps)
    del s["altura_marginal_final_m"], s["angulo_marginal_salida_rad"]
    s.update(epsilon_stop=eps, altura_principal_en_stop_m=float(yp))
    return s


@segundo("seidel_desde_traza_paraxial", "refracción matricial de cada superficie", 1e-8)
def traza_dada(e, v):
    total = np.zeros(4)
    for j, radio in enumerate(map(float, e["radios_m"])):
        n, n2 = float(e["indices_antes"][j]), float(e["indices_despues"][j])
        y, yb, u, ub = (float(e[c][j]) for c in ("alturas_marginales_m", "alturas_principales_m",
                                                 "angulos_marginales_rad", "angulos_principales_rad"))
        u2 = float((np.array([[1.0, 0.0], [-(n2 - n) / radio, 1.0]]) @ [y, n * u])[1]) / n2
        total += _sumas(n, n2, radio, y, yb, u, ub, u2)[0]
    return dict(zip(("S_I_esferica_m", "S_II_coma_m", "S_III_astigmatismo_m", "S_IV_petzval_1_m"), map(float, total)))


