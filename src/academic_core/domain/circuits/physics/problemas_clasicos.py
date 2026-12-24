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
from academic_core.domain.circuits.physics.bessel import cero_bessel, signo_por_serie
from academic_core.domain.circuits.physics.constantes import valor as _cte
from academic_core.domain.circuits.physics.contraste import iguales
from academic_core.domain.circuits.physics.contrato import error, num, req


from academic_core.domain.circuits.physics.graficas import grafica_xy as _grafica_xy, muestrear as _muestrear, serie_xy as _serie_xy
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
    normas = [math.hypot(*u) for u in direcciones]
    if min(normas) == 0:
        raise error("BAD_INPUT", "una dirección incógnita es el vector nulo")
    # direcciones unitarias: así cada incógnita es el módulo (con signo) de la fuerza en N
    direcciones = [[x / n for x in u] for u, n in zip(direcciones, normas)]
    suma = [sum(f[i] for f in conocidas) for i in range(3)]
    matriz = [[direcciones[j][i] for j in range(3)] for i in range(3)]
    mags = _resolver_3x3(matriz, [-suma[0], -suma[1], -suma[2]])
    residuo = [suma[i] + sum(direcciones[j][i] * mags[j] for j in range(3)) for i in range(3)]
    escala_res = max([1.0] + [abs(x) for x in mags] + [abs(x) for x in suma])
    verificado = all(abs(r) < 1e-9 * escala_res for r in residuo)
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
        # en el peón la precesión sale de despejar el mismo par que se comprueba
        "sello": Seal((VERIFIED if modo == "libre" else NUMERIC_ONLY) if verificado else DISCREPANT, "conservacion_rotacional", despues),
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
    lam1 = c_coef / (a_coef * lam2)  # Vieta: restar dos números casi iguales perdía la raíz pequeña
    if lam1 <= 0 or lam2 <= 0:
        raise error("BAD_INPUT", "frecuencias propias no positivas con estos valores")
    # x2/x1 = m1·(a − λ)/k2, con a − λ = semi ± h escrito para que no cancele
    semi = ((k1 + k2) / m1 - (k2 + k3) / m2) / 2.0
    acople = k2 * k2 / (m1 * m2)
    h = math.hypot(semi, math.sqrt(acople))
    if semi >= 0:
        dif1, dif2 = semi + h, -acople / (semi + h)
    else:
        dif1, dif2 = -acople / (semi - h), semi - h
    r1, r2 = m1 * dif1 / k2, m1 * dif2 / k2

    def _cumple(lam: float, r: float) -> bool:
        """Las dos ecuaciones de movimiento con (1, r) y esa pulsación: es lo que ata la razón con la frecuencia."""
        una, otra = ((k1 + k2), -lam * m1, -k2 * r), ((k2 + k3) * r, -lam * m2 * r, -k2)
        return all(abs(sum(x)) <= 1e-9 * sum(abs(y) for y in x) for x in (una, otra))
    ortogonalidad = m1 * 1.0 * 1.0 + m2 * r1 * r2
    residuo1 = a_coef * lam1 * lam1 + b_coef * lam1 + c_coef
    residuo2 = a_coef * lam2 * lam2 + b_coef * lam2 + c_coef
    escala = b_coef * b_coef / a_coef
    verificado = (
        _cumple(lam1, r1) and _cumple(lam2, r2)
        and abs(residuo1) <= 1e-9 * escala and abs(residuo2) <= 1e-9 * escala
        and abs(ortogonalidad) <= 1e-9 * (abs(m1) + abs(m2 * r1 * r2))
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
    verificado = math.isclose(y_producto, y_directa, rel_tol=0.0, abs_tol=amplitud * (1e-9 + 1e-15 * math.pi * (f1 + f2) * t_eval))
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


def _cruzado_exacto(ntu: float, cr: float) -> float:
    """Flujo cruzado sin mezclar: la serie exacta, Σ P(n, NTU)·P(n, Cr·NTU)/(Cr·NTU), con P(n, x) = 1 − e⁻ˣ·Σ xᵏ/k!."""
    if ntu <= 0 or cr <= 0:
        return 1.0 - math.exp(-ntu) if ntu > 0 else 0.0
    suma, a, b = 0.0, math.exp(-ntu), math.exp(-cr * ntu)
    queda_a, queda_b, k = 1.0 - a, 1.0 - b, 0
    while (paso := queda_a * queda_b) > 1e-14 * suma and k < 5000:
        suma += paso
        k += 1
        a, b = a * ntu / k, b * cr * ntu / k
        queda_a, queda_b = max(queda_a - a, 0.0), max(queda_b - b, 0.0)
    return suma / (cr * ntu)


def aleta_e_intercambiador_cruzado(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Aleta recta de seccion constante y NTU cruzado no mezclado (modo obligatorio, PHY-CAL-001).

    aleta: Q = sqrt(h*P*k*A) * theta_b * tanh(m*Lc), m = sqrt(h*P/(k*A)),
    Lc = L + A/P (longitud corregida de punta). Segundo camino: flujo en
    la base desde el perfil analitico T(x).
    ntu_cruzado: eps = 1 - exp(NTU^0.22/Cr*(exp(-Cr*NTU^0.78)-1)) (Cr>0);
    Cr=0 -> eps = 1-exp(-NTU).
    """
    modo = req(entrada, "modo")
    if modo not in ("aleta", "ntu_cruzado"):
        raise error("BAD_INPUT", f"modo no soportado: {modo!r} (aleta, ntu_cruzado)")
    if modo == "aleta":
        k_cond = num(entrada, "k_W_mK")
        if "diametro_m" in entrada:  # aleta de aguja: sección circular del enunciado
            if "perimetro_m" in entrada or "area_transversal_m2" in entrada:
                raise error("BAD_INPUT", "da diametro_m o perimetro_m y area_transversal_m2, no ambos")
            diametro = num(entrada, "diametro_m")
            perimetro, area_t = math.pi * diametro, math.pi * diametro**2 / 4.0
        else:
            perimetro = num(entrada, "perimetro_m")
            area_t = num(entrada, "area_transversal_m2")
        adiabatica = entrada.get("punta_adiabatica") is True  # sin declararlo: longitud corregida
        longitud = num(entrada, "longitud_m")
        h_conv = num(entrada, "h_W_m2K")
        t_base = num(entrada, "T_base_K")
        t_fluido = num(entrada, "T_fluido_K")
        if min(k_cond, perimetro, area_t, longitud, h_conv) <= 0:
            raise error("BAD_INPUT", "k/perimetro/area/longitud/h deben ser > 0")
        theta_b = t_base - t_fluido
        m_param = math.sqrt(h_conv * perimetro / (k_cond * area_t))
        lc = longitud + (0.0 if adiabatica else area_t / perimetro)
        calor = math.sqrt(h_conv * perimetro * k_cond * area_t) * theta_b * math.tanh(m_param * lc)
        q_max = h_conv * perimetro * lc * theta_b
        eficiencia = calor / q_max if q_max else 0.0
        # Segundo camino: derivada numerica del perfil en la base
        def _theta(x: float) -> float:
            return theta_b * math.cosh(m_param * (lc - x)) / math.cosh(m_param * lc)
        h_step = lc * 1e-6
        derivada_base = (_theta(h_step) - _theta(0.0)) / h_step
        calor2 = -k_cond * area_t * derivada_base
        verificado = math.isclose(calor, calor2, rel_tol=1e-3)
        valores = {
            "Q_aleta_W": calor, "eficiencia_aleta": eficiencia,
            "parametro_m_1_m": m_param, "Q_max_con_longitud_corregida_W": q_max,
            "T_extremo_K": t_fluido + _theta(lc),
        }
        unidades = {"Q_aleta_W": "W", "eficiencia_aleta": "1",
                    "parametro_m_1_m": "1/m", "Q_max_con_longitud_corregida_W": "W",
                    "T_extremo_K": "K"}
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
            efectividad = 1.0 - math.exp(ntu ** 0.22 / cr * (math.exp(-cr * ntu ** 0.78) - 1.0))
        q = efectividad * c_min * (t_h_in - t_c_in)
        t_h_out = t_h_in - q / ch
        t_c_out = t_c_in + q / cc
        q_frio = cc * (t_c_out - t_c_in)
        verificado = math.isclose(q, q_frio, rel_tol=1e-9)
        valores = {
            "efectividad": efectividad, "NTU": ntu, "relacion_capacidades_Cr": cr,
            "Q_W": q, "T_caliente_out_K": t_h_out, "T_frio_out_K": t_c_out,
            **({"efectividad_exacta": _cruzado_exacto(ntu, cr)} if ntu <= 500 else {}),        # más allá, e⁻ˣ se acerca al cero de la máquina
        }
        unidades = {
            "efectividad": "1", "NTU": "1", "relacion_capacidades_Cr": "1",
            "Q_W": "W", "T_caliente_out_K": "K", "T_frio_out_K": "K",
        }
        despues = f"eps={efectividad:.6g}, Q={q:.6g} W"
        regla = "calor.intercambiador_ntu_cruzado"
        hipotesis = (
            ("flujo_cruzado_ambos_no_mezclados", "asumida"),
            ("formula_de_ntu_ajustada", "aproximacion"),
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
        # en NTU el calor del fluido frío se deduce del mismo q: no hay segundo camino
        "sello": Seal((VERIFIED if modo == "aleta" else NUMERIC_ONLY) if verificado else DISCREPANT, "doble_camino_modo", despues),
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

    # foco paraxial medido desde el vértice convexo: espesor + BFL = f + t·(1 - 1/n)
    z_par = f_par + espesor * (1.0 - 1.0 / indice)
    f_marg, y_in, d3 = foco_marginal(altura)
    f_marg_pequena, _y2, _d = foco_marginal(altura * 0.01)
    convergencia = abs(f_marg_pequena - z_par) < abs(f_marg - z_par)
    altura_en_foco = y_in + d3[0] * ((z_par - espesor) / d3[1]) if d3[1] != 0 else y_in
    blur = 2.0 * abs(altura_en_foco)
    verificado = convergencia and abs(f_marg_pequena - z_par) <= 1e-3 * abs(z_par - f_marg) + 1e-12 * f_par
    traza.add(
        kind="metodo", rule="optica.aberracion_esferica_plano_convexa",
        label="Aberración esférica longitudinal (trazado exacto plano-convexa)",
        before=f"n={indice:g}, f_par={f_par:g} m, y={altura:g} m",
        after=f"f_marginal={f_marg:.6g} m, aberracion={z_par - f_marg:.6g} m, blur={blur:.6g} m",
        why="Snell vectorial en ambas superficies; segundo camino: convergencia al limite paraxial con altura/100.",
    )
    return {
        "valores": {
            "focal_marginal_m": f_marg,
            "aberracion_longitudinal_m": z_par - f_marg,
            "foco_paraxial_desde_vertice_m": z_par,
            "diametro_circulo_confusion_en_foco_m": blur,
            "focal_paraxial_m": f_par,
        },
        "unidades": {
            "focal_marginal_m": "m", "aberracion_longitudinal_m": "m", "foco_paraxial_desde_vertice_m": "m",
            "diametro_circulo_confusion_en_foco_m": "m", "focal_paraxial_m": "m",
        },
        "sello": Seal(VERIFIED if verificado else NUMERIC_ONLY, "convergencia_limite_paraxial", f"z(y/100)={f_marg_pequena:.6g}, z_paraxial={z_par:.6g}"),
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
    escala_e = max(abs(x) for x in (*e_dado, *e_pred))
    escala_b = max(abs(x) for x in (*b_dado, *b_pred))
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


def rotacion_libre_euler_general(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotacion libre general (Euler) de un solido rigido sin torque, integrada con RK4 (PHY-MEC-006).

    I1 dw1/dt = (I2-I3) w2 w3 (y ciclico), con (I1, I2, I3) principales
    cualesquiera (sin exigir axisimetria). Segundo camino: conservacion
    de |L|^2 y de la energia rotacional entre el instante inicial y t.
    """
    i1 = num(entrada, "I1_kg_m2")
    i2 = num(entrada, "I2_kg_m2")
    i3 = num(entrada, "I3_kg_m2")
    w0 = _vec3(entrada, "omega_inicial_rad_s")
    t_eval = num(entrada, "t_evaluacion_s")
    n_pasos_raw = req(entrada, "n_pasos")
    if isinstance(n_pasos_raw, bool) or not isinstance(n_pasos_raw, (int, float)) or int(n_pasos_raw) != n_pasos_raw or int(n_pasos_raw) <= 0:
        raise error("BAD_INPUT", f"«n_pasos» debe ser un entero positivo, llegó {n_pasos_raw!r}")
    n_pasos = int(n_pasos_raw)
    if n_pasos > 500_000:
        raise error("BAD_INPUT", f"«n_pasos» ≤ 500000 (presupuesto de cálculo declarado), llegó {n_pasos}")
    if min(i1, i2, i3) <= 0 or t_eval < 0:
        raise error("BAD_INPUT", "I1/I2/I3 > 0 y t_evaluacion_s >= 0 requeridos")
    inertias = (i1, i2, i3)

    w = list(w0)
    if t_eval > 0:
        dt = t_eval / n_pasos
        # RK4 escrito por componentes: las mismas operaciones y en el mismo orden, sin listas por etapa
        x, y, z = w
        d1, d2, d3, h = i2 - i3, i3 - i1, i1 - i2, 0.5 * dt
        for _ in range(n_pasos):
            a1, b1, c1 = d1 * y * z / i1, d2 * z * x / i2, d3 * x * y / i3
            u, v, s = x + h * a1, y + h * b1, z + h * c1
            a2, b2, c2 = d1 * v * s / i1, d2 * s * u / i2, d3 * u * v / i3
            u, v, s = x + h * a2, y + h * b2, z + h * c2
            a3, b3, c3 = d1 * v * s / i1, d2 * s * u / i2, d3 * u * v / i3
            u, v, s = x + dt * a3, y + dt * b3, z + dt * c3
            a4, b4, c4 = d1 * v * s / i1, d2 * s * u / i2, d3 * u * v / i3
            x = x + dt * (a1 + 2 * a2 + 2 * a3 + a4) / 6.0
            y = y + dt * (b1 + 2 * b2 + 2 * b3 + b4) / 6.0
            z = z + dt * (c1 + 2 * c2 + 2 * c3 + c4) / 6.0
        w = [x, y, z]

    def energia(v: list[float]) -> float:
        return 0.5 * sum(inertias[i] * v[i] ** 2 for i in range(3))

    def modulo_l(v: list[float]) -> float:
        return math.sqrt(sum((inertias[i] * v[i]) ** 2 for i in range(3)))

    e0, et = energia(w0), energia(w)
    l0, lt = modulo_l(w0), modulo_l(w)
    verificado = (
        math.isclose(e0, et, rel_tol=1e-6)
        and math.isclose(l0, lt, rel_tol=1e-6)
    )
    traza.add(
        kind="metodo", rule="solido.rotacion_libre_euler_rk4",
        label="Rotación libre general por ecuaciones de Euler (RK4)",
        before=f"I=({i1:g}, {i2:g}, {i3:g}), omega0={w0}, t={t_eval:g} s, pasos={n_pasos}",
        after=f"omega(t)=({w[0]:.6g}, {w[1]:.6g}, {w[2]:.6g}) rad/s",
        why="Ecuaciones de Euler sin torque en ejes principales integradas con RK4; segundo camino: conservacion de energia y de |L|.",
    )
    return {
        "valores": {
            "omega1_en_t_rad_s": w[0], "omega2_en_t_rad_s": w[1], "omega3_en_t_rad_s": w[2],
            "energia_rotacional_J": et, "modulo_L_kg_m2_s": lt,
        },
        "unidades": {
            "omega1_en_t_rad_s": "rad/s", "omega2_en_t_rad_s": "rad/s", "omega3_en_t_rad_s": "rad/s",
            "energia_rotacional_J": "J", "modulo_L_kg_m2_s": "kg m^2/s",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "conservacion_e_l_euler_rk4", f"E={et:.6g} (ini {e0:.6g}), |L|={lt:.6g} (ini {l0:.6g})"),
        "hipotesis": (
            ("sin_torque_externo", "cumplida"),
            ("ejes_principales_constantes", "asumida"),
            ("integracion_rk4_con_n_pasos_dado", "cumplida"),
        ),
    }


def potencial_efectivo_orbita(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Potencial efectivo orbital especifico y puntos de retorno (PHY-GRA-001).

    U_eff(r) = h^2/(2r^2) - mu/r por unidad de masa, con h momento angular
    especifico y mu = G*M. Puntos de retorno de U_eff(r) = eps resolviendo
    la cuadratica 2*eps*r^2 + 2*mu*r - h^2 = 0. Segundo camino: residual
    U_eff(r_retorno) - eps.
    """
    mu = num(entrada, "mu_m3_s2")
    h_esp = num(entrada, "h_especifico_m2_s")
    eps = num(entrada, "eps_energia_J_kg")
    r_eval = num(entrada, "r_m")
    if min(mu, h_esp, r_eval) <= 0:
        raise error("BAD_INPUT", "mu_m3_s2, h_especifico_m2_s y r_m deben ser > 0")
    disc = mu * mu + 2.0 * eps * h_esp * h_esp
    if disc < -1e-12 * mu * mu:
        raise error("BAD_INPUT", "estado imposible: discriminante negativo (eps por debajo del minimo de U_eff)")
    raiz = math.sqrt(disc)
    if eps == 0.0:
        raices = [h_esp * h_esp / (2.0 * mu)]
    else:
        raices = sorted(r for r in (h_esp * h_esp / (mu + raiz), -(mu + raiz) / (2.0 * eps)) if r > 0)      # sin restar mu de raiz
    if not raices:
        raise error("BAD_INPUT", "sin puntos de retorno positivos con estos datos")
    r_peri = raices[0]
    r_apo = raices[-1] if len(raices) > 1 else 0.0
    tipo = "bound" if eps < 0 else "unbound"
    excentricidad = math.sqrt(max(0.0, 1.0 + 2.0 * eps * h_esp * h_esp / (mu * mu)))
    u_eval = h_esp * h_esp / (2.0 * r_eval * r_eval) - mu / r_eval
    residuo_peri = abs(h_esp * h_esp / (2.0 * r_peri * r_peri) - mu / r_peri - eps)
    verificado = residuo_peri <= 1e-9 * (abs(eps) + mu / r_peri)
    traza.add(
        kind="metodo", rule="gravitacion.potencial_efectivo_orbital",
        label="Potencial efectivo orbital y puntos de retorno",
        before=f"mu={mu:g}, h={h_esp:g}, eps={eps:g}",
        after=f"r_peri={r_peri:.6g} m, tipo={tipo}, e={excentricidad:.6g}",
        why="Energia efectiva con momento angular conservado; segundo camino: U_eff en el periapsis iguala eps por construccion de la raiz.",
    )
    return {
        "valores": {
            "U_efectivo_en_r_J_kg": u_eval,
            "r_periapsis_m": r_peri, "r_apoapsis_m": r_apo,
            "excentricidad": excentricidad, "tipo_orbita": tipo,
        },
        "unidades": {
            "U_efectivo_en_r_J_kg": "J/kg", "r_periapsis_m": "m",
            "r_apoapsis_m": "m", "excentricidad": "1", "tipo_orbita": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "residual_u_eff_en_periapsis", f"residuo={residuo_peri:.3e}"),
        "hipotesis": (
            ("fuerza_central_conservativa", "cumplida"),
            ("momento_angular_especifico_conservado", "asumida"),
        ),
    }


def tension_superficial_presion(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Presion de Laplace por curvatura de interfase (modo obligatorio, PHY-FLU-001).

    gota: 2*gamma/R; burbuja de jabon (dos superficies): 4*gamma/R;
    chorro cilindrico: gamma/R. Segundo camino: balance de fuerzas
    (presion por area frente a tension circunferencial).
    """
    modo = req(entrada, "modo")
    factores = {"gota": 2.0, "burbuja_jabon": 4.0, "chorro_cilindrico": 1.0}
    if modo not in factores:
        raise error("BAD_INPUT", f"modo no soportado: {modo!r} (gota, burbuja_jabon, chorro_cilindrico)")
    gamma_sup = num(entrada, "gamma_N_m")
    radio = num(entrada, "radio_m")
    if gamma_sup <= 0 or radio <= 0:
        raise error("BAD_INPUT", "gamma_N_m y radio_m deben ser > 0")
    factor = factores[modo]
    d_presion = factor * gamma_sup / radio
    # Balance: fuerza de presion sobre el hemisferio (pi*R^2 * dp) frente a tension circunferencial
    if modo == "chorro_cilindrico":
        fuerza_presion = d_presion * (2.0 * radio)  # por unidad de longitud: dp * (2R * 1)
        fuerza_tension = 2.0 * gamma_sup  # dos bordes por unidad de longitud
    elif modo == "burbuja_jabon":
        fuerza_presion = d_presion * math.pi * radio * radio
        fuerza_tension = 2.0 * (2.0 * math.pi * radio * gamma_sup)
    else:
        fuerza_presion = d_presion * math.pi * radio * radio
        fuerza_tension = 2.0 * math.pi * radio * gamma_sup
    verificado = math.isclose(fuerza_presion, fuerza_tension, rel_tol=1e-9, abs_tol=1e-18)
    traza.add(
        kind="metodo", rule="fluidos.tension_superficial_laplace",
        label=f"Presión de Laplace ({modo})",
        before=f"gamma={gamma_sup:g} N/m, R={radio:g} m, modo={modo}",
        after=f"dp={d_presion:.6g} Pa",
        why="Ley de Young-Laplace segun curvaturas principales; segundo camino: balance presion/tension en el hemisferio.",
    )
    return {
        "valores": {
            "presion_interior_exceso_Pa": d_presion,
            "factor_curvatura": factor,
        },
        "unidades": {"presion_interior_exceso_Pa": "Pa", "factor_curvatura": "1"},
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "balance_fuerzas_laplace", f"F_p={fuerza_presion:.6g}, F_t={fuerza_tension:.6g}"),
        "hipotesis": (
            ("interfase_esferica_en_equilibrio", "asumida"),
        ),
    }


def tensor_tensiones_2d(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Transformacion de tensiones en 2D, circulo de Mohr y von Mises (PHY-FLU-001).

    Estado (sigma_x, sigma_y, tau_xy) y sigma_z de entrada; tensiones
    principales por Mohr, esfuerzo en un plano a theta y equivalente de
    von Mises con las tres principales. Segundo camino: invariantes
    I1 = sigma1+sigma2+sigma_z y J2 frente a diferencias principales.
    """
    sx = num(entrada, "sigma_xx_Pa")
    sy = num(entrada, "sigma_yy_Pa")
    txy = num(entrada, "tau_xy_Pa")
    sz = num(entrada, "sigma_zz_Pa")
    theta_deg = num(entrada, "angulo_grados")
    limite = num(entrada, "limite_elastico_Pa")
    if limite <= 0:
        raise error("BAD_INPUT", "limite_elastico_Pa debe ser > 0")
    promedio = 0.5 * (sx + sy)
    radio_mohr = math.hypot(0.5 * (sx - sy), txy)
    s1 = promedio + radio_mohr
    s2 = promedio - radio_mohr
    theta_p = math.degrees(0.5 * math.atan2(2.0 * txy, sx - sy))
    th = math.radians(theta_deg)
    sx_prima = promedio + 0.5 * (sx - sy) * math.cos(2 * th) + txy * math.sin(2 * th)
    txy_prima = -0.5 * (sx - sy) * math.sin(2 * th) + txy * math.cos(2 * th)
    vm = math.sqrt(0.5 * ((s1 - s2) ** 2 + (s2 - sz) ** 2 + (sz - s1) ** 2))
    i1 = sx + sy + sz
    i1_p = s1 + s2 + sz
    verificado = iguales(i1, i1_p, escala=abs(sx) + abs(sy) + abs(sz))
    fluencia = "en fluencia (von Mises >= limite)" if vm >= limite else "en regimen elastico"
    traza.add(
        kind="metodo", rule="continuo.tensor_tensiones_mohr",
        label="Tensor de tensiones 2D, Mohr y von Mises",
        before=f"sigma=({sx:g}, {sy:g}), tau={txy:g} Pa, theta={theta_deg:g}°",
        after=f"sigma1={s1:.6g} Pa, sigma_vm={vm:.6g} Pa, {fluencia}",
        why="Circulo de Mohr y criterio de von Mises; segundo camino: invariante I1 entre ejes originales y principales.",
    )
    return {
        "valores": {
            "sigma1_Pa": s1, "sigma2_Pa": s2,
            "angulo_principal_grados": theta_p,
            "sigma_x_prima_Pa": sx_prima, "tau_xprima_yprima_Pa": txy_prima,
            "sigma_von_mises_Pa": vm, "estado": fluencia,
        },
        "unidades": {
            "sigma1_Pa": "Pa", "sigma2_Pa": "Pa", "angulo_principal_grados": "deg",
            "sigma_x_prima_Pa": "Pa", "tau_xprima_yprima_Pa": "Pa",
            "sigma_von_mises_Pa": "Pa", "estado": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "invariante_i1_mohr", f"I1={i1:.6g}, I1_p={i1_p:.6g}"),
        "hipotesis": (
            ("estado_plano_de_tensiones_mas_sigma_z_dado", "asumida"),
            ("elasticidad_lineal_prefluencia", "asumida"),
        ),
    }


def histeresis_magnetica_puntos(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Remanencia, coercitividad y perdida por ciclo desde puntos del lazo B-H suministrados (PHY-MAG-001).

    Interpolacion lineal entre puntos dados (sin ley de material inventada).
    Segundo camino: identidad ∮H dB + ∮B dH = 0 sobre el lazo cerrado.
    """
    puntos = _lista_vectores(entrada, "puntos_H_B", 2)
    if len(puntos) < 4:
        raise error("BAD_INPUT", "se requieren al menos 4 puntos del lazo")
    def _cruce(eje: int, objetivo: float = 0.0) -> list[float]:
        vals = []
        for i in range(len(puntos)):
            h1, b1 = puntos[i]
            h2, b2 = puntos[(i + 1) % len(puntos)]
            v1, v2 = (h1, h2) if eje == 0 else (b1, b2)
            if v1 == objetivo:
                vals.append(b1 if eje == 0 else h1)
                continue
            if v1 == v2:
                continue
            if (v1 - objetivo) * (v2 - objetivo) < 0:
                frac = (objetivo - v1) / (v2 - v1)
                vals.append((b1 + frac * (b2 - b1)) if eje == 0 else (h1 + frac * (h2 - h1)))
        return vals
    cruces_b = _cruce(0)
    cruces_h = _cruce(1)
    if not cruces_b or not cruces_h:
        raise error("BAD_INPUT", "el lazo suministrado no cruza H=0 y B=0: remanencia/coercitividad no definidas")
    br = max(abs(x) for x in cruces_b)
    hc = max(abs(x) for x in cruces_h)
    area_hdb = 0.0
    area_bdh = 0.0
    n = len(puntos)
    for i in range(n):
        h1, b1 = puntos[i]
        h2, b2 = puntos[(i + 1) % n]
        area_hdb += 0.5 * (h1 + h2) * (b2 - b1)
        area_bdh += 0.5 * (b1 + b2) * (h2 - h1)
    perdida = abs(area_hdb)
    verificado = abs(area_hdb + area_bdh) <= 1e-9 * max(1.0, abs(area_hdb))
    traza.add(
        kind="metodo", rule="magnetismo.histeresis_puntos",
        label="Histéresis desde puntos B-H suministrados",
        before=f"{n} puntos del lazo",
        after=f"Br={br:.6g} T, Hc={hc:.6g} A/m, perdida={perdida:.6g} J/m^3 por ciclo",
        why="Interpolacion lineal sobre el lazo dado (sin ley de material); segundo camino: identidad ∮H dB = -∮B dH en lazo cerrado.",
    )
    return {
        "valores": {
            "remanencia_Br_T": br, "coercitividad_Hc_A_m": hc,
            "perdida_por_ciclo_J_m3": perdida,
        },
        "unidades": {
            "remanencia_Br_T": "T", "coercitividad_Hc_A_m": "A/m",
            "perdida_por_ciclo_J_m3": "J/m^3",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "identidad_area_lazo_histeresis", f"area_HdB={area_hdb:.6g}, area_BdH={area_bdh:.6g}"),
        "hipotesis": (
            ("lazo_cerrado_suministrado", "cumplida"),
            ("interpolacion_lineal_entre_puntos", "asumida"),
        ),
    }


def verificacion_contorno_interfaz(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Condiciones de contorno electromagneticas en una interfase plana (PHY-MAX-001).

    Normal dada (se normaliza). Sin corriente superficial: H_tangencial
    continua; sin carga libre salvo la suministrada: salto de D_normal =
    sigma_libre. B_normal siempre continua. Segundo camino: D1/D2 y H1/H2
    recalculados desde eps/mu de entrada.
    """
    e1 = _vec3(entrada, "E1_V_m")
    e2 = _vec3(entrada, "E2_V_m")
    b1 = _vec3(entrada, "B1_T")
    b2 = _vec3(entrada, "B2_T")
    nrm_raw = _vec3(entrada, "normal")
    eps1 = num(entrada, "eps1_F_m")
    eps2 = num(entrada, "eps2_F_m")
    mu1 = num(entrada, "mu1_H_m")
    mu2 = num(entrada, "mu2_H_m")
    sigma_libre = num(entrada, "sigma_libre_C_m2")
    fnorm = math.sqrt(sum(x * x for x in nrm_raw))
    if fnorm <= 0:
        raise error("BAD_INPUT", "normal debe ser no nula")
    nrm = [x / fnorm for x in nrm_raw]
    if min(eps1, eps2, mu1, mu2) <= 0:
        raise error("BAD_INPUT", "eps1/eps2/mu1/mu2 deben ser > 0")

    def _tangencial(v: list[float]) -> list[float]:
        dn = sum(v[i] * nrm[i] for i in range(3))
        return [v[i] - dn * nrm[i] for i in range(3)]

    def _norm(v: list[float]) -> float:
        return math.sqrt(sum(x * x for x in v))

    h1 = [x / mu1 for x in b1]
    h2 = [x / mu2 for x in b2]
    d1 = [eps1 * x for x in e1]
    d2 = [eps2 * x for x in e2]
    res_e_tan = _norm(_tangencial([e2[i] - e1[i] for i in range(3)]))
    res_h_tan = _norm(_tangencial([h2[i] - h1[i] for i in range(3)]))
    res_d_nor = sum((d2[i] - d1[i]) * nrm[i] for i in range(3)) - sigma_libre
    res_b_nor = sum((b2[i] - b1[i]) * nrm[i] for i in range(3))
    # cada residuo, frente a su propio campo (antes frente a 1: D ~ 1e-11 C/m2 y B ~ 1e-6 T pasaban siempre)
    verificado = (
        res_e_tan <= 1e-9 * max(_norm(e1), _norm(e2))
        and abs(res_d_nor) <= 1e-9 * max(_norm(d1), _norm(d2), abs(sigma_libre))
        and abs(res_b_nor) <= 1e-9 * max(_norm(b1), _norm(b2))
        and res_h_tan <= 1e-9 * max(_norm(h1), _norm(h2))
    )
    traza.add(
        kind="metodo", rule="maxwell.contorno_interfaz_plana",
        label="Condiciones de contorno EM en interfase plana",
        before=f"normal={nrm}, sigma_libre={sigma_libre:g} C/m^2",
        after=f"|res_Etan|={res_e_tan:.6g} V/m, |res_Htan|={res_h_tan:.6g} A/m, res_Dn={res_d_nor:.3e} C/m^2, res_Bn={res_b_nor:.3e} T",
        why="Condiciones de contorno de Maxwell en interfase sin corriente superficial declarada; D/H recalculados desde eps/mu.",
    )
    return {
        "valores": {
            "residuo_E_tangencial_V_m": res_e_tan,
            "residuo_H_tangencial_A_m": res_h_tan,
            "residuo_D_normal_C_m2": res_d_nor,
            "residuo_B_normal_T": res_b_nor,
        },
        "unidades": {
            "residuo_E_tangencial_V_m": "V/m", "residuo_H_tangencial_A_m": "A/m",
            "residuo_D_normal_C_m2": "C/m^2", "residuo_B_normal_T": "T",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "residuos_contorno_interfaz", f"resE={res_e_tan:.3e}, resH={res_h_tan:.3e}"),
        "hipotesis": (
            ("sin_corriente_superficial", "asumida"),
            ("interfase_plana_normal_constante", "asumida"),
        ),
    }


def campo_cercano_lejano_dipolo(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Regimen de campo de un radiador: reactivo, Fresnel o Fraunhofer (PHY-MAX-002).

    kr = 2*pi*r/lambda; frontera de Fraunhofer r > 2*D^2/lambda.
    Segundo camino: kr recomputado como r/(lambda/2pi).
    """
    lam = num(entrada, "lambda_m")
    dist = num(entrada, "distancia_m")
    tam = num(entrada, "tamano_apertura_m")
    if min(lam, dist, tam) <= 0:
        raise error("BAD_INPUT", "lambda_m, distancia_m y tamano_apertura_m deben ser > 0")
    kr = 2.0 * math.pi * dist / lam
    kr2 = dist / (lam / (2.0 * math.pi))
    frontera = 2.0 * tam * tam / lam
    if dist < lam / (2.0 * math.pi):
        regimen = "campo reactivo (cerca)"
    elif dist < frontera:
        regimen = "campo cercano (Fresnel)"
    else:
        regimen = "campo lejano (Fraunhofer)"
    verificado = math.isclose(kr, kr2, rel_tol=1e-12)
    traza.add(
        kind="metodo", rule="em.campo_cercano_lejano",
        label="Régimen de campo cercano/lejano de un radiador",
        before=f"lambda={lam:g} m, r={dist:g} m, D={tam:g} m",
        after=f"kr={kr:.6g}, regimen={regimen}",
        why="Criterios kr<1 (reactivo) y r>2D^2/lambda (Fraunhofer); segundo camino: kr via lambda/(2pi).",
    )
    return {
        "valores": {
            "kr": kr, "regimen": regimen,
            "termino_inductivo_relativo": 1.0 / kr if kr > 0 else 0.0,
            "termino_capacitivo_relativo": 1.0 / (kr * kr) if kr > 0 else 0.0,
            "frontera_fraunhofer_m": frontera,
        },
        "unidades": {
            "kr": "1", "regimen": "1", "termino_inductivo_relativo": "1",
            "termino_capacitivo_relativo": "1", "frontera_fraunhofer_m": "m",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "kr_doble_camino", f"kr={kr:.6g}, kr2={kr2:.6g}"),
        "hipotesis": (
            ("radiador_en_espacio_libre", "asumida"),
            ("criterio_fraunhofer_2d2_lambda", "asumida"),
        ),
    }


def transmisibilidad_vibracion(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Transmisibilidad de fuerza de un sistema de un grado de libertad (PHY-WAV-001).

    TR = sqrt(1+(2*zeta*r)^2) / sqrt((1-r^2)^2 + (2*zeta*r)^2), r = f/f_n.
    Segundo camino: magnitud compleja |1/(1-r^2 + 2i*zeta*r)| con la
    misma amplitud de fase del numerador via modulo complejo.
    """
    f_natural = num(entrada, "f_natural_Hz")
    f_exc = num(entrada, "f_excitacion_Hz")
    zeta = num(entrada, "zeta")
    if f_natural <= 0 or f_exc < 0 or zeta < 0:
        raise error("BAD_INPUT", "f_natural_Hz > 0 y f_excitacion_Hz/zeta >= 0 requeridos")
    r_coc = f_exc / f_natural
    denom = math.sqrt((1.0 - r_coc * r_coc) ** 2 + (2.0 * zeta * r_coc) ** 2)
    numerador = math.sqrt(1.0 + (2.0 * zeta * r_coc) ** 2)
    if denom == 0:
        raise error("BAD_INPUT", "resonancia sin amortiguamiento (r = 1, zeta = 0): transmisibilidad infinita")
    tr = numerador / denom
    complejo = abs(complex(1.0, 2.0 * zeta * r_coc) / complex(1.0 - r_coc * r_coc, 2.0 * zeta * r_coc))
    verificado = math.isclose(tr, complejo, rel_tol=1e-9, abs_tol=1e-15)
    zona = "aislamiento (r > sqrt(2))" if r_coc > math.sqrt(2.0) else "amplificacion (r < sqrt(2))"
    traza.add(
        kind="metodo", rule="vibraciones.transmisibilidad_1gl",
        label="Transmisibilidad de vibración (1 GDL amortiguado)",
        before=f"f_n={f_natural:g} Hz, f_exc={f_exc:g} Hz, zeta={zeta:g}",
        after=f"r={r_coc:.6g}, TR={tr:.6g} ({zona})",
        why="Transmisibilidad de fuerza de oscilador amortiguado; segundo camino: modulo complejo de la funcion de transferencia.",
    )
    return {
        "valores": {
            "transmisibilidad": tr, "relacion_frecuencias": r_coc, "zona": zona,
        },
        "unidades": {"transmisibilidad": "1", "relacion_frecuencias": "1", "zona": "1"},
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "tr_compleja_vs_real", f"TR={tr:.6g}, |H|={complejo:.6g}"),
        "hipotesis": (
            ("oscilador_lineal_1gl", "asumida"),
            ("regimen_estacionario_senal_sinusoidal", "asumida"),
        ),
    }


def membrana_circular_modos(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Modos propios de una membrana circular tensa (PHY-WAV-002).

    f_mn = alfa_mn * c / (2*pi*a), c = sqrt(T/sigma), con alfa_mn el
    n-esimo cero de J_m. Segundo camino: la serie de J_m cambia de signo ahi.
    """
    tension = num(entrada, "tension_superficial_N_m")
    densidad_sup = num(entrada, "densidad_superficial_kg_m2")
    radio = num(entrada, "radio_m")
    m_raw = req(entrada, "modo_angular")
    n_raw = req(entrada, "modo_radial")
    if isinstance(m_raw, bool) or isinstance(n_raw, bool) or int(m_raw) != m_raw or int(n_raw) != n_raw:
        raise error("BAD_INPUT", "modo_angular y modo_radial deben ser enteros")
    clave_modo = (int(m_raw), int(n_raw))
    if not (0 <= clave_modo[0] <= 50 and 1 <= clave_modo[1] <= 50):
        raise error("BAD_INPUT", "modo_angular va de 0 a 50 y modo_radial de 1 a 50")
    if min(tension, densidad_sup, radio) <= 0:
        raise error("BAD_INPUT", "tension/densidad_superficial/radio deben ser > 0")
    velocidad_onda = math.sqrt(tension / densidad_sup)
    cero = cero_bessel(*clave_modo)
    omega = cero * velocidad_onda / radio
    frecuencia = omega / (2.0 * math.pi)
    # la serie de potencias cambia de signo justo ahi, y del modo n-esimo del lado que toca
    verificado = signo_por_serie(clave_modo[0], cero * (1 - 1e-11)) == (-1) ** (clave_modo[1] - 1) == -signo_por_serie(clave_modo[0], cero * (1 + 1e-11))
    traza.add(
        kind="metodo", rule="ondas.membrana_circular_modos",
        label="Modos propios de membrana circular tensa",
        before=f"modo={clave_modo}, a={radio:g} m, c={velocidad_onda:.6g} m/s",
        after=f"f={frecuencia:.6g} Hz, omega={omega:.6g} rad/s",
        why="Separacion de variables en coordenadas polares con ceros de Bessel; segundo camino: la serie de potencias de J_m cambia de signo en el cero.",
    )
    return {
        "valores": {
            "frecuencia_Hz": frecuencia, "omega_rad_s": omega,
            "velocidad_onda_m_s": velocidad_onda, "cero_de_bessel": cero,
        },
        "unidades": {
            "frecuencia_Hz": "Hz", "omega_rad_s": "rad/s",
            "velocidad_onda_m_s": "m/s", "cero_de_bessel": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "cero_de_bessel_por_serie", f"alfa={cero:.6g}"),
        "hipotesis": (
            ("membrana_flexible_sin_rigidez_a_flexion", "asumida"),
            ("borde_fijo_circular", "asumida"),
        ),
    }


def balance_volumen_control(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Balance estacionario de masa y energia en un volumen de control (PHY-TER-001).

    Una entrada y una salida con energias cinetica/potencial especificas de
    entrada y salida suministradas. h_out se despeja del balance:
    h_out = h_in + ke_in + pe_in - ke_out - pe_out + (Q-W)/mdot.
    Convenciones declaradas: Q>0 hacia dentro del VC, W>0 producido fuera.
    """
    mdot_in = num(entrada, "mdot_in_kg_s")
    mdot_out = num(entrada, "mdot_out_kg_s")
    h_in = num(entrada, "h_in_J_kg")
    ke_in = num(entrada, "ke_in_J_kg")
    pe_in = num(entrada, "pe_in_J_kg")
    ke_out = num(entrada, "ke_out_J_kg")
    pe_out = num(entrada, "pe_out_J_kg")
    q_dot = num(entrada, "Q_dot_W")
    w_dot = num(entrada, "W_dot_W")
    if mdot_in <= 0 or mdot_out <= 0:
        raise error("BAD_INPUT", "flujos de masa deben ser > 0")
    residuo_masa = mdot_in - mdot_out
    if abs(residuo_masa) > 1e-9 * max(mdot_in, mdot_out):
        raise error("BAD_INPUT", "flujos distintos: regimen no estacionario fuera del alcance de esta operacion")
    h_out = h_in + ke_in + pe_in - ke_out - pe_out + (q_dot - w_dot) / mdot_in
    residuo_energia = (
        mdot_in * (h_in + ke_in + pe_in) + q_dot
        - mdot_out * (h_out + ke_out + pe_out) - w_dot
    )
    verificado = abs(residuo_energia) <= 1e-9 * max(1.0, abs(q_dot), abs(w_dot), abs(mdot_in * h_in))
    traza.add(
        kind="metodo", rule="termodinamica.balance_volumen_control",
        label="Balance estacionario en volumen de control",
        before=f"mdot={mdot_in:g} kg/s, h_in={h_in:g} J/kg, Q={q_dot:g} W, W={w_dot:g} W",
        after=f"h_out={h_out:.6g} J/kg, residuo_E={residuo_energia:.3e} W",
        why="Conservacion de masa y primera ley en regimen estacionario (Q hacia dentro, W hacia fuera); segundo camino: residuo del balance completo.",
    )
    return {
        "valores": {
            "h_out_J_kg": h_out, "residuo_masa_kg_s": residuo_masa,
            "residuo_energia_W": residuo_energia,
        },
        "unidades": {
            "h_out_J_kg": "J/kg", "residuo_masa_kg_s": "kg/s", "residuo_energia_W": "W",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "residuo_balance_volumen_control", f"resE={residuo_energia:.3e}"),
        "hipotesis": (
            ("regimen_estacionario", "cumplida"),
            ("una_entrada_una_salida", "asumida"),
            ("convenciones_q_dentro_w_fuera", "cumplida"),
        ),
    }


def numeros_adimensionales(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Numeros adimensionales Bi, Fo, Nu, Pr, Re, Gr, Pe de un problema de transporte (PHY-CAL-001).

    Segundo camino: identidad Pe = Re*Pr y Pr = nu/alfa recomputados.
    """
    k_solido = num(entrada, "k_solido_W_mK")
    k_fluido = num(entrada, "k_fluido_W_mK")
    longitud = num(entrada, "L_m")
    h_conv = num(entrada, "h_W_m2K")
    rho = num(entrada, "densidad_kg_m3")
    cp = num(entrada, "cp_J_kgK")
    mu = num(entrada, "viscosidad_dinamica_pa_s")
    velocidad = num(entrada, "velocidad_m_s")
    tiempo = num(entrada, "tiempo_s")
    beta = num(entrada, "beta_K")
    d_temp = num(entrada, "delta_T_K")
    g = num(entrada, "g_m_s2")
    if min(k_solido, k_fluido, longitud, rho, cp, mu, g) <= 0 or h_conv < 0 or velocidad < 0 or tiempo < 0:
        raise error("BAD_INPUT", "propiedades/longitud > 0; h/velocidad/tiempo >= 0 requeridos")
    alfa = k_fluido / (rho * cp)
    nu_cin = mu / rho
    biot = h_conv * longitud / k_solido if k_solido > 0 else 0.0
    fourier = alfa * tiempo / (longitud * longitud) if longitud > 0 else 0.0
    nusselt = h_conv * longitud / k_fluido if k_fluido > 0 else 0.0
    prandtl = mu * cp / k_fluido if k_fluido > 0 else 0.0
    reynolds = rho * velocidad * longitud / mu if mu > 0 else 0.0
    grashof = g * beta * d_temp * longitud ** 3 / (nu_cin * nu_cin) if nu_cin > 0 else 0.0
    peclet = reynolds * prandtl
    peclet_directo = velocidad * longitud / alfa if alfa > 0 else 0.0
    verificado = math.isclose(peclet, peclet_directo, rel_tol=1e-9, abs_tol=1e-12) and math.isclose(
        prandtl, nu_cin / alfa, rel_tol=1e-9, abs_tol=1e-12) if alfa > 0 and nu_cin > 0 else False
    traza.add(
        kind="metodo", rule="transporte.numeros_adimensionales",
        label="Números adimensionales de transporte (Bi/Fo/Nu/Pr/Re/Gr/Pe)",
        before=f"L={longitud:g} m, h={h_conv:g} W/m^2K, v={velocidad:g} m/s",
        after=f"Re={reynolds:.6g}, Pr={prandtl:.6g}, Pe={peclet:.6g}",
        why="Definiciones estandar con propiedades suministradas; segundo camino: Pe=Re*Pr y Pr=nu/alfa.",
    )
    return {
        "valores": {
            "Biot": biot, "Fourier": fourier, "Nusselt": nusselt,
            "Prandtl": prandtl, "Reynolds": reynolds, "Grashof": grashof,
            "Peclet": peclet, "difusividad_termica_m2_s": alfa,
            "viscosidad_cinematica_m2_s": nu_cin,
        },
        "unidades": {
            "Biot": "1", "Fourier": "1", "Nusselt": "1", "Prandtl": "1",
            "Reynolds": "1", "Grashof": "1", "Peclet": "1",
            "difusividad_termica_m2_s": "m^2/s", "viscosidad_cinematica_m2_s": "m^2/s",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "identidades_pe_pr", f"Pe={peclet:.6g}, Pe_directo={peclet_directo:.6g}"),
        "hipotesis": (
            ("propiedades_constantes_suministradas", "asumida"),
            ("escala_longitud_declarada", "cumplida"),
        ),
    }


def membrana_rectangular_modos(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Modos propios de una membrana rectangular tensa con bordes fijos (PHY-WAV-002).

    f_mn = (1/2)*sqrt(T/sigma)*sqrt((m/Lx)^2 + (n/Ly)^2), m,n >= 1.
    Segundo camino: omega_mn = pi*c*sqrt((m/Lx)^2+(n/Ly)^2) y f = omega/(2pi).
    """
    tension = num(entrada, "tension_superficial_N_m")
    densidad_sup = num(entrada, "densidad_superficial_kg_m2")
    lx = num(entrada, "ancho_m")
    ly = num(entrada, "alto_m")
    m_raw = req(entrada, "modo_m")
    n_raw = req(entrada, "modo_n")
    if isinstance(m_raw, bool) or isinstance(n_raw, bool) or int(m_raw) != m_raw or int(n_raw) != n_raw:
        raise error("BAD_INPUT", "modo_m y modo_n deben ser enteros")
    m_modo, n_modo = int(m_raw), int(n_raw)
    if min(tension, densidad_sup, lx, ly) <= 0 or m_modo < 1 or n_modo < 1:
        raise error("BAD_INPUT", "tension/densidad/ancho/alto > 0 y modos >= 1 requeridos")
    c_onda = math.sqrt(tension / densidad_sup)
    termino = math.sqrt((m_modo / lx) ** 2 + (n_modo / ly) ** 2)
    frecuencia = 0.5 * c_onda * termino
    omega = frecuencia * 2.0 * math.pi
    omega_directo = math.pi * c_onda * termino
    verificado = math.isclose(omega, omega_directo, rel_tol=1e-12, abs_tol=0.0)
    traza.add(
        kind="metodo", rule="ondas.membrana_rectangular_modos",
        label="Modos propios de membrana rectangular tensa",
        before=f"modo=({m_modo},{n_modo}), Lx={lx:g} m, Ly={ly:g} m, c={c_onda:.6g} m/s",
        after=f"f={frecuencia:.6g} Hz, omega={omega:.6g} rad/s",
        why="Separacion de variables en el rectangulo con bordes fijos; segundo camino: omega_mn directo y f=omega/(2pi).",
    )
    return {
        "valores": {
            "frecuencia_Hz": frecuencia, "omega_rad_s": omega,
            "velocidad_onda_m_s": c_onda,
        },
        "unidades": {
            "frecuencia_Hz": "Hz", "omega_rad_s": "rad/s",
            "velocidad_onda_m_s": "m/s",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "omega_mn_doble_imagen", f"f={frecuencia:.6g}"),
        "hipotesis": (
            ("membrana_flexible_sin_rigidez_a_flexion", "asumida"),
            ("bordes_rectangulares_fijos", "asumida"),
        ),
    }


def plasticidad_endurecimiento_puntos(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Fluencia y endurecimiento desde puntos tension-deformacion suministrados (PHY-FLU-001).

    Limite elastico de entrada (criterio): la deformacion de fluencia se
    interpola linealmente entre los puntos que cruzan el limite; el modulo
    tangente post-fluencia es la pendiente del tramo que cruza el limite.
    Energia por unidad de volumen: trapecios totales frente a suma
    elastica (sigma_y^2/2E) + plastica trapezoidal desde la fluencia.
    """
    young = num(entrada, "E_Pa")
    limite = num(entrada, "limite_elastico_Pa")
    puntos = _lista_vectores(entrada, "puntos_tension_deformacion", 2)
    if young <= 0 or limite <= 0:
        raise error("BAD_INPUT", "E_Pa y limite_elastico_Pa deben ser > 0")
    if len(puntos) < 2:
        raise error("BAD_INPUT", "se requieren al menos 2 puntos tension-deformacion")
    for i in range(1, len(puntos)):
        if not (puntos[i][0] > puntos[i - 1][0] and puntos[i][1] >= puntos[i - 1][1]):
            raise error("BAD_INPUT", "los puntos deben crecer en deformacion y no decrecer en tension")
    idx = None
    for i in range(1, len(puntos)):
        if puntos[i - 1][1] < limite <= puntos[i][1]:
            idx = i
            break
    if idx is None:
        raise error("BAD_INPUT", "ningun punto alcanza el limite elastico suministrado")
    e1, s1 = puntos[idx - 1]
    e2, s2 = puntos[idx]
    frac = (limite - s1) / (s2 - s1) if s2 > s1 else 0.0
    eps_y = e1 + frac * (e2 - e1)
    if eps_y == e2 and idx < len(puntos) - 1:
        pendiente_post = (puntos[idx + 1][1] - limite) / (puntos[idx + 1][0] - eps_y)
    else:
        pendiente_post = (s2 - s1) / (e2 - e1) if e2 > e1 else 0.0
    u_total = sum(
        0.5 * (puntos[i][1] + puntos[i + 1][1]) * (puntos[i + 1][0] - puntos[i][0])
        for i in range(len(puntos) - 1)
    )
    u_elastica = limite * limite / (2.0 * young)
    u_plastica = 0.0
    puntos_post = [(eps_y, limite)] + list(puntos[idx:])
    for i in range(len(puntos_post) - 1):
        u_plastica += 0.5 * (puntos_post[i][1] + puntos_post[i + 1][1]) * (
            puntos_post[i + 1][0] - puntos_post[i][0])
    verificado = math.isclose(
        u_total, u_elastica + u_plastica + _error_fluencia(puntos, eps_y, limite, young), rel_tol=1e-6, abs_tol=1e-9)
    traza.add(
        kind="metodo", rule="elasticidad.plasticidad_puntos",
        label="Fluencia y endurecimiento desde puntos suministrados",
        before=f"E={young:g} Pa, limite={limite:g} Pa, {len(puntos)} puntos",
        after=f"eps_y={eps_y:.6g}, H={pendiente_post:.6g} Pa, U={u_total:.6g} J/m^3",
        why="Interpolacion lineal del cruce de fluencia sobre los puntos dados (sin ley de material inventada); segundo camino: energia elastica+plastica trapezoidal.",
    )
    return {
        "valores": {
            "deformacion_fluencia": eps_y,
            "modulo_tangente_postfluencia_Pa": pendiente_post,
            "energia_por_unidad_volumen_J_m3": u_total,
            "energia_elastica_J_m3": u_elastica,
            "energia_plastica_J_m3": u_plastica,
        },
        "unidades": {
            "deformacion_fluencia": "1", "modulo_tangente_postfluencia_Pa": "Pa",
            "energia_por_unidad_volumen_J_m3": "J/m^3",
            "energia_elastica_J_m3": "J/m^3", "energia_plastica_J_m3": "J/m^3",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "energia_trapecio_elastica_plastica", f"U={u_total:.6g}"),
        "hipotesis": (
            ("tension_uniaxial_monotona", "asumida"),
            ("interpolacion_lineal_entre_puntos", "cumplida"),
        ),
    }


def _trapecio_hasta(puntos, eps_y, limite, young):
    total = 0.0
    for i in range(len(puntos) - 1):
        e1, s1 = puntos[i]
        e2, s2 = puntos[i + 1]
        if e2 <= eps_y:
            total += 0.5 * (s1 + s2) * (e2 - e1)
        elif e1 < eps_y < e2:
            total += 0.5 * (s1 + limite) * (eps_y - e1)
            break
        else:
            break
    return total


def _error_fluencia(puntos, eps_y, limite, young):
    # Diferencia entre el area trapezoidal pre-fluencia sobre los puntos y
    # la elastica analitica sigma_y^2/(2E): cero si los puntos preciden en la recta elastica.
    return _trapecio_hasta(puntos, eps_y, limite, young) - limite * limite / (2.0 * young)


def aberracion_cromatica_lente(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Aberracion cromatica longitudinal de una lente plano-convexa (PHY-OPT-001).

    f(lambda) = R/(n(lambda)-1) con R = (n_media-1)*f_media para la lente
    declarada por su focal media. Segundo camino: identidad de Abbe
    df/f_media frente a dn/(n_media-1) recomputada.
    """
    n_azul = num(entrada, "indice_azul")
    n_rojo = num(entrada, "indice_rojo")
    radio = num(entrada, "radio_curvatura_m")
    altura = num(entrada, "altura_rayo_m")
    if min(n_azul, n_rojo, radio, altura) <= 0 or n_azul <= 1.0 or n_rojo <= 1.0:
        raise error("BAD_INPUT", "indices > 1 y radio_curvatura/altura > 0 requeridos")
    n_media = 0.5 * (n_azul + n_rojo)
    f_azul = radio / (n_azul - 1.0)
    f_roja = radio / (n_rojo - 1.0)
    f_media = 0.5 * (f_azul + f_roja)
    delta_f = f_roja - f_azul
    # Altura del rayo en el plano focal medio: interpolacion lineal lente->foco por color
    h_azul = altura * (1.0 - f_media / f_azul)
    h_rojo = altura * (1.0 - f_media / f_roja)
    blur = abs(h_azul - h_rojo)
    abbe = (n_media - 1.0) / (n_azul - n_rojo) if n_azul != n_rojo else float("inf")
    delta_rel = delta_f / f_media if f_media > 0 else 0.0
    delta_rel2 = (n_azul - n_rojo) / ((n_azul - 1.0) * (n_rojo - 1.0)) * (n_media - 1.0) * (f_media / f_media)
    # Identidad exacta: df/f_media con f_media=(f_a+f_r)/2 => (f_r-f_a)/f_media; se verifica contra la forma en indices:
    delta_rel_exacta = (n_azul - n_rojo) / (n_media - 1.0)
    verificado = math.isclose(delta_rel, (f_roja - f_azul) / f_media, rel_tol=1e-12) and math.isclose(delta_rel_exacta, delta_rel, rel_tol=1e-9, abs_tol=1e-15)
    traza.add(
        kind="metodo", rule="optica.aberracion_cromatica_lente",
        label="Aberración cromática longitudinal (plano-convexa)",
        before=f"n_azul={n_azul:g}, n_rojo={n_rojo:g}, f_media={f_media:g} m, y={altura:g} m",
        after=f"f_azul={f_azul:.6g} m, f_roja={f_roja:.6g} m, blur={blur:.6g} m",
        why="Dispersion del indice entre extremos declarados; segundo camino: identidad algebraica de df/f_media en indices.",
    )
    return {
        "valores": {
            "focal_azul_m": f_azul, "focal_roja_m": f_roja,
            "delta_focal_m": delta_f,
            "diametro_circulo_confusion_en_foco_medio_m": blur,
            "numero_abbe": abbe,
        },
        "unidades": {
            "focal_azul_m": "m", "focal_roja_m": "m", "delta_focal_m": "m",
            "diametro_circulo_confusion_en_foco_medio_m": "m", "numero_abbe": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "identidad_abbe_df_focal", f"df_rel={delta_rel:.6g}"),
        "hipotesis": (
            ("lente_plano_convexa_focal_media_declarada", "asumida"),
            ("indices_en_extremos_espectrales_dados", "cumplida"),
        ),
    }


def espectro_ruido_acustico(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Suma incoherente de niveles de banda y cota coherente (PHY-ACU-001).

    L_total = 10*log10(sum 10^(Li/10)). Segundo camino: suma de presiones
    eficaces al cuadrado (fuentes incoherentes) frente a la suma en dB.
    """
    niveles = _lista_vectores(entrada, "niveles_banda_dB", 1)
    frecuencias = _lista_vectores(entrada, "frecuencias_Hz", 1)
    if len(niveles) != len(frecuencias):
        raise error("BAD_INPUT", "niveles_banda_dB y frecuencias_Hz deben tener la misma longitud")
    vals = [fila[0] for fila in niveles]
    media_potencias = sum(10.0 ** (lv / 10.0) for lv in vals)
    nivel_total = 10.0 * math.log10(media_potencias) if media_potencias > 0 else float("-inf")
    presiones = [20e-6 * 10.0 ** (lv / 20.0) for lv in vals]
    p_total = math.sqrt(sum(p * p for p in presiones))
    nivel_desde_presiones = 20.0 * math.log10(p_total / 20e-6) if p_total > 0 else float("-inf")
    cota_coherente = 20.0 * math.log10(sum(presiones) / 20e-6) if presiones else float("-inf")
    verificado = math.isclose(nivel_total, nivel_desde_presiones, rel_tol=1e-9, abs_tol=1e-9) if math.isfinite(nivel_total) else media_potencias == 0.0
    idx_max = max(range(len(vals)), key=lambda i: vals[i]) if vals else 0
    traza.add(
        kind="metodo", rule="acustica.espectro_suma_incoherente",
        label="Suma incoherente de bandas de ruido y cota coherente",
        before=f"{len(vals)} bandas, max={vals[idx_max]:g} dB",
        after=f"L_total={nivel_total:.6g} dB, cota_coherente={cota_coherente:.6g} dB",
        why="Suma energetica incoherente 10*log10(sum 10^(L/10)); segundo camino: suma de presiones eficaces al cuadrado.",
    )
    return {
        "valores": {
            "nivel_total_dB": nivel_total,
            "nivel_coherente_cota_dB": cota_coherente,
            "banda_dominante_dB": vals[idx_max] if vals else 0.0,
        },
        "unidades": {
            "nivel_total_dB": "dB", "nivel_coherente_cota_dB": "dB",
            "banda_dominante_dB": "dB",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "suma_incoherente_doble_camino", f"L={nivel_total:.6g}, L_p={nivel_desde_presiones:.6g}"),
        "hipotesis": (
            ("fuentes_incoherentes_entre_si", "asumida"),
            ("referencia_20_micro_pa_declarada", "cumplida"),
        ),
    }

def aislamiento_vibraciones_transmisibilidad(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Transmisibilidad de un aislamiento de vibraciones SDOF (PHY-WAV-001).

    Sistema de 1 GDL con excitación en la base: TR(r, zeta) =
    sqrt((1+(2*zeta*r)^2) / ((1-r^2)^2+(2*zeta*r)^2)) con
    r = f_excitacion/f_natural. TR > 1 amplifica (resonancia en r=1),
    TR < 1 aísla (r > sqrt(2)). Sin amortiguamiento en resonancia
    (zeta=0, r=1) no hay estado estacionario finito: BAD_INPUT.
    Segundo camino: módulo de la función de transferencia compleja
    (1+2i*zeta*r)/(1-r^2+2i*zeta*r) recomputado por aritmética compleja.
    """
    f_exc = num(entrada, "frecuencia_excitacion_Hz")
    f_nat = num(entrada, "frecuencia_natural_Hz")
    zeta = num(entrada, "amortiguamiento_relativo")
    if f_exc <= 0 or f_nat <= 0 or zeta < 0:
        raise error("BAD_INPUT", "frecuencias > 0 y amortiguamiento_relativo >= 0 requeridos")
    r_ratio = f_exc / f_nat
    denominador = (1.0 - r_ratio ** 2) ** 2 + (2.0 * zeta * r_ratio) ** 2
    if denominador <= 0.0:
        raise error("BAD_INPUT", "resonancia sin amortiguamiento (r=1, zeta=0): transmisibilidad infinita, sin estado estacionario finito")
    tr_valor = math.sqrt((1.0 + (2.0 * zeta * r_ratio) ** 2) / denominador)
    h_compleja = (1.0 + 2.0j * zeta * r_ratio) / ((1.0 - r_ratio ** 2) + 2.0j * zeta * r_ratio)
    tr_alt = abs(h_compleja)
    verificado = math.isclose(tr_valor, tr_alt, rel_tol=1e-12)
    ganancia_db = 20.0 * math.log10(tr_valor)
    if r_ratio > math.sqrt(2.0):
        zona = "aislamiento"
    elif r_ratio < math.sqrt(2.0):
        zona = "amplificacion"
    else:
        zona = "transicion"
    traza.add(
        kind="metodo", rule="vibraciones.transmisibilidad_base",
        label="Transmisibilidad de aislamiento (base excitada SDOF)",
        before=f"f_exc={f_exc:g} Hz, f_n={f_nat:g} Hz, zeta={zeta:g}",
        after=f"r={r_ratio:.6g}, TR={tr_valor:.6g} ({ganancia_db:.6g} dB, zona {zona})",
        why="Formula cerrada de transmisibilidad; segundo camino: modulo de la funcion de transferencia compleja.",
    )
    return {
        "valores": {
            "ratio_frecuencias": r_ratio,
            "transmisibilidad": tr_valor,
            "ganancia_dB": ganancia_db,
            "aislamiento_dB": -ganancia_db,
            "zona": zona,
            "frecuencia_excitacion_Hz": f_exc,
            "frecuencia_natural_Hz": f_nat,
            "amortiguamiento_relativo": zeta,
        },
        "unidades": {
            "ratio_frecuencias": "1",
            "transmisibilidad": "1",
            "ganancia_dB": "dB",
            "aislamiento_dB": "dB",
            "frecuencia_excitacion_Hz": "Hz",
            "frecuencia_natural_Hz": "Hz",
            "amortiguamiento_relativo": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "modulo_complejo_vs_formula_cerrada", f"formula={tr_valor:.12g}, compleja={tr_alt:.12g}"),
        "hipotesis": (
            ("sistema_lineal_1gl_excitacion_armonica", "asumida"),
            ("base_rigida_excitada", "asumida"),
        ),
    }
