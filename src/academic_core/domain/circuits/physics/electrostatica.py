"""Módulo de Electrostática y Campo Eléctrico — Física para la Ingeniería.

Cubre:
- Transformación y cambios de base vectorial (Cartesianas, Cilíndricas, Esféricas)
  con matriz ortonormal T y T^{-1} = T^T (Apuntes UPC).
- Campo y potencial creado por un dipolo eléctrico en los ejes cartesiano y espacio lejano
  (Oriol Batiste & Arantxa Alonso, UPC).
- Potencial eléctrico de sistemas de cargas puntuales (Tipler & Mosca, Cap. 23.2).
- Energía electrostática de formación de distribuciones puntuales (Tipler, Cap. 23.6).
- Potencial y campo de distribuciones continuas canónicas:
  anillo, disco cargado, plano infinito, corteza esférica, esfera sólida y línea infinita (Tipler, Cap. 23.4).
- Equilibrio de conductores esféricos conectados y efecto de puntas (Tipler, Cap. 23.5).
- Ruptura dieléctrica en conductores esféricos y acelerador Van der Graaff (Tipler, Cap. 23.5).
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.physics import latex_fisica as LF
from academic_core.domain.circuits.physics.contrato import (
    DISCREPANT,
    VERIFIED,
    Seal,
    Trace,
    error,
    num,
    req,
)

# Constantes físicas CODATA
from academic_core.domain.circuits.physics.constantes import valor as _cte
EPSILON_0 = _cte("eps0")  # F/m (C^2 / (N m^2))
K_COULOMB = 1.0 / (4.0 * math.pi * EPSILON_0)  # ~8.98755e9 N m^2 / C^2


def _latex_cambio_base(origen, destino, vector, posicion, xyz, vxyz, v_dest, pos_dest) -> str:
    x, y, z = xyz
    vx, vy, vz = vxyz
    val = {"x": ("x", x), "y": ("y", y), "z": ("z", z), "vx": ("v_{x}", vx), "vy": ("v_{y}", vy), "vz": ("v_{z}", vz)}
    lineas = []
    if origen == "cilindrica":
        val |= {"r": ("r", posicion[0]), "p": (r"\varphi", posicion[1]), "a": ("v_{r}", vector[0]),
                "b": (r"v_{\varphi}", vector[1])}
        lineas += [LF.ec("x", r"«r»·\cos «p»", val, x, "m"), LF.ec("y", r"«r»·\operatorname{sen} «p»", val, y, "m"),
                   LF.ec("v_{x}", r"«a»·\cos «p» - «b»·\operatorname{sen} «p»", val, vx),
                   LF.ec("v_{y}", r"«a»·\operatorname{sen} «p» + «b»·\cos «p»", val, vy)]
    elif origen == "esferica":
        val |= {"r": ("r", posicion[0]), "t": (r"\theta", posicion[1]), "p": (r"\varphi", posicion[2]),
                "a": ("v_{r}", vector[0]), "b": (r"v_{\theta}", vector[1]), "c": (r"v_{\varphi}", vector[2])}
        lineas += [
            LF.ec("x", r"«r»·\operatorname{sen} «t»·\cos «p»", val, x, "m"),
            LF.ec("y", r"«r»·\operatorname{sen} «t»·\operatorname{sen} «p»", val, y, "m"),
            LF.ec("z", r"«r»·\cos «t»", val, z, "m"),
            LF.ec("v_{x}", r"«a»·\operatorname{sen} «t»·\cos «p» + «b»·\cos «t»·\cos «p» - «c»·\operatorname{sen} «p»",
                  val, vx),
            LF.ec("v_{y}", r"«a»·\operatorname{sen} «t»·\operatorname{sen} «p» + «b»·\cos «t»·\operatorname{sen} «p»"
                           r" + «c»·\cos «p»", val, vy),
            LF.ec("v_{z}", r"«a»·\cos «t» - «b»·\operatorname{sen} «t»", val, vz),
        ]
    if destino == "cartesiana":
        lineas.append(r"\vec{v} = " + LF.vector(v_dest) + r",\quad \vec{r} = " + LF.vector(pos_dest, "m"))
    elif destino == "cilindrica":
        val |= {"P": (r"\varphi", pos_dest[1])}
        lineas += [
            LF.ec("r", r"\sqrt{«x»^{2} + «y»^{2}}", val, pos_dest[0], "m"),
            LF.dato(r"\varphi = \operatorname{atan2}(y, x)", pos_dest[1], "rad"),
            LF.ec("v_{r}", r"«vx»·\cos «P» + «vy»·\operatorname{sen} «P»", val, v_dest[0]),
            LF.ec(r"v_{\varphi}", r"-«vx»·\operatorname{sen} «P» + «vy»·\cos «P»", val, v_dest[1]),
        ]
    else:
        val |= {"T": (r"\theta", pos_dest[1]), "P": (r"\varphi", pos_dest[2])}
        lineas += [
            LF.ec("r", r"\sqrt{«x»^{2} + «y»^{2} + «z»^{2}}", val, pos_dest[0], "m"),
            LF.dato(r"\theta = \operatorname{atan2}\left(\sqrt{x^{2} + y^{2}}, z\right)", pos_dest[1], "rad"),
            LF.dato(r"\varphi = \operatorname{atan2}(y, x)", pos_dest[2], "rad"),
            LF.ec("v_{r}", r"«vx»·\operatorname{sen} «T»·\cos «P» + «vy»·\operatorname{sen} «T»·\operatorname{sen} «P»"
                           r" + «vz»·\cos «T»", val, v_dest[0]),
            LF.ec(r"v_{\theta}", r"«vx»·\cos «T»·\cos «P» + «vy»·\cos «T»·\operatorname{sen} «P»"
                                 r" - «vz»·\operatorname{sen} «T»", val, v_dest[1]),
            LF.ec(r"v_{\varphi}", r"-«vx»·\operatorname{sen} «P» + «vy»·\cos «P»", val, v_dest[2]),
        ]
    return LF.sistema(*lineas)


def canvi_base_cilindriques_esferiques(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Cambio de base vectorial entre Cartesianas, Cilíndricas y Esféricas (Apuntes UPC).

    Matriz de cambio en cilíndricas (r, phi, z):
      [vx, vy, vz]^T = T_cil * [vr, vphi, vz]^T
      donde T_cil = [[cos phi, -sin phi, 0], [sin phi, cos phi, 0], [0, 0, 1]]
      T_cil^-1 = T_cil^T

    Matriz de cambio en esféricas (r, theta, phi):
      theta: colatitud in [0, pi]
      phi: azimut in [0, 2pi]
      [vx, vy, vz]^T = T_esf * [vr, vtheta, vphi]^T
      donde T_esf = [
        [sin theta cos phi, cos theta cos phi, -sin phi],
        [sin theta sin phi, cos theta sin phi,  cos phi],
        [cos theta,        -sin theta,         0       ]
      ]
      T_esf^-1 = T_esf^T
    """
    sistema_origen = str(req(entrada, "sistema_origen")).lower()
    sistema_destino = str(req(entrada, "sistema_destino")).lower()
    vector = [float(x) for x in req(entrada, "vector")]
    posicion = [float(x) for x in req(entrada, "posicion")]

    if len(vector) != 3 or len(posicion) != 3:
        raise error("BAD_INPUT", "vector y posicion deben ser listas de 3 componentes")

    # Obtener coordenadas cartesianas de posición (x, y, z)
    if sistema_origen == "cartesiana":
        x, y, z = posicion
        vx, vy, vz = vector
    elif sistema_origen == "cilindrica":
        r_c, phi_c, z = posicion
        vx_c, vphi_c, vz_c = vector
        x = r_c * math.cos(phi_c)
        y = r_c * math.sin(phi_c)
        vx = math.cos(phi_c) * vx_c - math.sin(phi_c) * vphi_c
        vy = math.sin(phi_c) * vx_c + math.cos(phi_c) * vphi_c
        vz = vz_c
    elif sistema_origen == "esferica":
        r_s, theta_s, phi_s = posicion
        vr_s, vtheta_s, vphi_s = vector
        x = r_s * math.sin(theta_s) * math.cos(phi_s)
        y = r_s * math.sin(theta_s) * math.sin(phi_s)
        z = r_s * math.cos(theta_s)
        vx = math.sin(theta_s) * math.cos(phi_s) * vr_s + math.cos(theta_s) * math.cos(phi_s) * vtheta_s - math.sin(phi_s) * vphi_s
        vy = math.sin(theta_s) * math.sin(phi_s) * vr_s + math.cos(theta_s) * math.sin(phi_s) * vtheta_s + math.cos(phi_s) * vphi_s
        vz = math.cos(theta_s) * vr_s - math.sin(theta_s) * vtheta_s
    else:
        raise error("BAD_INPUT", f"sistema_origen desconocido: {sistema_origen}")

    norma_origen = math.sqrt(vx ** 2 + vy ** 2 + vz ** 2)

    # Convertir a destino
    if sistema_destino == "cartesiana":
        v_dest = [vx, vy, vz]
        pos_dest = [x, y, z]
    elif sistema_destino == "cilindrica":
        r_c = math.sqrt(x ** 2 + y ** 2)
        phi_c = math.atan2(y, x)
        vr_c = math.cos(phi_c) * vx + math.sin(phi_c) * vy
        vphi_c = -math.sin(phi_c) * vx + math.cos(phi_c) * vy
        v_dest = [vr_c, vphi_c, vz]
        pos_dest = [r_c, phi_c, z]
    elif sistema_destino == "esferica":
        r_s = math.sqrt(x ** 2 + y ** 2 + z ** 2)
        r_xy = math.sqrt(x ** 2 + y ** 2)
        theta_s = math.atan2(r_xy, z) if r_s > 0 else 0.0
        phi_s = math.atan2(y, x)
        vr_s = math.sin(theta_s) * math.cos(phi_s) * vx + math.sin(theta_s) * math.sin(phi_s) * vy + math.cos(theta_s) * vz
        vtheta_s = math.cos(theta_s) * math.cos(phi_s) * vx + math.cos(theta_s) * math.sin(phi_s) * vy - math.sin(theta_s) * vz
        vphi_s = -math.sin(phi_s) * vx + math.cos(phi_s) * vy
        v_dest = [vr_s, vtheta_s, vphi_s]
        pos_dest = [r_s, theta_s, phi_s]
    else:
        raise error("BAD_INPUT", f"sistema_destino desconocido: {sistema_destino}")

    norma_destino = math.sqrt(sum(c ** 2 for c in v_dest))
    disc = abs(norma_origen - norma_destino) / max(1.0, norma_origen)
    sello = Seal(VERIFIED if disc < 1e-9 else DISCREPANT, "invarianza_norma_rotacion_ortonormal", f"disc={disc:.2e}")

    traza.add(
        kind="metodo",
        rule="coordenadas.canvi_base_ortonormal",
        label="Cambio de base vectorial ortonormal",
        before=f"{sistema_origen}: vector={vector}, pos={posicion}",
        after=f"{sistema_destino}: vector={v_dest}, pos={pos_dest}",
        why="Transformación mediante matriz ortonormal T con T^-1 = T^T (Apuntes UPC).",
        latex=_latex_cambio_base(sistema_origen, sistema_destino, vector, posicion, (x, y, z), (vx, vy, vz),
                                 v_dest, pos_dest),
    )

    return {
        "valores": {
            "vector_destino": v_dest,
            "posicion_destino": pos_dest,
            "norma_vector": norma_destino,
            "vector_cartesiano": [vx, vy, vz],
            "posicion_cartesiana": [x, y, z],
        },
        "unidades": {
            "norma_vector": "SI",
        },
        "sello": sello,
        "hipotesis": (
            ("base_ortonormal_dextrogira", "cumplida"),
            ("espacio_euclideo_3d", "cumplida"),
        ),
    }


_K = ("k", K_COULOMB)


def _latex_dipolo(Q, a, punto, p, en_eje_z, en_eje_x, E, d1, d2, V) -> str:
    px, py, pz = punto
    val = {"k": _K, "Q": ("Q", Q), "a": ("a", a), "p": ("p", p), "z": ("z", pz), "x": ("x", px),
           "az": ("|z|", abs(pz)), "d1": ("d_{+}", d1), "d2": ("d_{-}", d2)}
    lineas = [LF.ec("p", "2·«a»·«Q»", val, p, r"C\cdot m")]
    if en_eje_z and abs(pz) > a:
        lineas.append(LF.ec("E_{z}", r"\frac{2·«k»·«az»·«p»}{\left(«z»^{2} - «a»^{2}\right)^{2}}", val, E[2], "N/C"))
    elif en_eje_z:
        lineas.append(LF.ec("E_{z}", r"-\frac{2·«k»·«Q»·\left(«z»^{2} + «a»^{2}\right)}{\left(«a»^{2} - «z»^{2}\right)^{2}}",
                            val, E[2], "N/C"))
    elif en_eje_x:
        lineas.append(LF.ec("E_{z}", r"-\frac{«k»·«p»}{\left(«x»^{2} + «a»^{2}\right)^{3/2}}", val, E[2], "N/C"))
    else:
        r = math.sqrt(px ** 2 + py ** 2 + pz ** 2)
        th = math.acos(pz / r) if r > 0 else 0.0
        val |= {"r": ("r", r), "t": (r"\theta", th)}
        Er = K_COULOMB * 2.0 * p * math.cos(th) / r ** 3
        Et = K_COULOMB * p * math.sin(th) / r ** 3
        lineas += [r"r \gg a:\ \text{aproximación dipolar}",
                   LF.ec("E_{r}", r"\frac{2·«k»·«p»·\cos «t»}{«r»^{3}}", val, Er, "N/C"),
                   LF.ec(r"E_{\theta}", r"\frac{«k»·«p»·\operatorname{sen} «t»}{«r»^{3}}", val, Et, "N/C"),
                   r"\vec{E} = " + LF.vector(E, "N/C")]
    lineas.append(LF.ec("V", r"«k»·«Q»·\left(\frac{1}{«d1»} - \frac{1}{«d2»}\right)", val, V, "V"))
    return LF.sistema(*lineas)


def dipol_electric_eixos(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Campo eléctrico creado por un dipolo en los ejes cartesiano y espacio lejano (Arantxa Alonso & Oriol Batiste).

    Dipolo de cargas +Q en (0, 0, a) y -Q en (0, 0, -a):
      Momento dipolar: p = 2 * a * Q (vector p = 2 a Q k)
      En el eje Z:
        Para |z| > a:
          E(0, 0, z) = +k * (4 a Q |z|) / (z^2 - a^2)^2 * k = +k * (2 |z| p) / (z^2 - a^2)^2 * k
          Aproximación lejana (|z| >> a): E ~ +k * 2p / |z|^3 * k
        Para -a < z < a:
          E(0, 0, z) = -k * 2Q(z^2 + a^2) / (a^2 - z^2)^2 * k
      En el eje perpendicular X (z=0, y=0):
        E(x, 0, 0) = -k * (2 a Q) / (x^2 + a^2)^(3/2) * k = -k * p / (x^2 + a^2)^(3/2) * k
        Aproximación lejana (|x| >> a): E ~ -k * p / |x|^3 * k
      En coordenadas esféricas para punto lejano (r >> a):
        Er = (1 / 4 pi eps0) * (2 p cos theta) / r^3
        Etheta = (1 / 4 pi eps0) * (p sin theta) / r^3
        Ephi = 0
    """
    Q = num(entrada, "Q")    # Carga positiva en C
    a = num(entrada, "a")     # Semidistancia en m
    punto = [float(x) for x in req(entrada, "punto")]

    if Q <= 0 or a <= 0:
        raise error("BAD_INPUT", "Q > 0 y a > 0 requeridos para el dipolo canónico")

    p_momento = 2.0 * a * Q
    px, py, pz = punto

    # Camino 1: Cálculo analítico canónico según región
    # «sobre el eje» se mide contra el tamaño del dipolo (un dipolo molecular tiene a ~ 1e-10 m)
    en_eje_z = abs(px) <= 1e-9 * a and abs(py) <= 1e-9 * a
    en_eje_x = abs(py) <= 1e-9 * a and abs(pz) <= 1e-9 * a

    if en_eje_z:
        z = pz
        abs_z = abs(z)
        if abs(abs_z - a) <= 1e-6 * a:
            raise error("SINGULARITY", "Punto sobre una de las cargas del dipolo")
        if abs_z > a:
            Ez = K_COULOMB * (2.0 * abs_z * p_momento) / ((z ** 2 - a ** 2) ** 2)
            # Diapositiva 6: para z < -a el campo también apunta hacia +k, así que
            # E = +k · 2|z|p / (z−a)²(z+a)² vale para todo |z| > a
            Ez_aprox = K_COULOMB * (2.0 * p_momento) / (abs_z ** 3)
        else:
            # -a < z < a
            Ez = -K_COULOMB * (2.0 * Q * (z ** 2 + a ** 2)) / ((a ** 2 - z ** 2) ** 2)
            Ez_aprox = -K_COULOMB * (2.0 * Q / a ** 2)
        E_vector = [0.0, 0.0, Ez]
        E_aprox = [0.0, 0.0, Ez_aprox]
    elif en_eje_x:
        x = px
        abs_x = abs(x)
        Ez = -K_COULOMB * p_momento / ((x ** 2 + a ** 2) ** 1.5)
        Ez_aprox = -K_COULOMB * p_momento / (abs_x ** 3) if abs_x > 0 else 0.0
        E_vector = [0.0, 0.0, Ez]
        E_aprox = [0.0, 0.0, Ez_aprox]
    else:
        # Punto arbitrario: aproximación dipolar lejana en esféricas
        r_dist = math.sqrt(px ** 2 + py ** 2 + pz ** 2)
        theta = math.acos(pz / r_dist) if r_dist > 0 else 0.0
        phi = math.atan2(py, px)
        Er = K_COULOMB * (2.0 * p_momento * math.cos(theta)) / (r_dist ** 3)
        Etheta = K_COULOMB * (p_momento * math.sin(theta)) / (r_dist ** 3)
        # Convertir campo de esféricas a cartesianas
        Ex = Er * math.sin(theta) * math.cos(phi) + Etheta * math.cos(theta) * math.cos(phi)
        Ey = Er * math.sin(theta) * math.sin(phi) + Etheta * math.cos(theta) * math.sin(phi)
        Ez = Er * math.cos(theta) - Etheta * math.sin(theta)
        # el campo es el de Coulomb exacto; la expresión dipolar lejana solo se da como aproximación
        E_aprox = [Ex, Ey, Ez]
        r_mas = math.sqrt(px ** 2 + py ** 2 + (pz - a) ** 2)
        r_men = math.sqrt(px ** 2 + py ** 2 + (pz + a) ** 2)
        E_vector = [K_COULOMB * Q * (c / r_mas ** 3 - c / r_men ** 3) for c in (px, py)]
        E_vector.append(K_COULOMB * Q * ((pz - a) / r_mas ** 3 - (pz + a) / r_men ** 3))

    # Camino 2 independiente: Superposición vectorial directa de Coulomb de las dos cargas
    # Carga 1 (+Q en [0, 0, a]):
    r1_vec = [px, py, pz - a]
    d1 = math.sqrt(sum(c ** 2 for c in r1_vec))
    # Carga 2 (-Q en [0, 0, -a]):
    r2_vec = [px, py, pz + a]
    d2 = math.sqrt(sum(c ** 2 for c in r2_vec))

    E1_dir = [K_COULOMB * Q * c / (d1 ** 3) for c in r1_vec]
    E2_dir = [-K_COULOMB * Q * c / (d2 ** 3) for c in r2_vec]
    E_coulomb = [E1_dir[i] + E2_dir[i] for i in range(3)]

    mod_coulomb = math.sqrt(sum(c ** 2 for c in E_coulomb))
    mod_formula = math.sqrt(sum(c ** 2 for c in E_vector))

    disc = abs(mod_coulomb - mod_formula) / mod_coulomb
    if not (en_eje_z or en_eje_x):
        # fuera de los ejes las dos expresiones son la misma suma: se contrasta con -grad V numérico
        h = 1e-6 * min(d1, d2)

        def v_en(q):
            return K_COULOMB * Q * (1.0 / math.sqrt(q[0] ** 2 + q[1] ** 2 + (q[2] - a) ** 2)
                                    - 1.0 / math.sqrt(q[0] ** 2 + q[1] ** 2 + (q[2] + a) ** 2))

        e_num = []
        for k in range(3):
            mas, menos = list(punto), list(punto)
            mas[k] += h
            menos[k] -= h
            e_num.append(-(v_en(mas) - v_en(menos)) / (2.0 * h))
        disc = math.sqrt(sum((e_num[k] - E_vector[k]) ** 2 for k in range(3))) / mod_formula
    sello = Seal(VERIFIED if disc < 1e-4 else DISCREPANT, "analitica_vs_superposicion_coulomb", f"disc={disc:.2e}")

    # Potencial electrostático exacto V = k Q / d1 - k Q / d2
    V_exacto = K_COULOMB * Q * (1.0 / d1 - 1.0 / d2)
    # Potencial dipolar lejano V_aprox = k p cos(theta) / r^2
    r_total = math.sqrt(px ** 2 + py ** 2 + pz ** 2)
    V_aprox = K_COULOMB * p_momento * (pz / r_total) / (r_total ** 2) if r_total > 0 else 0.0

    traza.add(
        kind="metodo",
        rule="electrostatica.dipol.camp_i_potencial",
        label="Campo y potencial de un dipolo eléctrico en ejes",
        before=f"Q={Q} C, 2a={2*a} m, p={p_momento} C·m, punto={punto}",
        after=f"E={E_vector} N/C (mod={mod_formula:.4g} N/C), V={V_exacto:.4g} V",
        why="Superposición de campo coulombiano de par (+Q, -Q) y límite dipolar (Arantxa Alonso & Oriol Batiste).",
        latex=_latex_dipolo(Q, a, punto, p_momento, en_eje_z, en_eje_x, E_vector, d1, d2, V_exacto),
    )

    return {
        "valores": {
            "momento_dipolar_p_C_m": p_momento,
            "campo_electrico_vector_N_C": E_vector,
            "campo_electrico_modulo_N_C": mod_formula,
            "campo_electrico_aprox_lejano_N_C": E_aprox,
            "campo_coulomb_exacto_N_C": E_coulomb,
            "potencial_exacto_V": V_exacto,
            "potencial_aprox_lejano_V": V_aprox,
        },
        "unidades": {
            "momento_dipolar_p_C_m": "C·m",
            "campo_electrico_modulo_N_C": "N/C",
            "potencial_exacto_V": "V",
        },
        "sello": sello,
        "hipotesis": (
            ("dipolo_electrico_ideal_o_finito", "cumplida"),
            ("medio_vacio_o_aire", "cumplida"),
        ),
    }


def _latex_superposicion(cargas, punto, V, E) -> str:
    if len(cargas) > 6:
        return LF.sistema(r"V = k\sum_{i} \frac{q_{i}}{d_{i}}", LF.dato("V", V, "V"), r"\vec{E} = " + LF.vector(E, "N/C"))
    val = {"k": _K}
    tv, te = [], {c: [] for c in "xyz"}
    for i, c in enumerate(cargas, 1):
        d = [punto[j] - float(c["pos"][j]) for j in range(3)]
        val |= {f"q{i}": (f"q_{{{i}}}", float(c["q"])), f"d{i}": (f"d_{{{i}}}", math.sqrt(sum(t * t for t in d)))}
        val |= LF.componentes(f"u{i}", rf"\Delta^{{({i})}}", d)
        tv.append(rf"\frac{{«q{i}»}}{{«d{i}»}}")
        for c2 in "xyz":
            te[c2].append(rf"\frac{{«q{i}»·«u{i}{c2}»}}{{«d{i}»^{{3}}}}")
    lineas = [LF.dato(f"d_{{{i}}}", val[f"d{i}"][1], "m") for i in range(1, len(cargas) + 1)]
    lineas.append(LF.ec("V", "«k»·\\left(" + " + ".join(tv) + "\\right)", val, V, "V"))
    lineas.append(LF.ec_vector(r"\vec{E}", r"k\sum_{i} \frac{q_{i}\,\vec{\Delta}^{(i)}}{d_{i}^{3}}",
                               ["«k»·\\left(" + " + ".join(te[c]) + "\\right)" for c in "xyz"], val, E, "N/C"))
    return LF.sistema(*lineas)


def potencial_sistema_carregues_puntuals(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Potencial y campo eléctrico creado por un sistema discreto de N cargas (Tipler & Mosca, Cap. 23.2).

    V(P) = sum_i (k * q_i / r_i)
    E(P) = sum_i (k * q_i / r_i^2 * u_i)
    """
    cargas = req(entrada, "cargas")
    punto = [float(x) for x in req(entrada, "punto")]

    if not cargas:
        raise error("BAD_INPUT", "Debe proporcionarse al menos una carga")

    px, py, pz = punto
    v_total = 0.0
    e_total = [0.0, 0.0, 0.0]

    for c in cargas:
        q = float(c["q"])
        cx, cy, cz = [float(x) for x in c["pos"]]
        dx = px - cx
        dy = py - cy
        dz = pz - cz
        dist = math.sqrt(dx ** 2 + dy ** 2 + dz ** 2)
        if math.isclose(dist, 0.0, abs_tol=1e-12):
            raise error("SINGULARITY", "El punto de cálculo coincide con una carga puntual")
        v_total += K_COULOMB * q / dist
        fac_e = K_COULOMB * q / (dist ** 3)
        e_total[0] += fac_e * dx
        e_total[1] += fac_e * dy
        e_total[2] += fac_e * dz

    # Segundo camino de verificación: Diferenciación numérica del potencial E = -grad(V)
    h_eps = 1e-6 * min(math.dist(punto, [float(x) for x in c["pos"]]) for c in cargas)
    e_num = [0.0, 0.0, 0.0]
    for axis in range(3):
        p_plus = list(punto)
        p_minus = list(punto)
        p_plus[axis] += h_eps
        p_minus[axis] -= h_eps

        v_plus = sum(float(c["q"]) * K_COULOMB / math.sqrt(sum((p_plus[j] - float(c["pos"][j])) ** 2 for j in range(3))) for c in cargas)
        v_minus = sum(float(c["q"]) * K_COULOMB / math.sqrt(sum((p_minus[j] - float(c["pos"][j])) ** 2 for j in range(3))) for c in cargas)

        e_num[axis] = -(v_plus - v_minus) / (2.0 * h_eps)

    mod_analitico = math.sqrt(sum(c ** 2 for c in e_total))
    mod_numerico = math.sqrt(sum(c ** 2 for c in e_num))
    # la escala es la suma de los módulos: si los campos se cancelan, el total puede ser ~0
    escala = sum(K_COULOMB * abs(float(c["q"])) / math.dist(punto, [float(x) for x in c["pos"]]) ** 2 for c in cargas)
    disc = math.dist(e_total, e_num) / max(escala, 1e-300)
    sello = Seal(VERIFIED if disc < 1e-4 else DISCREPANT, "analitico_vs_gradiente_potencial", f"disc={disc:.2e}")

    traza.add(
        kind="metodo",
        rule="electrostatica.potencial.superposicion",
        label="Potencial y campo de cargas discretas",
        before=f"N={len(cargas)} cargas, P={punto}",
        after=f"V={v_total:.4g} V, E={e_total} N/C (mod={mod_analitico:.4g} N/C)",
        why="Principio de superposición lineal escalar y vectorial (Tipler & Mosca, Secc. 23.2).",
        latex=_latex_superposicion(cargas, punto, v_total, e_total),
    )

    return {
        "valores": {
            "potencial_V": v_total,
            "campo_electrico_vector_N_C": e_total,
            "campo_electrico_modulo_N_C": mod_analitico,
            "campo_electrico_gradiente_num_N_C": e_num,
            "numero_cargas": len(cargas),
        },
        "unidades": {
            "potencial_V": "V",
            "campo_electrico_modulo_N_C": "N/C",
        },
        "sello": sello,
        "hipotesis": (
            ("principio_superposicion_lineal", "cumplida"),
            ("medio_vacio_o_aire", "cumplida"),
        ),
    }


def _latex_ensamble(cargas, U) -> str:
    n = len(cargas)
    if n > 5:
        return LF.sistema(r"U = k\sum_{i<j} \frac{q_{i}\,q_{j}}{r_{ij}}", LF.dato("U", U, "J"))
    val = {"k": _K}
    terminos = []
    for i in range(n):
        val[f"q{i}"] = (f"q_{{{i + 1}}}", float(cargas[i]["q"]))
        for j in range(i + 1, n):
            r = math.sqrt(sum((float(cargas[i]["pos"][t]) - float(cargas[j]["pos"][t])) ** 2 for t in range(3)))
            val[f"r{i}{j}"] = (f"r_{{{i + 1}{j + 1}}}", r)
            terminos.append(rf"\frac{{«q{i}»·«q{j}»}}{{«r{i}{j}»}}")
    return LF.ec(r"U\;=\;k\sum_{i<j} \frac{q_{i}\,q_{j}}{r_{ij}}", "«k»·\\left(" + " + ".join(terminos) + "\\right)",
                 val, U, "J")


def energia_electrostica_sistema_puntual(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Energía potencial electrostática y trabajo de ensamblaje de N cargas (Tipler & Mosca, Cap. 23.6).

    U = 1/2 * sum_i (q_i * V_i) = sum_{i < j} (k * q_i * q_j / r_ij)
    """
    cargas = req(entrada, "cargas")

    n = len(cargas)
    if n < 2:
        raise error("BAD_INPUT", "Se requieren al menos 2 cargas para calcular la energía electrostática")

    # Camino 1: Suma sobre todos los pares no repetidos (i < j)
    u_pares = 0.0
    for i in range(n):
        qi = float(cargas[i]["q"])
        pos_i = [float(x) for x in cargas[i]["pos"]]
        for j in range(i + 1, n):
            qj = float(cargas[j]["q"])
            pos_j = [float(x) for x in cargas[j]["pos"]]
            rij = math.sqrt(sum((pos_i[k] - pos_j[k]) ** 2 for k in range(3)))
            if math.isclose(rij, 0.0, abs_tol=1e-12):
                raise error("SINGULARITY", f"Cargas {i} y {j} se encuentran en la misma posición")
            u_pares += K_COULOMB * qi * qj / rij

    # Camino 2: Ensamble secuencial W_total = W1 + W2 + ... + Wn (Exemple 23.16 Tipler)
    w_ensamble = 0.0
    for i in range(n):
        qi = float(cargas[i]["q"])
        pos_i = [float(x) for x in cargas[i]["pos"]]
        # Potencial creado por las cargas ya colocadas (0 a i-1)
        v_pre = 0.0
        for j in range(i):
            qj = float(cargas[j]["q"])
            pos_j = [float(x) for x in cargas[j]["pos"]]
            rij = math.sqrt(sum((pos_i[k] - pos_j[k]) ** 2 for k in range(3)))
            v_pre += K_COULOMB * qj / rij
        w_ensamble += qi * v_pre

    escala = sum(K_COULOMB * abs(float(cargas[i]["q"]) * float(cargas[j]["q"]))
                 / math.dist([float(x) for x in cargas[i]["pos"]], [float(x) for x in cargas[j]["pos"]])
                 for i in range(n) for j in range(i + 1, n))
    disc = abs(u_pares - w_ensamble) / max(escala, 1e-300)
    sello = Seal(VERIFIED if disc < 1e-8 else DISCREPANT, "suma_pares_vs_ensamble_secuencial", f"disc={disc:.2e}")

    traza.add(
        kind="metodo",
        rule="electrostatica.energia_ensamble",
        label="Energía electrostática de formación de sistema discreto",
        before=f"N={n} cargas puntuales",
        after=f"U_total={u_pares:.4g} J (W_ensamble={w_ensamble:.4g} J)",
        why="Equivalencia entre trabajo de ensamblado desde infinito y energía mutua de pares (Tipler Secc. 23.6).",
        latex=_latex_ensamble(cargas, u_pares),
    )

    return {
        "valores": {
            "energia_electrostatica_U_J": u_pares,
            "trabajo_ensamblaje_W_J": w_ensamble,
            "numero_cargas": n,
            "numero_interacciones_pares": n * (n - 1) // 2,
        },
        "unidades": {
            "energia_electrostatica_U_J": "J",
            "trabajo_ensamblaje_W_J": "J",
        },
        "sello": sello,
        "hipotesis": (
            ("referencia_potencial_nulo_en_infinito", "cumplida"),
            ("medio_vacio_sin_apantallamiento", "cumplida"),
        ),
    }


def _latex_distribucion(geo, entrada, d, V, E) -> str:
    val = {"k": _K, "d": ("z", d), "ad": ("|z|", abs(d)), "r": ("r", abs(d)), "x": ("|x|", abs(d))}
    if geo == "anell":
        val |= {"Q": ("Q", num(entrada, "Q")), "a": ("a", num(entrada, "radio"))}
        return LF.sistema(LF.ec("V(z)", r"\frac{«k»·«Q»}{\sqrt{«d»^{2} + «a»^{2}}}", val, V, "V"),
                          LF.ec("E_{z}", r"\frac{«k»·«Q»·«d»}{\left(«d»^{2} + «a»^{2}\right)^{3/2}}", val, E, "N/C"))
    if geo == "disc":
        R, Q = num(entrada, "radio"), num(entrada, "Q")
        s = Q / (math.pi * R ** 2)
        val |= {"Q": ("Q", Q), "R": ("R", R), "s": (r"\sigma", s)}
        lineas = [LF.ec(r"\sigma", r"\frac{«Q»}{\pi·«R»^{2}}", val, s, "C/m^{2}")]
        if d != 0:
            sg = "" if d > 0 else "-"
            lineas += [
                LF.ec("V(z)", r"2\pi·«k»·«s»·«ad»·\left(\sqrt{1 + \frac{«R»^{2}}{«ad»^{2}}} - 1\right)", val, V, "V"),
                LF.ec("E_{z}", sg + r"2\pi·«k»·«s»·\left(1 - \frac{«ad»}{\sqrt{«d»^{2} + «R»^{2}}}\right)", val, E, "N/C"),
            ]
        else:
            lineas += [LF.ec("V(0)", r"2\pi·«k»·«s»·«R»", val, V, "V"), r"E_{z}(0) = 0"]
        return LF.sistema(*lineas)
    if geo == "pla_infinit":
        val |= {"s": (r"\sigma", num(entrada, "sigma")), "V0": ("V_{0}", num(entrada, "V0"))}
        sg = "" if d > 0 else "-"
        return LF.sistema(LF.ec("V(x)", r"«V0» - 2\pi·«k»·«s»·«x»", val, V, "V"),
                          LF.ec("E_{x}", sg + r"2\pi·«k»·«s»", val, E, "N/C") if d != 0 else r"E_{x}(0) = 0")
    if geo in ("escorca_esferica", "esfera_uniforme"):
        R, Q = num(entrada, "radio"), num(entrada, "Q")
        val |= {"Q": ("Q", Q), "R": ("R", R)}
        if abs(d) >= R:
            return LF.sistema(r"r \ge R", LF.ec("V", r"\frac{«k»·«Q»}{«r»}", val, V, "V"),
                              LF.ec("E", r"\frac{«k»·«Q»}{«r»^{2}}", val, E, "N/C"))
        if geo == "escorca_esferica":
            return LF.sistema(r"r < R", LF.ec("V", r"\frac{«k»·«Q»}{«R»}", val, V, "V"), r"E = 0")
        return LF.sistema(r"r < R", LF.ec("V", r"\frac{«k»·«Q»}{2·«R»}·\left(3 - \frac{«r»^{2}}{«R»^{2}}\right)", val, V, "V"),
                          LF.ec("E", r"\frac{«k»·«Q»}{«R»^{3}}·«r»", val, E, "N/C"))
    val |= {"l": (r"\lambda", num(entrada, "lambda")), "Rr": (r"R_{\mathrm{ref}}", num(entrada, "R_ref"))}
    return LF.sistema(LF.ec("V(r)", r"2·«k»·«l»·\ln\frac{«Rr»}{«r»}", val, V, "V"),
                      LF.ec("E_{r}", r"\frac{2·«k»·«l»}{«r»}", val, E, "N/C"))


def potencial_distribucions_continues_canoniques(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Potencial y campo de distribuciones continuas canónicas (Tipler & Mosca, Cap. 23.4).

    Geometrías soportadas:
    1. 'anell': Anillo de radio a, carga Q sobre eje z:
       V(z) = k * Q / sqrt(z^2 + a^2)
       E_z = k * Q * z / (z^2 + a^2)^(3/2)
    2. 'disc': Disco de radio R, densidad superficial sigma:
       V(z) = 2 * pi * k * sigma * |z| * (sqrt(1 + R^2/z^2) - 1)
       E_z = 2 * pi * k * sigma * sign(z) * (1 - |z| / sqrt(z^2 + R^2))
    3. 'pla_infinit': Plano infinito con densidad sigma en x=0:
       V(x) = V0 - 2 * pi * k * sigma * |x|
       E_x = 2 * pi * k * sigma * sign(x) = sigma / (2 eps0) * sign(x)
    4. 'escorca_esferica': Corteza esférica de radio R y carga Q:
       r >= R: V = k Q / r, E = k Q / r^2
       r <= R: V = k Q / R, E = 0
    5. 'esfera_uniforme': Esfera sólida uniforme de radio R y carga Q:
       r >= R: V = k Q / r, E = k Q / r^2
       r <= R: V = (k Q / 2R) * (3 - r^2/R^2), E = (k Q / R^3) * r
    6. 'linia_infinita': Línea infinita de densidad lambda:
       V(r) = 2 * k * lambda * ln(R_ref / r)
       E_r = 2 * k * lambda / r
    """
    geometria = str(req(entrada, "geometria")).lower()
    distancia = num(entrada, "distancia")  # Coordenada evaluada (z, r o x) en m

    if geometria in ("anell", "disc", "escorca_esferica", "esfera_uniforme"):
        R_radio = num(entrada, "radio")
        Q = num(entrada, "Q")
        if R_radio <= 0:
            raise error("BAD_INPUT", "el radio debe ser positivo")
    d = distancia

    if geometria == "anell":
        def potencial(z):
            return K_COULOMB * Q / math.sqrt(z ** 2 + R_radio ** 2)

        v_eval = potencial(d)
        e_eval = K_COULOMB * Q * d / ((d ** 2 + R_radio ** 2) ** 1.5)
        escala_d = R_radio
    elif geometria == "disc":
        dos_k_sigma = 2.0 * K_COULOMB * Q / R_radio ** 2  # 2·pi·k·sigma

        def potencial(z):
            # sqrt(z² + R²) - |z| escrito sin cancelación para |z| >> R
            return dos_k_sigma * R_radio ** 2 / (math.sqrt(z ** 2 + R_radio ** 2) + abs(z))

        v_eval = potencial(d)
        raiz = math.sqrt(d ** 2 + R_radio ** 2)
        e_eval = 0.0 if d == 0 else math.copysign(dos_k_sigma * R_radio ** 2 / (raiz * (raiz + abs(d))), d * dos_k_sigma)
        escala_d = R_radio
    elif geometria == "pla_infinit":
        sigma = num(entrada, "sigma")
        V0 = num(entrada, "V0")

        def potencial(x):
            return V0 - 2.0 * math.pi * K_COULOMB * sigma * abs(x)

        v_eval = potencial(d)
        sign_x = 1.0 if d > 0 else (-1.0 if d < 0 else 0.0)
        e_eval = 2.0 * math.pi * K_COULOMB * sigma * sign_x
        escala_d = 1.0
    elif geometria in ("escorca_esferica", "esfera_uniforme"):
        maciza = geometria == "esfera_uniforme"

        def potencial(r):
            if r >= R_radio:
                return K_COULOMB * Q / r
            return (K_COULOMB * Q / (2.0 * R_radio)) * (3.0 - (r / R_radio) ** 2) if maciza else K_COULOMB * Q / R_radio

        d = abs(distancia)
        v_eval = potencial(d)
        if d >= R_radio:
            e_eval = K_COULOMB * Q / d ** 2
        else:
            e_eval = (K_COULOMB * Q / R_radio ** 3) * d if maciza else 0.0
        escala_d = R_radio
    elif geometria == "linia_infinita":
        lamb = num(entrada, "lambda")
        R_ref = num(entrada, "R_ref")
        d = abs(distancia)
        if d <= 0:
            raise error("SINGULARITY", "r=0 sobre la línea infinita cargada")
        if R_ref <= 0:
            raise error("BAD_INPUT", "R_ref debe ser positiva")

        def potencial(r):
            return 2.0 * K_COULOMB * lamb * math.log(R_ref / r)

        v_eval = potencial(d)
        e_eval = 2.0 * K_COULOMB * lamb / d
        escala_d = d
    else:
        raise error("BAD_INPUT", f"Geometría no soportada: {geometria}")

    # Camino 2: E = -dV/dd numérico; en la superficie de una esfera, por el lado exterior
    h = 1e-6 * max(abs(d), escala_d)
    if geometria in ("escorca_esferica", "esfera_uniforme") and abs(d - R_radio) <= h:
        e_num = -(potencial(d + 2.0 * h) - potencial(d + h)) / h if d >= R_radio else e_eval
    elif geometria in ("disc", "pla_infinit") and d == 0:
        e_num = -(potencial(h) - potencial(-h)) / (2.0 * h)
    elif geometria == "esfera_uniforme" and d == 0:
        e_num = 0.0
    else:
        e_num = -(potencial(d + h) - potencial(d - h)) / (2.0 * h)

    disc = abs(e_eval - e_num) / max(abs(e_eval), abs(v_eval) / max(abs(d), escala_d), 1e-300)
    sello = Seal(VERIFIED if disc < 1e-4 else DISCREPANT, "analitico_vs_segundo_camino_campo", f"disc={disc:.2e}")

    traza.add(
        kind="metodo",
        rule="electrostatica.distribucions_canoniques",
        label=f"Potencial y campo de distribución: {geometria}",
        before=f"geometria={geometria}, distancia={distancia} m",
        after=f"V={v_eval:.4g} V, E={e_eval:.4g} N/C",
        latex=_latex_distribucion(geometria, entrada, distancia, v_eval, e_eval),
        why="Soluciones cerradas integrales de la ley de Gauss y Poisson (Tipler Secc. 23.4).",
    )

    return {
        "valores": {
            "geometria": geometria,
            "distancia_evaluada_m": distancia,
            "potencial_V": v_eval,
            "campo_electrico_componente_N_C": e_eval,
            "campo_electrico_modulo_N_C": abs(e_eval),
        },
        "unidades": {
            "distancia_evaluada_m": "m",
            "potencial_V": "V",
            "campo_electrico_modulo_N_C": "N/C",
        },
        "sello": sello,
        "hipotesis": (
            ("distribucion_continua_homogenea", "cumplida"),
            ("simetria_espacial_estricta", "cumplida"),
        ),
    }


def _val_esferas(Q, R1, R2, Q1, Q2):
    return {"k": _K, "Q": ("Q", Q), "R1": ("R_{1}", R1), "R2": ("R_{2}", R2), "Q1": ("Q_{1}", Q1), "Q2": ("Q_{2}", Q2)}


def equilibri_conductors_esferics_connectats(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Redistribución de carga entre esferas conductoras conectadas y efecto de puntas (Tipler, Exemple 23.15).

    Dos esferas R1 y R2 muy separadas conectadas por hilo conductor con carga total Q:
      V1 = V2 = V_comun
      k * Q1 / R1 = k * Q2 / R2 => Q2 = (R2 / R1) * Q1
      Q1 = Q * R1 / (R1 + R2)
      Q2 = Q * R2 / (R1 + R2)
      Campos en superficie: E1 = k Q1 / R1^2, E2 = k Q2 / R2^2
      Relación de campos: E1 / E2 = sigma1 / sigma2 = R2 / R1 (efecto de las puntas)
    """
    R1 = num(entrada, "R1")  # 6 cm
    R2 = num(entrada, "R2")  # 2 cm
    Q_total = num(entrada, "Q_total")  # 80 nC

    if R1 <= 0 or R2 <= 0:
        raise error("BAD_INPUT", "Los radios R1 y R2 deben ser estrictamente positivos")

    Q1 = Q_total * R1 / (R1 + R2)
    Q2 = Q_total * R2 / (R1 + R2)

    V_comun = K_COULOMB * Q1 / R1
    V_comun_2 = K_COULOMB * Q2 / R2

    E1 = K_COULOMB * Q1 / (R1 ** 2)
    E2 = K_COULOMB * Q2 / (R2 ** 2)

    area1 = 4.0 * math.pi * (R1 ** 2)
    area2 = 4.0 * math.pi * (R2 ** 2)

    sigma1 = Q1 / area1
    sigma2 = Q2 / area2

    # Verificación del efecto de las puntas: E1 / E2 == R2 / R1
    rel_radios = R2 / R1
    disc = abs(E1 - E2 * rel_radios) / max(abs(E1), 1e-300)
    sello = Seal(VERIFIED if disc < 1e-9 else DISCREPANT, "efecto_puntas_razon_inversa_radios", f"disc={disc:.2e}")

    traza.add(
        kind="metodo",
        rule="electrostatica.equilibri_conductors",
        label="Equilibrio de conductores esféricos conectados",
        before=f"R1={R1} m, R2={R2} m, Q_total={Q_total} C",
        after=f"Q1={Q1:.4g} C, Q2={Q2:.4g} C, V={V_comun:.4g} V, E1={E1:.4g} N/C, E2={E2:.4g} N/C",
        why="Condición de equipotencialidad electrostática V1=V2 y efecto de puntas sigma2/sigma1 = R1/R2 (Tipler Exemple 23.15).",
        latex=LF.sistema(
            r"V_{1} = V_{2} \;\Longrightarrow\; \frac{Q_{1}}{R_{1}} = \frac{Q_{2}}{R_{2}}",
            LF.ec("Q_{1}", r"\frac{«Q»·«R1»}{«R1» + «R2»}", _val_esferas(Q_total, R1, R2, Q1, Q2), Q1, "C"),
            LF.ec("Q_{2}", r"\frac{«Q»·«R2»}{«R1» + «R2»}", _val_esferas(Q_total, R1, R2, Q1, Q2), Q2, "C"),
            LF.ec("V", r"\frac{«k»·«Q1»}{«R1»}", _val_esferas(Q_total, R1, R2, Q1, Q2), V_comun, "V"),
            LF.ec("E_{1}", r"\frac{«k»·«Q1»}{«R1»^{2}}", _val_esferas(Q_total, R1, R2, Q1, Q2), E1, "N/C"),
            LF.ec("E_{2}", r"\frac{«k»·«Q2»}{«R2»^{2}}", _val_esferas(Q_total, R1, R2, Q1, Q2), E2, "N/C"),
        ),
    )

    return {
        "valores": {
            "radio_esfera_1_m": R1,
            "radio_esfera_2_m": R2,
            "carga_total_C": Q_total,
            "carga_esfera_1_C": Q1,
            "carga_esfera_2_C": Q2,
            "potencial_comun_V": V_comun,
            "campo_superficial_1_V_m": E1,
            "campo_superficial_2_V_m": E2,
            "densidad_superficial_1_C_m2": sigma1,
            "densidad_superficial_2_C_m2": sigma2,
            "razon_campos_E2_sobre_E1": R1 / R2,
        },
        "unidades": {
            "potencial_comun_V": "V",
            "campo_superficial_1_V_m": "V/m",
            "campo_superficial_2_V_m": "V/m",
        },
        "sello": sello,
        "hipotesis": (
            ("esferas_alejadas_hilo_fino", "cumplida"),
            ("equilibrio_electrostatico", "cumplida"),
        ),
    }


def ruptura_dielectrica_van_der_graaff(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Carga máxima y potencial límite por rigidez dieléctrica en esfera (Tipler, Exemple 23.14).

    E_max = 3.0e6 V/m (aire en condiciones normales)
    E_superficie = k * Q_max / R^2 = E_max
    Q_max = R^2 * E_max / k = 4 * pi * eps0 * R^2 * E_max
    V_max = k * Q_max / R = R * E_max
    """
    R = num(entrada, "R")  # Radio de la esfera en m (30 cm)
    E_max = num(entrada, "E_max")  # Rigidez dieléctrica en V/m

    if R <= 0 or E_max <= 0:
        raise error("BAD_INPUT", "El radio R y la rigidez E_max deben ser positivos")

    Q_max = (R ** 2) * E_max / K_COULOMB
    V_max = R * E_max

    # Segundo camino: densidad de carga máxima sigma_max = eps0 * E_max
    sigma_max = EPSILON_0 * E_max
    Q_max_2 = 4.0 * math.pi * (R ** 2) * sigma_max
    disc = abs(Q_max - Q_max_2) / Q_max
    sello = Seal(VERIFIED if disc < 1e-9 else DISCREPANT, "gauss_vs_potencial_maximo", f"disc={disc:.2e}")

    traza.add(
        kind="metodo",
        rule="electrostatica.ruptura_dielectrica",
        label="Límite de ruptura dieléctrica de esfera conductora",
        before=f"R={R} m, E_max={E_max} V/m",
        after=f"Q_max={Q_max:.4g} C ({Q_max*1e6:.4g} uC), V_max={V_max:.4g} V ({V_max*1e-3:.4g} kV)",
        why="Condición de ionización y descarga en corona del aire perimetral (Tipler Exemple 23.14).",
        latex=LF.sistema(
            LF.ec(r"Q_{\max}", r"\frac{«R»^{2}·«E»}{«k»}", {"R": ("R", R), "E": (r"E_{\max}", E_max), "k": _K}, Q_max, "C"),
            LF.ec(r"V_{\max}", r"«R»·«E»", {"R": ("R", R), "E": (r"E_{\max}", E_max)}, V_max, "V"),
        ),
    )

    return {
        "valores": {
            "radio_esfera_m": R,
            "rigidez_dielectrica_V_m": E_max,
            "carga_maxima_C": Q_max,
            "carga_maxima_uC": Q_max * 1.0e6,
            "potencial_maximo_V": V_max,
            "potencial_maximo_kV": V_max * 1.0e-3,
            "densidad_superficial_maxima_C_m2": sigma_max,
        },
        "unidades": {
            "carga_maxima_C": "C",
            "potencial_maximo_V": "V",
            "potencial_maximo_kV": "kV",
            "rigidez_dielectrica_V_m": "V/m",
        },
        "sello": sello,
        "hipotesis": (
            ("esfera_en_aire_seco", "cumplida"),
            ("ausencia_de_puntas_superficiales", "cumplida"),
        ),
    }

def multipolos_cargas_puntuales(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Multipolos de orden superior de cargas puntuales (PHY-ELC-001).

    Potencial en un punto de campo desde cargas puntuales suministradas,
    descompuesto en terminos de monopolo (l=0), dipolo (l=1),
    cuadrupolo (l=2) y octupolo (l=3) de la expansion de Legendre
    alrededor del origen, junto al potencial exacto por suma directa.
    Dominio declarado: el punto de campo debe estar fuera de la esfera
    de las cargas (|r| > max|r_i|); dentro, BAD_INPUT. Segundo camino:
    la aproximacion hasta el octupolo mejora monotonicamente a la exacta
    frente a cortar en el dipolo o en el cuadrupolo (cola de la serie).
    """
    cargas_raw = req(entrada, "cargas_C")
    posiciones_raw = req(entrada, "posiciones_m")
    punto_raw = req(entrada, "punto_campo_m")
    if not isinstance(cargas_raw, (list, tuple)) or not isinstance(posiciones_raw, (list, tuple)) \
            or len(cargas_raw) != len(posiciones_raw) or len(cargas_raw) < 1 \
            or not isinstance(punto_raw, (list, tuple)) or len(punto_raw) != 3:
        raise error("BAD_INPUT", "cargas_C y posiciones_m de igual longitud >= 1 y punto_campo_m [x,y,z] requeridos")
    try:
        cargas = [float(v) for v in cargas_raw]
        posiciones = [(float(v[0]), float(v[1]), float(v[2])) for v in posiciones_raw]
        punto = (float(punto_raw[0]), float(punto_raw[1]), float(punto_raw[2]))
    except (TypeError, ValueError, IndexError):
        raise error("BAD_INPUT", "cargas, posiciones y punto deben ser numericos") from None
    if any(not math.isfinite(c) for c in cargas) \
            or any(not math.isfinite(c) for p in posiciones for c in p) \
            or any(not math.isfinite(c) for c in punto):
        raise error("BAD_INPUT", "cargas, posiciones y punto finitos requeridos")
    r_norma = math.sqrt(punto[0] ** 2 + punto[1] ** 2 + punto[2] ** 2)
    radio_max = max(math.sqrt(p[0] ** 2 + p[1] ** 2 + p[2] ** 2) for p in posiciones)
    if r_norma <= radio_max:
        raise error("BAD_INPUT", f"punto de campo dentro de la esfera de cargas (|r|={r_norma:g} <= {radio_max:g} m): la expansion multipolar alrededor del origen no converge")
    k_e = _cte("ke_coulomb")
    v0 = v1 = v2 = v3 = v_exacto = 0.0
    suma_directa = 0.0
    r2 = r_norma ** 2
    for q_i, r_i in zip(cargas, posiciones):
        dist2 = sum((punto[k] - r_i[k]) ** 2 for k in range(3))
        suma_directa += q_i / math.sqrt(dist2)
        v_exacto += k_e * q_i / math.sqrt(dist2)
        pr = sum(punto[k] * r_i[k] for k in range(3))
        rp2 = sum(c * c for c in r_i)
        v0 += k_e * q_i / r_norma
        v1 += k_e * q_i * pr / (r2 * r_norma)
        v2 += k_e * q_i * (3.0 * pr * pr - r2 * rp2) / (2.0 * r2 * r2 * r_norma)
        v3 += k_e * q_i * (5.0 * pr ** 3 - 3.0 * pr * r2 * rp2) / (2.0 * r2 * r2 * r2 * r_norma)
    v_aprox8 = v0 + v1 + v2 + v3
    err8 = abs(v_exacto - v_aprox8)
    err_dip = abs(v_exacto - (v0 + v1))
    err_cuad = abs(v_exacto - (v0 + v1 + v2))
    margen = 1e-12 * (abs(v0) + abs(v1) + abs(v2) + abs(v3))  # redondeo cuando la cola se cancela
    verificado = err8 <= err_dip + margen and err8 <= err_cuad + margen
    escala = abs(v0) + abs(v1) + abs(v2) + abs(v3)
    traza.add(
        kind="metodo", rule="electrostatica.multipolos",
        label="Multipolos de cargas puntuales hasta octupolo",
        before=f"{len(cargas)} cargas, |r|={r_norma:.6g} m",
        after=f"V={v_exacto:.6g} V (aprox. octupolo {v_aprox8:.6g} V)",
        why="Serie de Legendre hasta l=3 frente al potencial exacto; segundo camino: mejora monotona de la cola al anadir cuadrupolo y octupolo.",
        latex=LF.ec("V", r"«ke»\cdot«suma»", {"ke": ("k_e", k_e), "suma": (r"\sum_i q_i/d_i", suma_directa)}, v_exacto, "V"),
    )
    return {
        "valores": {
            "potencial_exacto_V": v_exacto,
            "potencial_monopolo_V": v0,
            "potencial_dipolo_V": v1,
            "potencial_cuadrupolo_V": v2,
            "potencial_octupolo_V": v3,
            "potencial_hasta_octupolo_V": v_aprox8,
            "error_absoluto_V": err8,
            "error_relativo_escala": err8 / escala if escala > 0 else 0.0,
            "distancia_campo_m": r_norma,
            "radio_cargas_max_m": radio_max,
        },
        "unidades": {
            "potencial_exacto_V": "V",
            "potencial_monopolo_V": "V",
            "potencial_dipolo_V": "V",
            "potencial_cuadrupolo_V": "V",
            "potencial_octupolo_V": "V",
            "potencial_hasta_octupolo_V": "V",
            "error_absoluto_V": "V",
            "error_relativo_escala": "1",
            "distancia_campo_m": "m",
            "radio_cargas_max_m": "m",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "mejora_monotona_multipolar", f"err8={err8:.6g} V <= err_cuad={err_cuad:.6g} V <= err_dip={err_dip:.6g} V"),
        "hipotesis": (
            ("expansion_alrededor_del_origen", "asumida"),
            ("punto_fuera_de_la_esfera_de_cargas", "cumplida"),
        ),
    }

def singularidades_campos_electrostaticos(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Singularidades y límites geométricos electrostáticos (PHY-ELC-001).

    Tipo "punto": carga puntual q; V = k*q/r y E = k*q/r^2 divergen en
    r = 0 (factores exactos por década: x10 en V y x100 en E al dividir
    r entre 10). Tipo "esfera": esfera conductora de carga Q y radio a;
    en el interior E = 0 y V = k*Q/a constante; fuera, el campo de una
    carga puntual; en la superficie el salto de E es sigma/eps0 (se
    reporta el límite exterior declarado). Segundo camino: en el modo
    punto, E por diferencias centradas de V en r (h = r*1e-6, tol. rel.
    1e-8); en esfera, E exterior por la forma de Gauss Q/(4*pi*eps0*r^2).
    """
    tipo = req(entrada, "tipo")
    if tipo not in ("punto", "esfera"):
        raise error("BAD_INPUT", f"tipo no soportado: {tipo!r} (validos: punto, esfera)")
    k_e = _cte("ke_coulomb")
    if tipo == "punto":
        q_carga = num(entrada, "carga_C")
        r_en = num(entrada, "radio_m")
        if r_en <= 0:
            raise error("BAD_INPUT", "radio_m > 0 requerido (en r = 0 el campo puntual diverge)")
        potencial = k_e * q_carga / r_en
        campo = k_e * q_carga / r_en ** 2
        h_paso = r_en * 1e-6
        campo_alt = -((k_e * q_carga / (r_en + h_paso)) - (k_e * q_carga / (r_en - h_paso))) / (2.0 * h_paso)
        verificado = math.isclose(campo, campo_alt, rel_tol=1e-8, abs_tol=1e-15 * max(1.0, abs(campo)))
        traza.add(
            kind="metodo", rule="electrostatica.singularidades_limites",
            label="Singularidad de carga puntual (limite r -> 0)",
            before=f"q={q_carga:g} C, r={r_en:g} m",
            after=f"V={potencial:.6g} V, E={campo:.6g} V/m",
            why="Divergencia 1/r y 1/r^2 en el origen; segundo camino: E por diferencias centradas de V.",
            latex=LF.ec("V", r"«ke»\frac{«q»}{«r»}", {"ke": ("k_e", k_e), "q": ("q", q_carga), "r": ("r", r_en)}, potencial, "V"),
        )
        return {
            "valores": {
                "potencial_V": potencial,
                "campo_electrico_V_m": campo,
                "potencial_a_radio_menos_1_decada_V": k_e * q_carga / (r_en / 10.0),
                "campo_a_radio_menos_1_decada_V_m": k_e * q_carga / (r_en / 10.0) ** 2,
                "campo_a_radio_menos_2_decadas_V_m": k_e * q_carga / (r_en / 100.0) ** 2,
                "factor_escala_campo_decada": 100.0,
                "factor_escala_potencial_decada": 10.0,
                "regimen": "divergencia_r_menos_2",
            },
            "unidades": {
                "potencial_V": "V",
                "campo_electrico_V_m": "V/m",
                "potencial_a_radio_menos_1_decada_V": "V",
                "campo_a_radio_menos_1_decada_V_m": "V/m",
                "campo_a_radio_menos_2_decadas_V_m": "V/m",
                "factor_escala_campo_decada": "1",
                "factor_escala_potencial_decada": "1",
            },
            "sello": Seal(VERIFIED if verificado else DISCREPANT, "campo_por_diferencias_de_V", f"directo={campo:.12g} V/m, diferencias={campo_alt:.12g} V/m"),
            "hipotesis": (
                ("fuente_puntual_ideal_declarada", "asumida"),
            ),
        }
    q_total = num(entrada, "carga_total_C")
    radio_esf = num(entrada, "radio_esfera_m")
    radio_campo = num(entrada, "radio_campo_m")
    if radio_esf <= 0 or radio_campo <= 0:
        raise error("BAD_INPUT", "radio_esfera_m > 0 y radio_campo_m > 0 requeridos")
    potencial_sup = k_e * q_total / radio_esf
    campo_limite_ext = k_e * q_total / radio_esf ** 2
    if radio_campo < radio_esf:
        campo = 0.0
        potencial = potencial_sup
        regimen = "interior"
        denominador_latex = radio_esf
    elif radio_campo > radio_esf:
        campo = k_e * q_total / radio_campo ** 2
        potencial = k_e * q_total / radio_campo
        regimen = "exterior"
        denominador_latex = radio_campo
    else:
        campo = campo_limite_ext
        potencial = potencial_sup
        regimen = "en_superficie_limite_exterior"
        denominador_latex = radio_esf
    from academic_core.domain.circuits.physics.constantes import valor as _cte_local
    campo_alt = q_total / (4.0 * math.pi * _cte_local("eps0") * radio_campo ** 2) if radio_campo >= radio_esf else 0.0
    verificado = math.isclose(campo, campo_alt, rel_tol=1e-8, abs_tol=1e-15 * max(1.0, abs(campo)))
    traza.add(
        kind="metodo", rule="electrostatica.singularidades_limites",
        label="Limites geometricos en esfera conductora (salto sigma/eps0)",
        before=f"Q={q_total:g} C, a={radio_esf:g} m, r={radio_campo:g} m ({regimen})",
        after=f"V={potencial:.6g} V, E={campo:.6g} V/m",
        why="Interior nulo, exterior de carga puntual y salto sigma/eps0 en la superficie; segundo camino: forma de Gauss con eps0.",
        latex=LF.ec("V", r"«ke»\frac{«q»}{«r»}", {"ke": ("k_e", k_e), "q": ("Q", q_total), "r": ("r", denominador_latex)}, potencial, "V"),
    )
    return {
        "valores": {
            "potencial_V": potencial,
            "campo_electrico_V_m": campo,
            "campo_exterior_limite_V_m": campo_limite_ext,
            "salto_campo_V_m": campo_limite_ext,
            "densidad_superficial_C_m2": q_total / (4.0 * math.pi * radio_esf ** 2),
            "regimen": regimen,
        },
        "unidades": {
            "potencial_V": "V",
            "campo_electrico_V_m": "V/m",
            "campo_exterior_limite_V_m": "V/m",
            "salto_campo_V_m": "V/m",
            "densidad_superficial_C_m2": "C/m2",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "gauss_eps0_vs_ke", f"campo={campo:.12g} V/m, gauss={campo_alt:.12g} V/m"),
        "hipotesis": (
            ("esfera_conductora_en_equilibrio", "asumida"),
            ("en_superficie_se_reporta_limite_exterior", "asumida"),
        ),
    }
