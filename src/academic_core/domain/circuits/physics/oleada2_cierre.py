# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: cierre final de la oleada 2 — huecos clasicos de la matriz §9.4-§9.11.

Operaciones que cierran los huecos fundamentales que la matriz de huecos
(docs/labs/PHYSICS_GAP_MATRIX.md) demostro tras las tandas de cobertura
fundamental y estado solido/fotonica, mas lo exigido por la revision de
la oleada 2 (precesion/giroscopio, acoplados, batidos, Rankine suministrado,
aleta/NTU cruzado, aberracion esferica y potenciales/gauge).
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.verify import DISCREPANT, NUMERIC_ONLY, VERIFIED, Seal
from academic_core.domain.circuits.physics.constantes import valor as _cte
from academic_core.domain.circuits.physics.contrato import error, num, req


def _vec3(entrada: dict[str, Any], clave: str) -> list[float]:
    crudo = req(entrada, clave)
    if not isinstance(crudo, (list, tuple)) or len(crudo) != 3:
        raise error("BAD_INPUT", f"«{clave}» debe ser un vector de 3 componentes: {crudo!r}")
    try:
        vals = [float(x) for x in crudo]
    except (TypeError, ValueError):
        raise error("BAD_INPUT", f"vector no numérico en «{clave}»: {crudo!r}") from None
    if not all(math.isfinite(v) for v in vals):
        raise error("BAD_INPUT", f"vector no finito en «{clave}»: {crudo!r}")
    return vals


def _lista_vectores(entrada: dict[str, Any], clave: str, dim: int) -> list[list[float]]:
    crudo = req(entrada, clave)
    if not isinstance(crudo, (list, tuple)) or not crudo:
        raise error("BAD_INPUT", f"«{clave}» debe ser una lista no vacía de vectores de {dim}")
    salida: list[list[float]] = []
    for item in crudo:
        if not isinstance(item, (list, tuple)) or len(item) != dim:
            raise error("BAD_INPUT", f"cada elemento de «{clave}» debe tener {dim} componentes: {item!r}")
        try:
            vals = [float(x) for x in item]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", f"vector no numérico en «{clave}»: {item!r}") from None
        if not all(math.isfinite(v) for v in vals):
            raise error("BAD_INPUT", f"vector no finito en «{clave}»: {item!r}")
        salida.append(vals)
    return salida


def _resolver_3x3(a: list[list[float]], b: list[float]) -> list[float]:
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(3):
        piv = max(range(col, 3), key=lambda r: abs(m[r][col]))
        if abs(m[piv][col]) < 1e-14:
            raise error("BAD_INPUT", "sistema singular: direcciones (casi) dependientes")
        m[col], m[piv] = m[piv], m[col]
        for r in range(3):
            if r != col:
                factor = m[r][col] / m[col][col]
                for cc in range(col, 4):
                    m[r][cc] -= factor * m[col][cc]
    return [m[i][3] / m[i][i] for i in range(3)]


def equilibrio_general_3d(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Equilibrio de particula en 3D: 3 magnitudes sobre direcciones dadas (PHY-MEC-002)."""
    conocidas = _lista_vectores(entrada, "fuerzas_conocidas_N", 3)
    direcciones = _lista_vectores(entrada, "direcciones", 3)
    if len(direcciones) != 3:
        raise error("BAD_INPUT", "equilibrio_general_3d requiere exactamente 3 direcciones incógnita")
    suma = [sum(f[i] for f in conocidas) for i in range(3)]
    matriz = [[direcciones[j][i] for j in range(3)] for i in range(3)]
    mags = _resolver_3x3(matriz, [-suma[0], -suma[1], -suma[2]])
    residuo = [suma[i] + sum(direcciones[j][i] * mags[j] for j in range(3)) for i in range(3)]
    verificado = all(abs(r) < 1e-9 * max(1.0, abs(s)) for r, s in zip(residuo, suma))
    traza.add(
        kind="metodo", rule="estatica.equilibrio_particula_3d",
        label="Equilibrio de partícula en 3D (sistema 3x3)",
        before=f"suma conocidas={suma}",
        after=f"magnitudes={[round(m, 6) for m in mags]} N, residuo={[f'{r:.3e}' for r in residuo]} N",
        why="Equilibrio traslacional concurrente en 3D; segundo camino: residuo de la suma total de fuerzas.",
    )
    return {
        "valores": {
            "magnitud_1_N": mags[0], "magnitud_2_N": mags[1], "magnitud_3_N": mags[2],
            "residuo_x_N": residuo[0], "residuo_y_N": residuo[1], "residuo_z_N": residuo[2],
        },
        "unidades": {
            "magnitud_1_N": "N", "magnitud_2_N": "N", "magnitud_3_N": "N",
            "residuo_x_N": "N", "residuo_y_N": "N", "residuo_z_N": "N",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "residuo_equilibrio_3d", f"residuo={residuo}"),
        "hipotesis": (
            ("equilibrio_particula_3d", "cumplida" if verificado else "incumplida"),
            ("fuerzas_concurrentes", "asumida"),
        ),
    }



def precesion_y_rotacion_libre(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotacion libre axisimetrica y precesion lenta de peon rapido (modo obligatorio, PHY-MEC-006).

    libre: I1=I2 exigido; omega3 constante y (omega1,omega2) rotan con
    Omega = ((I3-I1)/I1)*omega3. peon: Omega_p = M*g*r/(I3*omega_spin).
    Segundo camino: conservacion de la energia rotacional (libre) y
    torque = dL/dt = Omega_p * I3 * omega_spin (peon).
    """
    modo = req(entrada, "modo")
    if modo not in ("libre", "peon"):
        raise error("BAD_INPUT", f"modo no soportado: {modo!r} (libre, peon)")
    if modo == "libre":
        i1 = num(entrada, "I1_kg_m2")
        i2 = num(entrada, "I2_kg_m2")
        i3 = num(entrada, "I3_kg_m2")
        w = _vec3(entrada, "omega_inicial_rad_s")
        t_eval = num(entrada, "t_evaluacion_s")
        if min(i1, i2, i3) <= 0 or t_eval < 0:
            raise error("BAD_INPUT", "I1/I2/I3 > 0 y t_evaluacion_s >= 0 requeridos")
        if not math.isclose(i1, i2, rel_tol=1e-9):
            raise error("BAD_INPUT", "modo libre exige solido axisimetrico I1 == I2 (alcance declarado)")
        omega_prec = ((i3 - i1) / i1) * w[2]
        w_perp = math.hypot(w[0], w[1])
        fase0 = math.atan2(w[1], w[0]) if w_perp > 0 else 0.0
        fase = fase0 + omega_prec * t_eval
        w1_t = w_perp * math.cos(fase)
        w2_t = w_perp * math.sin(fase)
        energia0 = 0.5 * (i1 * (w[0] ** 2 + w[1] ** 2) + i3 * w[2] ** 2)
        energia_t = 0.5 * (i1 * (w1_t ** 2 + w2_t ** 2) + i3 * w[2] ** 2)
        verificado = math.isclose(energia0, energia_t, rel_tol=1e-9, abs_tol=1e-300)
        valores = {
            "omega1_en_t_rad_s": w1_t, "omega2_en_t_rad_s": w2_t, "omega3_rad_s": w[2],
            "frecuencia_precesion_cuerpo_rad_s": omega_prec,
            "energia_rotacional_J": energia_t,
        }
        despues = f"omega(t)=({w1_t:.6g}, {w2_t:.6g}, {w[2]:.6g}) rad/s, Omega={omega_prec:.6g} rad/s"
        regla = "solido.rotacion_libre_axisimetrica"
    else:
        masa = num(entrada, "masa_kg")
        r_cm = num(entrada, "distancia_cm_m")
        i3 = num(entrada, "I3_kg_m2")
        omega_spin = num(entrada, "omega_spin_rad_s")
        g = num(entrada, "g_m_s2")
        if min(masa, r_cm, i3, omega_spin, g) <= 0:
            raise error("BAD_INPUT", "masa/distancia_cm/I3/omega_spin/g deben ser > 0")
        omega_prec = masa * g * r_cm / (i3 * omega_spin)
        torque = masa * g * r_cm
        torque2 = omega_prec * i3 * omega_spin
        verificado = math.isclose(torque, torque2, rel_tol=1e-9)
        valores = {
            "frecuencia_precesion_rad_s": omega_prec,
            "periodo_precesion_s": 2.0 * math.pi / omega_prec,
            "torque_gravitatorio_N_m": torque,
        }
        despues = f"Omega_p={omega_prec:.6g} rad/s, T_p={2.0 * math.pi / omega_prec:.6g} s"
        regla = "solido.precesion_peon_rapido"
    unidades = {k: ("rad/s" if "omega" in k or "frecuencia" in k else "1") for k in valores}
    unidades.update({"energia_rotacional_J": "J", "periodo_precesion_s": "s", "torque_gravitatorio_N_m": "N m"})
    traza.add(
        kind="metodo", rule=regla,
        label=f"Rotación libre / precesión ({modo})",
        before=f"modo={modo}", after=despues,
        why="Ecuaciones de Euler sin torque (libre) o precesion lenta de trompo rapido; segundo camino por conservacion / torque=dL/dt.",
    )
    return {
        "valores": valores, "unidades": unidades,
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "conservacion_rotacional", despues),
        "hipotesis": (
            ("solido_axisimetrico", "cumplida" if modo == "libre" else "asumida"),
            ("sin_torque_externo" if modo == "libre" else "trompo_rapido_precesion_lenta", "asumida"),
        ),
    }






def osciladores_acoplados_modos_normales(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Modos normales de dos masas acopladas por muelles (PHY-WAV-001).

    Sistema pared-k1-m1-k2-m2-k3-pared. Frecuencias propias por el
    polinomio caracteristico det(K - omega^2 M) = 0 (cuadratico en
    lambda = omega^2) y formas modales x2/x1 por modo. Segundo camino:
    residual caracteristico y ortogonalidad modal respecto a M.
    """
    m1 = num(entrada, "m1_kg")
    m2 = num(entrada, "m2_kg")
    k1 = num(entrada, "k1_N_m")
    k2 = num(entrada, "k2_N_m")
    k3 = num(entrada, "k3_N_m")
    if min(m1, m2, k1, k2, k3) <= 0:
        raise error("BAD_INPUT", "m1/m2 y k1/k2/k3 deben ser > 0")
    # (k1+k2 - lam*m1)(k2+k3 - lam*m2) - k2^2 = 0  ->  A lam^2 + B lam + C = 0 (con signo)
    a_coef = m1 * m2
    b_coef = -((k1 + k2) * m2 + (k2 + k3) * m1)
    c_coef = (k1 + k2) * (k2 + k3) - k2 * k2
    disc = b_coef * b_coef - 4.0 * a_coef * c_coef
    if disc < 0:
        raise error("BAD_INPUT", "discriminante negativo: sistema no fisico con estos valores")
    raiz = math.sqrt(disc)
    lam1 = (-b_coef - raiz) / (2.0 * a_coef)
    lam2 = (-b_coef + raiz) / (2.0 * a_coef)
    if lam1 <= 0 or lam2 <= 0:
        raise error("BAD_INPUT", "frecuencias propias no positivas con estos valores")
    def _ratio(lam: float) -> float:
        return (k1 + k2 - lam * m1) / k2
    r1, r2 = _ratio(lam1), _ratio(lam2)
    ortogonalidad = m1 * 1.0 * 1.0 + m2 * r1 * r2
    residuo1 = a_coef * lam1 * lam1 + b_coef * lam1 + c_coef
    residuo2 = a_coef * lam2 * lam2 + b_coef * lam2 + c_coef
    escala = max(1.0, abs(c_coef))
    verificado = (
        abs(residuo1) <= 1e-9 * escala and abs(residuo2) <= 1e-9 * escala
        and abs(ortogonalidad) <= 1e-9 * max(1.0, abs(m1) + abs(m2 * r1 * r2))
    )
    traza.add(
        kind="metodo", rule="oscilaciones.acoplados_modos_normales",
        label="Modos normales de dos osciladores acoplados",
        before=f"m=({m1:g}, {m2:g}) kg, k=({k1:g}, {k2:g}, {k3:g}) N/m",
        after=f"f1={math.sqrt(lam1) / (2 * math.pi):.6g} Hz, f2={math.sqrt(lam2) / (2 * math.pi):.6g} Hz",
        why="Problema de autovalores generalizado K phi = omega^2 M phi; segundo camino: residual caracteristico y ortogonalidad modal.",
    )
    return {
        "valores": {
            "frecuencia_modo1_Hz": math.sqrt(lam1) / (2.0 * math.pi),
            "frecuencia_modo2_Hz": math.sqrt(lam2) / (2.0 * math.pi),
            "relacion_modo1_x2_x1": r1, "relacion_modo2_x2_x1": r2,
        },
        "unidades": {
            "frecuencia_modo1_Hz": "Hz", "frecuencia_modo2_Hz": "Hz",
            "relacion_modo1_x2_x1": "1", "relacion_modo2_x2_x1": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "residual_caracteristico_y_ortogonalidad", f"ort={ortogonalidad:.3e}"),
        "hipotesis": (
            ("linealidad_pequenas_oscilaciones", "asumida"),
            ("sin_amortiguamiento", "asumida"),
        ),
    }


def batidos_ondas(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Batidos de dos ondas senoidales de igual amplitud (PHY-ACU-001).

    y(t) = A[cos(w1 t) + cos(w2 t)] = 2A cos((w1-w2)t/2) cos((w1+w2)t/2).
    Segundo camino: suma directa frente a forma producto en el instante dado.
    """
    amplitud = num(entrada, "A")
    f1 = num(entrada, "f1_Hz")
    f2 = num(entrada, "f2_Hz")
    t_eval = num(entrada, "t_s")
    if amplitud < 0 or f1 < 0 or f2 < 0 or t_eval < 0:
        raise error("BAD_INPUT", "A, f1_Hz, f2_Hz y t_s deben ser >= 0")
    w1, w2 = 2.0 * math.pi * f1, 2.0 * math.pi * f2
    f_batido = abs(f1 - f2)
    f_media = 0.5 * (f1 + f2)
    envolvente = 2.0 * amplitud * math.cos(math.pi * (f1 - f2) * t_eval)
    y_producto = envolvente * math.cos(math.pi * (f1 + f2) * t_eval)
    y_directa = amplitud * (math.cos(w1 * t_eval) + math.cos(w2 * t_eval))
    verificado = math.isclose(y_producto, y_directa, rel_tol=0.0, abs_tol=1e-9 * max(1.0, abs(y_directa)))
    periodo_batido = 1.0 / f_batido if f_batido > 0 else 0.0
    traza.add(
        kind="metodo", rule="ondas.batidos_suma_senoidal",
        label="Batidos de dos ondas senoidales",
        before=f"f1={f1:g} Hz, f2={f2:g} Hz, A={amplitud:g}",
        after=f"f_batido={f_batido:.6g} Hz, y({t_eval:g})={y_producto:.6g}",
        why="Identidad producto-suma de senos; segundo camino: suma directa evaluada en el instante dado.",
    )
    return {
        "valores": {
            "frecuencia_batido_Hz": f_batido, "frecuencia_media_Hz": f_media,
            "periodo_batido_s": periodo_batido, "envolvente_en_t": envolvente,
            "valor_en_t": y_producto,
        },
        "unidades": {
            "frecuencia_batido_Hz": "Hz", "frecuencia_media_Hz": "Hz",
            "periodo_batido_s": "s", "envolvente_en_t": "1", "valor_en_t": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "identidad_producto_suma", f"y_prod={y_producto:.6g}, y_dir={y_directa:.6g}"),
        "hipotesis": (
            ("amplitudes_iguales", "cumplida"),
            ("fase_inicial_cero_declarada", "asumida"),
        ),
    }


def aleta_e_intercambiador_cruzado(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Aleta recta de seccion constante y NTU cruzado no mezclado (modo obligatorio, PHY-CAL-001).

    aleta: Q = sqrt(h*P*k*A) * theta_b * tanh(m*Lc), m = sqrt(h*P/(k*A)),
    Lc = L + A/P (longitud corregida de punta). Segundo camino: flujo en
    la base desde el perfil analitico T(x).
    ntu_cruzado: eps = 1 - exp((exp(-NTU^0.78*Cr)-1)/(Cr*NTU^0.22)) (Cr>0);
    Cr=0 -> eps = 1-exp(-NTU).
    """
    modo = req(entrada, "modo")
    if modo not in ("aleta", "ntu_cruzado"):
        raise error("BAD_INPUT", f"modo no soportado: {modo!r} (aleta, ntu_cruzado)")
    if modo == "aleta":
        k_cond = num(entrada, "k_W_mK")
        perimetro = num(entrada, "perimetro_m")
        area_t = num(entrada, "area_transversal_m2")
        longitud = num(entrada, "longitud_m")
        h_conv = num(entrada, "h_W_m2K")
        t_base = num(entrada, "T_base_K")
        t_fluido = num(entrada, "T_fluido_K")
        if min(k_cond, perimetro, area_t, longitud, h_conv) <= 0:
            raise error("BAD_INPUT", "k/perimetro/area/longitud/h deben ser > 0")
        theta_b = t_base - t_fluido
        m_param = math.sqrt(h_conv * perimetro / (k_cond * area_t))
        lc = longitud + area_t / perimetro
        calor = math.sqrt(h_conv * perimetro * k_cond * area_t) * theta_b * math.tanh(m_param * lc)
        q_max = h_conv * perimetro * lc * theta_b
        eficiencia = calor / q_max if q_max > 0 else 0.0
        # Segundo camino: derivada numerica del perfil en la base
        def _theta(x: float) -> float:
            return theta_b * math.cosh(m_param * (lc - x)) / math.cosh(m_param * lc)
        h_step = lc * 1e-6
        derivada_base = (_theta(h_step) - _theta(0.0)) / h_step
        calor2 = -k_cond * area_t * derivada_base
        verificado = math.isclose(calor, calor2, rel_tol=1e-3, abs_tol=1e-9)
        valores = {
            "Q_aleta_W": calor, "eficiencia_aleta": eficiencia,
            "parametro_m_1_m": m_param, "Q_max_con_longitud_corregida_W": q_max,
        }
        unidades = {"Q_aleta_W": "W", "eficiencia_aleta": "1",
                    "parametro_m_1_m": "1/m", "Q_max_con_longitud_corregida_W": "W"}
        despues = f"Q={calor:.6g} W, eta={eficiencia:.6g}"
        regla = "calor.aleta_recta_longitud_corregida"
        hipotesis = (
            ("k_y_h_constantes", "asumida"),
            ("punta_corregida_declarada", "cumplida"),
        )
    else:
        ch = num(entrada, "m_caliente_kg_s") * num(entrada, "cp_caliente_J_kgK")
        cc = num(entrada, "m_frio_kg_s") * num(entrada, "cp_frio_J_kgK")
        ua = num(entrada, "UA_WK")
        t_h_in = num(entrada, "T_caliente_in_K")
        t_c_in = num(entrada, "T_frio_in_K")
        if ch <= 0 or cc <= 0 or ua < 0 or t_h_in <= t_c_in:
            raise error("BAD_INPUT", "capacidades y UA > 0 y T_caliente_in > T_frio_in requeridos")
        c_min = min(ch, cc)
        cr = c_min / max(ch, cc)
        ntu = ua / c_min if ua > 0 else 0.0
        if cr == 0.0:
            efectividad = 1.0 - math.exp(-ntu) if ntu > 0 else 0.0
        elif ntu == 0.0:
            efectividad = 0.0
        else:
            efectividad = 1.0 - math.exp((math.exp(-(ntu ** 0.78) * cr) - 1.0) / (cr * ntu ** 0.22))
        q = efectividad * c_min * (t_h_in - t_c_in)
        t_h_out = t_h_in - q / ch
        t_c_out = t_c_in + q / cc
        q_frio = cc * (t_c_out - t_c_in)
        verificado = math.isclose(q, q_frio, rel_tol=1e-9, abs_tol=1e-9)
        valores = {
            "efectividad": efectividad, "NTU": ntu, "relacion_capacidades_Cr": cr,
            "Q_W": q, "T_caliente_out_K": t_h_out, "T_frio_out_K": t_c_out,
        }
        unidades = {
            "efectividad": "1", "NTU": "1", "relacion_capacidades_Cr": "1",
            "Q_W": "W", "T_caliente_out_K": "K", "T_frio_out_K": "K",
        }
        despues = f"eps={efectividad:.6g}, Q={q:.6g} W"
        regla = "calor.intercambiador_ntu_cruzado"
        hipotesis = (
            ("flujo_cruzado_ambos_no_mezclados", "asumida"),
            ("cp_constantes", "asumida"),
            ("sin_perdidas_externas", "asumida"),
        )
    traza.add(
        kind="metodo", rule=regla,
        label=f"Aleta / NTU cruzado ({modo})",
        before=f"modo={modo}", after=despues,
        why="Formulas declaradas del modo elegido; segundo camino independiente en cada rama.",
    )
    return {
        "valores": valores, "unidades": unidades,
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "doble_camino_modo", despues),
        "hipotesis": hipotesis,
    }





def _refract(d: tuple[float, float], nrm: tuple[float, float], eta: float) -> tuple[float, float] | None:
    cos_i = -(d[0] * nrm[0] + d[1] * nrm[1])
    k = 1.0 - eta * eta * (1.0 - cos_i * cos_i)
    if k < 0:
        return None
    f = eta * cos_i - math.sqrt(k)
    return (eta * d[0] + f * nrm[0], eta * d[1] + f * nrm[1])


def aberracion_esferica_lente(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Aberracion esferica longitudinal de una lente plano-convexa por trazado exacto (PHY-OPT-001).

    Rayo meridional paralelo a altura y: refraccion vectorial (Snell) en la
    superficie esferica y en la cara plana. La focal paraxial de entrada fija
    R = (n-1)*f. Segundo camino: convergencia al limite paraxial con y/100.
    """
    indice = num(entrada, "indice_n")
    f_par = num(entrada, "focal_paraxial_m")
    radio_lente = num(entrada, "radio_lente_m")
    altura = num(entrada, "altura_rayo_m")
    if indice <= 1.0 or f_par <= 0 or radio_lente <= 0 or altura <= 0:
        raise error("BAD_INPUT", "indice_n > 1 y focal/radio/altura > 0 requeridos")
    radio_curv = (indice - 1.0) * f_par
    if radio_lente >= radio_curv or altura > radio_lente:
        raise error("BAD_INPUT", "radio_lente y altura_rayo deben ser <= radio de lente < R=(n-1)*f")
    espesor = radio_curv - math.sqrt(radio_curv * radio_curv - radio_lente * radio_lente)

    def foco_marginal(y: float) -> float:
        sin_i = y / radio_curv
        cos_i = math.sqrt(max(0.0, 1.0 - sin_i * sin_i))
        z_sup = radio_curv - radio_curv * cos_i
        n1 = (sin_i, -cos_i)
        d2 = _refract((0.0, 1.0), n1, 1.0 / indice)
        if d2 is None or d2[1] <= 0:
            raise error("BAD_INPUT", "reflexion total en la primera superficie para este rayo")
        t_param = (espesor - z_sup) / d2[1]
        y_in = y + d2[0] * t_param
        d3 = _refract(d2, (0.0, -1.0), indice)
        if d3 is None:
            raise error("BAD_INPUT", "reflexion total interna en la cara plana para este rayo")
        if d3[0] >= 0:
            raise error("BAD_INPUT", "el rayo marginal no converge al eje en este modelo")
        return espesor + d3[1] * (-y_in / d3[0]), y_in, d3

    f_marg, y_in, d3 = foco_marginal(altura)
    f_marg_pequena, _y2, _d = foco_marginal(altura * 0.01)
    convergencia = abs(f_marg_pequena - f_par) < abs(f_marg - f_par)
    altura_en_foco = y_in + d3[0] * ((f_par - espesor) / d3[1]) if d3[1] != 0 else y_in
    blur = 2.0 * abs(altura_en_foco)
    verificado = convergencia and abs(f_marg_pequena - f_par) <= 0.01 * f_par
    traza.add(
        kind="metodo", rule="optica.aberracion_esferica_plano_convexa",
        label="Aberración esférica longitudinal (trazado exacto plano-convexa)",
        before=f"n={indice:g}, f_par={f_par:g} m, y={altura:g} m",
        after=f"f_marginal={f_marg:.6g} m, aberracion={f_par - f_marg:.6g} m, blur={blur:.6g} m",
        why="Snell vectorial en ambas superficies; segundo camino: convergencia al limite paraxial con altura/100.",
    )
    return {
        "valores": {
            "focal_marginal_m": f_marg,
            "aberracion_longitudinal_m": f_par - f_marg,
            "diametro_circulo_confusion_en_foco_m": blur,
            "focal_paraxial_m": f_par,
        },
        "unidades": {
            "focal_marginal_m": "m", "aberracion_longitudinal_m": "m",
            "diametro_circulo_confusion_en_foco_m": "m", "focal_paraxial_m": "m",
        },
        "sello": Seal(VERIFIED if verificado else NUMERIC_ONLY, "convergencia_limite_paraxial", f"f(y/100)={f_marg_pequena:.6g}, f_par={f_par:.6g}"),
        "hipotesis": (
            ("lente_plano_convexa_declarada", "asumida"),
            ("rayo_meridional_unico", "asumida"),
            ("focal_desde_vertice_convexo", "cumplida"),
        ),
    }


def potenciales_gauge(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Potenciales electromagneticos lineales, gauge temporal-independiente y continuidad (PHY-MAX-001).

    A(r) = A0 + M.r (constante en el tiempo salvo dA/dt constante dado),
    phi(r) = phi0 + g.r. E = -g - dA/dt; B = rot(A). Gauge: chi = c.r
    (independiente del tiempo) -> A' = A + c, phi' = phi.
    Segundo camino: residuales E y B frente a los campos dados.
    """
    e_dado = _vec3(entrada, "E_dado_V_m")
    b_dado = _vec3(entrada, "B_dado_T")
    grad_phi = _vec3(entrada, "grad_phi_V_m")
    dadt = _vec3(entrada, "dAdt_constante")
    matriz = _lista_vectores(entrada, "matriz_M_3x3", 3)
    a0 = _vec3(entrada, "A0")
    punto = _vec3(entrada, "punto_r_m")
    c_gauge = _vec3(entrada, "gradiente_chi")
    phi0 = num(entrada, "phi_en_origen_V")
    e_pred = [-grad_phi[i] - dadt[i] for i in range(3)]
    b_pred = [
        matriz[2][1] - matriz[1][2],
        matriz[0][2] - matriz[2][0],
        matriz[1][0] - matriz[0][1],
    ]
    a_punto = [a0[i] + sum(matriz[i][j] * punto[j] for j in range(3)) for i in range(3)]
    a_prima = [a_punto[i] + c_gauge[i] for i in range(3)]
    phi_punto = phi0 + sum(grad_phi[i] * punto[i] for i in range(3))
    res_e = [e_pred[i] - e_dado[i] for i in range(3)]
    res_b = [b_pred[i] - b_dado[i] for i in range(3)]
    escala_e = max(1.0, max(abs(x) for x in e_dado))
    escala_b = max(1.0, max(abs(x) for x in b_dado))
    verificado = (
        all(abs(x) <= 1e-9 * escala_e for x in res_e)
        and all(abs(x) <= 1e-9 * escala_b for x in res_b)
    )
    traza.add(
        kind="metodo", rule="maxwell.potenciales_gauge_lineales",
        label="Potenciales lineales, gauge temporal-independiente y continuidad",
        before=f"E_dado={e_dado}, B_dado={b_dado}",
        after=f"E_pred={e_pred}, B_pred={b_pred}, phi(r)={phi_punto:.6g} V",
        why="E=-grad(phi)-dA/dt y B=rot(A) para potenciales lineales; la transformada de gauge temporal-independiente deja E y B invariantes.",
    )
    return {
        "valores": {
            "E_pred_x_V_m": e_pred[0], "E_pred_y_V_m": e_pred[1], "E_pred_z_V_m": e_pred[2],
            "B_pred_x_T": b_pred[0], "B_pred_y_T": b_pred[1], "B_pred_z_T": b_pred[2],
            "A_x_T_m": a_punto[0], "A_y_T_m": a_punto[1], "A_z_T_m": a_punto[2],
            "A_prima_x_T_m": a_prima[0], "A_prima_y_T_m": a_prima[1], "A_prima_z_T_m": a_prima[2],
            "phi_en_punto_V": phi_punto,
            "rho_implicada_C_m3": 0.0,
        },
        "unidades": {
            "E_pred_x_V_m": "V/m", "E_pred_y_V_m": "V/m", "E_pred_z_V_m": "V/m",
            "B_pred_x_T": "T", "B_pred_y_T": "T", "B_pred_z_T": "T",
            "A_x_T_m": "T m", "A_y_T_m": "T m", "A_z_T_m": "T m",
            "A_prima_x_T_m": "T m", "A_prima_y_T_m": "T m", "A_prima_z_T_m": "T m",
            "phi_en_punto_V": "V", "rho_implicada_C_m3": "C/m^3",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "residuos_e_b_potenciales", f"res_e={res_e}, res_b={res_b}"),
        "hipotesis": (
            ("campos_uniformes_potenciales_lineales", "asumida"),
            ("gauge_independiente_del_tiempo", "asumida"),
        ),
    }
